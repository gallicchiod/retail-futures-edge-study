#!/usr/bin/env python3
"""
================================================================================
BUY ENGINE — Independent BUY-side Signal Generation
================================================================================

Generates raw BUY signals, computes confidence/strength scores, and applies
BUY-specific filters without any shared threshold logic or implicit competition
with the SELL side.

This is Phase 1 of the Dual Engine Architecture (BUY/SELL Separation).
The corresponding SELL engine lives in algorithm/engine/sell_engine.py.

Usage:
    from algorithm.engine.buy_engine import BuyEngine, BuyEngineConfig

    cfg = BuyEngineConfig(min_primary_prob=0.55, min_score_final=0.30)
    engine = BuyEngine(cfg)
    result = engine.generate(df)  # returns BuyEngineResult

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


# ---------------------------------------------------------------------------
# Feature resolution helpers (duplicated from unified_policy_v1_0 to keep
# engines fully independent — no shared threshold logic).
# ---------------------------------------------------------------------------

def _clip01(arr: np.ndarray) -> np.ndarray:
    return np.clip(np.nan_to_num(arr, nan=0.0, posinf=1.0, neginf=0.0), 0.0, 1.0)


def _to_float(series: Any, n: int, default: float = 0.0) -> np.ndarray:
    if series is None:
        return np.full(n, default, dtype=float)
    try:
        return pd.to_numeric(series, errors="coerce").fillna(default).to_numpy(dtype=float)
    except Exception:
        return np.full(n, default, dtype=float)


def _resolve_buy_prob(df: pd.DataFrame, n: int) -> np.ndarray:
    for col in ("lstm_buy_prob", "lstm_dir_prob_2"):
        if col in df.columns:
            arr = _to_float(df[col], n)
            if np.any(arr > 0):
                return _clip01(arr)
    if "direction_buy" in df.columns:
        conf = _clip01(_to_float(df.get("confidence_score"), n, default=1.0))
        return _clip01(_to_float(df["direction_buy"], n) * conf)
    return np.zeros(n, dtype=float)


def _resolve_sell_prob(df: pd.DataFrame, n: int) -> np.ndarray:
    """Needed to compute directional edge (buy_prob - sell_prob)."""
    for col in ("lstm_sell_prob", "lstm_dir_prob_1"):
        if col in df.columns:
            arr = _to_float(df[col], n)
            if np.any(arr > 0):
                return _clip01(arr)
    if "direction_sell" in df.columns:
        conf = _clip01(_to_float(df.get("confidence_score"), n, default=1.0))
        return _clip01(_to_float(df["direction_sell"], n) * conf)
    return np.zeros(n, dtype=float)


def _resolve_pivot_prob(df: pd.DataFrame, n: int, lstm_score: np.ndarray) -> np.ndarray:
    arr = _clip01(_to_float(df.get("lstm_pivot_prob"), n))
    if not np.any(arr > 0) and np.any(lstm_score > 0):
        return lstm_score.copy()
    return arr


def _resolve_lstm_score(df: pd.DataFrame, n: int) -> np.ndarray:
    for col in ("lstm_score", "event_score", "lstm_event_score", "score"):
        if col in df.columns:
            return _clip01(_to_float(df[col], n))
    return np.zeros(n, dtype=float)


def _resolve_confidence(df: pd.DataFrame, n: int, lstm_score: np.ndarray) -> np.ndarray:
    arr = _clip01(_to_float(df.get("lstm_confidence_weight"), n))
    if not np.any(arr > 0):
        arr = _clip01(_to_float(df.get("confidence_score"), n))
    if not np.any(arr > 0) and np.any(lstm_score > 0):
        return lstm_score.copy()
    return arr


def _resolve_pivot_score(df: pd.DataFrame, n: int) -> np.ndarray:
    for col in ("pivot_score", "pivot_quality_score"):
        if col in df.columns:
            raw = np.maximum(_to_float(df[col], n), 0.0)
            return np.tanh(raw)
    return np.zeros(n, dtype=float)


def _resolve_pivot_score_raw(df: pd.DataFrame, n: int) -> np.ndarray:
    for col in ("pivot_score", "pivot_quality_score"):
        if col in df.columns:
            return np.maximum(_to_float(df[col], n), 0.0)
    return np.zeros(n, dtype=float)


def _resolve_quality_tier(df: pd.DataFrame, n: int) -> np.ndarray:
    for col in ("quality_tier", "quality_level"):
        if col in df.columns:
            return pd.to_numeric(df[col], errors="coerce").fillna(0).to_numpy(dtype=int)
    return np.zeros(n, dtype=int)


def _resolve_event_score(df: pd.DataFrame, n: int) -> np.ndarray:
    for col in ("event_score", "lstm_event_score"):
        if col in df.columns:
            return np.maximum(_to_float(df[col], n), 0.0)
    return np.zeros(n, dtype=float)


def _resolve_atr(df: pd.DataFrame, n: int) -> np.ndarray:
    if "atr" not in df.columns:
        return np.zeros(n, dtype=float)
    raw = np.maximum(_to_float(df["atr"], n), 0.0)
    scale = float(np.nanmedian(raw[np.isfinite(raw)])) if np.any(np.isfinite(raw)) else 1.0
    scale = scale if scale > 0 else 1.0
    return np.tanh(raw / scale)


def _resolve_volatility_regime(df: pd.DataFrame, n: int) -> np.ndarray:
    if "volatility_regime" not in df.columns:
        return np.zeros(n, dtype=float)
    raw = df["volatility_regime"]
    numeric = pd.to_numeric(raw, errors="coerce")
    if numeric.notna().any():
        vals = numeric.fillna(0.0).to_numpy(dtype=float)
        denom = float(np.nanpercentile(np.abs(vals), 95)) if np.any(np.isfinite(vals)) else 1.0
        denom = denom if denom > 0 else 1.0
        return _clip01(np.abs(vals) / denom)
    mapping = {
        "calm": 0.15, "low": 0.25, "normal": 0.50, "medium": 0.50,
        "moderate": 0.60, "high": 0.80, "volatile": 0.90, "extreme": 1.00,
    }
    labels = raw.astype(str).str.strip().str.lower().fillna("unknown")
    return labels.map(mapping).fillna(0.5).to_numpy(dtype=float)


def _resolve_ma_distance(df: pd.DataFrame, n: int) -> np.ndarray:
    cols = [
        c for c in ("ma_5_dist_pct", "ma_10_dist_pct", "ma_20_dist_pct",
                    "ma_50_dist_pct", "ma_200_dist_pct")
        if c in df.columns
    ]
    if not cols:
        return np.zeros(n, dtype=float)
    arr = np.column_stack([_to_float(df[c], n) for c in cols])
    mean_abs = np.nanmean(np.abs(arr), axis=1)
    return np.tanh(np.nan_to_num(mean_abs, nan=0.0) / 2.0)


def _resolve_event_mask(df: pd.DataFrame, n: int) -> np.ndarray:
    if "signal" in df.columns:
        return _to_float(df["signal"], n) != 0
    if "is_event" in df.columns:
        return _to_float(df["is_event"], n) > 0.5
    return np.ones(n, dtype=bool)


def _resolve_event_direction(df: pd.DataFrame, n: int) -> np.ndarray:
    if "pivot_direction_binary" in df.columns:
        pdb = _to_float(df["pivot_direction_binary"], n)
        return np.where(pdb < 0.5, 1, -1).astype(np.int8)
    if "signal" in df.columns:
        sig = _to_float(df["signal"], n)
        return np.where(sig > 0, 1, np.where(sig < 0, -1, 0)).astype(np.int8)
    return np.zeros(n, dtype=np.int8)


# ---------------------------------------------------------------------------
# Default weight profile for BUY scoring
# ---------------------------------------------------------------------------

DEFAULT_BUY_WEIGHTS: Dict[str, float] = {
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
class BuyEngineConfig:
    """Configuration for the independent BUY engine.

    All thresholds are BUY-specific; SELL thresholds live in SellEngineConfig.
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
    weights: Dict[str, float] = field(default_factory=lambda: dict(DEFAULT_BUY_WEIGHTS))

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
    def from_dict(cls, data: Dict[str, Any]) -> "BuyEngineConfig":
        if not isinstance(data, dict):
            return cls()
        allowed = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        # weight key aliases for backward compatibility
        raw_weights = data.get("weights") or data.get("feature_weights") or {}
        alias_map = {
            "lstm_prob": "primary_prob",
            "quality_score": "lstm_score",
            "pivot_distance": "ma_distance",
            "volatility": "volatility_regime",
            "momentum": "directional_edge",
        }
        weights = dict(DEFAULT_BUY_WEIGHTS)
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
class BuyEngineResult:
    """Output produced by the BUY engine for a single DataFrame."""

    candidate: np.ndarray   # bool — passed event-direction filter
    accept: np.ndarray      # bool — passed all filters (candidate + score)
    score: np.ndarray       # float — weighted composite score
    buy_prob: np.ndarray    # raw BUY probability
    sell_prob: np.ndarray   # raw SELL probability (for reference / directional edge)
    directional_edge: np.ndarray  # buy_prob - sell_prob
    event_mask: np.ndarray  # bool — rows that are events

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
            "mean_buy_prob_accepted": float(np.mean(self.buy_prob[self.accept])) if self.n_accepted else 0.0,
        }


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------

class BuyEngine:
    """Independent BUY-side signal engine.

    Generates raw BUY signals, computes composite scores, and applies
    BUY-specific filter thresholds.  There is NO shared threshold logic
    with the SELL side.

    Args:
        config: BuyEngineConfig instance. Defaults to a permissive config.
    """

    def __init__(self, config: Optional[BuyEngineConfig] = None) -> None:
        self.config = config or BuyEngineConfig()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate(self, df: pd.DataFrame) -> BuyEngineResult:
        """Generate BUY signals for an event DataFrame.

        Args:
            df: Event DataFrame with LSTM probabilities and feature columns.

        Returns:
            BuyEngineResult with candidate mask, accept mask, scores, and
            supporting arrays.
        """
        n = len(df)
        cfg = self.config

        if not bool(cfg.enabled):
            zeros = np.zeros(n, dtype=bool)
            return BuyEngineResult(
                candidate=zeros.copy(),
                accept=zeros.copy(),
                score=np.zeros(n, dtype=float),
                buy_prob=np.zeros(n, dtype=float),
                sell_prob=np.zeros(n, dtype=float),
                directional_edge=np.zeros(n, dtype=float),
                event_mask=_resolve_event_mask(df, n),
            )

        buy_prob = _resolve_buy_prob(df, n)
        sell_prob = _resolve_sell_prob(df, n)
        directional_edge = buy_prob - sell_prob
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
        candidate &= buy_prob >= float(cfg.min_primary_prob)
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
            candidate &= sell_prob <= float(cfg.max_opposite_prob)
        if cfg.max_atr is not None:
            candidate &= atr <= float(cfg.max_atr)
        if cfg.max_volatility_regime is not None:
            candidate &= volatility_regime <= float(cfg.max_volatility_regime)
        if cfg.max_ma_distance is not None:
            candidate &= ma_distance <= float(cfg.max_ma_distance)
        if bool(cfg.require_event_direction_match):
            candidate &= event_direction == 1  # BUY side = +1

        # --- composite score ---
        feature_map = {
            "primary_prob": buy_prob,
            "lstm_prob": buy_prob,
            "opposite_prob": sell_prob,
            "pivot_prob": pivot_prob,
            "confidence": confidence,
            "lstm_score": lstm_score,
            "pivot_score": pivot_score,
            "quality_tier": _clip01(quality_tier_raw / max(3.0, float(np.nanmax(quality_tier_raw)) if len(quality_tier_raw) else 3.0)),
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

        return BuyEngineResult(
            candidate=candidate,
            accept=accept,
            score=score,
            buy_prob=buy_prob,
            sell_prob=sell_prob,
            directional_edge=directional_edge,
            event_mask=event_mask,
        )
