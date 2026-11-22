"""Robustness Index — the SOLE forward-looking metric.

RI = 0.30·stability + 0.30·regime_neutrality + 0.20·dd_smoothness + 0.20·shadow_divergence_score
RI_core = 0.40·stability + 0.40·regime_neutrality + 0.20·dd_smoothness  (engine-comparable)
"""
from __future__ import annotations

import math
from typing import Sequence

import numpy as np


def compute_robustness_index(
    monthly_pnls: Sequence[float],
    pnl_per_trade: Sequence[float],
    regime_per_trade: Sequence[str],
    shadow_pnl_per_trade: Sequence[float] | None = None,
) -> dict:
    """Returns RI components + composite score in [0, 1]."""
    monthly = np.asarray(monthly_pnls, dtype=float)
    pnl = np.asarray(pnl_per_trade, dtype=float)
    regimes = np.asarray(regime_per_trade)

    # Stability
    pos_months = float((monthly > 0).mean()) if len(monthly) else 0.0
    cv = float(monthly.std(ddof=1) / abs(monthly.mean())) if len(monthly) > 1 and monthly.mean() != 0 else 1.0
    stability = pos_months * 0.5 + (1.0 / (1.0 + cv)) * 0.5

    # Regime neutrality
    high_mask = (regimes == "HIGH")
    high_pnl = float(pnl[high_mask].sum())
    total = float(pnl.sum())
    high_share = (high_pnl / total) if total != 0 else 1.0
    high_trade_share = float(high_mask.mean()) if len(regimes) else 0.0
    excess = max(0.0, high_share - high_trade_share)
    neutrality = float(np.clip(1 - excess / max(high_trade_share, 1e-6), 0, 1))

    # DD smoothness
    eq = np.cumsum(pnl)
    max_dd = float((eq - np.maximum.accumulate(eq)).min()) if len(eq) else 0.0
    smoothness = float(np.clip(1 - abs(max_dd) / max(abs(total), 1e-6) * 5, 0, 1))

    # Shadow divergence
    if shadow_pnl_per_trade is not None and len(shadow_pnl_per_trade) == len(pnl):
        shadow = np.asarray(shadow_pnl_per_trade, dtype=float)
        denom = max(abs(pnl).mean(), 1e-9)
        div = float(np.mean(np.abs(pnl - shadow)) / denom)
        div_score = float(np.clip(1 - div, 0, 1))
    else:
        div_score = 1.0

    ri = stability * 0.30 + neutrality * 0.30 + smoothness * 0.20 + div_score * 0.20
    ri_core = stability * 0.40 + neutrality * 0.40 + smoothness * 0.20

    return {
        "stability": stability,
        "regime_neutrality": neutrality,
        "dd_smoothness": smoothness,
        "shadow_divergence_score": div_score,
        "RI": ri,
        "RI_core": ri_core,
        "diagnostics": {
            "pos_months_ratio": pos_months,
            "monthly_cv": cv,
            "high_pnl_share": high_share,
            "high_trade_share": high_trade_share,
            "max_dd": max_dd,
            "total_pnl": total,
        },
    }
