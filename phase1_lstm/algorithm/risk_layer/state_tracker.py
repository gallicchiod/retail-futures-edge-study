"""Persistent risk state (rolling DD, WR, streak, mode).

Survives restarts via JSON snapshot at logs/risk_state/state.json.
"""
from __future__ import annotations

import json
import math
from collections import deque
from pathlib import Path
from typing import Iterable

from .risk_engine import (
    ROLL_DD_WINDOW, ROLL_WR_WINDOW, COOLDOWN_AFTER_STREAK,
    LOSS_STREAK_BY_REGIME,
)

STATE_PATH = Path("logs/risk_state/state.json")


class RiskState:
    """Tracks rolling buffers and mode across the live session."""

    def __init__(self):
        self.recent_pnls: deque = deque(maxlen=ROLL_DD_WINDOW)
        self.recent_results: deque = deque(maxlen=ROLL_WR_WINDOW)
        self.cum_pnl: float = 0.0
        self.peak_pnl: float = 0.0
        self.loss_streak: int = 0
        self.cooldown_remaining: int = 0
        self.mode: str = "NORMAL"

    @property
    def cum_dd(self) -> float:
        return self.cum_pnl - self.peak_pnl

    @property
    def in_cooldown(self) -> bool:
        return self.cooldown_remaining > 0

    @property
    def rolling_dd(self) -> float:
        if not self.recent_pnls:
            return 0.0
        eq = 0.0; peak = 0.0; mn = 0.0
        for p in self.recent_pnls:
            eq += p
            peak = max(peak, eq)
            mn = min(mn, eq - peak)
        return mn

    @property
    def rolling_wr(self) -> float:
        if not self.recent_results:
            return 1.0
        wins = sum(1 for r in self.recent_results if r > 0)
        return wins / len(self.recent_results)

    def on_trade_close(self, pnl_pct: float, regime: str = "MID") -> None:
        """Update buffers AFTER a trade closes."""
        try:
            pnl = float(pnl_pct)
            self.cum_pnl += pnl
            self.peak_pnl = max(self.peak_pnl, self.cum_pnl)
            self.recent_pnls.append(pnl)
            self.recent_results.append(pnl)
            n_streak = LOSS_STREAK_BY_REGIME.get(str(regime).upper(), 5)
            if pnl < 0:
                self.loss_streak += 1
                if self.loss_streak >= n_streak and self.cooldown_remaining == 0:
                    self.cooldown_remaining = COOLDOWN_AFTER_STREAK
                    self.loss_streak = 0
            else:
                self.loss_streak = 0
            if self.cooldown_remaining > 0:
                self.cooldown_remaining -= 1
        except Exception:
            pass

    def to_dict(self) -> dict:
        return {
            "recent_pnls": list(self.recent_pnls),
            "recent_results": list(self.recent_results),
            "cum_pnl": self.cum_pnl,
            "peak_pnl": self.peak_pnl,
            "loss_streak": self.loss_streak,
            "cooldown_remaining": self.cooldown_remaining,
            "mode": self.mode,
        }

    def save(self, path: Path = STATE_PATH) -> None:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(self.to_dict(), indent=2))
        except Exception:
            pass

    @classmethod
    def load(cls, path: Path = STATE_PATH) -> "RiskState":
        s = cls()
        try:
            if not path.exists():
                return s
            d = json.loads(path.read_text())
            for p in d.get("recent_pnls", []):
                s.recent_pnls.append(float(p))
            for p in d.get("recent_results", []):
                s.recent_results.append(float(p))
            s.cum_pnl = float(d.get("cum_pnl", 0.0))
            s.peak_pnl = float(d.get("peak_pnl", 0.0))
            s.loss_streak = int(d.get("loss_streak", 0))
            s.cooldown_remaining = int(d.get("cooldown_remaining", 0))
            s.mode = str(d.get("mode", "NORMAL"))
        except Exception:
            pass
        return s
