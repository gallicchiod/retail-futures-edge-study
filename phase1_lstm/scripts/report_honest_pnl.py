#!/usr/bin/env python3
"""Rivalutazione ONESTA a costo MGC orario di un trades.json canonico.

Il motore applica il costo SOLO alla chiusura (canonical_replay.py:231:
net_pnl = gross_pnl - cost), quindi il repricing a posteriori flat→orario è
ESATTO: stesso identico risultato che avrebbe prodotto l'engine con
hourly_cost=True sugli stessi trade. Nessuna approssimazione.

Uso:
    venv/bin/python scripts/report_honest_pnl.py storage/runs/<tid>/oos/trades.json [...]
    venv/bin/python scripts/report_honest_pnl.py --all          # tutti i run
    venv/bin/python scripts/report_honest_pnl.py --flat 0.0075  # override costo flat

Strumento READ-ONLY: non scrive nulla, non tocca il motore. È il metro
ufficiale di valutazione dal gate di agosto 2026 (docs/FREEZE_FINALE_PREREG).
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from algorithm.policy.unified_edge_policy import cost_for_hour  # noqa: E402

FLAT_DEFAULT = 0.0075  # 0.0055 cost_per_trade_pct + 0.0020 slippage_pct (config SSOT)


def _load_trades(path: Path) -> list[dict]:
    """Carica trades.json (lista pura o payload {'trades': [...]}). Fail-loud."""
    data = json.loads(path.read_text(encoding="utf-8"))
    trades = data["trades"] if isinstance(data, dict) else data
    if not isinstance(trades, list):
        raise ValueError(f"{path}: formato inatteso ({type(trades).__name__})")
    return trades


def _entry_hour(trade: dict) -> int:
    """Ora UTC di entry dal campo entry_time (ISO o 'YYYY-MM-DD HH:MM:SS')."""
    et = str(trade.get("entry_time") or "")
    if len(et) < 13:
        raise ValueError(f"entry_time non parsabile: {et!r}")
    return int(et.replace(" ", "T")[11:13])


def report(paths: list[Path], flat_pct: float) -> int:
    """Stampa per ogni file il net flat vs orario, per mese. Ritorna exit code."""
    grand_flat = grand_hourly = 0.0
    grand_n = 0
    for path in paths:
        trades = _load_trades(path)
        if not trades:
            print(f"\n{path} — 0 trade, skip")
            continue
        monthly: dict[str, list[float]] = defaultdict(lambda: [0, 0.0, 0.0])
        for t in trades:
            pnl = float(t.get("pnl_pct"))
            hour = _entry_hour(t)
            honest = pnl + flat_pct - cost_for_hour(hour)
            month = str(t.get("entry_time"))[:7]
            m = monthly[month]
            m[0] += 1
            m[1] += pnl
            m[2] += honest
        tot_f = sum(m[1] for m in monthly.values())
        tot_h = sum(m[2] for m in monthly.values())
        n = sum(m[0] for m in monthly.values())
        grand_flat += tot_f
        grand_hourly += tot_h
        grand_n += n
        print(f"\n{path}")
        print(f"  {'mese':9s} {'n':>5s} {'net flat':>10s} {'net ORARIO':>11s} {'delta':>8s}")
        for month in sorted(monthly):
            cnt, f, h = monthly[month]
            print(f"  {month:9s} {cnt:5d} {f:+10.3f} {h:+11.3f} {h - f:+8.3f}")
        print(f"  {'TOTALE':9s} {n:5d} {tot_f:+10.3f} {tot_h:+11.3f} {tot_h - tot_f:+8.3f}")
    if len(paths) > 1:
        print(f"\n══ AGGREGATO {len(paths)} file: {grand_n} trade — "
              f"flat {grand_flat:+.2f} → ORARIO {grand_hourly:+.2f} "
              f"(haircut {grand_hourly - grand_flat:+.2f}) ══")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", help="trades.json da rivalutare")
    ap.add_argument("--all", action="store_true",
                    help="tutti gli storage/runs/train_*/oos/trades.json")
    ap.add_argument("--flat", type=float, default=FLAT_DEFAULT,
                    help=f"costo flat con cui i pnl sono stati calcolati (default {FLAT_DEFAULT})")
    args = ap.parse_args()
    if args.all:
        found = sorted(glob.glob("storage/runs/train_*/oos/trades.json"))
        if not found:
            raise FileNotFoundError("nessun storage/runs/train_*/oos/trades.json trovato")
        paths = [Path(p) for p in found]
    elif args.paths:
        paths = [Path(p) for p in args.paths]
    else:
        ap.error("indica dei trades.json oppure --all")
    return report(paths, args.flat)


if __name__ == "__main__":
    raise SystemExit(main())
