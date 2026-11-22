"""
Entry Engine V2
===============
Multi-variant asymmetric execution engine for XAU/USD trading system.

Background
----------
Entry Engine V1 demonstrated that confirmation-based entry improves:
  - Profit Factor (+0.054)
  - Win Rate (+1.3%)
  - SFL% (−4.4%)
  - SHORT PF (+0.297)
  - Max Drawdown (−1.37%)

But V1's weakness: trade count falls ~35%, net PnL drops ~4.3%.
Too many good opportunities lost due to uniform confirmation requirement.

Solution (V2)
-------------
V2 introduces *asymmetric and tunable* confirmation logic to preserve
most of the quality gains while recovering trade density.

Variants implemented
--------------------
A  ASYMMETRIC_CONFIRMATION
     LONG  → baseline entry at open[t+1] (no confirmation required)
     SHORT → V1 confirmation required, entry at open[t+2]
     Rationale: SHORT benefits most from confirmation; LONG less so.

B  FAST_OR_CONFIRMED
     If bar[t+1] confirms → enter at open[t+2] (full quality entry)
     If bar[t+1] does NOT confirm but bar[t+1] does NOT strongly reverse
       → fallback: enter at open[t+1] (baseline timing, weaker entry)
     If bar[t+1] strongly reverses → skip entirely
     Rationale: recover confirmed trades at t+2 AND also recover
     non-confirmed but non-reversing signals at t+1, while only
     blocking definitive reversals.

C  SHORT_STRICT_LONG_LIGHT
     LONG  → lighter condition: bar[t+1] must not be strongly bearish
             (defined by anti_whipsaw_threshold_atr)
     SHORT → strict condition: candle confirmation + optional minimum
             bearish strength
     Rationale: direction-asymmetric thresholds per side.

D  DELAY_WINDOW
     Signal at t.  Entry window = [t+1, t+2] (causal).
     Enter at first bar in window that satisfies the acceptance condition.
     Acceptance: bar must close in signal direction (candle confirm).
     If no bar in window confirms → skip.
     Rationale: V1 always waits until t+2.  D may enter at t+1 if that
     bar already confirms, recovering some fast trades.

E  ANTI_WHIPSAW_ONLY
     Keep baseline timing (enter at open[t+1]).
     Skip ONLY if bar[t+1] strongly invalidates the signal.
     Strong invalidation = bar[t+1] range exceeds anti_whipsaw_threshold_atr
     in the OPPOSITE direction of the signal.
     Rationale: minimal filter, maximum density; only removes clear whipsaws.

F  CONFIRMED_FULL_UNCONFIRMED_HALF  (analysis/simulation only)
     Confirmed entry → full participation (weight=1.0)
     Unconfirmed entry → half participation (weight=0.5)
     Recorded as separate "effective" and "nominal" PnL.
     NOTE: this variant is analysis-only; the current replay engine uses
     fixed position sizing.  PnL is scaled post-hoc to simulate sizing.

Usage
-----
    from algorithm.execution.entry_engine_v2 import (
        EntryEngineV2Config,
        VARIANT_NAMES,
        run_causal_replay_v2,
    )
    cfg = EntryEngineV2Config.preset_A()
    trades = run_causal_replay_v2(signals_df, run_id, exec_cfg, cost_cfg,
                                   entry_engine_cfg=cfg)

All variants are fully causal:
  - Decision at bar t uses only data up to close[t]
  - Entry at open[t+1] or open[t+2] only, never retrospective
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd


# ══════════════════════════════════════════════════════════════════════════════
# Variant registry
# ══════════════════════════════════════════════════════════════════════════════

VARIANT_NAMES = {
    "baseline":   "Baseline (immediate t+1 entry)",
    "v1":         "Entry Engine V1 (uniform candle confirmation)",
    "A":          "Asymmetric Confirmation (LONG fast / SHORT confirmed)",
    "B":          "Fast-or-Confirmed (fallback on non-reversal)",
    "C":          "Short-Strict / Long-Light (asymmetric thresholds)",
    "D":          "Delay Window (enter first confirming bar in [t+1, t+2])",
    "E":          "Anti-Whipsaw Only (skip strong reversals, else baseline)",
    "F":          "Confirmed-Full / Unconfirmed-Half (analysis simulation)",
    # Decision-based variants — Phase 2
    "G":          "Decision-Asymmetric (LONG fast / SHORT delay-window)",
    "H":          "Confidence-Routed (high-conf fast, low-conf delay-window)",
    "I":          "Isolation-Routed (isolated signal fast, clustered delay-window)",
}


# ══════════════════════════════════════════════════════════════════════════════
# Configuration
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class EntryEngineV2Config:
    """Configuration for Entry Engine V2.

    A single config object covers all V2 variants.  Select a variant
    by using the preset classmethods (``preset_A()``, etc.) or by
    constructing directly.

    Key parameters
    --------------
    variant : str
        Identifier for logging/reporting.  Does not control logic.
        Logic is driven by the individual boolean/threshold fields below.

    require_confirmation_long : bool
        If True, LONG signals require candle confirmation at bar[t+1]
        before entering at open[t+2].

    require_confirmation_short : bool
        If True, SHORT signals require candle confirmation at bar[t+1]
        before entering at open[t+2].

    confirm_mode_long / confirm_mode_short : str
        "candle"    — bar[t+1] must close in signal direction.
        "momentum"  — bar[t+1] close must not reverse below/above signal bar close.
        "none"      — no confirmation required (same as require_confirmation=False).

    allow_unconfirmed_fallback : bool
        Used by Variant B.  If True, a signal that fails confirmation may
        still enter at open[t+1] if it does NOT strongly reverse.

    fallback_anti_reversal_atr : float
        Variant B fallback threshold.  A non-confirmed bar triggers fast
        fallback entry ONLY IF bar[t+1] did not move > this × ATR in the
        opposing direction from open[t+1].
        0.0 = always allow fallback (degenerate, equivalent to baseline).

    anti_whipsaw_threshold_atr : float
        Variant C/E.  Skip entry if bar[t+1] has moved > this × ATR in the
        direction OPPOSITE to the signal (measures from open[t+1] to close[t+1]).
        0.0 = disabled (never skip due to whipsaw).
        Typical value: 0.5–1.5.

    short_min_confirm_atr : float
        Variant C extra strictness for SHORT.  Require that bar[t+1] moves
        at least this × ATR in the SHORT direction (bearish) before confirming.
        0.0 = no extra strictness beyond basic candle check.

    entry_window_bars : int
        Variant D window size.  Must be ≥ 1.
        1 = check only bar[t+1] (enter at t+1 or t+2).
        2 = check bars t+1 and t+2 (enter at first confirmed, up to t+3).

    max_overshoot_atr : float
        Inherited from V1.  Skip if confirmation bar moved > this × ATR
        in the signal direction beyond open[t+1].
        0.0 = disabled.
    """

    variant: str = "custom"

    # ── Per-direction confirmation ────────────────────────────────────────────
    require_confirmation_long:  bool = False
    require_confirmation_short: bool = False

    confirm_mode_long:  str = "candle"   # "candle" | "momentum" | "none"
    confirm_mode_short: str = "candle"   # "candle" | "momentum" | "none"

    # ── Variant B: fallback on non-confirmed but non-reversing signals ────────
    allow_unconfirmed_fallback:    bool  = False
    fallback_anti_reversal_atr:    float = 0.5   # bars[t+1] must not move > this × ATR against

    # ── Variant C/E: anti-whipsaw and direction-specific strictness ───────────
    anti_whipsaw_threshold_atr:    float = 0.0   # 0.0 = disabled
    short_min_confirm_atr:         float = 0.0   # 0.0 = disabled

    # ── Variant D: entry window ───────────────────────────────────────────────
    entry_window_bars:             int   = 1     # bars to scan (1=only t+1, 2=t+1 or t+2)

    # ── V1-compatible overshoot guard ─────────────────────────────────────────
    max_overshoot_atr:             float = 0.0   # 0.0 = disabled

    # ── Variant G: LONG fast, SHORT delay-window (asymmetric windows) ─────────
    # LONG: no confirmation required (baseline t+1 timing)
    # SHORT: delay-window logic (check close[bar_i-1] over window of 2 bars)
    # This is the most natural next candidate after the causality fix
    # demonstrated SHORT benefits most from confirmation.
    # (Implemented by routing per-direction with entry_window_bars only on SHORT.)
    # Note: handled via require_confirmation_long=False, require_confirmation_short=True,
    #       entry_window_bars=2 for the overall config; the engine routes per-direction.

    # ── Variant H/I: decision-based routing fields ────────────────────────────
    # Confidence threshold: signals with confidence_score >= this → fast entry
    # Signals below → delay-window entry (same as D)
    confidence_fast_threshold: float = 0.0   # 0.0 = disabled (all same path)

    # Isolation threshold: bars_since_prev_signal >= this → treat as isolated
    isolation_fast_bars: int = 0             # 0 = disabled (all same path)

    # ── Variant F: analysis sizing (post-hoc scaling, not live execution) ─────
    unconfirmed_size_fraction:     float = 0.5   # fraction of position for unconfirmed entry

    # ─────────────────────────────────────────────────────────────────────────
    # Factory presets
    # ─────────────────────────────────────────────────────────────────────────

    @classmethod
    def preset_baseline(cls) -> "EntryEngineV2Config":
        """Exact baseline: enter at open[t+1] for all signals, no confirmation."""
        return cls(
            variant="baseline",
            require_confirmation_long=False,
            require_confirmation_short=False,
        )

    @classmethod
    def preset_v1(cls) -> "EntryEngineV2Config":
        """Replicate Entry Engine V1: uniform candle confirmation, enter at t+2."""
        return cls(
            variant="v1",
            require_confirmation_long=True,
            require_confirmation_short=True,
            confirm_mode_long="candle",
            confirm_mode_short="candle",
        )

    @classmethod
    def preset_A(cls) -> "EntryEngineV2Config":
        """Variant A — Asymmetric: LONG fast (t+1), SHORT confirmed (t+2)."""
        return cls(
            variant="A",
            require_confirmation_long=False,
            require_confirmation_short=True,
            confirm_mode_short="candle",
        )

    @classmethod
    def preset_B(cls) -> "EntryEngineV2Config":
        """Variant B — Fast-or-Confirmed.

        Both directions try confirmation first; if confirmation fails but
        bar[t+1] did not reverse strongly, fall back to t+1 open entry.
        Strong reversal threshold = 0.5 × ATR.
        """
        return cls(
            variant="B",
            require_confirmation_long=True,
            require_confirmation_short=True,
            confirm_mode_long="candle",
            confirm_mode_short="candle",
            allow_unconfirmed_fallback=True,
            fallback_anti_reversal_atr=0.5,
        )

    @classmethod
    def preset_C(cls) -> "EntryEngineV2Config":
        """Variant C — Short-Strict / Long-Light.

        LONG: anti-whipsaw guard only (skip if bar[t+1] moves strongly against).
        SHORT: full candle confirmation + minimum bearish strength 0.3 × ATR.
        """
        return cls(
            variant="C",
            require_confirmation_long=False,
            require_confirmation_short=True,
            confirm_mode_short="candle",
            anti_whipsaw_threshold_atr=0.8,   # LONG skipped if whipsaw > 0.8×ATR against
            short_min_confirm_atr=0.0,          # SHORT: candle confirm only (no extra ATR gate)
        )

    @classmethod
    def preset_D(cls) -> "EntryEngineV2Config":
        """Variant D — Delay Window.

        Allow entry at first bar in [t+1, t+2] that satisfies candle confirmation.
        If t+1 confirms → enter at open[t+1] immediately (fast confirmed entry).
        If t+1 does not confirm but t+2 does → enter at open[t+2].
        If neither confirms → skip.
        """
        return cls(
            variant="D",
            require_confirmation_long=True,
            require_confirmation_short=True,
            confirm_mode_long="candle",
            confirm_mode_short="candle",
            entry_window_bars=2,   # scan t+1 and t+2
        )

    @classmethod
    def preset_E(cls) -> "EntryEngineV2Config":
        """Variant E — Anti-Whipsaw Only.

        Baseline timing (open[t+1]) for all signals.
        Skip ONLY if bar[t+1] moved > 0.8 × ATR in the OPPOSING direction.
        """
        return cls(
            variant="E",
            require_confirmation_long=False,
            require_confirmation_short=False,
            anti_whipsaw_threshold_atr=0.8,
        )

    @classmethod
    def preset_F(cls) -> "EntryEngineV2Config":
        """Variant F — Confirmed-Full / Unconfirmed-Half (analysis simulation).

        Enter all signals at baseline timing (open[t+1]).
        Confirmed signals → weight 1.0 (full pnl).
        Unconfirmed signals → weight 0.5 (half pnl, simulated sizing).
        """
        return cls(
            variant="F",
            require_confirmation_long=True,
            require_confirmation_short=True,
            confirm_mode_long="candle",
            confirm_mode_short="candle",
            allow_unconfirmed_fallback=True,
            fallback_anti_reversal_atr=0.0,     # always allow fallback
            unconfirmed_size_fraction=0.5,
        )

    @classmethod
    def preset_G(cls) -> "EntryEngineV2Config":
        """Variant G — Decision-Asymmetric (LONG fast / SHORT delay-window).

        LONG:  no confirmation required → enter at open[t+1] always.
        SHORT: delay-window logic → check close[bar_i-1] over window [t+1, t+2];
               enter at first bar whose prior close confirms; else skip.

        Rationale: Evidence shows SHORT trades benefit most from confirmation.
        LONG trades lose too much opportunity with confirmation requirement.
        This variant preserves LONG density while adding discipline to SHORT.

        Causality: same invariant as Variant D — entry at open[bar_k] uses
        close[bar_k-1] for SHORT; LONG uses no close data beyond signal bar.
        """
        return cls(
            variant="G",
            require_confirmation_long=False,
            require_confirmation_short=True,
            confirm_mode_long="none",
            confirm_mode_short="candle",
            entry_window_bars=2,   # SHORT uses delay-window; LONG ignored (no confirm)
        )

    @classmethod
    def preset_H(cls) -> "EntryEngineV2Config":
        """Variant H — Confidence-Routed entry.

        High-confidence signals (confidence_score >= threshold) → fast baseline entry.
        Low-confidence signals → delay-window entry (same as Variant D).

        Rationale: if strong signal confidence predicts fast follow-through,
        use it to choose fast entry. Weak-confidence signals get more patience.

        Threshold 0.6 is set based on exploration of the confidence_score distribution.
        (Calibrated to create roughly 50/50 split between fast and delay paths.)
        """
        return cls(
            variant="H",
            require_confirmation_long=True,
            require_confirmation_short=True,
            confirm_mode_long="candle",
            confirm_mode_short="candle",
            entry_window_bars=2,
            confidence_fast_threshold=0.60,  # >= 0.60 → fast; < 0.60 → delay-window
        )

    @classmethod
    def preset_I(cls) -> "EntryEngineV2Config":
        """Variant I — Isolation-Routed entry.

        Isolated signals (bars_since_prev_signal >= threshold) → fast baseline entry.
        Clustered signals (bars_since_prev_signal < threshold) → delay-window entry.

        Rationale: isolated signals have had time to develop; no recent conflicting
        signals means more directional clarity. Clustered signals in noisy zones
        benefit from a confirmation gate.

        Threshold 10 bars (roughly 2.5 hours on 15-min chart).
        """
        return cls(
            variant="I",
            require_confirmation_long=True,
            require_confirmation_short=True,
            confirm_mode_long="candle",
            confirm_mode_short="candle",
            entry_window_bars=2,
            isolation_fast_bars=10,  # >= 10 bars since prev signal → fast; else delay-window
        )

    # ─────────────────────────────────────────────────────────────────────────
    # Serialisation
    # ─────────────────────────────────────────────────────────────────────────

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "EntryEngineV2Config":
        cfg = cls()
        for field_name in [
            "variant",
            "confirm_mode_long", "confirm_mode_short",
        ]:
            if field_name in d:
                setattr(cfg, field_name, str(d[field_name]))
        for field_name in [
            "require_confirmation_long", "require_confirmation_short",
            "allow_unconfirmed_fallback",
        ]:
            if field_name in d:
                setattr(cfg, field_name, bool(d[field_name]))
        for field_name in [
            "fallback_anti_reversal_atr", "anti_whipsaw_threshold_atr",
            "short_min_confirm_atr", "max_overshoot_atr",
            "unconfirmed_size_fraction", "confidence_fast_threshold",
        ]:
            if field_name in d:
                setattr(cfg, field_name, float(d[field_name]))
        for field_name in ["entry_window_bars", "isolation_fast_bars"]:
            if field_name in d:
                setattr(cfg, field_name, max(0, int(d[field_name])))
        return cfg

    def to_dict(self) -> Dict[str, Any]:
        return {
            "variant": self.variant,
            "require_confirmation_long":  self.require_confirmation_long,
            "require_confirmation_short": self.require_confirmation_short,
            "confirm_mode_long":          self.confirm_mode_long,
            "confirm_mode_short":         self.confirm_mode_short,
            "allow_unconfirmed_fallback": self.allow_unconfirmed_fallback,
            "fallback_anti_reversal_atr": self.fallback_anti_reversal_atr,
            "anti_whipsaw_threshold_atr": self.anti_whipsaw_threshold_atr,
            "short_min_confirm_atr":      self.short_min_confirm_atr,
            "entry_window_bars":          self.entry_window_bars,
            "max_overshoot_atr":          self.max_overshoot_atr,
            "unconfirmed_size_fraction":  self.unconfirmed_size_fraction,
            "confidence_fast_threshold":  self.confidence_fast_threshold,
            "isolation_fast_bars":        self.isolation_fast_bars,
        }


# ══════════════════════════════════════════════════════════════════════════════
# Internal confirmation helpers
# ══════════════════════════════════════════════════════════════════════════════

def _candle_confirms(
    direction: int,
    bar_open: float,
    bar_close: float,
) -> bool:
    """True if the bar closes in the signal direction (bullish for LONG, bearish for SHORT)."""
    if direction == 1:
        return bar_close >= bar_open
    else:
        return bar_close <= bar_open


def _momentum_confirms(
    direction: int,
    sig_close: float,
    bar_close: float,
) -> bool:
    """True if price has not reversed past the signal bar close."""
    if direction == 1:
        return bar_close >= sig_close
    else:
        return bar_close <= sig_close


def _whipsaw_detected(
    direction: int,
    bar_open: float,
    bar_close: float,
    bar_atr: float,
    threshold_atr: float,
) -> bool:
    """True if bar moved > threshold_atr × ATR in the OPPOSITE direction from open."""
    if threshold_atr <= 0 or bar_atr <= 0:
        return False
    # Opposing direction move from open
    if direction == 1:   # LONG signal → opposing = bearish (open→close goes down)
        opposing_move = max(0.0, bar_open - bar_close)
    else:                # SHORT signal → opposing = bullish (open→close goes up)
        opposing_move = max(0.0, bar_close - bar_open)
    return opposing_move > threshold_atr * bar_atr


def _overshoot_detected(
    direction: int,
    bar_open: float,
    bar_close: float,
    bar_atr: float,
    max_overshoot: float,
) -> bool:
    """True if bar moved > max_overshoot × ATR in the signal direction (chasing guard)."""
    if max_overshoot <= 0 or bar_atr <= 0:
        return False
    if direction == 1:
        run = max(0.0, bar_close - bar_open)
    else:
        run = max(0.0, bar_open - bar_close)
    return run > max_overshoot * bar_atr


def _min_confirm_strength_met(
    direction: int,
    bar_open: float,
    bar_close: float,
    bar_atr: float,
    min_atr: float,
) -> bool:
    """True if the bar moved at least min_atr × ATR in the signal direction."""
    if min_atr <= 0:
        return True
    if direction == 1:
        move = max(0.0, bar_close - bar_open)
    else:
        move = max(0.0, bar_open - bar_close)
    return move >= min_atr * bar_atr


def _check_single_bar_confirmation(
    cfg: EntryEngineV2Config,
    direction: int,
    sig_bar_close: float,
    confirm_bar: int,
    open_arr: np.ndarray,
    close_arr: np.ndarray,
    atr_arr: np.ndarray,
) -> bool:
    """Return True if confirm_bar satisfies direction confirmation for the given config."""
    c_open  = float(open_arr[confirm_bar])
    c_close = float(close_arr[confirm_bar])
    c_atr   = max(float(atr_arr[confirm_bar]), 1e-4)

    mode = cfg.confirm_mode_long if direction == 1 else cfg.confirm_mode_short

    if mode == "none":
        basic_ok = True
    elif mode == "candle":
        basic_ok = _candle_confirms(direction, c_open, c_close)
    elif mode == "momentum":
        basic_ok = _momentum_confirms(direction, sig_bar_close, c_close)
    else:
        basic_ok = True  # graceful degradation

    if not basic_ok:
        return False

    # Short-specific minimum strength check (Variant C)
    if direction == -1 and cfg.short_min_confirm_atr > 0:
        if not _min_confirm_strength_met(direction, c_open, c_close, c_atr,
                                          cfg.short_min_confirm_atr):
            return False

    # Overshoot guard (chasing protection)
    if cfg.max_overshoot_atr > 0:
        if _overshoot_detected(direction, c_open, c_close, c_atr,
                               cfg.max_overshoot_atr):
            return False

    return True


# ══════════════════════════════════════════════════════════════════════════════
# Causal replay — Entry Engine V2
# ══════════════════════════════════════════════════════════════════════════════

def run_causal_replay_v2(
    signals_df: pd.DataFrame,
    run_id: str,
    exec_cfg: Dict[str, Any],
    cost_cfg: Dict[str, Any],
    *,
    entry_engine_cfg: Optional[EntryEngineV2Config] = None,
    force_close_end: bool = True,
    return_state: bool = False,
) -> List[Dict]:
    """Bar-by-bar forward-only causal replay with Entry Engine V2.

    Supports all V2 variants through ``EntryEngineV2Config``.
    Falls back to baseline behaviour when all confirmation flags are False
    and all threshold guards are 0.

    Entry timing summary
    --------------------
    All entries strictly causal (no look-ahead):
    - Baseline:    signal@t → open[t+1]
    - Confirmed:   signal@t → check close[t+1] → open[t+2] (if confirmed)
    - Variant D:   signal@t → check close[t] (signal bar) → if confirms, open[t+1];
                               else check close[t+1] → if confirms, open[t+2]; else skip
                   (window iterates entry bars; each uses prev-bar close as confirm)
    - Variant E:   signal@t → check close[t] (signal bar) for whipsaw → open[t+1] if safe
    - Variant C:   signal@t for LONG: check close[t] for whipsaw → open[t+1] if safe
                   signal@t for SHORT: check close[t+1] confirm → open[t+2] if confirmed
    - Variant B:   signal@t → check close[t+1]:
                      confirmed    → open[t+2]
                      not confirmed but no strong reversal → open[t+2] (fallback)
                      strong reversal → skip
    - Variant F:   confirmed → open[t+2], weight=1.0
                   not confirmed (no reversal) → open[t+2], weight=0.5 (analysis scaling)

    CAUSALITY INVARIANT
    -------------------
    **Rule**: entry at open[bar_k] may only use data from bars ≤ bar_k−1.
    open[bar_k] comes at the START of bar k. close[bar_k] comes at the END.
    Using close[bar_k] to decide entry at open[bar_k] is a look-ahead.

    All variants satisfy this rule:
    - Variant D window: checks close[bar_i−1] to enter at open[bar_i]
    - Variant E/C anti-whipsaw: checks close[sig_bar] = close[t] to enter at open[t+1]
    - Variant B/F fallback: checks close[t+1] to enter at open[t+2]
    - Standard confirmation: checks close[t+1] to enter at open[t+2]
    """
    if entry_engine_cfg is None:
        entry_engine_cfg = EntryEngineV2Config()

    cfg = entry_engine_cfg

    # ── Execution parameters ──────────────────────────────────────────────────
    sl_mult    = float(exec_cfg.get("stop_loss_atr_mult") or 1.25)
    tp_mult    = float(exec_cfg.get("take_profit_atr_mult") or 2.5)
    time_stop  = int(exec_cfg.get("time_stop_bars") or 240)
    cooldown   = int(exec_cfg.get("cooldown_bars") or 3)
    min_hold   = max(1, int(exec_cfg.get("min_hold_bars") or 1))
    exit_on_opp = bool(exec_cfg.get("exit_on_opposite", True))
    loss_cluster_enabled   = bool(exec_cfg.get("loss_cluster_cooldown_enabled", False))
    loss_cluster_trigger   = int(exec_cfg.get("loss_cluster_trigger_consecutive_losses") or 0)
    loss_cluster_extra_cd  = int(exec_cfg.get("loss_cluster_extra_cooldown_bars") or 0)
    loss_cluster_side_spec = bool(exec_cfg.get("loss_cluster_side_specific", True))
    cost_pct   = float(cost_cfg.get("cost_per_trade_pct", 0.0164))
    slip_pct   = float(cost_cfg.get("slippage_pct", 0.01))
    total_cost = cost_pct + slip_pct
    # ── Runtime cost assertion: production standard is 0.0264% round-trip ─────
    _PRODUCTION_COST = 0.0264
    if abs(total_cost - _PRODUCTION_COST) > 1e-6:
        raise RuntimeError(
            f"COST MODEL VIOLATION in run_causal_replay_v2: total_cost={total_cost:.6f} "
            f"!= production standard {_PRODUCTION_COST}. "
            f"cost_pct={cost_pct}, slip_pct={slip_pct}. "
            "Fix cost_cfg to use cost_per_trade_pct=0.0164 + slippage_pct=0.01."
        )

    variant_tag = cfg.variant

    # ── Data arrays ───────────────────────────────────────────────────────────
    df = signals_df.copy()
    df = df.sort_values("timestamp").reset_index(drop=True)
    n = len(df)

    open_arr  = pd.to_numeric(df.get("open",  pd.Series([0.0]*n)), errors="coerce").fillna(0.0).to_numpy(float)
    high_arr  = pd.to_numeric(df.get("high",  pd.Series([0.0]*n)), errors="coerce").fillna(0.0).to_numpy(float)
    low_arr   = pd.to_numeric(df.get("low",   pd.Series([0.0]*n)), errors="coerce").fillna(0.0).to_numpy(float)
    close_arr = pd.to_numeric(df.get("close", pd.Series([0.0]*n)), errors="coerce").fillna(0.0).to_numpy(float)
    atr_arr   = pd.to_numeric(df.get("atr",   pd.Series([1e-4]*n)), errors="coerce").fillna(1e-4).to_numpy(float)
    sig_arr   = pd.to_numeric(df.get("signal",pd.Series([0]*n)),   errors="coerce").fillna(0).to_numpy(int)
    ts_arr    = pd.to_datetime(df["timestamp"], utc=True, errors="coerce").to_numpy()

    score_buy_arr  = pd.to_numeric(df.get("score_buy",  pd.Series([0.0]*n)), errors="coerce").fillna(0.0).to_numpy(float)
    score_sell_arr = pd.to_numeric(df.get("score_sell", pd.Series([0.0]*n)), errors="coerce").fillna(0.0).to_numpy(float)
    reason_arr     = df.get("signal_reason", pd.Series(["UNKNOWN"]*n)).to_numpy(object)
    prob_buy_arr   = pd.to_numeric(df.get("lstm_buy_prob",    pd.Series([0.0]*n)), errors="coerce").fillna(0.0).to_numpy(float)
    prob_sell_arr  = pd.to_numeric(df.get("lstm_sell_prob",   pd.Series([0.0]*n)), errors="coerce").fillna(0.0).to_numpy(float)
    conf_arr       = pd.to_numeric(df.get("confidence_score", pd.Series([0.0]*n)), errors="coerce").fillna(0.0).to_numpy(float)
    regime_arr     = df.get("regime_type", pd.Series(["UNKNOWN"]*n)).fillna("UNKNOWN").astype(str).to_numpy(object)
    quality_arr    = pd.to_numeric(df.get("lstm_quality_score", pd.Series([0.0]*n)), errors="coerce").fillna(0.0).to_numpy(float)
    # Decision-routing fields (Variants H and I)
    bars_since_arr = pd.to_numeric(df.get("bars_since_prev_signal", pd.Series([999]*n)), errors="coerce").fillna(999).to_numpy(float)

    # ── State ─────────────────────────────────────────────────────────────────
    position        = 0
    entry_bar       = -1
    entry_price     = 0.0
    entry_time_str: Optional[str] = None
    sl_price        = 0.0
    tp_price        = 0.0
    last_exit_bar   = -999
    _meta: Dict[str, Any] = {}
    cumulative_equity = 0.0
    trade_counter   = 0
    trades: List[Dict] = []
    consecutive_losses = 0
    extra_cd_global = -999
    extra_cd_side   = {1: -999, -1: -999}

    # Pending signal state
    # pending_signal: {signal_bar, direction, meta, window_checked}
    pending_signal: Optional[Dict[str, Any]] = None

    # ─────────────────────────────────────────────────────────────────────────
    def _ts(i: int) -> Optional[str]:
        try:
            t = ts_arr[i]
            return pd.Timestamp(t).isoformat() if t is not None and not pd.isna(t) else None
        except Exception:
            return None

    def _cooldown_ok(sig_bar: int, direction: int, entry_bar_i: int) -> bool:
        """Check that cooldown and loss-cluster constraints are satisfied."""
        if (sig_bar - last_exit_bar) < cooldown:
            return False
        if (
            loss_cluster_enabled
            and loss_cluster_trigger > 0
            and loss_cluster_extra_cd > 0
        ):
            if loss_cluster_side_spec:
                if entry_bar_i < int(extra_cd_side.get(direction, -999)):
                    return False
            else:
                if entry_bar_i < int(extra_cd_global):
                    return False
        return True

    def _open_position(direction: int, entry_bar_i: int, sig_meta: Dict, confirmed: bool) -> None:
        nonlocal position, entry_bar, entry_price, entry_time_str, sl_price, tp_price, _meta
        ep    = float(open_arr[entry_bar_i])
        e_atr = max(float(atr_arr[entry_bar_i]), 1e-4)
        if ep <= 0:
            return
        position      = direction
        entry_bar     = entry_bar_i
        entry_price   = ep
        entry_time_str = _ts(entry_bar_i)
        sl_price      = ep - direction * sl_mult * e_atr
        tp_price      = ep + direction * tp_mult * e_atr
        _meta         = dict(sig_meta)
        _meta["confirmed"] = confirmed

    def _record_trade(exit_bar: int, exit_p: float, exit_rsn: str, size_frac: float = 1.0) -> None:
        nonlocal cumulative_equity, trade_counter, consecutive_losses, position, last_exit_bar, _meta, pending_signal
        nonlocal extra_cd_global, extra_cd_side
        closed_side = int(position)
        bars_held = exit_bar - entry_bar
        if position == 1:
            gross = (exit_p - entry_price) / entry_price * 100.0
            mae = max(0.0, (entry_price - min(low_arr[entry_bar:exit_bar+1])) / entry_price * 100.0)
            mfe = max(0.0, (max(high_arr[entry_bar:exit_bar+1]) - entry_price) / entry_price * 100.0)
        else:
            gross = (entry_price - exit_p) / entry_price * 100.0
            mae = max(0.0, (max(high_arr[entry_bar:exit_bar+1]) - entry_price) / entry_price * 100.0)
            mfe = max(0.0, (entry_price - min(low_arr[entry_bar:exit_bar+1])) / entry_price * 100.0)

        gross_scaled = gross * size_frac
        net_scaled   = gross_scaled - total_cost
        cumulative_equity += net_scaled
        trade_counter += 1
        trades.append({
            "trade_id": f"T{trade_counter:04d}",
            "run_id": run_id,
            "symbol": "XAUUSD",
            "signal_emit_time": _meta.get("signal_emit_time"),
            "entry_time": entry_time_str,
            "exit_time": _ts(exit_bar),
            "side": "BUY" if position == 1 else "SELL",
            "entry_price": round(entry_price, 5),
            "exit_price": round(exit_p, 5),
            "stop_loss": round(sl_price, 5),
            "take_profit": round(tp_price, 5),
            "prob_up": round(float(_meta.get("prob_up", 0.0)), 6),
            "prob_down": round(float(_meta.get("prob_down", 0.0)), 6),
            "confidence": round(float(_meta.get("confidence", 0.0)), 6),
            "score_buy_at_signal": round(float(_meta.get("score_buy", 0.0)), 6),
            "score_sell_at_signal": round(float(_meta.get("score_sell", 0.0)), 6),
            "raw_signal_at_signal": round(float(_meta.get("raw_signal", 0.0)), 6),
            "signal_reason": _meta.get("signal_reason", "UNKNOWN"),
            "regime_type": _meta.get("regime_type", "UNKNOWN"),
            "lstm_quality_score": round(float(_meta.get("lstm_quality_score", 0.0)), 6),
            "confidence_score": round(float(_meta.get("confidence_score", 0.0)), 6),
            "bars_since_prev_signal": float(_meta.get("bars_since_prev_signal", 999)),
            "reason_exit": exit_rsn,
            "gross_pnl": round(gross_scaled, 6),
            "net_pnl": round(net_scaled, 6),
            "gross_pnl_unscaled": round(gross, 6),
            "fees": round(cost_pct, 6),
            "slippage": round(slip_pct, 6),
            "mae": round(mae, 6),
            "mfe": round(mfe, 6),
            "bars_held": bars_held,
            "equity_cumulative": round(cumulative_equity, 6),
            "entry_engine_version": f"v2_{variant_tag}",
            "confirmed": bool(_meta.get("confirmed", True)),
            "size_fraction": round(size_frac, 4),
        })
        if net_scaled < 0:
            consecutive_losses += 1
        else:
            consecutive_losses = 0
        if (
            loss_cluster_enabled
            and loss_cluster_trigger > 0
            and loss_cluster_extra_cd > 0
            and consecutive_losses >= loss_cluster_trigger
        ):
            extra_until = exit_bar + loss_cluster_extra_cd
            if loss_cluster_side_spec:
                extra_cd_side[closed_side] = max(extra_cd_side.get(closed_side, -999), extra_until)
            else:
                extra_cd_global = max(extra_cd_global, extra_until)
        position = 0
        last_exit_bar = exit_bar
        _meta = {}
        pending_signal = None

    # ─────────────────────────────────────────────────────────────────────────
    # Main loop
    # ─────────────────────────────────────────────────────────────────────────

    for bar_i in range(n):
        c_open  = float(open_arr[bar_i])
        c_high  = float(high_arr[bar_i])
        c_low   = float(low_arr[bar_i])
        c_close = float(close_arr[bar_i])
        c_atr   = max(float(atr_arr[bar_i]), 1e-4)

        # ── Step 1: Update open position (exit checks) ────────────────────────
        if position != 0:
            bars_held = bar_i - entry_bar
            should_exit = False
            exit_reason = ""
            exit_price  = 0.0

            # SL
            if position == 1:
                if c_open <= sl_price:
                    should_exit, exit_reason, exit_price = True, "STOP_LOSS_GAP", c_open
                elif c_low <= sl_price:
                    should_exit, exit_reason, exit_price = True, "STOP_LOSS", sl_price
            else:
                if c_open >= sl_price:
                    should_exit, exit_reason, exit_price = True, "STOP_LOSS_GAP", c_open
                elif c_high >= sl_price:
                    should_exit, exit_reason, exit_price = True, "STOP_LOSS", sl_price

            # TP
            if not should_exit:
                if position == 1:
                    if c_open >= tp_price:
                        should_exit, exit_reason, exit_price = True, "TAKE_PROFIT_GAP", c_open
                    elif c_high >= tp_price:
                        should_exit, exit_reason, exit_price = True, "TAKE_PROFIT", tp_price
                else:
                    if c_open <= tp_price:
                        should_exit, exit_reason, exit_price = True, "TAKE_PROFIT_GAP", c_open
                    elif c_low <= tp_price:
                        should_exit, exit_reason, exit_price = True, "TAKE_PROFIT", tp_price

            # Time-stop
            if not should_exit and bars_held >= time_stop:
                should_exit, exit_reason, exit_price = True, "TIME_STOP", c_close

            # Opposite signal
            if not should_exit and exit_on_opp and int(sig_arr[bar_i]) == -position:
                should_exit, exit_reason, exit_price = True, "OPPOSITE_SIGNAL", c_close

            # Min hold
            if should_exit and bars_held < min_hold:
                should_exit = False

            if should_exit:
                _record_trade(
                    bar_i, exit_price, exit_reason,
                    size_frac=float(_meta.get("size_fraction", 1.0)),
                )

        # ── Step 2: Process pending signal ────────────────────────────────────
        if pending_signal is not None and position == 0:
            ps          = pending_signal
            sig_bar     = ps["signal_bar"]
            direction   = ps["direction"]
            sig_meta    = ps["meta"]
            window_bars = ps.get("window_bars", 1)
            sig_close   = float(close_arr[sig_bar])

            req_confirm = (
                cfg.require_confirmation_long if direction == 1
                else cfg.require_confirmation_short
            )

            # ── Variant D window logic ─────────────────────────────────────
            # window_bars > 1: potential ENTRY bars are [sig_bar+1 .. sig_bar+window_bars]
            # For each candidate entry bar, we check the PREVIOUS bar's close.
            #
            # CAUSALITY PROOF:
            #   entry at open[bar_i]  →  decision uses close[bar_i-1]
            #   close[bar_i-1] is fully observed before open[bar_i] starts
            #   → no future data used
            #
            # Window with window_bars=2:
            #   bar_i = sig_bar+1 (= t+1): check close[sig_bar] = close[t]
            #     → if confirms, enter at open[t+1]   (fast: signal bar itself confirmed)
            #   bar_i = sig_bar+2 (= t+2): check close[sig_bar+1] = close[t+1]
            #     → if confirms, enter at open[t+2]   (V1-equivalent fallback)
            #   else → skip

            if window_bars > 1:
                # The window iterates over potential ENTRY bars
                window_start = sig_bar + 1
                window_end   = sig_bar + window_bars
                if bar_i >= window_start and bar_i <= window_end:
                    # Check the PREVIOUS bar's close for confirmation.
                    # This bar (bar_i) is the target ENTRY bar; bar_i-1 is the
                    # confirmation bar whose close we just observed.
                    check_bar = bar_i - 1  # bar that just completed
                    if _check_single_bar_confirmation(
                        cfg, direction, sig_close,
                        check_bar, open_arr, close_arr, atr_arr,
                    ):
                        # Enter at open of bar_i using close[bar_i-1] → CAUSAL
                        entry_bar_i = bar_i
                        if entry_bar_i < n and _cooldown_ok(sig_bar, direction, entry_bar_i):
                            _open_position(direction, entry_bar_i, sig_meta, confirmed=True)
                        pending_signal = None
                    elif bar_i == window_end:
                        # Exhausted window without any bar's prior close confirming → skip
                        pending_signal = None
                elif bar_i > window_end:
                    pending_signal = None

            elif req_confirm:
                # Standard confirmed entry: check bar[sig_bar+1], enter at open[sig_bar+2]
                confirm_bar = sig_bar + 1
                if bar_i == confirm_bar:
                    cb_open  = float(open_arr[confirm_bar])
                    cb_close = float(close_arr[confirm_bar])
                    cb_atr   = max(float(atr_arr[confirm_bar]), 1e-4)

                    confirmed = _check_single_bar_confirmation(
                        cfg, direction, sig_close,
                        confirm_bar, open_arr, close_arr, atr_arr,
                    )

                    if confirmed:
                        # Full confirmed entry at open[t+2]
                        entry_bar_i = confirm_bar + 1
                        if entry_bar_i < n and _cooldown_ok(sig_bar, direction, entry_bar_i):
                            _open_position(direction, entry_bar_i, sig_meta, confirmed=True)
                        pending_signal = None

                    elif cfg.allow_unconfirmed_fallback:
                        # Variant B / F: check if bar anti-reversal threshold allows fallback.
                        # CAUSALITY: We observed close[confirm_bar] = close[t+1].
                        # The causal entry is at open[confirm_bar+1] = open[t+2].
                        # (Entering at open[t+1] after seeing close[t+1] would be a look-ahead.)
                        is_whipsaw = _whipsaw_detected(
                            direction, cb_open, cb_close, cb_atr,
                            cfg.fallback_anti_reversal_atr,
                        )
                        if not is_whipsaw:
                            # Fallback: enter at open[confirm_bar+1] = open[t+2] (CAUSAL)
                            entry_bar_i = confirm_bar + 1
                            size_frac = cfg.unconfirmed_size_fraction if cfg.variant == "F" else 1.0
                            if entry_bar_i < n and _cooldown_ok(sig_bar, direction, entry_bar_i):
                                _open_position(direction, entry_bar_i, sig_meta, confirmed=False)
                                if _meta:
                                    _meta["size_fraction"] = size_frac
                        pending_signal = None

                    else:
                        # Confirmation failed, no fallback → skip
                        pending_signal = None

                elif bar_i > confirm_bar:
                    pending_signal = None

            else:
                # No confirmation required for this direction.
                # Anti-whipsaw check: assess the SIGNAL BAR's own candle.
                #
                # CAUSALITY PROOF:
                #   Entry at open[t+1] = open[sig_bar+1]
                #   Decision uses close[sig_bar] = close[t]
                #   close[t] is fully observed before open[t+1] starts → CAUSAL
                #
                # Using close[t+1] to enter at open[t+1] would be a look-ahead
                # because open[t+1] precedes close[t+1] within the same bar.
                check_bar = sig_bar + 1  # this is the entry bar
                if bar_i == check_bar:
                    skip = False

                    if cfg.anti_whipsaw_threshold_atr > 0:
                        # Check signal bar's own candle for whipsaw
                        # (did the signal bar itself close against the signal direction?)
                        skip = _whipsaw_detected(
                            direction,
                            float(open_arr[sig_bar]),
                            float(close_arr[sig_bar]),
                            max(float(atr_arr[sig_bar]), 1e-4),
                            cfg.anti_whipsaw_threshold_atr,
                        )

                    if not skip:
                        entry_bar_i = check_bar  # open[t+1]
                        if entry_bar_i < n and _cooldown_ok(sig_bar, direction, entry_bar_i):
                            _open_position(direction, entry_bar_i, sig_meta, confirmed=True)
                    pending_signal = None

                elif bar_i > check_bar:
                    pending_signal = None

        # ── Step 3: Process new signal on this bar ────────────────────────────
        sig = int(sig_arr[bar_i])
        if sig != 0 and position == 0 and pending_signal is None:
            if (bar_i - last_exit_bar) < cooldown:
                pass  # cooldown active
            elif (
                loss_cluster_enabled
                and loss_cluster_trigger > 0
                and loss_cluster_extra_cd > 0
                and (
                    (loss_cluster_side_spec and bar_i < int(extra_cd_side.get(sig, -999)))
                    or ((not loss_cluster_side_spec) and bar_i < int(extra_cd_global))
                )
            ):
                pass  # loss cluster cooldown active
            else:
                signal_meta = {
                    "signal_emit_time": _ts(bar_i),
                    "score_buy":  float(score_buy_arr[bar_i]),
                    "score_sell": float(score_sell_arr[bar_i]),
                    "raw_signal": float(score_buy_arr[bar_i] - score_sell_arr[bar_i]),
                    "signal_reason": str(reason_arr[bar_i]),
                    "prob_up":   round(float(prob_buy_arr[bar_i]),  6),
                    "prob_down": round(float(prob_sell_arr[bar_i]), 6),
                    "confidence": round(float(conf_arr[bar_i]), 6),
                    "confidence_score": round(float(conf_arr[bar_i]), 6),
                    "regime_type": str(regime_arr[bar_i]),
                    "lstm_quality_score": round(float(quality_arr[bar_i]), 6),
                    "bars_since_prev_signal": float(bars_since_arr[bar_i]),
                    "size_fraction": 1.0,
                }

                req_confirm = (
                    cfg.require_confirmation_long if sig == 1
                    else cfg.require_confirmation_short
                )

                # ── Decision routing for Variants H and I ─────────────────────
                # These variants override req_confirm + use_window based on a
                # per-signal causal discriminator (confidence or isolation).
                #
                # CAUSALITY: the discriminator value is read at bar_i (signal bar)
                # and is fully known before bar_i+1 starts. No future data used.
                #
                # Routing logic:
                #   "fast" path  → override to req_confirm=False, window=1
                #                  (same as baseline: enter at open[t+1])
                #   "delay" path → override to req_confirm=True, window=2
                #                  (same as D: check close[bar_i-1] over window)
                if cfg.confidence_fast_threshold > 0:
                    sig_confidence = float(conf_arr[bar_i])
                    if sig_confidence >= cfg.confidence_fast_threshold:
                        # High confidence → fast entry (override to baseline path)
                        req_confirm = False
                    else:
                        # Low confidence → delay-window (override to D path)
                        req_confirm = True
                elif cfg.isolation_fast_bars > 0:
                    sig_bars_since = float(bars_since_arr[bar_i])
                    if sig_bars_since >= float(cfg.isolation_fast_bars):
                        # Isolated signal → fast entry (override to baseline path)
                        req_confirm = False
                    else:
                        # Clustered signal → delay-window (override to D path)
                        req_confirm = True

                # Determine effective window size
                use_window = cfg.entry_window_bars if (req_confirm and cfg.entry_window_bars > 1) else 1

                if req_confirm or cfg.anti_whipsaw_threshold_atr > 0 or use_window > 1:
                    # Queue for deferred processing
                    pending_signal = {
                        "signal_bar": bar_i,
                        "direction": sig,
                        "meta": signal_meta,
                        "window_bars": use_window,
                    }
                else:
                    # Pure baseline: immediate entry at open[t+1]
                    entry_bar_i = bar_i + 1
                    if entry_bar_i < n:
                        ep = float(open_arr[entry_bar_i])
                        if ep > 0:
                            _open_position(sig, entry_bar_i, signal_meta, confirmed=True)

    # ── Force-close at end ────────────────────────────────────────────────────
    open_state: Optional[Dict[str, Any]] = None
    if position != 0 and force_close_end:
        bar_i = n - 1
        exit_p = float(close_arr[bar_i])
        _record_trade(
            bar_i, exit_p, "FORCE_CLOSE_END",
            size_frac=float(_meta.get("size_fraction", 1.0)),
        )
    elif position != 0:
        open_state = {
            "position": int(position),
            "entry_bar": int(entry_bar),
            "entry_price": float(entry_price),
            "entry_time": entry_time_str,
            "stop_loss": float(sl_price),
            "take_profit": float(tp_price),
            "signal_emit_time": _meta.get("signal_emit_time"),
            "score_buy": float(_meta.get("score_buy", 0.0)),
            "score_sell": float(_meta.get("score_sell", 0.0)),
            "signal_reason": _meta.get("signal_reason", "UNKNOWN"),
            "bars_held": int((n - 1) - entry_bar) if entry_bar >= 0 else 0,
        }

    if return_state:
        return trades, open_state
    return trades


# ══════════════════════════════════════════════════════════════════════════════
# Convenience: run all presets in one call
# ══════════════════════════════════════════════════════════════════════════════

ALL_PRESETS: List[str] = ["baseline", "v1", "A", "B", "C", "D", "E", "F", "G", "H", "I"]


def get_preset(name: str) -> EntryEngineV2Config:
    """Return a preset EntryEngineV2Config by name."""
    presets = {
        "baseline": EntryEngineV2Config.preset_baseline,
        "v1":       EntryEngineV2Config.preset_v1,
        "A":        EntryEngineV2Config.preset_A,
        "B":        EntryEngineV2Config.preset_B,
        "C":        EntryEngineV2Config.preset_C,
        "D":        EntryEngineV2Config.preset_D,
        "E":        EntryEngineV2Config.preset_E,
        "F":        EntryEngineV2Config.preset_F,
        "G":        EntryEngineV2Config.preset_G,
        "H":        EntryEngineV2Config.preset_H,
        "I":        EntryEngineV2Config.preset_I,
    }
    if name not in presets:
        raise ValueError(f"Unknown preset '{name}'. Available: {list(presets)}")
    return presets[name]()
