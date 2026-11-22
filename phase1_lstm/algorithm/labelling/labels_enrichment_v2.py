from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class LabelSchemaV2Config:
    # How to compute pivot_quality_tier:
    # - 'pivot_score': use robust-scaled pivot_score thresholds (legacy/default)
    # - 'next_pivot_atr': use abs(next-pivot delta)/ATR thresholds (future-derived label)
    quality_tier_mode: str = 'pivot_score'

    # Pivot quality tier thresholds on pivot_score
    weak_thr: float = 0.33
    medium_thr: float = 0.66

    # Pivot quality tier thresholds on abs(next pivot delta)/ATR
    # tier=1 if ratio < weak_move_atr
    # tier=2 if weak_move_atr <= ratio < strong_move_atr
    # tier=3 if ratio >= strong_move_atr
    weak_move_atr: float = 3.0
    strong_move_atr: float = 12.0

    # Timing buckets (in bars) for time-to-next-pivot.
    #
    # IMPORTANT:
    # - Bucket 0 is a valid ("imminent") class.
    # - For legacy/pivot-only datasets: we populate this only on pivot rows and keep
    #   non-pivot rows at 0; downstream training must mask by pivot presence.
    # - For dense schema-v3 datasets that include within-N supervision
    #   (pivot_within_N_* + pivot_within_dist): we populate this on *within-N rows*
    #   using pivot_within_dist and downstream training must mask by within-N presence
    #   (NOT by bucket>0).
    #
    # bucket 0: <= bucket0_max
    # bucket 1: (bucket0_max, bucket1_max]
    # bucket 2: (bucket1_max, bucket2_max]
    # bucket 3: > bucket2_max
    bucket0_max: int = 20
    bucket1_max: int = 60
    bucket2_max: int = 120

    # Direction significance threshold (in ATR multiples)
    direction_atr_mult: float = 1.0

    # Score normalization quantiles
    q_low: float = 0.05
    q_high: float = 0.95

    # Score weights
    w_strength_atr: float = 0.4
    w_reversal: float = 0.3
    w_profit: float = 0.3


def _robust_minmax_scale(values: np.ndarray, mask: np.ndarray, q_low: float, q_high: float) -> np.ndarray:
    """Scale to [0,1] using robust quantiles computed on mask==True rows."""
    out = np.zeros_like(values, dtype=np.float32)
    if values.size == 0:
        return out
    if mask is None or not np.any(mask):
        return out

    v = values.astype(np.float32)
    v_masked = v[mask]
    v_masked = v_masked[np.isfinite(v_masked)]
    if v_masked.size == 0:
        return out

    lo = float(np.quantile(v_masked, q_low))
    hi = float(np.quantile(v_masked, q_high))
    if not np.isfinite(lo) or not np.isfinite(hi) or hi <= lo + 1e-12:
        return out

    scaled = (v - lo) / (hi - lo)
    scaled = np.clip(scaled, 0.0, 1.0)
    scaled[~np.isfinite(scaled)] = 0.0
    return scaled.astype(np.float32)


def add_labels_schema_v2_columns(
    df: pd.DataFrame,
    config: Optional[Dict[str, Any]] = None,
    *,
    overwrite: bool = False,
) -> pd.DataFrame:
    """Add v2 label schema columns to an existing 3_labels-like dataframe.

    This function is strictly *derivative*: it does not change pivot detection.

    Adds columns:
      - pivot_quality_tier (int: 0..3)
      - pivot_time_bucket (int: 0..3)
      - direction_class (int: 0..2)
      - direction_mask (int: 0/1)
            - direction_buy (int: 0/1)
            - direction_sell (int: 0/1)
      - pivot_score (float: 0..1)

    Requirements (best effort):
      - label_numeric OR (is_min/is_max)
      - pivot_strength_atr, reversal_strength, profit_potential
            - next_pivot_lead, price_delta_next (preferred) or next_pivot_price_delta (fallback), atr
    """
    if df is None or df.empty:
        return df

    cfg = LabelSchemaV2Config()
    try:
        # Optional config override via global_config.json
        lab_cfg = None
        if isinstance(config, dict):
            lab_cfg = (config.get('labelling', {}) or {}).get('schema_v2', None)
        if isinstance(lab_cfg, dict):
            cfg = LabelSchemaV2Config(
                quality_tier_mode=str(lab_cfg.get('quality_tier_mode', cfg.quality_tier_mode)),
                weak_thr=float(lab_cfg.get('weak_thr', cfg.weak_thr)),
                medium_thr=float(lab_cfg.get('medium_thr', cfg.medium_thr)),
                weak_move_atr=float(lab_cfg.get('weak_move_atr', cfg.weak_move_atr)),
                strong_move_atr=float(lab_cfg.get('strong_move_atr', cfg.strong_move_atr)),
                # Backward-compatible: support both legacy names (imminent_max/near_max)
                # and explicit bucket cutoffs (bucket0_max/bucket1_max/bucket2_max).
                bucket0_max=int(lab_cfg.get('bucket0_max', lab_cfg.get('imminent_max', cfg.bucket0_max))),
                bucket1_max=int(lab_cfg.get('bucket1_max', lab_cfg.get('near_max', cfg.bucket1_max))),
                bucket2_max=int(lab_cfg.get('bucket2_max', cfg.bucket2_max)),
                direction_atr_mult=float(lab_cfg.get('direction_atr_mult', cfg.direction_atr_mult)),
                q_low=float(lab_cfg.get('q_low', cfg.q_low)),
                q_high=float(lab_cfg.get('q_high', cfg.q_high)),
                w_strength_atr=float(lab_cfg.get('w_strength_atr', cfg.w_strength_atr)),
                w_reversal=float(lab_cfg.get('w_reversal', cfg.w_reversal)),
                w_profit=float(lab_cfg.get('w_profit', cfg.w_profit)),
            )
    except Exception:
        pass

    out = df.copy()

    # If already present and not overwriting, keep existing.
    new_cols = [
        'pivot_quality_tier',
        'pivot_time_bucket',
        'direction_class',
        'direction_mask',
        'direction_buy',
        'direction_sell',
        'pivot_score',
    ]
    if not overwrite and all(c in out.columns for c in new_cols):
        return out

    # Pivot presence
    # Prefer explicit pivot flags coming from the pivot detector (is_min/is_max).
    # WARNING: some datasets include a `pivot_direction`-like column populated on many rows
    # (e.g., a *next-pivot* direction label), which must NOT be treated as pivot presence.
    if ('is_min' in out.columns) or ('is_max' in out.columns):
        is_min = pd.to_numeric(out.get('is_min', 0), errors='coerce').fillna(0).astype(int).to_numpy() == 1
        is_max = pd.to_numeric(out.get('is_max', 0), errors='coerce').fillna(0).astype(int).to_numpy() == 1
        pivot_present = (is_min | is_max)
        label_num = pd.Series(np.where(is_min, 1, np.where(is_max, -1, 0)), index=out.index)
    elif 'pivot_direction' in out.columns:
        pd_dir = pd.to_numeric(out.get('pivot_direction', 0), errors='coerce').fillna(0).astype(int)
        pivot_present = (pd_dir != 0).to_numpy()
        # Map to legacy sign convention used below (-1=max, +1=min)
        label_num = pd.Series(
            np.where(pd_dir.to_numpy() == 1, 1, np.where(pd_dir.to_numpy() == 2, -1, 0)),
            index=out.index,
        )
    else:
        label_num = pd.to_numeric(out.get('label_numeric', 0), errors='coerce').fillna(0).astype(int)
        pivot_present = (label_num != 0).to_numpy()

    def _col_as_numeric_series(
        col: str,
        *,
        default: float = 0.0,
        fillna_value: Optional[float] = 0.0,
    ) -> pd.Series:
        if col in out.columns:
            s = out[col]
        else:
            s = pd.Series([default] * len(out), index=out.index)
        s = pd.to_numeric(s, errors='coerce')
        if fillna_value is not None:
            s = s.fillna(fillna_value)
        return s

    # Source metric columns (best-effort)
    strength = _col_as_numeric_series('pivot_strength_atr', default=0.0, fillna_value=0.0).to_numpy(dtype=np.float32)
    reversal = _col_as_numeric_series('reversal_strength', default=0.0, fillna_value=0.0).to_numpy(dtype=np.float32)
    profit = _col_as_numeric_series('profit_potential', default=0.0, fillna_value=0.0).to_numpy(dtype=np.float32)

    strength = np.clip(strength, 0.0, np.inf)
    reversal = np.clip(reversal, 0.0, np.inf)
    profit = np.clip(profit, 0.0, np.inf)

    s_strength = _robust_minmax_scale(strength, pivot_present, cfg.q_low, cfg.q_high)
    s_reversal = _robust_minmax_scale(reversal, pivot_present, cfg.q_low, cfg.q_high)
    s_profit = _robust_minmax_scale(profit, pivot_present, cfg.q_low, cfg.q_high)

    pivot_score = (
        cfg.w_strength_atr * s_strength
        + cfg.w_reversal * s_reversal
        + cfg.w_profit * s_profit
    )
    pivot_score = np.clip(pivot_score, 0.0, 1.0).astype(np.float32)

    # Tier: 0 none, 1 weak, 2 medium, 3 strong
    pivot_quality_tier = np.zeros(len(out), dtype=np.int32)
    if np.any(pivot_present):
        mode = (cfg.quality_tier_mode or 'pivot_score').strip().lower()

        # Default: pivot_score thresholds
        tier_p = np.ones(len(out), dtype=np.int32)
        tier_p[pivot_score >= cfg.medium_thr] = 3
        tier_p[(pivot_score >= cfg.weak_thr) & (pivot_score < cfg.medium_thr)] = 2
        tier_p[pivot_score < cfg.weak_thr] = 1

        # Optional: future-derived move magnitude to next pivot, normalized by ATR.
        if mode in ('next_pivot_atr', 'next_pivot', 'move_atr'):
            delta_src = 'price_delta_next' if 'price_delta_next' in out.columns else 'next_pivot_price_delta'
            delta = _col_as_numeric_series(delta_src, default=np.nan, fillna_value=None).to_numpy(dtype=np.float32)
            atr = _col_as_numeric_series('atr', default=np.nan, fillna_value=None).to_numpy(dtype=np.float32)
            with np.errstate(divide='ignore', invalid='ignore'):
                move_ratio = np.abs(delta) / atr
            ok = pivot_present & np.isfinite(move_ratio)
            if np.any(ok):
                t2 = np.ones(len(out), dtype=np.int32)
                t2[move_ratio >= float(cfg.strong_move_atr)] = 3
                t2[(move_ratio >= float(cfg.weak_move_atr)) & (move_ratio < float(cfg.strong_move_atr))] = 2
                t2[move_ratio < float(cfg.weak_move_atr)] = 1
                tier_p[ok] = t2[ok]

        pivot_quality_tier[pivot_present] = tier_p[pivot_present]

    # Timing bucket (schema-v3 proximity classifier):
    # - Prefer dense within-N supervision when available: use pivot_within_dist (bars ahead).
    # - Else (legacy fallback): use pivot-to-next-pivot spacing on pivot rows.
    #
    # Target design (Opzione A):
    #   bucket 0: Near (1..10)
    #   bucket 1: Mid  (11..35)
    #   else:     -1   (masked / no supervision)
    pivot_time_bucket = np.full(len(out), -1, dtype=np.int32)

    used_dense_within = False
    try:
        pv_with_col = None
        if 'pivot_within_N_binary' in out.columns:
            pv_with_col = 'pivot_within_N_binary'
        elif 'pivot_within_N' in out.columns:
            pv_with_col = 'pivot_within_N'

        if pv_with_col is not None and 'pivot_within_dist' in out.columns:
            pv_with = _col_as_numeric_series(pv_with_col, default=0.0, fillna_value=0.0).to_numpy(dtype=float) > 0.5
            dist = _col_as_numeric_series('pivot_within_dist', default=np.nan, fillna_value=None).to_numpy(dtype=float)

            ok = pv_with & np.isfinite(dist) & (dist >= 1.0)
            if np.any(ok):
                d = dist[ok]
                b = np.full(int(np.sum(ok)), -1, dtype=np.int32)
                b[d <= 10.0] = 0
                b[(d > 10.0) & (d <= 35.0)] = 1
                pivot_time_bucket[ok] = b.astype(np.int32)
                used_dense_within = True
    except Exception:
        used_dense_within = False

    if (not used_dense_within) and np.any(pivot_present):
        # Legacy fallback: time-to-next-pivot for pivot rows only.
        # IMPORTANT:
        # - We do NOT use `next_pivot_lead` here because in current datasets it can be 0
        #   for the vast majority of rows (including pivots), which collapses the bucket labels.
        # - We derive lead bars from the actual pivot stream (pivot_present) so buckets are meaningful.
        piv_idx = np.flatnonzero(pivot_present)
        # Lead (in bars) from each pivot to the next pivot.
        # For the last pivot, treat as very slow (masked).
        lead_bars = np.full(len(out), np.nan, dtype=np.float32)
        if piv_idx.size >= 2:
            lead_bars[piv_idx[:-1]] = (piv_idx[1:] - piv_idx[:-1]).astype(np.float32)
        if piv_idx.size >= 1:
            # last pivot: no next pivot in-sample
            # Use a large lead to force into masked region.
            lead_bars[piv_idx[-1]] = 36.0

        lb = lead_bars[piv_idx]
        b = np.full(piv_idx.size, -1, dtype=np.int32)
        b[lb <= 10.0] = 0
        b[(lb > 10.0) & (lb <= 35.0)] = 1
        pivot_time_bucket[piv_idx] = b.astype(np.int32)

    # Direction class: 0 down, 1 up, 2 unknown
    # Spec: prefer price_delta_next + ATR to supervise economically meaningful moves.
    # IMPORTANT: direction supervision must not be too sparse, otherwise the LSTM head
    # collapses to a near-constant output and downstream policy becomes one-sided.
    # So we first label "strong" pivots via ATR threshold, then fall back to pivot type
    # (MIN->up, MAX->down) for remaining pivots.
    delta_src = 'price_delta_next' if 'price_delta_next' in out.columns else 'next_pivot_price_delta'
    delta = _col_as_numeric_series(delta_src, default=np.nan, fillna_value=None).to_numpy(dtype=np.float32)
    atr = _col_as_numeric_series('atr', default=np.nan, fillna_value=None).to_numpy(dtype=np.float32)
    atr_thr = np.where(np.isfinite(atr) & (atr > 0), atr * float(cfg.direction_atr_mult), np.nan)

    # Determine min/max flags robustly
    is_min = _col_as_numeric_series('is_min', default=0.0, fillna_value=0.0).astype(int).to_numpy() == 1
    is_max = _col_as_numeric_series('is_max', default=0.0, fillna_value=0.0).astype(int).to_numpy() == 1

    direction_class = np.full(len(out), 2, dtype=np.int32)
    # MAX pivots: expect down move => delta <= -ATR
    max_mask = pivot_present & (is_max | (label_num.to_numpy() == -1))
    good_down = max_mask & np.isfinite(delta) & np.isfinite(atr_thr) & (delta <= (-1.0 * atr_thr))
    direction_class[good_down] = 0

    # MIN pivots: expect up move => delta >= +ATR
    min_mask = pivot_present & (is_min | (label_num.to_numpy() == 1))
    good_up = min_mask & np.isfinite(delta) & np.isfinite(atr_thr) & (delta >= (+1.0 * atr_thr))
    direction_class[good_up] = 1

    # Fallback: label remaining pivots by pivot type.
    # This keeps semantics aligned with the spec:
    # - MAX pivot (local top) => down direction (0)
    # - MIN pivot (local bottom) => up direction (1)
    remaining = pivot_present & (direction_class == 2)
    if np.any(remaining):
        direction_class[remaining & max_mask] = 0
        direction_class[remaining & min_mask] = 1

    # Direction mask: by default supervise direction only on pivot samples.
    # NOTE: if a dense "within_N" next-pivot target stream exists (pivot_within_N + pivot_direction),
    # we will switch to that for more stable direction supervision (avoids head collapse).
    direction_mask = pivot_present.astype(np.int32)

    # Optional: restrict direction supervision to economically meaningful pivots only.
    # When using dense within_N supervision, this restriction is applied by mapping each supervised
    # row to its *target pivot* via pivot_timing_offset, and requiring that pivot_quality_tier >= min_tier.
    # Default: min_tier=2 (medium/strong).
    min_direction_tier = 2
    try:
        mt_cfg = (config.get('models', {}).get('lstm_multitask', {}) if isinstance(config, dict) else {}) or {}
        q_cfg = (mt_cfg.get('label_quality', {}) if isinstance(mt_cfg, dict) else {}) or {}
        min_direction_tier = int(q_cfg.get('min_direction_quality_tier', min_direction_tier) or min_direction_tier)
    except Exception:
        min_direction_tier = 2

    # Optional: official dual-direction targets in ACTION space (BUY/SELL).
    # Prefer dense next-pivot targets if present: pivot_within_N + pivot_direction.
    direction_buy: Optional[np.ndarray] = None
    direction_sell: Optional[np.ndarray] = None
    try:
        pv_with_col = 'pivot_within_N_binary' if 'pivot_within_N_binary' in out.columns else 'pivot_within_N'
        if pv_with_col in out.columns and 'pivot_direction' in out.columns:
            pv_with = _col_as_numeric_series(pv_with_col, default=0.0, fillna_value=0.0).to_numpy(dtype=float) > 0.5
            pv_dir = _col_as_numeric_series('pivot_direction', default=0.0, fillna_value=0.0).to_numpy(dtype=float).astype(int)

            # Derive direction_class consistent with schema-v3 encoding:
            # direction_class probs are [NEXT_MAX, NEXT_MIN, UNKNOWN]
            direction_class_dense = np.full(len(out), 2, dtype=np.int32)
            direction_class_dense[pv_with & (pv_dir == 2)] = 0
            direction_class_dense[pv_with & (pv_dir == 1)] = 1

            # Use dense direction_mask when it provides more supervision than pivot-only.
            # This keeps training stable even if pivot rows are rare.
            if overwrite or int(np.sum(direction_mask > 0)) < int(np.sum(pv_with)):
                direction_mask = pv_with.astype(np.int32)
            if overwrite or int(np.sum(direction_class != 2)) < int(np.sum(direction_class_dense != 2)):
                direction_class = direction_class_dense

            # Apply optional tier restriction on dense supervision.
            # We only supervise rows whose *target pivot* is tier>=min_direction_tier.
            # This reduces supervision noise from weak/ambiguous pivots while retaining within_N stability.
            try:
                if min_direction_tier > 0:
                    dist_i = None

                    # Prefer integer bar distance to target pivot when available.
                    # In current datasets this is the canonical within_N distance (1..N).
                    if 'pivot_within_dist' in out.columns:
                        dist = _col_as_numeric_series('pivot_within_dist', default=np.nan, fillna_value=None).to_numpy(dtype=float)
                        dist_i = np.full(dist.shape[0], -1, dtype=int)
                        dist_ok = np.isfinite(dist)
                        if np.any(dist_ok):
                            dist_i[dist_ok] = dist[dist_ok].astype(int)
                    elif 'pivot_timing_offset' in out.columns:
                        # Fallback: some datasets expose a timing offset field.
                        # Note: this can be non-integer / normalized; we round as best-effort.
                        off = pd.to_numeric(out.get('pivot_timing_offset', np.nan), errors='coerce').to_numpy(dtype=float)
                        dist_i = np.where(np.isfinite(off), np.round(off).astype(int), -1)

                    if dist_i is not None:
                        idx = (np.arange(len(out), dtype=int) + dist_i).astype(int)
                        ok = (dist_i >= 0) & (idx >= 0) & (idx < len(out))
                        tgt_tier = np.zeros(len(out), dtype=np.int32)
                        tgt_tier[ok] = pivot_quality_tier[idx[ok]].astype(np.int32)
                        direction_mask = (pv_with & ok & (tgt_tier >= int(min_direction_tier))).astype(np.int32)
            except Exception:
                pass

            # Action mapping
            action_mode = 'label'
            try:
                det = (config.get('lstm_signal_detection', {}) if isinstance(config, dict) else {}) or {}
                if isinstance(det, dict):
                    action_mode = str(det.get('action_mode', action_mode) or action_mode)
            except Exception:
                action_mode = 'label'
            action_mode = str(action_mode).strip().lower()

            from algorithm.utils.pivot_semantics import action_from_next_pivot

            actions = np.array([action_from_next_pivot(int(v), action_mode) for v in pv_dir], dtype=np.int8)
            direction_buy = (pv_with & (actions == 1)).astype(np.int32)
            direction_sell = (pv_with & (actions == -1)).astype(np.int32)
    except Exception:
        direction_buy = None
        direction_sell = None

    # Fallback: if we couldn't derive dense action targets, derive pivot-only BUY/SELL from direction_class.
    if direction_buy is None or direction_sell is None:
        try:
            action_mode = 'label'
            try:
                det = (config.get('lstm_signal_detection', {}) if isinstance(config, dict) else {}) or {}
                if isinstance(det, dict):
                    action_mode = str(det.get('action_mode', action_mode) or action_mode)
            except Exception:
                action_mode = 'label'
            action_mode = str(action_mode).strip().lower()
            is_up = (direction_class == 1)
            is_down = (direction_class == 0)
            # label: up->BUY, down->SELL | contrarian: flip
            if action_mode in ('contrarian', 'contra'):
                direction_buy = (pivot_present & is_down).astype(np.int32)
                direction_sell = (pivot_present & is_up).astype(np.int32)
            else:
                direction_buy = (pivot_present & is_up).astype(np.int32)
                direction_sell = (pivot_present & is_down).astype(np.int32)
        except Exception:
            direction_buy = np.zeros(len(out), dtype=np.int32)
            direction_sell = np.zeros(len(out), dtype=np.int32)

    # Attach
    if overwrite or 'pivot_score' not in out.columns:
        out['pivot_score'] = pivot_score.astype(np.float32)
    if overwrite or 'pivot_quality_tier' not in out.columns:
        out['pivot_quality_tier'] = pivot_quality_tier.astype(np.int32)
    if overwrite or 'pivot_time_bucket' not in out.columns:
        out['pivot_time_bucket'] = pivot_time_bucket.astype(np.int32)
    if overwrite or 'direction_class' not in out.columns:
        out['direction_class'] = direction_class.astype(np.int32)
    if overwrite or 'direction_mask' not in out.columns:
        out['direction_mask'] = direction_mask.astype(np.int32)
    if overwrite or 'direction_buy' not in out.columns:
        out['direction_buy'] = np.asarray(direction_buy, dtype=np.int32)
    if overwrite or 'direction_sell' not in out.columns:
        out['direction_sell'] = np.asarray(direction_sell, dtype=np.int32)

    return out
