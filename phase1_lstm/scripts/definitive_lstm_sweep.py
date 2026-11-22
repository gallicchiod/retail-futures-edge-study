#!/usr/bin/env python3
"""
definitive_lstm_sweep.py — SKELETON (design 2026-07-10)

Rigorous, walk-forward, OOS-validated, DETERMINISTIC sweep to freeze the definitive
top LSTM constants once. See docs/DEFINITIVE_LSTM_SWEEP.md for the full rationale.

Key differences vs the elite's sweep_labeling / sweep_lstm_pre (which produced the
non-reproducible +51.28):
  1) Selection on a HELD-OUT IS-validation split, NOT full IS  -> no IS-mirage.
  2) Selection by a NET-ALIGNED metric (validation net), compared against the legacy
     direction_first (corr -0.80 with net) and pivot_time (+0.523).
  3) Walk-forward, deterministic (single-thread + fixed seed) -> re-runnable, byte-stable.
  4) The OOS month is a CLEAN test, never used in selection.

STATUS: skeleton. Heavy ops (train / predict / oos) are wrappers to be wired into the
existing pipeline (gold_train / gold_live). Review the design before filling them in.
"""
from __future__ import annotations
import itertools
import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional

# --------------------------------------------------------------------------- #
# Determinism (must match gold_train.py)
# --------------------------------------------------------------------------- #
import os
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
os.environ.setdefault("TF_DETERMINISTIC_OPS", "1")
os.environ.setdefault("PYTHONHASHSEED", "0")
os.environ.setdefault("TF_NUM_INTEROP_THREADS", "1")
os.environ.setdefault("TF_NUM_INTRAOP_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

ELITE_BACKUP = "storage/freeze/ELITE_FULL_BACKUP_20260703_100954"

# Walk-forward months (OOS = each month; IS = prior data). Jul25 -> Jun26.
MONTHS = [
    ("2025-07-01", "train_20250701_000000"), ("2025-08-01", "train_20250801_000000"),
    ("2025-09-01", "train_20250901_000000"), ("2025-10-01", "train_20251001_000000"),
    ("2025-11-01", "train_20251101_000000"), ("2025-12-01", "train_20251201_000000"),
    ("2026-01-01", "train_20260101_000000"), ("2026-02-01", "train_20260201_000000"),
    ("2026-03-01", "train_20260301_000000"), ("2026-04-01", "train_20260401_000000"),
    ("2026-05-01", "train_20260501_000000"), ("2026-06-01", "train_20260601_000000"),
]


# --------------------------------------------------------------------------- #
# Grid — the constants to sweep (see doc §2). Start FOCUSED; expand only if needed.
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class GridPoint:
    # [A] labeling
    atr_period: int
    min_bars_between_pivots: int
    min_diff_ratio: float
    # [B] LSTM hyperparams
    learning_rate: float
    direction_max_dist: float
    # [C] loss-weighting (optional 2nd pass; keep at default in pass 1)
    direction_positive_weight: float = 2.0


def build_grid() -> list[GridPoint]:
    """Focused grid: [A] small x [B] the 24 trial combos. [C] fixed in pass 1."""
    atr_min = [(14, 30, 0.006), (11, 24, 0.005), (8, 22, 0.0055)]     # A (small)
    lrs = [1e-4, 2e-4, 4e-4, 7e-4, 1e-3]                              # B.lr
    dists = [1.5, 2.0, 2.5, 3.0, 3.5]                                 # B.dist
    grid = []
    for (ap, mb, md), lr, dist in itertools.product(atr_min, lrs, dists):
        grid.append(GridPoint(ap, mb, md, lr, dist))
    return grid


# Selection metrics to COMPARE (doc §3). val-net is the target; the others are baselines.
SELECTION_METRICS = ["val_net", "direction_first", "pivot_time"]


# --------------------------------------------------------------------------- #
# Integration points (WRAPPERS — to wire into gold_train / gold_live).
# Each must be DETERMINISTIC given the same inputs.
# --------------------------------------------------------------------------- #
def prepare_labels(train_id: str, end_date: str, gp: GridPoint) -> Path:
    """Regenerate 2_features/3_labels for `train_id` with gp's labeling constants.
    TODO: set config.labelling {atr_period,min_bars_between_pivots,min_diff_ratio} = gp,
    sweep_labeling=False, then run gold_train steps calculate_features+generate_labels."""
    raise NotImplementedError


def is_train_val_split(labels_csv: Path, val_frac: float = 0.2):
    """Chronological split of the IS labels into (train, val). No shuffle -> no leakage."""
    raise NotImplementedError


def train_lstm(train_df, gp: GridPoint, seed: int = 42):
    """Train one LSTM deterministically with gp's hyperparams + loss weights.
    TODO: wrap algorithm/lstm training with fixed seed, single-thread."""
    raise NotImplementedError


def score_validation(model, val_df, metric: str) -> float:
    """Score the trained model on IS-val by `metric`:
      - 'val_net'          : run the FROZEN policy on val predictions -> sum pnl_pct
      - 'direction_first'  : val_direction_dual_w_acc (legacy baseline)
      - 'pivot_time'       : val_pivot_time_bucket_w_acc (baseline)
    val_net is the net-aligned target; the others are for comparison only."""
    raise NotImplementedError


def run_oos(train_id: str, model) -> dict:
    """Clean OOS test on the held-out month via the real simulator (gold_live --simulator).
    Returns {'net': float, 'trades': int, 'wr': float}. The ONLY honest number."""
    raise NotImplementedError


# --------------------------------------------------------------------------- #
# Orchestration
# --------------------------------------------------------------------------- #
def run_month(end_date: str, train_id: str, grid: list[GridPoint]) -> dict:
    """Walk-forward for one month: sweep grid, select per metric on IS-val, OOS test."""
    results = {"train_id": train_id, "per_metric": {}}
    trained: dict[GridPoint, object] = {}
    val_scores: dict[str, dict[GridPoint, float]] = {m: {} for m in SELECTION_METRICS}

    for gp in grid:
        prepare_labels(train_id, end_date, gp)
        labels = Path(f"storage/runs/{train_id}/3_labels.csv")
        tr, va = is_train_val_split(labels)
        model = train_lstm(tr, gp)
        trained[gp] = model
        for m in SELECTION_METRICS:
            val_scores[m][gp] = score_validation(model, va, m)

    # For each selection metric: pick the best-on-val gp, then OOS-test it (clean).
    for m in SELECTION_METRICS:
        best_gp = max(val_scores[m], key=val_scores[m].get)
        oos = run_oos(train_id, trained[best_gp])
        results["per_metric"][m] = {"selected": asdict(best_gp),
                                    "val_score": val_scores[m][best_gp], "oos": oos}
    return results


def main():
    grid = build_grid()
    print(f"grid size = {len(grid)} points x {len(MONTHS)} months "
          f"x {len(SELECTION_METRICS)} selection metrics")
    all_results = []
    for end_date, train_id in MONTHS:
        all_results.append(run_month(end_date, train_id, grid))
        # persist incrementally
        Path("storage/research/definitive_sweep").mkdir(parents=True, exist_ok=True)
        json.dump(all_results, open("storage/research/definitive_sweep/results.json", "w"), indent=2)

    # AGGREGATE: which selection metric maximizes total OOS net? Is a single (A,B,C)
    # combo robustly best across months? -> that is the definitive frozen constant set.
    # TODO: aggregation + report into docs/DEFINITIVE_LSTM_SWEEP.md §6.


if __name__ == "__main__":
    main()
