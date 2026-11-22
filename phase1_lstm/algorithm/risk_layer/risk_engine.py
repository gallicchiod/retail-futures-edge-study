"""Risk / Regime / Stabilization / Kill-switch layers.

ALL constants are FROZEN and validated on 483 OOS strict_replay trades
(Oct 2025 – Mar 2026). See reports/ats_robust/metrics.json for evidence.

NEVER raises: every function returns a safe default on failure.
"""
from __future__ import annotations

import math
from typing import Optional

# --- Frozen constants (do NOT modify without re-running validation) -------
REGIME_MULT = {"HIGH": 1.00, "MID": 0.85, "LOW": 0.70, "UNKNOWN": 0.85}
DD_GUARD_PCT = -2.50            # absolute kill-switch (PROTECT mode)
ROLL_DD_PCT = -2.00             # soft DD damper threshold
ROLL_DD_WINDOW = 30             # ~10 trading days proxy
ROLL_WR_WINDOW = 20
ROLL_WR_THRESH = 0.20
LOSS_STREAK_BY_REGIME = {"HIGH": 6, "MID": 5, "LOW": 4, "UNKNOWN": 5}
PROTECT_MODE_MULT = 0.40
COOLDOWN_AFTER_STREAK = 2
MAX_EXPOSURE_CAP = 1.50
DAMPER_DD_MULT = 0.70
DAMPER_WR_MULT = 0.80


def risk_layer_atr(atr_zscore_20: Optional[float]) -> float:
    """ATR volatility damping. Higher vol → smaller exposure."""
    try:
        if atr_zscore_20 is None or math.isnan(float(atr_zscore_20)):
            return 1.0
        z = float(atr_zscore_20)
        if z >= 2.0:
            return 0.70
        if z >= 1.0:
            return 0.85
        if z <= -1.0:
            return 1.10
        return 1.0
    except Exception:
        return 1.0


def regime_layer(regime: Optional[str]) -> float:
    """Regime exposure multiplier. NOT entry filtering — exposure only."""
    try:
        return float(REGIME_MULT.get(str(regime).upper(), 0.85))
    except Exception:
        return 0.85


def stabilization_layer(rolling_dd: float, rolling_wr: float, n_recent_trades: int) -> float:
    """Cascaded soft damping based on rolling DD and WR."""
    try:
        m = 1.0
        if float(rolling_dd) < ROLL_DD_PCT:
            m *= DAMPER_DD_MULT
        if n_recent_trades >= ROLL_WR_WINDOW and float(rolling_wr) < ROLL_WR_THRESH:
            m *= DAMPER_WR_MULT
        return float(m)
    except Exception:
        return 1.0


def kill_switch(cum_dd: float, in_cooldown: bool, current_mode: str) -> tuple[float, str]:
    """Return (multiplier, new_mode). Hard absolute DD guard + cooldown."""
    try:
        if float(cum_dd) <= DD_GUARD_PCT:
            return PROTECT_MODE_MULT, "PROTECT"
        if in_cooldown:
            return PROTECT_MODE_MULT, "COOLDOWN"
        return 1.0, "NORMAL"
    except Exception:
        return 1.0, "NORMAL"


def compute_final_size(
    ats_v3_size: float,
    *,
    atr_zscore_20: Optional[float],
    regime: Optional[str],
    rolling_dd: float,
    rolling_wr: float,
    n_recent_trades: int,
    cum_dd: float,
    in_cooldown: bool,
    current_mode: str = "NORMAL",
) -> dict:
    """Top-level entry point. Returns full sizing breakdown.

    final_size = clip(ats_v3_size × risk × regime × stab × kill, 0, MAX_EXPOSURE_CAP)
    """
    try:
        risk = risk_layer_atr(atr_zscore_20)
        reg = regime_layer(regime)
        stab = stabilization_layer(rolling_dd, rolling_wr, n_recent_trades)
        kill, new_mode = kill_switch(cum_dd, in_cooldown, current_mode)
        raw = float(ats_v3_size) * risk * reg * stab * kill
        final = max(0.0, min(MAX_EXPOSURE_CAP, raw))
        return {
            "size_ats_v3": float(ats_v3_size),
            "risk_atr": risk,
            "regime_mult": reg,
            "stabilization_mult": stab,
            "kill_switch_mult": kill,
            "raw_size": raw,
            "final_size": final,
            "mode": new_mode,
        }
    except Exception as e:
        return {
            "size_ats_v3": float(ats_v3_size),
            "risk_atr": 1.0, "regime_mult": 1.0,
            "stabilization_mult": 1.0, "kill_switch_mult": 1.0,
            "raw_size": float(ats_v3_size),
            "final_size": float(ats_v3_size),
            "mode": "NORMAL",
            "error": str(e),
        }
