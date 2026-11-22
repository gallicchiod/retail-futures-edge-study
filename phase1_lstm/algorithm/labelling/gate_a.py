"""Gate A — Label Quality QC (reusable module).

This is the pipeline-grade version of the checks implemented in scripts/qc_labels_gate_a.py.
It is intentionally derivative-only: it inspects labels/diagnostics but does not modify them.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np
import pandas as pd


@dataclass
class GateAResult:
    ok: bool
    details: Dict[str, object]


def _pivot_present(df: pd.DataFrame) -> np.ndarray:
    # Prefer explicit hard pivots when available. `label_numeric` can be a derived/filtered target
    # and may undercount pivots, causing false Gate A density failures.
    if ('is_min' in df.columns) or ('is_max' in df.columns):
        is_min = pd.to_numeric(df.get('is_min', 0), errors='coerce').fillna(0).astype(int).to_numpy() == 1
        is_max = pd.to_numeric(df.get('is_max', 0), errors='coerce').fillna(0).astype(int).to_numpy() == 1
        return is_min | is_max
    if 'label_numeric' in df.columns:
        ln = pd.to_numeric(df['label_numeric'], errors='coerce').fillna(0).astype(int).to_numpy()
        return ln != 0
    is_min = pd.to_numeric(df.get('is_min', 0), errors='coerce').fillna(0).astype(int).to_numpy() == 1
    is_max = pd.to_numeric(df.get('is_max', 0), errors='coerce').fillna(0).astype(int).to_numpy() == 1
    return is_min | is_max


def _pivot_sign(df: pd.DataFrame) -> np.ndarray:
    # Same preference as _pivot_present: use hard pivots if present.
    if ('is_min' in df.columns) or ('is_max' in df.columns):
        is_min = pd.to_numeric(df.get('is_min', 0), errors='coerce').fillna(0).astype(int).to_numpy() == 1
        is_max = pd.to_numeric(df.get('is_max', 0), errors='coerce').fillna(0).astype(int).to_numpy() == 1
        return np.where(is_min, 1, np.where(is_max, -1, 0)).astype(int)
    if 'label_numeric' in df.columns:
        return pd.to_numeric(df['label_numeric'], errors='coerce').fillna(0).astype(int).to_numpy()
    is_min = pd.to_numeric(df.get('is_min', 0), errors='coerce').fillna(0).astype(int).to_numpy() == 1
    is_max = pd.to_numeric(df.get('is_max', 0), errors='coerce').fillna(0).astype(int).to_numpy() == 1
    return np.where(is_min, 1, np.where(is_max, -1, 0)).astype(int)


def _forward_rolling_max_min(close: np.ndarray, horizon: int) -> Tuple[np.ndarray, np.ndarray]:
    """Return future_max and future_min over next `horizon` bars excluding current bar."""
    s = pd.Series(close.astype(float))
    future = s.shift(-1)
    future_max = future.iloc[::-1].rolling(window=horizon, min_periods=1).max().iloc[::-1].to_numpy()
    future_min = future.iloc[::-1].rolling(window=horizon, min_periods=1).min().iloc[::-1].to_numpy()
    return future_max, future_min


def gate_a(
    df: pd.DataFrame,
    *,
    horizon: int = 60,
    density_lo: float = 0.15,
    density_hi: float = 0.45,
    strong_min_rate: float = 0.70,
    max_same_direction_run: int = 4,
) -> GateAResult:
    """Compute Gate A pass/fail + diagnostics."""
    details: Dict[str, object] = {}

    if df is None or df.empty:
        return GateAResult(ok=False, details={'error': 'empty_df'})

    piv = _pivot_present(df)
    n = int(len(df))
    n_piv = int(np.sum(piv))
    density_pct = (n_piv / n * 100.0) if n else float('nan')
    details['pivot_density_pct'] = float(density_pct)
    density_ok = (density_pct >= density_lo) and (density_pct <= density_hi)

    # Tier-based densities
    if 'pivot_quality_tier' in df.columns:
        tier = pd.to_numeric(df['pivot_quality_tier'], errors='coerce').fillna(0).astype(int).to_numpy()
    else:
        tier = np.zeros(n, dtype=int)
    details['density_medium_plus_pct'] = float(np.mean((tier >= 2) & piv) * 100.0) if n else float('nan')
    details['density_strong_pct'] = float(np.mean((tier >= 3) & piv) * 100.0) if n else float('nan')

    # Strong pivot success: >= 1 ATR move within horizon in expected direction
    strong = piv & (tier >= 3)
    n_strong = int(np.sum(strong))

    close = pd.to_numeric(df.get('close', np.nan), errors='coerce').to_numpy(dtype=float)
    atr = pd.to_numeric(df.get('atr', np.nan), errors='coerce').to_numpy(dtype=float)
    sign = _pivot_sign(df)

    future_max, future_min = _forward_rolling_max_min(close, horizon=horizon)

    ok_up = strong & (sign == 1) & np.isfinite(close) & np.isfinite(atr) & np.isfinite(future_max) & (future_max >= (close + atr))
    ok_down = strong & (sign == -1) & np.isfinite(close) & np.isfinite(atr) & np.isfinite(future_min) & (future_min <= (close - atr))

    strong_ok = ok_up | ok_down
    strong_ok_rate = (float(np.sum(strong_ok)) / n_strong) if n_strong else float('nan')
    details['strong_pivots'] = int(n_strong)
    details['strong_pivots_ok_rate'] = float(strong_ok_rate) if np.isfinite(strong_ok_rate) else float('nan')
    strong_ok_pass = (n_strong == 0) or (strong_ok_rate >= strong_min_rate)

    # Run-length: consecutive pivots with same sign
    piv_signs = sign[piv]
    max_run = 0
    cur = 0
    last = 0
    for v in piv_signs:
        if v == 0:
            continue
        if v == last:
            cur += 1
        else:
            cur = 1
            last = v
        max_run = max(max_run, cur)
    details['max_same_direction_pivot_run'] = int(max_run)
    run_ok = max_run <= int(max_same_direction_run)

    details['PASS_density'] = bool(density_ok)
    details['PASS_strong_move_rate'] = bool(strong_ok_pass)
    details['PASS_run_length'] = bool(run_ok)

    ok = bool(density_ok and strong_ok_pass and run_ok)
    return GateAResult(ok=ok, details=details)
