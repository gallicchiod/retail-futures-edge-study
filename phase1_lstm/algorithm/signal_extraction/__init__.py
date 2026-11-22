"""
Signal Extraction Layer.

Sits between LSTM event generation and UnifiedPolicy:

    LSTM predictions
        ↓
    event generation
        ↓
    **signal extraction** (this module)
        ↓
    UnifiedPolicy
        ↓
    TradingEngine

Provides config-driven filtering of LSTM events before they reach the
trading engine.  All methods are causal (use only past data) and can be
calibrated on IS data then applied to OOS data.

Architecture::

    base.py               – SignalExtractorBase (abstract interface)
    pivot_prob_filter.py   – threshold-based filters (pivot_prob, confidence, pivot_score)
    percentile_filter.py   – percentile-based filters (top N% by score or pivot_prob)
    balanced_filter.py     – balanced direction + composite filters
    factory.py             – SignalExtractor class + factory + config loading + registry
    extractor.py           – backward-compatible re-exports
"""

from algorithm.signal_extraction.factory import (
    AVAILABLE_METHODS,
    SignalExtractor,
    create_extractor,
    load_extraction_config,
)

__all__ = [
    "SignalExtractor",
    "create_extractor",
    "load_extraction_config",
    "AVAILABLE_METHODS",
]

