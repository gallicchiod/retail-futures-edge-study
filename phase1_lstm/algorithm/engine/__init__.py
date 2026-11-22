"""
================================================================================
Trading Engine Module - Unified Execution for Backtest & Live
================================================================================

This module provides a unified trading engine that ensures BACKTEST ↔ LIVE parity.

Components:
- TradingEngine: Central coordinator for bar-by-bar execution
- ExecutionAdapter: Interface for fill execution (backtest vs live)
- BacktestExecutor: Implementation for historical simulation
- LiveExecutor: Implementation for real-time trading

Usage:
    from algorithm.engine import TradingEngine, BacktestExecutor
    
    executor = BacktestExecutor(cost_per_trade_pct=0.0164, slippage_pct=0.01)
    engine = TradingEngine(config=..., executor=executor)
    
    for bar in bars:
        result = engine.on_bar(bar)

Author: Gold Prediction System
Date: 2026-01-27
Version: 1.0
================================================================================
"""

from algorithm.engine.trading_engine import (
    TradingEngine,
    TradingEngineConfig,
    BarContext,
    EngineResult,
    run_backtest_with_engine,
    create_engine_from_unified_config,
)
from algorithm.engine.execution_adapter import (
    ExecutionAdapter,
    BacktestExecutor,
    LiveExecutor,
    FillEvent,
    PositionDelta,
    DeltaType,
)
from algorithm.engine.buy_engine import BuyEngine, BuyEngineConfig, BuyEngineResult
from algorithm.engine.sell_engine import SellEngine, SellEngineConfig, SellEngineResult

__all__ = [
    'TradingEngine',
    'TradingEngineConfig',
    'BarContext',
    'EngineResult',
    'run_backtest_with_engine',
    'create_engine_from_unified_config',
    'ExecutionAdapter',
    'BacktestExecutor',
    'LiveExecutor',
    'FillEvent',
    'PositionDelta',
    'DeltaType',
    # Dual engine architecture
    'BuyEngine',
    'BuyEngineConfig',
    'BuyEngineResult',
    'SellEngine',
    'SellEngineConfig',
    'SellEngineResult',
]
