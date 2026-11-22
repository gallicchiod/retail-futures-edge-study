#!/usr/bin/env python3
"""
================================================================================
POSITION MANAGER - Single Source of Truth for Position Logic
================================================================================

This module provides a SHARED position management implementation used by BOTH:
1. Backtest engine (historical simulation)
2. Live engine (real-time trading)
3. Mobile app feed (state display)

CRITICAL: This ensures BACKTEST ↔ LIVE PARITY.

Exit rules applied identically in all contexts:
- time_stop: Maximum bars to hold position
- stop_loss / take_profit: ATR-based risk management
- cooldown: Bars to wait after exit before new entry
- min_gap: Minimum bars between signals
- no-overlap: Only one position at a time

Event types for mobile feed:
- OPEN: Position opened
- UPDATE: Position state updated (price, unrealized PnL)
- CLOSE: Position closed with realized PnL

Author: Gold Prediction System
Date: 2026-01-23
Version: 1.0
================================================================================
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

import numpy as np


class PositionStatus(str, Enum):
    """Position status for mobile app feed."""
    OPEN = "OPEN"
    CLOSED = "CLOSED"


class PositionSide(str, Enum):
    """Position side."""
    LONG = "LONG"
    SHORT = "SHORT"
    FLAT = "FLAT"


class PositionEventType(str, Enum):
    """Event types for mobile app event stream."""
    OPEN = "OPEN"
    UPDATE = "UPDATE"
    CLOSE = "CLOSE"


@dataclass
class PositionConfig:
    """
    Configuration for position management - V3 canonical parameters.
    
    These parameters MUST match UnifiedPolicyConfig defaults for backtest/live parity.
    """
    # === EXIT RULES ===
    time_stop_bars: int = 50            # Maximum bars to hold position
    time_stop_bars_buy: Optional[int] = None   # Override for LONG positions
    time_stop_bars_sell: Optional[int] = None  # Override for SHORT positions
    
    min_hold_bars: int = 10             # Minimum bars before exit allowed
    min_hold_bars_buy: Optional[int] = None   # Override for LONG positions
    min_hold_bars_sell: Optional[int] = None  # Override for SHORT positions
    
    cooldown_bars: int = 3              # Bars to wait after exit
    cooldown_bars_buy: Optional[int] = None   # Override after LONG closes
    cooldown_bars_sell: Optional[int] = None  # Override after SHORT closes
    
    exit_on_opposite: bool = True       # Exit when opposite signal
    exit_on_opposite_confirm_bars: int = 1  # Bars to confirm opposite
    exit_on_opposite_min_abs_score: float = 0.0  # Min score for opposite exit
    
    reverse_on_opposite: bool = True    # Reverse into new position on opposite exit
    enforce_alternation: bool = False   # Force BUY→SELL→BUY pattern
    
    # === ATR-BASED RISK MANAGEMENT (optional) ===
    stop_loss_atr_mult: Optional[float] = None
    take_profit_atr_mult: Optional[float] = None
    trailing_stop_atr_mult: Optional[float] = None
    trailing_start_atr_mult: float = 0.0
    time_stop_skip_if_profitable: bool = False  # Skip TIME_STOP when position is in profit (extend to 2x)
    
    def get_effective_time_stop(self, side: int) -> int:
        """Get time stop for specific side (1=LONG, -1=SHORT)."""
        if side == 1 and self.time_stop_bars_buy is not None:
            return int(self.time_stop_bars_buy)
        if side == -1 and self.time_stop_bars_sell is not None:
            return int(self.time_stop_bars_sell)
        return int(self.time_stop_bars)
    
    def get_effective_min_hold(self, side: int) -> int:
        """Get min hold for specific side (1=LONG, -1=SHORT)."""
        if side == 1 and self.min_hold_bars_buy is not None:
            return int(self.min_hold_bars_buy)
        if side == -1 and self.min_hold_bars_sell is not None:
            return int(self.min_hold_bars_sell)
        return int(self.min_hold_bars)
    
    def get_effective_cooldown(self, last_direction: int) -> int:
        """Get cooldown based on last trade direction (1=LONG, -1=SHORT)."""
        if last_direction == 1 and self.cooldown_bars_buy is not None:
            return int(self.cooldown_bars_buy)
        if last_direction == -1 and self.cooldown_bars_sell is not None:
            return int(self.cooldown_bars_sell)
        return int(self.cooldown_bars)
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize to dict."""
        return asdict(self)
    
    @classmethod
    def from_unified_policy_config(cls, config) -> 'PositionConfig':
        """Create from UnifiedPolicyConfig for parity."""

        def _int_default(val: Any, default: int) -> int:
            return int(default) if val is None else int(val)

        def _float_default(val: Any, default: float) -> float:
            return float(default) if val is None else float(val)

        return cls(
            time_stop_bars=_int_default(getattr(config, 'time_stop_bars', 50), 50),
            time_stop_bars_buy=getattr(config, 'time_stop_bars_buy', None),
            time_stop_bars_sell=getattr(config, 'time_stop_bars_sell', None),
            min_hold_bars=_int_default(getattr(config, 'min_hold_bars', 10), 10),
            min_hold_bars_buy=getattr(config, 'min_hold_bars_buy', None),
            min_hold_bars_sell=getattr(config, 'min_hold_bars_sell', None),
            cooldown_bars=_int_default(getattr(config, 'cooldown_bars', 3), 3),
            cooldown_bars_buy=getattr(config, 'cooldown_bars_buy', None),
            cooldown_bars_sell=getattr(config, 'cooldown_bars_sell', None),
            exit_on_opposite=bool(getattr(config, 'exit_on_opposite', True)),
            exit_on_opposite_confirm_bars=_int_default(getattr(config, 'exit_on_opposite_confirm_bars', 1), 1),
            exit_on_opposite_min_abs_score=_float_default(getattr(config, 'exit_on_opposite_min_abs_score', 0.0), 0.0),
            reverse_on_opposite=bool(getattr(config, 'reverse_on_opposite', True)),
            enforce_alternation=bool(getattr(config, 'enforce_alternation', False)),
            stop_loss_atr_mult=getattr(config, 'stop_loss_atr_mult', None),
            take_profit_atr_mult=getattr(config, 'take_profit_atr_mult', None),
            trailing_stop_atr_mult=getattr(config, 'trailing_stop_atr_mult', None),
            trailing_start_atr_mult=_float_default(getattr(config, 'trailing_start_atr_mult', 0.0), 0.0),
            time_stop_skip_if_profitable=bool(getattr(config, 'time_stop_skip_if_profitable', False)),
        )


@dataclass
class Position:
    """
    Position state - deterministic structure for mobile app.
    
    This is the SINGLE SOURCE OF TRUTH for position state.
    Mobile app receives this directly, no inference needed.
    """
    position_id: str                    # Unique identifier
    side: PositionSide                  # LONG, SHORT, or FLAT
    status: PositionStatus              # OPEN or CLOSED
    entry_price: float
    entry_time: Optional[datetime]
    entry_bar_index: int
    exit_price: Optional[float] = None
    exit_time: Optional[datetime] = None
    exit_bar_index: Optional[int] = None
    exit_reason: Optional[str] = None
    pnl_realized: float = 0.0
    pnl_unrealized: float = 0.0
    pnl_pct: float = 0.0
    bars_held: int = 0
    current_price: float = 0.0
    best_pnl_points: float = 0.0       # For trailing stop / MFE tracking
    worst_pnl_points: float = 0.0      # For MAE tracking (most negative unrealised PnL)
    opposite_count: int = 0             # For opposite signal confirmation
    # ── Causal timestamp chain ────────────────────────────────────────────────
    signal_emit_time: Optional[datetime] = None  # Bar when policy emitted the signal
    pivot_time: Optional[str] = None             # LSTM pivot detection timestamp
    pivot_confirm_time: Optional[str] = None     # Pivot confirmation timestamp
    # ── Excursion metrics (set at close) ─────────────────────────────────────
    mae_pct: float = 0.0   # Maximum Adverse Excursion (always ≥ 0, worst unrealised loss %)
    mfe_pct: float = 0.0   # Maximum Favorable Excursion (always ≥ 0, best unrealised gain %)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize for JSON/mobile feed."""
        return {
            'position_id': self.position_id,
            'side': self.side.value,
            'status': self.status.value,
            'entry_price': round(self.entry_price, 2),
            'entry_time': self.entry_time.isoformat() if self.entry_time else None,
            'entry_bar_index': self.entry_bar_index,
            'exit_price': round(self.exit_price, 2) if self.exit_price else None,
            'exit_time': self.exit_time.isoformat() if self.exit_time else None,
            'exit_bar_index': self.exit_bar_index,
            'exit_reason': self.exit_reason,
            'pnl_realized': round(self.pnl_realized, 4),
            'pnl_unrealized': round(self.pnl_unrealized, 4),
            'pnl_pct': round(self.pnl_pct, 4),
            'bars_held': self.bars_held,
            'current_price': round(self.current_price, 2),
            # Causal timestamp chain
            'signal_emit_time': self.signal_emit_time.isoformat() if self.signal_emit_time else None,
            'pivot_time': self.pivot_time,
            'pivot_confirm_time': self.pivot_confirm_time,
            # Excursion metrics
            'mae_pct': round(self.mae_pct, 4),
            'mfe_pct': round(self.mfe_pct, 4),
        }

    @classmethod
    def create_new(
        cls,
        side: PositionSide,
        entry_price: float,
        entry_time: Optional[datetime],
        entry_bar_index: int,
        signal_emit_time: Optional[datetime] = None,
        pivot_time: Optional[str] = None,
        pivot_confirm_time: Optional[str] = None,
    ) -> 'Position':
        """Create a new open position."""
        return cls(
            position_id=str(uuid4())[:8],
            side=side,
            status=PositionStatus.OPEN,
            entry_price=entry_price,
            entry_time=entry_time,
            entry_bar_index=entry_bar_index,
            current_price=entry_price,
            signal_emit_time=signal_emit_time,
            pivot_time=pivot_time,
            pivot_confirm_time=pivot_confirm_time,
        )


@dataclass
class PositionEvent:
    """
    Event for mobile app stream.
    
    Instead of snapshots, mobile app receives events:
    - OPEN: Position opened
    - UPDATE: Position state updated  
    - CLOSE: Position closed
    
    UI only needs to visualize, not calculate.
    """
    event_type: PositionEventType
    position: Position
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize for JSON/mobile feed."""
        return {
            'event_type': self.event_type.value,
            'timestamp': self.timestamp.isoformat(),
            'position': self.position.to_dict(),
        }


@dataclass 
class PositionManagerState:
    """
    State for position management - SINGLE SOURCE OF TRUTH.
    
    Used by both backtest and live engines.
    """
    bar_index: int = -1
    current_position: Optional[Position] = None
    last_exit_bar_index: Optional[int] = None
    last_trade_direction: int = 0  # 1=LONG, -1=SHORT, 0=none
    closed_trades: List[Position] = field(default_factory=list)
    events: List[PositionEvent] = field(default_factory=list)


class PositionManager:
    """
    SINGLE SOURCE OF TRUTH for position management.
    
    Used by:
    - Backtest engine (run_quick_backtest, run_backtest_with_costs)
    - Live engine (GoldLiveSystem._unified_live_exec_step)
    - Mobile feed generation
    
    Ensures BACKTEST ↔ LIVE PARITY by using identical logic everywhere.
    """
    
    def __init__(self, config: Optional[PositionConfig] = None):
        """Initialize position manager with config."""
        self.config = config or PositionConfig()
        self.state = PositionManagerState()
        self._event_callbacks: List[callable] = []
    
    def register_event_callback(self, callback: callable) -> None:
        """Register callback for position events (for mobile feed)."""
        self._event_callbacks.append(callback)
    
    def _emit_event(self, event: PositionEvent) -> None:
        """Emit position event to all registered callbacks."""
        self.state.events.append(event)
        for callback in self._event_callbacks:
            try:
                callback(event)
            except Exception:
                pass
    
    def reset(self) -> None:
        """Reset state (for new backtest run)."""
        self.state = PositionManagerState()
    
    def get_position_state(self) -> Optional[Dict[str, Any]]:
        """Get current position state for mobile app."""
        if self.state.current_position is None:
            return None
        return self.state.current_position.to_dict()
    
    def get_events(self) -> List[Dict[str, Any]]:
        """Get all events for mobile feed."""
        return [e.to_dict() for e in self.state.events]
    
    def step(
        self,
        *,
        price: float,
        signal: int,  # 1=BUY, -1=SELL, 0=HOLD
        score: Optional[float] = None,
        atr: Optional[float] = None,
        bar_ts: Optional[datetime] = None,
    ) -> Tuple[str, Optional[Dict[str, Any]]]:
        """
        Process one bar and return decision.
        
        This is the CORE LOGIC used by both backtest and live.
        
        Args:
            price: Current close price
            signal: Signal from policy (1=BUY, -1=SELL, 0=HOLD)
            score: Signal score (optional, for opposite exit filtering)
            atr: ATR value (optional, for ATR-based exits)
            bar_ts: Bar timestamp
        
        Returns:
            Tuple of (action, trade_dict):
            - action: 'HOLD' | 'OPEN_LONG' | 'OPEN_SHORT' | 'CLOSE'
            - trade_dict: Closed trade info if action='CLOSE', else None
        """
        cfg = self.config
        st = self.state
        st.bar_index += 1
        
        pos = st.current_position
        
        # FLAT: Look for entry
        if pos is None:
            if signal == 0:
                return ('HOLD', None)
            
            # Check cooldown
            effective_cooldown = cfg.get_effective_cooldown(st.last_trade_direction)
            if st.last_exit_bar_index is not None:
                if st.bar_index - st.last_exit_bar_index < effective_cooldown:
                    return ('HOLD', None)
            
            # Check alternation
            if cfg.enforce_alternation and st.last_trade_direction == signal:
                return ('HOLD', None)
            
            # Open position
            side = PositionSide.LONG if signal == 1 else PositionSide.SHORT
            new_pos = Position.create_new(
                side=side,
                entry_price=price,
                entry_time=bar_ts,
                entry_bar_index=st.bar_index,
            )
            st.current_position = new_pos
            
            # Emit OPEN event
            event = PositionEvent(
                event_type=PositionEventType.OPEN,
                position=new_pos,
            )
            self._emit_event(event)
            
            action = 'OPEN_LONG' if signal == 1 else 'OPEN_SHORT'
            return (action, None)
        
        # IN POSITION: Update and check exits
        pos.bars_held = st.bar_index - pos.entry_bar_index
        pos.current_price = price
        
        # Calculate unrealized PnL
        position_int = 1 if pos.side == PositionSide.LONG else -1
        pnl_points = (price - pos.entry_price) * position_int
        pos.pnl_unrealized = pnl_points
        pos.pnl_pct = (pnl_points / pos.entry_price * 100) if pos.entry_price > 0 else 0.0
        pos.best_pnl_points = max(pos.best_pnl_points, pnl_points)
        pos.worst_pnl_points = min(pos.worst_pnl_points, pnl_points)  # MAE tracking
        
        effective_time_stop = cfg.get_effective_time_stop(position_int)
        effective_min_hold = cfg.get_effective_min_hold(position_int)
        
        should_exit = False
        exit_reason = None
        reverse_after_exit = False
        
        # Time stop — skip exit when position is in profit (extend to 2x)
        if effective_time_stop > 0 and pos.bars_held >= effective_time_stop:
            if cfg.time_stop_skip_if_profitable and pos.pnl_pct > 0:
                # Profitable position: extend to 2x time_stop; still hard-cap there
                if pos.bars_held >= effective_time_stop * 2:
                    should_exit = True
                    exit_reason = 'TIME_STOP'
            else:
                should_exit = True
                exit_reason = 'TIME_STOP'
        
        # ATR-based risk management
        if not should_exit and atr is not None and atr > 0 and pos.entry_price > 0:
            if cfg.stop_loss_atr_mult is not None:
                sl_points = -cfg.stop_loss_atr_mult * atr
                if pnl_points <= sl_points:
                    should_exit = True
                    exit_reason = 'STOP_LOSS'
            
            if not should_exit and cfg.take_profit_atr_mult is not None:
                tp_points = cfg.take_profit_atr_mult * atr
                if pnl_points >= tp_points:
                    should_exit = True
                    exit_reason = 'TAKE_PROFIT'
            
            if not should_exit and cfg.trailing_stop_atr_mult is not None:
                start_points = cfg.trailing_start_atr_mult * atr
                trail_dist = cfg.trailing_stop_atr_mult * atr
                if pos.best_pnl_points >= start_points and (pos.best_pnl_points - pnl_points) >= trail_dist:
                    should_exit = True
                    exit_reason = 'TRAILING_STOP'
        
        # Exit on opposite signal
        if not should_exit and cfg.exit_on_opposite and pos.bars_held >= effective_min_hold:
            if signal == -position_int:
                pos.opposite_count += 1
            else:
                pos.opposite_count = 0
            
            score_ok = True
            if cfg.exit_on_opposite_min_abs_score > 0:
                if score is None:
                    score_ok = False
                else:
                    score_ok = abs(score) >= cfg.exit_on_opposite_min_abs_score
            
            confirm_bars = max(1, cfg.exit_on_opposite_confirm_bars)
            if pos.opposite_count >= confirm_bars and score_ok:
                should_exit = True
                exit_reason = 'OPPOSITE_SIGNAL'
                reverse_after_exit = cfg.reverse_on_opposite
        
        if not should_exit:
            # Emit UPDATE event (periodic position updates)
            event = PositionEvent(
                event_type=PositionEventType.UPDATE,
                position=pos,
            )
            self._emit_event(event)
            return ('HOLD', None)
        
        # Close position
        pos.exit_price = price
        pos.exit_time = bar_ts
        pos.exit_bar_index = st.bar_index
        pos.exit_reason = exit_reason
        pos.status = PositionStatus.CLOSED
        pos.pnl_realized = pnl_points
        pos.pnl_pct = (pnl_points / pos.entry_price * 100) if pos.entry_price > 0 else 0.0
        # Finalise excursion metrics:
        #   worst_pnl_points stores the algebraic minimum of unrealised PnL (negative = loss).
        #   MAE = magnitude of worst adverse move (always ≥ 0) = -worst_pnl_points if negative.
        #   MFE = magnitude of best favourable move (always ≥ 0) = best_pnl_points if positive.
        if pos.entry_price > 0:
            pos.mae_pct = max(0.0, -pos.worst_pnl_points / pos.entry_price * 100)
            pos.mfe_pct = max(0.0, pos.best_pnl_points / pos.entry_price * 100)
        else:
            pos.mae_pct = 0.0
            pos.mfe_pct = 0.0
        
        # Save closed trade
        st.closed_trades.append(pos)
        trade_dict = pos.to_dict()
        
        # Emit CLOSE event
        event = PositionEvent(
            event_type=PositionEventType.CLOSE,
            position=pos,
        )
        self._emit_event(event)
        
        # Update state
        st.last_exit_bar_index = st.bar_index
        st.last_trade_direction = position_int
        
        # Handle reversal
        # V2 FIX: respect cooldown even on reverse — log reason when bypass is blocked.
        if reverse_after_exit and signal != 0:
            effective_cooldown = cfg.get_effective_cooldown(position_int)
            cooldown_ok = True
            if effective_cooldown > 0 and st.last_exit_bar_index is not None:
                bars_since_exit = st.bar_index - st.last_exit_bar_index
                if bars_since_exit < effective_cooldown:
                    cooldown_ok = False
            if cooldown_ok:
                side = PositionSide.LONG if signal == 1 else PositionSide.SHORT
                new_pos = Position.create_new(
                    side=side,
                    entry_price=price,
                    entry_time=bar_ts,
                    entry_bar_index=st.bar_index,
                )
                st.current_position = new_pos
                
                # Emit OPEN event for new position
                event = PositionEvent(
                    event_type=PositionEventType.OPEN,
                    position=new_pos,
                )
                self._emit_event(event)
            else:
                # Reversal blocked by cooldown — go flat instead
                st.current_position = None
        else:
            st.current_position = None
        
        return ('CLOSE', trade_dict)
    
    def force_close(
        self,
        *,
        price: float,
        exit_reason: str = 'FORCE_CLOSE_END',
        bar_ts: Optional[datetime] = None,
    ) -> Tuple[str, Optional[Dict[str, Any]]]:
        """
        Force-close any open position.
        
        This is used at the end of backtest data to close any remaining position.
        Matches the behavior of run_backtest_with_costs() force-close logic.
        
        Args:
            price: Exit price
            exit_reason: Reason for force close
            bar_ts: Exit timestamp
        
        Returns:
            Tuple of (action, trade_dict):
            - action: 'CLOSE' if position was closed, 'HOLD' if no position
            - trade_dict: Closed trade info if action='CLOSE', else None
        """
        st = self.state
        pos = st.current_position
        
        if pos is None or pos.status != PositionStatus.OPEN:
            return ('HOLD', None)
        
        # Calculate PnL
        position_int = 1 if pos.side == PositionSide.LONG else -1
        pnl_points = (price - pos.entry_price) * position_int
        pnl_pct = (pnl_points / pos.entry_price * 100) if pos.entry_price > 0 else 0.0
        
        # Close position
        pos.exit_price = price
        pos.exit_time = bar_ts
        pos.exit_bar_index = st.bar_index
        pos.exit_reason = exit_reason
        pos.status = PositionStatus.CLOSED
        pos.pnl_realized = pnl_points
        pos.pnl_pct = pnl_pct
        # Finalise excursion metrics
        if pos.entry_price > 0:
            pos.mae_pct = max(0.0, -pos.worst_pnl_points / pos.entry_price * 100)
            pos.mfe_pct = max(0.0, pos.best_pnl_points / pos.entry_price * 100)
        else:
            pos.mae_pct = 0.0
            pos.mfe_pct = 0.0
        
        # Save closed trade
        st.closed_trades.append(pos)
        trade_dict = pos.to_dict()
        
        # Emit CLOSE event
        event = PositionEvent(
            event_type=PositionEventType.CLOSE,
            position=pos,
        )
        self._emit_event(event)
        
        # Update state
        st.last_exit_bar_index = st.bar_index
        st.last_trade_direction = position_int
        st.current_position = None
        
        return ('CLOSE', trade_dict)
    
    def get_closed_trades(self) -> List[Dict[str, Any]]:
        """Get all closed trades."""
        return [t.to_dict() for t in self.state.closed_trades]
    
    def compute_metrics(self) -> Dict[str, Any]:
        """Compute backtest metrics from closed trades."""
        trades = self.state.closed_trades
        if len(trades) == 0:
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
                'long_trades': 0,
                'short_trades': 0,
                'long_pnl': 0.0,
                'short_pnl': 0.0,
            }
        
        pnls = [t.pnl_pct for t in trades]
        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p < 0]
        
        gross_win = sum(wins) if wins else 0.0
        gross_loss = abs(sum(losses)) if losses else 0.0
        
        pf = gross_win / gross_loss if gross_loss > 0 else float('inf')
        wr = len(wins) / len(trades) * 100
        
        long_trades = [t for t in trades if t.side == PositionSide.LONG]
        short_trades = [t for t in trades if t.side == PositionSide.SHORT]
        
        return {
            'trades': len(trades),
            'wins': len(wins),
            'losses': len(losses),
            'pf': round(pf, 2) if np.isfinite(pf) else float('inf'),
            'wr': round(wr, 1),
            'total_pnl': round(sum(pnls), 2),
            'avg_win': round(gross_win / len(wins), 2) if wins else 0.0,
            'avg_loss': round(gross_loss / len(losses), 2) if losses else 0.0,
            'avg_bars_held': round(np.mean([t.bars_held for t in trades]), 1),
            'long_trades': len(long_trades),
            'short_trades': len(short_trades),
            'long_pnl': round(sum(t.pnl_pct for t in long_trades), 2),
            'short_pnl': round(sum(t.pnl_pct for t in short_trades), 2),
        }


def generate_diagnostic_json(
    signals_df,
    config: Optional[PositionConfig] = None,
    cost_per_trade_pct: float = 0.0,
    slippage_pct: float = 0.0,
) -> Dict[str, Any]:
    """
    Generate structured diagnostics for signals.
    
    Output format (required by task spec):
    {
        "signals_total": N,
        "buy": B,
        "sell": S,
        "density_pct": X,
        "long_pf": Y,
        "short_pf": Z
    }
    """
    import pandas as pd
    
    if signals_df is None or len(signals_df) == 0:
        return {
            "signals_total": 0,
            "buy": 0,
            "sell": 0,
            "density_pct": 0.0,
            "long_pf": 0.0,
            "short_pf": 0.0,
            "validation_passed": False,
            "validation_errors": ["No signals data provided"],
        }
    
    sig = signals_df['signal'].astype(int).values if 'signal' in signals_df.columns else []
    
    n_buy = int((sig == 1).sum())
    n_sell = int((sig == -1).sum())
    n_total = n_buy + n_sell
    density_pct = float(n_total) / float(len(sig)) * 100.0 if len(sig) > 0 else 0.0
    
    # Run quick backtest to get PF by side
    pm = PositionManager(config=config)
    
    close = signals_df['close'].values.astype(float) if 'close' in signals_df.columns else []
    scores = signals_df['score'].values.astype(float) if 'score' in signals_df.columns else None
    atr = signals_df['atr'].values.astype(float) if 'atr' in signals_df.columns else None
    
    for i in range(len(sig)):
        pm.step(
            price=close[i] if i < len(close) else 0.0,
            signal=int(sig[i]),
            score=float(scores[i]) if scores is not None and i < len(scores) else None,
            atr=float(atr[i]) if atr is not None and i < len(atr) else None,
        )
    
    metrics = pm.compute_metrics()
    
    # Calculate per-side PF
    long_trades = [t for t in pm.state.closed_trades if t.side == PositionSide.LONG]
    short_trades = [t for t in pm.state.closed_trades if t.side == PositionSide.SHORT]
    
    def calc_side_pf(trades):
        if len(trades) == 0:
            return 0.0
        pnls = [t.pnl_pct for t in trades]
        wins = sum(p for p in pnls if p > 0)
        losses = abs(sum(p for p in pnls if p < 0))
        return round(wins / losses, 2) if losses > 0 else float('inf')
    
    long_pf = calc_side_pf(long_trades)
    short_pf = calc_side_pf(short_trades)
    
    # Validation checks
    # NOTE: Trade threshold of 100 is a soft warning, not a hard gate.
    # The hard gates in unified_policy.py enforce stricter trade-range constraints.
    MIN_TRADES_WARNING_THRESHOLD = 100
    
    errors = []
    if n_buy == 0:
        errors.append("BUY signals = 0 (must be > 0)")
    if n_sell == 0:
        errors.append("SELL signals = 0 (must be > 0)")
    if metrics['trades'] < MIN_TRADES_WARNING_THRESHOLD:
        errors.append(f"Total trades = {metrics['trades']} (below minimum threshold of {MIN_TRADES_WARNING_THRESHOLD})")
    
    validation_passed = len(errors) == 0
    
    result = {
        "signals_total": int(n_total),
        "buy": int(n_buy),
        "sell": int(n_sell),
        "density_pct": round(density_pct, 2),
        "trades": int(metrics['trades']),
        "long_trades": int(metrics['long_trades']),
        "short_trades": int(metrics['short_trades']),
        "long_pf": long_pf if np.isfinite(long_pf) else 0.0,
        "short_pf": short_pf if np.isfinite(short_pf) else 0.0,
        "total_pf": metrics['pf'] if np.isfinite(metrics['pf']) else 0.0,
        "win_rate": metrics['wr'],
        "total_pnl": metrics['total_pnl'],
        "validation_passed": validation_passed,
        "validation_errors": errors,
    }
    
    return result


def validate_signals_before_save(
    signals_df,
    min_buy: int = 1,
    min_sell: int = 1,
    min_total: int = 100,
    max_total: int = 5000,
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Sanity check signals before saving 5_signals.csv.
    
    As per task spec (3.1):
    - BUY > 0
    - SELL > 0
    - TOTAL_TRADES in range
    
    Returns:
        (passed, message, diagnostics)
    """
    if signals_df is None or len(signals_df) == 0:
        return (False, "❌ ABORT: No signals data provided", {})
    
    sig = signals_df['signal'].astype(int).values if 'signal' in signals_df.columns else []
    
    n_buy = int((sig == 1).sum())
    n_sell = int((sig == -1).sum())
    n_total = n_buy + n_sell
    
    diagnostics = {
        "buy": n_buy,
        "sell": n_sell,
        "total": n_total,
        "total_bars": len(signals_df),
    }
    
    if n_buy < min_buy:
        return (
            False, 
            f"❌ ABORT: BUY signals = {n_buy} (requires >= {min_buy}). "
            "Check LSTM predictions and threshold parameters.",
            diagnostics,
        )
    
    if n_sell < min_sell:
        return (
            False,
            f"❌ ABORT: SELL signals = {n_sell} (requires >= {min_sell}). "
            "Check LSTM predictions and threshold parameters.",
            diagnostics,
        )
    
    if n_total < min_total:
        return (
            False,
            f"❌ ABORT: Total signals = {n_total} (requires >= {min_total}). "
            "Lower thresholds or check LSTM predictions.",
            diagnostics,
        )
    
    if n_total > max_total:
        return (
            False,
            f"❌ ABORT: Total signals = {n_total} (requires <= {max_total}). "
            "Increase thresholds to reduce signal density.",
            diagnostics,
        )
    
    return (
        True,
        f"✅ Signals validated: BUY={n_buy}, SELL={n_sell}, TOTAL={n_total}",
        diagnostics,
    )
