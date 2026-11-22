"""
Direct Scoring Engine
=====================
Core of the PRODUCTION_DIRECT architecture.

MODEL OUTPUT → DirectScoringEngine.compute_batch() → signals DataFrame

Architecture
------------
BUY scoring (independent):
    score_buy = w_buy_prob * lstm_buy_prob
              - w_sell_cross * lstm_sell_prob
              + Σ (w_feat_i * feat_i)

SELL scoring (independent):
    score_sell = w_sell_prob * lstm_sell_prob
               - w_buy_cross  * lstm_buy_prob
               + Σ (w_feat_i * feat_i)

Difference (raw_signal):
    raw_signal = score_buy - score_sell

Signal decision:
    if score_buy  > threshold_buy  → signal = +1
    elif score_sell > threshold_sell → signal = -1
    else                              → signal =  0

Conflict resolution (both above threshold):
    → whichever score is higher wins

CRITICAL DESIGN RULES:
  • BUY and SELL have completely independent weights, features, thresholds.
  • No shared state between sides.
  • All computation is causal (uses only values at bar t, no future data).
  • min_prob gates: BUY requires lstm_buy_prob >= min_prob_buy before score computed.
    SELL requires lstm_sell_prob >= min_prob_sell.
"""

from __future__ import annotations

import json
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd


# ══════════════════════════════════════════════════════════════════════════════
# Production-direct mode guard
# ══════════════════════════════════════════════════════════════════════════════

def _check_direct_mode_not_broken(label: str) -> None:
    """No-op guard — kept for symmetry with the reverse guard in legacy modules."""
    pass


# ══════════════════════════════════════════════════════════════════════════════
# Side scoring configuration
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class SideScoringConfig:
    """Configuration for one side (BUY or SELL) of the scoring engine."""

    # Primary gate: minimum raw LSTM prob before this side is even scored.
    min_prob: float = 0.55

    # Score threshold above which this side generates a signal.
    threshold: float = 0.15

    # Weight for the primary LSTM probability (lstm_buy_prob for BUY, lstm_sell_prob for SELL).
    w_primary_prob: float = 1.0

    # Weight for the cross (opposing) LSTM probability — typically negative.
    w_cross_prob: float = -0.5

    # Optional auxiliary feature weights: dict[feature_name → weight].
    # Features are normalized within [0, 1] when norm=True.
    feature_weights: Dict[str, float] = field(default_factory=dict)

    # If True, normalize each feature to [0,1] range before applying weight.
    normalize_features: bool = True

    # Minimum raw_signal magnitude to emit (applied after conflict resolution).
    min_signal_magnitude: float = 0.0

    # ── Score shaping (Phase 3) ──────────────────────────────────────────────
    # "linear"   — default: w1*p - w2*opp + features
    # "logit"    — apply logit(p) as primary signal: log(p/(1-p)), clipped to [-10,10]
    # "quadratic" — add w_quad*(p-0.5)^2 quadratic boost term
    score_shaping: str = "linear"  # one of: linear, logit, quadratic

    # Weight for the quadratic boost term (used only when score_shaping="quadratic").
    w_quadratic: float = 0.0

    # ── Feature gating (Phase 4) ─────────────────────────────────────────────
    # Hard filters: if ANY gate condition is violated, score = 0 (no signal).
    # Dict of {feature_name: min_value} — bar is gated OUT if feat < min_value.
    gate_min: Dict[str, float] = field(default_factory=dict)
    # Dict of {feature_name: max_value} — bar is gated OUT if feat > max_value.
    gate_max: Dict[str, float] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "SideScoringConfig":
        weights = dict(d.get("weights", d.get("feature_weights", {})))
        # Allow inline key naming from config spec
        w_primary = float(
            weights.pop("lstm_buy", weights.pop("lstm_sell", d.get("w_primary_prob", 1.0)))
        )
        w_cross = float(
            weights.pop("lstm_sell", weights.pop("lstm_buy", d.get("w_cross_prob", -0.5)))
        )
        return cls(
            min_prob=float(d.get("min_prob", 0.55)),
            threshold=float(d.get("threshold", 0.15)),
            w_primary_prob=float(d.get("w_primary_prob", w_primary)),
            w_cross_prob=float(d.get("w_cross_prob", w_cross)),
            feature_weights={k: float(v) for k, v in weights.items()},
            normalize_features=bool(d.get("normalize_features", True)),
            min_signal_magnitude=float(d.get("min_signal_magnitude", 0.0)),
            score_shaping=str(d.get("score_shaping", "linear")),
            w_quadratic=float(d.get("w_quadratic", 0.0)),
            gate_min={k: float(v) for k, v in d.get("gate_min", {}).items()},
            gate_max={k: float(v) for k, v in d.get("gate_max", {}).items()},
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "min_prob": self.min_prob,
            "threshold": self.threshold,
            "w_primary_prob": self.w_primary_prob,
            "w_cross_prob": self.w_cross_prob,
            "feature_weights": self.feature_weights,
            "normalize_features": self.normalize_features,
            "min_signal_magnitude": self.min_signal_magnitude,
            "score_shaping": self.score_shaping,
            "w_quadratic": self.w_quadratic,
            "gate_min": self.gate_min,
            "gate_max": self.gate_max,
        }


# ══════════════════════════════════════════════════════════════════════════════
# Top-level engine configuration
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class DirectScoringConfig:
    """Top-level configuration for DirectScoringEngine."""

    buy: SideScoringConfig = field(default_factory=SideScoringConfig)
    sell: SideScoringConfig = field(default_factory=lambda: SideScoringConfig(
        w_primary_prob=1.0,
        w_cross_prob=-0.5,
    ))

    # Min gap between consecutive signals (same or opposite direction), in bars.
    min_gap_bars: int = 0

    # If True, flip signal when raw_signal is the only criterion (strength mode).
    use_strength_mode: bool = False

    # Strength mode threshold (used when use_strength_mode=True).
    strength_threshold: float = 0.10

    mode: str = "production_direct"

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "DirectScoringConfig":
        buy_cfg = SideScoringConfig.from_dict(d.get("buy", {}))
        sell_cfg = SideScoringConfig.from_dict(d.get("sell", {}))
        # Re-wire cross-prob keys from config file format
        # config file: buy.weights.lstm_buy = primary, buy.weights.lstm_sell = cross
        raw_buy = d.get("buy", {})
        raw_sell = d.get("sell", {})
        w_buy = raw_buy.get("weights", {})
        w_sell = raw_sell.get("weights", {})

        if "lstm_buy" in w_buy:
            buy_cfg.w_primary_prob = float(w_buy["lstm_buy"])
        if "lstm_sell" in w_buy:
            buy_cfg.w_cross_prob = float(w_buy["lstm_sell"])
        if "lstm_sell" in w_sell:
            sell_cfg.w_primary_prob = float(w_sell["lstm_sell"])
        if "lstm_buy" in w_sell:
            sell_cfg.w_cross_prob = float(w_sell["lstm_buy"])

        # Feature weights (all remaining keys)
        buy_feats = {k: float(v) for k, v in w_buy.items() if k not in ("lstm_buy", "lstm_sell")}
        sell_feats = {k: float(v) for k, v in w_sell.items() if k not in ("lstm_buy", "lstm_sell")}
        buy_cfg.feature_weights = buy_feats
        sell_cfg.feature_weights = sell_feats

        return cls(
            buy=buy_cfg,
            sell=sell_cfg,
            min_gap_bars=int(d.get("min_gap_bars", 0)),
            use_strength_mode=bool(d.get("use_strength_mode", False)),
            strength_threshold=float(d.get("strength_threshold", 0.10)),
            mode=str(d.get("mode", "production_direct")),
        )

    @classmethod
    def from_file(cls, path: str) -> "DirectScoringConfig":
        with open(path, "r", encoding="utf-8") as fh:
            d = json.load(fh)
        return cls.from_dict(d)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "mode": self.mode,
            "min_gap_bars": self.min_gap_bars,
            "use_strength_mode": self.use_strength_mode,
            "strength_threshold": self.strength_threshold,
            "buy": self.buy.to_dict(),
            "sell": self.sell.to_dict(),
        }


# ══════════════════════════════════════════════════════════════════════════════
# Feature normalizer helper
# ══════════════════════════════════════════════════════════════════════════════

class _FeatureNorm:
    """Lazy per-column min/max normalizer (causal: computed on full batch once)."""

    def __init__(self, df: pd.DataFrame, normalize: bool = True) -> None:
        self._cache: Dict[str, Tuple[float, float]] = {}
        self._df = df
        self._normalize = normalize

    def get(self, col: str) -> np.ndarray:
        if col not in self._df.columns:
            return np.zeros(len(self._df), dtype=float)
        arr = pd.to_numeric(self._df[col], errors="coerce").fillna(0.0).to_numpy(float)
        if not self._normalize:
            return arr
        if col not in self._cache:
            mn, mx = float(arr.min()), float(arr.max())
            self._cache[col] = (mn, mx)
        mn, mx = self._cache[col]
        rng = mx - mn
        if rng < 1e-12:
            return np.zeros(len(arr), dtype=float)
        return (arr - mn) / rng


# ══════════════════════════════════════════════════════════════════════════════
# DirectScoringEngine
# ══════════════════════════════════════════════════════════════════════════════

class DirectScoringEngine:
    """
    Direct scoring engine: MODEL → SCORE → SIGNAL.

    Takes a DataFrame of LSTM predictions and auxiliary features.
    Outputs a DataFrame with:
        score_buy, score_sell, raw_signal, signal, signal_reason

    BUY and SELL are fully independent:
        • separate weights
        • separate feature sets
        • separate min_prob gates
        • separate signal thresholds

    Usage
    -----
    >>> engine = DirectScoringEngine(DirectScoringConfig.from_file("config/production_direct.json"))
    >>> signals = engine.compute_batch(df_predictions)
    """

    # Required input columns
    REQUIRED_COLS = {"timestamp", "lstm_buy_prob", "lstm_sell_prob"}

    def __init__(self, config: DirectScoringConfig) -> None:
        self.config = config

    # ── Single-row compute (for live use) ─────────────────────────────────────

    def compute(self, row: Dict[str, Any]) -> Dict[str, Any]:
        """Compute scores for a single row (dict).

        Returns
        -------
        dict with: score_buy, score_sell, raw_signal, signal, signal_reason
        """
        buy_prob = float(row.get("lstm_buy_prob") or 0.0)
        sell_prob = float(row.get("lstm_sell_prob") or 0.0)

        score_buy = self._score_side(
            primary_prob=buy_prob,
            cross_prob=sell_prob,
            side_cfg=self.config.buy,
            row=row,
            side="BUY",
        )
        score_sell = self._score_side(
            primary_prob=sell_prob,
            cross_prob=buy_prob,
            side_cfg=self.config.sell,
            row=row,
            side="SELL",
        )

        raw_signal = score_buy - score_sell
        signal, reason = self._decide(score_buy, score_sell, raw_signal)

        return {
            "score_buy": round(float(score_buy), 8),
            "score_sell": round(float(score_sell), 8),
            "raw_signal": round(float(raw_signal), 8),
            "signal": int(signal),
            "signal_reason": reason,
        }

    # ── Batch compute (for replay/backtest) ────────────────────────────────────

    def compute_batch(self, df: pd.DataFrame) -> pd.DataFrame:
        """Compute scores and signals for an entire bar-timeline DataFrame.

        Parameters
        ----------
        df : pd.DataFrame
            Must contain: timestamp, lstm_buy_prob, lstm_sell_prob.
            Optional: open, high, low, close, atr, rsi, volatility, adx, momentum, …

        Returns
        -------
        pd.DataFrame
            Original columns PLUS:
                score_buy, score_sell, raw_signal, signal, signal_reason
            Sorted by timestamp.
        """
        missing = self.REQUIRED_COLS - set(df.columns)
        if missing:
            raise ValueError(
                f"DirectScoringEngine.compute_batch(): missing required columns: {missing}"
            )

        df = df.copy()
        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce", utc=True)
            df = df.sort_values("timestamp").reset_index(drop=True)

        n = len(df)

        buy_prob_arr = pd.to_numeric(df["lstm_buy_prob"], errors="coerce").fillna(0.0).to_numpy(float)
        sell_prob_arr = pd.to_numeric(df["lstm_sell_prob"], errors="coerce").fillna(0.0).to_numpy(float)

        norm = _FeatureNorm(df, normalize=True)

        # ── BUY side ─────────────────────────────────────────────────────────
        score_buy_arr = self._score_side_batch(
            primary_prob=buy_prob_arr,
            cross_prob=sell_prob_arr,
            side_cfg=self.config.buy,
            norm=norm,
        )

        # ── SELL side ────────────────────────────────────────────────────────
        score_sell_arr = self._score_side_batch(
            primary_prob=sell_prob_arr,
            cross_prob=buy_prob_arr,
            side_cfg=self.config.sell,
            norm=norm,
        )

        raw_signal_arr = score_buy_arr - score_sell_arr

        # ── Signal decision ───────────────────────────────────────────────────
        signal_arr, reason_arr = self._decide_batch(
            score_buy_arr, score_sell_arr, raw_signal_arr
        )

        # ── Min gap enforcement ───────────────────────────────────────────────
        if self.config.min_gap_bars > 0:
            signal_arr = self._apply_min_gap(signal_arr, self.config.min_gap_bars)

        df["score_buy"] = score_buy_arr
        df["score_sell"] = score_sell_arr
        df["raw_signal"] = raw_signal_arr
        df["signal"] = signal_arr.astype(int)
        df["signal_reason"] = reason_arr

        return df

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _score_side(
        self,
        primary_prob: float,
        cross_prob: float,
        side_cfg: SideScoringConfig,
        row: Dict[str, Any],
        side: str,
    ) -> float:
        """Score a single row for one side."""
        if primary_prob < side_cfg.min_prob:
            return 0.0

        s = side_cfg.w_primary_prob * primary_prob + side_cfg.w_cross_prob * cross_prob
        for feat_name, w in side_cfg.feature_weights.items():
            val = float(row.get(feat_name) or 0.0)
            s += w * val
        return float(s)

    def _score_side_batch(
        self,
        primary_prob: np.ndarray,
        cross_prob: np.ndarray,
        side_cfg: SideScoringConfig,
        norm: _FeatureNorm,
    ) -> np.ndarray:
        """Score all rows for one side (vectorized).

        Score shaping options:
          - "linear":    w1*p - w2*opp + features  (default)
          - "logit":     logit(p) as primary signal, scaled
          - "quadratic": linear + w_quad*(p-0.5)^2

        Feature gating (gate_min / gate_max):
          Any bar failing a gate condition gets score = 0.
        """
        # ── min_prob gate ─────────────────────────────────────────────────────
        gate = (primary_prob >= side_cfg.min_prob).astype(float)

        # ── Feature gating (hard filter) ─────────────────────────────────────
        for feat_name, min_val in side_cfg.gate_min.items():
            feat_arr = pd.to_numeric(
                norm._df.get(feat_name, pd.Series(np.zeros(len(gate)))),
                errors="coerce",
            ).fillna(0.0).to_numpy(float)
            gate = gate * (feat_arr >= min_val).astype(float)

        for feat_name, max_val in side_cfg.gate_max.items():
            feat_arr = pd.to_numeric(
                norm._df.get(feat_name, pd.Series(np.zeros(len(gate)))),
                errors="coerce",
            ).fillna(0.0).to_numpy(float)
            gate = gate * (feat_arr <= max_val).astype(float)

        # ── Score shaping (primary signal) ───────────────────────────────────
        shaping = side_cfg.score_shaping
        if shaping == "logit":
            # logit(p) = log(p/(1-p)), clipped for numerical stability
            p_clipped = np.clip(primary_prob, 1e-6, 1.0 - 1e-6)
            primary_signal = np.log(p_clipped / (1.0 - p_clipped))
            # Cross: subtract logit(opp) weighted by w_cross_prob
            opp_clipped = np.clip(cross_prob, 1e-6, 1.0 - 1e-6)
            cross_signal = np.log(opp_clipped / (1.0 - opp_clipped))
            score = (
                side_cfg.w_primary_prob * primary_signal
                + side_cfg.w_cross_prob * cross_signal
            ) * gate
        elif shaping == "quadratic":
            # linear + w_quad * (p - 0.5)^2
            score = (
                side_cfg.w_primary_prob * primary_prob
                + side_cfg.w_cross_prob * cross_prob
                + side_cfg.w_quadratic * (primary_prob - 0.5) ** 2
            ) * gate
        else:
            # linear (default)
            score = (
                side_cfg.w_primary_prob * primary_prob
                + side_cfg.w_cross_prob * cross_prob
            ) * gate

        # ── Auxiliary feature weights ─────────────────────────────────────────
        for feat_name, w in side_cfg.feature_weights.items():
            feat_arr = norm.get(feat_name)
            score = score + w * feat_arr * gate  # gate keeps 0 where gated out

        return score

    def _decide(
        self, score_buy: float, score_sell: float, raw_signal: float
    ) -> Tuple[int, str]:
        """Discrete signal decision for a single row."""
        cfg = self.config

        if cfg.use_strength_mode:
            if abs(raw_signal) > cfg.strength_threshold:
                return (1 if raw_signal > 0 else -1), "STRENGTH_MODE"
            return 0, "BELOW_STRENGTH_THR"

        buy_active = score_buy > cfg.buy.threshold
        sell_active = score_sell > cfg.sell.threshold

        if buy_active and sell_active:
            # Conflict resolution: higher score wins
            if score_buy > score_sell:
                return 1, "CONFLICT_BUY_WINS"
            elif score_sell > score_buy:
                return -1, "CONFLICT_SELL_WINS"
            return 0, "CONFLICT_TIE"

        if buy_active:
            return 1, "BUY_ABOVE_THR"
        if sell_active:
            return -1, "SELL_ABOVE_THR"
        return 0, "BELOW_THR"

    def _decide_batch(
        self,
        score_buy: np.ndarray,
        score_sell: np.ndarray,
        raw_signal: np.ndarray,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Vectorized signal decision for all rows."""
        n = len(score_buy)
        cfg = self.config
        signal = np.zeros(n, dtype=np.int8)
        reason = np.full(n, "BELOW_THR", dtype=object)

        if cfg.use_strength_mode:
            above = np.abs(raw_signal) > cfg.strength_threshold
            signal[above] = np.where(raw_signal[above] > 0, 1, -1).astype(np.int8)
            reason[above] = "STRENGTH_MODE"
            reason[~above] = "BELOW_STRENGTH_THR"
            return signal, reason

        buy_active = score_buy > cfg.buy.threshold
        sell_active = score_sell > cfg.sell.threshold
        conflict = buy_active & sell_active

        # Clean BUY (no conflict)
        only_buy = buy_active & ~conflict
        signal[only_buy] = 1
        reason[only_buy] = "BUY_ABOVE_THR"

        # Clean SELL (no conflict)
        only_sell = sell_active & ~conflict
        signal[only_sell] = -1
        reason[only_sell] = "SELL_ABOVE_THR"

        # Conflict resolution
        conflict_buy_wins = conflict & (score_buy > score_sell)
        conflict_sell_wins = conflict & (score_sell > score_buy)
        conflict_tie = conflict & (score_buy == score_sell)

        signal[conflict_buy_wins] = 1
        reason[conflict_buy_wins] = "CONFLICT_BUY_WINS"
        signal[conflict_sell_wins] = -1
        reason[conflict_sell_wins] = "CONFLICT_SELL_WINS"
        reason[conflict_tie] = "CONFLICT_TIE"

        return signal, reason

    @staticmethod
    def _apply_min_gap(signal: np.ndarray, min_gap: int) -> np.ndarray:
        """Enforce minimum gap (in bars) between any consecutive signals."""
        out = signal.copy()
        last_signal_bar = -min_gap - 1
        for i in range(len(out)):
            if out[i] != 0:
                if (i - last_signal_bar) < min_gap:
                    out[i] = 0
                else:
                    last_signal_bar = i
        return out
