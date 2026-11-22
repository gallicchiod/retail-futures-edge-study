#!/usr/bin/env python3
"""
LSTM Edge Analysis Module - Integrated into Pipeline

This module provides edge analysis capabilities that are integrated into the standard
LSTM training and prediction pipeline. It computes forward returns, signed edge,
and direction usefulness metrics at multiple horizons.

This replaces the standalone analyze_lstm_edge.py script with pipeline-integrated functionality.
"""

import os
import json
import logging
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# Default horizons for forward return analysis
DEFAULT_HORIZONS = [10, 60, 120, 240]


@dataclass
class EdgeMetrics:
    """Metrics for edge analysis at a specific horizon."""
    horizon: int
    n_samples: int
    mean_fwd_return: float
    median_fwd_return: float
    std_fwd_return: float
    hit_rate: float  # Fraction with positive return
    
    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class DirectionEdgeMetrics:
    """Edge metrics split by predicted direction."""
    horizon: int
    direction: int  # 0=MAX/SELL, 1=MIN/BUY, -1=UNKNOWN
    n_samples: int
    mean_fwd_return: float
    median_fwd_return: float
    std_fwd_return: float
    hit_rate: float
    mean_signed_edge: float  # Action-aligned return
    
    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class SignalEdgeMetrics:
    """Edge metrics split by trading signal."""
    horizon: int
    signal: int  # +1=BUY, -1=SELL, 0=NONE
    n_samples: int
    mean_signed_edge: float
    median_signed_edge: float
    std_signed_edge: float
    hit_rate: float
    
    def to_dict(self) -> Dict:
        return asdict(self)


class LSTMEdgeAnalyzer:
    """
    Analyzes LSTM predictions to measure edge at different horizons.
    
    Integrated into the standard pipeline to provide consistent metrics
    for all training runs.
    """
    
    def __init__(self, horizons: Optional[List[int]] = None):
        """
        Initialize edge analyzer.
        
        Args:
            horizons: List of forward-looking horizons (in bars) to analyze
        """
        self.horizons = horizons or DEFAULT_HORIZONS
        self.logger = logging.getLogger(__name__)
    
    def _compute_forward_returns(
        self, 
        close: np.ndarray, 
        horizons: List[int]
    ) -> Dict[int, np.ndarray]:
        """
        Compute forward returns at multiple horizons.
        
        Args:
            close: Array of close prices
            horizons: List of horizons (in bars)
            
        Returns:
            Dictionary mapping horizon -> forward return array
            
        Note:
            Forward returns at the last h bars will be NaN (not enough future data).
            This is intentional for forward-looking metrics.
        """
        close_s = pd.Series(close)
        fwd_returns = {}
        
        for h in horizons:
            # Forward return: close[t+h]/close[t] - 1
            # shift(-h) creates NaN at the end (last h bars have no future data)
            fwd_returns[h] = (close_s.shift(-h) / close_s - 1.0).to_numpy(dtype=float)
        
        return fwd_returns
    
    def _compute_signed_edge(
        self, 
        fwd_return: np.ndarray, 
        signal: np.ndarray
    ) -> np.ndarray:
        """
        Compute strategy-aligned (signed) edge.
        
        Args:
            fwd_return: Forward returns
            signal: Trading signals (+1=BUY, -1=SELL, 0=NONE)
            
        Returns:
            Signed edge array (NaN for signal=0)
        """
        signed_edge = np.full_like(fwd_return, np.nan, dtype=float)
        
        buy_mask = signal == 1
        sell_mask = signal == -1
        
        signed_edge[buy_mask] = fwd_return[buy_mask]
        signed_edge[sell_mask] = -fwd_return[sell_mask]
        
        return signed_edge
    
    def _safe_stats(self, values: np.ndarray) -> Dict[str, float]:
        """Compute statistics safely handling NaN values."""
        values_clean = pd.Series(values).replace([np.inf, -np.inf], np.nan).dropna()
        
        if len(values_clean) == 0:
            return {
                'n': 0,
                'mean': np.nan,
                'median': np.nan,
                'std': np.nan,
                'hit_rate': np.nan
            }
        
        return {
            'n': int(len(values_clean)),
            'mean': float(values_clean.mean()),
            'median': float(values_clean.median()),
            'std': float(values_clean.std()),
            'hit_rate': float((values_clean > 0).mean())
        }
    
    def analyze_timeline(
        self,
        df: pd.DataFrame,
        close_col: str = 'close',
        direction_pred_col: str = 'direction_class_pred',
        action_mode: str = 'label',
        output_dir: Optional[str] = None
    ) -> Dict:
        """
        Analyze edge on full timeline.
        
        Args:
            df: DataFrame with predictions
            close_col: Column name for close prices
            direction_pred_col: Column name for direction predictions
            output_dir: Optional directory to save results
            
        Returns:
            Dictionary with analysis results
        """
        self.logger.info("Analyzing edge on full timeline...")
        
        # Extract data
        close = df[close_col].to_numpy(dtype=float)
        
        # Compute forward returns
        fwd_returns = self._compute_forward_returns(close, self.horizons)
        
        # Overall statistics by horizon
        overall_metrics = []
        for h, fwd_ret in fwd_returns.items():
            stats = self._safe_stats(fwd_ret)
            overall_metrics.append(EdgeMetrics(
                horizon=h,
                n_samples=stats['n'],
                mean_fwd_return=stats['mean'],
                median_fwd_return=stats['median'],
                std_fwd_return=stats['std'],
                hit_rate=stats['hit_rate']
            ))
        
        # Direction-specific analysis
        direction_metrics = []
        if direction_pred_col in df.columns:
            direction_pred = df[direction_pred_col].fillna(-1).to_numpy(dtype=int)
            
            for h, fwd_ret in fwd_returns.items():
                for direction in [0, 1]:  # 0=MAX, 1=MIN
                    mask = direction_pred == direction
                    if mask.sum() > 0:
                        fwd_dir = fwd_ret[mask]
                        stats = self._safe_stats(fwd_dir)
                        
                        # Compute signed edge using the same action semantics as the event pipeline.
                        mode = str(action_mode or 'label').strip().lower()
                        if mode == 'contrarian':
                            # direction_class_pred: 0=NEXT_MAX, 1=NEXT_MIN
                            # contrarian: NEXT_MAX → BUY, NEXT_MIN → SELL
                            signal_arr = np.where(direction_pred == 0, 1, np.where(direction_pred == 1, -1, 0))
                        else:
                            # label: NEXT_MAX → SELL, NEXT_MIN → BUY
                            signal_arr = np.where(direction_pred == 0, -1, np.where(direction_pred == 1, 1, 0))
                        signed_edge = self._compute_signed_edge(fwd_ret, signal_arr)
                        signed_stats = self._safe_stats(signed_edge[mask])
                        
                        direction_metrics.append(DirectionEdgeMetrics(
                            horizon=h,
                            direction=direction,
                            n_samples=stats['n'],
                            mean_fwd_return=stats['mean'],
                            median_fwd_return=stats['median'],
                            std_fwd_return=stats['std'],
                            hit_rate=stats['hit_rate'],
                            mean_signed_edge=signed_stats['mean']
                        ))
        
        results = {
            'overall_metrics': [m.to_dict() for m in overall_metrics],
            'direction_metrics': [m.to_dict() for m in direction_metrics],
            'config': {
                'horizons': self.horizons,
                'direction_pred_col': direction_pred_col,
                'close_col': close_col,
                'action_mode': str(action_mode or 'label')
            }
        }
        
        # Save if output directory provided
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
            
            # Save JSON summary
            json_path = os.path.join(output_dir, 'edge_analysis_timeline.json')
            with open(json_path, 'w') as f:
                json.dump(results, f, indent=2)
            self.logger.info(f"Saved timeline edge analysis to {json_path}")
            
            # Save CSV for easy viewing
            if overall_metrics:
                overall_df = pd.DataFrame([m.to_dict() for m in overall_metrics])
                overall_df.to_csv(
                    os.path.join(output_dir, 'edge_overall_timeline.csv'), 
                    index=False
                )
            
            if direction_metrics:
                direction_df = pd.DataFrame([m.to_dict() for m in direction_metrics])
                direction_df.to_csv(
                    os.path.join(output_dir, 'edge_by_direction_timeline.csv'),
                    index=False
                )
        
        return results
    
    def analyze_events(
        self,
        df: pd.DataFrame,
        close_col: str = 'close',
        signal_col: str = 'signal',
        direction_pred_col: str = 'direction_class_pred',
        output_dir: Optional[str] = None
    ) -> Dict:
        """
        Analyze edge on events only (where signal != 0).
        
        Args:
            df: DataFrame with event predictions
            close_col: Column name for close prices
            signal_col: Column name for trading signals
            direction_pred_col: Column name for direction predictions
            output_dir: Optional directory to save results
            
        Returns:
            Dictionary with analysis results
        """
        self.logger.info("Analyzing edge on events...")
        
        # Filter to events only
        if signal_col in df.columns:
            events_df = df[df[signal_col] != 0].copy()
        else:
            events_df = df.copy()
        
        if len(events_df) == 0:
            self.logger.warning("No events found for edge analysis")
            return {'error': 'no_events'}
        
        self.logger.info(f"Analyzing {len(events_df)} events")
        
        # Extract data
        close = events_df[close_col].to_numpy(dtype=float)
        signal = events_df[signal_col].to_numpy(dtype=int) if signal_col in events_df.columns else np.zeros(len(events_df), dtype=int)
        
        # Compute forward returns
        fwd_returns = self._compute_forward_returns(close, self.horizons)
        
        # Signal-specific edge analysis
        signal_metrics = []
        for h, fwd_ret in fwd_returns.items():
            signed_edge = self._compute_signed_edge(fwd_ret, signal)
            
            for sig in [1, -1]:  # BUY, SELL
                mask = signal == sig
                if mask.sum() > 0:
                    edge_sig = signed_edge[mask]
                    stats = self._safe_stats(edge_sig)
                    
                    signal_metrics.append(SignalEdgeMetrics(
                        horizon=h,
                        signal=sig,
                        n_samples=stats['n'],
                        mean_signed_edge=stats['mean'],
                        median_signed_edge=stats['median'],
                        std_signed_edge=stats['std'],
                        hit_rate=stats['hit_rate']
                    ))
        
        # Direction-specific analysis
        direction_metrics = []
        if direction_pred_col in events_df.columns:
            direction_pred = events_df[direction_pred_col].fillna(-1).to_numpy(dtype=int)
            
            for h, fwd_ret in fwd_returns.items():
                signed_edge = self._compute_signed_edge(fwd_ret, signal)
                
                for direction in [0, 1]:
                    mask = direction_pred == direction
                    if mask.sum() > 0:
                        edge_dir = signed_edge[mask]
                        stats = self._safe_stats(edge_dir)
                        
                        direction_metrics.append(DirectionEdgeMetrics(
                            horizon=h,
                            direction=direction,
                            n_samples=stats['n'],
                            mean_fwd_return=np.nan,  # Not meaningful for events
                            median_fwd_return=np.nan,
                            std_fwd_return=np.nan,
                            hit_rate=stats['hit_rate'],
                            mean_signed_edge=stats['mean']
                        ))
        
        results = {
            'n_events': len(events_df),
            'signal_balance': {
                'BUY': int((signal == 1).sum()),
                'SELL': int((signal == -1).sum()),
                'NONE': int((signal == 0).sum())
            },
            'signal_metrics': [m.to_dict() for m in signal_metrics],
            'direction_metrics': [m.to_dict() for m in direction_metrics],
            'config': {
                'horizons': self.horizons,
                'signal_col': signal_col,
                'direction_pred_col': direction_pred_col,
                'close_col': close_col
            }
        }
        
        # Save if output directory provided
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
            
            # Save JSON summary
            json_path = os.path.join(output_dir, 'edge_analysis_events.json')
            with open(json_path, 'w') as f:
                json.dump(results, f, indent=2)
            self.logger.info(f"Saved events edge analysis to {json_path}")
            
            # Save CSVs
            if signal_metrics:
                signal_df = pd.DataFrame([m.to_dict() for m in signal_metrics])
                signal_df.to_csv(
                    os.path.join(output_dir, 'edge_by_signal_events.csv'),
                    index=False
                )
            
            if direction_metrics:
                direction_df = pd.DataFrame([m.to_dict() for m in direction_metrics])
                direction_df.to_csv(
                    os.path.join(output_dir, 'edge_by_direction_events.csv'),
                    index=False
                )
        
        return results
    
    def compute_cost_aware_metrics(
        self,
        signal_metrics: List[Dict],
        cost_per_trade_pct: float = 0.03
    ) -> Dict:
        """
        Compute net edge after transaction costs.
        
        Args:
            signal_metrics: List of signal edge metrics
            cost_per_trade_pct: Cost per trade as percentage (default 0.03%)
            
        Returns:
            Dictionary with cost-aware metrics
        """
        cost_per_trade = cost_per_trade_pct / 100.0
        
        cost_aware = []
        for metrics in signal_metrics:
            gross_edge = metrics['mean_signed_edge']
            net_edge = gross_edge - cost_per_trade if not np.isnan(gross_edge) else np.nan
            
            cost_aware.append({
                'horizon': metrics['horizon'],
                'signal': metrics['signal'],
                'n_samples': metrics['n_samples'],
                'gross_edge': gross_edge,
                'cost_per_trade': cost_per_trade,
                'net_edge': net_edge,
                'hit_rate': metrics['hit_rate']
            })
        
        return {'cost_aware_metrics': cost_aware, 'cost_per_trade_pct': cost_per_trade_pct}


def verify_direction_mapping(
    df: pd.DataFrame,
    output_dir: Optional[str] = None,
    *,
    action_mode: str = 'label',
) -> Dict:
    """
    Verify direction_class_pred ↔ signal mapping consistency.
    
    This ensures there are no inversions in the direction → signal mapping.
    
    Args:
        df: DataFrame with predictions
        output_dir: Optional directory to save verification report
        
    Returns:
        Dictionary with verification results
    """
    logger.info("Verifying direction → signal mapping...")
    
    mode = str(action_mode or 'label').strip().lower()
    results = {
        'status': 'PASS',
        'issues': [],
        'mapping_table': [],
        'action_mode': mode,
        'mode_detected': None,
    }
    
    # Prefer the effective direction-class column when available (e.g. split-side extraction).
    dir_col = 'direction_class_pred_effective' if 'direction_class_pred_effective' in df.columns else 'direction_class_pred'

    # Check if required columns exist
    if dir_col not in df.columns:
        results['status'] = 'SKIP'
        results['issues'].append(f"{dir_col} column not found")
        return results
    
    if 'signal' not in df.columns:
        results['status'] = 'SKIP'
        results['issues'].append('signal column not found')
        return results
    
    # Create mapping table (events-only: signals are only meaningful when emitted)
    mapping_df = df[[dir_col, 'signal']].copy().dropna()
    try:
        mapping_df['signal'] = pd.to_numeric(mapping_df['signal'], errors='coerce')
    except Exception:
        pass
    mapping_df = mapping_df[mapping_df['signal'] != 0].copy()
    
    if len(mapping_df) == 0:
        results['status'] = 'SKIP'
        results['issues'].append('No non-zero signals found for direction mapping verification')
        return results
    
    # Count occurrences
    mapping_counts = mapping_df.groupby([dir_col, 'signal']).size().reset_index(name='count')
    mapping_counts['pct'] = 100.0 * mapping_counts['count'] / len(mapping_df)
    
    results['mapping_table'] = mapping_counts.to_dict('records')
    
    # Expected mapping depends on action semantics.
    # direction_class_pred encoding (schema-v3):
    # - 0 = NEXT_MAX
    # - 1 = NEXT_MIN
    # - 2 = UNKNOWN
    expected_label = {0: -1, 1: 1, 2: 0}       # NEXT_MAX→SELL, NEXT_MIN→BUY
    expected_contra = {0: 1, 1: -1, 2: 0}      # NEXT_MAX→BUY, NEXT_MIN→SELL

    # Detect dominant mapping for class 0/1 (ignore UNKNOWN).
    def _dominant_signal_for_class(cls: int) -> Optional[int]:
        sub = mapping_counts[mapping_counts[dir_col] == cls]
        if len(sub) == 0:
            return None
        sub = sub.sort_values('count', ascending=False)
        try:
            return int(sub.iloc[0]['signal'])
        except Exception:
            return None

    dom0 = _dominant_signal_for_class(0)
    dom1 = _dominant_signal_for_class(1)
    if dom0 is not None and dom1 is not None:
        if dom0 == expected_label[0] and dom1 == expected_label[1]:
            results['mode_detected'] = 'label'
        elif dom0 == expected_contra[0] and dom1 == expected_contra[1]:
            results['mode_detected'] = 'contrarian'
        else:
            results['mode_detected'] = 'mixed'

    # Check consistency under configured mode.
    expected = expected_contra if mode == 'contrarian' else expected_label
    inversions: List[str] = []

    for cls, exp_sig in [(0, expected.get(0)), (1, expected.get(1))]:
        if exp_sig is None:
            continue
        sub = mapping_counts[mapping_counts[dir_col] == cls]
        if len(sub) == 0:
            continue
        bad = sub[sub['signal'] != exp_sig]
        if len(bad) > 0:
            # Report only the first offending mapping for brevity.
            try:
                bad_sig = int(bad.iloc[0]['signal'])
            except Exception:
                bad_sig = None
            if bad_sig is not None:
                inversions.append(
                    f"{dir_col}={cls} maps to signal={bad_sig} but expected {exp_sig} under action_mode='{mode}'"
                )

    if inversions:
        results['status'] = 'FAIL'
        results['issues'].extend(inversions)
        logger.error(f"Direction mapping verification FAILED: {inversions}")
    else:
        logger.info("Direction mapping verification PASSED")
    
    # Save report
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
        
        report_path = os.path.join(output_dir, 'direction_mapping_verification.json')
        with open(report_path, 'w') as f:
            json.dump(results, f, indent=2)
        
        if len(mapping_counts) > 0:
            csv_path = os.path.join(output_dir, 'direction_signal_mapping.csv')
            mapping_counts.to_csv(csv_path, index=False)
        
        logger.info(f"Saved direction mapping verification to {output_dir}")
    
    return results
