"""Public reader of the cost file, with the interface of the private reader the study used.

The study read its costs from a private file (``COSTI_IBKR.json``) through a private reader (``costi_ibkr.py``). Both
stay private because the file also holds prices taken from the market-data vendor. This module reads the PUBLIC
extract of that file, ``data/costs_ibkr_public.json`` of this repository (built by ``scripts/make_public_costs.py`` of
the study repository), and offers the same functions the pipeline calls: ``FILE``, ``sha256``, ``voce``,
``tariffa_lato_usd``, ``costo_lato`` and ``giro_bps``.

What the public file holds: per instrument the IBKR commission, the exchange and regulatory fees, the multiplier and
the tick, each with its source URL and consultation date. What it does not hold, on purpose: the vendor prices, the
plausible price band derived from them and the expected bps interval derived from the band. The pipeline needs the
band (it refuses a price outside it, for example an ETF price passed as a future price), so this reader takes the
minimum and maximum price of the user's OWN price history of the future from a second file, ``RFES_PRICE_RANGE_FILE``,
and derives band and interval with the same rules as the private generator:

* plausible band = [0.5 x minimum, 2 x maximum];
* expected bps per side = [fee / (maximum x multiplier) x 1e4 / 1.25, fee / (minimum x multiplier) x 1e4 x 1.25].

Spread: not in the cost file. The pipeline measures it from the best bid/offer quotes of the exact instrument, with a
floor of one tick (cost rule, point 4). ``spread_pavimento`` returns that floor, declared as such, for a user without
measured quotes.

Every function fails closed: missing variable, missing instrument, instrument marked not usable, fee without a source
(null), price outside the band -> ``CostoNonValido``. Nothing is estimated or written by hand here.

Environment: ``RFES_COSTS_FILE`` (path of the public cost file) and ``RFES_PRICE_RANGE_FILE`` (JSON
``{"instruments": {"<instrument>": {"price_min": x, "price_max": y, "source": "..."}}}``).
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path


class CostoNonValido(RuntimeError):
    """A cost cannot be used: missing, without a source, or with an inconsistent price."""


def _percorso(variabile: str) -> Path:
    """Path from an environment variable; hard error if unset."""
    valore = os.environ.get(variabile, "")
    if not valore:
        raise CostoNonValido(f"environment variable {variabile} is not set (no default)")
    return Path(valore)


FILE = _percorso("RFES_COSTS_FILE")           # fixed when the reader is loaded (the pipeline checks it against its config)

# Rules of the private generator for the band and the expected interval (see the module docstring).
_BANDA_BASSO, _BANDA_ALTO, _MARGINE_BPS = 0.5, 2.0, 1.25


def sha256() -> str:
    """Hash of the cost file in use (reported at the head of every manifest)."""
    if not FILE.exists():
        raise CostoNonValido(f"{FILE} missing")
    return hashlib.sha256(FILE.read_bytes()).hexdigest()


def _leggi(percorso: Path, sezione: str) -> dict:
    """A JSON file and its section; hard error if missing or malformed."""
    if not percorso.exists():
        raise CostoNonValido(f"{percorso} missing")
    try:
        d = json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise CostoNonValido(f"{percorso}: unreadable ({e})") from e
    if sezione not in d:
        raise CostoNonValido(f"{percorso}: no `{sezione}` section")
    return d[sezione]


def _intervallo(strumento: str) -> tuple[float, float]:
    """Minimum and maximum of the user's own price history of the future."""
    file_intervalli = _percorso("RFES_PRICE_RANGE_FILE")         # read at every call, never cached
    v = _leggi(file_intervalli, "instruments").get(strumento)
    if v is None or v.get("price_min") is None or v.get("price_max") is None or not v.get("source"):
        raise CostoNonValido(f"{strumento}: no price_min, price_max and source in {file_intervalli}")
    lo, hi = float(v["price_min"]), float(v["price_max"])
    if not 0 < lo <= hi:
        raise CostoNonValido(f"{strumento}: price range [{lo}, {hi}] is not valid")
    return lo, hi


def voce(strumento: str) -> dict:
    """The instrument entry, with the field names the pipeline reads; error if missing or not usable."""
    s = _leggi(FILE, "instruments").get(strumento)
    if s is None:
        raise CostoNonValido(f"{strumento} missing from {FILE.name}: no cost written by hand")
    if s.get("not_usable"):
        raise CostoNonValido(f"{strumento}: {s['not_usable']}")
    out = {"tipo": s["type"], "tick": s.get("tick_size"), "moltiplicatore": s.get("multiplier"),
           "commissione_ibkr_per_lato_usd": s.get("ibkr_commission_per_side_usd"),
           "fee_borsa_per_lato_usd": s.get("exchange_fee_per_side_usd"),
           "fee_regolamentari_per_lato_usd": s.get("regulatory_fee_per_side_usd")}
    if s["type"] == "future":
        lo, hi = _intervallo(strumento)
        t = _tariffa(out, strumento)
        m = float(out["moltiplicatore"])
        out["prezzo_plausibile"] = [round(_BANDA_BASSO * lo, 6), round(_BANDA_ALTO * hi, 6)]
        out["intervallo_atteso_bps_lato"] = [round(t / (hi * m) * 1e4 / _MARGINE_BPS, 5),
                                             round(t / (lo * m) * 1e4 * _MARGINE_BPS, 5)]
    return out


def _tariffa(v: dict, strumento: str) -> float:
    """IBKR commission + exchange fee + regulatory fee per contract per side."""
    parti = [v.get("commissione_ibkr_per_lato_usd"), v.get("fee_borsa_per_lato_usd"),
             v.get("fee_regolamentari_per_lato_usd")]
    if any(p is None for p in parti):
        raise CostoNonValido(f"{strumento}: one component of the fee has no source (null)")
    return float(sum(parti))


def tariffa_lato_usd(strumento: str) -> float:
    """IBKR commission + exchange and regulatory fees per contract per side (futures), in USD."""
    s = voce(strumento)
    if s["tipo"] != "future":
        raise CostoNonValido(f"{strumento} is not a future")
    return _tariffa(s, strumento)


def costo_lato(strumento: str, prezzo_future: float) -> float:
    """Fee per side as a fraction of the notional = fee / (price OF THE FUTURE x multiplier)."""
    s = voce(strumento)
    lo, hi = s["prezzo_plausibile"]
    if not (lo <= float(prezzo_future) <= hi):
        raise CostoNonValido(f"{strumento}: price {prezzo_future} outside the plausible band of the contract "
                             f"[{lo}, {hi}] - is it the price of another instrument (ETF, index)?")
    return tariffa_lato_usd(strumento) / (float(prezzo_future) * float(s["moltiplicatore"]))


def giro_bps(strumento: str, prezzo_future: float) -> float:
    """Commission + fees per round trip (two sides) in basis points, without spread."""
    return 2.0 * costo_lato(strumento, prezzo_future) * 1e4


def spread_pavimento(strumento: str) -> float:
    """The spread FLOOR of one tick (cost rule, point 4), in price units: a declared floor, not a measured spread."""
    tick = voce(strumento)["tick"]
    if tick is None:
        raise CostoNonValido(f"{strumento}: no tick size")
    return float(tick)
