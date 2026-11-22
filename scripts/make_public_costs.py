"""Build the public cost file ``data/costs_ibkr_public.json`` from the private cost source.

The private source (``COSTI_IBKR.json`` of the private ``quadro_ricerca`` repository) is read only.
The script:

* keeps, per instrument: type, exchange, currency, multiplier, tick size, IBKR commission,
  exchange and regulatory fees, total fee per side, plan, source URLs, consultation dates,
  and the sha256 of the private text copy of each fee page;
* drops every field that holds a price taken from a market-data vendor
  (``prezzo_riferimento``, ``prezzo_storico_2010_2025``, ``prezzo_plausibile``) and the fields
  computed from such prices (``giro_bps_al_prezzo_di_riferimento``, and ``intervallo_atteso_bps_lato``,
  from which the vendor 2010-2025 minimum and maximum could be recovered by arithmetic);
* drops the top-level ``prove_testuali`` (verbatim excerpts of fee pages) and ``generatore``
  (path of private code);
* translates key names and the few free-text values to English with fixed tables.

Any key or free-text value that is not in the tables stops the script with an error: nothing
is passed through or dropped silently. The mapping is documented in the report, section 5.3.

Usage::

    python scripts/make_public_costs.py <path to COSTI_IBKR.json> <output json>
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

# Fields removed on purpose (documented in the report, sections 5.3-5.4).
DROPPED_INSTRUMENT_KEYS: dict[str, str] = {
    "prezzo_riferimento": "vendor daily close (Databento) of one date",
    "prezzo_storico_2010_2025": "minimum and maximum of the vendor daily series 2010-2025",
    "prezzo_plausibile": "band derived from the vendor minimum and maximum",
    "giro_bps_al_prezzo_di_riferimento": "round-trip bps computed at the vendor reference price",
    "intervallo_atteso_bps_lato": "expected bps range per side, computed from the vendor 2010-2025 minimum and maximum",
}
DROPPED_TOP_KEYS: dict[str, str] = {
    "prove_testuali": "verbatim excerpts of the IBKR fee pages (third-party text)",
    "generatore": "path of the private generator script",
}

INSTRUMENT_KEYS: dict[str, str] = {
    "tipo": "type",
    "borsa": "exchange",
    "valuta": "currency",
    "moltiplicatore": "multiplier",
    "tick": "tick_size",
    "commissione_ibkr_per_lato_usd": "ibkr_commission_per_side_usd",
    "fee_borsa_per_lato_usd": "exchange_fee_per_side_usd",
    "fee_regolamentari_per_lato_usd": "regulatory_fee_per_side_usd",
    "tariffa_per_lato_usd": "total_fee_per_side_usd",
    "piano": "plan",
    "fonti": "sources",
    "non_utilizzabile": "not_usable",
    "nota": "note",
    "commissione": "commission",
    "fasce": "tiers",
}
SOURCE_KINDS: dict[str, str] = {
    "commissione": "commission",
    "fee": "fees",
    "specifiche": "specifications",
}
SOURCE_KEYS: dict[str, str] = {
    "url": "url",
    "consultato": "consulted",
    "testo": "text_copy_sha256",
    "nota": "note",
}
COMMISSION_KEYS: dict[str, str] = {
    "modo": "mode",
    "per_azione": "per_share_usd",
    "minimo": "minimum",
    "massimo_pct_valore": "maximum_pct_of_value",
    "pct": "pct_of_value",
    "nota_minimo": "minimum_note",
}
TYPE_VALUES: dict[str, str] = {
    "future": "future",
    "etf": "etf",
    "cripto_spot": "crypto_spot",
    "altro": "other",
}
MODE_VALUES: dict[str, str] = {
    "per_azione": "per_share",
    "pct_valore": "pct_of_value",
}
TIER_KEYS: dict[str, str] = {
    "≤ 100 000 USD/mese": "<= 100,000 USD per month",
    "100 000-1 000 000": "100,000 - 1,000,000 USD per month",
    "> 1 000 000": "> 1,000,000 USD per month",
}
TEXT_VALUES: dict[str, str] = {
    "IBKR Pro Fixed (= Tiered ≤ 1 000 contratti/mese)":
        "IBKR Pro Fixed (equal to Tiered up to 1,000 contracts per month)",
    "IBKR TWS API reqContractDetails (multiplier, minTick), 2026-10-02, in risultati/famiglie_20261002/COSTI.csv":
        "multiplier and minimum tick read with the IBKR TWS API (reqContractDetails) on 2026-10-02",
    "minimo non oltre l'1 % del valore":
        "the minimum is capped at 1 % of the trade value",
    "Binance, Bybit, KuCoin, Deribit, Coinbase: sedi non IBKR; la regola 1 ammette solo IBKR. Listini delle sedi non raccolti in questo file (campagna exchange del 04/10: costi propri, vedi RICONTROLLO)":
        "Binance, Bybit, KuCoin, Deribit, Coinbase: not IBKR venues; rule 1 of the cost rule admits only IBKR. "
        "Their fee schedules are not collected in this file.",
    "fee di borsa di SIL assente dalla pagina IBKR COMEX del 2026-10-09: non si inventa":
        "the SIL exchange fee is missing from the IBKR COMEX fee page read on 2026-10-09; no value is invented",
    "pagina IBKR delle fee CFE (https://www.interactivebrokers.com/en/accounts/fees/CFE.php) 404 il 2026-10-09":
        "the IBKR CFE fee page (https://www.interactivebrokers.com/en/accounts/fees/CFE.php) returned 404 on 2026-10-09",
    "IB UK, GBP Denominated, Fixed IB SmartRouting: 0,05 % del valore, minimo GBP 3,00":
        "IB UK, GBP denominated, Fixed, IB SmartRouting: 0.05 % of value, minimum GBP 3.00",
    "IB UK, United Kingdom USD Denominated, Fixed IB SmartRouting: 0,05 % del valore, minimo USD 4,00":
        "IB UK, United Kingdom USD denominated, Fixed, IB SmartRouting: 0.05 % of value, minimum USD 4.00",
    "IBKR Pro Fixed, Stati Uniti; fee di borsa/regolamentari incluse nel Fixed salvo eccezioni del listino. ETF USA non UCITS: non acquistabili da clienti retail IB UK (PRIIPs)":
        "IBKR Pro Fixed, United States; exchange and regulatory fees included in Fixed except where the schedule says "
        "otherwise. US non-UCITS ETFs cannot be bought by IB UK retail clients (PRIIPs).",
    "con 10 000 $ di capitale la fascia è 0,18 % per lato (36 bps per giro); 0,12 % non è raggiungibile":
        "with 10,000 USD of capital the tier is 0.18 % per side (36 bps per round trip); 0.12 % is not reachable",
}
TOP_KEYS: dict[str, str] = {
    "versione": "version",
    "regola": "rule_document",
    "piano": "plan",
    "spread": "spread_rule",
    "strumenti": "instruments",
}
TOP_TEXT: dict[str, str] = {
    "REGOLA_COSTI.md": "cost rule (report, section 5.3; private original REGOLA_COSTI.md)",
    "IBKR Pro (IB UK), Fixed; per i future USA Fixed = Tiered ≤ 1 000 contratti/mese, fee di borsa e regolamentari a parte":
        "IBKR Pro (IB UK), Fixed; for US futures Fixed equals Tiered up to 1,000 contracts per month, "
        "exchange and regulatory fees charged separately",
    "non in questo file: quote bbo misurate dello strumento esatto, pavimento 1 tick (regola 4)":
        "not in this file: measured best bid/offer quotes of the exact instrument, with a floor of one tick (rule 4)",
}


def sha256_of(path: Path) -> str:
    """Return the hex sha256 of a file, failing hard if it cannot be read."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError as exc:
        raise SystemExit(f"cannot read {path}: {exc}") from exc


def text(value: Any, table: dict[str, str], where: str) -> str:
    """Translate a free-text value with a fixed table; unknown text is a hard error."""
    if value not in table:
        raise SystemExit(f"untranslated value at {where}: {value!r}")
    return table[value]


def convert_sources(src: dict[str, Any], root: Path, where: str) -> dict[str, Any]:
    """Convert the ``fonti`` block: keep URL and date, replace the private copy path by its sha256."""
    out: dict[str, Any] = {}
    for kind, block in src.items():
        if kind not in SOURCE_KINDS:
            raise SystemExit(f"unknown source kind at {where}: {kind!r}")
        new: dict[str, Any] = {}
        for k, v in block.items():
            if k not in SOURCE_KEYS:
                raise SystemExit(f"unknown source key at {where}.{kind}: {k!r}")
            if k == "testo":
                new[SOURCE_KEYS[k]] = sha256_of(root / v)
            elif k == "nota":
                new[SOURCE_KEYS[k]] = text(v, TEXT_VALUES, f"{where}.{kind}.nota")
            else:
                new[SOURCE_KEYS[k]] = v
        out[SOURCE_KINDS[kind]] = new
    return out


def convert_instrument(name: str, v: dict[str, Any], root: Path) -> dict[str, Any]:
    """Convert one instrument entry, dropping the vendor-price fields."""
    out: dict[str, Any] = {}
    for k, x in v.items():
        if k in DROPPED_INSTRUMENT_KEYS:
            continue
        if k not in INSTRUMENT_KEYS:
            raise SystemExit(f"unknown key in instrument {name}: {k!r}")
        nk = INSTRUMENT_KEYS[k]
        if k == "tipo":
            out[nk] = text(x, TYPE_VALUES, f"{name}.tipo")
        elif k in ("piano", "nota", "non_utilizzabile"):
            out[nk] = text(x, TEXT_VALUES, f"{name}.{k}")
        elif k == "fonti":
            out[nk] = convert_sources(x, root, name)
        elif k == "commissione":
            c: dict[str, Any] = {}
            for ck, cv in x.items():
                if ck not in COMMISSION_KEYS:
                    raise SystemExit(f"unknown commission key in {name}: {ck!r}")
                if ck == "modo":
                    c[COMMISSION_KEYS[ck]] = text(cv, MODE_VALUES, f"{name}.commissione.modo")
                elif ck == "nota_minimo":
                    c[COMMISSION_KEYS[ck]] = text(cv, TEXT_VALUES, f"{name}.commissione.nota_minimo")
                else:
                    c[COMMISSION_KEYS[ck]] = cv
            out[nk] = c
        elif k == "fasce":
            out[nk] = {text(tk, TIER_KEYS, f"{name}.fasce"): tv for tk, tv in x.items()}
        else:
            out[nk] = x
    return out


def main(argv: list[str]) -> int:
    """Read the private source, write the public file, print its sha256."""
    if len(argv) != 3:
        raise SystemExit(__doc__)
    source = Path(argv[1])
    target = Path(argv[2])
    root = source.parent
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"cannot read {source}: {exc}") from exc

    public: dict[str, Any] = {
        "description": (
            "Public extract of the project cost file. Commissions and fees come from the official IBKR (IB UK, "
            "IBKR Pro) schedules and exchange fee pages listed per instrument, with consultation dates. Vendor "
            "prices and fields computed from them were removed; see the report, sections 5.3-5.4."
        ),
        "source_file": "COSTI_IBKR.json (private repository quadro_ricerca)",
        "source_file_sha256": sha256_of(source),
        "dropped_instrument_fields": DROPPED_INSTRUMENT_KEYS,
        "dropped_top_level_fields": DROPPED_TOP_KEYS,
        "units": {
            "fees": "USD per contract per side (one side = one buy or one sell)",
        },
    }
    for k, v in data.items():
        if k in DROPPED_TOP_KEYS:
            continue
        if k not in TOP_KEYS:
            raise SystemExit(f"unknown top-level key: {k!r}")
        nk = TOP_KEYS[k]
        if k == "strumenti":
            public[nk] = {n: convert_instrument(n, iv, root) for n, iv in v.items()}
        elif k in ("regola", "piano", "spread"):
            public[nk] = text(v, TOP_TEXT, k)
        else:
            public[nk] = v

    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp")
    try:
        tmp.write_text(json.dumps(public, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        tmp.replace(target)
    except OSError as exc:
        raise SystemExit(f"cannot write {target}: {exc}") from exc
    print(f"source sha256 {public['source_file_sha256']}")
    print(f"written {target} sha256 {sha256_of(target)} instruments {len(public['instruments'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
