from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple


@dataclass(frozen=True)
class CausalityFilterResult:
    kept: List[str]
    removed: List[str]
    removed_reasons: Dict[str, str]


_EXACT_NON_CAUSAL = {
    # Explicit future / label-derived columns seen in this repo
    'price_delta_next',
    'next_pivot_lead',
    'label',
    'label_numeric',
    # FeatureEngineer.calculate_local_extremes uses rolling(..., center=True)
    'reversal_strength',
    # Common pivot/label markers
    'is_min',
    'is_max',
    'pivot_type',
    'pivot_confidence',
    'sequence_point',
    'peak_type',
    'algorithm_used',
    'pivot_time',
    'pivot_confirm_time',
    'confirm_delay',
}


def _reason_for(col: str) -> str | None:
    if col in _EXACT_NON_CAUSAL:
        if col == 'reversal_strength':
            return 'non-causal: derived from centered rolling window'
        if col in {'price_delta_next', 'next_pivot_lead'}:
            return 'non-causal: depends on future pivots/prices'
        if col.startswith('is_') or col.startswith('label') or col.startswith('sequence_'):
            return 'non-causal: label/sequence-derived'
        return 'non-causal'

    # Broad patterns that are future-looking or label-derived in this codebase
    lower = col.lower()
    if lower.startswith(('soft_', 'label_', 'sequence_', 'pivot_')):
        # Note: LSTM multitask targets are pivot_* but are targets, not features.
        return 'non-causal: label/target-derived namespace'
    if 'next_' in lower or lower.endswith('_next'):
        return 'non-causal: explicitly future-looking (next)'
    if 'to_next_pivot' in lower or 'bars_to_next' in lower or 'bars_to_next_pivot' in lower:
        return 'non-causal: explicitly future-looking (next pivot distance)'
    if 'confirm' in lower or 'pivot_confirm' in lower:
        return 'non-causal: depends on pivot confirmation (future-aware)'
    if lower.endswith('_ref') or lower in {'min_ref', 'max_ref'}:
        return 'non-causal: reference-to-pivot feature (future-aware in this repo)'
    if lower.startswith('distance_last_'):
        return 'non-causal: derived from pivot labels'
    if lower.startswith('pivot_valid_'):
        return 'non-causal: derived from pivot labels'

    return None


def filter_causal_feature_columns(
    feature_columns: Iterable[str],
    *,
    allow_env: str = 'ALLOW_NON_CAUSAL_FEATURES',
) -> CausalityFilterResult:
    """Filter out known non-causal feature columns.

    Default behavior is strict (filters). Set ALLOW_NON_CAUSAL_FEATURES=1 to bypass.
    """
    try:
        allow = str(os.getenv(allow_env, '')).strip().lower() in {'1', 'true', 'yes'}
    except Exception:
        allow = False

    cols = list(feature_columns)
    if allow:
        return CausalityFilterResult(kept=cols, removed=[], removed_reasons={})

    kept: List[str] = []
    removed: List[str] = []
    reasons: Dict[str, str] = {}

    for col in cols:
        reason = _reason_for(col)
        if reason is None:
            kept.append(col)
        else:
            removed.append(col)
            reasons[col] = reason

    return CausalityFilterResult(kept=kept, removed=removed, removed_reasons=reasons)
