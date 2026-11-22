"""
Pivot-probability and threshold-based signal extraction filters.
"""

import pandas as pd


def filter_pivot_prob(df: pd.DataFrame, *, threshold: float = 0.90, **kwargs) -> pd.DataFrame:
    """Keep events where lstm_pivot_prob >= *threshold*."""
    col = "lstm_pivot_prob" if "lstm_pivot_prob" in df.columns else "pivot_prob"
    if col not in df.columns:
        return df.copy()
    return df[df[col] >= threshold].copy()


def filter_confidence(df: pd.DataFrame, *, threshold: float = 0.90, **kwargs) -> pd.DataFrame:
    """Keep events where confidence >= *threshold*."""
    col = "lstm_confidence_weight" if "lstm_confidence_weight" in df.columns else "confidence"
    if col not in df.columns:
        return df.copy()
    return df[df[col] >= threshold].copy()


def filter_pivot_score(df: pd.DataFrame, *, threshold: float = 0.50, **kwargs) -> pd.DataFrame:
    """Keep events where pivot_score >= *threshold*."""
    if "pivot_score" not in df.columns:
        return df.copy()
    return df[df["pivot_score"] >= threshold].copy()
