#!/usr/bin/env python
"""M4-bis.1 — does the LSTM direction head actually call direction? (gold, OOS)

The roadmap records "direction head ~50% OOS vs 63.3% for a plain logistic on the
same 34 features". That comparison came from an ad-hoc analysis with no script in
the repo, and the labels show it is not like-for-like: the head is trained on
``pivot_direction_binary`` = 1 iff the bar is a MIN pivot, 0 for MAX pivots AND for
the 73% of bars that are not pivots at all, while the reported logistic predicts the
sign of the h=10 forward return over all bars. Different targets, different
populations, different base rates.

This script measures the head on its own terms and against a null, per month:

    when the head calls MIN, does price actually rise?
    when it calls MAX, does price actually fall?

PROVENANCE IS GATED, NOT ASSUMED. The OOS frame is written by gold_live's
``_persist_oos_market_artifact`` and carries a fingerprint of the model that
produced its stored probabilities. A run whose fingerprint does not match the
sha256 of its OWN ``model/lstm_model.keras`` is REJECTED, not silently included —
that is exactly the cross-run replay the fingerprint exists to prevent. Frames with
degraded features (the FIX B condition) are rejected too.

Null baseline: the same window's all-bar mean forward return (drift). A raw number
without it means nothing — in a falling month every "short" call looks good for free.

Usage::

    venv/bin/python scripts/direction_head_diagnosis.py
    venv/bin/python scripts/direction_head_diagnosis.py --h 10 30 60
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

LOG = logging.getLogger("dir_diag")
ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "storage/runs"
WHITELIST = ROOT / "config/lstm_feature_whitelist.json"

GOLD_RUNS = [
    "train_20251001_000000", "train_20251101_000000", "train_20251201_000000",
    "train_20260101_000000", "train_20260201_000000", "train_20260301_000000",
    "train_20260401_000000", "train_20260501_000000", "train_20260601_000000",
]
CORE_FEATURES = ["ma_20", "rsi", "macd", "atr", "bb_upper"]
NAN_REJECT = 0.50          # FIX B threshold in gold_live
DIR_CLASSES = {1: "calls_1", 2: "calls_2"}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_provenance(train_id: str) -> tuple[bool, str]:
    """The OOS frame's stored probs must come from THIS run's own model."""
    run = RUNS / train_id
    fp_file = run / "oos/gold_data_oos_upto_now.fingerprint.json"
    model = run / "model/lstm_model.keras"
    if not fp_file.exists():
        return False, "no fingerprint file"
    if not model.exists():
        return False, "no lstm_model.keras"
    recorded = json.loads(fp_file.read_text()).get("model_fingerprint", "")
    actual = sha256_file(model)
    if recorded != actual:
        return False, f"fingerprint mismatch (frame={recorded[:12]} model={actual[:12]})"
    return True, "ok"


def check_features(df: pd.DataFrame) -> tuple[bool, str]:
    """Reject frames persisted with degraded core features (FIX B condition)."""
    present = [c for c in CORE_FEATURES if c in df.columns]
    if not present:
        return False, "no core features in frame"
    degraded = [c for c in present
                if float(pd.to_numeric(df[c], errors="coerce").isna().mean()) > NAN_REJECT]
    if len(degraded) >= 3:
        return False, f"{len(degraded)}/{len(present)} core features >50% NaN: {degraded}"
    return True, "ok"


def measure_run(train_id: str, horizons: list[int]) -> Optional[dict[str, Any]]:
    """Realized forward move conditional on the head's directional call."""
    ok, why = check_provenance(train_id)
    if not ok:
        LOG.warning("REJECT %s — %s", train_id, why)
        return None

    frame = RUNS / train_id / "oos/gold_data_oos_upto_now.csv"
    if not frame.exists():
        LOG.warning("REJECT %s — no OOS frame", train_id)
        return None

    cols = pd.read_csv(frame, nrows=0).columns.tolist()
    need = {"timestamp", "close", "lstm_direction_pred"}
    if not need.issubset(cols):
        LOG.warning("REJECT %s — frame missing %s", train_id, need - set(cols))
        return None
    want = need | set(CORE_FEATURES)
    df = pd.read_csv(frame, usecols=lambda c: c in want)

    ok, why = check_features(df)
    if not ok:
        LOG.warning("REJECT %s — %s", train_id, why)
        return None

    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    df = df.dropna(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
    close = pd.to_numeric(df["close"], errors="coerce")
    calls = pd.to_numeric(df["lstm_direction_pred"], errors="coerce")

    out: dict[str, Any] = {
        "train_id": train_id,
        "bars": int(len(df)),
        "window": [str(df["timestamp"].iloc[0]), str(df["timestamp"].iloc[-1])],
        "call_counts": {str(k): int((calls == k).sum()) for k in (0, 1, 2)},
        "horizons": {},
    }

    for h in horizons:
        fwd = (close.shift(-h) / close - 1.0) * 100.0     # percent
        valid = fwd.notna()
        drift = float(fwd[valid].mean())                  # null: all bars, same window
        cell: dict[str, Any] = {"drift_all_bars_pct": round(drift, 6)}
        for k, name in DIR_CLASSES.items():
            m = valid & (calls == k)
            n = int(m.sum())
            if n == 0:
                cell[name] = {"n": 0}
                continue
            mean = float(fwd[m].mean())
            cell[name] = {
                "n": n,
                "fwd_mean_pct": round(mean, 6),
                "vs_drift_pct": round(mean - drift, 6),
                "frac_up": round(float((fwd[m] > 0).mean()), 4),
            }
        # separation: does calling 1 vs 2 produce different outcomes at all?
        a, b = cell.get("calls_1", {}), cell.get("calls_2", {})
        if a.get("n") and b.get("n"):
            cell["separation_pct"] = round(a["fwd_mean_pct"] - b["fwd_mean_pct"], 6)
        out["horizons"][str(h)] = cell
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Diagnose the LSTM direction head OOS (M4-bis.1)")
    ap.add_argument("--h", type=int, nargs="+", default=[10, 30, 60])
    ap.add_argument("--runs", nargs="*", default=GOLD_RUNS)
    ap.add_argument("--out", default="storage/research/direction_head/oos_calls.json")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    results = [r for r in (measure_run(t, args.h) for t in args.runs) if r]
    if not results:
        LOG.error("no run passed the provenance/feature gates — nothing measured")
        return 2

    print(f"\n{len(results)}/{len(args.runs)} run passed provenance + feature gates\n")
    for h in args.h:
        print(f"=== h={h} bars — realized forward move by the head's call (percent) ===")
        print(f"{'run':<24} {'drift':>9} {'call=1 n':>9} {'call=1':>9} {'vs drift':>9} "
              f"{'call=2 n':>9} {'call=2':>9} {'vs drift':>9} {'sep':>9}")
        agg1, agg2, aggd = [], [], []
        for r in results:
            c = r["horizons"][str(h)]
            a, b = c.get("calls_1", {}), c.get("calls_2", {})
            if not (a.get("n") and b.get("n")):
                continue
            print(f"{r['train_id']:<24} {c['drift_all_bars_pct']:>9.5f} {a['n']:>9} "
                  f"{a['fwd_mean_pct']:>9.5f} {a['vs_drift_pct']:>+9.5f} {b['n']:>9} "
                  f"{b['fwd_mean_pct']:>9.5f} {b['vs_drift_pct']:>+9.5f} {c['separation_pct']:>+9.5f}")
            agg1.append(a["vs_drift_pct"]); agg2.append(b["vs_drift_pct"]); aggd.append(c["separation_pct"])
        if aggd:
            print(f"{'MEDIAN':<24} {'':>9} {'':>9} {'':>9} {np.median(agg1):>+9.5f} "
                  f"{'':>9} {'':>9} {np.median(agg2):>+9.5f} {np.median(aggd):>+9.5f}")
            pos = sum(1 for d in aggd if d > 0)
            print(f"  separation > 0 in {pos}/{len(aggd)} months "
                  f"(if the head calls direction, call=1 should beat call=2 consistently)\n")

    p = ROOT / args.out
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(results, indent=2))
    LOG.info("written %s", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
