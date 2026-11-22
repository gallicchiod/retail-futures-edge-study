#!/usr/bin/env python3
"""NULL TEST — how much Profit Factor does this sweep manufacture from pure noise?

Motivation (2026-07-25): every verdict so far ("PF 2.1 works", "PF 1.37 is weak")
was interpreted without a baseline. Without knowing what the SAME sweep produces on
data with NO predictive content, any PF is a Rorschach test — and this project has
already retracted three "edges" found that way.

Method (permutation test, the signal->future link is the ONLY thing destroyed):
  - keep the real bars, real costs, real execution engine, real 1296-config grid
  - shuffle the signal TIMESTAMPS within each month (same count, same side mix,
    same probability values — only their alignment with future prices is randomised)
  - run the identical sweep and record the winner's PF / net
  - repeat N times -> null distribution of "best PF findable by selection alone"

Reading it: if the real PF sits inside the null distribution, it is selection noise,
full stop — no market theory needed. If it sits clearly above, the edge is real and
its size is (real - null).

Usage: venv/bin/python scripts/null_test_sweep.py <asset> [n_rounds]
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from canonical_replay_engine import (  # noqa: E402
    load_all_months, make_best_config, replay_month, _asset_months,
)
import elite_sweep_engine_v1 as ese  # noqa: E402


def shuffled_months(loaded: dict, rng: np.random.Generator) -> dict:
    """Return a copy of the loaded months with signal timestamps permuted.

    Signals keep their side and probabilities; only WHEN they fire is randomised,
    drawn from the same month's tradable bar timestamps. This destroys any relation
    to future prices while preserving count, side mix and probability distribution.
    """
    import copy
    out = {}
    for label, m in loaded.items():
        m2 = copy.copy(m)
        sig = m.signals.copy()
        bar_ts = pd.to_datetime(m.bars["timestamp"], utc=True)
        # keep away from the very end so a trade still has room to resolve
        pool = bar_ts.iloc[: max(len(bar_ts) - 400, 1)].to_numpy()
        new_ts = rng.choice(pool, size=len(sig), replace=False)
        sig["timestamp"] = pd.to_datetime(pd.Series(new_ts), utc=True).values
        sig = sig.sort_values("timestamp").reset_index(drop=True)
        sig["hour"] = pd.to_datetime(sig["timestamp"], utc=True).dt.hour
        m2.signals = sig
        out[label] = m2
    return out


def best_over_grid(months: dict, asset: str, exec_overrides: dict) -> dict | None:
    # "quick" grid (400 configs) instead of "extended" (1296): the null distribution only
    # needs the SAME search space as the real reference it is compared against, and
    # 1296 configs x N rounds is hours of replay. Both sides use the identical grid.
    mode = "quick"
    grid = ese._build_grid(mode) if asset == "gold" else ese._build_grid_generic(mode, asset)
    best = None
    for pb, ps, fb, fs in grid:
        bc = make_best_config(pb, ps, fb, fs, **exec_overrides)
        row = ese.evaluate_config(months, bc)
        if row is None or row["n_total"] < 20:
            continue
        if best is None or row["elite_score"] > best["elite_score"]:
            best = row
    return best


def main() -> int:
    asset = sys.argv[1] if len(sys.argv) > 1 else "sp500"
    n_rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 10

    loaded = load_all_months(asset=asset)
    if not loaded:
        print(f"❌ nessun universo per {asset}"); return 1
    print(f"NULL TEST — asset={asset}, mesi={list(loaded)}, giri={n_rounds}")

    # Execution params: use the same ones the real sweep settled on, so the ONLY
    # difference between real and null is the signal/future alignment.
    exec_ov = ({} if asset == "gold" else
               dict(sl_atr_mult=0.8, tp_atr_mult=1.5, time_stop_bars=30, min_gap_bars=80))

    real = best_over_grid(loaded, asset, exec_ov)
    if real is None:
        print("❌ nessuna config valida sui dati reali"); return 1
    print(f"\nREALE  : PF={real['overall_pf']:.3f}  net={real['overall_net']:+.2f}%  n={real['n_total']}")

    pfs, nets = [], []
    for i in range(n_rounds):
        rng = np.random.default_rng(1000 + i)   # seeded: reproducible
        b = best_over_grid(shuffled_months(loaded, rng), asset, exec_ov)
        if b is None:
            print(f"  giro {i+1}: nessuna config valida"); continue
        pfs.append(b["overall_pf"]); nets.append(b["overall_net"])
        print(f"  giro {i+1}: PF={b['overall_pf']:.3f} net={b['overall_net']:+.2f}% n={b['n_total']}", flush=True)

    if not pfs:
        print("❌ nessun risultato nullo"); return 1
    pfs, nets = np.array(pfs), np.array(nets)
    p_pf = float((pfs >= real["overall_pf"]).mean())
    p_net = float((nets >= real["overall_net"]).mean())
    print(f"\n{'='*70}")
    print(f"DISTRIBUZIONE NULLA ({len(pfs)} giri) — PF che lo sweep trova nel RUMORE")
    print(f"  PF  : mediana {np.median(pfs):.3f}  min {pfs.min():.3f}  max {pfs.max():.3f}")
    print(f"  net%: mediana {np.median(nets):+.2f}  min {nets.min():+.2f}  max {nets.max():+.2f}")
    print(f"\n  REALE PF {real['overall_pf']:.3f}  ->  p = {p_pf:.2f}  "
          f"(quota di giri casuali che fanno ALMENO altrettanto)")
    print(f"  REALE net {real['overall_net']:+.2f}% ->  p = {p_net:.2f}")
    print(f"\n  VERDETTO: ", end="")
    if p_pf >= 0.20:
        print("il risultato reale è DENTRO il rumore di selezione — nessun edge dimostrato.")
    elif p_pf >= 0.05:
        print("il risultato reale è al margine del rumore — non conclusivo.")
    else:
        print("il risultato reale è FUORI dal rumore di selezione — edge reale da quantificare.")
    print(f"{'='*70}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
