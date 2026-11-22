"""
pivot_quality_scorer.py
========================
Pivot Quality Score — New LSTM Target

Replaces binary is_min/is_max classification with a continuous reward score
that measures the *quality* of each bar as a reversal entry point.

Formula
-------
For a given bar i and direction (LONG for is_min, SHORT for is_max):

    MFE_pct  = max(future_highs[i+1 .. i+H] - close[i]) / close[i] * 100   (LONG)
    MAE_pct  = (close[i] - min(future_lows[i+1  .. i+H])) / close[i] * 100  (LONG)

    reward_raw   = MFE_pct / (MAE_pct + epsilon)
    reward_score = clip(reward_raw, 0, max_clip) / max_clip

For SHORT direction: MFE and MAE are swapped.

Result:
    reward_score ∈ [0, 1]   where 1 = perfect reversal, 0 = no edge

Non-pivot bars naturally receive lower scores because their MFE/MAE ratio
is close to 1.0, giving reward_raw ≈ 1.0 → reward_score ≈ 0.2 (at max_clip=5).

True pivot bars at the local extreme have large MFE and small MAE → high reward.

Integration
-----------
The score can be used as:
    a) LSTM training target (replaces BCE on is_min/is_max with MSE on reward_score)
    b) Inference output column  ``lstm_score``  when LSTM_MODE = "score_only"

Constants
---------
    LSTM_MODE_SCORE_ONLY  : str = "score_only"
    LSTM_MODE_BINARY      : str = "binary"
    LSTM_MODE_DEFAULT     : str = LSTM_MODE_BINARY

Usage
-----
    from algorithm.lstm.pivot_quality_scorer import PivotQualityScorer

    scorer = PivotQualityScorer(horizon=60, max_clip=5.0, epsilon=0.01)
    df_with_score = scorer.compute(df)  # adds 'reward_long', 'reward_short', 'pivot_quality_score'
"""

from __future__ import annotations

import warnings
from typing import Optional

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Mode constants
# ---------------------------------------------------------------------------

LSTM_MODE_BINARY: str = "binary"          # Original mode: BCE on is_min/is_max
LSTM_MODE_SCORE_ONLY: str = "score_only"  # New mode: MSE on pivot_quality_score
LSTM_MODE_DEFAULT: str = LSTM_MODE_BINARY

# ---------------------------------------------------------------------------
# Default hyperparameters (can be overridden per instance)
# ---------------------------------------------------------------------------
_DEFAULT_HORIZON: int   = 60     # bars to look ahead for MFE/MAE
_DEFAULT_MAX_CLIP: float = 5.0   # clip reward_raw at 5x MFE/MAE
_DEFAULT_EPSILON: float  = 0.01  # denominator guard (% of entry price)
_DEFAULT_REWARD_TRANSFORM: str = "linear"
_DEFAULT_TARGET_FORMULA: str = "best"


class PivotQualityScorer:
    """Compute per-bar reversal quality score for LSTM training / validation.

    Parameters
    ----------
    horizon : int
        Number of bars ahead to measure MFE and MAE.
    max_clip : float
        Maximum value of reward_raw before normalisation.
        Values above this are clipped. Default 5.0 (5× MFE/MAE).
    epsilon : float
        Guard added to MAE denominator (percentage points).
        Prevents division-by-zero when MAE ≈ 0.
    weight_alpha : float
        If > 0, weight in weighted-MSE training = 1 + alpha * reward.
        Used externally; stored here for reproducibility.
    reward_transform : str
        Transformation applied before clipping/normalisation.
        Supported: ``linear`` (legacy) and ``log1p`` (compress high-ratio outliers).
    target_formula : str
        Formula used when combining long/short rewards into a single score target.
        Supported: ``best`` (legacy max), ``margin``, ``dominance_x_max``, ``ratio_gap``.
    """

    def __init__(
        self,
        horizon: int = _DEFAULT_HORIZON,
        max_clip: float = _DEFAULT_MAX_CLIP,
        epsilon: float = _DEFAULT_EPSILON,
        weight_alpha: float = 1.0,
        reward_transform: str = _DEFAULT_REWARD_TRANSFORM,
        target_formula: str = _DEFAULT_TARGET_FORMULA,
    ) -> None:
        self.horizon = horizon
        self.max_clip = max_clip
        self.epsilon = epsilon
        self.weight_alpha = weight_alpha
        self.reward_transform = str(reward_transform or _DEFAULT_REWARD_TRANSFORM).strip().lower()
        if self.reward_transform not in {"linear", "log1p"}:
            raise ValueError(
                f"Unsupported reward_transform='{reward_transform}'. Expected 'linear' or 'log1p'."
            )
        self.target_formula = str(target_formula or _DEFAULT_TARGET_FORMULA).strip().lower()
        if self.target_formula not in {"best", "margin", "dominance_x_max", "ratio_gap"}:
            raise ValueError(
                "Unsupported target_formula="
                f"'{target_formula}'. Expected 'best', 'margin', 'dominance_x_max', or 'ratio_gap'."
            )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _mfe_mae_long(
        self, closes: np.ndarray, highs: np.ndarray, lows: np.ndarray, idx: int
    ) -> tuple[float, float]:
        """MFE/MAE for a LONG position entered at closes[idx]."""
        entry = closes[idx]
        if entry <= 0:
            return 0.0, 0.0
        end = min(idx + self.horizon + 1, len(closes))
        fh = highs[idx + 1 : end]
        fl = lows[idx + 1 : end]
        if len(fh) == 0:
            return 0.0, 0.0
        mfe = max(0.0, (float(np.nanmax(fh)) - entry) / entry * 100.0)
        mae = max(0.0, (entry - float(np.nanmin(fl))) / entry * 100.0)
        return mfe, mae

    def _mfe_mae_short(
        self, closes: np.ndarray, highs: np.ndarray, lows: np.ndarray, idx: int
    ) -> tuple[float, float]:
        """MFE/MAE for a SHORT position entered at closes[idx]."""
        entry = closes[idx]
        if entry <= 0:
            return 0.0, 0.0
        end = min(idx + self.horizon + 1, len(closes))
        fh = highs[idx + 1 : end]
        fl = lows[idx + 1 : end]
        if len(fh) == 0:
            return 0.0, 0.0
        mfe = max(0.0, (entry - float(np.nanmin(fl))) / entry * 100.0)
        mae = max(0.0, (float(np.nanmax(fh)) - entry) / entry * 100.0)
        return mfe, mae

    def _transform_raw_reward(self, raw: float) -> float:
        if raw <= 0.0:
            return 0.0
        if self.reward_transform == "log1p":
            return float(np.log1p(raw))
        return raw

    def _reward(self, mfe: float, mae: float) -> float:
        """Convert MFE/MAE into normalised reward score ∈ [0, 1]."""
        raw = mfe / (mae + self.epsilon)
        clip_ceiling = max(self.max_clip, 1e-12)
        transformed_raw = self._transform_raw_reward(raw)
        transformed_clip = self._transform_raw_reward(clip_ceiling)
        if transformed_clip <= 0.0:
            return 0.0
        return min(transformed_raw, transformed_clip) / transformed_clip

    def _combine_rewards(
        self,
        reward_long: np.ndarray,
        reward_short: np.ndarray,
        formula: Optional[str] = None,
    ) -> np.ndarray:
        target_formula = str(formula or self.target_formula or _DEFAULT_TARGET_FORMULA).strip().lower()
        reward_long = np.asarray(reward_long, dtype=np.float32)
        reward_short = np.asarray(reward_short, dtype=np.float32)
        reward_max = np.maximum(reward_long, reward_short)
        reward_min = np.minimum(reward_long, reward_short)
        reward_margin = np.maximum(reward_max - reward_min, 0.0)

        if target_formula == "best":
            target = reward_max
        elif target_formula == "margin":
            target = reward_margin
        elif target_formula == "dominance_x_max":
            target = reward_margin * reward_max
        elif target_formula == "ratio_gap":
            target = reward_margin / np.maximum(reward_max + reward_min, 1e-6)
        else:
            raise ValueError(
                f"Unsupported target_formula='{target_formula}'. Expected 'best', 'margin', "
                "'dominance_x_max', or 'ratio_gap'."
            )
        return np.clip(target.astype(np.float32), 0.0, 1.0)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def compute_arrays(
        self,
        closes: np.ndarray,
        highs: np.ndarray,
        lows: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Compute reward scores for every bar (vectorised-friendly loop).

        Returns
        -------
        reward_long  : np.ndarray  shape (n,)  — reversal quality for LONG entry
        reward_short : np.ndarray  shape (n,)  — reversal quality for SHORT entry
        """
        n = len(closes)
        reward_long  = np.zeros(n, dtype=np.float32)
        reward_short = np.zeros(n, dtype=np.float32)

        for i in range(n - 1):  # last bar has no future → score stays 0
            mfe_l, mae_l = self._mfe_mae_long(closes, highs, lows, i)
            mfe_s, mae_s = self._mfe_mae_short(closes, highs, lows, i)
            reward_long[i]  = self._reward(mfe_l, mae_l)
            reward_short[i] = self._reward(mfe_s, mae_s)

        return reward_long, reward_short

    def compute(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add ``reward_long``, ``reward_short``, ``pivot_quality_score`` columns.

        ``pivot_quality_score`` = max(reward_long, reward_short) for each bar.
        This is the column the LSTM should learn to predict when
        ``LSTM_MODE = "score_only"``.

        Parameters
        ----------
        df : pd.DataFrame
            Must contain columns: close, high, low.

        Returns
        -------
        pd.DataFrame (copy with added columns)
        """
        for col in ("close", "high", "low"):
            if col not in df.columns:
                raise ValueError(f"DataFrame must contain column '{col}'")

        df = df.copy()
        closes = pd.to_numeric(df["close"], errors="coerce").values
        highs  = pd.to_numeric(df["high"],  errors="coerce").values
        lows   = pd.to_numeric(df["low"],   errors="coerce").values

        rl, rs = self.compute_arrays(closes, highs, lows)

        df["reward_long"]         = rl
        df["reward_short"]        = rs
        df["pivot_quality_score"] = self._combine_rewards(rl, rs, formula="best")
        df["training_weight"]     = 1.0 + self.weight_alpha * df["pivot_quality_score"]

        return df

    def compute_weighted_target(
        self,
        df: pd.DataFrame,
        direction: str = "long",
        target_formula: Optional[str] = None,
    ) -> pd.DataFrame:
        """Compute reward + sample weights for MSE training.

        Adds:
            ``lstm_score_target``  : reward_long or reward_short (continuous 0–1)
            ``lstm_score_weight``  : 1 + alpha * target  (sample weight)

        Parameters
        ----------
        df        : DataFrame with close/high/low
        direction : 'long' | 'short' | 'best'
        target_formula : optional combination formula for ``direction='best'``
        """
        df = self.compute(df)
        if direction == "long":
            df["lstm_score_target"] = df["reward_long"]
        elif direction == "short":
            df["lstm_score_target"] = df["reward_short"]
        else:
            df["lstm_score_target"] = self._combine_rewards(
                df["reward_long"].values,
                df["reward_short"].values,
                formula=target_formula,
            )

        df["lstm_score_weight"] = 1.0 + self.weight_alpha * df["lstm_score_target"]
        return df


# ---------------------------------------------------------------------------
# Convenience function
# ---------------------------------------------------------------------------

def compute_pivot_quality_scores(
    df: pd.DataFrame,
    horizon: int = _DEFAULT_HORIZON,
    max_clip: float = _DEFAULT_MAX_CLIP,
    epsilon: float = _DEFAULT_EPSILON,
) -> pd.DataFrame:
    """Convenience wrapper around PivotQualityScorer.compute().

    Returns a copy of ``df`` with added columns:
        reward_long, reward_short, pivot_quality_score, training_weight
    """
    scorer = PivotQualityScorer(horizon=horizon, max_clip=max_clip, epsilon=epsilon)
    return scorer.compute(df)
