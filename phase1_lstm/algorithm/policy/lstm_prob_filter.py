"""
algorithm/policy/lstm_prob_filter.py
=====================================
LSTM Probability Gate — Entry Engine V2 First Pass

Adds a configurable hard-gate on raw LSTM probability AFTER the existing
selection pipeline (quality gate, percentile gate) and BEFORE the causal
replay engine.

Design goals
------------
- Separate thresholds for BUY and SELL (SELL is weaker historically)
- Configurable from `selection_best.json` under the "lstm_prob_filter" key
- Disabled by default (backward-compatible with existing baseline)
- Full audit trail: every rejected candidate is logged with reason + metadata
- Optional regime-aware SELL strictening (only if regime info already available)
- NO lookahead, NO structural changes to upstream scoring

Config schema (selection_best.json)
------------------------------------
{
  "lstm_prob_filter": {
    "enabled": false,
    "min_lstm_prob_buy": 0.88,
    "min_lstm_prob_sell": 0.92,
    "use_directional_prob": true,
    "regime_sell_stricten": {
      "enabled": false,
      "trend_sell_threshold": 0.95,
      "trend_adx_min": 25.0
    }
  }
}

Column used
-----------
When use_directional_prob=True (default):
  - BUY signals:  gate on lstm_buy_prob
  - SELL signals: gate on lstm_sell_prob
When use_directional_prob=False:
  - Both use confidence_score = max(lstm_buy_prob, lstm_sell_prob)

Output columns added to signal dataframe
-----------------------------------------
  lstm_prob_filter_kept         : bool (True = passed, False = rejected)
  lstm_prob_filter_reject_reason: str  (empty if kept, reason if rejected)
  lstm_prob_at_signal           : float (the actual probability evaluated)
  lstm_prob_min_required        : float (the threshold that was applied)
  entry_filter_stage            : str  (always "lstm_prob_filter" when applied)
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

@dataclass
class RegimeSellStrictenConfig:
    """Optional tighter SELL gate in trending conditions."""
    enabled: bool = False
    trend_sell_threshold: float = 0.95  # Higher SELL threshold if trending
    trend_adx_min: float = 25.0         # ADX >= this → "trending"


@dataclass
class LSTMProbFilterConfig:
    """Configuration for the directional LSTM probability gate."""
    enabled: bool = False
    min_lstm_prob_buy: float = 0.88
    min_lstm_prob_sell: float = 0.92
    use_directional_prob: bool = True   # True = BUY uses buy_prob, SELL uses sell_prob
    regime_sell_stricten: RegimeSellStrictenConfig = field(
        default_factory=RegimeSellStrictenConfig
    )

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "LSTMProbFilterConfig":
        data = data or {}
        rs_data = data.get("regime_sell_stricten") or {}
        rs = RegimeSellStrictenConfig(
            enabled=bool(rs_data.get("enabled", False)),
            trend_sell_threshold=float(rs_data.get("trend_sell_threshold", 0.95)),
            trend_adx_min=float(rs_data.get("trend_adx_min", 25.0)),
        )
        return cls(
            enabled=bool(data.get("enabled", False)),
            min_lstm_prob_buy=float(data.get("min_lstm_prob_buy", 0.88)),
            min_lstm_prob_sell=float(data.get("min_lstm_prob_sell", 0.92)),
            use_directional_prob=bool(data.get("use_directional_prob", True)),
            regime_sell_stricten=rs,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "enabled": self.enabled,
            "min_lstm_prob_buy": self.min_lstm_prob_buy,
            "min_lstm_prob_sell": self.min_lstm_prob_sell,
            "use_directional_prob": self.use_directional_prob,
            "regime_sell_stricten": {
                "enabled": self.regime_sell_stricten.enabled,
                "trend_sell_threshold": self.regime_sell_stricten.trend_sell_threshold,
                "trend_adx_min": self.regime_sell_stricten.trend_adx_min,
            },
        }


def load_lstm_prob_filter_config(config_path: Path | str) -> LSTMProbFilterConfig:
    """Load LSTMProbFilterConfig from a selection config JSON file."""
    path = Path(config_path)
    if not path.exists():
        return LSTMProbFilterConfig()
    try:
        bundle = json.loads(path.read_text(encoding="utf-8"))
        data = bundle.get("lstm_prob_filter")
        return LSTMProbFilterConfig.from_dict(data)
    except Exception:
        return LSTMProbFilterConfig()


# ---------------------------------------------------------------------------
# Filter
# ---------------------------------------------------------------------------

def apply_lstm_prob_filter(
    df: pd.DataFrame,
    cfg: Optional[LSTMProbFilterConfig] = None,
) -> pd.DataFrame:
    """Apply the directional LSTM probability gate to a scored signal DataFrame.

    This function:
    1. Leaves signal=0 rows untouched.
    2. For signal=+1 (BUY): checks lstm_buy_prob >= min_lstm_prob_buy
    3. For signal=-1 (SELL): checks lstm_sell_prob >= min_lstm_prob_sell
    4. Optionally tightens the SELL threshold in trending conditions (ADX).
    5. Zeroes-out signals that fail the gate and records reject metadata.

    Parameters
    ----------
    df  : Scored signal DataFrame (output of apply_active_baseline_post_filters).
    cfg : Filter configuration. If None or disabled, returns df unchanged.

    Returns
    -------
    DataFrame with same columns + filter audit columns appended.
    """
    out = df.copy()

    # Initialize audit columns regardless of enabled state
    n = len(out)
    kept_arr = np.ones(n, dtype=bool)
    reason_arr = np.full(n, "", dtype=object)
    prob_arr = np.full(n, np.nan, dtype=float)
    min_req_arr = np.full(n, np.nan, dtype=float)
    stage_arr = np.full(n, "", dtype=object)

    if cfg is None or not cfg.enabled:
        out["lstm_prob_filter_kept"] = kept_arr
        out["lstm_prob_filter_reject_reason"] = reason_arr
        out["lstm_prob_at_signal"] = prob_arr
        out["lstm_prob_min_required"] = min_req_arr
        out["entry_filter_stage"] = stage_arr
        return out

    # Pull required columns
    signal_col = pd.to_numeric(out.get("signal", 0), errors="coerce").fillna(0).astype(int)
    buy_prob_col = pd.to_numeric(
        out.get("lstm_buy_prob", out.get("confidence_score", 0.0)), errors="coerce"
    ).fillna(0.0)
    sell_prob_col = pd.to_numeric(
        out.get("lstm_sell_prob", out.get("confidence_score", 0.0)), errors="coerce"
    ).fillna(0.0)

    # Optional ADX for regime-aware SELL tightening
    adx_col: Optional[pd.Series] = None
    if cfg.regime_sell_stricten.enabled and "adx" in out.columns:
        adx_col = pd.to_numeric(out["adx"], errors="coerce").fillna(0.0)

    for i in range(n):
        sig = int(signal_col.iloc[i])
        if sig == 0:
            continue

        stage_arr[i] = "lstm_prob_filter"

        if sig > 0:  # BUY
            if cfg.use_directional_prob:
                prob = float(buy_prob_col.iloc[i])
            else:
                prob = float(max(buy_prob_col.iloc[i], sell_prob_col.iloc[i]))
            threshold = cfg.min_lstm_prob_buy
            prob_arr[i] = prob
            min_req_arr[i] = threshold
            if prob < threshold:
                kept_arr[i] = False
                reason_arr[i] = (
                    f"BUY_PROB_TOO_LOW:{prob:.4f}<{threshold:.4f}"
                )

        else:  # SELL  (sig < 0)
            if cfg.use_directional_prob:
                prob = float(sell_prob_col.iloc[i])
            else:
                prob = float(max(buy_prob_col.iloc[i], sell_prob_col.iloc[i]))
            threshold = cfg.min_lstm_prob_sell

            # Optional: tighten SELL threshold in trending conditions
            if (
                cfg.regime_sell_stricten.enabled
                and adx_col is not None
                and float(adx_col.iloc[i]) >= cfg.regime_sell_stricten.trend_adx_min
            ):
                threshold = cfg.regime_sell_stricten.trend_sell_threshold

            prob_arr[i] = prob
            min_req_arr[i] = threshold
            if prob < threshold:
                kept_arr[i] = False
                reason_arr[i] = (
                    f"SELL_PROB_TOO_LOW:{prob:.4f}<{threshold:.4f}"
                )

    # Apply filter: zero out signals that didn't pass
    new_signal = signal_col.to_numpy(copy=True)
    new_signal[~kept_arr & (new_signal != 0)] = 0
    out["signal"] = new_signal

    out["lstm_prob_filter_kept"] = kept_arr
    out["lstm_prob_filter_reject_reason"] = reason_arr
    out["lstm_prob_at_signal"] = prob_arr
    out["lstm_prob_min_required"] = min_req_arr
    out["entry_filter_stage"] = stage_arr

    kept_active = int((kept_arr & (signal_col != 0)).sum())
    rejected_active = int((~kept_arr & (signal_col != 0)).sum())
    if rejected_active > 0 or kept_active > 0:
        print(
            f"  [lstm_prob_filter] kept={kept_active} rejected={rejected_active} "
            f"(buy≥{cfg.min_lstm_prob_buy:.2f} / sell≥{cfg.min_lstm_prob_sell:.2f})"
        )

    return out
