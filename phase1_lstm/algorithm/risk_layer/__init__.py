"""ATS Robust Execution System — risk/regime/kill-switch runtime layer.

OPT-IN: not wired into gold_live.py automatically. Production sizing
remains _compute_ats_v3_size_fraction unless explicitly invoked.

ATS v3 core decision engine is IMMUTABLE. This package only modulates
EXPOSURE on top of an already-decided trade.

============================================================
FINAL_SYSTEM = "V1_CORE"  (decided: 2026-05-06)
Full comparison Oct-25 → May-26 (520 trades):
  V1_CORE  : +61.09%  — 7/8 months won
  Prod v1  : +54.13%  — 1/8 months won  (Delta = -6.96 pp)
Conclusion: Robust layers degrade all months with positive V1 CORE
because they cut HIGH-regime winners without ever saving a negative month.
Code is preserved; layers are bypassed via BYPASS_ROBUST_LAYERS flag.
============================================================
"""

# ============================================================
# FINAL_SYSTEM — DO NOT CHANGE WITHOUT NEW FULL OOS ANALYSIS
# ============================================================
FINAL_SYSTEM = "V1_CORE"
BYPASS_ROBUST_LAYERS = True  # set False to restore Production v1 full pipeline
from .risk_engine import (
    risk_layer_atr,
    regime_layer,
    stabilization_layer,
    kill_switch,
    compute_final_size,
    REGIME_MULT,
    DD_GUARD_PCT,
    ROLL_DD_PCT,
    ROLL_DD_WINDOW,
    ROLL_WR_WINDOW,
    ROLL_WR_THRESH,
    LOSS_STREAK_BY_REGIME,
    PROTECT_MODE_MULT,
    COOLDOWN_AFTER_STREAK,
    MAX_EXPOSURE_CAP,
)
from .state_tracker import RiskState
from .robustness_index import compute_robustness_index

__all__ = [
    "risk_layer_atr", "regime_layer", "stabilization_layer", "kill_switch",
    "compute_final_size", "RiskState", "compute_robustness_index",
    "REGIME_MULT", "DD_GUARD_PCT", "ROLL_DD_PCT", "ROLL_DD_WINDOW",
    "ROLL_WR_WINDOW", "ROLL_WR_THRESH", "LOSS_STREAK_BY_REGIME",
    "PROTECT_MODE_MULT", "COOLDOWN_AFTER_STREAK", "MAX_EXPOSURE_CAP",
]
