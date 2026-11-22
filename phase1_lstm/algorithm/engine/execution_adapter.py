#!/usr/bin/env python3
"""
================================================================================
EXECUTION ADAPTER - Unified Fill Interface for Backtest & Live
================================================================================

This module provides execution adapters that translate position decisions into
actual fills. Ensures BACKTEST ↔ LIVE parity by using identical interfaces.

Classes:
- PositionDelta: Describes a change in position (open/close/reverse)
- FillEvent: Describes the actual execution (price, costs, timestamp)
- ExecutionAdapter: Abstract base for execution implementations
- BacktestExecutor: Fill model for historical simulation
- LiveExecutor: Fill model for real-time trading

Author: Gold Prediction System
Date: 2026-01-27
Version: 1.0
================================================================================
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional
from uuid import uuid4

from algorithm.execution.cost_model import (
    build_cost_model_config,
    get_trade_cost_breakdown,
)


class DeltaType(str, Enum):
    """Type of position change."""
    OPEN_LONG = "OPEN_LONG"
    OPEN_SHORT = "OPEN_SHORT"
    CLOSE = "CLOSE"
    REVERSE_LONG = "REVERSE_LONG"   # Close short → open long
    REVERSE_SHORT = "REVERSE_SHORT"  # Close long → open short
    HOLD = "HOLD"


@dataclass
class PositionDelta:
    """
    Describes a requested change in position.
    
    This is the OUTPUT of the TradingEngine decision logic and the INPUT
    to the ExecutionAdapter.
    
    Attributes:
        delta_type: Type of position change
        bar_index: Current bar index
        intended_price: Price at which the change is intended
        signal: Original signal that triggered this delta (1=BUY, -1=SELL, 0=HOLD)
        score: Signal score (optional)
        exit_reason: Reason for exit (if closing)
        metadata: Additional context for execution
    """
    delta_type: DeltaType
    bar_index: int
    intended_price: float
    signal: int = 0
    score: Optional[float] = None
    exit_reason: Optional[str] = None
    bar_timestamp: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize for logging/comparison."""
        return {
            'delta_type': self.delta_type.value,
            'bar_index': self.bar_index,
            'intended_price': round(self.intended_price, 2),
            'signal': self.signal,
            'score': round(self.score, 4) if self.score is not None else None,
            'exit_reason': self.exit_reason,
            'bar_timestamp': self.bar_timestamp.isoformat() if self.bar_timestamp else None,
            'metadata': self.metadata,
        }


@dataclass
class FillEvent:
    """
    Describes the actual execution of a position change.
    
    This is the OUTPUT of the ExecutionAdapter and contains the final
    execution details including slippage and costs.
    
    Attributes:
        fill_id: Unique identifier for this fill
        delta_type: Type of position change that was executed
        bar_index: Bar index at execution
        fill_price: Actual fill price (after slippage)
        intended_price: Price that was requested
        slippage_pct: Slippage percentage applied
        cost_pct: Transaction cost percentage
        fill_timestamp: When the fill occurred
        pnl_gross: Gross PnL (for closes only)
        pnl_net: Net PnL after costs (for closes only)
        pnl_pct: PnL as percentage (for closes only)
        metadata: Additional execution details
    """
    fill_id: str
    delta_type: DeltaType
    bar_index: int
    fill_price: float
    intended_price: float
    slippage_pct: float = 0.0
    cost_pct: float = 0.0
    fill_timestamp: Optional[datetime] = None
    pnl_gross: Optional[float] = None
    pnl_net: Optional[float] = None
    pnl_pct: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize for logging/comparison."""
        return {
            'fill_id': self.fill_id,
            'delta_type': self.delta_type.value,
            'bar_index': self.bar_index,
            'fill_price': round(self.fill_price, 2),
            'intended_price': round(self.intended_price, 2),
            'slippage_pct': round(self.slippage_pct, 6),
            'cost_pct': round(self.cost_pct, 6),
            'fill_timestamp': self.fill_timestamp.isoformat() if self.fill_timestamp else None,
            'pnl_gross': round(self.pnl_gross, 4) if self.pnl_gross is not None else None,
            'pnl_net': round(self.pnl_net, 4) if self.pnl_net is not None else None,
            'pnl_pct': round(self.pnl_pct, 4) if self.pnl_pct is not None else None,
            'metadata': self.metadata,
        }


class ExecutionAdapter(ABC):
    """
    Abstract base class for execution adapters.
    
    Implementations must provide the execute() method that takes a PositionDelta
    and returns a FillEvent.
    """
    
    @abstractmethod
    def execute(
        self,
        delta: PositionDelta,
        entry_price: Optional[float] = None,
        position: int = 0,
    ) -> FillEvent:
        """
        Execute a position change.
        
        Args:
            delta: The requested position change
            entry_price: Current position entry price (for PnL calculation on closes)
            position: Current position (1=LONG, -1=SHORT, 0=FLAT)
        
        Returns:
            FillEvent describing the actual execution
        """
        pass
    
    @abstractmethod
    def reset(self) -> None:
        """Reset executor state (e.g., for new backtest run)."""
        pass


class BacktestExecutor(ExecutionAdapter):
    """
    Execution adapter for historical backtesting.
    
    Replicates the fill model used in unified_policy.py:run_backtest_with_costs():
    - Applies slippage to fill price
    - Tracks transaction costs
    - Computes PnL on closes
    
    Attributes:
        cost_per_trade_pct: Fixed cost per trade (percentage, default 0.0164%)
        slippage_pct: Slippage per trade (percentage, default 0.01%)
    """
    
    def __init__(
        self,
        cost_per_trade_pct: float = 0.0164,
        slippage_pct: float = 0.01,
    ):
        """
        Initialize backtest executor.
        
        Args:
            cost_per_trade_pct: Fixed cost per trade (as percentage, e.g., 0.0164 = 0.0164%)
            slippage_pct: Slippage per trade (as percentage, e.g., 0.01 = 0.01%)
        """
        self.cost_per_trade_pct = float(cost_per_trade_pct)
        self.slippage_pct = float(slippage_pct)
        self._cost_model = build_cost_model_config(
            cost_per_trade_pct=self.cost_per_trade_pct,
            slippage_pct=self.slippage_pct,
        )
        self._total_cost_pct = self._cost_model.total_round_trip_pct
        self._fills: list = []
    
    def execute(
        self,
        delta: PositionDelta,
        entry_price: Optional[float] = None,
        position: int = 0,
    ) -> FillEvent:
        """
        Execute a position change in backtest mode.
        
        Fill price is the intended price (no slippage applied to price itself).
        Costs are tracked separately and deducted from PnL.
        
        This matches the behavior in unified_policy.py:run_backtest_with_costs().
        """
        fill_id = str(uuid4())[:8]
        fill_price = delta.intended_price
        fill_timestamp = delta.bar_timestamp or datetime.now(timezone.utc)
        
        pnl_gross = None
        pnl_net = None
        pnl_pct = None
        
        # Calculate PnL for closing positions
        if delta.delta_type in (DeltaType.CLOSE, DeltaType.REVERSE_LONG, DeltaType.REVERSE_SHORT):
            if entry_price is not None and entry_price > 0:
                side = "BUY" if position == 1 else "SELL" if position == -1 else None
                if side is None:
                    pnl_pct = 0.0
                    pnl_gross = 0.0
                    pnl_net = -self._total_cost_pct
                else:
                    breakdown = get_trade_cost_breakdown(
                        entry_price,
                        fill_price,
                        side,
                        config=self._cost_model,
                    )
                    pnl_pct = breakdown.gross_pnl_pct
                    pnl_gross = breakdown.gross_pnl_pct
                    pnl_net = breakdown.net_pnl_pct

        fill = FillEvent(
            fill_id=fill_id,
            delta_type=delta.delta_type,
            bar_index=delta.bar_index,
            fill_price=fill_price,
            intended_price=delta.intended_price,
            slippage_pct=self.slippage_pct,
            cost_pct=self.cost_per_trade_pct,
            fill_timestamp=fill_timestamp,
            pnl_gross=pnl_gross,
            pnl_net=pnl_net,
            pnl_pct=pnl_pct,
            metadata=(
                dict(delta.metadata or {})
                | {
                    'exit_reason': delta.exit_reason,
                    'signal': delta.signal,
                    'score': delta.score,
                    'cost_entry_pct': round(self._cost_model.total_per_side_pct, 6),
                    'cost_exit_pct': round(self._cost_model.total_per_side_pct, 6),
                }
            ),
        )
        
        self._fills.append(fill)
        return fill
    
    def reset(self) -> None:
        """Reset executor state for new backtest run."""
        self._fills = []
    
    def get_fills(self) -> list:
        """Get all fills from this backtest run."""
        return self._fills.copy()
    
    def get_total_costs(self) -> float:
        """Get total costs from all trades."""
        close_fills = [
            f for f in self._fills 
            if f.delta_type in (DeltaType.CLOSE, DeltaType.REVERSE_LONG, DeltaType.REVERSE_SHORT)
        ]
        return len(close_fills) * self._total_cost_pct


class LiveExecutor(ExecutionAdapter):
    """
    Execution adapter for live trading.
    
    Translates position deltas into actual broker orders and returns
    FillEvents based on broker confirmations.
    
    This is a placeholder implementation that mirrors BacktestExecutor
    for dry-run testing. In production, this would integrate with the
    actual broker API.
    """
    
    def __init__(
        self,
        cost_per_trade_pct: float = 0.0164,
        slippage_pct: float = 0.01,
        dry_run: bool = True,
    ):
        """
        Initialize live executor.
        
        Args:
            cost_per_trade_pct: Expected cost per trade (percentage)
            slippage_pct: Expected slippage per trade (percentage)
            dry_run: If True, simulate fills without actual orders
        """
        self.cost_per_trade_pct = float(cost_per_trade_pct)
        self.slippage_pct = float(slippage_pct)
        self._cost_model = build_cost_model_config(
            cost_per_trade_pct=self.cost_per_trade_pct,
            slippage_pct=self.slippage_pct,
        )
        self._total_cost_pct = self._cost_model.total_round_trip_pct
        self.dry_run = dry_run
        self._fills: list = []
    
    def execute(
        self,
        delta: PositionDelta,
        entry_price: Optional[float] = None,
        position: int = 0,
    ) -> FillEvent:
        """
        Execute a position change in live mode.
        
        In dry-run mode, this behaves identically to BacktestExecutor.
        In production mode (dry_run=False), this would submit orders
        to the broker and wait for confirmation.
        """
        fill_id = str(uuid4())[:8]
        fill_timestamp = datetime.now(timezone.utc)
        
        if self.dry_run:
            # Dry-run: simulate fill at intended price
            fill_price = delta.intended_price
        else:
            # Production: would submit order and get actual fill price
            # For now, use intended price (placeholder)
            fill_price = delta.intended_price
        
        pnl_gross = None
        pnl_net = None
        pnl_pct = None
        
        # Calculate PnL for closing positions
        if delta.delta_type in (DeltaType.CLOSE, DeltaType.REVERSE_LONG, DeltaType.REVERSE_SHORT):
            if entry_price is not None and entry_price > 0:
                side = "BUY" if position == 1 else "SELL" if position == -1 else None
                if side is None:
                    pnl_pct = 0.0
                    pnl_gross = 0.0
                    pnl_net = -self._total_cost_pct
                else:
                    breakdown = get_trade_cost_breakdown(
                        entry_price,
                        fill_price,
                        side,
                        config=self._cost_model,
                    )
                    pnl_pct = breakdown.gross_pnl_pct
                    pnl_gross = breakdown.gross_pnl_pct
                    pnl_net = breakdown.net_pnl_pct
        
        fill = FillEvent(
            fill_id=fill_id,
            delta_type=delta.delta_type,
            bar_index=delta.bar_index,
            fill_price=fill_price,
            intended_price=delta.intended_price,
            slippage_pct=self.slippage_pct,
            cost_pct=self.cost_per_trade_pct,
            fill_timestamp=fill_timestamp,
            pnl_gross=pnl_gross,
            pnl_net=pnl_net,
            pnl_pct=pnl_pct,
            metadata=(
                dict(delta.metadata or {})
                | {
                    'exit_reason': delta.exit_reason,
                    'signal': delta.signal,
                    'score': delta.score,
                    'dry_run': self.dry_run,
                    'cost_entry_pct': round(self._cost_model.total_per_side_pct, 6),
                    'cost_exit_pct': round(self._cost_model.total_per_side_pct, 6),
                }
            ),
        )
        
        self._fills.append(fill)
        return fill
    
    def reset(self) -> None:
        """Reset executor state."""
        self._fills = []
    
    def get_fills(self) -> list:
        """Get all fills from this session."""
        return self._fills.copy()
