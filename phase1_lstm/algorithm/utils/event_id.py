"""
Deterministic event identifier for live vs simulate comparison.

The event_id is based solely on bar_time (UTC), symbol, side, and model_version.
It must produce identical output in live and simulate for the same bar.

NEVER use:
- now() / runtime timestamps
- prices
- local timezones
- counters / UUIDs
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Union

import re


def _normalize_bar_time(bar_time: Union[str, datetime, None]) -> str:
    """Normalize any bar_time representation to a naive UTC ISO string (YYYY-MM-DDTHH:MM:SS).

    Handles all common timezone forms:
    - datetime objects (aware or naive)
    - ISO strings with Z, +00:00, +02:00, -05:00, or no offset
    - Sub-second precision is truncated to seconds

    If timezone-aware, converts to UTC before formatting.
    If timezone-naive, assumed to already be UTC (as used in simulate/OOS pipelines).
    """
    if bar_time is None:
        return "UNKNOWN"
    if isinstance(bar_time, datetime):
        if bar_time.tzinfo is not None:
            bar_time = bar_time.astimezone(timezone.utc).replace(tzinfo=None)
        return bar_time.strftime("%Y-%m-%dT%H:%M:%S")

    s = str(bar_time).strip()
    # Try full ISO parse (handles all offsets including +HH:MM, Z, etc.)
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt.strftime("%Y-%m-%dT%H:%M:%S")
    except (ValueError, TypeError):
        pass

    # Fallback: strip known UTC suffixes, keep up to seconds
    s = re.sub(r"(Z|\+00:00)$", "", s)
    m = re.match(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})", s)
    return m.group(1) if m else s


def generate_event_id(
    bar_time: Union[str, datetime, None],
    symbol: str,
    side: str,
    model_version: str,
) -> str:
    """
    Generate a deterministic event identifier.

    Must be identical in live and simulate for the same bar.

    Args:
        bar_time:      Bar timestamp (UTC). Accepts str ISO or datetime.
        symbol:        Instrument symbol, e.g. 'XAUUSD'.
        side:          Decision: 'BUY', 'SELL', or 'HOLD'.
        model_version: Version string from the live/replay run config.

    Returns:
        Stable string like '2026-04-10T14:00:00_XAUUSD_BUY_live_v20260410_lstm:...'
    """
    ts = _normalize_bar_time(bar_time)
    sym = str(symbol).upper()
    sd = str(side).upper()
    mv = str(model_version)
    return f"{ts}_{sym}_{sd}_{mv}"


def legacy_event_id(event: dict) -> str:
    """
    DEPRECATED — backward compatibility only.

    Fallback event_id for records that predate the deterministic event_id system
    (i.e., records produced before the generate_event_id() integration on 2026-04-11).

    Do NOT use for new records. Use generate_event_id() instead.

    Produced IDs start with 'LEGACY_' so they are easy to identify and filter out.

    Usage (backfill only):
        if "event_id" not in event:
            event["event_id"] = legacy_event_id(event)
    """
    bar_time = event.get("bar_time") or event.get("bar_ts") or "unknown"
    decision = event.get("decision") or event.get("signal") or "NA"
    return f"LEGACY_{bar_time}_{decision}"
