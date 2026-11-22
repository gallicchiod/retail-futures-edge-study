"""
Factory for creating SignalExtractor instances from config.

Usage::

    from algorithm.signal_extraction.factory import create_extractor

    ext = create_extractor()                          # from default config
    ext = create_extractor("config/signal_extraction.json")
    filtered = ext.extract(events_df)

.. warning:: PRODUCTION_DIRECT_MODE
    When the ``PRODUCTION_DIRECT_MODE=1`` environment variable is set,
    importing or calling any function from this module raises ``RuntimeError``.
    This is by design: the direct architecture (``scripts/run_direct_pipeline.py``)
    replaces the event-based signal extraction pipeline entirely.
"""

import os as _os
if _os.environ.get("PRODUCTION_DIRECT_MODE", "").strip() in ("1", "true"):
    raise RuntimeError(
        "[PRODUCTION_DIRECT_MODE] algorithm/signal_extraction/factory.py is "
        "HARD_FAIL in production_direct mode.  "
        "Do not import signal_extraction in this runtime.  "
        "Use scripts/run_direct_pipeline.py instead."
    )

import json
import logging
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from algorithm.signal_extraction.base import SignalExtractorBase
from algorithm.signal_extraction.balanced_filter import (
    filter_balanced_direction,
    filter_baseline,
    filter_composite,
)
from algorithm.signal_extraction.percentile_filter import (
    filter_pivot_prob_atr_calibrated,
    filter_pivot_prob_calibrated,
    filter_top_percentile_pivot,
    filter_top_percentile_pivot_daily,
    filter_top_percentile_score,
)
from algorithm.signal_extraction.pivot_prob_filter import (
    filter_confidence,
    filter_pivot_prob,
    filter_pivot_score,
)

import pandas as pd

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# Realism constants
# ──────────────────────────────────────────────────────────────────────────────
MIN_TRADES_MONTH = 10
MAX_TRADES_MONTH = 200
MAX_BUY_SELL_IMBALANCE = 0.80

# ──────────────────────────────────────────────────────────────────────────────
# Method registry
# ──────────────────────────────────────────────────────────────────────────────

AVAILABLE_METHODS: Dict[str, Callable] = {
    "baseline": filter_baseline,
    "pivot_prob": filter_pivot_prob,
    # ✅ Causal IS-calibrated threshold — use for OOS evaluation
    "pivot_prob_calibrated": filter_pivot_prob_calibrated,
    # ✅ Causal IS-calibrated threshold + ATR volatility gate — eliminates flat-market noise
    "pivot_prob_atr_calibrated": filter_pivot_prob_atr_calibrated,
    "top_percentile_score": filter_top_percentile_score,
    # ⚠️ Non-causal (global quantile) — IS sweep only
    "top_percentile_pivot": filter_top_percentile_pivot,
    # ⚠️ Non-causal (intra-day lookahead) — IS sweep only
    "top_percentile_pivot_daily": filter_top_percentile_pivot_daily,
    "balanced_direction": filter_balanced_direction,
    "confidence": filter_confidence,
    "pivot_score": filter_pivot_score,
    "composite": filter_composite,
}


# ──────────────────────────────────────────────────────────────────────────────
# Config loading
# ──────────────────────────────────────────────────────────────────────────────

_DEFAULT_CONFIG_PATH = Path(__file__).parent.parent.parent / "config" / "signal_extraction.json"


def load_extraction_config(path: Optional[str] = None) -> Dict[str, Any]:
    """Load signal extraction configuration from JSON.

    Falls back to ``config/signal_extraction.json`` when *path* is None.
    """
    p = Path(path) if path else _DEFAULT_CONFIG_PATH
    if not p.exists():
        logger.warning("Config not found at %s — using defaults", p)
        return _default_config()
    with open(p, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _default_config() -> Dict[str, Any]:
    return {
        "method": "top_percentile_pivot",
        "params": {"top_pct": 20.0},
        "realism": {
            "min_trades_month": MIN_TRADES_MONTH,
            "max_trades_month": MAX_TRADES_MONTH,
            "max_buy_sell_imbalance": MAX_BUY_SELL_IMBALANCE,
        },
    }


def create_extractor(config_path: Optional[str] = None) -> "SignalExtractor":
    """Create a :class:`SignalExtractor` from a JSON config file.

    This is the **recommended** entry-point for live and backtest pipelines.
    """
    cfg = load_extraction_config(config_path)
    return SignalExtractor(
        method=cfg.get("method", "baseline"),
        params=cfg.get("params", {}),
        realism=cfg.get("realism"),
    )


# ──────────────────────────────────────────────────────────────────────────────
# SignalExtractor — main API
# ──────────────────────────────────────────────────────────────────────────────

class SignalExtractor(SignalExtractorBase):
    """Config-driven signal extraction.

    Usage::

        ext = SignalExtractor.from_config("config/signal_extraction.json")
        df_filtered = ext.extract(df_events)
        stats = ext.stats(df_filtered)
    """

    def __init__(self, method: str, params: Dict[str, Any], realism: Optional[Dict] = None):
        if method not in AVAILABLE_METHODS:
            raise ValueError(f"Unknown method '{method}'. Available: {list(AVAILABLE_METHODS)}")
        self.method = method
        self.params = params
        self.realism = realism or {}
        self._fn = AVAILABLE_METHODS[method]

    @classmethod
    def from_config(cls, path: Optional[str] = None) -> "SignalExtractor":
        """Create extractor from JSON config file."""
        cfg = load_extraction_config(path)
        return cls(
            method=cfg.get("method", "baseline"),
            params=cfg.get("params", {}),
            realism=cfg.get("realism"),
        )

    def extract(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply extraction filter to events DataFrame."""
        return self._fn(df, **self.params)

    def stats(self, df_filtered: pd.DataFrame) -> Dict[str, Any]:
        """Compute summary statistics for filtered events."""
        base = super().stats(df_filtered)
        base["method"] = self.method
        base["params"] = self.params
        return base

    def check_realism(self, n_trades: int, n_months: int = 1) -> Dict[str, Any]:
        """Check whether trade count passes realism constraints."""
        trades_month = n_trades / max(n_months, 1)
        min_t = self.realism.get("min_trades_month", MIN_TRADES_MONTH)
        max_t = self.realism.get("max_trades_month", MAX_TRADES_MONTH)
        ok = min_t <= trades_month <= max_t
        return {
            "trades_per_month": round(trades_month, 1),
            "min_required": min_t,
            "max_allowed": max_t,
            "realistic": ok,
        }

    def __repr__(self) -> str:
        return f"SignalExtractor(method={self.method!r}, params={self.params})"
