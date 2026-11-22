#!/usr/bin/env python3
"""
================================================================================
TRADING ENGINE - Unified Bar-by-Bar Execution for Backtest & Live
================================================================================

This module provides the TradingEngine class that coordinates bar-by-bar
execution using the existing PositionManager logic. This ensures BACKTEST ↔ LIVE
parity by using a single engine for both contexts.

The TradingEngine:
1. Receives bar data with signals from upstream (LSTM/policy)
2. Delegates position decisions to PositionManager
3. Translates decisions into PositionDelta objects
4. Executes via ExecutionAdapter (backtest or live)
5. Returns unified EngineResult for downstream processing

CRITICAL: This engine does NOT modify the existing decision logic.
It only WRAPS the existing PositionManager.step() behavior.

Author: Gold Prediction System
Date: 2026-01-27
Version: 1.0
================================================================================
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from algorithm.policy.position_manager import (
    PositionManager,
    PositionConfig,
    PositionSide,
    PositionStatus,
)
from algorithm.engine.execution_adapter import (
    ExecutionAdapter,
    BacktestExecutor,
    PositionDelta,
    FillEvent,
    DeltaType,
)

from algorithm.utils.market_hours import MarketHoursConfig


@dataclass
class TradingEngineConfig:
    """
    Configuration for the TradingEngine.
    
    This wraps PositionConfig with additional engine-level settings.
    All position management parameters are delegated to PositionConfig
    to ensure consistency with existing behavior.
    """
    # Position management config (delegated to PositionManager)
    position_config: Optional[PositionConfig] = None
    
    # Cost settings (used by executor, not by position logic)
    cost_per_trade_pct: float = 0.0164
    slippage_pct: float = 0.01
    
    # Engine behavior
    emit_hold_events: bool = False  # If True, emit PositionDelta for HOLD actions

    # Event-level safety (used for event-driven strategies like v4_pivot_event)
    dedupe_on_event_id: bool = False  # If True, never open/reverse twice for the same event_id

    # Optional market-hours gating
    market_hours: Optional[MarketHoursConfig] = None
    
    @classmethod
    def from_unified_policy_config(cls, config) -> 'TradingEngineConfig':
        """Create from UnifiedPolicyConfig for compatibility."""
        pos_cfg = PositionConfig.from_unified_policy_config(config)
        return cls(
            position_config=pos_cfg,
            cost_per_trade_pct=0.0164,  # Default production value
            slippage_pct=0.01,
        )


@dataclass
class BarContext:
    """
    Context for a single bar to be processed.
    
    This is the INPUT to TradingEngine.on_bar() and contains all
    information needed to make position decisions.
    """
    price: float
    signal: int  # 1=BUY, -1=SELL, 0=HOLD
    bar_index: Optional[int] = None  # If None, auto-incremented
    score: Optional[float] = None
    atr: Optional[float] = None
    bar_timestamp: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # LSTM probabilities (for position-aware exits)
    lstm_dir_prob_1: Optional[float] = None  # next_min probability
    lstm_dir_prob_2: Optional[float] = None  # next_max probability
    lstm_pivot_prob: Optional[float] = None  # pivot probability


@dataclass
class EngineResult:
    """
    Result from processing a single bar.
    
    This is the OUTPUT of TradingEngine.on_bar() and contains
    the decision, execution details, and current state.
    """
    action: str  # 'HOLD', 'OPEN_LONG', 'OPEN_SHORT', 'CLOSE'
    delta: Optional[PositionDelta] = None
    fill: Optional[FillEvent] = None
    position: int = 0  # Current position after this bar
    position_side: Optional[str] = None  # 'LONG', 'SHORT', 'FLAT'
    bars_held: int = 0
    unrealized_pnl: Optional[float] = None
    trade_closed: Optional[Dict[str, Any]] = None
    bar_index: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize for logging/comparison."""
        return {
            'action': self.action,
            'delta': self.delta.to_dict() if self.delta else None,
            'fill': self.fill.to_dict() if self.fill else None,
            'position': self.position,
            'position_side': self.position_side,
            'bars_held': self.bars_held,
            'unrealized_pnl': round(self.unrealized_pnl, 4) if self.unrealized_pnl else None,
            'trade_closed': self.trade_closed,
            'bar_index': self.bar_index,
        }


class TradingEngine:
    """
    Unified trading engine for backtest and live execution.
    
    This engine wraps the existing PositionManager.step() logic and adds:
    - Unified interface via on_bar() method
    - ExecutionAdapter integration for fill handling
    - Event/delta emission for downstream processing
    
    CRITICAL: The decision logic is IDENTICAL to PositionManager.step().
    This wrapper ensures backtest and live use the SAME code path.
    
    Usage:
        # Create engine with backtest executor
        executor = BacktestExecutor(cost_per_trade_pct=0.0164)
        engine = TradingEngine(config=config, executor=executor)
        
        # Process bars
        for bar in bars:
            ctx = BarContext(price=bar['close'], signal=bar['signal'])
            result = engine.on_bar(ctx)
            
            if result.fill:
                print(f"Trade executed: {result.fill.to_dict()}")
    """
    
    def __init__(
        self,
        config: Optional[TradingEngineConfig] = None,
        executor: Optional[ExecutionAdapter] = None,
    ):
        """
        Initialize the trading engine.
        
        Args:
            config: Engine configuration. If None, uses defaults.
            executor: Execution adapter. If None, creates BacktestExecutor.
        """
        self.config = config or TradingEngineConfig()
        
        # Initialize position manager with position config
        pos_cfg = self.config.position_config or PositionConfig()
        self._position_manager = PositionManager(config=pos_cfg)
        
        # Initialize executor
        if executor is None:
            executor = BacktestExecutor(
                cost_per_trade_pct=self.config.cost_per_trade_pct,
                slippage_pct=self.config.slippage_pct,
            )
        self._executor = executor
        
        # Internal state
        self._bar_index = -1
        self._closed_trades: List[Dict[str, Any]] = []
        self._traded_event_ids: set[str] = set()
        self._last_session_open: Optional[bool] = None
    
    def reset(self) -> None:
        """Reset engine state for new run."""
        self._position_manager.reset()
        self._executor.reset()
        self._bar_index = -1
        self._closed_trades = []
        self._traded_event_ids = set()
        self._last_session_open = None
    
    def on_bar(self, ctx: BarContext) -> EngineResult:
        """
        Process a single bar and return the result.
        
        This is the main entry point for the engine. It:
        1. Calls PositionManager.step() to get the position decision
        2. Creates a PositionDelta from the decision
        3. Executes via ExecutionAdapter
        4. Returns unified EngineResult
        
        Args:
            ctx: Bar context with price, signal, and optional data
        
        Returns:
            EngineResult with action, delta, fill, and state
        """
        # Update bar index
        if ctx.bar_index is not None:
            self._bar_index = ctx.bar_index
        else:
            self._bar_index += 1
        
        # Get position state BEFORE step (for determining reversal and PnL)
        pos_before = self._position_manager.state.current_position
        position_before = 0
        entry_price_before = None
        if pos_before is not None and pos_before.status == PositionStatus.OPEN:
            position_before = 1 if pos_before.side == PositionSide.LONG else -1
            entry_price_before = pos_before.entry_price
        
        # Event dedupe (optional): if this event_id was already traded, disable entry/reversal.
        effective_signal = int(ctx.signal)
        event_id = None
        try:
            event_id = (ctx.metadata or {}).get('event_id')
        except Exception:
            event_id = None

        if (
            bool(getattr(self.config, 'dedupe_on_event_id', False))
            and event_id
            and position_before == 0
            and effective_signal != 0
        ):
            if str(event_id) in self._traded_event_ids:
                effective_signal = 0

        # Optional market-hours gating: block entries (and reversals) during closed hours,
        # and optionally pre-close flatten positions when near session close.
        mh = getattr(self.config, 'market_hours', None)
        if isinstance(mh, MarketHoursConfig) and bool(mh.enabled) and ctx.bar_timestamp is not None:
            session_open = bool(mh.is_open(ctx.bar_timestamp))
            if self._last_session_open is None:
                self._last_session_open = session_open

            # Pre-close: if we are within the buffer before session close, optionally exit.
            if position_before != 0 and mh.in_preclose_window(ctx.bar_timestamp):
                profit_ok = True
                if bool(mh.preclose_exit_profit_only) and entry_price_before:
                    pnl_points = (float(ctx.price) - float(entry_price_before)) * float(position_before)
                    profit_ok = pnl_points > 0

                if profit_ok:
                    # Force close before we call PositionManager.step(), and block any reversal.
                    action, trade_dict = self._position_manager.force_close(
                        price=float(ctx.price),
                        exit_reason='SESSION_PRE_CLOSE',
                        bar_ts=ctx.bar_timestamp,
                    )
                    effective_signal = 0
                else:
                    action, trade_dict = (None, None)
            else:
                action, trade_dict = (None, None)

            # If market is closed, block entries/reversals.
            if (not session_open) and bool(mh.block_entries_when_closed):
                # Broker-closed semantics: do not place orders at all.
                # - Flat: no entries
                # - In position: hold (no exits/reversals)
                if position_before == 0:
                    effective_signal = 0
                else:
                    if self.config.emit_hold_events:
                        delta = PositionDelta(
                            delta_type=DeltaType.HOLD,
                            bar_index=self._bar_index,
                            intended_price=ctx.price,
                            signal=0,
                            score=ctx.score,
                            bar_timestamp=ctx.bar_timestamp,
                            metadata=dict(ctx.metadata or {}),
                        )
                    else:
                        delta = None

                    # Compute current position state for the result (we intentionally
                    # do not call PositionManager.step() while market is closed).
                    pos_state = self._position_manager.state.current_position
                    position_int = 0
                    position_side = 'FLAT'
                    bars_held = 0
                    unrealized_pnl = None
                    if pos_state is not None and pos_state.status == PositionStatus.OPEN:
                        position_int = 1 if pos_state.side == PositionSide.LONG else -1
                        position_side = pos_state.side.value
                        bars_held = pos_state.bars_held
                        unrealized_pnl = pos_state.pnl_unrealized

                    return EngineResult(
                        action='HOLD',
                        delta=delta,
                        fill=None,
                        position=position_int,
                        position_side=position_side,
                        bars_held=bars_held,
                        unrealized_pnl=unrealized_pnl,
                        trade_closed=None,
                        bar_index=self._bar_index,
                    )

            self._last_session_open = session_open
        else:
            action, trade_dict = (None, None)

        # Call PositionManager.step() (unless we already force-closed via preclose)
        if action is None:
            action, trade_dict = self._position_manager.step(
                price=ctx.price,
                signal=effective_signal,
                score=ctx.score,
                atr=ctx.atr,
                bar_ts=ctx.bar_timestamp,
            )
        
        # Get current position state AFTER step (single source of truth)
        pos_state = self._position_manager.state.current_position
        position_int = 0
        position_side = 'FLAT'
        bars_held = 0
        unrealized_pnl = None
        
        if pos_state is not None and pos_state.status == PositionStatus.OPEN:
            position_int = 1 if pos_state.side == PositionSide.LONG else -1
            position_side = pos_state.side.value
            bars_held = pos_state.bars_held
            unrealized_pnl = pos_state.pnl_unrealized
        
        # Create PositionDelta
        delta = None
        fill = None
        
        if action == 'OPEN_LONG':
            delta = PositionDelta(
                delta_type=DeltaType.OPEN_LONG,
                bar_index=self._bar_index,
                intended_price=ctx.price,
                signal=effective_signal,
                score=ctx.score,
                bar_timestamp=ctx.bar_timestamp,
                metadata=dict(ctx.metadata or {}),
            )
            
        elif action == 'OPEN_SHORT':
            delta = PositionDelta(
                delta_type=DeltaType.OPEN_SHORT,
                bar_index=self._bar_index,
                intended_price=ctx.price,
                signal=effective_signal,
                score=ctx.score,
                bar_timestamp=ctx.bar_timestamp,
                metadata=dict(ctx.metadata or {}),
            )
            
        elif action == 'CLOSE':
            # Determine if this is a reversal (new position opened immediately after close)
            exit_reason = trade_dict.get('exit_reason') if trade_dict else None
            
            # Check if we're reversing: position_before != 0 and now we have a new position
            if position_before != 0 and position_int != 0:
                # Reversal: close + immediate open
                if position_before == 1:
                    delta_type = DeltaType.REVERSE_SHORT
                else:
                    delta_type = DeltaType.REVERSE_LONG
            else:
                delta_type = DeltaType.CLOSE
            
            delta = PositionDelta(
                delta_type=delta_type,
                bar_index=self._bar_index,
                intended_price=ctx.price,
                signal=effective_signal,
                score=ctx.score,
                exit_reason=exit_reason,
                bar_timestamp=ctx.bar_timestamp,
                metadata=dict(ctx.metadata or {}),
            )
            
            # Execute close
            fill = self._executor.execute(
                delta=delta,
                entry_price=entry_price_before,
                position=position_before,
            )
            
            # Track closed trade
            if trade_dict:
                self._closed_trades.append(trade_dict)
        
        elif action == 'HOLD' and self.config.emit_hold_events:
            delta = PositionDelta(
                delta_type=DeltaType.HOLD,
                bar_index=self._bar_index,
                intended_price=ctx.price,
                signal=effective_signal,
                score=ctx.score,
                bar_timestamp=ctx.bar_timestamp,
                metadata=dict(ctx.metadata or {}),
            )
        
        # Execute opens (no PnL calculation needed)
        if delta is not None and delta.delta_type in (DeltaType.OPEN_LONG, DeltaType.OPEN_SHORT):
            fill = self._executor.execute(
                delta=delta,
                entry_price=None,
                position=0,
            )

        # Mark traded event_id for any entry/reversal (after execution step is decided)
        if (
            bool(getattr(self.config, 'dedupe_on_event_id', False))
            and event_id
            and delta is not None
            and delta.delta_type in (DeltaType.OPEN_LONG, DeltaType.OPEN_SHORT, DeltaType.REVERSE_LONG, DeltaType.REVERSE_SHORT)
        ):
            self._traded_event_ids.add(str(event_id))
        
        return EngineResult(
            action=action,
            delta=delta,
            fill=fill,
            position=position_int,
            position_side=position_side,
            bars_held=bars_held,
            unrealized_pnl=unrealized_pnl,
            trade_closed=trade_dict,
            bar_index=self._bar_index,
        )
    
    def get_closed_trades(self) -> List[Dict[str, Any]]:
        """Get all closed trades."""
        return self._closed_trades.copy()
    
    def get_position_manager(self) -> PositionManager:
        """Get the underlying PositionManager for metrics."""
        return self._position_manager
    
    def get_executor(self) -> ExecutionAdapter:
        """Get the underlying ExecutionAdapter."""
        return self._executor

    def get_traded_event_ids(self) -> List[str]:
        """Get the set of traded event_ids (only populated when dedupe_on_event_id=True)."""
        return sorted(self._traded_event_ids)
    
    def compute_metrics(self) -> Dict[str, Any]:
        """
        Compute backtest metrics from closed trades.
        
        This delegates to PositionManager.compute_metrics() to ensure
        consistent metric calculation.
        """
        return self._position_manager.compute_metrics()


def run_backtest_with_engine(
    df,
    signal_col: str = 'signal',
    config: Optional[TradingEngineConfig] = None,
    cost_per_trade_pct: float = 0.0164,
    slippage_pct: float = 0.01,
    force_close_last: bool = True,
) -> Dict[str, Any]:
    """
    Run a backtest using the unified TradingEngine.
    
    This function provides the same interface as run_backtest_with_costs()
    in unified_policy.py but uses the TradingEngine internally.
    
    Args:
        df: DataFrame with signals and close prices
        signal_col: Column name for signals
        config: Engine configuration
        cost_per_trade_pct: Fixed cost per trade (percentage)
        slippage_pct: Slippage per trade (percentage)
        force_close_last: If True, force-close any open position at end of data
    
    Returns:
        dict with metrics matching run_backtest_with_costs() output
    """
    import pandas as pd
    import numpy as np
    
    if df is None or len(df) == 0:
        return {
            'trades': 0, 'wins': 0, 'losses': 0,
            'pf': 0.0, 'wr': 0.0, 'total_pnl': 0.0, 'net_pnl': 0.0,
        }
    
    # Create executor
    executor = BacktestExecutor(
        cost_per_trade_pct=cost_per_trade_pct,
        slippage_pct=slippage_pct,
    )
    
    # Create engine
    engine = TradingEngine(config=config, executor=executor)
    
    # Extract data
    close = df['close'].values.astype(float)
    signals = df[signal_col].values.astype(int)
    scores = df['score'].values.astype(float) if 'score' in df.columns else None
    atr = df['atr'].values.astype(float) if 'atr' in df.columns else None
    timestamps = None
    if 'timestamp' in df.columns:
        try:
            ts = pd.to_datetime(df['timestamp'], errors='coerce', utc=True)
            # Convert to Python datetimes (tz-aware) for MarketHoursConfig
            timestamps = np.array(pd.DatetimeIndex(ts).to_pydatetime(), dtype=object)
        except Exception:
            timestamps = None
    
    # Process bars
    for i in range(len(df)):
        ctx = BarContext(
            price=close[i],
            signal=int(signals[i]),
            bar_index=i,
            score=float(scores[i]) if scores is not None else None,
            atr=float(atr[i]) if atr is not None else None,
            bar_timestamp=(timestamps[i] if timestamps is not None else None),
        )
        engine.on_bar(ctx)
    
    # Force-close any open position at end of data (matches run_backtest_with_costs behavior)
    if force_close_last:
        pm = engine.get_position_manager()
        pos_state = pm.state.current_position
        if pos_state is not None and pos_state.status == PositionStatus.OPEN:
            last_price = close[-1]
            pm.force_close(price=last_price, exit_reason='FORCE_CLOSE_END')
    
    # Compute base metrics (gross, before costs)
    metrics = engine.compute_metrics()

    # Derive per-trade net metrics (PF/WR) and per-side stats.
    pm = engine.get_position_manager()
    closed = []
    try:
        closed = pm.get_closed_trades()
    except Exception:
        closed = []

    cost_per_trade = float(cost_per_trade_pct + slippage_pct)
    num_trades = int(metrics.get('trades', 0) or 0)
    total_cost = num_trades * cost_per_trade

    metrics['gross_pnl'] = metrics.get('total_pnl', 0.0)
    metrics['total_cost'] = round(total_cost, 2)
    metrics['net_pnl'] = round(metrics.get('total_pnl', 0.0) - total_cost, 2)

    # Bars-held distribution (for parity with unified_policy backtests)
    try:
        held = np.asarray([int(t.get('bars_held', 0) or 0) for t in closed], dtype=float)
        if len(held) > 0:
            metrics['median_bars_held'] = float(np.median(held))
            metrics['p95_bars_held'] = float(np.percentile(held, 95))
            metrics['max_bars_held'] = int(np.max(held))
        else:
            metrics['median_bars_held'] = 0.0
            metrics['p95_bars_held'] = 0.0
            metrics['max_bars_held'] = 0
    except Exception:
        metrics.setdefault('median_bars_held', 0.0)
        metrics.setdefault('p95_bars_held', 0.0)
        metrics.setdefault('max_bars_held', 0)

    # Net PF/WR using per-trade net pnl (pnl_pct - cost_per_trade)
    if closed and len(closed) > 0:
        pnls = np.asarray([float(t.get('pnl_pct', 0.0) or 0.0) for t in closed], dtype=float)
        net = pnls - cost_per_trade
        wins = net[net > 0]
        losses = net[net < 0]
        win_sum = float(wins.sum()) if len(wins) > 0 else 0.0
        loss_sum = float(np.abs(losses.sum())) if len(losses) > 0 else 0.0
        net_pf = (win_sum / loss_sum) if loss_sum > 0 else (float('inf') if win_sum > 0 else 0.0)
        net_wr = (len(wins) / len(net) * 100.0) if len(net) > 0 else 0.0
        metrics['net_pf'] = round(float(net_pf), 2) if np.isfinite(net_pf) else float('inf')
        metrics['net_wr'] = round(float(net_wr), 1)
    else:
        metrics['net_pf'] = 0.0
        metrics['net_wr'] = 0.0

    # Per-side PFs and counts (gross, consistent with PositionManager)
    try:
        longs = [t for t in closed if str(t.get('side')) == 'LONG']
        shorts = [t for t in closed if str(t.get('side')) == 'SHORT']

        def _side_pf(trs):
            if not trs:
                return 0.0
            arr = np.asarray([float(t.get('pnl_pct', 0.0) or 0.0) for t in trs], dtype=float)
            w = float(arr[arr > 0].sum())
            l = float(np.abs(arr[arr < 0].sum()))
            if l <= 0:
                return float('inf') if w > 0 else 0.0
            return round(w / l, 2)

        metrics['long_trades'] = int(len(longs))
        metrics['short_trades'] = int(len(shorts))
        metrics['long_pnl'] = round(float(sum(float(t.get('pnl_pct', 0.0) or 0.0) for t in longs)), 2)
        metrics['short_pnl'] = round(float(sum(float(t.get('pnl_pct', 0.0) or 0.0) for t in shorts)), 2)
        metrics['long_pf'] = _side_pf(longs)
        metrics['short_pf'] = _side_pf(shorts)
    except Exception:
        # Keep whatever engine metrics already provided
        pass

    return metrics


def create_engine_from_unified_config(
    unified_config,
    executor: Optional[ExecutionAdapter] = None,
    cost_per_trade_pct: float = 0.0164,
    slippage_pct: float = 0.01,
) -> TradingEngine:
    """
    Create a TradingEngine from a UnifiedPolicyConfig.
    
    This is a convenience function for integrating with existing code
    that uses UnifiedPolicyConfig (e.g., gold_live.py).
    
    Args:
        unified_config: UnifiedPolicyConfig instance
        executor: Optional ExecutionAdapter (defaults to BacktestExecutor)
        cost_per_trade_pct: Cost per trade (for default executor)
        slippage_pct: Slippage per trade (for default executor)
    
    Returns:
        Configured TradingEngine instance
    """
    engine_config = TradingEngineConfig.from_unified_policy_config(unified_config)
    engine_config.cost_per_trade_pct = cost_per_trade_pct
    engine_config.slippage_pct = slippage_pct
    
    if executor is None:
        executor = BacktestExecutor(
            cost_per_trade_pct=cost_per_trade_pct,
            slippage_pct=slippage_pct,
        )
    
    return TradingEngine(config=engine_config, executor=executor)
