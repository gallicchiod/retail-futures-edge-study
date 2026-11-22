from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional, Tuple

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class EventExtractorV2Config:
    """Local-max + non-max-suppression event extraction for LSTM probabilities.

    Notes:
    - This is intentionally *post-processing only* (no PnL optimization).
    - It is designed to prevent the "every bar above threshold == event" failure mode.
    """

    threshold: float = 0.90
    local_max_window: int = 121
    min_separation_minutes: float = 180.0
    min_separation_bars: int = 0
    max_events_per_day: Optional[int] = None


def _as_datetime_index(ts: Optional[Iterable]) -> Optional[pd.DatetimeIndex]:
    if ts is None:
        return None
    if isinstance(ts, pd.DatetimeIndex):
        return ts
    try:
        out = pd.to_datetime(pd.Series(list(ts)), utc=True, errors='coerce')
        out = out.dropna()
        # If coercion dropped items, we can't reliably align; return None.
        if len(out) == 0:
            return None
        # We must preserve original length; re-parse with index alignment.
        out2 = pd.to_datetime(pd.Index(list(ts)), utc=True, errors='coerce')
        if out2.isna().any():
            return None
        return pd.DatetimeIndex(out2)
    except Exception:
        return None


def _infer_bar_seconds(ts: pd.DatetimeIndex) -> Optional[float]:
    try:
        if ts is None or len(ts) < 3:
            return None
        diffs = pd.Series(ts).diff().dropna().dt.total_seconds().to_numpy(dtype=float)
        diffs = diffs[np.isfinite(diffs) & (diffs > 0)]
        if diffs.size == 0:
            return None
        return float(np.median(diffs))
    except Exception:
        return None


def extract_lstm_events_v2(
    *,
    timestamps: Optional[Iterable],
    probs: np.ndarray,
    threshold: float,
    local_max_window: int = 121,
    mode: str = 'causal_confirmed',
    min_separation_minutes: float = 180.0,
    min_separation_bars: int = 0,
    max_events_per_day: Optional[int] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """Return (is_event, event_score) for a probability series.

        Implementation:
        - We first detect candidate peaks as *centered* local maxima within `local_max_window`.
        - Then we emit events using either:
            - mode='centered': emit at the peak index (NON-causal; for offline diagnostics only)
            - mode='causal_confirmed': emit with a confirmation delay of `local_max_window//2` bars
                (causal for backtest/live: you only emit once enough future bars have been observed).
        - Apply non-max suppression with a minimum time separation.
        - Optional cap per day.

    Args:
        timestamps: iterable of timestamps aligned to probs (UTC recommended). If None, uses bar-index spacing.
        probs: array-like float, can include NaNs.
        threshold: minimum probability.

    Returns:
        is_event: bool array shape (N,)
        event_score: float array shape (N,) (0 for non-events)
    """
    p = np.asarray(probs, dtype=float)
    n = int(p.size)
    if n == 0:
        return np.zeros((0,), dtype=bool), np.zeros((0,), dtype=float)

    # Sanitize window
    w = int(local_max_window) if int(local_max_window) > 1 else 3
    if w % 2 == 0:
        w += 1

    ts = _as_datetime_index(timestamps)

    s = pd.Series(p)
    # centered rolling max ignoring NaNs (peak detection step)
    roll_max = s.rolling(window=w, center=True, min_periods=1).max()
    cand = (s >= float(threshold)) & (s == roll_max) & np.isfinite(s)

    cand_idx = np.flatnonzero(cand.to_numpy(dtype=bool))
    if cand_idx.size == 0:
        return np.zeros((n,), dtype=bool), np.zeros((n,), dtype=float)

    # Score = probability (can be extended to prob*confidence upstream)
    cand_scores = p[cand_idx]

    mode_norm = str(mode or 'causal_confirmed').strip().lower()
    if mode_norm not in {'centered', 'causal_confirmed'}:
        mode_norm = 'causal_confirmed'

    # Map candidate peaks to emitted event indices.
    # - centered: emit at the peak index (non-causal)
    # - causal_confirmed: emit at peak index + delay (causal, with delay)
    if mode_norm == 'causal_confirmed':
        delay = int(w // 2)
        emit_idx_raw = cand_idx + delay
    else:
        delay = 0
        emit_idx_raw = cand_idx

    # Filter out-of-range emitted indices
    keep = emit_idx_raw < n
    emit_idx_raw = emit_idx_raw[keep]
    emit_scores_raw = cand_scores[keep]

    if emit_idx_raw.size == 0:
        return np.zeros((n,), dtype=bool), np.zeros((n,), dtype=float)

    # If multiple peaks map to the same emitted index, keep the max score.
    # This can happen in causal_confirmed mode with flat/plateau maxima.
    uniq_idx: dict[int, float] = {}
    for i, sc in zip(emit_idx_raw.tolist(), emit_scores_raw.tolist()):
        ii = int(i)
        ss = float(sc)
        prev = uniq_idx.get(ii)
        if prev is None or ss > prev:
            uniq_idx[ii] = ss

    emit_idx = np.array(sorted(uniq_idx.keys()), dtype=int)
    emit_scores = np.array([uniq_idx[int(i)] for i in emit_idx], dtype=float)

    # Determine min separation in either minutes (preferred with timestamps) or bars.
    min_sep_bars_eff = int(min_separation_bars) if int(min_separation_bars) > 0 else 0
    min_sep_seconds: Optional[float] = None
    if ts is not None:
        min_sep_seconds = float(min_separation_minutes) * 60.0
        # If minutes is not meaningful, infer from bars
        if not np.isfinite(min_sep_seconds) or min_sep_seconds <= 0:
            min_sep_seconds = None

        if min_sep_seconds is None and min_sep_bars_eff > 0:
            bs = _infer_bar_seconds(ts)
            if bs is not None:
                min_sep_seconds = float(min_sep_bars_eff) * bs

    # Non-max suppression: highest score first.
    order = np.argsort(-emit_scores)  # descending
    selected: list[int] = []

    def _too_close(i: int, j: int) -> bool:
        if ts is not None and min_sep_seconds is not None:
            dt = abs((ts[i] - ts[j]).total_seconds())
            return dt < min_sep_seconds
        if min_sep_bars_eff > 0:
            return abs(i - j) < min_sep_bars_eff
        return False

    for k in order:
        i = int(emit_idx[k])
        ok = True
        for j in selected:
            if _too_close(i, int(j)):
                ok = False
                break
        if ok:
            selected.append(i)

    is_event = np.zeros((n,), dtype=bool)
    is_event[selected] = True

    # Optional cap per day
    if ts is not None and max_events_per_day is not None:
        try:
            cap = int(max_events_per_day)
        except Exception:
            cap = 0
        if cap > 0 and len(selected) > 0:
            sel = np.array(selected, dtype=int)
            days = pd.Series(ts.normalize())
            # For each day, keep top-k by score
            for day, idxs in days.iloc[sel].groupby(days.iloc[sel]).groups.items():
                idxs = np.array(list(idxs), dtype=int)
                # idxs are positions in 'days', i.e. row indexes
                day_scores = p[idxs]
                keep_order = np.argsort(-day_scores)
                keep = set(int(x) for x in idxs[keep_order[:cap]])
                drop = [int(x) for x in idxs if int(x) not in keep]
                if drop:
                    is_event[drop] = False
    event_score = np.where(is_event, p, 0.0)
    return is_event, event_score


__all__ = [
    'EventExtractorV2Config',
    'extract_lstm_events_v2',
]
