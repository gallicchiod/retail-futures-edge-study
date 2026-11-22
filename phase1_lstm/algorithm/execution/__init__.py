"""
Execution module for production signal processing.

This module provides unified signal extraction logic used by:
- Live trading
- Backtesting  
- OOS validation
"""

from algorithm.execution.production_pipeline import (
    ProductionPipeline,
    PipelineConfig,
    PipelineResult,
    create_default_pipeline,
    create_aggressive_pipeline,
    create_conservative_pipeline,
    process_predictions,
)

__all__ = [
    'ProductionPipeline',
    'PipelineConfig',
    'PipelineResult',
    'create_default_pipeline',
    'create_aggressive_pipeline',
    'create_conservative_pipeline',
    'process_predictions',
]
