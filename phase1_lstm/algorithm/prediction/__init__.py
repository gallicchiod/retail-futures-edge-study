"""
algorithm.prediction — Unified Prediction & Event Generation Module.

This package is the SINGLE SOURCE OF TRUTH for generating signals, events
and predictions from model outputs.  All execution modes (IS backtest,
OOS simulator, live runtime) must use the ``PredictionEngine`` class
exported here.

Key exports
-----------
PredictionEngine
    Main class.  Instantiate once, call ``generate_signals(df)`` from
    any execution context. Use ``PredictionEngine.from_unified_config()``
    for production usage (recommended).

UnifiedConfigLoader
    Single source of truth for config loading. Ensures live/backtest/simulator
    all use the same config from the active train's sweep/best_config.json.

generate_signals_from_df
    Stateless convenience wrapper (creates a temporary engine internally).

SIGNAL_INT_TO_STR / SIGNAL_STR_TO_INT
    Canonical signal encoding maps shared across the whole system.

Configuration Loading Order:
    1. storage/runs/<active_train_id>/sweep/best_config.json (PRIMARY)
    2. config/production_unified_policy.json (FALLBACK)
    3. Built-in defaults (LAST RESORT)
    
    DEPRECATED: config/side_thresholds.json, config/regime_thresholds.json
"""

from algorithm.prediction.prediction_engine import (
    PredictionEngine,
    generate_signals_from_df,
    SIGNAL_INT_TO_STR,
    SIGNAL_STR_TO_INT,
)

from algorithm.prediction.unified_config_loader import (
    UnifiedConfigLoader,
    load_unified_config,
    diagnose_config_sources,
    compute_percentile_threshold,
)

from algorithm.prediction.backtest_core import BacktestParams, run_backtest, enrich_backtest_columns
from algorithm.prediction.regime_filter import RegimeFilter
from algorithm.prediction.regime_detectors import (
    detect_trend_vol_regime,
    detect_momentum_range_regime,
    detect_hurst_regime,
    detect_composite_regime,
    TrendVolConfig,
    MomentumRangeConfig,
    HurstConfig,
    CompositeRegimeConfig,
)

__all__ = [
    # Core prediction engine (new — primary entry point)
    "PredictionEngine",
    "generate_signals_from_df",
    "SIGNAL_INT_TO_STR",
    "SIGNAL_STR_TO_INT",
    # Unified config loading (new — single source of truth)
    "UnifiedConfigLoader",
    "load_unified_config",
    "diagnose_config_sources",
    "compute_percentile_threshold",
    # Backtest core
    "BacktestParams",
    "run_backtest",
    "enrich_backtest_columns",
    # Regime filter
    "RegimeFilter",
    # Regime detectors
    "detect_trend_vol_regime",
    "detect_momentum_range_regime",
    "detect_hurst_regime",
    "detect_composite_regime",
    "TrendVolConfig",
    "MomentumRangeConfig",
    "HurstConfig",
    "CompositeRegimeConfig",
]
