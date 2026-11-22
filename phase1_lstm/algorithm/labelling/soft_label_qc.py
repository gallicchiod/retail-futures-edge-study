"""Soft-label QC utilities.

We validate the dense supervision target `pivot_within_N_soft`.

Historically the project used fixed density bands (e.g. %>0.1 in [3,10]).
Those bands implicitly assume a certain hard-pivot density. After label sweeps,
hard pivot density can drift, and the *expected* `pivot_within_N_soft` density
changes deterministically with:

- hard pivot density (pivots / bars)
- lookahead_bars
- pivot_within_mode (binary/linear/exp/gaussian)
- tau/sigma

This module provides an optional "auto_expected" mode that derives QC bands
from an analytical approximation so QC does not fail just because hard-pivot
density moved to a different regime.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

import numpy as np


@dataclass(frozen=True)
class SoftLabelQCBands:
    pct01_min: float
    pct01_max: float
    pct03_min: float
    pct03_max: float
    exp01: Optional[float] = None
    exp03: Optional[float] = None
    k01: Optional[int] = None
    k03: Optional[int] = None


def _clamp(x: float, lo: float, hi: float) -> float:
    return float(max(lo, min(hi, x)))


def k_for_threshold(
    thr: float,
    *,
    lookahead_bars: int,
    within_mode: str,
    tau_bars: Optional[float],
) -> int:
    """Max distance (in bars ahead) such that the soft weight is > thr.

    Matches `LabellingManager.add_ml_direction_targets` semantics:
    - dist in [1, lookahead] maps to x=dist-1 with weight w(x)
    - w(0)=1 and decreases with x
    """
    la = int(max(1, lookahead_bars))
    t = float(thr)
    if t <= 0.0:
        return la

    mode = str(within_mode or "gaussian").strip().lower()
    if mode in ("binary",):
        return la

    if mode in ("linear", "triangular", "triangle"):
        # w = 1 - x/(la-1), x=dist-1
        # w>t => dist < 1 + (1-t)*(la-1)
        if la <= 1:
            return 1
        return int(max(1, np.floor(1.0 + (1.0 - t) * float(max(1, la - 1)))))

    if mode in ("exp", "exponential"):
        # w = exp(-x/tau)
        tau = float(tau_bars) if (tau_bars is not None and float(tau_bars) > 0) else max(1.0, float(la) / 4.0)
        return int(max(1, np.floor(1.0 + tau * float(np.log(1.0 / t)))))

    # gaussian (default)
    sigma = float(tau_bars) if (tau_bars is not None and float(tau_bars) > 0) else max(1.0, float(la) / 6.0)
    return int(max(1, np.floor(1.0 + sigma * float(np.sqrt(2.0 * np.log(1.0 / t))))))


def expected_pct_within_k(pivot_density_ratio: float, *, k: int) -> float:
    """Approximate P(next pivot occurs within k bars) in percent.

    Uses a Bernoulli / geometric approximation assuming independent pivot events
    with per-bar probability p = pivot_density_ratio.
    """
    p = _clamp(float(pivot_density_ratio), 0.0, 1.0)
    kk = int(max(1, k))
    # 1 - (1-p)^k
    return float(100.0 * (1.0 - (1.0 - p) ** float(kk)))


def resolve_soft_label_qc_bands(
    qc_cfg: Optional[Dict[str, Any]],
    *,
    pivot_density_ratio: float,
    lookahead_bars: int,
    within_mode: str,
    tau_bars: Optional[float],
) -> Tuple[SoftLabelQCBands, str]:
    """Return QC bands and the selected mode.

    Supported modes:
    - fixed (default): use pct_gt_0p1_min/max and pct_gt_0p3_min/max
    - auto_expected: derive bands from expected_pct (with tolerances)
    """
    cfg = qc_cfg if isinstance(qc_cfg, dict) else {}
    mode = str(cfg.get("mode", "fixed") or "fixed").strip().lower()
    if mode in ("auto", "auto_expected", "expected"):
        k01 = k_for_threshold(0.1, lookahead_bars=lookahead_bars, within_mode=within_mode, tau_bars=tau_bars)
        k03 = k_for_threshold(0.3, lookahead_bars=lookahead_bars, within_mode=within_mode, tau_bars=tau_bars)
        exp01 = expected_pct_within_k(pivot_density_ratio, k=k01)
        exp03 = expected_pct_within_k(pivot_density_ratio, k=k03)

        # Tolerances: keep bands reasonably tight around expectation,
        # but not so tight that minor density drift fails runs.
        lo01 = float(cfg.get("auto_pct01_lo_mult", 0.75))
        hi01 = float(cfg.get("auto_pct01_hi_mult", 1.50))
        lo03 = float(cfg.get("auto_pct03_lo_mult", 0.70))
        hi03 = float(cfg.get("auto_pct03_hi_mult", 1.70))

        pct01_min = _clamp(exp01 * lo01, 0.20, 60.0)
        pct01_max = _clamp(exp01 * hi01, pct01_min + 0.20, 85.0)
        pct03_min = _clamp(exp03 * lo03, 0.05, 40.0)
        pct03_max = _clamp(exp03 * hi03, pct03_min + 0.10, 60.0)

        return (
            SoftLabelQCBands(
                pct01_min=pct01_min,
                pct01_max=pct01_max,
                pct03_min=pct03_min,
                pct03_max=pct03_max,
                exp01=exp01,
                exp03=exp03,
                k01=int(k01),
                k03=int(k03),
            ),
            "auto_expected",
        )

    # fixed (default)
    pct01_min = float(cfg.get("pct_gt_0p1_min", 3.0))
    pct01_max = float(cfg.get("pct_gt_0p1_max", 10.0))
    pct03_min = float(cfg.get("pct_gt_0p3_min", 1.0))
    pct03_max = float(cfg.get("pct_gt_0p3_max", 4.0))
    return SoftLabelQCBands(pct01_min, pct01_max, pct03_min, pct03_max), "fixed"
