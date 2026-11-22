from __future__ import annotations

# =========================================================================
# SSOT SEMANTICS CONTRACT (Single Source of Truth)
#
# PivotType NEXT_MIN  → BUY  (+1)   [LABEL mode]
# PivotType NEXT_MAX  → SELL (-1)   [LABEL mode]
# PivotType NONE      → HOLD ( 0)
#
# This mapping MUST be consistent across:
#   - labels         (label_numeric in 3_labels.csv)
#   - predictions    (event_type in 4_lstm_predictions.csv)
#   - events         (signal in 4_lstm_events_thresholded.csv)
#   - policy input   (action fed to Unified Policy)
#
# Invariants checked by tools/audit_semantics.py:
#   A) label_numeric == +1  →  event_type == "NEXT_MIN"
#      label_numeric == -1  →  event_type == "NEXT_MAX"
#   B) event_type == "NEXT_MIN" →  signal == +1
#      event_type == "NEXT_MAX" →  signal == -1
#   C) events_thresholded.signal == policy input action
# =========================================================================

import logging
from enum import Enum, IntEnum

logger = logging.getLogger(__name__)


class NextPivot(IntEnum):
    NONE = 0
    NEXT_MIN = 1
    NEXT_MAX = 2


class DirectionClass(IntEnum):
    """3-class direction for LSTM direction head.

    NONE  = no pivot / unknown direction (masked or explicit)
    BUY   = next pivot is MIN → buy opportunity
    SELL  = next pivot is MAX → sell opportunity

    This enum is the SSOT for 3-class direction targets used by
    ``PR #5 (ADD_DIRECTION_NONE_CLASS)``.
    """
    NONE = 0
    BUY = 1
    SELL = 2


def direction_class_from_pivot(next_pivot: int) -> int:
    """Map NextPivot to DirectionClass integer.

    Returns ``DirectionClass.NONE`` (0) when *next_pivot* is NONE or invalid,
    ``DirectionClass.BUY`` (1) for NEXT_MIN, and
    ``DirectionClass.SELL`` (2) for NEXT_MAX.
    """
    try:
        pv = NextPivot(int(next_pivot))
    except Exception:
        return int(DirectionClass.NONE)

    if pv == NextPivot.NEXT_MIN:
        return int(DirectionClass.BUY)
    if pv == NextPivot.NEXT_MAX:
        return int(DirectionClass.SELL)
    return int(DirectionClass.NONE)


class ActionMode(str, Enum):
    """How to translate NEXT pivot type into a trade action."""

    LABEL = "label"  # legacy: NEXT_MIN->BUY, NEXT_MAX->SELL
    CONTRARIAN = "contrarian"  # opposite: NEXT_MIN->SELL, NEXT_MAX->BUY


def event_type_from_next_pivot(next_pivot: int) -> str:
    try:
        pv = NextPivot(int(next_pivot))
    except Exception:
        pv = NextPivot.NONE

    if pv == NextPivot.NEXT_MIN:
        return "NEXT_MIN"
    if pv == NextPivot.NEXT_MAX:
        return "NEXT_MAX"
    return "NONE"


def action_from_next_pivot(next_pivot: int, mode: str | ActionMode = ActionMode.LABEL) -> int:
    """Return {-1,0,+1} for SELL/HOLD/BUY."""

    try:
        pv = NextPivot(int(next_pivot))
    except Exception:
        pv = NextPivot.NONE

    try:
        m = ActionMode(mode)
    except Exception:
        m = ActionMode.LABEL

    if pv == NextPivot.NONE:
        return 0

    if m == ActionMode.LABEL:
        # Legacy convention used by labeling targets: NEXT_MIN == BUY, NEXT_MAX == SELL
        return 1 if pv == NextPivot.NEXT_MIN else -1

    # CONTRARIAN: interpret NEXT_MIN as downside ahead (SELL now), NEXT_MAX as upside ahead (BUY now)
    return -1 if pv == NextPivot.NEXT_MIN else 1


def validate_semantics() -> bool:
    """Validate the pivot-to-action semantic contract.

    Checks every combination of NextPivot × ActionMode and verifies
    that the mapping is internally consistent.  Logs ``SEMANTICS OK``
    on success, ``SEMANTICS FAILED`` on failure.

    Returns:
        ``True`` when all invariants hold, ``False`` otherwise.
    """
    try:
        # LABEL mode: NEXT_MIN → BUY(+1), NEXT_MAX → SELL(-1), NONE → 0
        assert action_from_next_pivot(NextPivot.NEXT_MIN, ActionMode.LABEL) == 1
        assert action_from_next_pivot(NextPivot.NEXT_MAX, ActionMode.LABEL) == -1
        assert action_from_next_pivot(NextPivot.NONE, ActionMode.LABEL) == 0

        # CONTRARIAN mode: reversed
        assert action_from_next_pivot(NextPivot.NEXT_MIN, ActionMode.CONTRARIAN) == -1
        assert action_from_next_pivot(NextPivot.NEXT_MAX, ActionMode.CONTRARIAN) == 1
        assert action_from_next_pivot(NextPivot.NONE, ActionMode.CONTRARIAN) == 0

        # event_type_from_next_pivot
        assert event_type_from_next_pivot(NextPivot.NEXT_MIN) == "NEXT_MIN"
        assert event_type_from_next_pivot(NextPivot.NEXT_MAX) == "NEXT_MAX"
        assert event_type_from_next_pivot(NextPivot.NONE) == "NONE"

        # DirectionClass mapping (3-class direction head)
        assert direction_class_from_pivot(NextPivot.NEXT_MIN) == DirectionClass.BUY
        assert direction_class_from_pivot(NextPivot.NEXT_MAX) == DirectionClass.SELL
        assert direction_class_from_pivot(NextPivot.NONE) == DirectionClass.NONE
        assert direction_class_from_pivot(999) == DirectionClass.NONE  # invalid

        logger.info("SEMANTICS OK – Cross-artifact mapping consistent")
        return True
    except AssertionError:
        logger.error("SEMANTICS FAILED – Inconsistent MIN/MAX ↔ BUY/SELL mapping")
        return False
