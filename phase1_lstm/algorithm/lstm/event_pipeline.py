from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, Optional, Tuple

import numpy as np
import logging

_LOG = logging.getLogger(__name__)

import pandas as pd

from algorithm.lstm.event_extractor_v2 import extract_lstm_events_v2
from algorithm.utils.pivot_semantics import action_from_next_pivot, event_type_from_next_pivot


@dataclass(frozen=True)
class LSTMEventDetectionConfig:
    pivot_prob_threshold: float = 0.60
    min_confidence: float = 0.0
    max_timing_offset_bars: Optional[float] = None
    cooldown_bars: int = 0
    action_mode: str = "label"
    use_calibrated_thresholds: bool = False
    enforce_event_extractor_v2: bool = True

    # extractor v2
    local_max_window: int = 121
    extractor_mode: str = "causal_confirmed"
    min_separation_minutes: float = 180.0
    min_separation_bars: int = 0
    max_events_per_day: Optional[int] = None

    # Optional confidence scaling
    confidence_weight_multiplier: float = 1.0

    # Optional direction fallback (timeline-sniper density)
    use_direction_probs_when_none: bool = False
    direction_min_prob: float = 0.0

    # Optional: use predicted direction probabilities to decide side (helps de-bias one-side collapse).
    # Modes:
    # - 'hard_pred': use lstm_direction_pred as-is (default; backward compatible)
    # - 'class_probs_cond': use direction_class_prob_* (schema-v3) and gate by confidence/margin
    direction_mode: str = "hard_pred"
    direction_confidence_margin: float = 0.0
    direction_unknown_max: float = 1.0
    direction_min_threshold: float = 0.0
    direction_max_threshold: float = 0.0

    # Optional: split-side extraction for dense timeline-sniper mode.
    # If enabled, the local-max extractor is run separately on MIN and MAX side scores
    # (e.g. lstm_dir_prob_1 and lstm_dir_prob_2), then merged.
    # This can materially improve BUY/SELL balance when the direction head is biased.
    side_extraction_mode: str = "combined"  # 'combined' | 'split_dir_probs'
    side_score_threshold_scale: float = 0.5

    # ── Side-asymmetric thresholds (new) ──
    # Analysis shows SELL has ~4x more edge than BUY. Use asymmetric thresholds to:
    # 1. Be more selective on BUY (require higher confidence since edge is weak)
    # 2. Be more permissive on SELL (capture more SELL signals since edge is strong)
    # If None, use pivot_prob_threshold for both sides.
    pivot_prob_threshold_buy: Optional[float] = None  # e.g., 0.65 (stricter)
    pivot_prob_threshold_sell: Optional[float] = None  # e.g., 0.50 (more permissive)
    min_direction_spread_buy: Optional[float] = None  # e.g., 0.4 (require high confidence)
    min_direction_spread_sell: Optional[float] = None  # e.g., 0.2 (allow moderate confidence)


# ── lstm_event_mode presets ──────────────────────────────────────────────────
# "strict"  = current production behaviour (high thresholds, fewer events)
# "relaxed" = generates more candidate events for aggressive policy selection
LSTM_EVENT_MODE_PRESETS: Dict[str, Dict[str, Any]] = {
    "strict": {
        # Default/production thresholds — no overrides (use config values as-is)
    },
    "relaxed": {
        "pivot_prob_threshold": 0.60,
        "min_confidence": 0.0,
        "event_extractor_v2": {
            "local_max_window": 21,
            "min_separation_minutes": 0.0,
            "min_separation_bars": 0,
            "max_events_per_day": None,
        },
    },
}


def get_event_mode_preset(mode: str) -> Dict[str, Any]:
    """Return the config overrides for a given lstm_event_mode."""
    mode = (mode or "strict").strip().lower()
    if mode not in LSTM_EVENT_MODE_PRESETS:
        raise ValueError(f"Unknown lstm_event_mode '{mode}'. Choose from: {list(LSTM_EVENT_MODE_PRESETS)}")
    return dict(LSTM_EVENT_MODE_PRESETS[mode])


def _get_timestamps(df: pd.DataFrame) -> Optional[pd.DatetimeIndex | pd.Series]:
    if isinstance(df.index, pd.DatetimeIndex):
        return df.index
    if 'timestamp' in df.columns:
        return pd.to_datetime(df['timestamp'], utc=True, errors='coerce')
    return None


def _infer_price_col(df: pd.DataFrame) -> str:
    price_candidates = ['close', 'Close', 'CLOSE', 'price', 'Price', 'PRICE', 'close_price']
    price_col = next((c for c in price_candidates if c in df.columns), None)
    if price_col is None:
        raise ValueError("Missing price column: expected 'close' or 'price'")
    return price_col


def config_from_dict(det: Dict[str, Any] | None) -> LSTMEventDetectionConfig:
    det = det if isinstance(det, dict) else {}

    # Apply lstm_event_mode preset overrides (if specified)
    event_mode = det.pop("lstm_event_mode", None)
    if event_mode and event_mode != "strict":
        preset = get_event_mode_preset(event_mode)
        # Merge preset into det (det values take precedence when explicitly set)
        for k, v in preset.items():
            if k == "event_extractor_v2" and isinstance(v, dict):
                ex = det.setdefault("event_extractor_v2", {})
                if isinstance(ex, dict):
                    for ek, ev in v.items():
                        ex.setdefault(ek, ev)
            else:
                det.setdefault(k, v)
    ex_cfg = det.get('event_extractor_v2', None)
    if not isinstance(ex_cfg, dict):
        ex_cfg = det.get('event_extractor', {}) if isinstance(det.get('event_extractor', {}), dict) else {}

    # If someone tries to disable v2, we keep the value but `enforce_event_extractor_v2`
    # can still hard-fail later.
    ex_enabled = True
    try:
        ex_enabled = bool(ex_cfg.get('enabled', True))
    except Exception:
        ex_enabled = True

    enforce_v2 = bool(det.get('enforce_event_extractor_v2', True))
    if enforce_v2 and not ex_enabled:
        # Caller can decide whether to turn this into a hard error; we record the intent.
        # The pipeline will hard-fail if enforce_v2 is True.
        pass

    # NOTE: do not use `or default` for numeric fields: 0.0 is a valid value.
    try:
        min_sep_minutes = float(ex_cfg.get('min_separation_minutes', 180.0))
    except Exception:
        min_sep_minutes = 180.0

    try:
        direction_min_prob = float(det.get('direction_min_prob', 0.0))
    except Exception:
        direction_min_prob = 0.0

    try:
        direction_mode = str(det.get('direction_mode', 'hard_pred') or 'hard_pred').strip().lower()
    except Exception:
        direction_mode = 'hard_pred'

    try:
        direction_confidence_margin = float(det.get('direction_confidence_margin', 0.0))
    except Exception:
        direction_confidence_margin = 0.0

    try:
        direction_unknown_max = float(det.get('direction_unknown_max', 1.0))
    except Exception:
        direction_unknown_max = 1.0

    try:
        direction_min_threshold = float(det.get('direction_min_threshold', 0.0))
    except Exception:
        direction_min_threshold = 0.0

    try:
        direction_max_threshold = float(det.get('direction_max_threshold', 0.0))
    except Exception:
        direction_max_threshold = 0.0

    try:
        side_extraction_mode = str(det.get('side_extraction_mode', 'combined') or 'combined').strip().lower()
    except Exception:
        side_extraction_mode = 'combined'

    try:
        side_score_threshold_scale = float(det.get('side_score_threshold_scale', 0.5))
    except Exception:
        side_score_threshold_scale = 0.5

    # Parse side-asymmetric thresholds (new parameters)
    pivot_prob_threshold_buy = det.get('pivot_prob_threshold_buy', None)
    if pivot_prob_threshold_buy is not None:
        try:
            pivot_prob_threshold_buy = float(pivot_prob_threshold_buy)
        except Exception:
            pivot_prob_threshold_buy = None
            
    pivot_prob_threshold_sell = det.get('pivot_prob_threshold_sell', None)
    if pivot_prob_threshold_sell is not None:
        try:
            pivot_prob_threshold_sell = float(pivot_prob_threshold_sell)
        except Exception:
            pivot_prob_threshold_sell = None
            
    min_direction_spread_buy = det.get('min_direction_spread_buy', None)
    if min_direction_spread_buy is not None:
        try:
            min_direction_spread_buy = float(min_direction_spread_buy)
        except Exception:
            min_direction_spread_buy = None
            
    min_direction_spread_sell = det.get('min_direction_spread_sell', None)
    if min_direction_spread_sell is not None:
        try:
            min_direction_spread_sell = float(min_direction_spread_sell)
        except Exception:
            min_direction_spread_sell = None

    return LSTMEventDetectionConfig(
        pivot_prob_threshold=float(det.get('pivot_prob_threshold', 0.60)),
        min_confidence=float(det.get('min_confidence', 0.0)),
        max_timing_offset_bars=det.get('max_timing_offset_bars', None),
        cooldown_bars=int(det.get('cooldown_bars', 0) or 0),
        action_mode=str(det.get('action_mode', 'label') or 'label'),
        use_calibrated_thresholds=bool(det.get('use_calibrated_thresholds', False)),
        enforce_event_extractor_v2=enforce_v2,
        local_max_window=int(ex_cfg.get('local_max_window', 121) or 121),
        extractor_mode=str(ex_cfg.get('mode', 'causal_confirmed') or 'causal_confirmed'),
        min_separation_minutes=min_sep_minutes,
        min_separation_bars=int(ex_cfg.get('min_separation_bars', 0) or 0),
        max_events_per_day=(int(ex_cfg.get('max_events_per_day')) if ex_cfg.get('max_events_per_day', None) is not None else None),
        confidence_weight_multiplier=float(det.get('confidence_weight_multiplier', det.get('confidence_weight_multiplier', 1.0)) or 1.0),
        use_direction_probs_when_none=bool(det.get('use_direction_probs_when_none', False)),
        direction_min_prob=direction_min_prob,
        direction_mode=direction_mode,
        direction_confidence_margin=direction_confidence_margin,
        direction_unknown_max=direction_unknown_max,
        direction_min_threshold=direction_min_threshold,
        direction_max_threshold=direction_max_threshold,
        side_extraction_mode=side_extraction_mode,
        side_score_threshold_scale=side_score_threshold_scale,
        pivot_prob_threshold_buy=pivot_prob_threshold_buy,
        pivot_prob_threshold_sell=pivot_prob_threshold_sell,
        min_direction_spread_buy=min_direction_spread_buy,
        min_direction_spread_sell=min_direction_spread_sell,
    )


def apply_lstm_event_schema(
    df_pred: pd.DataFrame,
    *,
    det: Dict[str, Any] | None,
    calibrated_thresholds: Optional[Dict[str, Any]] = None,
) -> pd.DataFrame:
    """Canonical pipeline: lstm_pivot_prob → EventExtractorV2 → is_event → signal.

    Success criterion for the repo:
    - No signal != 0 may be emitted unless is_event is True.
    - If v2 extraction is enforced and it fails, raise.
    """

    if df_pred is None or len(df_pred) == 0:
        return df_pred

    cfg = config_from_dict(det)
    ts = _get_timestamps(df_pred)
    price_col = _infer_price_col(df_pred)

    pivot_prob = pd.to_numeric(df_pred.get('lstm_pivot_prob'), errors='coerce')
    if pivot_prob is None:
        raise ValueError('Missing required LSTM output: lstm_pivot_prob')

    conf = pd.to_numeric(df_pred.get('lstm_confidence_weight', 1.0), errors='coerce').fillna(0.0)
    if cfg.confidence_weight_multiplier != 1.0:
        conf = conf * float(cfg.confidence_weight_multiplier)

    # Be robust: df_pred.get(..., 0) returns scalar 0 when the column is missing.
    # Downstream logic expects a Series aligned with df_pred.
    try:
        _dir_val = df_pred.get('lstm_direction_pred', None)
        if _dir_val is None:
            direction_raw = pd.Series(np.zeros(len(df_pred), dtype=int), index=df_pred.index)
        else:
            direction_raw = pd.to_numeric(_dir_val, errors='coerce')
            if not hasattr(direction_raw, 'fillna'):
                direction_raw = pd.Series(np.full(len(df_pred), direction_raw), index=df_pred.index)
            direction_raw = direction_raw.fillna(0).astype(int)
    except Exception:
        direction_raw = pd.Series(np.zeros(len(df_pred), dtype=int), index=df_pred.index)
    direction = direction_raw

    # OFFICIAL dual-direction head support: BUY/SELL scores are explicit.
    # If present, derive effective direction from argmax(buy,sell) and allow NONE when below threshold.
    if ('lstm_buy_prob' in df_pred.columns) and ('lstm_sell_prob' in df_pred.columns):
        try:
            buy = pd.to_numeric(df_pred.get('lstm_buy_prob'), errors='coerce').fillna(np.nan).to_numpy(dtype=float)
            sell = pd.to_numeric(df_pred.get('lstm_sell_prob'), errors='coerce').fillna(np.nan).to_numpy(dtype=float)
            score = np.fmax(buy, sell)
            # Threshold to NONE
            ok = np.isfinite(score) & (score >= float(cfg.direction_min_prob))

            # Map BUY/SELL choice back to NEXT_MIN/NEXT_MAX encoding used by downstream mapping.
            # - direction=1 => NEXT_MIN
            # - direction=2 => NEXT_MAX
            mode = str(cfg.action_mode).strip().lower()
            choose_buy = buy >= sell
            if mode == 'contrarian':
                # CONTRARIAN: BUY implies NEXT_MAX
                dir_from_dual = np.where(choose_buy, 2, 1).astype(int)
            else:
                # LABEL: BUY implies NEXT_MIN
                dir_from_dual = np.where(choose_buy, 1, 2).astype(int)

            direction = pd.Series(np.where(ok, dir_from_dual, 0).astype(int), index=df_pred.index)
        except Exception as e:
            _LOG.warning("direzione da dual-sigmoid non calcolata: %s", e)

    # Optional: direction fallback based on probabilities when hard pred is NONE (0)
    # Useful for high-density "timeline sniper" mode.
    if cfg.use_direction_probs_when_none:
        try:
            p_min = pd.to_numeric(df_pred.get('lstm_dir_prob_1'), errors='coerce')
            p_max = pd.to_numeric(df_pred.get('lstm_dir_prob_2'), errors='coerce')
            if p_min is not None and p_max is not None:
                p_min = p_min.fillna(np.nan)
                p_max = p_max.fillna(np.nan)
                p_best = np.fmax(p_min.to_numpy(dtype=float), p_max.to_numpy(dtype=float))
                alt_dir = np.where(
                    np.asarray(p_min.to_numpy(dtype=float)) >= np.asarray(p_max.to_numpy(dtype=float)),
                    1,
                    2,
                ).astype(int)
                ok_prob = np.isfinite(p_best) & (p_best >= float(cfg.direction_min_prob))
                direction = pd.Series(
                    np.where((direction.to_numpy(dtype=int) == 0) & ok_prob, alt_dir, direction.to_numpy(dtype=int)),
                    index=direction.index,
                ).astype(int)
        except Exception as e:
            _LOG.warning("ripiego direzione su probabilita' non applicato: %s", e)

    # Optional: override direction using schema-v3 class probabilities (conditional on MIN/MAX slice).
    # This is useful to reduce one-side collapse when hard preds are biased.
    if str(cfg.direction_mode).strip().lower() in {'class_probs_cond', 'class_probs', 'v3_class_probs'}:
        try:
            # direction_class probs: [NEXT_MAX, NEXT_MIN, UNKNOWN]
            p_max_cls = pd.to_numeric(df_pred.get('direction_class_prob_0', np.nan), errors='coerce')
            p_min_cls = pd.to_numeric(df_pred.get('direction_class_prob_1', np.nan), errors='coerce')
            p_unk = pd.to_numeric(df_pred.get('direction_class_prob_2', np.nan), errors='coerce')
            if p_max_cls is not None and p_min_cls is not None:
                p_max = p_max_cls.to_numpy(dtype=float)
                p_min = p_min_cls.to_numpy(dtype=float)
                p_unkv = p_unk.to_numpy(dtype=float) if p_unk is not None else np.full_like(p_max, np.nan)

                denom = np.asarray(p_max + p_min, dtype=float)
                eps = 1e-12
                p_min_cond = np.where(np.isfinite(denom) & (denom > eps), p_min / (denom + eps), 0.5)
                p_max_cond = np.where(np.isfinite(denom) & (denom > eps), p_max / (denom + eps), 0.5)

                margin = float(cfg.direction_confidence_margin)
                unk_max = float(cfg.direction_unknown_max)
                thr_min = float(cfg.direction_min_threshold)
                thr_max = float(cfg.direction_max_threshold)

                ok_unk = np.isfinite(p_unkv) & (p_unkv <= unk_max)
                # If unk is missing, do not block.
                ok_unk = np.where(np.isfinite(p_unkv), ok_unk, True)

                choose_min = ok_unk & (p_min_cond >= (0.5 + margin)) & (p_min_cond >= thr_min)
                choose_max = ok_unk & (p_max_cond > (0.5 + margin)) & (p_max_cond >= thr_max)

                # Resolve conflicts (should not happen when margin>0); prefer larger conditional prob.
                both = choose_min & choose_max
                if np.any(both):
                    choose_min = choose_min & ~(both & (p_max_cond >= p_min_cond))
                    choose_max = choose_max & ~(both & (p_min_cond > p_max_cond))

                direction = pd.Series(
                    np.where(choose_min, 1, np.where(choose_max, 2, 0)).astype(int),
                    index=df_pred.index,
                )
        except Exception as _e:
            # Fall back silently to hard_pred
            pass

    timing = None
    if 'lstm_timing_offset_pred' in df_pred.columns:
        timing = pd.to_numeric(df_pred['lstm_timing_offset_pred'], errors='coerce')

    # Threshold selection
    pivot_thr_cfg = float(cfg.pivot_prob_threshold)
    pivot_thr = pivot_thr_cfg

    if cfg.use_calibrated_thresholds:
        calib = dict(calibrated_thresholds or {})
        try:
            if 'pivot_within_N' in calib and calib['pivot_within_N'] is not None:
                pivot_thr = float(calib['pivot_within_N'])
        except Exception:
            pivot_thr = pivot_thr_cfg

    base_mask = (pivot_prob >= pivot_thr) & (conf >= float(cfg.min_confidence))
    if timing is not None and cfg.max_timing_offset_bars is not None:
        try:
            base_mask = base_mask & (timing <= float(cfg.max_timing_offset_bars))
        except Exception:
            pass

    # Safety: if calibrated threshold wipes everything, fall back to config threshold.
    try:
        if cfg.use_calibrated_thresholds and (not bool(base_mask.any())):
            pivot_thr = pivot_thr_cfg
            base_mask = (pivot_prob >= pivot_thr) & (conf >= float(cfg.min_confidence))
    except Exception as e:
        _LOG.warning("ripiego sulla soglia di config non applicato: %s", e)

    # Enforce v2 extractor
    try:
        side_mode = str(cfg.side_extraction_mode or 'combined').strip().lower()
        if side_mode in {'split_dir_probs', 'split', 'split_sides'}:
            # Split-side extraction can operate on either:
            # - lstm_dir_prob_1/2 (MIN/MAX probability mass)
            # - schema-v3 dual-head lstm_buy_prob/lstm_sell_prob
            # This materially improves BUY/SELL balance when one stream is biased.

            have_dir_probs = ('lstm_dir_prob_1' in df_pred.columns) and ('lstm_dir_prob_2' in df_pred.columns)
            have_buy_sell = ('lstm_buy_prob' in df_pred.columns) and ('lstm_sell_prob' in df_pred.columns)
            if not (have_dir_probs or have_buy_sell):
                raise ValueError('split-side extraction requested but missing lstm_dir_prob_1/2 and lstm_buy_prob/lstm_sell_prob')

            # Base mask still enforces confidence/timing gating.
            if have_dir_probs:
                p_side_1 = pd.to_numeric(df_pred.get('lstm_dir_prob_1'), errors='coerce')  # MIN
                p_side_2 = pd.to_numeric(df_pred.get('lstm_dir_prob_2'), errors='coerce')  # MAX
                if p_side_1 is None or p_side_2 is None:
                    raise ValueError('Missing lstm_dir_prob_1/2 for split-side extraction')
                # direction encoding is always 1=MIN, 2=MAX
                dir_for_side_1 = 1
                dir_for_side_2 = 2
            else:
                p_side_1 = pd.to_numeric(df_pred.get('lstm_buy_prob'), errors='coerce')
                p_side_2 = pd.to_numeric(df_pred.get('lstm_sell_prob'), errors='coerce')
                if p_side_1 is None or p_side_2 is None:
                    raise ValueError('Missing lstm_buy_prob/lstm_sell_prob for split-side extraction')
                # Map BUY/SELL to NEXT_MIN/NEXT_MAX encoding (action_mode-aware)
                mode = str(cfg.action_mode).strip().lower()
                if mode == 'contrarian':
                    # contrarian: BUY -> NEXT_MAX, SELL -> NEXT_MIN
                    dir_for_side_1 = 2  # buy
                    dir_for_side_2 = 1  # sell
                else:
                    # label: BUY -> NEXT_MIN, SELL -> NEXT_MAX
                    dir_for_side_1 = 1  # buy
                    dir_for_side_2 = 2  # sell

            p1_masked = p_side_1.where(base_mask, other=np.nan).to_numpy(dtype=float)
            p2_masked = p_side_2.where(base_mask, other=np.nan).to_numpy(dtype=float)

            # Threshold scaling: side scores are typically <= pivot_prob, so we usually need a lower threshold.
            scale = float(cfg.side_score_threshold_scale)
            if not np.isfinite(scale):
                scale = 0.5
            scale = float(np.clip(scale, 0.0, 1.0))
            thr_side = float(np.clip(float(pivot_thr) * scale, 0.0, 1.0))
            # Also enforce a floor if direction_min_prob is set (useful for dual-head).
            try:
                thr_side = float(max(thr_side, float(cfg.direction_min_prob)))
            except Exception:
                pass

            is_1, score_1 = extract_lstm_events_v2(
                timestamps=ts,
                probs=p1_masked,
                threshold=thr_side,
                local_max_window=int(cfg.local_max_window),
                mode=str(cfg.extractor_mode),
                min_separation_minutes=float(cfg.min_separation_minutes),
                min_separation_bars=int(cfg.min_separation_bars),
                max_events_per_day=cfg.max_events_per_day,
            )
            is_2, score_2 = extract_lstm_events_v2(
                timestamps=ts,
                probs=p2_masked,
                threshold=thr_side,
                local_max_window=int(cfg.local_max_window),
                mode=str(cfg.extractor_mode),
                min_separation_minutes=float(cfg.min_separation_minutes),
                min_separation_bars=int(cfg.min_separation_bars),
                max_events_per_day=cfg.max_events_per_day,
            )

            is_1 = np.asarray(is_1, dtype=bool)
            is_2 = np.asarray(is_2, dtype=bool)
            score_1 = np.asarray(score_1, dtype=float)
            score_2 = np.asarray(score_2, dtype=float)

            is_event = is_1 | is_2
            event_score = np.where(np.isfinite(score_1), score_1, -np.inf)
            event_score = np.maximum(event_score, np.where(np.isfinite(score_2), score_2, -np.inf))
            event_score = np.where(is_event, event_score, 0.0)

            # Override side direction ONLY on extracted events.
            both = is_1 & is_2
            choose_1 = is_1 & (~both)
            choose_2 = is_2 & (~both)
            if np.any(both):
                choose_1 = choose_1 | (both & (score_1 >= score_2))
                choose_2 = choose_2 | (both & (score_2 > score_1))

            direction_events = pd.Series(
                np.where(choose_1, dir_for_side_1, np.where(choose_2, dir_for_side_2, 0)).astype(int),
                index=df_pred.index,
            )

            # Effective direction used for signal emission:
            # - keep raw direction on non-event rows
            # - override only on extracted event rows
            direction = direction_raw.copy()
            try:
                ev_mask_s = pd.Series(is_event, index=df_pred.index)
                direction.loc[ev_mask_s] = direction_events.loc[ev_mask_s]
            except Exception:
                direction = pd.Series(
                    np.where(is_event, direction_events.to_numpy(dtype=int), direction_raw.to_numpy(dtype=int)),
                    index=df_pred.index,
                )
        else:
            # If dual BUY/SELL score is available, use it as event score stream (requested behavior).
            if ('lstm_buy_prob' in df_pred.columns) and ('lstm_sell_prob' in df_pred.columns):
                p_buy = pd.to_numeric(df_pred.get('lstm_buy_prob'), errors='coerce')
                p_sell = pd.to_numeric(df_pred.get('lstm_sell_prob'), errors='coerce')
                p_score = np.fmax(p_buy.to_numpy(dtype=float), p_sell.to_numpy(dtype=float))
                p_masked = pd.Series(p_score, index=df_pred.index).where(base_mask, other=np.nan).to_numpy(dtype=float)
                thr = float(max(float(cfg.direction_min_prob), float(pivot_thr) * float(cfg.side_score_threshold_scale)))
                is_event, event_score = extract_lstm_events_v2(
                    timestamps=ts,
                    probs=p_masked,
                    threshold=float(thr),
                    local_max_window=int(cfg.local_max_window),
                    mode=str(cfg.extractor_mode),
                    min_separation_minutes=float(cfg.min_separation_minutes),
                    min_separation_bars=int(cfg.min_separation_bars),
                    max_events_per_day=cfg.max_events_per_day,
                )
            else:
                p_masked = pivot_prob.where(base_mask, other=np.nan).to_numpy(dtype=float)
                is_event, event_score = extract_lstm_events_v2(
                    timestamps=ts,
                    probs=p_masked,
                    threshold=float(pivot_thr),
                    local_max_window=int(cfg.local_max_window),
                    mode=str(cfg.extractor_mode),
                    min_separation_minutes=float(cfg.min_separation_minutes),
                    min_separation_bars=int(cfg.min_separation_bars),
                    max_events_per_day=cfg.max_events_per_day,
                )
    except Exception as e:
        if cfg.enforce_event_extractor_v2:
            raise RuntimeError(f"EventExtractorV2 failed (enforced): {e}")
        is_event = base_mask.to_numpy(dtype=bool)
        event_score = np.where(is_event, pivot_prob.to_numpy(dtype=float), 0.0)

    df_out = df_pred.copy()
    # Export effective direction used to produce `signal` (helps debugging + avoids mapping confusion).
    try:
        df_out['lstm_direction_pred_effective'] = pd.to_numeric(direction, errors='coerce')
    except Exception:
        df_out['lstm_direction_pred_effective'] = direction
    df_out['is_event'] = is_event.astype(bool)
    df_out['lstm_is_event'] = is_event.astype(bool)
    df_out['lstm_event_score'] = np.asarray(event_score, dtype=float)
    df_out['event_version'] = 'v2'

    # Gate signal emission strictly to events
    base_mask = base_mask & pd.Series(is_event, index=df_out.index)

    signal = np.zeros(len(df_out), dtype=np.int8)
    if bool(base_mask.any()):
        dmask = direction.where(base_mask, other=0).to_numpy(dtype=int)
        mode = str(cfg.action_mode).strip().lower()
        # Vectorized mapping (keeps conventions centralized)
        signal = np.where(dmask == 1, 1, np.where(dmask == 2, -1, 0)).astype(np.int8)
        if mode == 'contrarian':
            signal = np.where(dmask == 1, -1, np.where(dmask == 2, 1, 0)).astype(np.int8)

    # If schema-v3 direction_class_pred exists, provide an effective version aligned with emitted `signal`.
    # Mapping: NEXT_MAX->0, NEXT_MIN->1, UNKNOWN->2.
    # Important: this is derived from the *final* signal semantics (action_mode-aware), not from the raw
    # direction head outputs, which can disagree depending on model/schema.
    if 'direction_class_pred' in df_out.columns:
        try:
            dc_eff = pd.to_numeric(df_out['direction_class_pred'], errors='coerce')
            sig = pd.to_numeric(pd.Series(signal, index=df_out.index), errors='coerce')
            sig_mask = sig != 0

            mode = str(cfg.action_mode).strip().lower()
            if mode == 'contrarian':
                # contrarian: BUY(+1) implies NEXT_MAX (0), SELL(-1) implies NEXT_MIN (1)
                override = np.where(sig.to_numpy() > 0, 0.0, 1.0)
            else:
                # label: BUY(+1) implies NEXT_MIN (1), SELL(-1) implies NEXT_MAX (0)
                override = np.where(sig.to_numpy() > 0, 1.0, 0.0)

            dc_eff2 = dc_eff.copy()
            dc_eff2.loc[sig_mask] = override[sig_mask.to_numpy(dtype=bool)]
            df_out['direction_class_pred_effective'] = dc_eff2
        except Exception:
            df_out['direction_class_pred_effective'] = df_out['direction_class_pred']

    # Cooldown enforcement
    cooldown = int(cfg.cooldown_bars)
    if cooldown > 0:
        last_event_i = -10**12
        for i in range(len(signal)):
            if signal[i] != 0:
                if (i - last_event_i) <= cooldown:
                    signal[i] = 0
                else:
                    last_event_i = i

    # HARD invariant: signals only on events
    if np.any((signal != 0) & (~df_out['is_event'].to_numpy(dtype=bool))):
        raise AssertionError('Invariant violated: signal emitted on non-event bar')

    df_out['signal'] = signal.astype(int)
    df_out['signal_source'] = 'LSTM'
    try:
        df_out['event_type'] = [event_type_from_next_pivot(v) for v in direction.to_numpy()]
    except Exception:
        df_out['event_type'] = 'NONE'

    # Canonical aliases
    if 'lstm_direction_pred' in df_out.columns and 'lstm_direction' not in df_out.columns:
        df_out['lstm_direction'] = df_out['lstm_direction_pred']
    if 'lstm_timing_offset_pred' in df_out.columns and 'lstm_timing_offset' not in df_out.columns:
        df_out['lstm_timing_offset'] = df_out['lstm_timing_offset_pred']

    # Causal state features relative to previous non-zero signal
    sig_s = pd.Series(signal, index=df_out.index)
    idx = np.arange(len(df_out), dtype=np.float64)
    event_mask = sig_s != 0

    prev_signal = pd.Series(np.where(event_mask.to_numpy(), sig_s.to_numpy(), np.nan)).ffill().shift(1)
    prev_pos = pd.Series(np.where(event_mask.to_numpy(), idx, np.nan)).ffill().shift(1)
    prev_price = pd.Series(
        np.where(event_mask.to_numpy(), pd.to_numeric(df_out[price_col], errors='coerce').to_numpy(), np.nan)
    ).ffill().shift(1)
    prev_strength = pd.Series(np.where(event_mask.to_numpy(), pivot_prob.to_numpy(), np.nan)).ffill().shift(1)

    df_out['prev_signal'] = prev_signal.fillna(0).astype(int)
    bars_since = idx - prev_pos.to_numpy()
    df_out['bars_since_prev_signal'] = np.where(np.isnan(prev_pos.to_numpy()), np.nan, bars_since)

    if ts is not None:
        ts_series = pd.Series(pd.to_datetime(ts, utc=True, errors='coerce'), index=df_out.index)
        prev_time = ts_series.where(event_mask).ffill().shift(1)
        df_out['minutes_since_prev_signal'] = (ts_series - prev_time).dt.total_seconds() / 60.0
    else:
        df_out['minutes_since_prev_signal'] = np.nan

    df_out['price_at_prev_signal'] = prev_price
    price = pd.to_numeric(df_out[price_col], errors='coerce')
    df_out['price_delta_from_prev_signal'] = price - prev_price
    df_out['prev_signal_strength'] = prev_strength

    if 'atr' in df_out.columns:
        atr = pd.to_numeric(df_out['atr'], errors='coerce')
        df_out['normalized_move_from_prev_signal'] = (df_out['price_delta_from_prev_signal'] / atr)
    else:
        df_out['normalized_move_from_prev_signal'] = np.nan

    return df_out


def to_event_rows(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or len(df) == 0:
        return df
    if 'is_event' not in df.columns:
        raise ValueError("Missing is_event: dataset must be produced by EventExtractorV2")
    return df.loc[pd.to_numeric(df['is_event'], errors='coerce').fillna(0).astype(bool)].copy()


__all__ = [
    'LSTMEventDetectionConfig',
    'apply_lstm_event_schema',
    'to_event_rows',
]
