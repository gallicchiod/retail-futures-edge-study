#!/usr/bin/env python3
"""LEGACY - NOT USED IN PRODUCTION. 
================================================================================
UNIFIED POLICY ENGINE V3.0 - LSTM-Driven Signal Generation
================================================================================

OVERVIEW:
---------
This is the CANONICAL and ONLY signal generation policy for the Gold Prediction
System. It replaces ALL legacy V1/V2 approaches with a clean LSTM-driven pipeline.

PIPELINE FLOW:
--------------
  4_lstm_predictions.csv → [sweep_signals] → [generate_signals] → 5_signals.csv
                                   ↓
                        sweep/leaderboard.csv
                        sweep/best_config.json
                                   ↓
                        6_backtest_results.json

KEY DISCOVERY (2026-01-09):
---------------------------
LSTM predictions have NEGATIVE edge when used directly:
  - lstm_dir_prob_1 > 0.4 → 62.9% NEGATIVE returns (opposite of expected!)
  - lstm_dir_prob_2 > 0.4 → 61.8% POSITIVE returns (opposite of expected!)

SOLUTION: Signals are INVERTED:
  - lstm_dir_prob_1 (originally "min/BUY") → Used for SELL signals
  - lstm_dir_prob_2 (originally "max/SELL") → Used for BUY signals

This inversion produces PF 2.28-2.76 with 400-500 trades.

SIGNAL GENERATION LOGIC:
------------------------
1. LSTM Probability Thresholds (primary driver):
   - BUY when lstm_dir_prob_2 > prob_threshold (INVERTED!)
   - SELL when lstm_dir_prob_1 > prob_threshold (INVERTED!)

2. Score Computation:
   score = lstm_dir_prob * w_lstm_dir_prob 
         + lstm_pivot_prob * w_lstm_pivot_prob
         + lstm_confidence_weight * w_lstm_confidence

3. Technical Penalties (optional):
   - RSI overbought/oversold → score *= rsi_penalty_mult
   - ADX below min_trend → score *= adx_penalty_mult

4. Event Gating:
   - min_gap_bars between signals to control density

BACKTEST LOGIC:
---------------
Uses historical winning parameters:
  - cooldown_bars: 3
  - min_hold_bars: 10  
  - time_stop_bars: 30-50 (KEY for PF!)
  - exit_on_opposite: True

SWEEP MODES:
------------
  quick:    12 configs  (~30 sec)  - prob=[0.15,0.20,0.25], ts=[30,50], gap=[1,2]
  extended: 75 configs  (~2 min)   - prob=[0.10-0.30], ts=[20-70], gap=[0-2]
  full:     192 configs (~5 min)   - fine-grained grid search

COST ACCOUNTING:
----------------
All metrics include realistic trading costs:
  - cost_per_trade_pct: 0.02% (commissions)
  - slippage_pct: 0.01% (market impact)
  - net_pnl = gross_pnl - (trades * total_cost)

OUTPUTS:
--------
  5_signals.csv columns:
    - timestamp: bar timestamp
    - signal: {-1=SELL, 0=HOLD, +1=BUY}
    - score: continuous [-1, +1]
    - raw_signal: pre-gating signal
    - raw_score: pre-penalty score
    - reason_flags: bitmask (0x01=LSTM_BUY, 0x02=LSTM_SELL, 0x04=RSI_PENALTY)
    - params_hash: 8-char config fingerprint
    - open, high, low, close, volume, atr: OHLCV for backtest

  6_backtest_results.json:
    - config: full configuration used
    - results: trades, wins, losses, pf, wr, gross_pnl, net_pnl, costs
    - diagnostics: signal counts, density

BEST RESULTS ACHIEVED:
----------------------
  Config: prob=0.15, time_stop=50, gap=2
  Trades: 505
  Win Rate: 57.4%
  Profit Factor: 2.28
  Gross PnL: 49.50%
  Net PnL: 34.35% (after 0.03% per trade costs)

Author: Gold Prediction System
Date: 2026-01-09
Version: 3.0 (LSTM-driven, cost-aware, production-frozen)
================================================================================
"""

import numpy as np
import pandas as pd
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
import hashlib
import json

from algorithm.execution.cost_model import build_cost_model_config, build_trade_cost_fields


@dataclass
class UnifiedPolicyConfig:
    """
    Configuration for the Unified Policy Engine V3.0.
    
    PARAMETER GROUPS:
    -----------------
    1. LSTM Thresholds: Control signal generation from LSTM probabilities
    2. Score Weights: Combine LSTM outputs into final score
    3. Technical Penalties: RSI/ADX based score adjustments
    4. Event Gating: Density control via min_gap_bars
    5. Backtest Parameters: Trade execution rules
    
    OPTIMAL VALUES (from sweep 2026-01-09):
    ---------------------------------------
    - lstm_prob_threshold: 0.15-0.20 (lower = more signals)
    - time_stop_bars: 30-50 (shorter = higher PF, fewer trades)
    - min_gap_bars: 1-2 (higher = fewer signals)
    
    HISTORICAL BASELINE (PF ~1.7, 600 trades):
    ------------------------------------------
    - cooldown_bars: 3
    - min_hold_bars: 10
    - exit_on_opposite: True
    - enforce_alternation: False
    """
    # === LSTM SIGNAL THRESHOLDS (primary driver) ===
    # Use probability thresholds to generate more signals than argmax-only
    # NOTE: Signals are INVERTED (prob_1 → SELL, prob_2 → BUY) based on empirical analysis
    lstm_prob_buy_threshold: float = 0.25   # Generate BUY when lstm_dir_prob_2 > this (inverted!)
    lstm_prob_sell_threshold: float = 0.25  # Generate SELL when lstm_dir_prob_1 > this (inverted!)

    # Optional additional gate (event-only): only allow signals on event bars whose
    # event score clears this threshold (typically `lstm_event_score`).
    lstm_pivot_gate_threshold: float = 0.30

    # === PRECISION-FIRST OPTIONAL GATES (schema-v3 unlock) ===
    # These are retrocompatible: defaults preserve current behavior.
    # Requires `pivot_quality_tier_pred` / `pivot_time_bucket_pred` columns in 4_lstm_predictions.csv.
    min_quality_tier: int = 0                 # 0 = disabled; 1..3 = require predicted tier >= this
    allowed_time_buckets: Optional[Tuple[int, ...]] = None  # None = disabled; else only allow these buckets

    # BUY/SELL asymmetry knobs (defaults keep behavior symmetric).
    # If set (non-None), overrides lstm_pivot_gate_threshold for that side.
    lstm_pivot_gate_threshold_buy: Optional[float] = None
    lstm_pivot_gate_threshold_sell: Optional[float] = None

    # Require a minimum decision margin between the two direction probabilities.
    # BUY margin:  p_next_max - p_next_min >= lstm_margin_buy_threshold
    # SELL margin: p_next_min - p_next_max >= lstm_margin_sell_threshold
    lstm_margin_buy_threshold: float = 0.0
    lstm_margin_sell_threshold: float = 0.0
    
    # === SCORE WEIGHTS ===
    w_lstm_dir_prob: float = 1.0       # Weight for lstm_dir_prob_1/2
    w_lstm_pivot_prob: float = 0.5     # Weight for lstm_pivot_prob
    w_lstm_confidence: float = 0.3     # Weight for lstm_confidence_weight
    
    # === FINAL SIGNAL THRESHOLDS ===
    buy_threshold: float = 0.35         # Score >= this → BUY candidate
    sell_threshold: float = 0.35        # Score <= -this → SELL candidate
    
    # === TECHNICAL PENALTIES/BOOSTS ===
    rsi_overbought: float = 70.0       # Penalize BUY if RSI > this
    rsi_oversold: float = 30.0         # Penalize SELL if RSI < this
    rsi_penalty_mult: float = 0.5      # Multiply score by this when RSI violated
    
    adx_min_trend: float = 20.0        # Below this, regime is choppy
    adx_penalty_mult: float = 0.7      # Multiply score by this when ADX too low
    
    # === EVENT GATING (density control) ===
    min_gap_bars: int = 2              # Minimum bars between signals
    min_gap_bars_buy: Optional[int] = None   # Override for BUY signals (None = use min_gap_bars)
    min_gap_bars_sell: Optional[int] = None  # Override for SELL signals (None = use min_gap_bars)

    # === HARD GATES (production safety) ===
    # These are non-negotiable run-stoppers.
    hard_require_both_sides: bool = True  # FAIL if BUY==0 or SELL==0
    hard_enforce_density: bool = True     # FAIL if density_pct exceeds hard_max_density_pct
    hard_max_density_pct: float = 6.0     # Density hard limit

    # === SWEEP SAFETY ===
    # If False (default), the sweep MUST find at least one config in the trade-range; otherwise FAIL.
    allow_trade_range_fallback: bool = False
    
    # === STRATEGY PARAMETERS (for backtest consistency) ===
    cooldown_bars: int = 3             # From historical winning config
    cooldown_bars_buy: Optional[int] = None   # Override for after BUY closes (None = use cooldown_bars)
    cooldown_bars_sell: Optional[int] = None  # Override for after SELL closes (None = use cooldown_bars)
    min_hold_bars: int = 10            # From historical winning config
    min_hold_bars_buy: Optional[int] = None   # Override for LONG positions (None = use min_hold_bars)
    min_hold_bars_sell: Optional[int] = None  # Override for SHORT positions (None = use min_hold_bars)
    time_stop_bars: int = 50           # Maximum bars to hold position
    time_stop_bars_buy: Optional[int] = None  # Override for LONG positions (None = use time_stop_bars)
    time_stop_bars_sell: Optional[int] = None # Override for SHORT positions (None = use time_stop_bars)
    exit_on_opposite: bool = True      # Exit when opposite signal
    # If True (current behavior), when an opposite exit happens we immediately reverse into the new signal.
    # If False, we exit to FLAT and wait for a future entry (often reduces churn/costs in choppy regimes).
    reverse_on_opposite: bool = True

    # Require N consecutive opposite signals before exiting (1 = immediate).
    exit_on_opposite_confirm_bars: int = 1
    # Optional: only allow opposite exit when abs(score) meets this threshold.
    # This filters weak/noisy flips. Requires `score` column in the backtest df.
    exit_on_opposite_min_abs_score: float = 0.0

    # === POSITION-AWARE EXIT THRESHOLDS (optional) ===
    # These allow closing an open position using *weaker* evidence than required for entry.
    # They are evaluated inside the backtest engine even if the policy did not emit an opposite signal.
    #
    # Requires 5_signals.csv to include LSTM prob columns (pipeline v3 writes cumulative 5_signals.csv).
    # - Exit LONG when lstm_dir_prob_1 (next_min) >= exit_prob_sell_threshold
    # - Exit SHORT when lstm_dir_prob_2 (next_max) >= exit_prob_buy_threshold
    # Optionally require pivot_prob >= exit_pivot_gate_threshold (if set).
    exit_prob_buy_threshold: Optional[float] = None
    exit_prob_sell_threshold: Optional[float] = None
    exit_pivot_gate_threshold: Optional[float] = None

    # Optional ATR-based risk management (disabled when None).
    # Uses `atr` column (same units as price) to compute dynamic thresholds.
    stop_loss_atr_mult: Optional[float] = None
    take_profit_atr_mult: Optional[float] = None
    trailing_stop_atr_mult: Optional[float] = None
    trailing_start_atr_mult: float = 0.0
    time_stop_skip_if_profitable: bool = False  # Skip TIME_STOP when position is in profit (extend to 2x)
    enforce_alternation: bool = False  # Don't force BUY→SELL→BUY
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'lstm_prob_buy_threshold': self.lstm_prob_buy_threshold,
            'lstm_prob_sell_threshold': self.lstm_prob_sell_threshold,
            'lstm_pivot_gate_threshold': self.lstm_pivot_gate_threshold,
            'min_quality_tier': int(self.min_quality_tier),
            'allowed_time_buckets': (list(self.allowed_time_buckets) if self.allowed_time_buckets is not None else None),
            'lstm_pivot_gate_threshold_buy': self.lstm_pivot_gate_threshold_buy,
            'lstm_pivot_gate_threshold_sell': self.lstm_pivot_gate_threshold_sell,
            'lstm_margin_buy_threshold': self.lstm_margin_buy_threshold,
            'lstm_margin_sell_threshold': self.lstm_margin_sell_threshold,
            'w_lstm_dir_prob': self.w_lstm_dir_prob,
            'w_lstm_pivot_prob': self.w_lstm_pivot_prob,
            'w_lstm_confidence': self.w_lstm_confidence,
            'buy_threshold': self.buy_threshold,
            'sell_threshold': self.sell_threshold,
            'rsi_overbought': self.rsi_overbought,
            'rsi_oversold': self.rsi_oversold,
            'rsi_penalty_mult': self.rsi_penalty_mult,
            'adx_min_trend': self.adx_min_trend,
            'adx_penalty_mult': self.adx_penalty_mult,
            'min_gap_bars': self.min_gap_bars,
            'min_gap_bars_buy': self.min_gap_bars_buy,
            'min_gap_bars_sell': self.min_gap_bars_sell,
            'hard_require_both_sides': self.hard_require_both_sides,
            'hard_enforce_density': self.hard_enforce_density,
            'hard_max_density_pct': self.hard_max_density_pct,
            'allow_trade_range_fallback': self.allow_trade_range_fallback,
            'cooldown_bars': self.cooldown_bars,
            'cooldown_bars_buy': self.cooldown_bars_buy,
            'cooldown_bars_sell': self.cooldown_bars_sell,
            'min_hold_bars': self.min_hold_bars,
            'min_hold_bars_buy': self.min_hold_bars_buy,
            'min_hold_bars_sell': self.min_hold_bars_sell,
            'time_stop_bars': self.time_stop_bars,
            'time_stop_bars_buy': self.time_stop_bars_buy,
            'time_stop_bars_sell': self.time_stop_bars_sell,
            'exit_on_opposite': self.exit_on_opposite,
            'reverse_on_opposite': self.reverse_on_opposite,
            'exit_on_opposite_confirm_bars': self.exit_on_opposite_confirm_bars,
            'exit_on_opposite_min_abs_score': self.exit_on_opposite_min_abs_score,
            'exit_prob_buy_threshold': self.exit_prob_buy_threshold,
            'exit_prob_sell_threshold': self.exit_prob_sell_threshold,
            'exit_pivot_gate_threshold': self.exit_pivot_gate_threshold,
            'stop_loss_atr_mult': self.stop_loss_atr_mult,
            'take_profit_atr_mult': self.take_profit_atr_mult,
            'trailing_stop_atr_mult': self.trailing_stop_atr_mult,
            'trailing_start_atr_mult': self.trailing_start_atr_mult,
            'time_stop_skip_if_profitable': self.time_stop_skip_if_profitable,
            'enforce_alternation': self.enforce_alternation,
        }
    
    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> 'UnifiedPolicyConfig':
        """Create from dictionary."""
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})
    
    def get_hash(self) -> str:
        """Get deterministic hash of config for reproducibility."""
        config_str = json.dumps(self.to_dict(), sort_keys=True)
        return hashlib.md5(config_str.encode()).hexdigest()[:8]


class UnifiedPolicy:
    """
    Unified Pre-GBM Policy Engine.
    
    Generates candidate signals using:
    1. LSTM outputs (primary driver)
    2. Technical indicators (penalties/boosts)
    3. Event gating (density control)
    
    Does NOT do final trade execution - that's for the backtest engine.
    """
    
    def __init__(self, config: Optional[UnifiedPolicyConfig] = None):
        """Initialize with configuration."""
        self.config = config or UnifiedPolicyConfig()
        
    @property
    def params(self) -> Dict[str, Any]:
        """Backward compatibility: return params dict."""
        return self.config.to_dict()
    
    def compute_scores_vectorized(self, df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
        """
        Compute scores for all rows using vectorized operations (fast).
        
        LSTM-driven scoring:
        - lstm_direction provides the sign (1→+1 BUY, 2→-1 SELL, 0→0 FLAT)
        - lstm_dir_prob_1/2 provides the magnitude for BUY/SELL
        - lstm_pivot_prob and lstm_confidence_weight boost the score
        - RSI/ADX apply penalties
        
        Returns:
            (scores, reason_flags) where:
            - scores: float array [-1, +1]
            - reason_flags: int array (bitmask)
        """
        cfg = self.config
        n = len(df)

        # Canonical invariant (DELEGA 1): signals may only be emitted on discrete event bars.
        # Require upstream EventExtractorV2 output.
        if 'is_event' in df.columns:
            is_event = pd.to_numeric(df['is_event'], errors='coerce').fillna(0).astype(bool).values
        elif 'lstm_is_event' in df.columns:
            is_event = pd.to_numeric(df['lstm_is_event'], errors='coerce').fillna(0).astype(bool).values
        else:
            raise ValueError(
                "Missing 'is_event'/'lstm_is_event'. UnifiedPolicy requires v2 event extraction upstream. "
                "Generate 4_lstm_predictions.csv via gold_train.py so it includes v2 event columns."
            )
        
        # === EXTRACT ARRAYS ===
        # LSTM direction probabilities:
        # - lstm_dir_prob_1: P(NEXT_MIN)
        # - lstm_dir_prob_2: P(NEXT_MAX)
        if 'lstm_dir_prob_1' in df.columns and 'lstm_dir_prob_2' in df.columns:
            p_next_min = df['lstm_dir_prob_1'].fillna(0).values.astype(float)
            p_next_max = df['lstm_dir_prob_2'].fillna(0).values.astype(float)
        else:
            p_next_min = np.zeros(n)
            p_next_max = np.zeros(n)
        
        if 'lstm_event_score' in df.columns:
            pivot_prob = df['lstm_event_score'].fillna(0).values.astype(float)
        elif 'lstm_pivot_prob' in df.columns:
            pivot_prob = df['lstm_pivot_prob'].fillna(0).values.astype(float)
        else:
            pivot_prob = np.zeros(n)
            
        if 'lstm_confidence_weight' in df.columns:
            confidence = df['lstm_confidence_weight'].fillna(0).values.astype(float)
        else:
            confidence = np.ones(n) * 0.5
        
        # Technical indicators (for penalties)
        rsi = df['rsi'].fillna(50).values.astype(float) if 'rsi' in df.columns else np.full(n, 50.0)
        adx = df['adx'].fillna(25).values.astype(float) if 'adx' in df.columns else np.full(n, 25.0)
        
        # === COMPUTE BASE SCORE ===
        # Empirical finding (2026-01-09): trade action works better when interpreted as:
        # - NEXT_MIN → SELL (downside ahead)
        # - NEXT_MAX → BUY  (upside ahead)
        # Side-specific pivot gating (falls back to global gate when unset)
        pivot_gate_buy_th = cfg.lstm_pivot_gate_threshold if cfg.lstm_pivot_gate_threshold_buy is None else float(cfg.lstm_pivot_gate_threshold_buy)
        pivot_gate_sell_th = cfg.lstm_pivot_gate_threshold if cfg.lstm_pivot_gate_threshold_sell is None else float(cfg.lstm_pivot_gate_threshold_sell)
        # Gate strictly by event bars first; optional additional score gate applies event-only.
        pivot_gate_buy = is_event & (pivot_prob >= float(pivot_gate_buy_th))
        pivot_gate_sell = is_event & (pivot_prob >= float(pivot_gate_sell_th))

        # Precision-first schema-v3 gates (retrocompatible when columns absent)
        quality_gate = np.ones(n, dtype=bool)
        time_gate = np.ones(n, dtype=bool)

        if int(getattr(cfg, 'min_quality_tier', 0) or 0) > 0 and 'pivot_quality_tier_pred' in df.columns:
            q = pd.to_numeric(df['pivot_quality_tier_pred'], errors='coerce').fillna(-1).values.astype(int)
            quality_gate = q >= int(cfg.min_quality_tier)

        allowed_tb = getattr(cfg, 'allowed_time_buckets', None)
        if allowed_tb is not None and 'pivot_time_bucket_pred' in df.columns:
            try:
                allowed_tb_tuple = tuple(int(x) for x in allowed_tb)
            except Exception:
                allowed_tb_tuple = tuple()
            if len(allowed_tb_tuple) > 0:
                tb = pd.to_numeric(df['pivot_time_bucket_pred'], errors='coerce').fillna(-1).values.astype(int)
                time_gate = np.isin(tb, np.asarray(allowed_tb_tuple, dtype=int))

        extra_gate = quality_gate & time_gate

        # Decision margins (delta between buy vs sell probs)
        buy_margin = p_next_max - p_next_min
        sell_margin = p_next_min - p_next_max

        is_buy_candidate = (
            extra_gate &
            pivot_gate_buy &
            (p_next_max > cfg.lstm_prob_buy_threshold) &
            (buy_margin >= float(cfg.lstm_margin_buy_threshold))
        )
        is_sell_candidate = (
            extra_gate &
            pivot_gate_sell &
            (p_next_min > cfg.lstm_prob_sell_threshold) &
            (sell_margin >= float(cfg.lstm_margin_sell_threshold))
        )
        
        # When both are above threshold, use the stronger one
        both_above = is_buy_candidate & is_sell_candidate
        # Keep the stronger side when both exceed threshold
        is_buy_candidate = is_buy_candidate & ~(both_above & (p_next_min > p_next_max))
        is_sell_candidate = is_sell_candidate & ~(both_above & (p_next_max >= p_next_min))
        
        # Initialize scores
        score = np.zeros(n, dtype=float)
        reason_flags = np.zeros(n, dtype=np.int32)
        
        # BUY score: positive, scaled by P(NEXT_MAX)
        buy_mask = is_buy_candidate
        score[buy_mask] = (
            p_next_max[buy_mask] * cfg.w_lstm_dir_prob +
            pivot_prob[buy_mask] * cfg.w_lstm_pivot_prob +
            confidence[buy_mask] * cfg.w_lstm_confidence
        )
        reason_flags[buy_mask] |= 0x01  # LSTM_BUY flag
        
        # SELL score: negative, scaled by P(NEXT_MIN)
        sell_mask = is_sell_candidate
        score[sell_mask] = -(
            p_next_min[sell_mask] * cfg.w_lstm_dir_prob +
            pivot_prob[sell_mask] * cfg.w_lstm_pivot_prob +
            confidence[sell_mask] * cfg.w_lstm_confidence
        )
        reason_flags[sell_mask] |= 0x02  # LSTM_SELL flag
        
        # === APPLY TECHNICAL PENALTIES ===
        
        # RSI penalty for BUY when overbought
        rsi_buy_penalty = (score > 0) & (rsi > cfg.rsi_overbought)
        score[rsi_buy_penalty] *= cfg.rsi_penalty_mult
        reason_flags[rsi_buy_penalty] |= 0x04  # RSI_PENALTY flag
        
        # RSI penalty for SELL when oversold
        rsi_sell_penalty = (score < 0) & (rsi < cfg.rsi_oversold)
        score[rsi_sell_penalty] *= cfg.rsi_penalty_mult
        reason_flags[rsi_sell_penalty] |= 0x04
        
        # ADX penalty for choppy markets
        adx_penalty = adx < cfg.adx_min_trend
        score[adx_penalty] *= cfg.adx_penalty_mult
        reason_flags[adx_penalty] |= 0x02  # ADX_PENALTY flag
        
        # Clip to [-1, +1]
        score = np.clip(score, -1.0, 1.0)
        
        return score, reason_flags
    
    def apply_event_gating(self, raw_signals: np.ndarray) -> np.ndarray:
        """
        Apply min_gap_bars event gating to reduce signal density.
        
        This ensures signals don't cluster too closely.
        """
        min_gap = self.config.min_gap_bars
        n = len(raw_signals)
        
        if min_gap <= 0:
            return raw_signals.copy()
        
        gated = np.zeros(n, dtype=np.int8)
        # Interpret min_gap_bars as the minimum *index distance* between signals.
        # Example: min_gap_bars=10 allows signals at i=0 and i=10.
        last_signal_idx = -min_gap
        
        for i in range(n):
            if raw_signals[i] != 0:
                if i - last_signal_idx > min_gap:
                    gated[i] = raw_signals[i]
                    last_signal_idx = i
        
        return gated
    
    def generate_signals(self, df: pd.DataFrame, verbose: bool = True) -> pd.DataFrame:
        """
        Generate candidate signals from 4_lstm_predictions.csv.
        
        Args:
            df: DataFrame with LSTM predictions and technical indicators
        
        Returns:
            DataFrame with signal columns for 5_signals.csv:
            - timestamp
            - signal: final gated signal {-1, 0, +1}
            - score: continuous score [-1, +1]
            - raw_signal: signal before gating
            - raw_score: score before clipping
            - reason_flags: bitmask for diagnostics
            - params_hash: config fingerprint
        """
        df = df.copy()
        cfg = self.config
        
        if verbose:
            print(f"[UnifiedPolicy] Computing scores for {len(df):,} bars...")
        
        # Compute vectorized scores
        scores, reason_flags = self.compute_scores_vectorized(df)
        
        # Convert scores to raw signals
        raw_signals = np.zeros(len(df), dtype=np.int8)
        raw_signals[scores >= cfg.buy_threshold] = 1
        raw_signals[scores <= -cfg.sell_threshold] = -1

        # HARD invariant: raw signals only on event bars
        if 'is_event' in df.columns:
            event_mask = pd.to_numeric(df['is_event'], errors='coerce').fillna(0).astype(bool).values
        elif 'lstm_is_event' in df.columns:
            event_mask = pd.to_numeric(df['lstm_is_event'], errors='coerce').fillna(0).astype(bool).values
        else:
            event_mask = None
        if event_mask is not None and np.any((raw_signals != 0) & (~event_mask)):
            raise AssertionError("Invariant violated: raw_signal emitted on non-event bar")
        
        # Apply event gating
        if verbose:
            print(f"[UnifiedPolicy] Applying event gating (min_gap={cfg.min_gap_bars})...")
        gated_signals = self.apply_event_gating(raw_signals)

        if event_mask is not None and np.any((gated_signals != 0) & (~event_mask)):
            raise AssertionError("Invariant violated: signal emitted on non-event bar")
        
        # Count signals
        n_raw = np.sum(raw_signals != 0)
        n_gated = np.sum(gated_signals != 0)
        n_filtered = n_raw - n_gated
        
        if verbose:
            print(f"[UnifiedPolicy] Raw signals: {n_raw:,} ({100*n_raw/len(df):.2f}%)")
            print(f"[UnifiedPolicy] After gating: {n_gated:,} ({100*n_gated/len(df):.2f}%)")
            print(f"[UnifiedPolicy] Filtered by gap: {n_filtered:,}")
        
        # Build output DataFrame
        result = pd.DataFrame({
            'timestamp': df['timestamp'].values if 'timestamp' in df.columns else df.index,
            'signal': gated_signals,
            'score': scores,
            'raw_signal': raw_signals,
            'raw_score': scores.copy(),   # Preserve pre-gating score values
            'reason_flags': reason_flags,
            'params_hash': cfg.get_hash(),
        })
        
        # Add OHLCV for backtest compatibility
        for col in ['open', 'high', 'low', 'close', 'volume', 'atr']:
            if col in df.columns:
                result[col] = df[col].values
        
        return result
    
    def generate_and_save(
        self, 
        input_path: str, 
        output_path: str,
        verbose: bool = True,
        save_diagnostics_json: bool = True,
    ) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        """
        Complete pipeline: load → generate → validate → save → diagnostics.
        
        V3.0 CANONICAL IMPLEMENTATION - Single source of truth for signal generation.
        
        Args:
            input_path: Path to 4_lstm_predictions.csv
            output_path: Path to save 5_signals.csv
            verbose: Print diagnostics
            save_diagnostics_json: Save structured JSON diagnostics (for live/backtest comparison)
        
        Returns:
            (result_df, diagnostics_dict)
        
        Raises:
            RuntimeError: If signal validation fails (controlled abort)
        """
        import os
        
        # Load input
        if verbose:
            print(f"\n{'='*60}")
            print("UNIFIED POLICY V3.0 - LSTM-Driven Signal Generation")
            print(f"{'='*60}")
            print(f"Input: {input_path}")
            print(f"Output: {output_path}")
            print(f"Config hash: {self.config.get_hash()}")
        
        # low_memory=False avoids pandas mixed-dtype warnings and keeps parsing stable.
        df = pd.read_csv(input_path, low_memory=False)
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
        
        if verbose:
            print(f"\nLoaded {len(df):,} bars")
        
        # Generate signals
        result = self.generate_signals(df, verbose=verbose)
        
        # === VALIDATION BEFORE SAVE (Task 3.1) ===
        # Sanity check: BUY > 0, SELL > 0, total in range
        from algorithm.policy.position_manager import validate_signals_before_save, generate_diagnostic_json
        
        sig = result['signal'].astype(int).values
        n_buy_bars = int((sig == 1).sum())
        n_sell_bars = int((sig == -1).sum())
        
        passed, msg, _ = validate_signals_before_save(
            result,
            min_buy=1,
            min_sell=1,
            min_total=0,  # Allow low counts, hard gates will catch issues
            max_total=999999,  # No upper limit here
        )
        
        if not passed:
            if verbose:
                print(f"\n{msg}")
            raise RuntimeError(msg)
        
        if verbose:
            print(f"\n✅ Signal validation passed: BUY={n_buy_bars}, SELL={n_sell_bars}")
        
        # Save
        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
        result.to_csv(output_path, index=False)
        
        if verbose:
            print(f"\nSaved to {output_path}")
        
        # Compute diagnostics
        # NOTE: Raw per-bar signals can be extremely dense even when executed trades are
        # sparse (signals may keep firing while already in a position, cooldown, etc.).
        # For hard gates we therefore measure *trade density* under the same entry/exit
        # rules used by the backtest.
        sig = result['signal'].astype(int).values

        n_buy_bars = int((sig == 1).sum())
        n_sell_bars = int((sig == -1).sum())
        n_total_bars = int(n_buy_bars + n_sell_bars)
        density_bars = float(n_total_bars) / float(len(sig)) * 100.0 if len(sig) > 0 else 0.0

        trade_metrics = run_backtest_with_costs(
            result,
            signal_col='signal',
            config=self.config,
            cost_per_trade_pct=0.0,
            slippage_pct=0.0,
        )
        total_trades = int(trade_metrics.get('trades', 0) or 0)
        long_trades = int(trade_metrics.get('long_trades', 0) or 0)
        short_trades = int(trade_metrics.get('short_trades', 0) or 0)
        trade_density = float(total_trades) / float(len(sig)) * 100.0 if len(sig) > 0 else 0.0
        
        diagnostics = {
            'total_bars': len(result),
            # Back-compat keys refer to EXECUTED trade density (not raw per-bar signals)
            'total_signals': total_trades,
            'buy_signals': long_trades,
            'sell_signals': short_trades,
            'density_pct': trade_density,

            # Additional diagnostics for per-bar state density
            'total_signal_bars': n_total_bars,
            'buy_signal_bars': n_buy_bars,
            'sell_signal_bars': n_sell_bars,
            'density_bars_pct': density_bars,

            # Also return the backtest metrics used to compute trade density
            'trade_metrics': trade_metrics,
            'params_hash': self.config.get_hash(),
            'config': self.config.to_dict(),
        }
        
        if verbose:
            print(f"\n📊 DIAGNOSTICS:")
            print(f"   Total bars: {len(result):,}")
            print(f"   Trades: {total_trades:,} ({trade_density:.2f}%)")
            print(f"   LONG: {long_trades:,}, SHORT: {short_trades:,}")
            print(f"   Signal-state bars: {n_total_bars:,} ({density_bars:.2f}%)")
            
            # Density check
            if trade_density < 0.5:
                print(f"   [WARN] Trade density {trade_density:.2f}% below target 0.5-5%")
            elif trade_density > 5:
                print(f"   [WARN] Trade density {trade_density:.2f}% above target 0.5-5%")
            else:
                print(f"   [OK] Trade density in target range 0.5-5%")

        # === HARD GATES (stop run before backtest) ===
        try:
            from algorithm.policy.hard_gates import (
                SignalGateConfig,
                enforce_signal_gates,
            )

            enforce_signal_gates(
                total_bars=int(len(result)),
                buy_signals=int(long_trades),
                sell_signals=int(short_trades),
                density_pct=float(trade_density),
                cfg=SignalGateConfig(
                    require_both_sides=bool(self.config.hard_require_both_sides),
                    enforce_density=bool(self.config.hard_enforce_density),
                    hard_max_density_pct=float(self.config.hard_max_density_pct),
                ),
            )
        except Exception as gate_err:
            # Re-raise as RuntimeError to ensure pipeline exits non-zero
            raise RuntimeError(str(gate_err))
        
        # === STRUCTURED JSON DIAGNOSTICS (Task 3.2) ===
        if save_diagnostics_json:
            diag_json_path = output_path.replace('.csv', '_diagnostics.json')
            structured_diag = {
                "signals_total": int(n_total_bars),
                "buy": int(n_buy_bars),
                "sell": int(n_sell_bars),
                "density_pct": round(density_bars, 2),
                "trades": int(total_trades),
                "long_trades": int(long_trades),
                "short_trades": int(short_trades),
                "long_pf": round(float(trade_metrics.get('long_pf', 0) or 0), 2),
                "short_pf": round(float(trade_metrics.get('short_pf', 0) or 0), 2),
                "total_pf": round(float(trade_metrics.get('pf', 0) or 0), 2),
                "net_pf": round(float(trade_metrics.get('net_pf', 0) or 0), 2),
                "win_rate": round(float(trade_metrics.get('wr', 0) or 0), 1),
                "total_pnl": round(float(trade_metrics.get('total_pnl', 0) or 0), 2),
                "config_hash": self.config.get_hash(),
                "version": "V3.0",
            }
            try:
                with open(diag_json_path, 'w') as f:
                    json.dump(structured_diag, f, indent=2)
                if verbose:
                    print(f"\n📋 STRUCTURED DIAGNOSTICS saved to: {diag_json_path}")
                    print(json.dumps(structured_diag, indent=2))
            except Exception as e:
                if verbose:
                    print(f"⚠️  Could not save diagnostics JSON: {e}")
        
        return result, diagnostics


def run_quick_backtest(
    df: pd.DataFrame, 
    signal_col: str = 'signal',
    config: Optional[UnifiedPolicyConfig] = None,
    market_hours: Optional[object] = None,
) -> Dict[str, Any]:
    """
    [OFFLINE_ONLY] Quick backtest using same-bar close entry (NOT production-causal).

    .. deprecated::
        This function uses ``entry_price = close[i]`` (same-bar close entry), which
        is NOT live-replicable and is therefore classified as OFFLINE_ONLY.

        In production_causal mode this function must NEVER be called.
        Use ``scripts/run_production_causal_pipeline.py`` for live-grade validation,
        which enforces t+1 open entry.

        Status: OFFLINE_ONLY — permitted for IS sweep/research only.
        Do NOT use for production validation or OOS performance reporting.
    """
    import warnings as _warnings
    import os as _os
    _runtime_mode = _os.environ.get("PRODUCTION_CAUSAL_MODE", "").strip().lower()
    if _runtime_mode == "1" or _runtime_mode == "true":
        raise RuntimeError(
            "[LEGACY_BLOCKED] run_quick_backtest() is OFFLINE_ONLY and must not be "
            "called in production_causal mode. "
            "Use scripts/run_production_causal_pipeline.py instead."
        )
    _warnings.warn(
        "[OFFLINE_ONLY] run_quick_backtest() uses same-bar close entry which is not "
        "live-replicable. For production-grade validation use "
        "scripts/run_production_causal_pipeline.py (t+1 open entry).",
        DeprecationWarning,
        stacklevel=2,
    )
    cfg = config or UnifiedPolicyConfig()

    # Optional market-hours gating (best-effort; no-op if timestamp missing).
    mh = None
    try:
        from algorithm.utils.market_hours import MarketHoursConfig

        if isinstance(market_hours, MarketHoursConfig):
            mh = market_hours
        elif isinstance(market_hours, dict):
            mh = MarketHoursConfig.from_dict(market_hours)
    except Exception:
        mh = None
    
    # Extract arrays
    close = df['close'].values.astype(float)
    signals = df[signal_col].values.astype(int)
    scores = df['score'].values.astype(float) if 'score' in df.columns else None
    atr = df['atr'].values.astype(float) if 'atr' in df.columns else None
    p_next_min = df['lstm_dir_prob_1'].values.astype(float) if 'lstm_dir_prob_1' in df.columns else None
    p_next_max = df['lstm_dir_prob_2'].values.astype(float) if 'lstm_dir_prob_2' in df.columns else None
    pivot_prob = df['lstm_pivot_prob'].values.astype(float) if 'lstm_pivot_prob' in df.columns else None
    ts_arr = None
    if mh is not None and bool(getattr(mh, 'enabled', False)) and (not bool(getattr(mh, 'allow_night', True))) and ('timestamp' in df.columns):
        try:
            ts_arr = pd.to_datetime(df['timestamp'], utc=True, errors='coerce').to_numpy()
        except Exception:
            ts_arr = None
    n = len(df)
    
    def _compute_metrics_from_trades(trades_df: pd.DataFrame, pnl_col: str = 'pnl_pct') -> Dict[str, Any]:
        if trades_df is None or len(trades_df) == 0:
            return {
                'trades': 0,
                'wins': 0,
                'losses': 0,
                'pf': 0.0,
                'wr': 0.0,
                'total_pnl': 0.0,
                'avg_win': 0.0,
                'avg_loss': 0.0,
                'avg_bars_held': 0.0,
                'median_bars_held': 0.0,
                'p95_bars_held': 0.0,
                'max_bars_held': 0,
            }

        wins = trades_df[trades_df[pnl_col] > 0]
        losses = trades_df[trades_df[pnl_col] < 0]

        gross_win = float(wins[pnl_col].sum()) if len(wins) > 0 else 0.0
        gross_loss = float(abs(losses[pnl_col].sum())) if len(losses) > 0 else 0.0

        pf = gross_win / gross_loss if gross_loss > 0 else float('inf')
        wr = len(wins) / len(trades_df) * 100

        return {
            'trades': int(len(trades_df)),
            'wins': int(len(wins)),
            'losses': int(len(losses)),
            'pf': round(pf, 2),
            'wr': round(wr, 1),
            'total_pnl': round(float(trades_df[pnl_col].sum()), 2),
            'avg_win': round(gross_win / len(wins), 2) if len(wins) > 0 else 0.0,
            'avg_loss': round(gross_loss / len(losses), 2) if len(losses) > 0 else 0.0,
            'avg_bars_held': round(float(trades_df['bars_held'].mean()), 1),
            'median_bars_held': round(float(trades_df['bars_held'].median()), 1),
            'p95_bars_held': round(float(trades_df['bars_held'].quantile(0.95)), 1),
            'max_bars_held': int(trades_df['bars_held'].max()),
        }

    # Simulation state
    position = 0  # -1, 0, +1
    entry_bar = -1
    entry_price = 0.0
    best_pnl_points = 0.0
    opp_count = 0
    trades = []
    last_exit_bar = -10**12
    last_trade_direction = 0
    
    min_hold = int(cfg.min_hold_bars)
    time_stop = int(cfg.time_stop_bars)
    cooldown = int(cfg.cooldown_bars)
    ts_skip = bool(getattr(cfg, 'time_stop_skip_if_profitable', False))
    
    for i in range(n):
        sig = signals[i]

        # Market-hours gating
        if ts_arr is not None:
            try:
                bar_dt = pd.Timestamp(ts_arr[i]).to_pydatetime() if ts_arr[i] is not None else None
            except Exception:
                bar_dt = None
            try:
                if bar_dt is not None and (not bool(mh.is_open(bar_dt))) and bool(getattr(mh, 'block_entries_when_closed', True)):
                    if position == 0:
                        sig = 0
                    else:
                        sig = 0
                        # Hold through closed market; do not exit while closed.
                        continue
            except Exception:
                pass
        
        if position == 0:
            # FLAT: Look for entry
            if sig != 0:
                # Cooldown after the last exit
                if i - last_exit_bar < cooldown:
                    continue
                # Optional alternation (prevents repeating same direction)
                if cfg.enforce_alternation and last_trade_direction == sig:
                    continue

                position = int(sig)
                entry_bar = i
                entry_price = close[i]
                best_pnl_points = 0.0
                opp_count = 0
        else:
            # IN POSITION
            bars_held = i - entry_bar
            
            # Check exit conditions
            should_exit = False
            reverse_after_exit = False

            # Pre-close: optionally flatten profitable positions near session close.
            if ts_arr is not None:
                try:
                    bar_dt = pd.Timestamp(ts_arr[i]).to_pydatetime() if ts_arr[i] is not None else None
                except Exception:
                    bar_dt = None
                try:
                    if bar_dt is not None and bool(mh.in_preclose_window(bar_dt)) and entry_price > 0:
                        pnl_points = (close[i] - entry_price) * float(position)
                        profit_ok = True
                        if bool(getattr(mh, 'preclose_exit_profit_only', True)):
                            profit_ok = pnl_points > 0
                        if profit_ok:
                            should_exit = True
                            reverse_after_exit = False
                            sig = 0
                except Exception:
                    pass
            
            # Time stop (maximum hold) — skip if profitable (extend to 2x)
            if bars_held >= time_stop:
                if ts_skip and entry_price > 0 and (close[i] - entry_price) * float(position) > 0:
                    if bars_held >= time_stop * 2:
                        should_exit = True
                else:
                    should_exit = True

            # ATR-based risk management (optional)
            if (not should_exit) and atr is not None and np.isfinite(atr[i]) and float(atr[i]) > 0 and entry_price > 0:
                pnl_points = (close[i] - entry_price) * float(position)
                best_pnl_points = max(best_pnl_points, pnl_points)

                if cfg.stop_loss_atr_mult is not None:
                    sl_points = -float(cfg.stop_loss_atr_mult) * float(atr[i])
                    if pnl_points <= sl_points:
                        should_exit = True

                if (not should_exit) and cfg.take_profit_atr_mult is not None:
                    tp_points = float(cfg.take_profit_atr_mult) * float(atr[i])
                    if pnl_points >= tp_points:
                        should_exit = True

                if (not should_exit) and cfg.trailing_stop_atr_mult is not None:
                    start_points = float(cfg.trailing_start_atr_mult) * float(atr[i])
                    trail_dist = float(cfg.trailing_stop_atr_mult) * float(atr[i])
                    if best_pnl_points >= start_points and (best_pnl_points - pnl_points) >= trail_dist:
                        should_exit = True

            # Optional position-aware exits based on weaker LSTM evidence than entry.
            # These do NOT require an opposite discrete signal.
            if (not should_exit) and bars_held >= min_hold:
                if position == 1 and cfg.exit_prob_sell_threshold is not None and p_next_min is not None:
                    if float(p_next_min[i]) >= float(cfg.exit_prob_sell_threshold):
                        if cfg.exit_pivot_gate_threshold is None or pivot_prob is None or float(pivot_prob[i]) >= float(cfg.exit_pivot_gate_threshold):
                            should_exit = True
                elif position == -1 and cfg.exit_prob_buy_threshold is not None and p_next_max is not None:
                    if float(p_next_max[i]) >= float(cfg.exit_prob_buy_threshold):
                        if cfg.exit_pivot_gate_threshold is None or pivot_prob is None or float(pivot_prob[i]) >= float(cfg.exit_pivot_gate_threshold):
                            should_exit = True

            # Exit on opposite signal (after min_hold)
            if (not should_exit) and cfg.exit_on_opposite and bars_held >= min_hold:
                if sig == -position:
                    opp_count += 1
                else:
                    opp_count = 0

                confirm_bars = int(max(1, cfg.exit_on_opposite_confirm_bars))
                score_ok = True
                if scores is not None and float(cfg.exit_on_opposite_min_abs_score) > 0:
                    score_ok = abs(float(scores[i])) >= float(cfg.exit_on_opposite_min_abs_score)

                if opp_count >= confirm_bars and score_ok:
                    should_exit = True
                    reverse_after_exit = bool(cfg.reverse_on_opposite)
            
            if should_exit:
                exit_price = close[i]
                
                if position == 1:  # LONG
                    pnl_pct = (exit_price - entry_price) / entry_price * 100
                else:  # SHORT
                    pnl_pct = (entry_price - exit_price) / entry_price * 100
                
                trades.append({
                    'entry_bar': entry_bar,
                    'exit_bar': i,
                    'position': position,
                    'entry_price': entry_price,
                    'exit_price': exit_price,
                    'pnl_pct': pnl_pct,
                    'bars_held': bars_held,
                })

                last_exit_bar = i
                last_trade_direction = position

                if reverse_after_exit and sig != 0:
                    # Flip direction on same bar (no cooldown).
                    position = int(sig)
                    entry_bar = i
                    entry_price = close[i]
                    best_pnl_points = 0.0
                    opp_count = 0
                else:
                    # Reset
                    position = 0
                    entry_bar = -1
                    entry_price = 0.0
                    best_pnl_points = 0.0
                    opp_count = 0
    
    # Close any open position at end
    if position != 0:
        exit_price = close[-1]
        bars_held = n - 1 - entry_bar
        if position == 1:
            pnl_pct = (exit_price - entry_price) / entry_price * 100
        else:
            pnl_pct = (entry_price - exit_price) / entry_price * 100
        
        trades.append({
            'entry_bar': entry_bar,
            'exit_bar': n - 1,
            'position': position,
            'entry_price': entry_price,
            'exit_price': exit_price,
            'pnl_pct': pnl_pct,
            'bars_held': bars_held,
        })

        last_exit_bar = n - 1
        last_trade_direction = position
    
    trades_df = pd.DataFrame(trades)
    return _compute_metrics_from_trades(trades_df, pnl_col='pnl_pct')


# =============================================================================
# SWEEP ENGINE V3.0 - Cost-aware parameter optimization
# =============================================================================

def run_backtest_with_costs(
    df: pd.DataFrame, 
    signal_col: str = 'signal',
    config: Optional[UnifiedPolicyConfig] = None,
    cost_per_trade_pct: float = 0.0164,  # Plus500-like spread (round-trip, in %)
    slippage_pct: float = 0.01,         # Slippage (round-trip, in %)
    market_hours: Optional[object] = None,
    risk_manager_config: Optional[Dict[str, Any]] = None,
    return_trade_events: bool = False,
) -> Dict[str, Any]:
    """
    Backtest with realistic trading costs and separate long/short metrics.
    
    Optionally applies RiskManager controls (kill-switch, daily limits,
    directional filter) to align backtest behavior with live trading.
    
    Args:
        df: DataFrame with signals and close prices
        signal_col: Column name for signals
        config: Policy configuration
        cost_per_trade_pct: Fixed cost per trade (percentage)
        slippage_pct: Slippage per trade (percentage)
        risk_manager_config: Optional dict for RiskManagerConfig.  When provided,
            the backtest applies the same risk gates used in live trading
            (kill-switch, max daily trades, max daily loss, directional filter).
        return_trade_events: If True, include 'trade_events' list in results.
            Each event is a dict with entry/exit bar indices, prices, PnL, side,
            and exit_reason.  Used by the simulator to replay the same trades
            without duplicating execution logic.
    
    Returns:
        dict with metrics including:
        - Aggregate: trades, pf, wr, total_pnl, net_pnl, net_pf
        - Long: long_trades, long_wins, long_pf, long_pnl
        - Short: short_trades, short_wins, short_pf, short_pnl
        - risk_blocked_entries: number of entries blocked by risk manager (when enabled)
        - trade_events: list of trade dicts (only when return_trade_events=True)
    """
    cfg = config or UnifiedPolicyConfig()

    # Run base backtest (gross)
    results = run_quick_backtest(df, signal_col, cfg, market_hours=market_hours)

    # Optional market-hours gating (best-effort; no-op if timestamp missing).
    mh = None
    try:
        from algorithm.utils.market_hours import MarketHoursConfig

        if isinstance(market_hours, MarketHoursConfig):
            mh = market_hours
        elif isinstance(market_hours, dict):
            mh = MarketHoursConfig.from_dict(market_hours)
    except Exception:
        mh = None

    # IMPORTANT: `run_quick_backtest` provides a fast gross estimate.
    # We will later re-simulate trades to compute cost-adjusted metrics (and
    # optional risk-manager parity). Keep the gross trade count only for
    # reference; overwrite `results['trades']` after the net simulation.
    num_trades_gross = int(results.get('trades', 0) or 0)
    cost_cfg = build_cost_model_config(
        cost_per_trade_pct=float(cost_per_trade_pct),
        slippage_pct=float(slippage_pct),
    )
    cost_per_trade = float(cost_cfg.total_round_trip_pct)
    total_cost_gross = num_trades_gross * cost_per_trade

    results['gross_pnl'] = results.get('total_pnl', 0.0)
    results['gross_trades'] = int(num_trades_gross)
    results['total_cost'] = round(total_cost_gross, 4)
    results['net_pnl'] = round(results.get('total_pnl', 0.0) - total_cost_gross, 4)

    # Recompute PF on a per-trade net basis (more reliable than aggregate approximation)
    if num_trades_gross <= 0:
        results['net_pf'] = 0.0
        results['net_wr'] = 0.0
        # Initialize empty long/short metrics
        results.update(_empty_long_short_metrics())
        return results

    # Re-simulate trades once to compute cost-adjusted PF deterministically
    # (keeps ranking stable even when avg_win/avg_loss distributions shift).
    # Also track separate long/short metrics.
    close = df['close'].values.astype(float)
    signals = df[signal_col].values.astype(int)
    scores = df['score'].values.astype(float) if 'score' in df.columns else None
    atr = df['atr'].values.astype(float) if 'atr' in df.columns else None

    # Optional per-row execution overrides. If present, the backtest snapshots them at entry
    # (per-trade) to support regime-aware execution without changing labeling/LSTM.
    sl_mult_arr = df['stop_loss_atr_mult'].values.astype(float) if 'stop_loss_atr_mult' in df.columns else None
    tp_mult_arr = df['take_profit_atr_mult'].values.astype(float) if 'take_profit_atr_mult' in df.columns else None
    trail_mult_arr = df['trailing_stop_atr_mult'].values.astype(float) if 'trailing_stop_atr_mult' in df.columns else None
    trail_start_arr = df['trailing_start_atr_mult'].values.astype(float) if 'trailing_start_atr_mult' in df.columns else None
    p_next_min = df['lstm_dir_prob_1'].values.astype(float) if 'lstm_dir_prob_1' in df.columns else None
    p_next_max = df['lstm_dir_prob_2'].values.astype(float) if 'lstm_dir_prob_2' in df.columns else None
    pivot_prob = df['lstm_pivot_prob'].values.astype(float) if 'lstm_pivot_prob' in df.columns else None
    n = len(df)
    ts_arr = None
    if mh is not None and bool(getattr(mh, 'enabled', False)) and (not bool(getattr(mh, 'allow_night', True))) and ('timestamp' in df.columns):
        try:
            ts_arr = pd.to_datetime(df['timestamp'], utc=True, errors='coerce').to_numpy()
        except Exception:
            ts_arr = None

    position = 0
    entry_bar = -1
    entry_price = 0.0
    entry_sl_mult = None
    entry_tp_mult = None
    entry_trail_mult = None
    entry_trail_start_mult = None
    best_pnl_points = 0.0
    opp_count = 0
    trades_net = []
    long_trades_net = []
    short_trades_net = []
    last_exit_bar = -10**12
    last_trade_direction = 0
    risk_blocked_entries = 0
    trade_events_list = [] if return_trade_events else None
    bars_held_list: list[int] = []

    # Timestamp array for trade events (best-effort)
    te_ts_arr = None
    if return_trade_events and 'timestamp' in df.columns:
        try:
            te_ts_arr = pd.to_datetime(df['timestamp'], utc=True, errors='coerce')
        except Exception:
            te_ts_arr = None

    # Risk manager for backtest parity with live trading (optional)
    risk_mgr = None
    if isinstance(risk_manager_config, dict) and risk_manager_config:
        try:
            from algorithm.policy.risk_manager import RiskManager, RiskManagerConfig as _RMCfg
            risk_mgr = RiskManager(_RMCfg.from_dict(risk_manager_config))
        except Exception:
            risk_mgr = None

    # Timestamps for risk manager daily tracking (best-effort)
    rm_ts_arr = None
    if risk_mgr is not None and 'timestamp' in df.columns:
        try:
            rm_ts_arr = pd.to_datetime(df['timestamp'], utc=True, errors='coerce')
        except Exception:
            rm_ts_arr = None
    rm_last_day = None

    # Use side-specific parameters if available
    min_hold = int(cfg.min_hold_bars)
    min_hold_buy = int(cfg.min_hold_bars_buy if cfg.min_hold_bars_buy is not None else min_hold)
    min_hold_sell = int(cfg.min_hold_bars_sell if cfg.min_hold_bars_sell is not None else min_hold)
    
    time_stop = int(cfg.time_stop_bars)
    time_stop_buy = int(cfg.time_stop_bars_buy if cfg.time_stop_bars_buy is not None else time_stop)
    time_stop_sell = int(cfg.time_stop_bars_sell if cfg.time_stop_bars_sell is not None else time_stop)
    
    cooldown = int(cfg.cooldown_bars)
    cooldown_buy = int(cfg.cooldown_bars_buy if cfg.cooldown_bars_buy is not None else cooldown)
    cooldown_sell = int(cfg.cooldown_bars_sell if cfg.cooldown_bars_sell is not None else cooldown)
    ts_skip_full = bool(getattr(cfg, 'time_stop_skip_if_profitable', False))

    for i in range(n):
        sig = signals[i]

        # Market-hours gating
        if ts_arr is not None:
            try:
                bar_dt = pd.Timestamp(ts_arr[i]).to_pydatetime() if ts_arr[i] is not None else None
            except Exception:
                bar_dt = None
            try:
                if bar_dt is not None and (not bool(mh.is_open(bar_dt))) and bool(getattr(mh, 'block_entries_when_closed', True)):
                    if position == 0:
                        sig = 0
                    else:
                        sig = 0
                        # Hold through closed market; do not exit while closed.
                        continue
            except Exception:
                pass

        if position == 0:
            if sig != 0:
                # Use appropriate cooldown based on last trade direction
                effective_cooldown = cooldown_buy if last_trade_direction == 1 else cooldown_sell if last_trade_direction == -1 else cooldown
                if i - last_exit_bar < effective_cooldown:
                    continue
                if cfg.enforce_alternation and last_trade_direction == sig:
                    continue
                # Risk manager gate (parity with live trading)
                if risk_mgr is not None:
                    # Daily reset when date changes
                    rm_day = None
                    try:
                        if rm_ts_arr is not None and not pd.isna(rm_ts_arr.iloc[i]):
                            bar_day = rm_ts_arr.iloc[i].date()
                            rm_day = bar_day
                            if rm_last_day is not None and bar_day != rm_last_day:
                                risk_mgr.reset_daily(day=rm_last_day)
                                if risk_mgr.is_halted and risk_mgr.halt_reason and 'DAILY' not in risk_mgr.halt_reason:
                                    pass  # Keep non-daily halts
                                elif risk_mgr.is_halted:
                                    risk_mgr.reset_halt()
                            rm_last_day = bar_day
                    except Exception:
                        pass
                    entry_side = 'LONG' if sig == 1 else 'SHORT'
                    allowed, _ = risk_mgr.allow_entry(side=entry_side, day=rm_day)
                    if not allowed:
                        risk_blocked_entries += 1
                        continue
                position = int(sig)
                entry_bar = i
                entry_price = close[i]
                best_pnl_points = 0.0
                opp_count = 0

                # Snapshot per-trade execution overrides at entry (if present and valid).
                def _pick_pos_float(arr, idx, *, allow_zero: bool = False):
                    if arr is None:
                        return None
                    try:
                        v = float(arr[idx])
                        if not np.isfinite(v):
                            return None
                        if allow_zero:
                            return v if v >= 0.0 else None
                        return v if v > 0.0 else None
                    except Exception:
                        return None

                entry_sl_mult = _pick_pos_float(sl_mult_arr, i)
                entry_tp_mult = _pick_pos_float(tp_mult_arr, i)
                entry_trail_mult = _pick_pos_float(trail_mult_arr, i)
                entry_trail_start_mult = _pick_pos_float(trail_start_arr, i, allow_zero=True)
        else:
            bars_held = i - entry_bar
            should_exit = False
            reverse_after_exit = False
            exit_reason = None

            # Pre-close: optionally flatten profitable positions near session close.
            if ts_arr is not None:
                try:
                    bar_dt = pd.Timestamp(ts_arr[i]).to_pydatetime() if ts_arr[i] is not None else None
                except Exception:
                    bar_dt = None
                try:
                    if bar_dt is not None and bool(mh.in_preclose_window(bar_dt)) and entry_price > 0:
                        pnl_points = (close[i] - entry_price) * float(position)
                        profit_ok = True
                        if bool(getattr(mh, 'preclose_exit_profit_only', True)):
                            profit_ok = pnl_points > 0
                        if profit_ok:
                            should_exit = True
                            exit_reason = 'SESSION_PRE_CLOSE'
                            reverse_after_exit = False
                            sig = 0
                except Exception:
                    pass
            
            # Use position-specific time stop — skip if profitable (extend to 2x)
            effective_time_stop = time_stop_buy if position == 1 else time_stop_sell
            if bars_held >= effective_time_stop:
                if ts_skip_full and entry_price > 0 and (close[i] - entry_price) * float(position) > 0:
                    if bars_held >= effective_time_stop * 2:
                        should_exit = True
                        exit_reason = 'TIME'
                else:
                    should_exit = True
                    exit_reason = 'TIME'

            # ATR-based risk management (optional)
            if (not should_exit) and atr is not None and np.isfinite(atr[i]) and float(atr[i]) > 0 and entry_price > 0:
                pnl_points = (close[i] - entry_price) * float(position)
                best_pnl_points = max(best_pnl_points, pnl_points)

                sl_mult = entry_sl_mult if entry_sl_mult is not None else cfg.stop_loss_atr_mult
                tp_mult = entry_tp_mult if entry_tp_mult is not None else cfg.take_profit_atr_mult
                trail_mult = entry_trail_mult if entry_trail_mult is not None else cfg.trailing_stop_atr_mult
                trail_start_mult = (
                    entry_trail_start_mult
                    if entry_trail_start_mult is not None
                    else float(getattr(cfg, 'trailing_start_atr_mult', 0.0) or 0.0)
                )

                if sl_mult is not None:
                    sl_points = -float(sl_mult) * float(atr[i])
                    if pnl_points <= sl_points:
                        should_exit = True
                        exit_reason = 'SL'

                if (not should_exit) and tp_mult is not None:
                    tp_points = float(tp_mult) * float(atr[i])
                    if pnl_points >= tp_points:
                        should_exit = True
                        exit_reason = 'TP'

                if (not should_exit) and trail_mult is not None:
                    start_points = float(trail_start_mult) * float(atr[i])
                    trail_dist = float(trail_mult) * float(atr[i])
                    if best_pnl_points >= start_points and (best_pnl_points - pnl_points) >= trail_dist:
                        should_exit = True
                        exit_reason = 'TRAIL'

            # Use position-specific min hold
            effective_min_hold = min_hold_buy if position == 1 else min_hold_sell

            # Optional position-aware exits based on weaker LSTM evidence than entry.
            # These do NOT require an opposite discrete signal.
            if (not should_exit) and bars_held >= effective_min_hold:
                if position == 1 and cfg.exit_prob_sell_threshold is not None and p_next_min is not None:
                    if float(p_next_min[i]) >= float(cfg.exit_prob_sell_threshold):
                        if cfg.exit_pivot_gate_threshold is None or pivot_prob is None or float(pivot_prob[i]) >= float(cfg.exit_pivot_gate_threshold):
                            should_exit = True
                            exit_reason = 'EXIT_PROB'
                elif position == -1 and cfg.exit_prob_buy_threshold is not None and p_next_max is not None:
                    if float(p_next_max[i]) >= float(cfg.exit_prob_buy_threshold):
                        if cfg.exit_pivot_gate_threshold is None or pivot_prob is None or float(pivot_prob[i]) >= float(cfg.exit_pivot_gate_threshold):
                            should_exit = True
                            exit_reason = 'EXIT_PROB'

            if (not should_exit) and cfg.exit_on_opposite and bars_held >= effective_min_hold:
                if sig == -position:
                    opp_count += 1
                else:
                    opp_count = 0

                confirm_bars = int(max(1, cfg.exit_on_opposite_confirm_bars))
                score_ok = True
                if scores is not None and float(cfg.exit_on_opposite_min_abs_score) > 0:
                    score_ok = abs(float(scores[i])) >= float(cfg.exit_on_opposite_min_abs_score)

                if opp_count >= confirm_bars and score_ok:
                    should_exit = True
                    exit_reason = 'OPPOSITE'
                    reverse_after_exit = bool(cfg.reverse_on_opposite)

            if should_exit:
                exit_price = close[i]
                if position == 1:
                    pnl_pct = (exit_price - entry_price) / entry_price * 100
                else:
                    pnl_pct = (entry_price - exit_price) / entry_price * 100

                side = "BUY" if position == 1 else "SELL"
                cost_fields = build_trade_cost_fields(entry_price, exit_price, side, config=cost_cfg)
                net_pnl_trade = float(cost_fields["net_pnl"])
                trades_net.append(net_pnl_trade)
                try:
                    bars_held_list.append(int(bars_held))
                except Exception:
                    pass
                
                # Track by direction
                if position == 1:
                    long_trades_net.append(net_pnl_trade)
                else:
                    short_trades_net.append(net_pnl_trade)
                
                # Record trade in risk manager (parity with live)
                if risk_mgr is not None:
                    exit_ts = None
                    try:
                        if rm_ts_arr is not None and not pd.isna(rm_ts_arr.iloc[i]):
                            exit_ts = rm_ts_arr.iloc[i].to_pydatetime()
                            rm_last_day = exit_ts.date()
                    except Exception:
                        pass
                    risk_mgr.record_trade({
                        'side': 'LONG' if position == 1 else 'SHORT',
                        'pnl': net_pnl_trade,
                        'exit_time': exit_ts,
                    })

                # Record trade event for simulator parity
                if trade_events_list is not None:
                    _entry_ts_str = ''
                    _exit_ts_str = ''
                    try:
                        if te_ts_arr is not None:
                            if entry_bar >= 0 and not pd.isna(te_ts_arr.iloc[entry_bar]):
                                _entry_ts_str = str(te_ts_arr.iloc[entry_bar].isoformat())
                            if not pd.isna(te_ts_arr.iloc[i]):
                                _exit_ts_str = str(te_ts_arr.iloc[i].isoformat())
                    except Exception:
                        pass
                    trade_events_list.append({
                        'side': 'LONG' if position == 1 else 'SHORT',
                        'entry_bar': int(entry_bar),
                        'exit_bar': int(i),
                        'entry_price': float(entry_price),
                        'exit_price': float(exit_price),
                        'entry_time': _entry_ts_str,
                        'exit_time': _exit_ts_str,
                        'pnl_pct_gross': float(pnl_pct),
                        'pnl_pct_net': float(net_pnl_trade),
                        'cost_entry_pct': float(cost_fields["cost_entry_pct"]),
                        'cost_exit_pct': float(cost_fields["cost_exit_pct"]),
                        'total_cost_pct': float(cost_fields["total_cost_pct"]),
                        'spread_entry_pct': float(cost_fields["spread_entry_pct"]),
                        'spread_exit_pct': float(cost_fields["spread_exit_pct"]),
                        'slippage_entry_pct': float(cost_fields["slippage_entry_pct"]),
                        'slippage_exit_pct': float(cost_fields["slippage_exit_pct"]),
                        'commission_entry_pct': float(cost_fields["commission_entry_pct"]),
                        'commission_exit_pct': float(cost_fields["commission_exit_pct"]),
                        'bars_held': int(i - entry_bar),
                        'exit_reason': str(exit_reason or ''),
                        'stop_loss_atr_mult': (float(entry_sl_mult) if entry_sl_mult is not None else None),
                        'take_profit_atr_mult': (float(entry_tp_mult) if entry_tp_mult is not None else None),
                        'trailing_stop_atr_mult': (float(entry_trail_mult) if entry_trail_mult is not None else None),
                        'trailing_start_atr_mult': (float(entry_trail_start_mult) if entry_trail_start_mult is not None else None),
                    })

                last_exit_bar = i
                last_trade_direction = position

                if reverse_after_exit and sig != 0:
                    # Risk gate on reverse entry (parity with live)
                    reverse_allowed = True
                    if risk_mgr is not None:
                        rev_side = 'LONG' if sig == 1 else 'SHORT'
                        rm_day = None
                        try:
                            if rm_ts_arr is not None and not pd.isna(rm_ts_arr.iloc[i]):
                                rm_day = rm_ts_arr.iloc[i].date()
                        except Exception:
                            rm_day = None
                        allowed, _ = risk_mgr.allow_entry(side=rev_side, day=rm_day)
                        if not allowed:
                            reverse_allowed = False
                            risk_blocked_entries += 1
                    if reverse_allowed:
                        position = int(sig)
                        entry_bar = i
                        entry_price = close[i]
                        best_pnl_points = 0.0
                        opp_count = 0

                        # Snapshot per-trade execution overrides again on reverse entry.
                        def _pick_pos_float(arr, idx, *, allow_zero: bool = False):
                            if arr is None:
                                return None
                            try:
                                v = float(arr[idx])
                                if not np.isfinite(v):
                                    return None
                                if allow_zero:
                                    return v if v >= 0.0 else None
                                return v if v > 0.0 else None
                            except Exception:
                                return None

                        entry_sl_mult = _pick_pos_float(sl_mult_arr, i)
                        entry_tp_mult = _pick_pos_float(tp_mult_arr, i)
                        entry_trail_mult = _pick_pos_float(trail_mult_arr, i)
                        entry_trail_start_mult = _pick_pos_float(trail_start_arr, i, allow_zero=True)
                    else:
                        position = 0
                        entry_bar = -1
                        entry_price = 0.0
                        best_pnl_points = 0.0
                        opp_count = 0
                        entry_sl_mult = None
                        entry_tp_mult = None
                        entry_trail_mult = None
                        entry_trail_start_mult = None
                else:
                    position = 0
                    entry_bar = -1
                    entry_price = 0.0
                    best_pnl_points = 0.0
                    opp_count = 0
                    entry_sl_mult = None
                    entry_tp_mult = None
                    entry_trail_mult = None
                    entry_trail_start_mult = None

    if position != 0:
        exit_price = close[-1]
        if position == 1:
            pnl_pct = (exit_price - entry_price) / entry_price * 100
        else:
            pnl_pct = (entry_price - exit_price) / entry_price * 100
        side = "BUY" if position == 1 else "SELL"
        cost_fields = build_trade_cost_fields(entry_price, exit_price, side, config=cost_cfg)
        net_pnl_trade = float(cost_fields["net_pnl"])
        trades_net.append(net_pnl_trade)
        try:
            bars_held_list.append(int((n - 1) - entry_bar))
        except Exception:
            pass
        if position == 1:
            long_trades_net.append(net_pnl_trade)
        else:
            short_trades_net.append(net_pnl_trade)
        if risk_mgr is not None:
            risk_mgr.record_trade({
                'side': 'LONG' if position == 1 else 'SHORT',
                'pnl': net_pnl_trade,
                'exit_time': None,
            })
        if trade_events_list is not None:
            _entry_ts_str = ''
            _exit_ts_str = ''
            try:
                if te_ts_arr is not None:
                    if entry_bar >= 0 and not pd.isna(te_ts_arr.iloc[entry_bar]):
                        _entry_ts_str = str(te_ts_arr.iloc[entry_bar].isoformat())
                    if not pd.isna(te_ts_arr.iloc[-1]):
                        _exit_ts_str = str(te_ts_arr.iloc[-1].isoformat())
            except Exception:
                pass
            trade_events_list.append({
                'side': 'LONG' if position == 1 else 'SHORT',
                'entry_bar': int(entry_bar),
                'exit_bar': int(n - 1),
                'entry_price': float(entry_price),
                'exit_price': float(exit_price),
                'entry_time': _entry_ts_str,
                'exit_time': _exit_ts_str,
                'pnl_pct_gross': float(pnl_pct),
                'pnl_pct_net': float(net_pnl_trade),
                'cost_entry_pct': float(cost_fields["cost_entry_pct"]),
                'cost_exit_pct': float(cost_fields["cost_exit_pct"]),
                'total_cost_pct': float(cost_fields["total_cost_pct"]),
                'spread_entry_pct': float(cost_fields["spread_entry_pct"]),
                'spread_exit_pct': float(cost_fields["spread_exit_pct"]),
                'slippage_entry_pct': float(cost_fields["slippage_entry_pct"]),
                'slippage_exit_pct': float(cost_fields["slippage_exit_pct"]),
                'commission_entry_pct': float(cost_fields["commission_entry_pct"]),
                'commission_exit_pct': float(cost_fields["commission_exit_pct"]),
                'bars_held': int(n - 1 - entry_bar),
                'exit_reason': 'END_OF_DATA',
                'stop_loss_atr_mult': (float(entry_sl_mult) if entry_sl_mult is not None else None),
                'take_profit_atr_mult': (float(entry_tp_mult) if entry_tp_mult is not None else None),
                'trailing_stop_atr_mult': (float(entry_trail_mult) if entry_trail_mult is not None else None),
                'trailing_start_atr_mult': (float(entry_trail_start_mult) if entry_trail_start_mult is not None else None),
            })

    # Risk manager stats
    results['risk_blocked_entries'] = risk_blocked_entries

    # Trade events (for simulator parity)
    if trade_events_list is not None:
        results['trade_events'] = trade_events_list

    # Compute aggregate (NET) metrics from the cost/risk simulation.
    trades_arr = np.asarray(trades_net, dtype=float)
    if len(trades_arr) == 0:
        results['net_pf'] = results.get('pf', 0.0)
        results['net_wr'] = results.get('wr', 0.0)
        results.update(_empty_long_short_metrics())
        return results

    # Overwrite trade count and net PnL to reflect the net simulation.
    # This is critical for sweep ranking/constraints and for simulator parity.
    results['trades'] = int(len(trades_arr))
    results['total_cost'] = round(float(len(trades_arr)) * float(cost_per_trade), 4)
    results['net_pnl'] = round(float(trades_arr.sum()), 4)

    # Bars-held stats from the net simulation (if we tracked them)
    try:
        if bars_held_list:
            bh = np.asarray(bars_held_list, dtype=float)
            results['avg_bars_held'] = round(float(np.mean(bh)), 2)
            results['p95_bars_held'] = round(float(np.percentile(bh, 95)), 2)
            results['max_bars_held'] = int(np.max(bh))
    except Exception:
        pass

    wins = trades_arr[trades_arr > 0]
    losses = trades_arr[trades_arr < 0]
    win_sum = float(wins.sum()) if len(wins) > 0 else 0.0
    loss_sum = float(abs(losses.sum())) if len(losses) > 0 else 0.0
    net_pf = win_sum / loss_sum if loss_sum > 0 else float('inf')
    net_wr = len(wins) / len(trades_arr) * 100
    results['net_pf'] = round(net_pf, 2) if np.isfinite(net_pf) else float('inf')
    results['net_wr'] = round(net_wr, 1)
    
    # Compute long-specific metrics
    long_arr = np.asarray(long_trades_net, dtype=float)
    results['long_trades'] = len(long_arr)
    if len(long_arr) > 0:
        long_wins = long_arr[long_arr > 0]
        long_losses = long_arr[long_arr < 0]
        long_win_sum = float(long_wins.sum()) if len(long_wins) > 0 else 0.0
        long_loss_sum = float(abs(long_losses.sum())) if len(long_losses) > 0 else 0.0
        results['long_wins'] = len(long_wins)
        results['long_losses'] = len(long_losses)
        results['long_pnl'] = round(float(long_arr.sum()), 2)
        results['long_pf'] = round(long_win_sum / long_loss_sum, 2) if long_loss_sum > 0 else float('inf')
        results['long_wr'] = round(len(long_wins) / len(long_arr) * 100, 1)
    else:
        results.update({'long_wins': 0, 'long_losses': 0, 'long_pnl': 0.0, 'long_pf': 0.0, 'long_wr': 0.0})
    
    # Compute short-specific metrics
    short_arr = np.asarray(short_trades_net, dtype=float)
    results['short_trades'] = len(short_arr)
    if len(short_arr) > 0:
        short_wins = short_arr[short_arr > 0]
        short_losses = short_arr[short_arr < 0]
        short_win_sum = float(short_wins.sum()) if len(short_wins) > 0 else 0.0
        short_loss_sum = float(abs(short_losses.sum())) if len(short_losses) > 0 else 0.0
        results['short_wins'] = len(short_wins)
        results['short_losses'] = len(short_losses)
        results['short_pnl'] = round(float(short_arr.sum()), 2)
        results['short_pf'] = round(short_win_sum / short_loss_sum, 2) if short_loss_sum > 0 else float('inf')
        results['short_wr'] = round(len(short_wins) / len(short_arr) * 100, 1)
    else:
        results.update({'short_wins': 0, 'short_losses': 0, 'short_pnl': 0.0, 'short_pf': 0.0, 'short_wr': 0.0})
    
    return results


def _empty_long_short_metrics() -> Dict[str, Any]:
    """Return empty long/short metrics for zero-trade cases."""
    return {
        'long_trades': 0, 'long_wins': 0, 'long_losses': 0, 
        'long_pnl': 0.0, 'long_pf': 0.0, 'long_wr': 0.0,
        'short_trades': 0, 'short_wins': 0, 'short_losses': 0,
        'short_pnl': 0.0, 'short_pf': 0.0, 'short_wr': 0.0,
    }


def sweep_signals(
    input_csv: str,
    output_dir: str,
    mode: str = 'quick',
    cost_per_trade_pct: float = 0.0164,
    slippage_pct: float = 0.01,
    min_trades: int = 300,
    max_trades: int = 1500,
    verbose: bool = True,
    max_evals: Optional[int] = None,
    seed: int = 1337,
    ranking_weights: Optional[Dict[str, float]] = None,
    per_side_thresholds: bool = True,
    require_non_negative_sides: bool = True,
    refine_around_top: bool = True,
    refine_top_k: int = 12,
    refine_budget: int = 1200,
) -> Tuple[UnifiedPolicyConfig, Dict[str, Any], pd.DataFrame]:
    """
    Sweep signal parameters to find optimal configuration.
    
    Args:
        input_csv: Path to 4_lstm_predictions.csv
        output_dir: Directory for sweep results
        mode: 'quick' (12 configs) | 'extended' (48 configs) | 'full' (108 configs)
        cost_per_trade_pct: Fixed cost per trade
        slippage_pct: Slippage per trade
        min_trades: Minimum acceptable trades
        max_trades: Maximum acceptable trades
        verbose: Print progress
        max_evals: Maximum number of configurations to evaluate
        seed: Random seed for reproducibility
        ranking_weights: Optional dict with weights for multi-objective ranking:
            - 'pf': weight for profit factor (default 0.4)
            - 'trades': weight for trade count (default 0.3)
            - 'pnl': weight for net return (default 0.3)
            Weights should sum to 1.0. If None, uses defaults.
        per_side_thresholds: If true, sweep BUY and SELL thresholds independently.
        require_non_negative_sides: If true, prefer configs where both long_pnl and short_pnl are non-negative.
    
    Returns:
        (best_config, best_results, leaderboard_df)
    """
    import os
    import itertools
    from datetime import datetime
    
    # Default ranking: prioritize total return (net_pnl) within constraints.
    # (Weights are still computed for visibility, but selection ranks by net_pnl.)
    if ranking_weights is None:
        ranking_weights = {'pf': 0.0, 'trades': 0.0, 'pnl': 1.0}
    
    # Validate weights
    w_pf = ranking_weights.get('pf', 0.4)
    w_trades = ranking_weights.get('trades', 0.3)
    w_pnl = ranking_weights.get('pnl', 0.3)
    
    os.makedirs(output_dir, exist_ok=True)
    
    # Load data once
    df = pd.read_csv(input_csv, low_memory=False)
    if 'timestamp' in df.columns:
        df['timestamp'] = pd.to_datetime(df['timestamp'])

    def _finite_series(col: str) -> pd.Series:
        if col not in df.columns:
            return pd.Series(dtype=float)
        s = pd.to_numeric(df[col], errors='coerce')
        s = s.replace([np.inf, -np.inf], np.nan).dropna()
        return s

    def _make_adaptive_thresholds(base: list[float], series: pd.Series, quantiles: list[float]) -> list[float]:
        out: list[float] = []
        for v in base:
            try:
                out.append(float(v))
            except Exception:
                continue
        if series is not None and len(series) > 0:
            try:
                qv = series.quantile(quantiles).values.tolist()
            except Exception:
                qv = []
            for v in qv:
                try:
                    fv = float(v)
                except Exception:
                    continue
                if not np.isfinite(fv):
                    continue
                # Include the raw quantile and a slightly easier variant
                out.extend([fv, fv * 0.8])
        # Always include a zero-baseline so sweeps don't get stuck when calibration drifts low.
        out.append(0.0)
        # Clamp, de-dup, and sort
        cleaned = sorted({min(0.99, max(0.0, float(v))) for v in out if np.isfinite(v)})
        return cleaned
    
    if verbose:
        print(f"\n{'='*60}")
        print("SIGNAL PARAMETER SWEEP (V3.0)")
        print(f"{'='*60}")
        print(f"Mode: {mode}")
        print(f"Input: {input_csv} ({len(df):,} bars)")
        total_cost = float(cost_per_trade_pct + slippage_pct)
        print(f"Costs (round-trip): spread/commission={cost_per_trade_pct}% + slippage={slippage_pct}% → total={total_cost}% per trade")
        print(f"Trade range: {min_trades}-{max_trades}")
    
    # Define parameter grid based on mode
    # NOTE: LSTM probability calibration can drift across model versions.
    # We build thresholds from both fixed ranges AND distribution quantiles
    # to remain robust when the model outputs are very small (e.g., schema-v3).
    if mode == 'quick':
        prob_thresholds = [0.10, 0.15, 0.20, 0.25, 0.30, 0.40]
        pivot_gates = [0.0, 0.3]
        score_thresholds = [0.3, 0.5]
        time_stops = [30, 50, 70, 90, 110]
        min_gaps = [1, 2, 3, 4, 5]
        cooldowns = [3, 5, 8]
        min_holds = [6, 8, 10]
    elif mode == 'extended':
        prob_thresholds = [0.08, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40]
        pivot_gates = [0.0, 0.25, 0.35, 0.45, 0.55]
        score_thresholds = [0.3, 0.4, 0.5, 0.6]
        time_stops = [20, 30, 40, 50, 70, 90, 110]
        min_gaps = [1, 2, 3, 5]
        cooldowns = [0, 3, 5, 8]
        min_holds = [6, 8, 10, 12]
    elif mode == 'spike':
        # Focused search around empirically strong regions for this model family
        prob_thresholds = [0.28, 0.30, 0.33, 0.35, 0.37, 0.40]
        pivot_gates = [0.35, 0.40, 0.45, 0.50, 0.55]
        score_thresholds = [0.25, 0.30, 0.35, 0.40]
        time_stops = [50, 60, 70, 80, 90, 100, 110]
        min_gaps = [3, 5, 8, 10, 12, 15]
        cooldowns = [0, 3, 5, 8]
        min_holds = [6, 8, 10, 12]
    else:  # full
        prob_thresholds = [0.05, 0.08, 0.10, 0.12, 0.15, 0.18, 0.20, 0.22, 0.25, 0.30, 0.35, 0.40, 0.45]
        pivot_gates = [0.0, 0.20, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60]
        score_thresholds = [0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.7]
        time_stops = [15, 20, 25, 30, 40, 50, 60, 80, 90, 110]
        min_gaps = [1, 2, 3, 5]
        cooldowns = [0, 3, 5, 8]
        min_holds = [4, 6, 8, 10, 12]

    # Adaptive grids based on actual model outputs
    # - UnifiedPolicy uses lstm_dir_prob_2 for BUY and lstm_dir_prob_1 for SELL (inverted semantics)
    # - pivot gate uses lstm_pivot_prob
    s_buy = _finite_series('lstm_dir_prob_2')
    s_sell = _finite_series('lstm_dir_prob_1')
    s_pivot = _finite_series('lstm_pivot_prob')

    # IMPORTANT: BUY and SELL distributions can be very different (schema-v3 is often skewed).
    # Use per-side adaptive thresholds so the sweep can break out of sell-only regimes.
    prob_thresholds_buy = _make_adaptive_thresholds(
        prob_thresholds,
        s_buy,
        quantiles=[0.50, 0.70, 0.80, 0.90, 0.95, 0.98, 0.99],
    )
    prob_thresholds_sell = _make_adaptive_thresholds(
        prob_thresholds,
        s_sell,
        quantiles=[0.50, 0.70, 0.80, 0.90, 0.95, 0.98, 0.99],
    )
    pivot_gates = _make_adaptive_thresholds(
        pivot_gates,
        s_pivot,
        quantiles=[0.50, 0.70, 0.80, 0.90, 0.95, 0.98, 0.99],
    )

    # Margin thresholds (difference between BUY vs SELL probs)
    s_margin = pd.Series(np.abs(df.get('lstm_dir_prob_2', 0).astype(float) - df.get('lstm_dir_prob_1', 0).astype(float))) if ('lstm_dir_prob_1' in df.columns and 'lstm_dir_prob_2' in df.columns) else pd.Series(dtype=float)
    margin_thresholds = _make_adaptive_thresholds(
        base=[0.0, 0.01, 0.02, 0.03, 0.05, 0.08],
        series=s_margin,
        quantiles=[0.50, 0.70, 0.80, 0.90, 0.95, 0.98],
    )

    # Precision-first sweep knobs (retrocompatible if columns absent)
    quality_tiers = [0, 1, 2, 3]
    time_bucket_sets: list[Optional[Tuple[int, ...]]] = [None, (0, 1), (1, 2), (2, 3)]
    
    rng = np.random.default_rng(int(seed))

    if per_side_thresholds:
        # Per-side sweep can create ~1M+ combinations; sample deterministically.
        if max_evals is None:
            if mode == 'quick':
                max_evals = 300
            elif mode == 'spike':
                max_evals = 800
            elif mode == 'extended':
                max_evals = 4000
            else:
                max_evals = 6000

        anchors = [
            # (prob_buy, prob_sell, pivot_gate, margin, score_buy, score_sell, time_stop, min_gap, cooldown, min_hold, min_quality_tier, allowed_time_buckets)
            (0.35, 0.35, 0.45, 0.00, 0.30, 0.30, 110, 3, 8, 8, 0, None),
            (0.35, 0.30, 0.45, 0.00, 0.30, 0.35, 110, 3, 8, 8, 0, None),
            (0.30, 0.35, 0.45, 0.00, 0.35, 0.30, 110, 3, 8, 8, 0, None),
            (0.30, 0.30, 0.45, 0.02, 0.35, 0.35, 110, 3, 8, 8, 0, None),
            (0.40, 0.25, 0.45, 0.02, 0.30, 0.40, 110, 3, 8, 8, 0, None),
            (0.25, 0.40, 0.45, 0.02, 0.40, 0.30, 110, 3, 8, 8, 0, None),
        ]

        # Add data-driven anchors near the high quantiles to avoid all-zero trade regimes
        try:
            pb = float(pd.concat([s_buy, s_sell], ignore_index=True).quantile(0.95))
            pg = float(s_pivot.quantile(0.95)) if len(s_pivot) else 0.0
            if np.isfinite(pb) and np.isfinite(pg):
                anchors.extend(
                    [
                        (pb, pb, pg, 0.00, 0.30, 0.30, 50, 2, 3, 8, 0, None),
                        (pb * 0.8, pb * 0.8, pg * 0.8, 0.00, 0.30, 0.30, 50, 2, 3, 8, 0, None),
                        (0.0, 0.0, 0.0, 0.00, 0.30, 0.30, 50, 2, 3, 8, 0, None),
                    ]
                )
        except Exception:
            pass

        seen = set()
        param_grid: list[tuple] = []
        for t in anchors:
            if t in seen:
                continue
            seen.add(t)
            param_grid.append(t)
            if len(param_grid) >= int(max_evals):
                break

        prob_buy_arr = np.asarray(prob_thresholds_buy, dtype=float)
        prob_sell_arr = np.asarray(prob_thresholds_sell, dtype=float)
        pivot_arr = np.asarray(pivot_gates, dtype=float)
        score_arr = np.asarray(score_thresholds, dtype=float)
        margin_arr = np.asarray(margin_thresholds, dtype=float)
        ts_arr = np.asarray(time_stops, dtype=int)
        gap_arr = np.asarray(min_gaps, dtype=int)
        cd_arr = np.asarray(cooldowns, dtype=int)
        mh_arr = np.asarray(min_holds, dtype=int)
        qt_arr = np.asarray(quality_tiers, dtype=int)
        tb_arr = np.asarray(time_bucket_sets, dtype=object)

        attempts = 0
        max_attempts = max(5000, int(max_evals) * 25)
        while len(param_grid) < int(max_evals) and attempts < max_attempts:
            attempts += 1
            t = (
                float(rng.choice(prob_buy_arr)),
                float(rng.choice(prob_sell_arr)),
                float(rng.choice(pivot_arr)),
                float(rng.choice(margin_arr)),
                float(rng.choice(score_arr)),
                float(rng.choice(score_arr)),
                int(rng.choice(ts_arr)),
                int(rng.choice(gap_arr)),
                int(rng.choice(cd_arr)),
                int(rng.choice(mh_arr)),
                int(rng.choice(qt_arr)),
                tb_arr[int(rng.integers(0, len(tb_arr)))],
            )
            if t in seen:
                continue
            seen.add(t)
            param_grid.append(t)

    else:
        # Legacy symmetric sweep: materialize + sample.
        param_grid = list(itertools.product(prob_thresholds, pivot_gates, margin_thresholds, score_thresholds, time_stops, min_gaps, cooldowns, min_holds, quality_tiers, time_bucket_sets))
        anchors = [
            # (prob, pivot_gate, margin, score_th, time_stop, min_gap, cooldown, min_hold, min_quality_tier, allowed_time_buckets)
            (0.35, 0.45, 0.00, 0.30, 110, 3, 8, 8, 0, None),
            (0.35, 0.45, 0.00, 0.30, 110, 3, 3, 8, 0, None),
            (0.30, 0.45, 0.02, 0.30, 110, 3, 8, 8, 0, None),
            (0.40, 0.45, 0.02, 0.30, 110, 3, 8, 8, 0, None),
            (0.25, 0.35, 0.00, 0.30, 90, 3, 8, 8, 0, None),
            (0.20, 0.35, 0.00, 0.30, 90, 2, 8, 8, 0, None),
        ]

        # Deduplicate while preserving order: anchors first, then the rest.
        seen = set()
        ordered = []
        for t in anchors + param_grid:
            if t in seen:
                continue
            seen.add(t)
            ordered.append(t)
        param_grid = ordered

        # Default evaluation budget per mode.
        if max_evals is None:
            if mode == 'quick':
                max_evals = len(param_grid)
            elif mode == 'spike':
                max_evals = len(param_grid)
            elif mode == 'extended':
                max_evals = 4000
            else:
                max_evals = 6000

        if len(param_grid) > int(max_evals):
            anchors_n = min(len(anchors), len(param_grid))
            if int(max_evals) <= anchors_n:
                param_grid = param_grid[: int(max_evals)]
            else:
                remainder = param_grid[anchors_n:]
                need = int(max_evals) - anchors_n
                pick = rng.choice(len(remainder), size=int(min(need, len(remainder))), replace=False)
                sampled = [remainder[int(i)] for i in pick]
                param_grid = param_grid[:anchors_n] + sampled
    
    # Run sweep
    results_list = []
    
    skipped_out_of_range = 0

    if verbose:
        print(f"Grid size: {len(param_grid)} configurations")
        if per_side_thresholds:
            print("Mode: per-side thresholds (BUY/SELL independent)")
        else:
            print("Mode: symmetric thresholds (BUY=SELL)")
        print(f"\n{'─'*60}")

    for i, t in enumerate(param_grid):
        if per_side_thresholds:
            prob_buy, prob_sell, pivot_gate, margin, score_buy, score_sell, ts, gap, cooldown, min_hold, min_q, tb = t
            config = UnifiedPolicyConfig(
                lstm_prob_buy_threshold=float(prob_buy),
                lstm_prob_sell_threshold=float(prob_sell),
                lstm_pivot_gate_threshold=float(pivot_gate),
                lstm_margin_buy_threshold=float(margin),
                lstm_margin_sell_threshold=float(margin),
                buy_threshold=float(score_buy),
                sell_threshold=float(score_sell),
                time_stop_bars=int(ts),
                min_gap_bars=int(gap),
                cooldown_bars=int(cooldown),
                min_hold_bars=int(min_hold),
                min_quality_tier=int(min_q),
                allowed_time_buckets=(tuple(tb) if tb is not None else None),
            )
        else:
            prob, pivot_gate, margin, score_th, ts, gap, cooldown, min_hold, min_q, tb = t
            config = UnifiedPolicyConfig(
                lstm_prob_buy_threshold=float(prob),
                lstm_prob_sell_threshold=float(prob),
                lstm_pivot_gate_threshold=float(pivot_gate),
                lstm_margin_buy_threshold=float(margin),
                lstm_margin_sell_threshold=float(margin),
                buy_threshold=float(score_th),
                sell_threshold=float(score_th),
                time_stop_bars=int(ts),
                min_gap_bars=int(gap),
                cooldown_bars=int(cooldown),
                min_hold_bars=int(min_hold),
                min_quality_tier=int(min_q),
                allowed_time_buckets=(tuple(tb) if tb is not None else None),
            )
        
        # Generate signals
        policy = UnifiedPolicy(config)
        signals_df = policy.generate_signals(df, verbose=False)

        # Enforce the same hard gates during sweep so we don't select configs
        # that would later fail in generate_and_save() / pipeline.
        try:
            n_buy = int((signals_df['signal'] == 1).sum())
            n_sell = int((signals_df['signal'] == -1).sum())
            n_total = int(n_buy + n_sell)
            density = float(n_total) / float(len(signals_df) or 1) * 100.0
        except Exception:
            n_buy = 0
            n_sell = 0
            n_total = 0
            density = 0.0

        gated_reason = None
        if bool(config.hard_require_both_sides) and (n_buy == 0 or n_sell == 0):
            skipped_out_of_range += 1
            gated_reason = 'HARD_BOTH_SIDES'
            bt_results = {
                'trades': 0,
                'wins': 0,
                'losses': 0,
                'pf': 0.0,
                'wr': 0.0,
                'total_pnl': 0.0,
                'avg_win': 0.0,
                'avg_loss': 0.0,
                'avg_bars_held': 0.0,
                'gross_pnl': 0.0,
                'total_cost': 0.0,
                'net_pnl': -1e9,
                'net_pf': 0.0,
                'net_wr': 0.0,
                'long_trades': 0,
                'short_trades': 0,
            }
            trades = 0
        elif bool(config.hard_enforce_density) and density > float(config.hard_max_density_pct):
            skipped_out_of_range += 1
            gated_reason = 'HARD_DENSITY'
            bt_results = {
                'trades': 0,
                'wins': 0,
                'losses': 0,
                'pf': 0.0,
                'wr': 0.0,
                'total_pnl': 0.0,
                'avg_win': 0.0,
                'avg_loss': 0.0,
                'avg_bars_held': 0.0,
                'gross_pnl': 0.0,
                'total_cost': 0.0,
                'net_pnl': -1e9,
                'net_pf': 0.0,
                'net_wr': 0.0,
                'long_trades': 0,
                'short_trades': 0,
            }
            trades = 0
        else:
            # Enforce trade-range constraints DURING sweep.
            # Run cheap gross backtest first; only run cost-aware net_pf if trade count is in range.
            bt_gross = run_quick_backtest(signals_df, 'signal', config)
            trades = int(bt_gross.get('trades', 0) or 0)

            if trades < min_trades or trades > max_trades:
                skipped_out_of_range += 1
                gated_reason = 'OUT_OF_RANGE'
                cost_per_trade = float(cost_per_trade_pct + slippage_pct)
                total_cost = float(trades) * cost_per_trade
                bt_results = {
                    **bt_gross,
                    'gross_pnl': bt_gross.get('total_pnl', 0.0),
                    'total_cost': round(total_cost, 2),
                    'net_pnl': round(float(bt_gross.get('total_pnl', 0.0) or 0.0) - total_cost, 2),
                    'net_pf': 0.0,
                    'net_wr': 0.0,
                }
            else:
                bt_results = run_backtest_with_costs(
                    signals_df, 'signal', config,
                    cost_per_trade_pct, slippage_pct
                )
        
        # Store results
        if per_side_thresholds:
            result = {
                'prob_buy': float(config.lstm_prob_buy_threshold),
                'prob_sell': float(config.lstm_prob_sell_threshold),
                'score_buy': float(config.buy_threshold),
                'score_sell': float(config.sell_threshold),
                'pivot_gate': float(config.lstm_pivot_gate_threshold),
                'margin_gate': float(config.lstm_margin_buy_threshold),
                'min_quality_tier': int(getattr(config, 'min_quality_tier', 0) or 0),
                'allowed_time_buckets': (
                    (list(getattr(config, 'allowed_time_buckets', None)) if getattr(config, 'allowed_time_buckets', None) is not None else None)
                ),
                'time_stop_bars': int(config.time_stop_bars),
                'min_gap_bars': int(config.min_gap_bars),
                'cooldown_bars': int(config.cooldown_bars),
                'min_hold_bars': int(getattr(config, 'min_hold_bars', 0) or 0),
                'params_hash': config.get_hash(),
                **bt_results,
            }
        else:
            result = {
                'prob_threshold': float(config.lstm_prob_buy_threshold),
                'pivot_gate': float(config.lstm_pivot_gate_threshold),
                'score_threshold': float(config.buy_threshold),
                'time_stop_bars': int(config.time_stop_bars),
                'min_gap_bars': int(config.min_gap_bars),
                'cooldown_bars': int(config.cooldown_bars),
                'min_hold_bars': int(getattr(config, 'min_hold_bars', 0) or 0),
                'params_hash': config.get_hash(),
                **bt_results,
            }
        results_list.append(result)

        # Progress
        if verbose and (i + 1) % 50 == 0:
            gate = gated_reason or 'OK'
            if per_side_thresholds:
                # Print more decimals when model calibration yields tiny probabilities.
                pb = float(config.lstm_prob_buy_threshold)
                ps = float(config.lstm_prob_sell_threshold)
                pg = float(config.lstm_pivot_gate_threshold)
                mg = float(getattr(config, 'lstm_margin_buy_threshold', 0.0) or 0.0)
                mq = int(getattr(config, 'min_quality_tier', 0) or 0)
                tb = getattr(config, 'allowed_time_buckets', None)
                fmt_p = (lambda v: f"{v:.4f}" if abs(v) < 0.1 else f"{v:.2f}")
                print(
                    f"[V3 sweep] {i+1}/{len(param_grid)} | trades={bt_results['trades']} pf={bt_results['pf']} net={bt_results['net_pnl']:.1f}% | gate={gate} | "
                    f"prob(buy/sell)={fmt_p(pb)}/{fmt_p(ps)} score(buy/sell)={config.buy_threshold:.2f}/{config.sell_threshold:.2f} "
                    f"pivot>={fmt_p(pg)} margin>={fmt_p(mg)} tier>={mq} buckets={tb} ts={config.time_stop_bars} gap={config.min_gap_bars} cd={config.cooldown_bars}"
                )
            else:
                print(
                    f"[V3 sweep] {i+1}/{len(param_grid)} | trades={bt_results['trades']} pf={bt_results['pf']} net={bt_results['net_pnl']:.1f}% | gate={gate} | "
                    f"prob={config.lstm_prob_buy_threshold} score>={config.buy_threshold} pivot>={config.lstm_pivot_gate_threshold} "
                    f"ts={config.time_stop_bars} gap={config.min_gap_bars} cd={config.cooldown_bars}"
                )
    
    # Build leaderboard
    leaderboard = pd.DataFrame(results_list)
    
    # Filter by trade count constraints
    valid = leaderboard[
        (leaderboard['trades'] >= min_trades) & 
        (leaderboard['trades'] <= max_trades)
    ].copy()
    
    if verbose:
        print(f"\nSkipped out-of-range configs (cheap-eval only): {skipped_out_of_range}/{len(param_grid)}")

    if len(valid) == 0:
        from algorithm.policy.hard_gates import SweepGateConfig, enforce_sweep_trade_range_gate
        try:
            allow_fallback = bool(getattr(config, 'allow_trade_range_fallback', False))
        except Exception:
            allow_fallback = False
        enforce_sweep_trade_range_gate(
            has_valid_config_in_range=False,
            cfg=SweepGateConfig(allow_trade_range_fallback=allow_fallback),
            message=(
                f"No configs with {min_trades}-{max_trades} trades. "
                "Refusing to fallback to out-of-range results (set allow_trade_range_fallback=true to override)."
            ),
        )
        if verbose:
            print(f"\n⚠️  No configs with {min_trades}-{max_trades} trades. Using all results (explicit override enabled).")
        valid = leaderboard.copy()
    
    # Compute multi-objective score for visibility
    # Uses configurable weights (default: 40% PF, 30% trades, 30% net return)
    # This balances PF (quality), trade count (activity), and net return (profitability)
    if len(valid) > 0:
        # Clip PF to avoid inf issues
        valid_pf = valid['net_pf'].replace([np.inf, -np.inf], np.nan).fillna(0).clip(0, 10)
        valid_trades = valid['trades'].fillna(0)
        valid_net_pnl = valid['net_pnl'].fillna(0)
        
        # Min-max normalize each component
        def normalize_series(s):
            s_min, s_max = s.min(), s.max()
            if s_max - s_min > 0:
                return (s - s_min) / (s_max - s_min)
            return pd.Series([0.5] * len(s), index=s.index)
        
        norm_pf = normalize_series(valid_pf)
        norm_trades = normalize_series(valid_trades)
        norm_pnl = normalize_series(valid_net_pnl)
        
        # Multi-objective score (higher is better) using configurable weights
        valid['multi_obj_score'] = (
            norm_pf * w_pf +           # Weight on PF (quality)
            norm_trades * w_trades +   # Weight on trade count (activity)
            norm_pnl * w_pnl           # Weight on net return (profitability)
        )
        
        # Add long/short balance score (penalize heavy imbalance)
        if 'long_trades' in valid.columns and 'short_trades' in valid.columns:
            total = valid['long_trades'] + valid['short_trades']
            balance = 1 - abs(valid['long_trades'] - valid['short_trades']) / total.replace(0, 1)
            valid['long_short_balance'] = balance.fillna(0.5)
    else:
        valid['multi_obj_score'] = 0.0
        valid['long_short_balance'] = 0.5
    
    # Optional safety: avoid configs where one side is negative, even if the other side dominates.
    if require_non_negative_sides and 'long_pnl' in valid.columns and 'short_pnl' in valid.columns:
        long_pnl = pd.to_numeric(valid['long_pnl'], errors='coerce').fillna(0.0)
        short_pnl = pd.to_numeric(valid['short_pnl'], errors='coerce').fillna(0.0)
        valid['side_negative_penalty'] = (long_pnl < 0).astype(int) + (short_pnl < 0).astype(int)
    else:
        valid['side_negative_penalty'] = 0

    # Optional second stage: local refinement around the best in-range configs.
    # This makes the sweep *converge* instead of sampling configs that are far apart.
    if bool(refine_around_top) and len(valid) > 0:
        try:
            refine_top_k_eff = int(max(1, refine_top_k))
            refine_budget_eff = int(max(0, refine_budget))
        except Exception:
            refine_top_k_eff = 12
            refine_budget_eff = 1200

        if refine_budget_eff > 0:
            if verbose:
                print(
                    f"\n[refine] Exploring neighborhood around top {min(refine_top_k_eff, len(valid))} configs "
                    f"(budget={refine_budget_eff})..."
                )

            # Build a fast de-dupe set based on the key swept knobs.
            seen_keys: set[tuple] = set()
            if per_side_thresholds:
                for row in leaderboard.itertuples(index=False):
                    try:
                        seen_keys.add(
                            (
                                float(getattr(row, 'prob_buy', 0.0)),
                                float(getattr(row, 'prob_sell', 0.0)),
                                float(getattr(row, 'pivot_gate', 0.0)),
                                float(getattr(row, 'margin_gate', 0.0)),
                                float(getattr(row, 'score_buy', 0.0)),
                                float(getattr(row, 'score_sell', 0.0)),
                                int(getattr(row, 'time_stop_bars', 0)),
                                int(getattr(row, 'min_gap_bars', 0)),
                                int(getattr(row, 'cooldown_bars', 0)),
                                int(getattr(row, 'min_hold_bars', 0)),
                                int(getattr(row, 'min_quality_tier', 0) or 0),
                                str(getattr(row, 'allowed_time_buckets', None)),
                            )
                        )
                    except Exception:
                        continue
            else:
                for row in leaderboard.itertuples(index=False):
                    try:
                        seen_keys.add(
                            (
                                float(getattr(row, 'prob_threshold', 0.0)),
                                float(getattr(row, 'pivot_gate', 0.0)),
                                float(getattr(row, 'margin_gate', 0.0)),
                                float(getattr(row, 'score_threshold', 0.0)),
                                int(getattr(row, 'time_stop_bars', 0)),
                                int(getattr(row, 'min_gap_bars', 0)),
                                int(getattr(row, 'cooldown_bars', 0)),
                                int(getattr(row, 'min_hold_bars', 0)),
                                int(getattr(row, 'min_quality_tier', 0) or 0),
                                str(getattr(row, 'allowed_time_buckets', None)),
                            )
                        )
                    except Exception:
                        continue

            # Helper to create deltas that adapt when probabilities are tiny.
            def _prob_deltas(v: float) -> list[float]:
                v = float(v)
                if v < 0.10:
                    base = 0.01
                elif v < 0.30:
                    base = 0.02
                else:
                    base = 0.03
                return [0.0, -base, base, -base * 0.5, base * 0.5]

            def _clamp01(x: float) -> float:
                return float(min(0.99, max(0.0, x)))

            refine_rows = valid.head(refine_top_k_eff)
            added = 0
            for _, top in refine_rows.iterrows():
                if added >= refine_budget_eff:
                    break

                if per_side_thresholds:
                    pb0 = float(top.get('prob_buy', 0.0) or 0.0)
                    ps0 = float(top.get('prob_sell', 0.0) or 0.0)
                    scb0 = float(top.get('score_buy', 0.3) or 0.3)
                    scs0 = float(top.get('score_sell', 0.3) or 0.3)
                else:
                    pb0 = float(top.get('prob_threshold', 0.0) or 0.0)
                    ps0 = pb0
                    scb0 = float(top.get('score_threshold', 0.3) or 0.3)
                    scs0 = scb0

                pg0 = float(top.get('pivot_gate', 0.0) or 0.0)
                mg0 = float(top.get('margin_gate', 0.0) or 0.0)
                ts0 = int(top.get('time_stop_bars', 50) or 50)
                gap0 = int(top.get('min_gap_bars', 2) or 2)
                cd0 = int(top.get('cooldown_bars', 3) or 3)
                mh0 = int(top.get('min_hold_bars', 10) or 10)
                mq0 = int(top.get('min_quality_tier', 0) or 0)
                tb0 = top.get('allowed_time_buckets', None)

                # Enumerate a compact neighborhood
                pb_list = [_clamp01(pb0 + d) for d in _prob_deltas(pb0)]
                ps_list = [_clamp01(ps0 + d) for d in _prob_deltas(ps0)]
                pg_list = sorted({_clamp01(pg0 + d) for d in [0.0, -0.05, 0.05, -0.10, 0.10]})
                mg_list = sorted({_clamp01(mg0 + d) for d in [0.0, -0.02, 0.02, -0.05, 0.05]})
                scb_list = sorted({_clamp01(scb0 + d) for d in [0.0, -0.05, 0.05, -0.10, 0.10]})
                scs_list = sorted({_clamp01(scs0 + d) for d in [0.0, -0.05, 0.05, -0.10, 0.10]})
                ts_list = sorted({int(max(10, ts0 + d)) for d in [0, -10, 10, -20, 20]})
                gap_list = sorted({int(max(0, gap0 + d)) for d in [0, -1, 1, -2, 2]})
                cd_list = sorted({int(max(0, cd0 + d)) for d in [0, -2, 2, -5, 5]})
                mh_list = sorted({int(max(1, mh0 + d)) for d in [0, -2, 2, -4, 4]})
                mq_list = sorted({int(min(3, max(0, mq0 + d))) for d in [0, -1, 1]})
                tb_list = [tb0]

                # Also try toggling buckets only if present in the data-driven set
                for cand in [None, (0, 1), (1, 2), (2, 3)]:
                    if cand == tb0:
                        continue
                    tb_list.append(cand)

                rng_local = np.random.default_rng(int(seed) + 17)
                attempts = 0
                max_local_attempts = int(max(2000, refine_budget_eff * 10))
                while added < refine_budget_eff and attempts < max_local_attempts:
                    attempts += 1
                    pb = float(rng_local.choice(pb_list))
                    ps = float(rng_local.choice(ps_list))
                    pg = float(rng_local.choice(pg_list))
                    mg = float(rng_local.choice(mg_list))
                    scb = float(rng_local.choice(scb_list))
                    scs = float(rng_local.choice(scs_list))
                    ts = int(rng_local.choice(ts_list))
                    gap = int(rng_local.choice(gap_list))
                    cd = int(rng_local.choice(cd_list))
                    mh = int(rng_local.choice(mh_list))
                    mq = int(rng_local.choice(mq_list))
                    tb = tb_list[int(rng_local.integers(0, len(tb_list)))]

                    key = (pb, ps, pg, mg, scb, scs, ts, gap, cd, mh, mq, str(tb))
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)

                    cfg2 = UnifiedPolicyConfig(
                        lstm_prob_buy_threshold=float(pb),
                        lstm_prob_sell_threshold=float(ps),
                        lstm_pivot_gate_threshold=float(pg),
                        lstm_margin_buy_threshold=float(mg),
                        lstm_margin_sell_threshold=float(mg),
                        buy_threshold=float(scb),
                        sell_threshold=float(scs),
                        time_stop_bars=int(ts),
                        min_gap_bars=int(gap),
                        cooldown_bars=int(cd),
                        min_hold_bars=int(mh),
                        min_quality_tier=int(mq),
                        allowed_time_buckets=(tuple(tb) if tb is not None else None),
                    )

                    pol2 = UnifiedPolicy(cfg2)
                    sig2 = pol2.generate_signals(df, verbose=False)

                    # Repeat the same hard-gates/trade-range logic.
                    try:
                        n_buy2 = int((sig2['signal'] == 1).sum())
                        n_sell2 = int((sig2['signal'] == -1).sum())
                        n_tot2 = int(n_buy2 + n_sell2)
                        dens2 = float(n_tot2) / float(len(sig2) or 1) * 100.0
                    except Exception:
                        n_buy2 = 0
                        n_sell2 = 0
                        dens2 = 0.0

                    if bool(cfg2.hard_require_both_sides) and (n_buy2 == 0 or n_sell2 == 0):
                        continue
                    if bool(cfg2.hard_enforce_density) and dens2 > float(cfg2.hard_max_density_pct):
                        continue

                    bt_gross2 = run_quick_backtest(sig2, 'signal', cfg2)
                    trades2 = int(bt_gross2.get('trades', 0) or 0)
                    if trades2 < int(min_trades) or trades2 > int(max_trades):
                        continue

                    bt2 = run_backtest_with_costs(sig2, 'signal', cfg2, cost_per_trade_pct, slippage_pct)

                    results_list.append(
                        {
                            'prob_buy': float(cfg2.lstm_prob_buy_threshold),
                            'prob_sell': float(cfg2.lstm_prob_sell_threshold),
                            'score_buy': float(cfg2.buy_threshold),
                            'score_sell': float(cfg2.sell_threshold),
                            'pivot_gate': float(cfg2.lstm_pivot_gate_threshold),
                            'margin_gate': float(cfg2.lstm_margin_buy_threshold),
                            'min_quality_tier': int(getattr(cfg2, 'min_quality_tier', 0) or 0),
                            'allowed_time_buckets': (
                                (list(getattr(cfg2, 'allowed_time_buckets', None)) if getattr(cfg2, 'allowed_time_buckets', None) is not None else None)
                            ),
                            'time_stop_bars': int(cfg2.time_stop_bars),
                            'min_gap_bars': int(cfg2.min_gap_bars),
                            'cooldown_bars': int(cfg2.cooldown_bars),
                            'min_hold_bars': int(getattr(cfg2, 'min_hold_bars', 0) or 0),
                            'params_hash': cfg2.get_hash(),
                            **bt2,
                        }
                    )
                    added += 1

            if verbose:
                print(f"[refine] Added {added} in-range configs." )

            # Rebuild leaderboard and valid set after refinement.
            leaderboard = pd.DataFrame(results_list)
            valid = leaderboard[
                (leaderboard['trades'] >= min_trades) &
                (leaderboard['trades'] <= max_trades)
            ].copy()

            if require_non_negative_sides and 'long_pnl' in valid.columns and 'short_pnl' in valid.columns:
                long_pnl = pd.to_numeric(valid['long_pnl'], errors='coerce').fillna(0.0)
                short_pnl = pd.to_numeric(valid['short_pnl'], errors='coerce').fillna(0.0)
                valid['side_negative_penalty'] = (long_pnl < 0).astype(int) + (short_pnl < 0).astype(int)
            else:
                valid['side_negative_penalty'] = 0

        # NOTE: multi_obj_score can be recomputed, but selection is net-first anyway.
        # Keeping the original values is fine for ranking purposes.


    # Rank for production: primarily maximize net_pnl (total return) within constraints.
    # Use side-negative penalty (if enabled) as a hard preference, then net_pf/pf and trades as tie-breakers.
    sort_cols = ['net_pnl']
    sort_asc = [False]
    for col in ['net_pf', 'pf', 'trades']:
        if col in valid.columns:
            sort_cols.append(col)
            sort_asc.append(False)
    if 'side_negative_penalty' in valid.columns:
        sort_cols = ['side_negative_penalty'] + sort_cols
        sort_asc = [True] + sort_asc
    valid = valid.sort_values(sort_cols, ascending=sort_asc)
    
    # Best config
    best_row = valid.iloc[0]

    def _parse_allowed_time_buckets(v: Any) -> Optional[Tuple[int, ...]]:
        if v is None:
            return None
        # pandas may store NaN as float
        try:
            if isinstance(v, float) and np.isnan(v):
                return None
        except Exception:
            pass

        if isinstance(v, (tuple, list, set, np.ndarray)):
            try:
                out = tuple(int(x) for x in v)
            except Exception:
                return None
            return out if len(out) > 0 else None

        if isinstance(v, str):
            s = v.strip()
            if s == "" or s.lower() in {"none", "null", "nan"}:
                return None
            # Try JSON first
            try:
                parsed = json.loads(s)
            except Exception:
                parsed = None
            if isinstance(parsed, (list, tuple)):
                try:
                    out = tuple(int(x) for x in parsed)
                except Exception:
                    return None
                return out if len(out) > 0 else None
            # Try a minimal safe fallback for "(0, 1)" forms
            if s.startswith("(") and s.endswith(")"):
                inner = s[1:-1].strip()
                if inner == "":
                    return None
                parts = [p.strip() for p in inner.split(",") if p.strip() != ""]
                try:
                    out = tuple(int(p) for p in parts)
                except Exception:
                    return None
                return out if len(out) > 0 else None
            return None

        return None

    margin_gate = float(best_row.get('margin_gate', 0.0) or 0.0)
    min_quality_tier = int(best_row.get('min_quality_tier', 0) or 0)
    allowed_time_buckets = _parse_allowed_time_buckets(best_row.get('allowed_time_buckets', None))

    best_config = UnifiedPolicyConfig(
        lstm_prob_buy_threshold=float(best_row.get('prob_buy', best_row.get('prob_threshold', 0.2)) or 0.2),
        lstm_prob_sell_threshold=float(best_row.get('prob_sell', best_row.get('prob_threshold', 0.2)) or 0.2),
        lstm_pivot_gate_threshold=float(best_row.get('pivot_gate', 0.0) or 0.0),
        lstm_margin_buy_threshold=float(margin_gate),
        lstm_margin_sell_threshold=float(margin_gate),
        min_quality_tier=int(min_quality_tier),
        allowed_time_buckets=allowed_time_buckets,
        buy_threshold=float(best_row.get('score_buy', best_row.get('score_threshold', 0.3)) or 0.3),
        sell_threshold=float(best_row.get('score_sell', best_row.get('score_threshold', 0.3)) or 0.3),
        time_stop_bars=int(best_row['time_stop_bars']),
        min_gap_bars=int(best_row['min_gap_bars']),
        cooldown_bars=int(best_row.get('cooldown_bars', 3) or 3),
        min_hold_bars=int(best_row.get('min_hold_bars', 10) or 10),
    )
    best_results = best_row.to_dict()

    # Safety check: ensure the best_config we persist reproduces the selected row.
    # (Historically, missing knobs here caused sweep-vs-final mismatches.)
    if verbose:
        try:
            policy_check = UnifiedPolicy(best_config)
            signals_check = policy_check.generate_signals(df, verbose=False)
            bt_check = run_backtest_with_costs(
                signals_check, 'signal', best_config,
                cost_per_trade_pct, slippage_pct
            )
            if int(bt_check.get('trades', 0) or 0) != int(best_row.get('trades', 0) or 0):
                print(
                    "⚠️  Sweep consistency warning: persisted best_config produces a different trade count "
                    f"({int(bt_check.get('trades', 0) or 0)} vs {int(best_row.get('trades', 0) or 0)})."
                )
        except Exception:
            pass
    
    # Save results
    leaderboard_path = os.path.join(output_dir, 'leaderboard.csv')
    leaderboard.to_csv(leaderboard_path, index=False)
    
    best_config_path = os.path.join(output_dir, 'best_config.json')
    with open(best_config_path, 'w') as f:
        json.dump({
            'config': best_config.to_dict(),
            'results': {k: (float(v) if isinstance(v, (np.floating, float)) else v) 
                       for k, v in best_results.items()},
            'sweep_mode': mode,
            'timestamp': datetime.now().isoformat(),
        }, f, indent=2)
    
    if verbose:
        print(f"\n{'='*60}")
        print("SWEEP RESULTS")
        print(f"{'='*60}")
        if per_side_thresholds:
            print(
                f"✅ Best config: prob(buy/sell)={best_config.lstm_prob_buy_threshold:.2f}/{best_config.lstm_prob_sell_threshold:.2f}, "
                f"score(buy/sell)={best_config.buy_threshold:.2f}/{best_config.sell_threshold:.2f}, "
                f"pivot>={best_config.lstm_pivot_gate_threshold:.2f}, margin>={best_config.lstm_margin_buy_threshold:.4f}, "
                f"tier>={best_config.min_quality_tier}, buckets={best_config.allowed_time_buckets}, "
                f"ts={best_config.time_stop_bars}, gap={best_config.min_gap_bars}, cd={best_config.cooldown_bars}"
            )
        else:
            print(
                f"✅ Best config: prob={best_row['prob_threshold']}, pivot>={best_row.get('pivot_gate', 0.0)}, "
                f"score>={best_row.get('score_threshold', 0.3)}, ts={best_row['time_stop_bars']}, gap={best_row['min_gap_bars']}"
            )
        print(f"   Trades: {best_row['trades']}")
        print(f"   Win Rate: {best_row['wr']:.1f}%")
        print(f"   Profit Factor: {best_row['pf']}")
        print(f"   Gross PnL: {best_row['gross_pnl']:.2f}%")
        print(f"   Net PnL: {best_row['net_pnl']:.2f}% (after costs)")
        
        # Long/Short breakdown if available
        if 'long_trades' in best_row and best_row.get('long_trades', 0) > 0:
            print(f"\n   📈 LONG: {best_row['long_trades']} trades, PF={best_row.get('long_pf', 0):.2f}, PnL={best_row.get('long_pnl', 0):.2f}%")
        if 'short_trades' in best_row and best_row.get('short_trades', 0) > 0:
            print(f"   📉 SHORT: {best_row['short_trades']} trades, PF={best_row.get('short_pf', 0):.2f}, PnL={best_row.get('short_pnl', 0):.2f}%")
        if 'multi_obj_score' in best_row:
            print(f"   🎯 Multi-Obj Score: {best_row['multi_obj_score']:.3f}")
        
        print(f"\nSaved:")
        print(f"   - {leaderboard_path}")
        print(f"   - {best_config_path}")
        
        # Top 5
        print(f"\n📊 TOP 5 CONFIGURATIONS:")
        if per_side_thresholds:
            cols = ['prob_buy', 'prob_sell', 'pivot_gate', 'score_buy', 'score_sell', 'time_stop_bars', 'min_gap_bars', 'cooldown_bars', 'trades', 'wr', 'pf', 'net_pnl']
        else:
            cols = ['prob_threshold', 'pivot_gate', 'score_threshold', 'time_stop_bars', 'min_gap_bars', 'cooldown_bars', 'trades', 'wr', 'pf', 'net_pnl']
        if 'net_pf' in valid.columns:
            cols.append('net_pf')
        if 'multi_obj_score' in valid.columns:
            cols.append('multi_obj_score')
        top5 = valid.head(5)[cols]
        print(top5.to_string(index=False))
    return best_config, best_results, leaderboard


def run_full_pipeline(
    input_csv: str,
    output_dir: str,
    sweep_mode: str = 'quick',
    cost_per_trade_pct: float = 0.0164,
    slippage_pct: float = 0.01,
    verbose: bool = True,
) -> Dict[str, Any]:
    """
    Complete post-LSTM pipeline V3.0:
    
    1. Sweep signal parameters (with costs)
    2. Generate 5_signals.csv with best config
    3. Run final backtest
    4. Save results
    
    Args:
        input_csv: Path to 4_lstm_predictions.csv
        output_dir: Directory for all outputs
        sweep_mode: 'quick' | 'extended' | 'full'
        cost_per_trade_pct: Trading cost per trade
        slippage_pct: Slippage per trade
        verbose: Print progress
    
    Returns:
        dict with best_config, backtest_results, output_paths
    """
    import os
    from datetime import datetime
    
    os.makedirs(output_dir, exist_ok=True)
    sweep_dir = os.path.join(output_dir, 'sweep')
    
    if verbose:
        print(f"\n{'#'*60}")
        print("POST-LSTM PIPELINE V3.0")
        print(f"{'#'*60}")
        print(f"Input: {input_csv}")
        print(f"Output: {output_dir}")
        print(f"Mode: {sweep_mode}")
        print(f"Costs: {cost_per_trade_pct}% + {slippage_pct}%")
    
    # Step 1: Sweep parameters
    if verbose:
        print(f"\n[1/3] SWEEPING SIGNAL PARAMETERS...")
    
    best_config, best_results, leaderboard = sweep_signals(
        input_csv=input_csv,
        output_dir=sweep_dir,
        mode=sweep_mode,
        cost_per_trade_pct=cost_per_trade_pct,
        slippage_pct=slippage_pct,
        verbose=verbose,
    )
    
    # Step 2: Generate signals with best config
    if verbose:
        print(f"\n[2/3] GENERATING 5_signals.csv WITH BEST CONFIG...")
    
    signals_path = os.path.join(output_dir, '5_signals.csv')
    policy = UnifiedPolicy(best_config)
    signals_df, diagnostics = policy.generate_and_save(input_csv, signals_path, verbose=verbose)
    
    # Step 3: Final backtest
    if verbose:
        print(f"\n[3/3] RUNNING FINAL BACKTEST...")
    
    final_results = run_backtest_with_costs(
        signals_df, 'signal', best_config,
        cost_per_trade_pct, slippage_pct
    )
    
    # Save final results
    results_path = os.path.join(output_dir, '6_backtest_results.json')
    with open(results_path, 'w') as f:
        json.dump({
            'config': best_config.to_dict(),
            'results': {k: (float(v) if isinstance(v, (np.floating, float)) else v) 
                       for k, v in final_results.items()},
            'diagnostics': {k: (float(v) if isinstance(v, (np.floating, float)) else 
                              (int(v) if isinstance(v, (np.integer, int)) else v))
                           for k, v in diagnostics.items() if k != 'config'},
            'costs': {
                'per_trade_pct': cost_per_trade_pct,
                'slippage_pct': slippage_pct,
            },
            'timestamp': datetime.now().isoformat(),
        }, f, indent=2)
    
    if verbose:
        print(f"\n{'#'*60}")
        print("PIPELINE COMPLETE")
        print(f"{'#'*60}")
        print(f"\n📊 FINAL RESULTS:")
        print(f"   Trades: {final_results['trades']}")
        print(f"   Win Rate: {final_results['wr']:.1f}%")
        print(f"   Profit Factor: {final_results['pf']}")
        print(f"   Gross PnL: {final_results['gross_pnl']:.2f}%")
        print(f"   Net PnL: {final_results['net_pnl']:.2f}% (after {cost_per_trade_pct}% + {slippage_pct}% costs)")
        print(f"\n📁 OUTPUT FILES:")
        print(f"   - {signals_path}")
        print(f"   - {results_path}")
        print(f"   - {os.path.join(sweep_dir, 'leaderboard.csv')}")
        print(f"   - {os.path.join(sweep_dir, 'best_config.json')}")
    
    return {
        'best_config': best_config,
        'results': final_results,
        'diagnostics': diagnostics,
        'leaderboard': leaderboard,
        'output_paths': {
            'signals': signals_path,
            'results': results_path,
            'sweep_dir': sweep_dir,
        }
    }


if __name__ == "__main__":
    """
    Test the unified policy on 4_lstm_predictions.csv
    """
    import sys
    import os
    sys.path.insert(0, '.')
    
    # Default input/output
    input_path = 'storage/runs/train_20251201_203800/4_lstm_predictions.csv'
    output_path = 'storage/runs/train_20251201_203800/5_signals.csv'
    
    # Check if input exists
    if not os.path.exists(input_path):
        print(f"❌ Input file not found: {input_path}")
        sys.exit(1)
    
    # Create policy with default config
    policy = UnifiedPolicy()
    
    # Generate signals
    result, diagnostics = policy.generate_and_save(input_path, output_path)
    
    # Run backtest
    print("\n" + "=" * 60)
    print("QUICK BACKTEST (Historical Winning Rules)")
    print("=" * 60)
    
    bt_result = run_quick_backtest(result, 'signal', policy.config)
    
    print(f"   Trades: {bt_result['trades']}")
    print(f"   Win Rate: {bt_result['wr']}%")
    print(f"   Profit Factor: {bt_result['pf']}")
    print(f"   Total PnL: {bt_result['total_pnl']}%")
    print(f"   Avg Bars Held: {bt_result['avg_bars_held']}")
    
    # Check targets
    print("\n" + "=" * 60)
    print("TARGET CHECK")
    print("=" * 60)
    
    if bt_result['trades'] >= 300 and bt_result['trades'] <= 2000:
        print(f"   ✅ Trade count {bt_result['trades']} in target 300-2000")
    else:
        print(f"   ❌ Trade count {bt_result['trades']} outside target 300-2000")
    
    if bt_result['pf'] >= 1.0:
        print(f"   ✅ PF {bt_result['pf']} >= 1.0 baseline")
    else:
        print(f"   ❌ PF {bt_result['pf']} < 1.0 baseline")
    
    density = diagnostics['density_pct']
    if 0.5 <= density <= 5.0:
        print(f"   ✅ Density {density:.2f}% in target 0.5-5%")
    else:
        print(f"   ❌ Density {density:.2f}% outside target 0.5-5%")
