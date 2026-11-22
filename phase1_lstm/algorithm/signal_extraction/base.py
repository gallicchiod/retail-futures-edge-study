"""
Base interface for signal extraction filters.

All extraction filters follow the same contract:

    Input:  events_df  (raw LSTM events)
    Output: filtered events_df  (subset of rows)

Filters are *causal* — they use only data available at event time.
They are calibrated on IS data and applied identically to OOS data.
"""

import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

import pandas as pd

logger = logging.getLogger(__name__)


class SignalExtractorBase(ABC):
    """Abstract base class for signal extraction filters.

    Subclasses must implement :meth:`extract`.
    """

    @abstractmethod
    def extract(self, events_df: pd.DataFrame) -> pd.DataFrame:
        """Filter events and return a subset.

        Parameters
        ----------
        events_df : pd.DataFrame
            Raw LSTM events with columns like ``lstm_pivot_prob``,
            ``event_score``, ``signal``, etc.

        Returns
        -------
        pd.DataFrame
            Filtered events (subset of rows from *events_df*).
        """

    def stats(self, df_filtered: pd.DataFrame) -> Dict[str, Any]:
        """Compute summary statistics for filtered events."""
        sig_col = "signal" if "signal" in df_filtered.columns else None
        n = len(df_filtered)
        n_buy = int((df_filtered[sig_col] == 1).sum()) if sig_col else 0
        n_sell = int((df_filtered[sig_col] == -1).sum()) if sig_col else 0
        total_dir = n_buy + n_sell
        buy_ratio = n_buy / total_dir if total_dir > 0 else 0.0

        return {
            "total_events": n,
            "buy_signals": n_buy,
            "sell_signals": n_sell,
            "buy_sell_ratio": round(buy_ratio, 3),
        }
