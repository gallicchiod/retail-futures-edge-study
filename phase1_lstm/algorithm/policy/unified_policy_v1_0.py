#!/usr/bin/env python3
"""Unified Policy v1.0.

BUY and SELL decisioning are modeled as two fully independent pipelines that
consume causal post-LSTM/event features and then arbitrate into a single trade
signal per event row.

.. warning:: PRODUCTION_DIRECT_MODE
    When ``PRODUCTION_DIRECT_MODE=1`` is set, importing this module raises
    ``RuntimeError``.  The production_direct architecture uses
    ``algorithm/direct/engine.py`` (DirectScoringEngine) instead of any event policy.
    Use ``scripts/run_direct_pipeline.py`` for the official production runner.

.. deprecated::
    ``unified_policy_v1_0`` is superseded by the Dual Engine Architecture
    (``algorithm/engine/buy_engine.py``, ``algorithm/engine/sell_engine.py``,
    ``algorithm/orchestrator/unified_execution.py``).  New integrations should
    use the orchestrator's ``run_full_pipeline()`` method.  This module remains
    active for backward-compatibility validation and will be removed in a future
    major release.  Set the environment variable
    ``UNIFIED_POLICY_V1_0_SUPPRESS_DEPRECATION=1`` to silence this warning.
"""

from __future__ import annotations

import os as _os
import warnings as _warnings

if _os.environ.get("PRODUCTION_DIRECT_MODE", "").strip() in ("1", "true"):
    raise RuntimeError(
        "[PRODUCTION_DIRECT_MODE] algorithm/policy/unified_policy_v1_0.py is "
        "HARD_FAIL in production_direct mode.  "
        "Use scripts/run_direct_pipeline.py + DirectScoringEngine instead."
    )

if _os.environ.get("UNIFIED_POLICY_V1_0_SUPPRESS_DEPRECATION", "").strip() not in ("1", "true"):
    _warnings.warn(
        "[DEPRECATED] algorithm/policy/unified_policy_v1_0.py (unified_policy_v1_0) is "
        "superseded by the Dual Engine Architecture: use "
        "algorithm/engine/buy_engine.BuyEngine + "
        "algorithm/engine/sell_engine.SellEngine + "
        "algorithm/orchestrator/unified_execution.UnifiedExecutionOrchestrator "
        "for new integrations. "
        "Set UNIFIED_POLICY_V1_0_SUPPRESS_DEPRECATION=1 to silence this warning.",
        DeprecationWarning,
        stacklevel=2,
    )

from collections import Counter, deque
from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple

import numpy as np
import pandas as pd

from algorithm.policy.unified_policy_v4_pivot_event import (
    V4PivotEventExecutionConfig,
    UnifiedPolicyV4PivotEvent,
    _get_quality_tier_array,
    _none_if_nan,
    _stable_hash_dict,
)


REQUIRED_COLS = {"timestamp"}

DEFAULT_SIDE_WEIGHTS: Dict[str, float] = {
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


def _clip01(arr: np.ndarray) -> np.ndarray:
    return np.clip(np.nan_to_num(arr, nan=0.0, posinf=1.0, neginf=0.0), 0.0, 1.0)


def _series_to_float_array(series: Any, n: int, default: float = 0.0) -> np.ndarray:
    if series is None:
        return np.full(n, default, dtype=float)
    try:
        return pd.to_numeric(series, errors="coerce").fillna(default).to_numpy(dtype=float)
    except Exception:
        return np.full(n, default, dtype=float)


def _resolve_probabilities(df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
    n = len(df)
    confidence = _series_to_float_array(
        df["confidence_score"] if "confidence_score" in df.columns else None,
        n,
        default=1.0,
    )
    buy_prob = np.zeros(n, dtype=float)
    for col in ("lstm_buy_prob", "lstm_dir_prob_2"):
        if col in df.columns:
            candidate = _series_to_float_array(df[col], n)
            if np.any(candidate > 0):
                buy_prob = candidate
                break
    if not np.any(buy_prob > 0) and "direction_buy" in df.columns:
        buy_prob = _series_to_float_array(df["direction_buy"], n) * confidence

    sell_prob = np.zeros(n, dtype=float)
    for col in ("lstm_sell_prob", "lstm_dir_prob_1"):
        if col in df.columns:
            candidate = _series_to_float_array(df[col], n)
            if np.any(candidate > 0):
                sell_prob = candidate
                break
    if not np.any(sell_prob > 0) and "direction_sell" in df.columns:
        sell_prob = _series_to_float_array(df["direction_sell"], n) * confidence

    return _clip01(buy_prob), _clip01(sell_prob)


def _resolve_event_score(df: pd.DataFrame) -> np.ndarray:
    n = len(df)
    for col in ("event_score", "lstm_event_score", "lstm_score", "score"):
        if col in df.columns:
            return _series_to_float_array(df[col], n)
    return np.zeros(n, dtype=float)


def _resolve_score_like(df: pd.DataFrame, n: int) -> np.ndarray:
    for col in ("lstm_score", "event_score", "lstm_event_score", "score"):
        if col in df.columns:
            return _clip01(_series_to_float_array(df[col], n))
    return np.zeros(n, dtype=float)


def _resolve_volatility_regime(df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
    n = len(df)
    if "volatility_regime" not in df.columns:
        return np.zeros(n, dtype=float), np.array(["unknown"] * n, dtype=object)

    raw = df["volatility_regime"]
    numeric = pd.to_numeric(raw, errors="coerce")
    if numeric.notna().any():
        vals = numeric.fillna(0.0).to_numpy(dtype=float)
        denom = float(np.nanpercentile(np.abs(vals), 95)) if np.any(np.isfinite(vals)) else 1.0
        denom = denom if denom > 0 else 1.0
        return _clip01(np.abs(vals) / denom), raw.astype(str).fillna("unknown").to_numpy(dtype=object)

    mapping = {
        "calm": 0.15,
        "low": 0.25,
        "normal": 0.50,
        "medium": 0.50,
        "moderate": 0.60,
        "high": 0.80,
        "volatile": 0.90,
        "extreme": 1.00,
    }
    labels = raw.astype(str).str.strip().str.lower().fillna("unknown")
    values = labels.map(mapping).fillna(0.5).to_numpy(dtype=float)
    return values, labels.to_numpy(dtype=object)


def _resolve_time_of_day(df: pd.DataFrame) -> np.ndarray:
    n = len(df)
    if "timestamp" not in df.columns:
        return np.zeros(n, dtype=float)
    ts = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    minutes = (ts.dt.hour * 60 + ts.dt.minute).fillna(0).to_numpy(dtype=float)
    return minutes / (24.0 * 60.0)


def _resolve_ma_distance(df: pd.DataFrame) -> np.ndarray:
    cols = [
        c
        for c in ("ma_5_dist_pct", "ma_10_dist_pct", "ma_20_dist_pct", "ma_50_dist_pct", "ma_200_dist_pct")
        if c in df.columns
    ]
    n = len(df)
    if not cols:
        return np.zeros(n, dtype=float)
    arr = np.column_stack([_series_to_float_array(df[c], n) for c in cols])
    mean_abs = np.nanmean(np.abs(arr), axis=1)
    return np.tanh(np.nan_to_num(mean_abs, nan=0.0) / 2.0)


def _resolve_event_direction(df: pd.DataFrame) -> np.ndarray:
    n = len(df)
    if "pivot_direction_binary" in df.columns:
        pdb = _series_to_float_array(df["pivot_direction_binary"], n)
        return np.where(pdb < 0.5, 1, -1).astype(np.int8)
    if "signal" in df.columns:
        sig = _series_to_float_array(df["signal"], n)
        return np.where(sig > 0, 1, np.where(sig < 0, -1, 0)).astype(np.int8)
    return np.zeros(n, dtype=np.int8)


def _resolve_event_mask(df: pd.DataFrame) -> np.ndarray:
    n = len(df)
    if "signal" in df.columns:
        sig = _series_to_float_array(df["signal"], n)
        return sig != 0
    if "is_event" in df.columns:
        return _series_to_float_array(df["is_event"], n) > 0.5
    return np.ones(n, dtype=bool)


def _resolve_day_keys(df: pd.DataFrame) -> np.ndarray:
    n = len(df)
    if "timestamp" not in df.columns:
        return (np.arange(n) // 1440).astype(str)
    ts = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    try:
        day = ts.dt.tz_convert("Europe/Zurich").dt.strftime("%Y-%m-%d")
    except Exception:
        day = ts.dt.strftime("%Y-%m-%d")
    return day.fillna("unknown").to_numpy(dtype=object)


def _resolve_bar_positions(df: pd.DataFrame) -> np.ndarray:
    n = len(df)
    if n == 0:
        return np.zeros(0, dtype=float)

    if "bars_since_prev_signal" in df.columns:
        gaps = pd.to_numeric(df["bars_since_prev_signal"], errors="coerce").fillna(1.0).to_numpy(dtype=float)
        pos = np.zeros(n, dtype=float)
        for i in range(1, n):
            step = gaps[i]
            if not np.isfinite(step) or step <= 0:
                step = 1.0
            pos[i] = pos[i - 1] + float(step)
        return pos

    if "minutes_since_prev_signal" in df.columns:
        gaps = pd.to_numeric(df["minutes_since_prev_signal"], errors="coerce").fillna(1.0).to_numpy(dtype=float)
        pos = np.zeros(n, dtype=float)
        for i in range(1, n):
            step = gaps[i]
            if not np.isfinite(step) or step <= 0:
                step = 1.0
            pos[i] = pos[i - 1] + float(step)
        return pos

    if "timestamp" in df.columns:
        ts_raw = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
        try:
            pos = (ts_raw.astype("int64") // 10**9 // 60).to_numpy(dtype=float)
            pos = np.where(np.isfinite(pos), pos, np.nan)
            if np.isfinite(pos[0]):
                pos = pos - pos[0]
            else:
                pos = np.nan_to_num(pos, nan=0.0)
            return pos
        except Exception:
            pass

    return np.arange(n, dtype=float)


def _rank_candidates_by_day(
    day_keys: np.ndarray,
    candidate: np.ndarray,
    score: np.ndarray,
    top_n_per_day: Optional[int],
) -> Tuple[np.ndarray, np.ndarray]:
    rank = np.zeros(len(score), dtype=int)
    accepted = candidate.copy()

    limit = None
    if top_n_per_day is not None:
        try:
            limit = max(int(top_n_per_day), 0)
        except Exception:
            limit = 0

    grouped: Dict[Any, list[int]] = {}
    for idx, is_candidate in enumerate(candidate):
        if bool(is_candidate):
            grouped.setdefault(day_keys[idx], []).append(idx)

    for idxs in grouped.values():
        ordered = sorted(idxs, key=lambda i: (-float(score[i]), i))
        for pos, idx in enumerate(ordered, start=1):
            rank[idx] = pos
            if limit is not None and limit > 0 and pos > limit:
                accepted[idx] = False
        if limit == 0:
            for idx in ordered:
                accepted[idx] = False

    return accepted, rank


@dataclass
class UnifiedPolicyV1_0SideConfig:
    enabled: bool = True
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
    min_gap_bars: Optional[int] = None
    top_n_per_day: Optional[int] = None
    weights: Dict[str, float] = field(default_factory=lambda: dict(DEFAULT_SIDE_WEIGHTS))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "enabled": bool(self.enabled),
            "require_event_direction_match": bool(self.require_event_direction_match),
            "min_primary_prob": float(self.min_primary_prob),
            "max_opposite_prob": (_none_if_nan(self.max_opposite_prob) if self.max_opposite_prob is not None else None),
            "min_pivot_prob": float(self.min_pivot_prob),
            "min_confidence": float(self.min_confidence),
            "min_pivot_score": float(self.min_pivot_score),
            "min_quality_tier": int(self.min_quality_tier),
            "min_event_score": float(self.min_event_score),
            "min_lstm_score": float(self.min_lstm_score),
            "min_directional_edge": float(self.min_directional_edge),
            "min_atr": float(self.min_atr),
            "max_atr": (_none_if_nan(self.max_atr) if self.max_atr is not None else None),
            "min_volatility_regime": float(self.min_volatility_regime),
            "max_volatility_regime": (
                _none_if_nan(self.max_volatility_regime)
                if self.max_volatility_regime is not None
                else None
            ),
            "min_ma_distance": float(self.min_ma_distance),
            "max_ma_distance": (
                _none_if_nan(self.max_ma_distance)
                if self.max_ma_distance is not None
                else None
            ),
            "min_score_final": float(self.min_score_final),
            "min_gap_bars": (_none_if_nan(self.min_gap_bars) if self.min_gap_bars is not None else None),
            "top_n_per_day": (_none_if_nan(self.top_n_per_day) if self.top_n_per_day is not None else None),
            "weights": {str(k): float(v) for k, v in (self.weights or {}).items()},
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UnifiedPolicyV1_0SideConfig":
        if not isinstance(data, dict):
            return cls()
        data = dict(data)
        if "min_score_final" not in data and "min_score" in data:
            data["min_score_final"] = data["min_score"]
        if "min_event_score" not in data and "min_feature_strength" in data:
            data["min_event_score"] = data["min_feature_strength"]
        if "min_lstm_score" not in data and "min_quality_score" in data:
            data["min_lstm_score"] = data["min_quality_score"]
        if "min_volatility_regime" not in data and "min_volatility" in data:
            data["min_volatility_regime"] = data["min_volatility"]
        allowed = {k: data[k] for k in data.keys() if k in cls.__dataclass_fields__}
        weights = dict(DEFAULT_SIDE_WEIGHTS)
        raw_weights = data.get("weights")
        if raw_weights is None:
            raw_weights = data.get("feature_weights") or {}
        alias_map = {
            "lstm_prob": "primary_prob",
            "quality_score": "lstm_score",
            "pivot_distance": "ma_distance",
            "volatility": "volatility_regime",
            "momentum": "directional_edge",
        }
        if isinstance(raw_weights, dict):
            for key, val in raw_weights.items():
                try:
                    mapped = alias_map.get(str(key), str(key))
                    weights[mapped] = float(val)
                except Exception:
                    continue
        allowed["weights"] = weights
        for optional in (
            "max_opposite_prob",
            "max_atr",
            "max_volatility_regime",
            "max_ma_distance",
            "min_gap_bars",
            "top_n_per_day",
        ):
            if optional in allowed:
                allowed[optional] = _none_if_nan(allowed[optional])
        return cls(**allowed)


@dataclass
class UnifiedPolicyV1_0SignalConfig:
    family: str = "baseline"
    variant: str = "custom"
    allow_buy: bool = True
    allow_sell: bool = True
    require_signal_column: bool = True
    conflict_resolution: str = "higher_score"
    density_governor_enabled: bool = False
    density_max_trades_per_day: float = 7.0
    spacing_aware_enabled: bool = False
    spacing_mode: str = "none"
    spacing_bars: Optional[int] = None
    spacing_side_aware: bool = False
    crowding_penalty_weight: float = 0.0
    crowding_penalty_decay_bars: Optional[int] = None
    buy_pipeline: UnifiedPolicyV1_0SideConfig = field(default_factory=UnifiedPolicyV1_0SideConfig)
    sell_pipeline: UnifiedPolicyV1_0SideConfig = field(default_factory=UnifiedPolicyV1_0SideConfig)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "family": str(self.family),
            "variant": str(self.variant),
            "allow_buy": bool(self.allow_buy),
            "allow_sell": bool(self.allow_sell),
            "require_signal_column": bool(self.require_signal_column),
            "conflict_resolution": str(self.conflict_resolution),
            "density_governor_enabled": bool(self.density_governor_enabled),
            "density_max_trades_per_day": float(self.density_max_trades_per_day),
            "spacing_aware_enabled": bool(self.spacing_aware_enabled),
            "spacing_mode": str(self.spacing_mode),
            "spacing_bars": (_none_if_nan(self.spacing_bars) if self.spacing_bars is not None else None),
            "spacing_side_aware": bool(self.spacing_side_aware),
            "crowding_penalty_weight": float(self.crowding_penalty_weight),
            "crowding_penalty_decay_bars": (
                _none_if_nan(self.crowding_penalty_decay_bars)
                if self.crowding_penalty_decay_bars is not None
                else None
            ),
            "buy_pipeline": self.buy_pipeline.to_dict(),
            "sell_pipeline": self.sell_pipeline.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UnifiedPolicyV1_0SignalConfig":
        if not isinstance(data, dict):
            return cls()
        allowed = {k: data[k] for k in data.keys() if k in cls.__dataclass_fields__}
        for optional in ("spacing_bars", "crowding_penalty_decay_bars"):
            if optional in allowed:
                allowed[optional] = _none_if_nan(allowed[optional])
        allowed["buy_pipeline"] = UnifiedPolicyV1_0SideConfig.from_dict(data.get("buy_pipeline") or {})
        allowed["sell_pipeline"] = UnifiedPolicyV1_0SideConfig.from_dict(data.get("sell_pipeline") or {})
        return cls(**allowed)

    def get_hash(self) -> str:
        return _stable_hash_dict(self.to_dict())


class UnifiedPolicyV1_0:
    """Causal post-LSTM policy with separated BUY and SELL pipelines."""

    def __init__(
        self,
        signal_config: Optional[UnifiedPolicyV1_0SignalConfig] = None,
        execution_config: Optional[V4PivotEventExecutionConfig] = None,
    ) -> None:
        self.signal_config = signal_config or UnifiedPolicyV1_0SignalConfig()
        self.execution_config = execution_config or V4PivotEventExecutionConfig()

    def _resolve_feature_bank(self, df: pd.DataFrame) -> Dict[str, np.ndarray]:
        n = len(df)
        buy_prob, sell_prob = _resolve_probabilities(df)
        lstm_score = _resolve_score_like(df, n)
        pivot_prob = _clip01(_series_to_float_array(df.get("lstm_pivot_prob"), n))
        if not np.any(pivot_prob > 0) and np.any(lstm_score > 0):
            pivot_prob = lstm_score.copy()
        confidence = _clip01(_series_to_float_array(df.get("lstm_confidence_weight"), n))
        if not np.any(confidence > 0):
            confidence = _clip01(_series_to_float_array(df.get("confidence_score"), n))
        if not np.any(confidence > 0) and np.any(lstm_score > 0):
            confidence = lstm_score.copy()
        pivot_score_raw = np.maximum(UnifiedPolicyV4PivotEvent._get_pivot_score_array(df), 0.0)
        pivot_score = np.tanh(pivot_score_raw)
        quality_tier_raw = _get_quality_tier_array(df)
        denom = float(max(3.0, np.nanmax(quality_tier_raw) if len(quality_tier_raw) else 3.0))
        quality_tier = _clip01(quality_tier_raw / denom)
        event_score_raw = np.maximum(_resolve_event_score(df), 0.0)
        event_score = np.tanh(event_score_raw)
        atr_raw = np.maximum(_series_to_float_array(df.get("atr"), n), 0.0)
        atr_scale = float(np.nanmedian(atr_raw[np.isfinite(atr_raw)])) if np.any(np.isfinite(atr_raw)) else 1.0
        atr_scale = atr_scale if atr_scale > 0 else 1.0
        atr = np.tanh(atr_raw / atr_scale)
        volatility_regime, volatility_label = _resolve_volatility_regime(df)
        time_of_day = _resolve_time_of_day(df)
        ma_distance = _resolve_ma_distance(df)
        event_direction = _resolve_event_direction(df)
        event_mask = _resolve_event_mask(df)
        bar_position = _resolve_bar_positions(df)

        return {
            "buy_prob": buy_prob,
            "sell_prob": sell_prob,
            "pivot_prob": pivot_prob,
            "confidence": confidence,
            "lstm_score": lstm_score,
            "pivot_score_raw": pivot_score_raw,
            "pivot_score": pivot_score,
            "quality_tier_raw": quality_tier_raw.astype(int),
            "quality_tier": quality_tier,
            "event_score_raw": event_score_raw,
            "event_score": event_score,
            "atr": atr,
            "volatility_regime": volatility_regime,
            "volatility_label": volatility_label,
            "time_of_day": time_of_day,
            "ma_distance": ma_distance,
            "event_direction": event_direction,
            "event_mask": event_mask,
            "bar_position": bar_position,
        }

    def _compute_side(
        self,
        *,
        side: int,
        side_cfg: UnifiedPolicyV1_0SideConfig,
        features: Dict[str, np.ndarray],
        day_keys: np.ndarray,
    ) -> Dict[str, np.ndarray]:
        primary_prob = features["buy_prob"] if side == 1 else features["sell_prob"]
        opposite_prob = features["sell_prob"] if side == 1 else features["buy_prob"]
        directional_edge = primary_prob - opposite_prob

        candidate = features["event_mask"].copy() & bool(side_cfg.enabled)
        candidate &= primary_prob >= float(side_cfg.min_primary_prob)
        candidate &= features["pivot_prob"] >= float(side_cfg.min_pivot_prob)
        candidate &= features["confidence"] >= float(side_cfg.min_confidence)
        candidate &= features["pivot_score_raw"] >= float(side_cfg.min_pivot_score)
        candidate &= features["quality_tier_raw"] >= int(side_cfg.min_quality_tier)
        candidate &= features["event_score_raw"] >= float(side_cfg.min_event_score)
        candidate &= features["lstm_score"] >= float(side_cfg.min_lstm_score)
        candidate &= directional_edge >= float(side_cfg.min_directional_edge)
        candidate &= features["atr"] >= float(side_cfg.min_atr)
        candidate &= features["volatility_regime"] >= float(side_cfg.min_volatility_regime)
        candidate &= features["ma_distance"] >= float(side_cfg.min_ma_distance)

        if side_cfg.max_opposite_prob is not None:
            candidate &= opposite_prob <= float(side_cfg.max_opposite_prob)
        if side_cfg.max_atr is not None:
            candidate &= features["atr"] <= float(side_cfg.max_atr)
        if side_cfg.max_volatility_regime is not None:
            candidate &= features["volatility_regime"] <= float(side_cfg.max_volatility_regime)
        if side_cfg.max_ma_distance is not None:
            candidate &= features["ma_distance"] <= float(side_cfg.max_ma_distance)
        if bool(side_cfg.require_event_direction_match):
            candidate &= features["event_direction"] == side

        feature_map = {
            "primary_prob": primary_prob,
            "lstm_prob": primary_prob,
            "opposite_prob": opposite_prob,
            "pivot_prob": features["pivot_prob"],
            "confidence": features["confidence"],
            "lstm_score": features["lstm_score"],
            "pivot_score": features["pivot_score"],
            "quality_tier": features["quality_tier"],
            "event_score": features["event_score"],
            "feature_strength": features["event_score"],
            "atr": features["atr"],
            "volatility_regime": features["volatility_regime"],
            "volatility": features["volatility_regime"],
            "time_of_day": features["time_of_day"],
            "ma_distance": features["ma_distance"],
            "pivot_distance": features["ma_distance"],
            "directional_edge": directional_edge,
            "momentum": directional_edge,
        }
        score_final = np.zeros(len(primary_prob), dtype=float)
        for name, weight in (side_cfg.weights or {}).items():
            arr = feature_map.get(name)
            if arr is None:
                continue
            score_final += float(weight) * np.nan_to_num(arr, nan=0.0)

        candidate &= score_final >= float(side_cfg.min_score_final)
        accepted, priority_rank = _rank_candidates_by_day(day_keys, candidate, score_final, side_cfg.top_n_per_day)
        return {
            "candidate": candidate,
            "accept": accepted,
            "score": score_final,
            "priority_rank": priority_rank,
            "directional_edge": directional_edge,
        }

    def _spacing_window_bars(self) -> float:
        cfg = self.signal_config
        spacing = getattr(cfg, "spacing_bars", None)
        if spacing is None:
            spacing = getattr(self.execution_config, "min_gap_bars", 0)
        try:
            return float(spacing or 0.0)
        except Exception:
            return 0.0

    def _spacing_window_bars_for_side(self, side: int) -> float:
        side_cfg = self.signal_config.buy_pipeline if side > 0 else self.signal_config.sell_pipeline
        side_spacing = getattr(side_cfg, "min_gap_bars", None)
        if side_spacing is not None:
            try:
                return float(side_spacing or 0.0)
            except Exception:
                pass
        return self._spacing_window_bars()

    def _apply_spacing_aware_selection(
        self,
        signal: np.ndarray,
        score: np.ndarray,
        event_type_used: np.ndarray,
        action_reason: np.ndarray,
        bar_position: np.ndarray,
    ) -> Dict[str, np.ndarray | int]:
        cfg = self.signal_config
        if not bool(getattr(cfg, "spacing_aware_enabled", False)):
            zeros = np.zeros(len(signal), dtype=float)
            return {
                "signal": signal.copy(),
                "score": score.copy(),
                "penalty": zeros,
                "cluster_id": np.zeros(len(signal), dtype=int),
                "suppressed": 0,
                "suppressed_buy": 0,
                "suppressed_sell": 0,
            }

        mode = str(getattr(cfg, "spacing_mode", "none") or "none").strip().lower()
        spacing_bars = self._spacing_window_bars()
        decay_bars = getattr(cfg, "crowding_penalty_decay_bars", None)
        if decay_bars is None:
            decay_bars = spacing_bars
        try:
            decay_bars = float(decay_bars or 0.0)
        except Exception:
            decay_bars = 0.0
        penalty_weight = float(getattr(cfg, "crowding_penalty_weight", 0.0) or 0.0)
        side_aware = bool(getattr(cfg, "spacing_side_aware", False))

        out_signal = signal.copy()
        out_score = score.copy()
        penalty = np.zeros(len(signal), dtype=float)
        cluster_id = np.zeros(len(signal), dtype=int)
        suppressed = 0
        suppressed_buy = 0
        suppressed_sell = 0

        selected_positions: Dict[str, deque] = {"GLOBAL": deque(), "BUY": deque(), "SELL": deque()}
        cluster_last_pos: Dict[str, float] = {"GLOBAL": -np.inf, "BUY": -np.inf, "SELL": -np.inf}
        cluster_counts: Dict[str, int] = {"GLOBAL": 0, "BUY": 0, "SELL": 0}

        for i, sig in enumerate(signal):
            side = int(sig)
            if side == 0:
                continue

            key = "BUY" if side > 0 else "SELL"
            state_key = key if side_aware else "GLOBAL"
            state = selected_positions[state_key]
            pos_i = float(bar_position[i]) if i < len(bar_position) else float(i)
            if not np.isfinite(pos_i):
                pos_i = float(i)

            side_spacing_bars = self._spacing_window_bars_for_side(side)

            while state and side_spacing_bars > 0 and state[0][0] < pos_i - side_spacing_bars:
                state.popleft()

            recent = list(state)
            gap_hit = bool(recent) if side_spacing_bars > 0 else False

            if side_spacing_bars > 0:
                last_cluster = cluster_last_pos[state_key]
                if pos_i - last_cluster > side_spacing_bars:
                    cluster_counts[state_key] += 1
                cluster_last_pos[state_key] = pos_i
                cluster_id[i] = int(cluster_counts[state_key])

            if mode == "crowding_penalty":
                window = decay_bars if decay_bars > 0 else max(side_spacing_bars, 1.0)
                crowding = 0.0
                for recent_pos, _recent_score in recent:
                    dist = max(pos_i - recent_pos, 0.0)
                    crowding += max(0.0, 1.0 - (dist / window))
                penalty[i] = penalty_weight * crowding
                adjusted = float(score[i]) - float(penalty[i])
                out_score[i] = adjusted
                if adjusted < float(score[i]):
                    action_reason[i] = "CROWDING_PENALIZED"
                if adjusted < float(self.signal_config.buy_pipeline.min_score_final if side > 0 else self.signal_config.sell_pipeline.min_score_final):
                    out_signal[i] = 0
                    action_reason[i] = "SPACING_BLOCKED"
                    suppressed += 1
                    if side > 0:
                        suppressed_buy += 1
                    else:
                        suppressed_sell += 1
                    continue
                state.append((pos_i, adjusted))
                continue

            if mode in {"hard_gap", "cluster_head"} and gap_hit:
                out_signal[i] = 0
                action_reason[i] = "SPACING_BLOCKED"
                suppressed += 1
                if side > 0:
                    suppressed_buy += 1
                else:
                    suppressed_sell += 1
                continue

            state.append((pos_i, float(score[i])))

        return {
            "signal": out_signal,
            "score": out_score,
            "penalty": penalty,
            "cluster_id": cluster_id,
            "suppressed": suppressed,
            "suppressed_buy": suppressed_buy,
            "suppressed_sell": suppressed_sell,
        }

    def _apply_density_governor(self, signal: np.ndarray, timestamps: pd.Series, action_reason: np.ndarray) -> int:
        cfg = self.signal_config
        if not bool(getattr(cfg, "density_governor_enabled", False)):
            return 0

        max_per_day = float(getattr(cfg, "density_max_trades_per_day", 7.0) or 0.0)
        if max_per_day <= 0:
            return 0

        density_blocked = 0
        ts_raw = pd.to_datetime(timestamps, utc=True, errors="coerce")
        try:
            ts_minutes = (ts_raw.astype("int64") // 10**9 // 60).to_numpy(dtype=float)
        except Exception:
            ts_minutes = np.arange(len(signal), dtype=float)
        window_minutes = 24.0 * 60.0
        window_deque: deque = deque()
        for i, s in enumerate(signal):
            if int(s) == 0:
                continue
            t_i = ts_minutes[i]
            while window_deque and window_deque[0] <= t_i - window_minutes:
                window_deque.popleft()
            if len(window_deque) >= max_per_day:
                signal[i] = 0
                action_reason[i] = "DENSITY_BLOCKED"
                density_blocked += 1
            else:
                window_deque.append(t_i)
        return density_blocked

    def generate_signals(
        self,
        df: pd.DataFrame,
        verbose: bool = True,
        include_base_columns: bool = False,
    ) -> pd.DataFrame:
        missing = REQUIRED_COLS - set(df.columns)
        if missing:
            raise ValueError(f"Missing required columns for Unified Policy v1.0: {sorted(missing)}")

        cfg = self.signal_config
        n = len(df)
        df = df.copy()

        if cfg.require_signal_column and "signal" not in df.columns:
            raise ValueError("Unified Policy v1.0 expects an event dataframe with a detection 'signal' column.")
        if "signal" not in df.columns:
            is_bar_like = any(c in df.columns for c in ("close", "open", "high", "low"))
            if n >= 20000 and is_bar_like:
                raise ValueError(
                    "Unified Policy v1.0 expects a sparse events dataframe. Pass event rows or include a sparse detection 'signal' column."
                )

        features = self._resolve_feature_bank(df)
        if not np.any(features["buy_prob"] > 0) and not np.any(features["sell_prob"] > 0):
            raise ValueError("Unified Policy v1.0 requires buy/sell probabilities (lstm_buy_prob/lstm_sell_prob or lstm_dir_prob_2/1).")

        if verbose:
            print(f"[UnifiedPolicyV1_0] Generating signals for {n:,} events...")

        day_keys = _resolve_day_keys(df)
        buy = self._compute_side(side=1, side_cfg=cfg.buy_pipeline, features=features, day_keys=day_keys)
        sell = self._compute_side(side=-1, side_cfg=cfg.sell_pipeline, features=features, day_keys=day_keys)

        buy_accept = buy["accept"] & bool(cfg.allow_buy)
        sell_accept = sell["accept"] & bool(cfg.allow_sell)

        signal = np.zeros(n, dtype=np.int8)
        pre_spacing_signal = np.zeros(n, dtype=np.int8)
        action_reason = np.array(["NO_EVENT"] * n, dtype=object)
        event_type_used = np.array(["NONE"] * n, dtype=object)
        reason_flags = np.zeros(n, dtype=np.int32)
        pre_spacing_score = np.zeros(n, dtype=float)
        final_priority_rank = np.zeros(n, dtype=int)

        for i in range(n):
            if not bool(features["event_mask"][i]):
                action_reason[i] = "NO_EVENT"
                continue

            buy_ok = bool(buy_accept[i])
            sell_ok = bool(sell_accept[i])
            if not buy_ok and not sell_ok:
                action_reason[i] = "GATED_OUT"
                continue

            chosen = 0
            if buy_ok and not sell_ok:
                chosen = 1
                action_reason[i] = "BUY_ACCEPT"
            elif sell_ok and not buy_ok:
                chosen = -1
                action_reason[i] = "SELL_ACCEPT"
            else:
                conflict = str(cfg.conflict_resolution or "higher_score").strip().lower()
                if conflict == "buy_first":
                    chosen = 1
                elif conflict == "sell_first":
                    chosen = -1
                else:
                    chosen = 1 if float(buy["score"][i]) >= float(sell["score"][i]) else -1
                action_reason[i] = "CONFLICT_BUY" if chosen == 1 else "CONFLICT_SELL"

            pre_spacing_signal[i] = chosen
            signal[i] = chosen
            if chosen == 1:
                pre_spacing_score[i] = float(buy["score"][i])
                final_priority_rank[i] = int(buy["priority_rank"][i])
                event_type_used[i] = "BUY"
            else:
                pre_spacing_score[i] = float(sell["score"][i])
                final_priority_rank[i] = int(sell["priority_rank"][i])
                event_type_used[i] = "SELL"

        spacing_result = self._apply_spacing_aware_selection(
            signal=signal,
            score=pre_spacing_score,
            event_type_used=event_type_used,
            action_reason=action_reason,
            bar_position=features["bar_position"],
        )
        spacing_signal = np.asarray(spacing_result["signal"], dtype=np.int8)
        spacing_score = np.asarray(spacing_result["score"], dtype=float)
        spacing_penalty = np.asarray(spacing_result["penalty"], dtype=float)
        spacing_cluster_id = np.asarray(spacing_result["cluster_id"], dtype=int)
        signal = spacing_signal.copy()
        density_blocked = self._apply_density_governor(signal, df["timestamp"], action_reason)
        final_score = np.where(signal != 0, spacing_score, 0.0)
        final_priority_rank = np.where(signal != 0, final_priority_rank, 0)

        out = pd.DataFrame(
            {
                "timestamp": df["timestamp"].values,
                "signal": signal,
                "score": final_score,
                "raw_signal": pre_spacing_signal,
                "raw_score": pre_spacing_score.copy(),
                "pre_spacing_signal": pre_spacing_signal,
                "pre_spacing_score": pre_spacing_score,
                "spacing_signal": spacing_signal,
                "spacing_score": spacing_score,
                "spacing_penalty": spacing_penalty,
                "spacing_cluster_id": spacing_cluster_id,
                "reason_flags": reason_flags,
                "params_hash": self.get_config_hash(),
                "event_type_used": event_type_used,
                "event_score": final_score,
                "action_reason": action_reason,
                "direction": signal,
                "quality_tier": features["quality_tier_raw"],
                "regime_label": features["volatility_label"],
                "priority_rank": final_priority_rank,
                "bar_position": features["bar_position"],
                "buy_score_final": buy["score"],
                "sell_score_final": sell["score"],
                "buy_accept_trade": buy_accept.astype(int),
                "sell_accept_trade": sell_accept.astype(int),
                "buy_priority_rank": buy["priority_rank"],
                "sell_priority_rank": sell["priority_rank"],
                "stop_loss_atr_mult": float(self.execution_config.stop_loss_atr_mult) if self.execution_config.stop_loss_atr_mult is not None else np.nan,
                "take_profit_atr_mult": float(self.execution_config.take_profit_atr_mult) if self.execution_config.take_profit_atr_mult is not None else np.nan,
                "trailing_stop_atr_mult": float(self.execution_config.trailing_stop_atr_mult) if self.execution_config.trailing_stop_atr_mult is not None else np.nan,
                "trailing_start_atr_mult": float(getattr(self.execution_config, "trailing_start_atr_mult", 0.0) or 0.0),
                "min_gap_bars": float(getattr(self.execution_config, "min_gap_bars", 0) or 0),
            }
        )

        for col in ["open", "high", "low", "close", "volume", "atr"]:
            if col in df.columns and col not in out.columns:
                out[col] = df[col].values
        if include_base_columns:
            for col in df.columns:
                if col not in out.columns:
                    out[col] = df[col].values

        try:
            stats_payload = {
                "emitted": int((out["signal"] != 0).sum()),
                "pre_spacing_emitted": int(np.sum(pre_spacing_signal != 0)),
                "post_spacing_emitted": int(np.sum(spacing_signal != 0)),
                "buy_signals": int((out["signal"] == 1).sum()),
                "sell_signals": int((out["signal"] == -1).sum()),
                "buy_candidates": int(np.sum(buy["candidate"])),
                "sell_candidates": int(np.sum(sell["candidate"])),
                "buy_accepted": int(np.sum(buy_accept)),
                "sell_accepted": int(np.sum(sell_accept)),
                "spacing_blocked": int(spacing_result["suppressed"]),
                "spacing_blocked_buy": int(spacing_result["suppressed_buy"]),
                "spacing_blocked_sell": int(spacing_result["suppressed_sell"]),
                "density_blocked": int(density_blocked),
                "action_reason_counts": dict(Counter(action_reason.tolist())),
            }
            out.attrs["unified_policy_v1_0_stats"] = dict(stats_payload)
            out.attrs["unified_policy_v2_stats"] = dict(stats_payload)
        except Exception:
            pass

        return out

    def generate_signals_with_stats(
        self,
        df: pd.DataFrame,
        verbose: bool = True,
    ) -> Tuple[pd.DataFrame, Dict[str, int]]:
        out = self.generate_signals(df, verbose=verbose)
        stats = {
            "emitted": 0,
            "pre_spacing_emitted": 0,
            "post_spacing_emitted": 0,
            "buy_signals": 0,
            "sell_signals": 0,
            "buy_candidates": 0,
            "sell_candidates": 0,
            "buy_accepted": 0,
            "sell_accepted": 0,
            "spacing_blocked": 0,
            "spacing_blocked_buy": 0,
            "spacing_blocked_sell": 0,
            "density_blocked": 0,
        }
        try:
            raw = dict(out.attrs.get("unified_policy_v1_0_stats", {}) or out.attrs.get("unified_policy_v2_stats", {}))
            for key in stats:
                if key in raw:
                    stats[key] = int(raw[key])
        except Exception:
            pass
        return out, stats

    def get_config_hash(self) -> str:
        combined = {
            "signal": self.signal_config.to_dict(),
            "execution": self.execution_config.to_dict(),
        }
        return _stable_hash_dict(combined)
