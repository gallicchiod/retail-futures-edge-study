"""Coherent sample-weight masks for multi-head LSTM training.

PR #4 (LOSS_MASKING_HARD_SOFT) deliverable — no TensorFlow dependency.

Masking rules
-------------

**V2 schema** (heads: ``pivot_within_N``, ``pivot_direction_binary``,
``pivot_timing_offset``):
  - ``pivot_within_N``:  always supervised (weight = 1).
  - ``pivot_direction_binary``:  weight = 1 only where ``pivot_within_N > 0.5``.
  - ``pivot_timing_offset``:  same pivot mask, scaled by *timing_weight*.

**V3 schema** (heads: ``pivot_quality_tier``, ``pivot_time_bucket``,
``direction_dual`` / ``direction_class``):
  - ``pivot_quality_tier``:  weight = 1 only where tier > 0.
  - ``pivot_time_bucket``:   weight = 1 only where bucket > 0.
    - direction head:          weight = 1 only where direction supervision is valid.
        Prefer an explicit ``direction_mask`` if present (schema-v3 ``within_N`` style),
        else fall back to hard pivots (``label_numeric != 0`` if available,
        else ``pivot_quality_tier > 0``).
"""

from __future__ import annotations

import logging
from typing import Dict

import numpy as np

logger = logging.getLogger(__name__)


def build_multitask_sample_weights(
    y: Dict[str, np.ndarray],
    schema: str = 'v2',
    direction_weight: float = 1.0,
    timing_weight: float = 0.5,
) -> Dict[str, np.ndarray]:
    """Build coherent sample weights for every LSTM head.

    See module docstring for the masking rules.

    Args:
        y:                Target dict keyed by head name.
        schema:           ``'v2'`` or ``'v3'``.
        direction_weight: Scalar multiplier for direction sample weights.
        timing_weight:    Scalar multiplier for timing sample weights (V2 only).

    Returns:
        Dict mapping head name → 1-D float32 weight array.
    """
    sw: Dict[str, np.ndarray] = {}

    if schema in ('v2', 'schema_v2'):
        pivot = np.asarray(y.get('pivot_within_N', np.array([]))).reshape(-1)
        n = pivot.size
        if n == 0:
            return sw

        pivot_mask = (pivot > 0.5).astype(np.float32)

        sw['pivot_within_N'] = np.ones(n, dtype=np.float32)
        sw['pivot_direction_binary'] = pivot_mask * float(direction_weight)
        sw['pivot_timing_offset'] = pivot_mask * float(timing_weight)

    else:
        # V3 schema
        n = 0
        for key in ('pivot_quality_tier', 'pivot_time_bucket',
                     'direction_dual', 'direction_class'):
            if key in y:
                arr = np.asarray(y[key])
                n = arr.shape[0] if arr.ndim >= 1 else arr.size
                break
        if n == 0:
            return sw

        # Quality tier mask (schema-v3): supervise ALL rows.
        #
        # Tier 0 is the explicit "no pivot within lookahead" class and is required
        # to learn pivot presence. Down/up-weighting of tier0 vs tiers>0 should be
        # handled via class weights / per-row weights elsewhere (e.g. orchestrator).
        # Masking tier0 here makes P(tier0) effectively unconstrained and causes
        # derived pivot probabilities like (1 - P(tier0)) to saturate near 1.
        if 'pivot_quality_tier' in y:
            sw['pivot_quality_tier'] = np.ones((n,), dtype=np.float32)

        # Time bucket mask:
        # - In schema-v3 we often encode time buckets as 0..K-1 *within pivot-present rows*.
        # - Non-pivot rows can share the numeric value 0 but must be masked out.
        # Therefore, supervise time buckets wherever a pivot is present (tier > 0) when available.
        if 'pivot_time_bucket' in y:
            if 'pivot_quality_tier' in y:
                tier = np.asarray(y['pivot_quality_tier']).reshape(-1)
                sw['pivot_time_bucket'] = (tier > 0).astype(np.float32)
            else:
                bucket = np.asarray(y['pivot_time_bucket']).reshape(-1)
                sw['pivot_time_bucket'] = (bucket >= 0).astype(np.float32)

        # Direction mask:
        # - Prefer explicit direction_mask (within_N style supervision)
        # - Else fall back to hard pivots (label_numeric != 0)
        # - Else fall back to generic pivot presence (tier > 0)
        if 'direction_mask' in y:
            direction_mask = (np.asarray(y['direction_mask']).reshape(-1) > 0.5).astype(np.float32)
        elif 'label_numeric' in y:
            direction_mask = (np.asarray(y['label_numeric']).reshape(-1) != 0).astype(np.float32)
        elif 'pivot_quality_tier' in y:
            direction_mask = (np.asarray(y['pivot_quality_tier']).reshape(-1) > 0).astype(np.float32)
        else:
            direction_mask = np.ones(n, dtype=np.float32)

        if 'direction_softmax' in y:
            dir_head = 'direction_softmax'
        elif 'direction_dual' in y:
            dir_head = 'direction_dual'
        else:
            dir_head = 'direction_class'
        if dir_head in y:
            sw[dir_head] = direction_mask * float(direction_weight)

    return sw
