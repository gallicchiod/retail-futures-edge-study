"""
circuit_breaker.py
==================
CircuitBreaker for gold trading system — RESEARCH/EXPERIMENTAL USE.

After max_consecutive_sl consecutive SL exits, pauses trading until a TP (or tp_gap) exit occurs.
The TP that resets the breaker is INCLUDED in filtered results.
time_stop exits are NEUTRAL (neither increment nor reset the SL counter).

NOTE: The PRODUCTION circuit breaker is self-contained in gold_live.py (not this module).
Production spec: max_sl=3, reset=on_2_tp (need 2 TPs to fully reset), includes
cb_allow_test (one cautious test entry per pause cycle). This module uses a simpler
legacy spec (max_sl=4, reset on 1 TP) for research scripts.
"""
from __future__ import annotations

from typing import Any


def apply_circuit_breaker(trades: list[dict[str, Any]], max_consecutive_sl: int = 4) -> list[dict[str, Any]]:
    """Filter trades using a consecutive-SL circuit breaker.

    Allows up to max_consecutive_sl consecutive SL exits. From the
    (max_consecutive_sl+1)-th consecutive SL onward, trades are blocked until
    a TP or tp_gap exit resets the breaker (that TP trade is included).

    time_stop exits are neutral: they do not increment the SL counter and do
    not reset it.

    Args:
        trades: Trade records sorted by entry_time. Each must have 'exit_reason'.
        max_consecutive_sl: Number of consecutive SL exits allowed before pausing.

    Returns:
        Filtered list of trades with circuit-breaker removals applied.
    """
    filtered = []
    streak = 0
    paused = False
    for trade in trades:
        reason = trade.get('exit_reason', '')
        is_win = reason in ('tp', 'tp_gap')
        if paused:
            if is_win:
                filtered.append(trade)  # TP resets; INCLUDED
                streak = 0
                paused = False
            # SL while paused: BLOCKED (not appended)
        else:
            filtered.append(trade)  # always include when not paused
            if reason == 'sl':
                streak += 1
                if streak >= max_consecutive_sl:
                    paused = True
            elif is_win:
                streak = 0
            # time_stop: streak unchanged
    return filtered


class CircuitBreakerState:
    """Stateful circuit breaker for live/real-time use.

    Example:
        cb = CircuitBreakerState(max_consecutive_sl=4)
        if cb.should_trade():
            place_order()
        # ... on exit:
        cb.on_exit(exit_reason)  # 'sl', 'tp', 'tp_gap', or 'time_stop'
    """

    def __init__(self, max_consecutive_sl: int = 4) -> None:
        self.max_consecutive_sl = max_consecutive_sl
        self._streak = 0
        self._paused = False

    @property
    def paused(self) -> bool:
        return self._paused

    def should_trade(self) -> bool:
        return not self._paused

    def on_exit(self, exit_reason: str) -> bool:
        """Update state after a trade exits.

        Returns True if this exit resets the breaker (a TP while paused).
        """
        is_win = exit_reason in ('tp', 'tp_gap')
        if self._paused:
            if is_win:
                self._streak = 0
                self._paused = False
                return True
        else:
            if exit_reason == 'sl':
                self._streak += 1
                if self._streak >= self.max_consecutive_sl:
                    self._paused = True
            elif is_win:
                self._streak = 0
        return False

    def reset(self) -> None:
        """Reset circuit breaker state (e.g., start of new session/month)."""
        self._streak = 0
        self._paused = False

    def __repr__(self) -> str:
        return f"CircuitBreakerState(streak={self._streak}, paused={self._paused})"
