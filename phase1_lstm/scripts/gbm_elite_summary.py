#!/usr/bin/env python
"""Consolida gli esperimenti del laboratorio GBM in tabelle di verdetto.

Legge `storage/research/gbm_elite/<asset>/*.json` e stampa, per ogni
esperimento, le varianti ordinate col confronto contro l'incumbent secondo il
cancello §5.4 della delega: totale ≥ **e** mesi positivi ≥ **e** mese peggiore ≥.
Due su tre non basta.

Uso:
    venv/bin/python scripts/gbm_elite_summary.py --asset gold_mgc
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Incumbent misurato sulla macchina di produzione (ancora bit-identica ai
# certificati): selezione keep=0,6 W=75 + uscita graduata 0,30:3 · 0,55:4.
INCUMBENT = {"total": 33.7232, "pos": 10, "worst": -2.0330}
SELECTION_ONLY = {"total": 16.8674, "pos": 7, "worst": -2.0330}


def dominates(r: dict, base: dict) -> bool:
    return (r["total"] >= base["total"] and r["pos"] >= base["pos"]
            and r["worst"] >= base["worst"] - 1e-9)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--top", type=int, default=8)
    args = ap.parse_args()
    d = ROOT / f"storage/research/gbm_elite/{args.asset}"

    print(f"INCUMBENT  {INCUMBENT['total']:+9.4f} · {INCUMBENT['pos']}/12 · "
          f"{INCUMBENT['worst']:+.4f}   (selezione + uscita graduata)")
    print(f"SOLA SELEZ.{SELECTION_ONLY['total']:+9.4f} · "
          f"{SELECTION_ONLY['pos']}/12 · {SELECTION_ONLY['worst']:+.4f}\n")

    for p in sorted(d.glob("*.json")):
        if p.stem in ("sizing_causal_gate", "sizing_by_p"):
            continue
        rows = json.loads(p.read_text())
        if not isinstance(rows, list):
            continue
        rows = sorted(rows, key=lambda r: -r["total"])
        n_dom = sum(dominates(r, INCUMBENT) for r in rows)
        print(f"── {p.stem}  ({len(rows)} varianti · "
              f"{n_dom} dominano l'incumbent)")
        for r in rows[:args.top]:
            mark = "DOMINA" if dominates(r, INCUMBENT) else ""
            print(f"   {r['label']:44} {r['total']:+9.4f} · {r['pos']:2}/12 · "
                  f"{r['worst']:+8.4f} · {r['n_trades']:5}t "
                  f"{'Δ%+.2f' % (r['total'] - INCUMBENT['total'])}  {mark}")
        print()

    nz = d / "null_x3.json"
    if nz.exists():
        import numpy as np
        vals = [r["total"] for r in json.loads(nz.read_text())]
        print(f"NULL di assegnazione (uscita graduata, {len(vals)} giri): "
              f"mediana {np.median(vals):+.3f} · p95 "
              f"{np.quantile(vals, 0.95):+.3f} · max {max(vals):+.3f}")
        print(f"  osservato {INCUMBENT['total']:+.3f} → "
              f"{'BATTUTO' if INCUMBENT['total'] > np.quantile(vals, 0.95) else 'NON battuto'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
