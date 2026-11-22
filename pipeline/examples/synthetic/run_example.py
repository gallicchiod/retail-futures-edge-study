"""Synthetic example: the staged pipeline runs end to end on generated data, from stage 1 to the stage-3 labels.

THIS IS A DEMONSTRATION THAT THE CODE RUNS, NOT A RESULT. The prices are a seeded random walk; nothing measured on
them says anything about any market. The study's results come from vendor data that this repository does not
contain (see ``pipeline/README.md``).

What it does, with the real stage code and the real sealed configuration of ES (E-mini S&P 500, traded through MES):

1. generates three months of one-minute bars (October-December 2023) exactly on the CME session grid of the sealed
   calendar, two quarterly contracts with a roll in December, and best bid/offer quotes of the traded micro contract
   one tick wide (so the spread is the declared one-tick FLOOR of the cost rule, not a measured spread);
2. stage 1.2 (``s01_dati.s1_2_continui.calcola``): the one-minute continuous series with all its checks;
3. stage 2 (``s02_ingressi.step2_input.calcola``): the input columns (no cross markets, no COT, a synthetic schedule
   of macro events);
4. stage 1.4 (``s01_dati.s1_4_prezzi_costi``): prices and costs per side, reading the PUBLIC cost file
   ``data/costs_ibkr_public.json`` through ``pipeline/comune/costs_public_reader.py``;
5. stage 3 (``s03_etichette``): the chosen label cell of each family and the label checks of the stage.

Stages 4 and 5 are not run: they fit gradient-boosting models over years of labels of several markets (stage 4
uses partner markets), and on three months of a random walk they would only show that a fit of noise is noise. Their
code is exercised by the unit tests in ``pipeline/tests``.

Usage::

    python pipeline/examples/synthetic/run_example.py --out <empty folder>

The script sets the cost variables of the public pair (``RFES_COSTS_FILE``, ``RFES_COSTS_READER``) and writes the
price range of the synthetic series (``RFES_PRICE_RANGE_FILE``) into the output folder. It never touches
``RFES_DATA_ROOT`` or ``RFES_OUTPUT_ROOT``. Outputs: ``minuto.parquet``, ``input.parquet``, ``prep.parquet``,
``labels_<cell>.parquet`` and ``summary.json``.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

RADICE = Path(__file__).resolve().parents[3]
if str(RADICE) not in sys.path:                  # run as a script from anywhere: the repository root holds ``pipeline``
    sys.path.insert(0, str(RADICE))
SEME = 20261122
D0, D1 = dt.date(2023, 10, 2), dt.date(2023, 12, 29)
ROLL = dt.date(2023, 12, 8)                      # synthetic roll of the research contract ESZ3 -> ESH4
ASSET, VOCE_RICERCA, VOCE_NEGOZIATA = "ES", "ES", "MES"
NS_MIN = 60_000_000_000
DECLARATION = ("Synthetic data (seeded random walk). Demonstration that the code runs; not a result about any market. "
               "Spread = one-tick floor of the cost rule, not a measured spread.")


def imposta_costi_pubblici(cartella: Path, prezzi: np.ndarray) -> Path:
    """Point the cost variables to the public pair and write the price range of the synthetic series."""
    intervallo = {"description": "Price range of the SYNTHETIC series of this example (minimum and maximum of the "
                                 "generated prices). Not market data.",
                  "instruments": {v: {"price_min": float(np.min(prezzi)), "price_max": float(np.max(prezzi)),
                                      "source": "synthetic example, seed %d" % SEME}
                                  for v in (VOCE_RICERCA, VOCE_NEGOZIATA)}}
    p = cartella / "price_range_synthetic.json"
    p.write_text(json.dumps(intervallo, indent=1) + "\n", encoding="utf-8")
    os.environ["RFES_COSTS_FILE"] = str(RADICE / "data" / "costs_ibkr_public.json")
    os.environ["RFES_COSTS_READER"] = str(RADICE / "pipeline" / "comune" / "costs_public_reader.py")
    os.environ["RFES_PRICE_RANGE_FILE"] = str(p)
    return p


def genera(cal, tick: float, rng: np.random.Generator):
    """Bars on every open minute of the calendar grid, two research contracts and one-tick quotes of the micro."""
    from pipeline.comune.fonti import Barre, Continuo, Quote
    minuti, _etichette, _attese = cal.griglia(D0, D1)
    n = minuti.size
    passi = rng.choice([-2, -1, 0, 1, 2], size=n, p=[0.1, 0.25, 0.3, 0.25, 0.1]) * tick
    close = np.round((4300.0 + np.cumsum(passi)) / tick) * tick
    open_ = np.round(np.r_[4300.0, close[:-1]] / tick) * tick
    high = np.maximum(open_, close) + rng.choice([0, 1], size=n) * tick
    low = np.minimum(open_, close) - rng.choice([0, 1], size=n) * tick
    roll_ns = int(np.datetime64(ROLL, "ns").astype(np.int64))
    inst = np.where(minuti >= roll_ns, 2, 1).astype(np.int64)          # 1 = ESZ3, 2 = ESH4
    barre = Barre(ts=minuti.astype(np.int64), open=open_, high=high, low=low, close=close,
                  volume=rng.integers(1, 400, size=n).astype(np.int64), inst=inst)
    q_inst = np.where(minuti >= roll_ns, 12, 11).astype(np.int64)      # 11 = MESZ3, 12 = MESH4
    quote = Quote(ts=minuti.astype(np.int64), bid=close - tick, ask=close.copy(), inst=q_inst)
    giorni = [np.datetime64(D0 - dt.timedelta(days=30), "D"), np.datetime64(ROLL, "D"),
              np.datetime64(D1 + dt.timedelta(days=30), "D")]
    ricerca = Continuo(simbolo="ES.v.0", inizio=np.array(giorni[:2]), fine=np.array(giorni[1:]),
                       inst=np.array([1, 2], np.int64), sha256_dbn=("0" * 64,))
    negoziato = Continuo(simbolo="MES.v.0", inizio=np.array(giorni[:2]), fine=np.array(giorni[1:]),
                         inst=np.array([11, 12], np.int64), sha256_dbn=("0" * 64,))
    return barre, quote, ricerca, negoziato, {1: "ESZ3", 2: "ESH4"}


def eventi_sintetici(rng: np.random.Generator) -> dict:
    """A synthetic schedule of scheduled macro events: 13:30 UTC on the first Friday of each month."""
    t = []
    for mese in (10, 11, 12):
        g = dt.date(2023, mese, 1)
        while g.weekday() != 4:
            g += dt.timedelta(days=1)
        t.append(int(np.datetime64(f"{g}T13:30", "ns").astype(np.int64)))
    return {"macro": (np.array(t, np.int64), np.ones(len(t), bool))}


def esegui(cartella: Path) -> dict:
    """Run the example into ``cartella`` and return the summary written to ``summary.json``."""
    if cartella.exists() and any(cartella.iterdir()):
        raise SystemExit(f"{cartella}: the output folder must be new or empty")
    cartella.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEME)

    # The calendar and the tick come from the sealed configuration; nothing else is read yet.
    from pipeline.comune.calendario import Calendario
    from pipeline.comune.config import carica_json, CARTELLA_CONFIG
    asset_cfg = carica_json(CARTELLA_CONFIG / "asset" / f"{ASSET}.json")
    cal = Calendario.da_config(carica_json(CARTELLA_CONFIG / asset_cfg["calendario"]["file"]),
                               asset_cfg["calendario"]["gruppo"])
    tick = float(json.loads((RADICE / "data" / "costs_ibkr_public.json").read_text(encoding="utf-8"))
                 ["instruments"][VOCE_NEGOZIATA]["tick_size"])
    barre, quote, ricerca, negoziato, codici = genera(cal, tick, rng)
    imposta_costi_pubblici(cartella, np.r_[barre.low, barre.high])

    from pipeline.comune import config as C
    from pipeline.comune import costi as K
    from pipeline.comune import taglio as T
    from pipeline.s01_dati import s1_2_continui as S1
    from pipeline.s01_dati import s1_4_prezzi_costi as S14
    from pipeline.s02_ingressi import step2_input as S2
    from pipeline.s03_etichette import controlli as CT
    from pipeline.s03_etichette import dati as DA3
    from pipeline.s03_etichette import etichette as ET
    from pipeline.s03_etichette.parametri import parametri

    cfg = C.carica(ASSET)                                         # sealed config + public cost pair (seal-checked)
    taglio = T.taglio_ns(cfg.comune["taglio_utc"])
    sintesi: dict = {"declaration": DECLARATION, "seed": SEME, "window": [str(D0), str(D1)], "asset_config": ASSET,
                     "cost_file_sha256": C.sha256_file(Path(os.environ["RFES_COSTS_FILE"])), "stages": {}}

    # Stage 1.2: the continuous one-minute series.
    anticipi_nodo = cfg.attivo["bersagli_anticipo"]["pivot_righe"]
    anticipi = dict(anticipi_nodo.dati) if isinstance(anticipi_nodo, C.Nodo) else None
    r1 = S1.calcola(barre, quote, cal, D0, D1, ricerca, negoziato, codici, K.specifiche(cfg, VOCE_RICERCA),
                    K.specifiche(cfg, VOCE_NEGOZIATA), S1.Eccezioni(frozenset(), frozenset(), {}),
                    S1.Parametri.da_config(cfg), anticipi)
    p_minuto = cartella / "minuto.parquet"
    pq.write_table(r1.minuto, p_minuto)
    sintesi["stages"]["1.2"] = {"rows": r1.minuto.num_rows, "checks": len(r1.controlli),
                                "checks_passed": sum(c["esito"] == "passa" for c in r1.controlli)}

    # Stage 2: the input columns.
    cfg2 = C.Config(asset=ASSET, comune=cfg.comune,
                    attivo=C.Nodo({"asset": ASSET, "input": {"incrociati": [], "eventi": ["macro"], "cot": None}},
                                  f"{ASSET}.json (example: no cross markets, no COT)"),
                    calendario=cfg.calendario, eccezioni=cfg.eccezioni, file_letti={})
    r2 = S2.calcola(cfg2, r1.minuto, {}, eventi_sintetici(rng), None, taglio, None, S1.oscura_prezzi_dal_ns(cfg))
    pq.write_table(r2.tabella, cartella / "input.parquet")
    sintesi["stages"]["2"] = {"rows": r2.tabella.num_rows, "columns": r2.tabella.num_columns - 2,
                              "checks": len(r2.controlli), "checks_passed": sum(c["esito"] == "passa" for c in r2.controlli)}

    # Stage 1.4: prices and costs per side (public cost file, one-tick spread floor from the synthetic quotes).
    ing = S14.Ingressi3(cfg=cfg, d0=D0, d1=D1, taglio=taglio, cal=cal,
                        tariffa=K.tariffa(cfg, cfg.attivo["negoziato"]["voce_costi"]), p_minuto=p_minuto,
                        p_input=cartella / "input.parquet", p_catalogo=cartella / "catalogo.json", fonti=[])
    calc = S14.calcola_da(ing, S1.oscura_prezzi_dal_ns(cfg))
    p_prep = cartella / "prep.parquet"
    S14.scrivi_a_flusso(calc.blocchi, p_prep)
    prep = pq.read_table(p_prep, columns=["costo_lato", "mezzo_spread"])
    costo, mezzo = prep.column("costo_lato").to_numpy(), prep.column("mezzo_spread").to_numpy()
    ok = np.isfinite(costo) & np.isfinite(mezzo)
    sintesi["stages"]["1.4"] = {"rows": prep.num_rows, "checks": len(calc.controlli),
                                "checks_passed": sum(c["esito"] == "passa" for c in calc.controlli),
                                "rows_with_cost": int(ok.sum()),
                                "fee_per_side_usd": K.tariffa(cfg, VOCE_NEGOZIATA).tariffa_lato_usd,
                                "median_round_trip_bps_fee_plus_spread_floor":
                                    float(np.median(2 * (costo[ok] + mezzo[ok])) * 1e4) if ok.any() else None}

    # Stage 3: the chosen cell of each label family, with the stage's own label checks.
    p = parametri()
    mercato = p.mercato_di(ASSET)
    ctx = DA3.carica_contesto(mercato, p_prep, p.esame_dal, int(p.sezione("decisione")["passo_tavola_minuti"]))
    celle = {}
    for fam in p.famiglie_mercato(mercato):
        cella = p.scelta(fam)
        cfg_cella = ET.cfg_cella(p, cella)
        E, _info = ET.calcola_cella(ctx, cfg_cella)
        rapporto = CT.controlla_cella(p, ctx, cella, cfg_cella, E, False)
        y = np.asarray(E.y, dtype=float)
        pq.write_table(pa.table({"riga": pa.array(np.asarray(E.riga, np.int64)), "y": pa.array(y)}),
                       cartella / f"labels_{cella.nome}.parquet")
        celle[cella.nome] = {"family": fam, "decision_rows": int(y.size), "finite_labels": int(np.isfinite(y).sum()),
                             "checks_pass": bool(rapporto["passa"])}
    sintesi["stages"]["3"] = {"market": mercato, "cells": celle}
    sintesi["stages"]["4"] = sintesi["stages"]["5"] = "not run: model fits over years of several markets (see docstring)"
    (cartella / "summary.json").write_text(json.dumps(sintesi, indent=1) + "\n", encoding="utf-8")
    return sintesi


def main(argv: list[str] | None = None) -> int:
    """Command line entry point."""
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--out", required=True, type=Path, help="new or empty output folder")
    args = a.parse_args(argv)
    sintesi = esegui(args.out)
    print(json.dumps(sintesi, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
