#!/usr/bin/env python
"""Applica il DIMENSIONAMENTO ai certificati e stampa le performance finali.

Il dimensionamento (GBM «net sizing», moltiplicatori 0,5 / 1,0 / 1,5
walk-forward) è stato validato su gold_mgc il 2026-08-01:
  equal +31,6714 → sized +44,1013 (Δ +12,43) · CI90 [+7,41, +18,07] ·
  nessun mese peggiora · null di assegnazione battuto sopra il MASSIMO di
  200 giri · LOMO tutti positivi · separazione monotona (0,5× → −0,005 ·
  1,0× → +0,006 · 1,5× → +0,061).

COSA FA (additivo, non distruttivo):
  * per ogni trade aggiunge `pnl_pct_sized = pnl_pct_net × sizing_mult`
    (il campo originale resta intatto: è la verità del trade, e il punto
    fisso continua a confrontarsi su quello);
  * per ogni run aggiunge `net_sized` accanto a `net`;
  * stampa la tabella finale per train_id e i totali dei due mondi.

NOTA OPERATIVA: applicare il dimensionamento in LIVE richiede che l'automate
sappia mandare più di 1 contratto (oggi `order_delta` è ±1 e
`instrument.max_quantity=1`). Finché non lo fa, il numero sized è la
simulazione di ciò che si otterrebbe: NON si accende `sizing.enabled` nei
config, altrimenti live ≠ sim.

Uso: venv/bin/python scripts/apply_sizing_to_certificates.py --asset gold_mgc
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    root = ROOT / ("storage/runs" if args.asset == "gold"
                   else f"storage/runs_{args.asset}")
    rows, tot_eq, tot_sz = [], 0.0, 0.0
    for p in sorted(root.glob("train_*/oos/trades.json")):
        d = json.loads(p.read_text())
        trades = d.get("trades", d) if isinstance(d, dict) else d
        if not trades:
            continue
        n_eq = n_sz = 0.0
        n_mult = 0
        for t in trades:
            pnl = float(t.get("pnl_pct_net", 0.0))
            mult = float(t.get("sizing_mult") or 1.0)
            t["pnl_pct_sized"] = round(pnl * mult, 8)
            n_eq += pnl
            n_sz += pnl * mult
            n_mult += mult != 1.0
        if isinstance(d, dict):
            d["net_sized"] = round(n_sz, 6)
            d["sizing_note"] = ("moltiplicatori GBM walk-forward; il live li "
                                "applica solo con base contratti >= 2")
        if not args.dry_run:
            tmp = p.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(d, indent=1))
            tmp.replace(p)
        rows.append((p.parent.parent.name[6:12], len(trades), n_eq, n_sz, n_mult))
        tot_eq += n_eq
        tot_sz += n_sz

    if not rows:
        print(f"nessun certificato sotto {root}")
        return 1
    print(f"\n{'mese':>8} | {'trade':>6} | {'equal':>9} | {'sized':>9} | "
          f"{'delta':>7} | mult!=1")
    print("-" * 64)
    for m, n, eq, sz, nm in rows:
        print(f"{m:>8} | {n:6d} | {eq:+9.3f} | {sz:+9.3f} | {sz-eq:+7.3f} | {nm:6d}")
    print("-" * 64)
    print(f"{'TOTALE':>8} | {sum(r[1] for r in rows):6d} | {tot_eq:+9.3f} | "
          f"{tot_sz:+9.3f} | {tot_sz-tot_eq:+7.3f} |")
    pos_eq = sum(1 for r in rows if r[2] > 0)
    pos_sz = sum(1 for r in rows if r[3] > 0)
    print(f"\nmesi positivi: equal {pos_eq}/{len(rows)} · sized {pos_sz}/{len(rows)}")
    print(f"peggiore: equal {min(r[2] for r in rows):+.3f} · "
          f"sized {min(r[3] for r in rows):+.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
