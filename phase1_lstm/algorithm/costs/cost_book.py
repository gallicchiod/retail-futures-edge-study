"""Il costo di un trade — SORGENTE UNICA, per simulatore, live e automate.

PERCHE' ESISTE (2026-07-29). Prima di questo modulo il costo veniva da cinque posti
diversi, e nessuno dei cinque era quello giusto:

* `live.simulator.cost_per_trade_pct` + `slippage_pct` = 0,0075% piatto, l'unico
  davvero addebitato (`canonical_replay:259`, unica sottrazione dal gross del sistema);
* `MGC_COST_BY_HOUR`, curva oraria 0,0075-0,018 — **codice morto in OOS e live**
  (`hourly_cost` False ovunque) ma **viva nel backtest IS** (`gold_train.py:1285`):
  lo stesso run prezzava IS e OOS in due modi diversi;
* `COST_ = 0.0264/100` cablato nello sweep che PROMUOVE la policy: sceglieva credendo
  che un trade costasse 3,5 volte il vero, quindi troppo selettivo;
* `PRODUCTION_COST_PCT = 0.0264` e `SPOT_COST_PCT_LEGACY`, residui senza consumatori;
* `cost_model` negli overlay per-asset, che non raggiungeva mai il P&L: verificato sui
  ledger, BTC dichiarava 0,02% e pagava 0,0075%, SP500 dichiarava 0,003-0,006% e
  pagava 0,0073% — cioe' **il costo dell'oro**, su tutti gli asset.

LA FORMULA, unica, per GAMBA (non per giro):

    gamba(ora, prezzo) = mezzo_spread_pct[ora] + 100 * commissione_per_lato / (prezzo * moltiplicatore)
    costo_trade        = gamba(ora_ingresso, prezzo_ingresso) + gamba(ora_uscita, prezzo_uscita)

Tre ragioni per la forma per-gamba:

1. **la commissione non e' una percentuale**: 0,47 $ fissi su un nozionale che dipende
   dal prezzo. A 2.600 $/oz vale 0,00362% di giro, a 4.000 $ vale 0,00235%. Cablarla
   come percentuale e' sbagliato per costruzione;
2. **ingresso e uscita cadono in ore diverse** — con `time_stop=360` quasi sempre;
3. si attraversa **mezzo spread per lato**: si compra all'ask, si vende al bid.

LA SORGENTE. Lo spread e' misurato dalle barre BID_ASK di IBKR (`open` = bid medio,
`close` = ask medio), **sul solo contratto FRONT**. Mediare i contratti quotati gonfia
il costo di 4x: in ottobre 2025 MGCV5 in scadenza aveva spread mediano 0,0488% contro
lo 0,0050% di MGCZ5, e quella contaminazione da sola falsava il mese di 8,2 punti.

Preferenza delle sorgenti, in ordine:
  1. spread del MINUTO esatto (`<asset>_spread_front_1min.parquet`) — copre il 98,7%
     dei trade del certificato;
  2. libro ORARIO (`cost_book_<asset>.json`), ripiego per i minuti scoperti.

FAIL-LOUD. Un asset senza libro misurato alza `CostBookError`. Niente default
nascosti: e' esattamente il fallback silenzioso che ha fatto pagare a BTC e SP500 il
costo dell'oro per mesi senza che nessuno se ne accorgesse.

L'INVARIANTE che lega i tre mondi, da mettere a gate quando l'automate registrera' i
fill: *il costo che il simulatore addebita al trade X deve essere ricalcolabile dal
record di esecuzione del trade X*.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional

_ROOT = Path(__file__).resolve().parents[2]
_SCHEMA = "cost_book_v1"


class CostBookError(RuntimeError):
    """Libro dei costi mancante, incompleto o non misurato."""


@dataclass(frozen=True)
class CostBook:
    """Costo di transazione di un asset, misurato e con provenienza dichiarata."""

    asset: str
    instrument: str
    basis: str                        # "measured" | "estimate"
    multiplier: float
    commission_per_side_usd: float
    half_spread_pct_by_hour: tuple[float, ...]   # 24 valori, % di nozionale, PER GAMBA
    provenance: dict
    source_path: str
    minute_spread_path: Optional[str] = None

    def half_spread(self, hour_utc: int) -> float:
        """Mezzo spread dell'ora, in % di nozionale. Una gamba ne paga uno."""
        return self.half_spread_pct_by_hour[int(hour_utc) % 24]


def _book_path(asset: str) -> Path:
    return _ROOT / "config" / "costs" / f"cost_book_{asset}.json"


@lru_cache(maxsize=8)
def load_cost_book(asset: str, *, allow_estimate: bool = False) -> CostBook:
    """Carica il libro dei costi dell'asset. Errore duro se manca o non e' misurato.

    ``allow_estimate`` esiste solo per la ricerca su un asset nuovo, dove una stima
    dichiarata e' meglio del costo di un altro strumento. In produzione resta False:
    un numero stimato non deve poter entrare in un risultato senza una decisione.
    """
    p = _book_path(asset)
    if not p.exists():
        raise CostBookError(
            f"nessun libro dei costi per '{asset}': atteso {p}. "
            f"Va costruito dalle barre BID_ASK dello strumento "
            f"(core/scripts/build_cost_book.py --asset {asset}). "
            f"Senza, l'asset pagherebbe il costo di un altro strumento."
        )
    try:
        d = json.loads(p.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise CostBookError(f"libro dei costi illeggibile ({p}): {exc}") from exc

    if d.get("schema") != _SCHEMA:
        raise CostBookError(f"{p}: schema {d.get('schema')!r}, atteso {_SCHEMA!r}")
    basis = d.get("basis")
    if basis != "measured" and not allow_estimate:
        raise CostBookError(
            f"{p}: basis={basis!r}. In produzione serve un costo MISURATO dalle barre "
            f"BID_ASK. Una stima si accetta solo con allow_estimate=True, e va dichiarata "
            f"accanto al risultato."
        )
    hs = d.get("half_spread_pct_by_hour")
    if not isinstance(hs, list) or len(hs) != 24:
        raise CostBookError(f"{p}: half_spread_pct_by_hour deve avere 24 valori, ne ha "
                            f"{len(hs) if isinstance(hs, list) else 'nessuno'}")
    if any((not isinstance(v, (int, float))) or v < 0 for v in hs):
        raise CostBookError(f"{p}: mezzo spread negativo o non numerico")
    for k in ("multiplier", "commission_per_side_usd", "asset", "instrument"):
        if d.get(k) is None:
            raise CostBookError(f"{p}: manca il campo obbligatorio '{k}'")
    if d["asset"] != asset:
        raise CostBookError(f"{p}: dichiara asset={d['asset']!r}, atteso {asset!r}")

    return CostBook(
        asset=d["asset"], instrument=d["instrument"], basis=basis,
        multiplier=float(d["multiplier"]),
        commission_per_side_usd=float(d["commission_per_side_usd"]),
        half_spread_pct_by_hour=tuple(float(v) for v in hs),
        provenance=d.get("provenance") or {},
        source_path=str(p),
        minute_spread_path=d.get("minute_spread_path"),
    )


def leg_cost_pct(book: CostBook, *, hour_utc: int, price: float,
                 half_spread_pct: Optional[float] = None) -> float:
    """Costo di UNA gamba (ingresso o uscita), in % di nozionale.

    ``half_spread_pct`` permette di passare lo spread del MINUTO esatto quando lo si
    conosce; altrimenti si usa il libro orario. Il chiamante che ha il minuto deve
    passarlo: il libro orario e' un ripiego, non la sorgente preferita.
    """
    if not price or price <= 0:
        raise CostBookError(f"prezzo non valido per il calcolo del costo: {price!r}")
    hs = book.half_spread(hour_utc) if half_spread_pct is None else float(half_spread_pct)
    commissione = 100.0 * book.commission_per_side_usd / (float(price) * book.multiplier)
    return hs + commissione


def trade_cost_pct(book: CostBook, *,
                   entry_hour_utc: int, entry_price: float,
                   exit_hour_utc: int, exit_price: float,
                   entry_half_spread_pct: Optional[float] = None,
                   exit_half_spread_pct: Optional[float] = None) -> float:
    """Costo round-trip di un trade, in % — la somma delle due gambe."""
    return (leg_cost_pct(book, hour_utc=entry_hour_utc, price=entry_price,
                         half_spread_pct=entry_half_spread_pct)
            + leg_cost_pct(book, hour_utc=exit_hour_utc, price=exit_price,
                           half_spread_pct=exit_half_spread_pct))
