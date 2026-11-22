#!/usr/bin/env python
"""Validazione della soglia walk-forward su lstm_score (keep=0,6 PRE-REGISTRATO).

SUPERSEDED (2026-07-30): lo schema prev-month qui validato (+9,71) è stato battuto
al replay dalla soglia ROLLING sui segnali (P-ROLL W=200: +12,65 · peggiore −2,36),
ora integrata nel motore come `edge_filters.score_roll_*` (parità 12/12 vs
storage/research/signal_complete/gold_mgc/sel_star_ledger/). Questo script resta
come record della validazione P-BASE, non è più il candidato di adozione.

La milestone 2026-07-29 ha misurato la soglia SUL LEDGER (togliendo i trade sotto
soglia a posteriori): MGC −0,90 → +15,09. Ma togliere un trade a posteriori NON e'
cio' che farebbe il motore: un segnale scartato libera lo slot del min_gap per il
segnale successivo, quindi l'insieme dei trade cambia. Questa validazione filtra i
SEGNALI PRIMA del replay — come farebbe il gate reale — e rigioca col motore onesto.

Walk-forward puro: la soglia del mese M = quantile(1-keep) degli lstm_score dei
trade del ledger onesto del mese M-1. Il primo mese resta senza soglia (nessuno
storico). keep=0,6 e' PRE-REGISTRATO dalla milestone: non si ri-ottimizza qui.

Output: storage/research/wf_score_threshold/validation_<asset>.json
Nessuna scrittura in storage/runs*.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

KEEP = 0.60          # pre-registrato (milestone 2026-07-29) — NON toccare qui
LEDGER = ROOT / "storage/research/honest_ledger"
OUT = ROOT / "storage/research/wf_score_threshold"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", default="gold_mgc")
    args = ap.parse_args()

    from sweep_atr_params_mgc import MonthReplay, runs_root, net_of
    from algorithm.engine.canonical_replay import run_canonical_replay

    if args.asset != "gold":
        from algorithm.assets.asset_config import load_asset_config
        from algorithm.storage.artifact_resolver import set_active_runs_root
        acfg = load_asset_config(args.asset)
        set_active_runs_root((acfg.get("paths") or {}).get("runs_root"))

    root = runs_root(args.asset)
    months = sorted(d for d in root.glob("train_*") if (d / "oos" / "trades.json").exists())

    prev_scores: np.ndarray | None = None
    rows = []
    print(f"{'mese':8}{'soglia':>9}{'trade':>7}{'baseline':>11}{'con soglia':>12}{'delta':>9}")
    print("-" * 58)
    for run in months:
        mr = MonthReplay(args.asset, run)
        mr.run_rel = str(run.relative_to(ROOT))
        base_net = mr.baseline_net
        base_n = len(mr.baseline_trades)

        if prev_scores is not None and len(prev_scores) >= 30:
            thr = float(np.quantile(prev_scores, 1.0 - KEEP))
            df = mr.df_ann
            sc = pd.to_numeric(df.get("lstm_score"), errors="coerce")
            # filtra i SEGNALI: sotto soglia il segnale non esiste — il replay
            # ricalcola tutto (min_gap incluso) sull'insieme ridotto.
            sig = df[(df.get("signal", 0) != 0)]
            keep_mask = pd.to_numeric(sig["lstm_score"], errors="coerce") >= thr
            sig_kept = sig[keep_mask.fillna(False)]
            bt, st = run_canonical_replay(mr.df_ann, mr.buy_cfg, mr.sell_cfg,
                                          signals_df=sig_kept)
            trades = list(bt) + list(st)
            net = net_of(trades)
            note = f"{thr:>9.4f}"
        else:
            trades = mr.baseline_trades
            net, thr = base_net, None
            note = f"{'—':>9}"

        rows.append({"tid": run.name, "threshold": thr, "n_base": base_n,
                     "n_kept": len(trades), "net_base": base_net, "net_thr": net})
        print(f"{run.name[6:12]:8}{note}{len(trades):>7}{base_net:>+11.3f}{net:>+12.3f}"
              f"{net - base_net:>+9.3f}", flush=True)

        # walk-forward: gli score del mese CORRENTE (ledger onesto, non filtrato)
        # alimentano la soglia del mese successivo.
        led = LEDGER / args.asset / f"{run.name}.json"
        if led.exists():
            lt = json.loads(led.read_text())["trades"]
            prev_scores = np.array([float(t.get("lstm_score") or 0.0) for t in lt])

    print("-" * 58)
    tb = sum(r["net_base"] for r in rows); tt = sum(r["net_thr"] for r in rows)
    pb = sum(r["net_base"] > 0 for r in rows); pt = sum(r["net_thr"] > 0 for r in rows)
    wb = min(r["net_base"] for r in rows); wt = min(r["net_thr"] for r in rows)
    print(f"{'TOTALE':8}{'':>9}{'':>7}{tb:>+11.3f}{tt:>+12.3f}{tt-tb:>+9.3f}")
    print(f"{'mesi pos':8}{'':>9}{'':>7}{pb:>10}/{len(rows)}{pt:>11}/{len(rows)}")
    print(f"{'peggiore':8}{'':>9}{'':>7}{wb:>+11.3f}{wt:>+12.3f}")
    c1, c2, c3 = tt > tb, pt >= pb, wt >= wb
    print(f"\ncriteri: totale {'✅' if c1 else '❌'} · mesi pos {'✅' if c2 else '❌'}"
          f" · peggiore {'✅' if c3 else '❌'}")
    print(f"VERDETTO: {'ADOTTABILE' if (c1 and c2 and c3) else 'NON adottabile'}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"validation_{args.asset}.json").write_text(json.dumps(
        {"asset": args.asset, "keep": KEEP, "months": rows,
         "total_base": tb, "total_thr": tt,
         "verdict_adoptable": bool(c1 and c2 and c3)}, indent=1))
    print(f"scritto: storage/research/wf_score_threshold/validation_{args.asset}.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
