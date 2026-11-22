#!/usr/bin/env python3
"""
Production Pipeline — Phase 7 Final Validation
===============================================

Unified execution pipeline for live trading, backtest, and OOS validation.

Flow:
    predictions → ranking filter → policy engine → risk controls → signal output

This pipeline ensures all systems use identical signal extraction logic.

Usage:
    from algorithm.execution.production_pipeline import ProductionPipeline
    
    pipeline = ProductionPipeline(config)
    signals = pipeline.process(predictions_df)
"""

import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd
import numpy as np


@dataclass
class PipelineConfig:
    """Configuration for the production pipeline."""
    
    # Ranking parameters
    use_percentile_ranking: bool = True
    percentile_threshold: float = 90.0  # Top 10%
    
    # Signal density controls
    min_gap_bars: int = 60
    max_signals_per_hour: int = 3
    max_signals_per_day: int = 20
    
    # Confidence thresholds (fallback if not using percentile)
    confidence_threshold_buy: float = 0.7
    confidence_threshold_sell: float = 0.7
    
    # Time parameters
    bars_per_hour: int = 60  # 60 for 1-minute bars, 12 for 5-minute bars
    bars_per_day: int = 1440  # 1440 for 1-minute 24h, 390 for 1-minute US equity session
    
    # Risk controls
    max_daily_loss: float = 500.0  # Max daily loss in $
    max_position_size: float = 1.0  # Max position size in lots
    
    # Regime filters
    use_regime_filter: bool = False
    min_volatility: float = 0.0
    max_volatility: float = float('inf')


@dataclass
class PipelineResult:
    """Result from the production pipeline."""
    
    signals: pd.DataFrame
    filtered_count: int = 0
    original_count: int = 0
    filter_stats: Dict[str, int] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


class ProductionPipeline:
    """
    Unified production pipeline for signal extraction and filtering.
    
    Ensures consistent signal processing across:
    - Live trading
    - Backtesting
    - OOS validation
    """
    
    def __init__(self, config: Optional[PipelineConfig] = None):
        """Initialize the pipeline with configuration."""
        self.config = config or PipelineConfig()
        self._reset_state()
    
    def _reset_state(self):
        """Reset pipeline state for new processing run."""
        self._signal_times = []  # Track signal timestamps for rate limiting
        self._daily_signals = 0
        self._daily_pnl = 0.0
        self._current_day = None
    
    def process(
        self,
        predictions: pd.DataFrame,
        market_data: Optional[pd.DataFrame] = None,
    ) -> PipelineResult:
        """
        Process predictions through the full pipeline.
        
        Args:
            predictions: DataFrame with columns [timestamp, lstm_pivot_prob, ...]
            market_data: Optional DataFrame with market indicators for regime filtering
        
        Returns:
            PipelineResult with filtered signals and statistics
        """
        self._reset_state()
        
        original_count = len(predictions)
        filter_stats = {}
        
        # Step 1: Apply percentile ranking
        df = self._apply_percentile_ranking(predictions.copy())
        filter_stats['after_ranking'] = len(df[df['passed_ranking']])
        
        # Step 2: Apply min_gap_bars
        df = self._apply_min_gap(df)
        filter_stats['after_min_gap'] = len(df[df['passed_gap']])
        
        # Step 3: Apply hourly rate limit
        df = self._apply_hourly_rate_limit(df)
        filter_stats['after_hourly_limit'] = len(df[df['passed_hourly']])
        
        # Step 4: Apply daily rate limit
        df = self._apply_daily_rate_limit(df)
        filter_stats['after_daily_limit'] = len(df[df['passed_daily']])
        
        # Step 5: Apply regime filter (optional)
        if self.config.use_regime_filter and market_data is not None:
            df = self._apply_regime_filter(df, market_data)
            filter_stats['after_regime'] = len(df[df['passed_regime']])
        
        # Final signals
        final_mask = (
            df['passed_ranking'] &
            df['passed_gap'] &
            df['passed_hourly'] &
            df['passed_daily']
        )
        
        if self.config.use_regime_filter and 'passed_regime' in df.columns:
            final_mask &= df['passed_regime']
        
        signals = df[final_mask].copy()
        
        return PipelineResult(
            signals=signals,
            filtered_count=len(signals),
            original_count=original_count,
            filter_stats=filter_stats,
            metadata={
                'config': self.config.__dict__,
                'processed_at': datetime.now().isoformat(),
            }
        )
    
    def _apply_percentile_ranking(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply percentile-based ranking filter."""
        
        # Find confidence column
        conf_col = None
        for col in ['lstm_pivot_prob', 'pivot_prob', 'confidence', 'prob']:
            if col in df.columns:
                conf_col = col
                break
        
        if conf_col is None:
            df['passed_ranking'] = True
            return df
        
        if self.config.use_percentile_ranking:
            # Calculate threshold from percentile
            threshold = np.percentile(df[conf_col].dropna(), self.config.percentile_threshold)
            df['passed_ranking'] = df[conf_col] >= threshold
        else:
            # Use fixed thresholds
            # For now, use a single threshold
            threshold = self.config.confidence_threshold_buy
            df['passed_ranking'] = df[conf_col] >= threshold
        
        df['confidence_threshold'] = threshold
        
        return df
    
    def _apply_min_gap(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply minimum gap between signals filter."""
        
        min_gap = self.config.min_gap_bars
        
        if min_gap <= 0:
            df['passed_gap'] = True
            return df
        
        passed = np.zeros(len(df), dtype=bool)
        last_signal_idx = -min_gap  # Allow first signal
        
        for i in range(len(df)):
            if df.iloc[i].get('passed_ranking', True):
                if i - last_signal_idx >= min_gap:
                    passed[i] = True
                    last_signal_idx = i
        
        df['passed_gap'] = passed
        
        return df
    
    def _apply_hourly_rate_limit(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply hourly rate limiting."""
        
        max_per_hour = self.config.max_signals_per_hour
        bars_per_hour = self.config.bars_per_hour
        
        if max_per_hour <= 0:
            df['passed_hourly'] = True
            return df
        
        passed = np.zeros(len(df), dtype=bool)
        signal_times = []
        
        for i in range(len(df)):
            # Only consider rows that passed previous filters
            if not df.iloc[i].get('passed_ranking', True) or not df.iloc[i].get('passed_gap', True):
                continue
            
            # Remove signals older than 1 hour
            window_start = i - bars_per_hour
            signal_times = [t for t in signal_times if t > window_start]
            
            # Check if under hourly limit
            if len(signal_times) < max_per_hour:
                passed[i] = True
                signal_times.append(i)
        
        df['passed_hourly'] = passed
        
        return df
    
    def _apply_daily_rate_limit(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply daily rate limiting."""
        
        max_per_day = self.config.max_signals_per_day
        bars_per_day = self.config.bars_per_day
        
        if max_per_day <= 0:
            df['passed_daily'] = True
            return df
        
        passed = np.zeros(len(df), dtype=bool)
        signal_times = []
        
        for i in range(len(df)):
            # Only consider rows that passed previous filters
            prev_passed = (
                df.iloc[i].get('passed_ranking', True) and
                df.iloc[i].get('passed_gap', True) and
                df.iloc[i].get('passed_hourly', True)
            )
            
            if not prev_passed:
                continue
            
            # Remove signals older than 1 day
            window_start = i - bars_per_day
            signal_times = [t for t in signal_times if t > window_start]
            
            # Check if under daily limit
            if len(signal_times) < max_per_day:
                passed[i] = True
                signal_times.append(i)
        
        df['passed_daily'] = passed
        
        return df
    
    def _apply_regime_filter(
        self,
        df: pd.DataFrame,
        market_data: pd.DataFrame
    ) -> pd.DataFrame:
        """Apply regime-based filtering."""
        
        # Check for volatility column (ATR-based)
        vol_col = None
        for col in ['atr_normalized', 'atr', 'volatility']:
            if col in market_data.columns:
                vol_col = col
                break
        
        if vol_col is None:
            df['passed_regime'] = True
            return df
        
        # Merge market data
        if 'timestamp' in df.columns and 'timestamp' in market_data.columns:
            df = df.merge(
                market_data[['timestamp', vol_col]],
                on='timestamp',
                how='left'
            )
        
        # Apply volatility filter
        min_vol = self.config.min_volatility
        max_vol = self.config.max_volatility
        
        if vol_col in df.columns:
            df['passed_regime'] = (
                (df[vol_col] >= min_vol) &
                (df[vol_col] <= max_vol)
            )
        else:
            df['passed_regime'] = True
        
        return df
    
    def get_filter_summary(self, result: PipelineResult) -> str:
        """Generate a human-readable filter summary."""
        
        lines = [
            "Pipeline Filter Summary",
            "=" * 40,
            f"Original predictions: {result.original_count}",
            f"Final signals: {result.filtered_count}",
            f"Filtered out: {result.original_count - result.filtered_count}",
            "",
            "Filter breakdown:",
        ]
        
        for filter_name, count in result.filter_stats.items():
            lines.append(f"  {filter_name}: {count}")
        
        return "\n".join(lines)


def create_default_pipeline() -> ProductionPipeline:
    """Create a pipeline with default production configuration."""
    
    config = PipelineConfig(
        use_percentile_ranking=True,
        percentile_threshold=90.0,  # Top 10%
        min_gap_bars=60,
        max_signals_per_hour=3,
        max_signals_per_day=20,
    )
    
    return ProductionPipeline(config)


def create_aggressive_pipeline() -> ProductionPipeline:
    """Create a pipeline with more aggressive signal extraction."""
    
    config = PipelineConfig(
        use_percentile_ranking=True,
        percentile_threshold=80.0,  # Top 20%
        min_gap_bars=30,
        max_signals_per_hour=5,
        max_signals_per_day=30,
    )
    
    return ProductionPipeline(config)


def create_conservative_pipeline() -> ProductionPipeline:
    """Create a pipeline with conservative signal extraction."""
    
    config = PipelineConfig(
        use_percentile_ranking=True,
        percentile_threshold=95.0,  # Top 5%
        min_gap_bars=120,
        max_signals_per_hour=2,
        max_signals_per_day=10,
    )
    
    return ProductionPipeline(config)


# Module-level convenience function
def process_predictions(
    predictions: pd.DataFrame,
    config: Optional[PipelineConfig] = None,
) -> PipelineResult:
    """Convenience function to process predictions through the pipeline."""
    
    pipeline = ProductionPipeline(config)
    return pipeline.process(predictions)


if __name__ == '__main__':
    # Demo usage
    print("Production Pipeline - Demo")
    print("=" * 60)
    
    # Create sample predictions
    np.random.seed(42)
    n_samples = 1000
    
    sample_predictions = pd.DataFrame({
        'timestamp': pd.date_range('2026-01-01', periods=n_samples, freq='1min'),
        'lstm_pivot_prob': np.random.beta(2, 5, n_samples),  # Skewed towards lower values
    })
    
    # Process through default pipeline
    pipeline = create_default_pipeline()
    result = pipeline.process(sample_predictions)
    
    print(pipeline.get_filter_summary(result))
    print()
    print(f"Configuration: {result.metadata.get('config')}")
