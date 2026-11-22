"""
algorithm/direct — Direct Scoring Architecture
===============================================

MODEL → DIRECT SCORE → PARALLEL BUY/SELL → TRADING ENGINE → LEDGER

This package replaces the event-based pipeline:
  ❌ signal_extraction (pivot_prob filter)
  ❌ unified_policy (event gating, spacing)
  ❌ v4_pivot_event engine

With a direct, bar-by-bar scoring engine that uses raw LSTM probabilities
and optional auxiliary features to generate BUY/SELL scores in parallel,
with fully independent weights, thresholds, and feature sets per side.

Modules
-------
engine.py          — DirectScoringEngine (core)
runner.py          — run_direct_pipeline() entry-point
"""
from algorithm.direct.engine import DirectScoringEngine, DirectScoringConfig

__all__ = ["DirectScoringEngine", "DirectScoringConfig"]
