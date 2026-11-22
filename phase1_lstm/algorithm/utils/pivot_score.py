from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd


def standardize_pivot_score(
    df: pd.DataFrame,
    *,
    prob_col: str = "lstm_pivot_prob",
    out_col: str = "pivot_score",
    overwrite: bool = True,
    clip_lo: float = 0.0,
    clip_hi: float = 1.0,
    composite: bool = True,
) -> pd.DataFrame:
    """Standardize ``pivot_score`` to a composite definition.

    Composite definition (``composite=True``, default):
      pivot_score := weighted combination of pivot_prob, quality_tier,
      and direction confidence — clipped to [0, 1].

    Weights (normalised to sum=1):
      * pivot_prob        0.50   (raw LSTM probability)
      * quality_tier_norm 0.30   (pivot_quality_tier / max_tier, 0-1)
      * dir_confidence    0.20   (max direction class probability, 0-1)

    When ``composite=False`` the legacy behaviour is preserved:
      pivot_score := clip(to_float(lstm_pivot_prob), [0, 1])

    If ``prob_col`` is missing, this function leaves ``out_col`` unchanged
    unless ``out_col`` is missing (in which case it creates a zero-filled column).
    """
    if df is None or len(df) == 0:
        return df

    if prob_col not in df.columns:
        if out_col not in df.columns:
            df = df.copy()
            df[out_col] = np.zeros(len(df), dtype=float)
        return df

    n = len(df)
    pp = pd.to_numeric(df[prob_col], errors="coerce").fillna(0.0).to_numpy(dtype=float)
    if clip_lo is not None or clip_hi is not None:
        lo = float(clip_lo) if clip_lo is not None else -np.inf
        hi = float(clip_hi) if clip_hi is not None else np.inf
        pp = np.clip(pp, lo, hi)

    if composite:
        # --- quality_tier component (0-1) ---
        qt = np.zeros(n, dtype=float)
        for col in ("pivot_quality_tier", "pivot_quality_tier_pred"):
            if col in df.columns:
                qt = pd.to_numeric(df[col], errors="coerce").fillna(0.0).to_numpy(dtype=float)
                break
        qt_max = max(float(np.nanmax(qt)) if n else 0.0, 1.0)
        denom = 3.0 if qt_max > 2.0 else max(2.0, qt_max)
        quality_norm = np.clip(qt / denom, 0.0, 1.0)

        # --- direction confidence component (0-1) ---
        dir_conf = np.zeros(n, dtype=float)
        if "lstm_dir_prob_1" in df.columns and "lstm_dir_prob_2" in df.columns:
            p1 = pd.to_numeric(df["lstm_dir_prob_1"], errors="coerce").fillna(0.0).to_numpy(dtype=float)
            p2 = pd.to_numeric(df["lstm_dir_prob_2"], errors="coerce").fillna(0.0).to_numpy(dtype=float)
            dir_conf = np.maximum(p1, p2)
        elif "lstm_direction_score" in df.columns:
            dir_conf = pd.to_numeric(df["lstm_direction_score"], errors="coerce").fillna(0.0).to_numpy(dtype=float)
        dir_conf = np.clip(dir_conf, 0.0, 1.0)

        # --- weighted composite ---
        score = 0.50 * pp + 0.30 * quality_norm + 0.20 * dir_conf
        score = np.clip(score, 0.0, 1.0)
    else:
        score = pp

    if overwrite or out_col not in df.columns:
        df = df.copy()
        df[out_col] = score
    return df
