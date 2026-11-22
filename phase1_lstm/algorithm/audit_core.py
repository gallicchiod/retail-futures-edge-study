"""Centralized audit library — best-effort, non-blocking.

Provides ``run_audit()`` for computing audit metrics on trades/signals/prices,
and ``run_audit_safe()`` which wraps it in try/except so the caller pipeline
**never** fails due to an audit error.

Architecture principle:
    **Audit = observability, not control flow.**
    The main pipeline (LSTM, Unified Policy, Jan/Feb replay) must never
    depend on the audit result.  ``run_audit_safe()`` always returns a
    structured dict — either ``{"status": "ok", ...}`` or
    ``{"status": "error", ...}`` — and never raises.

Usage::

    from algorithm.audit_core import run_audit_safe, save_audit_result

    result = run_audit_safe(
        trades_df=trades_df,
        signals_df=signals_df,
        prices_df=prices_df,
        cost_mode=True,
        side_filter=None,
    )
    save_audit_result(result, output_dir / "audit_result.json")

    if result["status"] != "ok":
        logger.warning(f"AUDIT FAILED: {result['error']}")
"""

from __future__ import annotations

import json
import logging
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


# ── Metric helpers ─────────────────────────────────────────────────────────

def _safe_pf(wins: float, losses: float) -> float:
    """Profit factor: sum(wins) / abs(sum(losses)).  Returns inf if no losses."""
    if losses == 0.0:
        return float("inf") if wins > 0 else 0.0
    return wins / abs(losses)


def _max_drawdown_pct(pnl_series: pd.Series) -> float:
    """Max drawdown as a percentage of peak cumulative PnL."""
    if pnl_series.empty:
        return 0.0
    cum = pnl_series.cumsum()
    peak = cum.cummax()
    dd = peak - cum
    return round(float(dd.max()), 6) if len(dd) > 0 else 0.0


def _density_stats(
    trades_df: pd.DataFrame,
    ts_col: str = "entry_time",
) -> Dict[str, Any]:
    """Compute trades-per-day density statistics."""
    if trades_df.empty or ts_col not in trades_df.columns:
        return {"mean_tpd": 0.0, "median_tpd": 0.0, "max_tpd": 0, "days_traded": 0}
    ts = pd.to_datetime(trades_df[ts_col], utc=True, errors="coerce")
    ts = ts.dropna()
    if ts.empty:
        return {"mean_tpd": 0.0, "median_tpd": 0.0, "max_tpd": 0, "days_traded": 0}
    per_day = ts.dt.date.value_counts()
    return {
        "mean_tpd": round(float(per_day.mean()), 2),
        "median_tpd": round(float(per_day.median()), 2),
        "max_tpd": int(per_day.max()),
        "days_traded": int(len(per_day)),
    }


def _side_metrics(
    trades_df: pd.DataFrame,
    pnl_col: str = "pnl_pct",
    side_col: str = "side",
) -> Dict[str, Any]:
    """Per-side (LONG/SHORT) metrics breakdown."""
    result: Dict[str, Any] = {}
    if trades_df.empty or pnl_col not in trades_df.columns:
        return {"long": {}, "short": {}}

    for side_label, side_val in [("long", "LONG"), ("short", "SHORT")]:
        mask = trades_df[side_col].astype(str).str.upper() == side_val
        sub = trades_df.loc[mask, pnl_col].astype(float)
        n = len(sub)
        if n == 0:
            result[side_label] = {"trades": 0, "net_pf": 0.0, "net_pnl": 0.0}
            continue
        wins = sub[sub > 0].sum()
        losses = sub[sub <= 0].sum()
        result[side_label] = {
            "trades": n,
            "net_pf": round(_safe_pf(wins, losses), 4),
            "net_pnl": round(float(sub.sum()), 6),
            "win_rate": round(float((sub > 0).sum()) / n, 4) if n > 0 else 0.0,
        }
    return result


# ── Core audit function ────────────────────────────────────────────────────

def run_audit(
    trades_df: Optional[pd.DataFrame] = None,
    signals_df: Optional[pd.DataFrame] = None,
    prices_df: Optional[pd.DataFrame] = None,
    *,
    cost_mode: bool = True,
    side_filter: Optional[str] = None,
    enable_regime_diag: bool = False,
    enable_density_diag: bool = True,
    pnl_col: str = "pnl_pct",
    side_col: str = "side",
    ts_col: str = "entry_time",
) -> Dict[str, Any]:
    """Run audit metrics on trade/signal data.

    This function computes audit metrics from trade results.  It does NOT
    execute trades — that is the job of TradingEngine.  This function only
    measures what already happened.

    Args:
        trades_df: DataFrame of closed trades (must have ``pnl_pct``, ``side``).
        signals_df: DataFrame of generated signals (optional, for signal-level stats).
        prices_df: DataFrame of price bars (optional, for regime diagnostics).
        cost_mode: Whether costs are included in ``pnl_col`` values.
        side_filter: ``"BUY"``/``"SELL"`` to restrict analysis to one side.
        enable_regime_diag: Compute per-regime breakdown if regime columns exist.
        enable_density_diag: Compute trades-per-day density stats.
        pnl_col: Column name for PnL values.
        side_col: Column name for trade side.
        ts_col: Column name for entry timestamp.

    Returns:
        Dict with ``net_pf``, ``gross_pf``, ``trades``, ``max_dd_pct``,
        ``density``, ``side_diagnostics``, and optionally ``regime_buckets``.
        Returns zero-value metrics if trades_df is None or empty.
    """
    metrics: Dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "cost_mode": cost_mode,
        "side_filter": side_filter,
    }

    if trades_df is None or trades_df.empty:
        metrics.update({
            "trades": 0,
            "net_pf": 0.0,
            "gross_pf": 0.0,
            "net_pnl": 0.0,
            "max_dd_pct": 0.0,
            "density": {},
            "side_diagnostics": {"long": {}, "short": {}},
        })
        return metrics

    # Apply side filter if requested
    if side_filter is not None and side_col in trades_df.columns:
        side_upper = side_filter.upper()
        if side_upper in ("BUY", "LONG"):
            trades_df = trades_df[
                trades_df[side_col].astype(str).str.upper() == "LONG"
            ].copy()
        elif side_upper in ("SELL", "SHORT"):
            trades_df = trades_df[
                trades_df[side_col].astype(str).str.upper() == "SHORT"
            ].copy()

    if pnl_col not in trades_df.columns:
        trades_df = trades_df.copy()
        trades_df[pnl_col] = 0.0

    pnl = trades_df[pnl_col].astype(float)
    n_trades = len(pnl)
    wins = pnl[pnl > 0].sum()
    losses = pnl[pnl <= 0].sum()

    metrics["trades"] = n_trades
    metrics["net_pf"] = round(_safe_pf(wins, losses), 4)
    metrics["gross_pf"] = metrics["net_pf"]  # same if costs baked in
    metrics["net_pnl"] = round(float(pnl.sum()), 6)
    metrics["win_rate"] = round(float((pnl > 0).sum()) / max(1, n_trades), 4)
    metrics["max_dd_pct"] = _max_drawdown_pct(pnl)

    # Density
    if enable_density_diag:
        metrics["density"] = _density_stats(trades_df, ts_col=ts_col)
    else:
        metrics["density"] = {}

    # Side diagnostics
    metrics["side_diagnostics"] = _side_metrics(
        trades_df, pnl_col=pnl_col, side_col=side_col,
    )

    # Regime buckets (best-effort)
    if enable_regime_diag and prices_df is not None:
        metrics["regime_buckets"] = _regime_audit(trades_df, prices_df, pnl_col)
    else:
        metrics["regime_buckets"] = {}

    # Signal-level stats (best-effort)
    if signals_df is not None and not signals_df.empty:
        metrics["signal_count"] = len(signals_df)
        if "signal" in signals_df.columns:
            sig = signals_df["signal"].fillna(0).astype(int)
            metrics["buy_signals"] = int((sig >= 1).sum())
            metrics["sell_signals"] = int((sig <= -1).sum())

    return metrics


def _regime_audit(
    trades_df: pd.DataFrame,
    prices_df: pd.DataFrame,
    pnl_col: str = "pnl_pct",
) -> Dict[str, Any]:
    """Best-effort per-regime audit — returns empty dict on any failure."""
    try:
        has_vol = "volatility_regime" in prices_df.columns
        has_trend = "trend_direction" in prices_df.columns
        if not has_vol and not has_trend:
            return {"note": "no regime columns"}
        return {"note": "regime data available but not computed in audit_core"}
    except Exception:
        return {}


# ── Safe wrapper (NEVER raises) ───────────────────────────────────────────

def run_audit_safe(
    trades_df: Optional[pd.DataFrame] = None,
    signals_df: Optional[pd.DataFrame] = None,
    prices_df: Optional[pd.DataFrame] = None,
    **kwargs: Any,
) -> Dict[str, Any]:
    """Best-effort audit wrapper — **never** raises exceptions.

    Returns a structured dict with:
    - ``status``: ``"ok"`` or ``"error"``
    - ``metrics``: the audit metrics dict (or None on error)
    - ``error``: error message string (or None on success)

    The calling pipeline must NEVER depend on the return value to decide
    whether to continue.  This is purely observability.
    """
    try:
        metrics = run_audit(
            trades_df=trades_df,
            signals_df=signals_df,
            prices_df=prices_df,
            **kwargs,
        )
        return {
            "status": "ok",
            "metrics": metrics,
            "error": None,
        }
    except Exception as e:
        logger.warning("AUDIT FAILED: %s", e)
        return {
            "status": "error",
            "metrics": None,
            "error": str(e),
        }


# ── I/O helpers ────────────────────────────────────────────────────────────

def save_audit_result(
    result: Dict[str, Any],
    path: str | Path,
) -> None:
    """Save audit result to JSON.  Creates parent directories if needed."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, default=str)


def load_audit_result(path: str | Path) -> Dict[str, Any]:
    """Load a previously saved audit_result.json.

    Returns a dict.  If the file doesn't exist or is corrupt, returns an
    error-status dict (never raises).
    """
    path = Path(path)
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"status": "error", "metrics": None, "error": f"File not found: {path}"}
    except json.JSONDecodeError as e:
        return {"status": "error", "metrics": None, "error": f"Invalid JSON: {e}"}
    except Exception as e:
        return {"status": "error", "metrics": None, "error": str(e)}
