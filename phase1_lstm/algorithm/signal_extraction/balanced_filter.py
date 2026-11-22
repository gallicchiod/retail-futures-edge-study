"""
Balanced-direction and composite signal extraction filters.
"""

import pandas as pd

from algorithm.signal_extraction.percentile_filter import _resolve_score_col


def filter_baseline(df: pd.DataFrame, **kwargs) -> pd.DataFrame:
    """No filtering — all events pass through."""
    return df.copy()


def filter_balanced_direction(df: pd.DataFrame, *, top_pct: float = 20.0, **kwargs) -> pd.DataFrame:
    """Keep top *top_pct*% by event_score, separately for buy and sell.

    This maintains a balanced buy/sell ratio in the output, preventing
    directional skew from dominating the extraction.
    """
    score_col = _resolve_score_col(df)
    if top_pct >= 100 or score_col is None:
        return df.copy()
    sig_col = "signal" if "signal" in df.columns else None
    if sig_col is None:
        from algorithm.signal_extraction.percentile_filter import filter_top_percentile_score
        return filter_top_percentile_score(df, top_pct=top_pct)

    buys = df[df[sig_col] == 1]
    sells = df[df[sig_col] == -1]
    rest = df[(df[sig_col] != 1) & (df[sig_col] != -1)]

    parts = [rest]
    for part in [buys, sells]:
        if len(part) > 0:
            cutoff = part[score_col].quantile(1 - top_pct / 100)
            parts.append(part[part[score_col] >= cutoff])
    non_empty = [p for p in parts if len(p) > 0]
    if not non_empty:
        return df.iloc[:0].copy()
    return pd.concat(non_empty).sort_index()


def filter_composite(
    df: pd.DataFrame,
    *,
    min_pivot_prob: float = 0.90,
    min_event_score: float = 1.10,
    max_buy_ratio: float = 0.80,
    **kwargs,
) -> pd.DataFrame:
    """Composite filter: pivot_prob + event_score + direction balance."""
    pp_col = "lstm_pivot_prob" if "lstm_pivot_prob" in df.columns else "pivot_prob"
    score_col = _resolve_score_col(df)
    if pp_col not in df.columns or score_col is None:
        return df.copy()

    filtered = df[
        (df[pp_col] >= min_pivot_prob) & (df[score_col] >= min_event_score)
    ].copy()

    # Enforce direction balance (deterministic: drop lowest event_score buys)
    sig_col = "signal" if "signal" in filtered.columns else None
    if sig_col and len(filtered) > 0:
        n_buy = (filtered[sig_col] == 1).sum()
        n_sell = (filtered[sig_col] == -1).sum()
        total = n_buy + n_sell
        if total > 0 and n_buy / total > max_buy_ratio:
            excess = int(n_buy - max_buy_ratio * total)
            if excess > 0:
                buy_rows = filtered[filtered[sig_col] == 1].sort_values(score_col)
                drop_idx = buy_rows.index[: min(excess, len(buy_rows))]
                filtered = filtered.drop(drop_idx)

    return filtered
