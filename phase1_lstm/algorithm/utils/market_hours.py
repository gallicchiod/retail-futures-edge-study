"""Market hours / session gating utilities.

Used to block entries during broker-closed hours and optionally flatten positions
near session close.

All times are interpreted in the configured timezone (default UTC).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


def _parse_hhmm(s: str) -> int:
    """Parse 'HH:MM' into minutes since midnight."""
    s = (s or '').strip()
    if not s:
        raise ValueError('empty time')
    parts = s.split(':')
    if len(parts) != 2:
        raise ValueError(f"invalid time format: {s!r} (expected 'HH:MM')")
    hh = int(parts[0])
    mm = int(parts[1])
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        raise ValueError(f"invalid time value: {s!r}")
    return hh * 60 + mm


def _minute_of_day(dt: datetime) -> int:
    return int(dt.hour) * 60 + int(dt.minute)


@dataclass
class MarketHoursConfig:
    enabled: bool = False
    timezone: str = 'UTC'

    # If True, do not restrict trading by time (legacy behavior).
    allow_night: bool = True

    # Trading session window (local time in `timezone`).
    session_open: str = '06:00'
    session_close: str = '22:00'

    # If True, block entries (and reversals) when market is closed.
    block_entries_when_closed: bool = True

    # Pre-close behavior: optionally flatten positions near close.
    preclose_buffer_minutes: int = 15
    preclose_exit_profit_only: bool = True

    @classmethod
    def from_dict(cls, d: object) -> 'MarketHoursConfig':
        if not isinstance(d, dict):
            return cls()
        allowed = {k: d.get(k) for k in cls.__dataclass_fields__.keys() if k in d}
        # Defensive casts
        if 'enabled' in allowed:
            allowed['enabled'] = bool(allowed['enabled'])
        if 'allow_night' in allowed:
            allowed['allow_night'] = bool(allowed['allow_night'])
        if 'block_entries_when_closed' in allowed:
            allowed['block_entries_when_closed'] = bool(allowed['block_entries_when_closed'])
        if 'preclose_exit_profit_only' in allowed:
            allowed['preclose_exit_profit_only'] = bool(allowed['preclose_exit_profit_only'])
        if 'preclose_buffer_minutes' in allowed:
            try:
                allowed['preclose_buffer_minutes'] = int(allowed['preclose_buffer_minutes'])
            except Exception:
                allowed['preclose_buffer_minutes'] = cls.preclose_buffer_minutes
        return cls(**allowed)

    def _localize(self, ts: datetime) -> datetime:
        """Return `ts` converted to configured timezone (best-effort)."""
        if ts is None:
            return ts
        # If naive, assume UTC.
        if ts.tzinfo is None:
            try:
                from datetime import timezone

                ts = ts.replace(tzinfo=timezone.utc)
            except Exception:
                pass

        tz_name = (self.timezone or 'UTC').strip() or 'UTC'
        try:
            from zoneinfo import ZoneInfo

            return ts.astimezone(ZoneInfo(tz_name))
        except Exception:
            # Fallback: leave as-is (already tz-aware)
            return ts

    def is_open(self, ts: Optional[datetime]) -> bool:
        if not self.enabled:
            return True
        if self.allow_night:
            return True
        if ts is None:
            return True

        local = self._localize(ts)
        open_m = _parse_hhmm(self.session_open)
        close_m = _parse_hhmm(self.session_close)
        now_m = _minute_of_day(local)

        # Normal day session: open <= t < close
        if open_m < close_m:
            return (now_m >= open_m) and (now_m < close_m)

        # Overnight session (rare): open >= close means session spans midnight
        return (now_m >= open_m) or (now_m < close_m)

    def minutes_until_close(self, ts: Optional[datetime]) -> Optional[int]:
        if ts is None:
            return None
        local = self._localize(ts)
        open_m = _parse_hhmm(self.session_open)
        close_m = _parse_hhmm(self.session_close)
        now_m = _minute_of_day(local)

        # If session is open<close (typical): close is later same day.
        if open_m < close_m:
            return close_m - now_m

        # Overnight session: close occurs next day if now>=open
        if now_m >= open_m:
            return (24 * 60 - now_m) + close_m
        return close_m - now_m

    def in_preclose_window(self, ts: Optional[datetime]) -> bool:
        if not self.enabled:
            return False
        if self.allow_night:
            return False
        if ts is None:
            return False
        if self.preclose_buffer_minutes <= 0:
            return False
        if not self.is_open(ts):
            return False
        mins = self.minutes_until_close(ts)
        if mins is None:
            return False
        return 0 <= int(mins) <= int(self.preclose_buffer_minutes)
