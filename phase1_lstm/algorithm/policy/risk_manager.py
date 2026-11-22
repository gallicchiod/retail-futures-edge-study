#!/usr/bin/env python3
"""
================================================================================
RISK MANAGER - Daily Risk Controls & Kill-Switch
================================================================================

Provides runtime risk management for live/simulator trading:

1. KILL-SWITCH: Stop trading when recent performance degrades
   - PF < kill_switch_min_pf in last N trades → halt
   - P&L < kill_switch_max_loss → halt

2. MAX DAILY TRADES: Hard cap on trades per calendar day

3. MAX DAILY LOSS: Stop trading if daily P&L drops below threshold

4. DIRECTIONAL FILTER: Disable losing side (LONG/SHORT) based on
   rolling P&L of last N trades per side

5. CONSERVATIVE MODE: Tighten score/confidence thresholds to reduce
   borderline signals

6. STARTUP LOG: Print active config, mode, filters, and limits

Author: Gold Prediction System
Date: 2026-02-16
Version: 1.0
================================================================================
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone, date
from typing import Any, Dict, List, Optional


@dataclass
class RiskManagerConfig:
    """Configuration for runtime risk management."""

    # === MASTER SWITCH ===
    enabled: bool = True

    # === MODE ===
    # "normal" or "conservative".  Conservative tightens gating thresholds.
    mode: str = "normal"

    # === KILL-SWITCH ===
    kill_switch_enabled: bool = True
    kill_switch_lookback_trades: int = 10       # Evaluate last N trades
    kill_switch_min_pf: float = 0.9             # PF below this → stop
    kill_switch_max_loss: float = -100.0         # Cumulative P&L below this → stop (CHF)

    # === MAX DAILY TRADES ===
    max_daily_trades_enabled: bool = True
    max_daily_trades: int = 4

    # === MAX DAILY LOSS ===
    max_daily_loss_enabled: bool = True
    max_daily_loss: float = -100.0               # Daily P&L floor (CHF)

    # === DIRECTIONAL FILTER ===
    directional_filter_enabled: bool = True
    directional_filter_lookback: int = 20        # Rolling window per side
    directional_filter_min_trades: int = 3       # Need at least N trades to evaluate

    # === CONSERVATIVE MODE THRESHOLDS ===
    # When mode == "conservative", these multipliers are applied.
    conservative_score_multiplier: float = 1.3   # score_threshold *= this
    conservative_confidence_multiplier: float = 1.2  # confidence_threshold *= this
    conservative_gap_bars_add: int = 1           # min_gap_bars += this

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> 'RiskManagerConfig':
        """Create from dict, ignoring unknown keys."""
        known = {f.name for f in cls.__dataclass_fields__.values()}
        filtered = {k: v for k, v in d.items() if k in known and not k.startswith('_')}
        return cls(**filtered)


class RiskManager:
    """Runtime risk manager for live/simulator trading.

    Tracks closed trades per day and provides gating decisions.
    Thread-safe for single-threaded event loops (no locking needed).
    """

    def __init__(self, config: Optional[RiskManagerConfig] = None):
        self.config = config or RiskManagerConfig()
        # All recorded trades: list of dicts with at minimum {side, pnl, timestamp}
        self._trades: List[Dict[str, Any]] = []
        # Quick per-day counters
        self._daily_trade_count: Dict[str, int] = {}   # "YYYY-MM-DD" → count
        self._daily_pnl: Dict[str, float] = {}          # "YYYY-MM-DD" → cumulative P&L
        # Halt flags
        self._halted: bool = False
        self._halt_reason: Optional[str] = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def record_trade(self, trade: Dict[str, Any]) -> None:
        """Record a completed trade and update risk state.

        Expected keys: side (LONG/SHORT), pnl (float, points/CHF),
                       exit_time (datetime or str).
        """
        self._trades.append(trade)
        day_key = self._day_key(trade.get('exit_time'))
        self._daily_trade_count[day_key] = self._daily_trade_count.get(day_key, 0) + 1
        self._daily_pnl[day_key] = round(
            self._daily_pnl.get(day_key, 0.0) + float(trade.get('pnl', 0.0)), 4
        )
        # Re-evaluate halt conditions after each trade
        self._evaluate_halt(day_key)

    def allow_entry(self, side: str = '', day: Optional[date] = None) -> tuple:
        """Check whether a new entry is allowed.

        Args:
            side: "LONG" or "SHORT" (for directional filter).
            day: Calendar day to check (defaults to today UTC).

        Returns:
            (allowed: bool, reason: str)
        """
        cfg = self.config
        if not cfg.enabled:
            return (True, "")

        if self._halted:
            return (False, f"HALTED: {self._halt_reason}")

        day_key = self._day_key_from_date(day)

        # Max daily trades
        if cfg.max_daily_trades_enabled:
            count = self._daily_trade_count.get(day_key, 0)
            if count >= cfg.max_daily_trades:
                return (False, f"MAX_DAILY_TRADES: {count}/{cfg.max_daily_trades}")

        # Max daily loss
        if cfg.max_daily_loss_enabled:
            daily_pnl = self._daily_pnl.get(day_key, 0.0)
            if daily_pnl <= cfg.max_daily_loss:
                return (False, f"MAX_DAILY_LOSS: {daily_pnl:.2f} <= {cfg.max_daily_loss:.2f}")

        # Kill-switch
        if cfg.kill_switch_enabled:
            halted, reason = self._check_kill_switch()
            if halted:
                self._halted = True
                self._halt_reason = reason
                return (False, reason)

        # Directional filter
        if cfg.directional_filter_enabled and side:
            blocked, reason = self._check_directional_filter(side.upper())
            if blocked:
                return (False, reason)

        return (True, "")

    @property
    def is_halted(self) -> bool:
        return self._halted

    @property
    def halt_reason(self) -> Optional[str]:
        return self._halt_reason

    def reset_daily(self, day: Optional[date] = None) -> None:
        """Reset daily counters (call at start of new trading day)."""
        day_key = self._day_key_from_date(day)
        self._daily_trade_count[day_key] = 0
        self._daily_pnl[day_key] = 0.0
        # Clear halt if it was daily-scoped
        if self._halted and self._halt_reason and 'DAILY' in self._halt_reason:
            self._halted = False
            self._halt_reason = None

    def reset_halt(self) -> None:
        """Manually clear halt state."""
        self._halted = False
        self._halt_reason = None

    def get_daily_stats(self, day: Optional[date] = None) -> Dict[str, Any]:
        """Return daily statistics."""
        day_key = self._day_key_from_date(day)
        return {
            'date': day_key,
            'trades': self._daily_trade_count.get(day_key, 0),
            'pnl': round(self._daily_pnl.get(day_key, 0.0), 2),
            'halted': self._halted,
            'halt_reason': self._halt_reason,
        }

    def get_directional_status(self) -> Dict[str, Any]:
        """Return current directional filter status."""
        cfg = self.config
        result: Dict[str, Any] = {
            'enabled': cfg.directional_filter_enabled,
            'long_allowed': True,
            'short_allowed': True,
            'long_rolling_pnl': 0.0,
            'short_rolling_pnl': 0.0,
        }
        if not cfg.directional_filter_enabled:
            return result

        long_pnl = self._rolling_side_pnl('LONG')
        short_pnl = self._rolling_side_pnl('SHORT')
        result['long_rolling_pnl'] = round(long_pnl, 2)
        result['short_rolling_pnl'] = round(short_pnl, 2)
        result['long_allowed'] = not self._is_side_blocked('LONG')
        result['short_allowed'] = not self._is_side_blocked('SHORT')
        return result

    def log_startup(self, log_fn=None) -> List[str]:
        """Generate startup summary lines.

        Args:
            log_fn: Optional callable(str) for logging each line.

        Returns:
            List of summary lines.
        """
        cfg = self.config
        lines: List[str] = []

        lines.append("=" * 70)
        lines.append("🛡️  RISK MANAGER - Active Configuration")
        lines.append("=" * 70)
        lines.append(f"   Enabled:              {cfg.enabled}")
        lines.append(f"   Mode:                 {cfg.mode}")
        lines.append(f"   Kill-switch:          {'ON' if cfg.kill_switch_enabled else 'OFF'}"
                     f" (PF<{cfg.kill_switch_min_pf}, loss<{cfg.kill_switch_max_loss},"
                     f" last {cfg.kill_switch_lookback_trades} trades)")
        lines.append(f"   Max daily trades:     {'ON' if cfg.max_daily_trades_enabled else 'OFF'}"
                     f" (limit={cfg.max_daily_trades})")
        lines.append(f"   Max daily loss:       {'ON' if cfg.max_daily_loss_enabled else 'OFF'}"
                     f" (floor={cfg.max_daily_loss})")
        lines.append(f"   Directional filter:   {'ON' if cfg.directional_filter_enabled else 'OFF'}"
                     f" (lookback={cfg.directional_filter_lookback})")
        if cfg.mode == 'conservative':
            lines.append(f"   ⚠️  CONSERVATIVE MODE ACTIVE:")
            lines.append(f"      score_mult={cfg.conservative_score_multiplier}"
                         f"  confidence_mult={cfg.conservative_confidence_multiplier}"
                         f"  gap_add={cfg.conservative_gap_bars_add}")
        lines.append("=" * 70)

        if log_fn:
            for line in lines:
                log_fn(line)
        return lines

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _evaluate_halt(self, day_key: str) -> None:
        """Re-check halt conditions after trade recording."""
        cfg = self.config
        if not cfg.enabled:
            return

        # Max daily loss → halt for the day
        if cfg.max_daily_loss_enabled:
            daily_pnl = self._daily_pnl.get(day_key, 0.0)
            if daily_pnl <= cfg.max_daily_loss:
                self._halted = True
                self._halt_reason = f"MAX_DAILY_LOSS: {daily_pnl:.2f} <= {cfg.max_daily_loss:.2f}"
                return

        # Kill-switch
        if cfg.kill_switch_enabled:
            halted, reason = self._check_kill_switch()
            if halted:
                self._halted = True
                self._halt_reason = reason

    def _check_kill_switch(self) -> tuple:
        """Check kill-switch conditions on recent trades.

        Returns:
            (halted: bool, reason: str)
        """
        cfg = self.config
        n = cfg.kill_switch_lookback_trades
        recent = self._trades[-n:] if len(self._trades) >= n else []
        if not recent:
            return (False, "")

        pnls = [float(t.get('pnl', 0.0)) for t in recent]
        total_pnl = sum(pnls)

        # P&L floor
        if total_pnl <= cfg.kill_switch_max_loss:
            return (True, f"KILL_SWITCH_LOSS: last {len(recent)} trades P&L={total_pnl:.2f} <= {cfg.kill_switch_max_loss:.2f}")

        # Profit factor
        gross_win = sum(p for p in pnls if p > 0)
        gross_loss = abs(sum(p for p in pnls if p < 0))
        if gross_loss > 0:
            pf = gross_win / gross_loss
            if pf < cfg.kill_switch_min_pf:
                return (True, f"KILL_SWITCH_PF: PF={pf:.2f} < {cfg.kill_switch_min_pf:.2f} (last {len(recent)} trades)")

        return (False, "")

    def _rolling_side_pnl(self, side: str) -> float:
        """Calculate rolling P&L for a specific side."""
        cfg = self.config
        side_trades = [t for t in self._trades if str(t.get('side', '')).upper() == side]
        recent = side_trades[-cfg.directional_filter_lookback:]
        return sum(float(t.get('pnl', 0.0)) for t in recent)

    def _is_side_blocked(self, side: str) -> bool:
        """Check if a side should be blocked by directional filter."""
        cfg = self.config
        side_trades = [t for t in self._trades if str(t.get('side', '')).upper() == side]
        if len(side_trades) < cfg.directional_filter_min_trades:
            return False
        recent = side_trades[-cfg.directional_filter_lookback:]
        rolling_pnl = sum(float(t.get('pnl', 0.0)) for t in recent)
        return rolling_pnl < 0

    def _check_directional_filter(self, side: str) -> tuple:
        """Check directional filter for a specific side.

        Returns:
            (blocked: bool, reason: str)
        """
        if self._is_side_blocked(side):
            pnl = self._rolling_side_pnl(side)
            return (True, f"DIRECTIONAL_FILTER: {side} blocked (rolling P&L={pnl:.2f} < 0)")
        return (False, "")

    @staticmethod
    def _day_key(ts: Any) -> str:
        """Extract YYYY-MM-DD from a timestamp."""
        if ts is None:
            return datetime.now(timezone.utc).strftime('%Y-%m-%d')
        if isinstance(ts, datetime):
            return ts.strftime('%Y-%m-%d')
        if isinstance(ts, date):
            return ts.strftime('%Y-%m-%d')
        try:
            s = str(ts)
            if s.endswith('Z'):
                s = s[:-1] + '+00:00'
            return datetime.fromisoformat(s).strftime('%Y-%m-%d')
        except Exception:
            return datetime.now(timezone.utc).strftime('%Y-%m-%d')

    @staticmethod
    def _day_key_from_date(day: Optional[date] = None) -> str:
        if day is None:
            return datetime.now(timezone.utc).strftime('%Y-%m-%d')
        return day.strftime('%Y-%m-%d')
