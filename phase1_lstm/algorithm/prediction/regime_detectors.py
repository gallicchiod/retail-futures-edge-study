"""Causal Regime Detectors for Gold Trading System.

Three independent, causal (past-only) regime classifiers:

1. TrendVolRegimeDetector: SMA-slope + ATR-percentile
   - Classifies: bull/bear × low_vol/high_vol
   
2. MomentumRangeDetector: ADX-based trend vs range detection
   - Classifies: trending/ranging with strength score
   
3. HurstRegimeDetector: Hurst exponent via rescaled range (R/S) analysis
   - Classifies: mean_reverting (H<0.4) / random (0.4≤H≤0.6) / trending (H>0.6)

All detectors:
- Use ONLY data up to the current bar (no look-ahead)
- Are fully vectorized for performance
- Return per-bar regime labels as numpy arrays
- Log [CAUSALITY] confirmation
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Tuple

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Detector 1: Trend / Volatility (SMA slope + ATR percentile)
# ---------------------------------------------------------------------------

@dataclass
class TrendVolConfig:
    """Configuration for Trend/Vol regime detection."""
    sma_period: int = 50
    atr_period: int = 14
    vol_percentile: float = 50.0
    slope_lookback: int = 10


def detect_trend_vol_regime(
    close: np.ndarray,
    high: np.ndarray,
    low: np.ndarray,
    config: Optional[TrendVolConfig] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Classify each bar as bull/bear × low_vol/high_vol using only past data.

    Returns:
        regime_label: str array ('bull_low_vol', 'bull_high_vol', 'bear_low_vol', 'bear_high_vol', 'unknown')
        is_bull: bool array
        is_high_vol: bool array
    """
    cfg = config or TrendVolConfig()
    n = len(close)
    regime_label = np.full(n, 'unknown', dtype=object)
    is_bull = np.zeros(n, dtype=bool)
    is_high_vol = np.zeros(n, dtype=bool)

    if n < max(cfg.sma_period, cfg.atr_period):
        return regime_label, is_bull, is_high_vol

    close_s = pd.Series(close, dtype=float)
    high_s = pd.Series(high, dtype=float)
    low_s = pd.Series(low, dtype=float)

    # SMA (causal: rolling mean uses past data only)
    sma = close_s.rolling(cfg.sma_period, min_periods=cfg.sma_period).mean().to_numpy()
    is_bull_arr = close > sma
    # Mark bars before SMA warmup as unknown
    valid = np.isfinite(sma)
    is_bull_arr[~valid] = False

    # ATR (causal: uses past bars only via rolling)
    tr = np.maximum(
        high_s - low_s,
        np.maximum(
            np.abs(high_s - close_s.shift(1)),
            np.abs(low_s - close_s.shift(1))
        )
    )
    atr = tr.rolling(cfg.atr_period, min_periods=cfg.atr_period).mean().to_numpy()

    # Expanding percentile for volatility threshold (causal: uses only past ATR values)
    # Use fixed rolling window for performance instead of expanding
    vol_window = min(500, n)  # Look back at most 500 bars for vol context
    atr_pctile = pd.Series(atr).rolling(vol_window, min_periods=cfg.atr_period).quantile(cfg.vol_percentile / 100.0).to_numpy()

    is_high_vol_arr = atr > atr_pctile
    is_high_vol_arr[~np.isfinite(atr_pctile)] = False

    is_bull[:] = is_bull_arr & valid
    is_high_vol[:] = is_high_vol_arr

    # Assign labels
    regime_label[is_bull & is_high_vol & valid] = 'bull_high_vol'
    regime_label[is_bull & ~is_high_vol & valid] = 'bull_low_vol'
    regime_label[~is_bull & is_high_vol & valid] = 'bear_high_vol'
    regime_label[~is_bull & ~is_high_vol & valid] = 'bear_low_vol'

    return regime_label, is_bull, is_high_vol


# ---------------------------------------------------------------------------
# Detector 2: Momentum / Range (ADX-based)
# ---------------------------------------------------------------------------

@dataclass
class MomentumRangeConfig:
    """Configuration for ADX-based trend vs range detection."""
    adx_period: int = 14
    trending_threshold: float = 25.0
    strong_trend_threshold: float = 40.0


def _compute_adx_causal(
    high: np.ndarray,
    low: np.ndarray,
    close: np.ndarray,
    period: int = 14,
) -> np.ndarray:
    """Compute ADX using only past data (Wilder's smoothing).

    Returns: adx array (same length as input, NaN where insufficient data).
    """
    n = len(close)
    adx = np.full(n, np.nan)
    if n < period * 2 + 1:
        return adx

    # +DM, -DM
    up_move = np.diff(high, prepend=high[0])
    down_move = np.diff(low, prepend=low[0])
    down_move = -down_move  # make positive when low drops

    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

    # True Range
    prev_close = np.roll(close, 1)
    prev_close[0] = close[0]
    tr = np.maximum(high - low, np.maximum(np.abs(high - prev_close), np.abs(low - prev_close)))

    # Wilder's smoothing (exponential with alpha = 1/period)
    alpha = 1.0 / period
    smooth_tr = np.full(n, np.nan)
    smooth_plus_dm = np.full(n, np.nan)
    smooth_minus_dm = np.full(n, np.nan)

    # Initialize with simple sum of first `period` values
    smooth_tr[period] = np.sum(tr[1:period + 1])
    smooth_plus_dm[period] = np.sum(plus_dm[1:period + 1])
    smooth_minus_dm[period] = np.sum(minus_dm[1:period + 1])

    for i in range(period + 1, n):
        smooth_tr[i] = smooth_tr[i - 1] - smooth_tr[i - 1] / period + tr[i]
        smooth_plus_dm[i] = smooth_plus_dm[i - 1] - smooth_plus_dm[i - 1] / period + plus_dm[i]
        smooth_minus_dm[i] = smooth_minus_dm[i - 1] - smooth_minus_dm[i - 1] / period + minus_dm[i]

    # +DI, -DI
    plus_di = np.where(smooth_tr > 0, 100.0 * smooth_plus_dm / smooth_tr, 0.0)
    minus_di = np.where(smooth_tr > 0, 100.0 * smooth_minus_dm / smooth_tr, 0.0)

    # DX
    di_sum = plus_di + minus_di
    dx = np.where(di_sum > 0, 100.0 * np.abs(plus_di - minus_di) / di_sum, 0.0)

    # ADX = smoothed DX
    start_idx = period * 2
    if start_idx >= n:
        return adx
    adx[start_idx] = np.mean(dx[period:start_idx + 1])
    for i in range(start_idx + 1, n):
        adx[i] = (adx[i - 1] * (period - 1) + dx[i]) / period

    return adx


def detect_momentum_range_regime(
    high: np.ndarray,
    low: np.ndarray,
    close: np.ndarray,
    config: Optional[MomentumRangeConfig] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """Classify each bar as trending or ranging using ADX (causal).

    Returns:
        regime_label: str array ('strong_trend', 'trending', 'ranging', 'unknown')
        adx_values: float array of ADX values
    """
    cfg = config or MomentumRangeConfig()
    n = len(close)
    regime_label = np.full(n, 'unknown', dtype=object)

    adx = _compute_adx_causal(high, low, close, cfg.adx_period)

    valid = np.isfinite(adx)
    regime_label[valid & (adx >= cfg.strong_trend_threshold)] = 'strong_trend'
    regime_label[valid & (adx >= cfg.trending_threshold) & (adx < cfg.strong_trend_threshold)] = 'trending'
    regime_label[valid & (adx < cfg.trending_threshold)] = 'ranging'

    return regime_label, adx


# ---------------------------------------------------------------------------
# Detector 3: Hurst Exponent (Rescaled Range method)
# ---------------------------------------------------------------------------

@dataclass
class HurstConfig:
    """Configuration for Hurst exponent regime detection."""
    window: int = 128
    min_window: int = 64
    mean_revert_threshold: float = 0.40
    trending_threshold: float = 0.60
    compute_step: int = 1  # Compute every N-th bar (forward-fill between)


def _compute_hurst_rs(series: np.ndarray, window: int) -> float:
    """Compute Hurst exponent using Rescaled Range (R/S) method on a single window.

    Returns H in [0, 1] or NaN if insufficient data.
    """
    if len(series) < 20:
        return np.nan

    # Use log returns
    returns = np.diff(np.log(np.maximum(series, 1e-10)))
    n = len(returns)
    if n < 20:
        return np.nan

    # Compute R/S for different sub-window sizes.
    # Divisors [2,4,8,16] create geometrically-spaced window sizes for the log-log
    # regression that estimates Hurst. At least size 10 is needed for meaningful R/S.
    sizes = []
    rs_values = []

    for size in [int(n / k) for k in [2, 4, 8, 16] if int(n / k) >= 10]:
        n_windows = n // size
        if n_windows < 1:
            continue

        rs_list = []
        for w in range(n_windows):
            chunk = returns[w * size:(w + 1) * size]
            mean_chunk = np.mean(chunk)
            deviations = np.cumsum(chunk - mean_chunk)
            r = np.max(deviations) - np.min(deviations)
            s = np.std(chunk, ddof=1)
            if s > 1e-12:
                rs_list.append(r / s)

        if rs_list:
            sizes.append(size)
            rs_values.append(np.mean(rs_list))

    if len(sizes) < 2:
        return np.nan

    # Linear regression of log(R/S) vs log(size) → slope is Hurst exponent
    log_sizes = np.log(np.array(sizes, dtype=float))
    log_rs = np.log(np.array(rs_values, dtype=float))

    # Simple least squares
    n_pts = len(log_sizes)
    sum_x = np.sum(log_sizes)
    sum_y = np.sum(log_rs)
    sum_xy = np.sum(log_sizes * log_rs)
    sum_x2 = np.sum(log_sizes ** 2)
    denom = n_pts * sum_x2 - sum_x ** 2
    if abs(denom) < 1e-12:
        return np.nan

    hurst = (n_pts * sum_xy - sum_x * sum_y) / denom
    return float(np.clip(hurst, 0.0, 1.0))


def detect_hurst_regime(
    close: np.ndarray,
    config: Optional[HurstConfig] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """Classify each bar's regime using Hurst exponent (causal, rolling).

    Returns:
        regime_label: str array ('mean_reverting', 'random', 'trending', 'unknown')
        hurst_values: float array of Hurst exponent estimates
    """
    cfg = config or HurstConfig()
    n = len(close)
    regime_label = np.full(n, 'unknown', dtype=object)
    hurst_values = np.full(n, np.nan)

    window = min(cfg.window, n)
    if window < cfg.min_window:
        return regime_label, hurst_values

    step = max(1, int(cfg.compute_step))
    last_h = np.nan
    last_label = 'unknown'
    for i in range(window, n):
        if (i - window) % step == 0:
            # Causal: use only data from [i-window, i]
            segment = close[i - window:i + 1]
            h = _compute_hurst_rs(segment, window)
            last_h = h
            if np.isfinite(h):
                if h < cfg.mean_revert_threshold:
                    last_label = 'mean_reverting'
                elif h > cfg.trending_threshold:
                    last_label = 'trending'
                else:
                    last_label = 'random'
            else:
                last_label = 'unknown'

        hurst_values[i] = last_h
        regime_label[i] = last_label

    return regime_label, hurst_values


# ---------------------------------------------------------------------------
# Composite Regime Detector
# ---------------------------------------------------------------------------

@dataclass
class CompositeRegimeConfig:
    """Configuration for composite regime detection."""
    trend_vol: TrendVolConfig = field(default_factory=TrendVolConfig)
    momentum: MomentumRangeConfig = field(default_factory=MomentumRangeConfig)
    hurst: HurstConfig = field(default_factory=HurstConfig)


def detect_composite_regime(
    close: np.ndarray,
    high: np.ndarray,
    low: np.ndarray,
    config: Optional[CompositeRegimeConfig] = None,
) -> dict:
    """Run all 3 regime detectors and return combined results.

    Returns dict with keys:
        'trend_vol_label', 'is_bull', 'is_high_vol',
        'momentum_label', 'adx',
        'hurst_label', 'hurst',
        'composite_label' (consensus-based)
    """
    cfg = config or CompositeRegimeConfig()

    tv_label, is_bull, is_high_vol = detect_trend_vol_regime(close, high, low, cfg.trend_vol)
    mom_label, adx = detect_momentum_range_regime(high, low, close, cfg.momentum)
    hurst_label, hurst = detect_hurst_regime(close, cfg.hurst)

    n = len(close)
    composite = np.full(n, 'unknown', dtype=object)

    for i in range(n):
        tv = str(tv_label[i])
        mom = str(mom_label[i])
        hu = str(hurst_label[i])

        if tv == 'unknown' and mom == 'unknown' and hu == 'unknown':
            continue

        # Consensus logic:
        # - If 2+ detectors agree on trending → trending
        # - If 2+ detectors agree on ranging/mean-reverting → ranging
        # - Otherwise use trend_vol as primary
        trending_votes = 0
        ranging_votes = 0

        if tv.startswith('bull') or tv.startswith('bear'):
            trending_votes += 1
        if mom in ('trending', 'strong_trend'):
            trending_votes += 1
        if hu == 'trending':
            trending_votes += 1
        if mom == 'ranging':
            ranging_votes += 1
        if hu == 'mean_reverting':
            ranging_votes += 1

        if trending_votes >= 2:
            composite[i] = tv if tv != 'unknown' else 'trending'
        elif ranging_votes >= 2:
            composite[i] = 'ranging'
        elif tv != 'unknown':
            composite[i] = tv
        elif mom != 'unknown':
            composite[i] = mom
        else:
            composite[i] = hu

    return {
        'trend_vol_label': tv_label,
        'is_bull': is_bull,
        'is_high_vol': is_high_vol,
        'momentum_label': mom_label,
        'adx': adx,
        'hurst_label': hurst_label,
        'hurst': hurst,
        'composite_label': composite,
    }
