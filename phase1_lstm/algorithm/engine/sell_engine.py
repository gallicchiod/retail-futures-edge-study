#!/usr/bin/env python3
"""
================================================================================
SELL ENGINE — Independent SELL-side Signal Generation
================================================================================

Generates raw SELL signals, computes confidence/strength scores, and applies
SELL-specific filters without any shared threshold logic or implicit competition
with the BUY side.

This is Phase 1 of the Dual Engine Architecture (BUY/SELL Separation).
The corresponding BUY engine lives in algorithm/engine/buy_engine.py.

Usage:
    from algorithm.engine.sell_engine import SellEngine, SellEngineConfig

    cfg = SellEngineConfig(min_primary_prob=0.60, min_score_final=0.35)
    engine = SellEngine(cfg)
    result = engine.generate(df)  # returns SellEngineResult

Author: Gold Prediction System
Date: 2026-03-26
Version: 1.0
================================================================================
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

# Re-use shared feature helpers from buy_engine to avoid duplication while
# keeping each engine independently importable.
from algorithm.engine.buy_engine import (
    _clip01,
    _to_float,
    _resolve_buy_prob,
    _resolve_sell_prob,
    _resolve_lstm_score,
    _resolve_pivot_prob,
    _resolve_confidence,
    _resolve_pivot_score,
    _resolve_pivot_score_raw,
    _resolve_quality_tier,
    _resolve_event_score,
    _resolve_atr,
    _resolve_volatility_regime,
    _resolve_ma_distance,
    _resolve_event_mask,
    _resolve_event_direction,
)


# ---------------------------------------------------------------------------
# Default weight profile for SELL scoring
# ---------------------------------------------------------------------------

DEFAULT_SELL_WEIGHTS: Dict[str, float] = {
    "primary_prob": 1.0,
    "opposite_prob": 0.0,
    "pivot_prob": 0.25,
    "confidence": 0.25,
    "lstm_score": 0.0,
    "pivot_score": 0.25,
    "quality_tier": 0.15,
    "event_score": 0.15,
    "atr": 0.0,
    "volatility_regime": 0.0,
    "time_of_day": 0.0,
    "ma_distance": 0.0,
    "directional_edge": 0.25,
}


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

@dataclass
class SellEngineConfig:
    """Configuration for the independent SELL engine.

    All thresholds are SELL-specific; BUY thresholds live in BuyEngineConfig.
    """

    enabled: bool = True

    # Filter thresholds
    require_event_direction_match: bool = True
    min_primary_prob: float = 0.0
    max_opposite_prob: Optional[float] = None
    min_pivot_prob: float = 0.0
    min_confidence: float = 0.0
    min_pivot_score: float = 0.0
    min_quality_tier: int = 0
    min_event_score: float = 0.0
    min_lstm_score: float = 0.0
    min_directional_edge: float = 0.0
    min_atr: float = 0.0
    max_atr: Optional[float] = None
    min_volatility_regime: float = 0.0
    max_volatility_regime: Optional[float] = None
    min_ma_distance: float = 0.0
    max_ma_distance: Optional[float] = None
    min_score_final: float = 0.0

    # Scoring weights
    weights: Dict[str, float] = field(default_factory=lambda: dict(DEFAULT_SELL_WEIGHTS))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "enabled": bool(self.enabled),
            "require_event_direction_match": bool(self.require_event_direction_match),
            "min_primary_prob": float(self.min_primary_prob),
            "max_opposite_prob": self.max_opposite_prob,
            "min_pivot_prob": float(self.min_pivot_prob),
            "min_confidence": float(self.min_confidence),
            "min_pivot_score": float(self.min_pivot_score),
            "min_quality_tier": int(self.min_quality_tier),
            "min_event_score": float(self.min_event_score),
            "min_lstm_score": float(self.min_lstm_score),
            "min_directional_edge": float(self.min_directional_edge),
            "min_atr": float(self.min_atr),
            "max_atr": self.max_atr,
            "min_volatility_regime": float(self.min_volatility_regime),
            "max_volatility_regime": self.max_volatility_regime,
            "min_ma_distance": float(self.min_ma_distance),
            "max_ma_distance": self.max_ma_distance,
            "min_score_final": float(self.min_score_final),
            "weights": {str(k): float(v) for k, v in (self.weights or {}).items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SellEngineConfig":
        if not isinstance(data, dict):
            return cls()
        allowed = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        raw_weights = data.get("weights") or data.get("feature_weights") or {}
        alias_map = {
            "lstm_prob": "primary_prob",
            "quality_score": "lstm_score",
            "pivot_distance": "ma_distance",
            "volatility": "volatility_regime",
            "momentum": "directional_edge",
        }
        weights = dict(DEFAULT_SELL_WEIGHTS)
        if isinstance(raw_weights, dict):
            for key, val in raw_weights.items():
                try:
                    mapped = alias_map.get(str(key), str(key))
                    weights[mapped] = float(val)
                except Exception:
                    continue
        allowed["weights"] = weights
        return cls(**{k: v for k, v in allowed.items() if k in cls.__dataclass_fields__})


# ---------------------------------------------------------------------------
# Result container
# ---------------------------------------------------------------------------

@dataclass
class SellEngineResult:
    """Output produced by the SELL engine for a single DataFrame."""

    candidate: np.ndarray       # bool — passed event-direction filter
    accept: np.ndarray          # bool — passed all filters (candidate + score)
    score: np.ndarray           # float — weighted composite score
    sell_prob: np.ndarray       # raw SELL probability
    buy_prob: np.ndarray        # raw BUY probability (for reference / directional edge)
    directional_edge: np.ndarray  # sell_prob - buy_prob
    event_mask: np.ndarray      # bool — rows that are events

    @property
    def n_candidates(self) -> int:
        return int(np.sum(self.candidate))

    @property
    def n_accepted(self) -> int:
        return int(np.sum(self.accept))

    def to_summary(self) -> Dict[str, Any]:
        return {
            "n_candidates": self.n_candidates,
            "n_accepted": self.n_accepted,
            "mean_score_accepted": float(np.mean(self.score[self.accept])) if self.n_accepted else 0.0,
            "mean_sell_prob_accepted": float(np.mean(self.sell_prob[self.accept])) if self.n_accepted else 0.0,
        }


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

class SellEngine:
    """Independent SELL-side signal engine.

    Generates raw SELL signals, computes composite scores, and applies
    SELL-specific filter thresholds.  There is NO shared threshold logic
    with the BUY side.

    Args:
        config: SellEngineConfig instance. Defaults to a permissive config.
    """

    def __init__(self, config: Optional[SellEngineConfig] = None) -> None:
        self.config = config or SellEngineConfig()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate(self, df: pd.DataFrame) -> SellEngineResult:
        """Generate SELL signals for an event DataFrame.

        Args:
            df: Event DataFrame with LSTM probabilities and feature columns.

        Returns:
            SellEngineResult with candidate mask, accept mask, scores, and
            supporting arrays.
        """
        n = len(df)
        cfg = self.config

        if not bool(cfg.enabled):
            zeros = np.zeros(n, dtype=bool)
            return SellEngineResult(
                candidate=zeros.copy(),
                accept=zeros.copy(),
                score=np.zeros(n, dtype=float),
                sell_prob=np.zeros(n, dtype=float),
                buy_prob=np.zeros(n, dtype=float),
                directional_edge=np.zeros(n, dtype=float),
                event_mask=_resolve_event_mask(df, n),
            )

        sell_prob = _resolve_sell_prob(df, n)
        buy_prob = _resolve_buy_prob(df, n)
        directional_edge = sell_prob - buy_prob  # SELL perspective: high when sell > buy
        lstm_score = _resolve_lstm_score(df, n)
        pivot_prob = _resolve_pivot_prob(df, n, lstm_score)
        confidence = _resolve_confidence(df, n, lstm_score)
        pivot_score_raw = _resolve_pivot_score_raw(df, n)
        pivot_score = _resolve_pivot_score(df, n)
        quality_tier_raw = _resolve_quality_tier(df, n)
        event_score_raw = _resolve_event_score(df, n)
        event_score = np.tanh(event_score_raw)
        atr = _resolve_atr(df, n)
        volatility_regime = _resolve_volatility_regime(df, n)
        ma_distance = _resolve_ma_distance(df, n)
        event_mask = _resolve_event_mask(df, n)
        event_direction = _resolve_event_direction(df, n)

        # --- candidate mask (pre-score filters) ---
        candidate = event_mask.copy()
        candidate &= sell_prob >= float(cfg.min_primary_prob)
        candidate &= pivot_prob >= float(cfg.min_pivot_prob)
        candidate &= confidence >= float(cfg.min_confidence)
        candidate &= pivot_score_raw >= float(cfg.min_pivot_score)
        candidate &= quality_tier_raw >= int(cfg.min_quality_tier)
        candidate &= event_score_raw >= float(cfg.min_event_score)
        candidate &= lstm_score >= float(cfg.min_lstm_score)
        candidate &= directional_edge >= float(cfg.min_directional_edge)
        candidate &= atr >= float(cfg.min_atr)
        candidate &= volatility_regime >= float(cfg.min_volatility_regime)
        candidate &= ma_distance >= float(cfg.min_ma_distance)

        if cfg.max_opposite_prob is not None:
            candidate &= buy_prob <= float(cfg.max_opposite_prob)
        if cfg.max_atr is not None:
            candidate &= atr <= float(cfg.max_atr)
        if cfg.max_volatility_regime is not None:
            candidate &= volatility_regime <= float(cfg.max_volatility_regime)
        if cfg.max_ma_distance is not None:
            candidate &= ma_distance <= float(cfg.max_ma_distance)
        if bool(cfg.require_event_direction_match):
            candidate &= event_direction == -1  # SELL side = -1

        # --- composite score ---
        qt_denom = max(3.0, float(np.nanmax(quality_tier_raw)) if len(quality_tier_raw) else 3.0)
        feature_map = {
            "primary_prob": sell_prob,
            "lstm_prob": sell_prob,
            "opposite_prob": buy_prob,
            "pivot_prob": pivot_prob,
            "confidence": confidence,
            "lstm_score": lstm_score,
            "pivot_score": pivot_score,
            "quality_tier": _clip01(quality_tier_raw / qt_denom),
            "event_score": event_score,
            "feature_strength": event_score,
            "atr": atr,
            "volatility_regime": volatility_regime,
            "time_of_day": np.zeros(n, dtype=float),
            "ma_distance": ma_distance,
            "pivot_distance": ma_distance,
            "directional_edge": directional_edge,
            "momentum": directional_edge,
        }
        score = np.zeros(n, dtype=float)
        for name, weight in (cfg.weights or {}).items():
            arr = feature_map.get(name)
            if arr is None:
                continue
            score += float(weight) * np.nan_to_num(arr, nan=0.0)

        # --- accept: candidate + score threshold ---
        accept = candidate & (score >= float(cfg.min_score_final))

        return SellEngineResult(
            candidate=candidate,
            accept=accept,
            score=score,
            sell_prob=sell_prob,
            buy_prob=buy_prob,
            directional_edge=directional_edge,
            event_mask=event_mask,
        )
