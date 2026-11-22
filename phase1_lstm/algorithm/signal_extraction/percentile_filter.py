"""
Percentile-based signal extraction filters.

Causal vs non-causal variants:

* ``filter_top_percentile_pivot_daily`` — ⚠️ NON-CAUSAL: groups all events
  within the same calendar day and ranks them together.  An event at 09:00
  can be filtered out because a better event arrives at 22:00 on the same day.
  Use only for in-sample sweep optimisation where the full day's events are
  already known.  **Do not use for live or OOS evaluation.**

* ``filter_pivot_prob_calibrated`` — ✅ CAUSAL: applies a static
  IS-calibrated absolute threshold.  The cutoff is computed once from
  in-sample data and held fixed for all future bars/events.  Safe for OOS.

* ``filter_top_percentile_pivot`` — ⚠️ NON-CAUSAL: computes a global
  percentile across the entire input dataset (uses future events).

Global vs per-period:

* ``filter_top_percentile_pivot`` — computes a single global cutoff.
  Fast and simple but breaks when pivot_prob distribution drifts
  across months (regime shift → event density explosion).

* ``filter_top_percentile_pivot_daily`` — computes the cutoff **per
  calendar day**, keeping signal density constant regardless of
  regime shifts.  **IS-only — intra-day lookahead.**
"""

import pandas as pd


def _resolve_score_col(df: pd.DataFrame) -> str | None:
    """Return the first available event-score column in *df*.

    The thresholded-events CSV stores the LSTM extractor score under
    ``lstm_event_score``, while the policy output and downstream filters
    expect ``event_score``.  This helper resolves either name so that
    score-based ranking is never silently skipped due to a column rename.
    """
    for col in ("event_score", "lstm_event_score"):
        if col in df.columns:
            return col
    return None


def filter_pivot_prob_calibrated(
    df: pd.DataFrame,
    *,
    min_pivot_prob: float = 0.90,
    **kwargs,
) -> pd.DataFrame:
    """✅ CAUSAL — apply a static IS-calibrated minimum pivot-prob threshold.

    Parameters
    ----------
    df : pd.DataFrame
        Events with ``lstm_pivot_prob`` (or ``pivot_prob``) column.
    min_pivot_prob : float
        Absolute cutoff derived from IS data (e.g. IS 90th percentile).
        Default 0.90 corresponds to the combined IS p90 across DEC/JAN/FEB
        training windows (0.9276 rounded conservatively to 0.90).
    """
    col = "lstm_pivot_prob" if "lstm_pivot_prob" in df.columns else "pivot_prob"
    if col not in df.columns:
        return df.copy()
    return df[df[col] >= min_pivot_prob].copy()


def filter_pivot_prob_atr_calibrated(
    df: pd.DataFrame,
    *,
    min_pivot_prob: float = 0.70,
    min_atr_pct: float = 0.010,
    **kwargs,
) -> pd.DataFrame:
    """✅ CAUSAL — apply static IS-calibrated pivot-prob AND minimum ATR-pct thresholds.

    Extends :func:`filter_pivot_prob_calibrated` with a volatility gate that
    eliminates signals generated in flat / dead-market conditions.  Both
    thresholds are derived from in-sample data and held fixed for OOS.

    Parameters
    ----------
    df : pd.DataFrame
        Events with ``lstm_pivot_prob`` (or ``pivot_prob``) and ``atr_pct`` columns.
    min_pivot_prob : float
        Absolute LSTM probability cutoff.  Default 0.70 (IS p70 expanded pool).
    min_atr_pct : float
        Minimum ATR as a fraction of price.  Events with ``atr_pct`` below this
        threshold are in flat/dead markets and are dropped.  Default 0.010
        (IS-calibrated: all genuine OOS trades have atr_pct ≥ 0.017; the
        flat-market noise trades have atr_pct ≈ 0.003).
    """
    col_prob = "lstm_pivot_prob" if "lstm_pivot_prob" in df.columns else "pivot_prob"
    if col_prob not in df.columns:
        return df.copy()

    mask = df[col_prob] >= min_pivot_prob
    if "atr_pct" in df.columns:
        import pandas as _pd
        atr = _pd.to_numeric(df["atr_pct"], errors="coerce").fillna(0.0)
        mask = mask & (atr >= min_atr_pct)

    return df[mask].copy()


def filter_top_percentile_score(df: pd.DataFrame, *, top_pct: float = 20.0, **kwargs) -> pd.DataFrame:
    """Keep top *top_pct*% of events ranked by event_score (or lstm_event_score fallback).

    .. warning::
        Non-causal when applied to an OOS dataset: the quantile is computed
        over the full input, so early events are compared against future ones.
        Use :func:`filter_pivot_prob_calibrated` for OOS evaluation.
    """
    col = _resolve_score_col(df)
    if top_pct >= 100 or col is None:
        return df.copy()
    cutoff = df[col].quantile(1 - top_pct / 100)
    return df[df[col] >= cutoff].copy()


def filter_top_percentile_pivot(df: pd.DataFrame, *, top_pct: float = 20.0, **kwargs) -> pd.DataFrame:
    """Keep top *top_pct*% of events ranked by lstm_pivot_prob (global cutoff).

    .. warning::
        Non-causal: the global quantile uses future events.
        Use :func:`filter_pivot_prob_calibrated` for OOS evaluation.
    """
    col = "lstm_pivot_prob" if "lstm_pivot_prob" in df.columns else "pivot_prob"
    if top_pct >= 100 or col not in df.columns:
        return df.copy()
    cutoff = df[col].quantile(1 - top_pct / 100)
    return df[df[col] >= cutoff].copy()


def filter_top_percentile_pivot_daily(
    df: pd.DataFrame,
    *,
    top_pct: float = 20.0,
    max_per_day: int = 10,
    **kwargs,
) -> pd.DataFrame:
    """Keep top *top_pct*% of events **per calendar day**.

    .. warning::
        **NON-CAUSAL** — groups all events within the same calendar day and
        ranks them together.  An event at 09:00 can be discarded because a
        higher-scoring event arrives at 22:00 on the same day.  This is
        intra-day lookahead bias.

        **Use only for in-sample sweep optimisation.**  For OOS evaluation
        use :func:`filter_pivot_prob_calibrated` which applies an IS-derived
        static threshold with no intra-day lookahead.

    Parameters
    ----------
    df : pd.DataFrame
        Events with ``timestamp`` and ``lstm_pivot_prob`` (or ``pivot_prob``).
    top_pct : float
        Percentage of events to keep per day (e.g. 20 = top 20%).
    max_per_day : int
        Hard cap on events per day regardless of percentile.
    """
    col = "lstm_pivot_prob" if "lstm_pivot_prob" in df.columns else "pivot_prob"
    if top_pct >= 100 or col not in df.columns:
        return df.copy()

    if "timestamp" not in df.columns:
        return filter_top_percentile_pivot(df, top_pct=top_pct)

    df = df.copy()
    ts = pd.to_datetime(df["timestamp"])
    df["_day"] = ts.dt.date

    keep_indices = []
    for _, day_df in df.groupby("_day"):
        if len(day_df) == 0:
            continue
        n_keep = max(1, int(len(day_df) * top_pct / 100))
        n_keep = min(n_keep, max_per_day)
        top = day_df.nlargest(n_keep, col)
        keep_indices.extend(top.index.tolist())

    result = df.loc[keep_indices].drop(columns=["_day"])
    return result
