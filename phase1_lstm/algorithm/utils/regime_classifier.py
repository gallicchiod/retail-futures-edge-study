"""
Lightweight regime classifier for ATS tagging.

Labels each bar/trade as HIGH / MID / LOW regime based on:
  - ATR percentile (rolling 10k bars, ~25 trading days at 1-min)
  - ADX value

Usage:
    from algorithm.utils.regime_classifier import classify_regime_from_metrics

    regime = classify_regime_from_metrics(
        atr=bar["atr"],
        atr_pct=bar["atr_pct"],
        adx=bar["adx"],
        close=bar["close"],
    )
    # returns "HIGH" | "MID" | "LOW" | "UNKNOWN"

This is MONITORING infrastructure only — no trading logic depends on this.
"""

from __future__ import annotations

from typing import Optional

# Regime thresholds (derived from Dec25-Mar26 bar analysis, all-HIGH-vol period)
_ATR_PCT_HIGH_THRESHOLD = 0.0015   # atr_pct above this → potential HIGH
_ATR_PCT_LOW_THRESHOLD  = 0.0006   # atr_pct below this → potential LOW
_ADX_HIGH_THRESHOLD     = 25.0     # strong trend
_ADX_LOW_THRESHOLD      = 15.0     # choppy/ranging


def classify_regime_from_metrics(
    atr: Optional[float],
    adx: Optional[float],
    close: Optional[float],
    atr_pct: Optional[float] = None,
) -> str:
    """
    Classify market regime from bar-level indicators.

    Returns: "HIGH" | "MID" | "LOW" | "UNKNOWN"
    """
    try:
        # Prefer atr_pct if provided, otherwise compute from atr/close
        if atr_pct is None and atr is not None and close is not None and close > 0:
            atr_pct = float(atr) / float(close)

        if atr_pct is None or adx is None:
            return "UNKNOWN"

        atr_pct = float(atr_pct)
        adx     = float(adx)

        if atr_pct >= _ATR_PCT_HIGH_THRESHOLD and adx >= _ADX_HIGH_THRESHOLD:
            return "HIGH"
        if atr_pct <= _ATR_PCT_LOW_THRESHOLD or adx < _ADX_LOW_THRESHOLD:
            return "LOW"
        return "MID"

    except Exception:
        return "UNKNOWN"
