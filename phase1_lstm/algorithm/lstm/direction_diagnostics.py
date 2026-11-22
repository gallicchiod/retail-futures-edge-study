"""
LSTM Direction Diagnostics Tool

End-to-end diagnostics for the dual-sigmoid direction head to identify
why BUY/SELL predictions may be collapsing to one side.

Usage:
    python -m algorithm.lstm.direction_diagnostics [--predictions CSV] [--output-dir DIR]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

# Constants
DEFAULT_PREDICTIONS_PATH = 'storage/latest/4_lstm_predictions.csv'
DEFAULT_LABELS_PATH = 'storage/latest/3_labels.csv'
MIN_PIVOT_SEPARATION_FRACTION = 0.5  # At least 50% of samples should have good separation
DEFAULT_SAMPLE_SIZE = 500  # Number of rows to sample in outputs_samples.csv


def diagnose_labels(df: pd.DataFrame, action_mode: str = 'contrarian') -> Dict[str, Any]:
    """Diagnose label-level data (pivot_direction, pivot_within_N)."""
    result = {'level': 'labels', 'action_mode': action_mode}
    
    # Check required columns
    required = ['pivot_direction', 'pivot_within_N_binary']
    missing = [c for c in required if c not in df.columns]
    if missing:
        result['error'] = f'Missing columns: {missing}'
        return result
    
    # pivot_within distribution
    pv_src = 'pivot_within_N_binary' if 'pivot_within_N_binary' in df.columns else 'pivot_within_N'
    pv_with = pd.to_numeric(df[pv_src], errors='coerce').fillna(0.0).to_numpy(dtype=float) > 0.5
    result['pivot_within_count'] = int(pv_with.sum())
    result['pivot_within_pct'] = float(100 * pv_with.mean())
    
    # pivot_direction distribution
    pv_dir = pd.to_numeric(df['pivot_direction'], errors='coerce').fillna(0).astype(int).values
    result['pivot_direction_counts'] = {
        '0_NONE': int((pv_dir == 0).sum()),
        '1_NEXT_MIN': int((pv_dir == 1).sum()),
        '2_NEXT_MAX': int((pv_dir == 2).sum()),
    }
    
    # Expected BUY/SELL under action_mode
    # CONTRARIAN: NEXT_MIN -> SELL, NEXT_MAX -> BUY
    # LABEL: NEXT_MIN -> BUY, NEXT_MAX -> SELL
    if action_mode == 'contrarian':
        expected_buy = pv_with & (pv_dir == 2)
        expected_sell = pv_with & (pv_dir == 1)
    else:
        expected_buy = pv_with & (pv_dir == 1)
        expected_sell = pv_with & (pv_dir == 2)
    
    result['expected_buy_count'] = int(expected_buy.sum())
    result['expected_sell_count'] = int(expected_sell.sum())
    n_buy = max(result['expected_buy_count'], 1)
    n_sell = max(result['expected_sell_count'], 1)
    result['expected_buy_sell_ratio'] = float(n_buy / n_sell)
    result['expected_balance_ok'] = 0.5 < result['expected_buy_sell_ratio'] < 2.0
    
    return result


def diagnose_targets(df: pd.DataFrame) -> Dict[str, Any]:
    """Diagnose training targets (direction_buy, direction_sell)."""
    result = {'level': 'targets'}
    
    # Check if target columns exist
    if 'direction_buy' in df.columns and 'direction_sell' in df.columns:
        buy = pd.to_numeric(df['direction_buy'], errors='coerce').fillna(0).astype(int).values
        sell = pd.to_numeric(df['direction_sell'], errors='coerce').fillna(0).astype(int).values
        result['direction_buy_sum'] = int(buy.sum())
        result['direction_sell_sum'] = int(sell.sum())
        n_buy = max(result['direction_buy_sum'], 1)
        n_sell = max(result['direction_sell_sum'], 1)
        result['buy_sell_ratio'] = float(n_buy / n_sell)
        result['balance_ok'] = 0.5 < result['buy_sell_ratio'] < 2.0
        result['targets_present'] = True
    else:
        result['targets_present'] = False
        result['error'] = 'direction_buy/direction_sell NOT in columns'
    
    # Check direction_class
    if 'direction_class' in df.columns:
        dc = pd.to_numeric(df['direction_class'], errors='coerce').fillna(2).astype(int).values
        result['direction_class_counts'] = {
            '0_NEXT_MAX': int((dc == 0).sum()),
            '1_NEXT_MIN': int((dc == 1).sum()),
            '2_UNKNOWN': int((dc == 2).sum()),
        }
    
    # Check direction_mask
    if 'direction_mask' in df.columns:
        dm = pd.to_numeric(df['direction_mask'], errors='coerce').fillna(0).astype(int).values
        result['direction_mask_counts'] = {
            '0': int((dm == 0).sum()),
            '1': int((dm == 1).sum()),
        }
        # If mask is sparse but expected_buy/sell are dense, there's a mismatch
        if 'expected_buy_count' in result:
            if result['direction_mask_counts']['1'] < result['expected_buy_count'] + result['expected_sell_count']:
                result['mask_mismatch_warning'] = True
    
    return result


def _prob_stats(arr: np.ndarray) -> Dict[str, float]:
    """Compute summary statistics for a probability array."""
    return {
        'mean': float(arr.mean()),
        'std': float(arr.std()),
        'min': float(arr.min()),
        'max': float(arr.max()),
        'p25': float(np.percentile(arr, 25)),
        'p50': float(np.percentile(arr, 50)),
        'p75': float(np.percentile(arr, 75)),
    }


def _detect_output_schema(df: pd.DataFrame) -> str:
    """Detect which direction output schema is present in the DataFrame.

    Returns one of:
        'dual_sigmoid'  – lstm_buy_prob / lstm_sell_prob
        'class_v3'      – direction_class_prob_0/1/2 + direction_class_pred
        'fallback'      – lstm_dir_prob_1/2 + lstm_direction_pred_effective
        'none'          – nothing recognised
    """
    if 'lstm_buy_prob' in df.columns and 'lstm_sell_prob' in df.columns:
        return 'dual_sigmoid'
    if all(c in df.columns for c in ('direction_class_prob_0', 'direction_class_prob_1', 'direction_class_prob_2')):
        return 'class_v3'
    if 'lstm_dir_prob_1' in df.columns and 'lstm_dir_prob_2' in df.columns:
        return 'fallback'
    return 'none'


def _diagnose_dual_sigmoid(df: pd.DataFrame, result: Dict[str, Any]) -> Dict[str, Any]:
    """Populate *result* with dual-sigmoid diagnostics."""
    buy = pd.to_numeric(df['lstm_buy_prob'], errors='coerce').fillna(np.nan).to_numpy(dtype=float)
    sell = pd.to_numeric(df['lstm_sell_prob'], errors='coerce').fillna(np.nan).to_numpy(dtype=float)

    valid = np.isfinite(buy) & np.isfinite(sell)
    result['valid_count'] = int(valid.sum())
    if valid.sum() == 0:
        result['error'] = 'No valid buy/sell probability values'
        return result

    buy_v, sell_v = buy[valid], sell[valid]
    result['lstm_buy_prob'] = _prob_stats(buy_v)
    result['lstm_sell_prob'] = _prob_stats(sell_v)

    buy_gt_sell = buy_v > sell_v
    result['buy_gt_sell_count'] = int(buy_gt_sell.sum())
    result['buy_gt_sell_pct'] = float(100 * buy_gt_sell.mean())
    result['sell_gt_buy_count'] = int((~buy_gt_sell).sum())
    result['sell_gt_buy_pct'] = float(100 * (~buy_gt_sell).mean())

    # is_event subset
    if 'is_event' in df.columns:
        is_event = pd.to_numeric(df['is_event'], errors='coerce').fillna(0).astype(int).values
        event_mask = (is_event == 1) & valid
        if event_mask.sum() > 0:
            buy_gt_sell_event = buy[event_mask] > sell[event_mask]
            result['is_event_analysis'] = {
                'total_events': int(event_mask.sum()),
                'buy_gt_sell_count': int(buy_gt_sell_event.sum()),
                'buy_gt_sell_pct': float(100 * buy_gt_sell_event.mean()),
            }
        else:
            result['is_event_analysis'] = {'total_events': 0, 'buy_gt_sell_count': 0, 'buy_gt_sell_pct': 0.0}

    result['collapsed_to_sell'] = result['buy_gt_sell_pct'] < 5.0
    result['collapsed_to_buy'] = result['sell_gt_buy_pct'] < 5.0
    result['balance_ok'] = not result['collapsed_to_sell'] and not result['collapsed_to_buy']

    diff = buy_v - sell_v
    result['diff_buy_minus_sell'] = {'mean': float(diff.mean()), 'std': float(diff.std()), 'min': float(diff.min()), 'max': float(diff.max())}

    max_score = np.maximum(buy_v, sell_v)
    argmax_side = (buy_v > sell_v).astype(int)
    result['merge_logic'] = {'max_score_mean': float(max_score.mean()), 'max_score_std': float(max_score.std()), 'argmax_buy_pct': float(100 * argmax_side.mean())}
    return result


def _diagnose_class_v3(df: pd.DataFrame, result: Dict[str, Any]) -> Dict[str, Any]:
    """Populate *result* with schema-v3 (softmax class) diagnostics."""
    p0 = pd.to_numeric(df['direction_class_prob_0'], errors='coerce').fillna(np.nan).to_numpy(dtype=float)
    p1 = pd.to_numeric(df['direction_class_prob_1'], errors='coerce').fillna(np.nan).to_numpy(dtype=float)
    p2 = pd.to_numeric(df['direction_class_prob_2'], errors='coerce').fillna(np.nan).to_numpy(dtype=float)

    valid = np.isfinite(p0) & np.isfinite(p1) & np.isfinite(p2)
    result['valid_count'] = int(valid.sum())
    if valid.sum() == 0:
        result['error'] = 'No valid class probability values'
        return result

    result['direction_class_prob_0'] = _prob_stats(p0[valid])
    result['direction_class_prob_1'] = _prob_stats(p1[valid])
    result['direction_class_prob_2'] = _prob_stats(p2[valid])

    # class 0 = NEXT_MAX (BUY-like), class 1 = NEXT_MIN (SELL-like), class 2 = UNKNOWN
    buy_proxy = p0[valid]
    sell_proxy = p1[valid]
    buy_gt_sell = buy_proxy > sell_proxy
    result['buy_gt_sell_count'] = int(buy_gt_sell.sum())
    result['buy_gt_sell_pct'] = float(100 * buy_gt_sell.mean())
    result['sell_gt_buy_count'] = int((~buy_gt_sell).sum())
    result['sell_gt_buy_pct'] = float(100 * (~buy_gt_sell).mean())

    if 'direction_class_pred' in df.columns:
        pred = pd.to_numeric(df['direction_class_pred'], errors='coerce').fillna(-1).astype(int).values
        result['direction_class_pred_counts'] = {
            '0_NEXT_MAX': int((pred == 0).sum()),
            '1_NEXT_MIN': int((pred == 1).sum()),
            '2_UNKNOWN': int((pred == 2).sum()),
        }

    result['collapsed_to_sell'] = result['buy_gt_sell_pct'] < 5.0
    result['collapsed_to_buy'] = result['sell_gt_buy_pct'] < 5.0
    result['balance_ok'] = not result['collapsed_to_sell'] and not result['collapsed_to_buy']
    return result


def _diagnose_fallback(df: pd.DataFrame, result: Dict[str, Any]) -> Dict[str, Any]:
    """Populate *result* with fallback (lstm_dir_prob_1/2) diagnostics."""
    p1 = pd.to_numeric(df['lstm_dir_prob_1'], errors='coerce').fillna(np.nan).to_numpy(dtype=float)
    p2 = pd.to_numeric(df['lstm_dir_prob_2'], errors='coerce').fillna(np.nan).to_numpy(dtype=float)

    valid = np.isfinite(p1) & np.isfinite(p2)
    result['valid_count'] = int(valid.sum())
    if valid.sum() == 0:
        result['error'] = 'No valid dir prob values'
        return result

    result['lstm_dir_prob_1'] = _prob_stats(p1[valid])
    result['lstm_dir_prob_2'] = _prob_stats(p2[valid])

    # prob_2 = NEXT_MAX (BUY-like), prob_1 = NEXT_MIN (SELL-like)
    # Note: prob_0 is not emitted by the pipeline; only indices 1 and 2 are mapped.
    buy_proxy = p2[valid]
    sell_proxy = p1[valid]
    buy_gt_sell = buy_proxy > sell_proxy
    result['buy_gt_sell_count'] = int(buy_gt_sell.sum())
    result['buy_gt_sell_pct'] = float(100 * buy_gt_sell.mean())
    result['sell_gt_buy_count'] = int((~buy_gt_sell).sum())
    result['sell_gt_buy_pct'] = float(100 * (~buy_gt_sell).mean())

    if 'lstm_direction_pred_effective' in df.columns:
        eff = df['lstm_direction_pred_effective'].value_counts().to_dict()
        result['lstm_direction_pred_effective_counts'] = {str(k): int(v) for k, v in eff.items()}

    result['collapsed_to_sell'] = result['buy_gt_sell_pct'] < 5.0
    result['collapsed_to_buy'] = result['sell_gt_buy_pct'] < 5.0
    result['balance_ok'] = not result['collapsed_to_sell'] and not result['collapsed_to_buy']
    return result


def diagnose_outputs(df: pd.DataFrame) -> Dict[str, Any]:
    """Diagnose model outputs across all supported schemas.

    Supported schemas (checked in order of priority):
      1. dual-sigmoid: ``lstm_buy_prob`` / ``lstm_sell_prob``
      2. schema-v3 class: ``direction_class_prob_0/1/2`` + ``direction_class_pred``
      3. fallback: ``lstm_dir_prob_1/2`` + ``lstm_direction_pred_effective``
    """
    result = {'level': 'outputs'}
    schema = _detect_output_schema(df)
    result['output_schema'] = schema

    if schema == 'dual_sigmoid':
        result['dual_head_present'] = True
        return _diagnose_dual_sigmoid(df, result)
    elif schema == 'class_v3':
        result['dual_head_present'] = False
        result['class_v3_present'] = True
        return _diagnose_class_v3(df, result)
    elif schema == 'fallback':
        result['dual_head_present'] = False
        result['fallback_present'] = True
        return _diagnose_fallback(df, result)
    else:
        result['dual_head_present'] = False
        result['error'] = (
            'No recognised direction output columns. '
            'Expected one of: lstm_buy_prob/lstm_sell_prob (dual-sigmoid), '
            'direction_class_prob_0/1/2 (schema-v3), '
            'or lstm_dir_prob_1/2 (fallback)'
        )
        return result


def diagnose_signals(df: pd.DataFrame) -> Dict[str, Any]:
    """Diagnose final signal outputs."""
    result = {'level': 'signals'}
    
    if 'signal' not in df.columns:
        result['error'] = 'signal column NOT present'
        return result
    
    signal = pd.to_numeric(df['signal'], errors='coerce').fillna(0).astype(int).values
    result['signal_counts'] = {
        'BUY': int((signal > 0).sum()),
        'SELL': int((signal < 0).sum()),
        'NONE': int((signal == 0).sum()),
    }
    
    n_buy = max(result['signal_counts']['BUY'], 1)
    n_sell = max(result['signal_counts']['SELL'], 1)
    result['buy_sell_ratio'] = float(n_buy / n_sell)
    
    # Check for collapse
    total_signals = result['signal_counts']['BUY'] + result['signal_counts']['SELL']
    if total_signals > 0:
        buy_frac = result['signal_counts']['BUY'] / total_signals
        sell_frac = result['signal_counts']['SELL'] / total_signals
        result['buy_frac'] = float(buy_frac)
        result['sell_frac'] = float(sell_frac)
        result['collapsed_to_sell'] = buy_frac < 0.05
        result['collapsed_to_buy'] = sell_frac < 0.05
        result['balance_ok'] = not result['collapsed_to_sell'] and not result['collapsed_to_buy']
    else:
        result['error'] = 'No signals emitted'
        result['balance_ok'] = False
    
    return result


def run_full_diagnostics(
    df_predictions: pd.DataFrame,
    df_labels: Optional[pd.DataFrame] = None,
    action_mode: str = 'contrarian',
) -> Dict[str, Any]:
    """Run all diagnostic checks and return comprehensive report."""
    labels_df = df_labels if df_labels is not None else df_predictions
    report = {
        'timestamp': datetime.utcnow().isoformat(),
        'rows': len(df_predictions),
        'columns': len(df_predictions.columns),
        'labels_rows': (len(labels_df) if labels_df is not None else 0),
        'action_mode': action_mode,
    }
    
    # Run each diagnostic level
    # - labels/targets should be validated against the training/labels dataset when provided.
    # - outputs/signals must be validated on predictions.
    report['labels'] = diagnose_labels(labels_df, action_mode)
    report['targets'] = diagnose_targets(labels_df)
    report['outputs'] = diagnose_outputs(df_predictions)
    report['signals'] = diagnose_signals(df_predictions)
    
    # Compute pivot_prob_separation (for validation gates)
    try:
        if 'lstm_pivot_prob' in df_predictions.columns:
            pivot_prob = pd.to_numeric(df_predictions['lstm_pivot_prob'], errors='coerce').fillna(np.nan).to_numpy(dtype=float)
            valid = np.isfinite(pivot_prob)
            if valid.sum() > 0:
                pivot_prob_v = pivot_prob[valid]
                # Separation: distance from 0.5 threshold
                separation = np.abs(pivot_prob_v - 0.5)
                report['pivot_prob_separation'] = {
                    'mean': float(separation.mean()),
                    'median': float(np.median(separation)),
                    'p95': float(np.percentile(separation, 95)),
                    'fraction_above_0095': float((separation >= 0.095).mean()),
                    'fraction_above_0100': float((separation >= 0.100).mean()),
                }
    except Exception:
        pass
    
    # Overall assessment
    issues = []
    
    # Check labels
    labels = report['labels']
    if 'error' not in labels:
        if not labels.get('expected_balance_ok', True):
            issues.append(f"LABELS: Expected BUY/SELL imbalanced (ratio={labels.get('expected_buy_sell_ratio', 0):.4f})")
    else:
        issues.append(f"LABELS: {labels['error']}")
    
    # Check targets
    targets = report['targets']
    if not targets.get('targets_present', False):
        issues.append(f"TARGETS: {targets.get('error', 'direction_buy/direction_sell missing')}")
    elif not targets.get('balance_ok', True):
        issues.append(f"TARGETS: BUY/SELL imbalanced (ratio={targets.get('buy_sell_ratio', 0):.4f})")
    
    # Check outputs (multi-schema aware)
    outputs = report['outputs']
    has_any_schema = (
        outputs.get('dual_head_present', False)
        or outputs.get('class_v3_present', False)
        or outputs.get('fallback_present', False)
    )
    if not has_any_schema:
        issues.append(f"OUTPUTS: {outputs.get('error', 'no recognised direction output columns')}")
    elif outputs.get('collapsed_to_sell', False):
        issues.append(f"OUTPUTS: COLLAPSED TO SELL (buy>sell only {outputs.get('buy_gt_sell_pct', 0):.2f}%)")
    elif outputs.get('collapsed_to_buy', False):
        issues.append(f"OUTPUTS: COLLAPSED TO BUY (sell>buy only {outputs.get('sell_gt_buy_pct', 0):.2f}%)")
    
    # Check signals
    signals = report['signals']
    if 'error' in signals:
        issues.append(f"SIGNALS: {signals['error']}")
    elif signals.get('collapsed_to_sell', False):
        issues.append(f"SIGNALS: COLLAPSED TO SELL (buy_frac={signals.get('buy_frac', 0):.4f})")
    elif signals.get('collapsed_to_buy', False):
        issues.append(f"SIGNALS: COLLAPSED TO BUY (sell_frac={signals.get('sell_frac', 0):.4f})")
    
    # Check pivot_prob_separation gate
    if 'pivot_prob_separation' in report:
        sep = report['pivot_prob_separation']
        if sep['fraction_above_0095'] < 0.5:
            issues.append(f"PIVOT_SEPARATION: Only {100*sep['fraction_above_0095']:.1f}% samples have separation>=0.095")
    
    report['issues'] = issues
    report['pass'] = len(issues) == 0
    
    return report


def print_report(report: Dict[str, Any]) -> None:
    """Print human-readable report to stdout."""
    print("=" * 70)
    print("LSTM DIRECTION DIAGNOSTICS REPORT")
    print("=" * 70)
    print(f"Timestamp: {report.get('timestamp', 'N/A')}")
    print(f"Rows: {report.get('rows', 0):,}")
    print(f"Action Mode: {report.get('action_mode', 'N/A')}")
    print()
    
    # Labels
    labels = report.get('labels', {})
    print("1. LABELS (pivot_direction, pivot_within_N)")
    print("-" * 50)
    if 'error' in labels:
        print(f"   ERROR: {labels['error']}")
    else:
        print(f"   Pivot within count: {labels.get('pivot_within_count', 0):,}")
        pd_counts = labels.get('pivot_direction_counts', {})
        print(f"   Pivot direction:")
        for k, v in pd_counts.items():
            print(f"      {k}: {v:,}")
        print(f"   Expected BUY: {labels.get('expected_buy_count', 0):,}")
        print(f"   Expected SELL: {labels.get('expected_sell_count', 0):,}")
        print(f"   BUY/SELL ratio: {labels.get('expected_buy_sell_ratio', 0):.4f}")
        print(f"   Balance OK: {'✓' if labels.get('expected_balance_ok', False) else '✗'}")
    print()
    
    # Targets
    targets = report.get('targets', {})
    print("2. TARGETS (direction_buy, direction_sell)")
    print("-" * 50)
    if not targets.get('targets_present', False):
        print(f"   ERROR: {targets.get('error', 'Targets not present')}")
    else:
        print(f"   direction_buy sum: {targets.get('direction_buy_sum', 0):,}")
        print(f"   direction_sell sum: {targets.get('direction_sell_sum', 0):,}")
        print(f"   BUY/SELL ratio: {targets.get('buy_sell_ratio', 0):.4f}")
        print(f"   Balance OK: {'✓' if targets.get('balance_ok', False) else '✗'}")
    dc_counts = targets.get('direction_class_counts', {})
    if dc_counts:
        print(f"   direction_class:")
        for k, v in dc_counts.items():
            print(f"      {k}: {v:,}")
    dm_counts = targets.get('direction_mask_counts', {})
    if dm_counts:
        print(f"   direction_mask:")
        for k, v in dm_counts.items():
            print(f"      {k}: {v:,}")
    print()
    
    # Outputs
    outputs = report.get('outputs', {})
    schema = outputs.get('output_schema', 'none')
    schema_label = {
        'dual_sigmoid': 'dual-sigmoid (lstm_buy_prob / lstm_sell_prob)',
        'class_v3': 'schema-v3 (direction_class_prob_0/1/2)',
        'fallback': 'fallback (lstm_dir_prob_1/2)',
        'none': 'none',
    }.get(schema, schema)
    print(f"3. OUTPUTS — schema: {schema_label}")
    print("-" * 50)
    has_any_schema = (
        outputs.get('dual_head_present', False)
        or outputs.get('class_v3_present', False)
        or outputs.get('fallback_present', False)
    )
    if not has_any_schema:
        print(f"   ERROR: {outputs.get('error', 'No recognised output columns')}")
    else:
        if schema == 'dual_sigmoid':
            buy_stats = outputs.get('lstm_buy_prob', {})
            sell_stats = outputs.get('lstm_sell_prob', {})
            print(f"   lstm_buy_prob:  mean={buy_stats.get('mean', 0):.4f}, std={buy_stats.get('std', 0):.4f}")
            print(f"   lstm_sell_prob: mean={sell_stats.get('mean', 0):.4f}, std={sell_stats.get('std', 0):.4f}")
            diff = outputs.get('diff_buy_minus_sell', {})
            print(f"   diff (buy-sell): mean={diff.get('mean', 0):.4f}, std={diff.get('std', 0):.4f}")
        elif schema == 'class_v3':
            for i in range(3):
                stats = outputs.get(f'direction_class_prob_{i}', {})
                print(f"   direction_class_prob_{i}: mean={stats.get('mean', 0):.4f}, std={stats.get('std', 0):.4f}")
            pred_counts = outputs.get('direction_class_pred_counts', {})
            if pred_counts:
                print(f"   direction_class_pred: {pred_counts}")
        elif schema == 'fallback':
            for k in ('lstm_dir_prob_1', 'lstm_dir_prob_2'):
                stats = outputs.get(k, {})
                print(f"   {k}: mean={stats.get('mean', 0):.4f}, std={stats.get('std', 0):.4f}")
            eff_counts = outputs.get('lstm_direction_pred_effective_counts', {})
            if eff_counts:
                print(f"   lstm_direction_pred_effective: {eff_counts}")

        print(f"   buy > sell: {outputs.get('buy_gt_sell_count', 0):,} ({outputs.get('buy_gt_sell_pct', 0):.2f}%)")
        print(f"   sell > buy: {outputs.get('sell_gt_buy_count', 0):,} ({outputs.get('sell_gt_buy_pct', 0):.2f}%)")
        if outputs.get('collapsed_to_sell', False):
            print("   ⚠️  COLLAPSED TO SELL")
        elif outputs.get('collapsed_to_buy', False):
            print("   ⚠️  COLLAPSED TO BUY")
        else:
            print(f"   Balance OK: ✓")
    print()
    
    # Signals
    signals = report.get('signals', {})
    print("4. SIGNALS")
    print("-" * 50)
    if 'error' in signals:
        print(f"   ERROR: {signals['error']}")
    else:
        sc = signals.get('signal_counts', {})
        print(f"   BUY: {sc.get('BUY', 0):,}")
        print(f"   SELL: {sc.get('SELL', 0):,}")
        print(f"   NONE: {sc.get('NONE', 0):,}")
        print(f"   buy_frac: {signals.get('buy_frac', 0):.4f}")
        print(f"   sell_frac: {signals.get('sell_frac', 0):.4f}")
        if signals.get('collapsed_to_sell', False):
            print("   ⚠️  COLLAPSED TO SELL")
        elif signals.get('collapsed_to_buy', False):
            print("   ⚠️  COLLAPSED TO BUY")
        else:
            print(f"   Balance OK: ✓")
    print()
    
    # Summary
    print("=" * 70)
    print("SUMMARY")
    print("=" * 70)
    issues = report.get('issues', [])
    if issues:
        print("ISSUES FOUND:")
        for issue in issues:
            print(f"   ✗ {issue}")
    else:
        print("   ✓ No issues found")
    print()
    print(f"OVERALL: {'PASS' if report.get('pass', False) else 'FAIL'}")
    print("=" * 70)


def generate_feature_schema(df: pd.DataFrame, training_cols: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    Generate feature schema validation report.
    
    Args:
        df: Dataframe with features
        training_cols: Expected columns from training (None = no comparison)
    
    Returns:
        Schema report with column hash, order, and missing/extra columns
    """
    schema = {
        'n_columns': len(df.columns),
        'columns': list(df.columns),
        'column_hash': hashlib.sha256('|'.join(df.columns).encode()).hexdigest()[:16],
        'dtypes': {c: str(df[c].dtype) for c in df.columns},
    }
    
    if training_cols:
        current_set = set(df.columns)
        training_set = set(training_cols)
        schema['missing_columns'] = sorted(list(training_set - current_set))
        schema['extra_columns'] = sorted(list(current_set - training_set))
        schema['column_order_match'] = list(df.columns) == training_cols
    
    return schema


def sample_outputs(df: pd.DataFrame, n_samples: int = DEFAULT_SAMPLE_SIZE) -> pd.DataFrame:
    """
    Sample key columns from outputs for detailed inspection.
    
    Args:
        df: Full predictions dataframe
        n_samples: Number of samples (default from DEFAULT_SAMPLE_SIZE constant)
    
    Returns:
        Sampled dataframe with key columns
    """
    key_cols = []
    
    # Essential columns
    if 'timestamp' in df.columns:
        key_cols.append('timestamp')
    
    # Label columns
    for col in ['pivot_direction', 'pivot_within_N_binary', 'is_event']:
        if col in df.columns:
            key_cols.append(col)
    
    # Target columns
    for col in ['direction_buy', 'direction_sell', 'direction_mask', 'direction_class']:
        if col in df.columns:
            key_cols.append(col)
    
    # Output columns (all supported schemas)
    for col in [
        'lstm_buy_prob', 'lstm_sell_prob',                          # dual-sigmoid
        'direction_class_prob_0', 'direction_class_prob_1',         # schema-v3
        'direction_class_prob_2', 'direction_class_pred',
        'lstm_dir_prob_1', 'lstm_dir_prob_2',                      # fallback
        'lstm_direction_pred_effective',
        'lstm_direction_pred', 'signal',
    ]:
        if col in df.columns:
            key_cols.append(col)
    
    # Sample evenly across the dataset
    if len(df) <= n_samples:
        return df[key_cols] if key_cols else df
    
    indices = np.linspace(0, len(df) - 1, n_samples, dtype=int)
    return df.iloc[indices][key_cols] if key_cols else df.iloc[indices]


def save_comprehensive_report(
    report: Dict[str, Any],
    output_dir: str,
    df_predictions: Optional[pd.DataFrame] = None,
    df_labels: Optional[pd.DataFrame] = None,
    training_feature_cols: Optional[List[str]] = None,
) -> Dict[str, str]:
    """
    Save comprehensive diagnostics report with all required outputs.
    
    Args:
        report: Full diagnostics report from run_full_diagnostics
        output_dir: Output directory (e.g., storage/runs/<train_id>/direction_diagnostics/)
        df_predictions: Predictions dataframe (for outputs sampling)
        df_labels: Labels dataframe (for labels analysis)
        training_feature_cols: Expected training columns (for schema validation)
    
    Returns:
        Dictionary with paths to all saved files
    """
    os.makedirs(output_dir, exist_ok=True)
    saved_files = {}
    
    # 1. labels_summary.json
    labels_path = os.path.join(output_dir, 'labels_summary.json')
    with open(labels_path, 'w') as f:
        json.dump(report.get('labels', {}), f, indent=2, default=str)
    saved_files['labels_summary'] = labels_path
    
    # 2. targets_summary.json
    targets_path = os.path.join(output_dir, 'targets_summary.json')
    with open(targets_path, 'w') as f:
        json.dump(report.get('targets', {}), f, indent=2, default=str)
    saved_files['targets_summary'] = targets_path
    
    # 3. outputs_summary.json
    outputs_path = os.path.join(output_dir, 'outputs_summary.json')
    with open(outputs_path, 'w') as f:
        json.dump(report.get('outputs', {}), f, indent=2, default=str)
    saved_files['outputs_summary'] = outputs_path
    
    # 4. outputs_samples.csv (200-500 sampled rows)
    if df_predictions is not None:
        samples_path = os.path.join(output_dir, 'outputs_samples.csv')
        df_samples = sample_outputs(df_predictions, n_samples=DEFAULT_SAMPLE_SIZE)
        df_samples.to_csv(samples_path, index=False)
        saved_files['outputs_samples'] = samples_path
    
    # 5. feature_schema.json
    if df_predictions is not None or df_labels is not None:
        df_for_schema = df_predictions if df_predictions is not None else df_labels
        schema = generate_feature_schema(df_for_schema, training_feature_cols)
        schema_path = os.path.join(output_dir, 'feature_schema.json')
        with open(schema_path, 'w') as f:
            json.dump(schema, f, indent=2, default=str)
        saved_files['feature_schema'] = schema_path
    
    # 6. Full report (for reference)
    full_report_path = os.path.join(output_dir, 'full_report.json')
    with open(full_report_path, 'w') as f:
        json.dump(report, f, indent=2, default=str)
    saved_files['full_report'] = full_report_path
    
    return saved_files


def save_report(report: Dict[str, Any], output_dir: str, prefix: str = 'direction_diagnostics') -> Tuple[str, str]:
    """
    Save report to JSON and summary CSV (legacy function for backward compatibility).
    
    Note: For new code, use save_comprehensive_report() instead.
    
    Args:
        report: Full diagnostics report from run_full_diagnostics
        output_dir: Output directory path
        prefix: Filename prefix for saved files
        
    Returns:
        Tuple of (json_path, csv_path) for the saved files
    """
    os.makedirs(output_dir, exist_ok=True)
    
    timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
    json_path = os.path.join(output_dir, f'{prefix}_{timestamp}.json')
    csv_path = os.path.join(output_dir, f'{prefix}_summary_{timestamp}.csv')
    
    # Save full JSON
    with open(json_path, 'w') as f:
        json.dump(report, f, indent=2, default=str)
    
    # Save summary CSV
    summary_rows = []
    
    labels = report.get('labels', {})
    summary_rows.append({
        'level': 'labels',
        'metric': 'expected_buy_count',
        'value': labels.get('expected_buy_count', 0),
    })
    summary_rows.append({
        'level': 'labels',
        'metric': 'expected_sell_count',
        'value': labels.get('expected_sell_count', 0),
    })
    summary_rows.append({
        'level': 'labels',
        'metric': 'expected_buy_sell_ratio',
        'value': labels.get('expected_buy_sell_ratio', 0),
    })
    
    targets = report.get('targets', {})
    summary_rows.append({
        'level': 'targets',
        'metric': 'direction_buy_sum',
        'value': targets.get('direction_buy_sum', 0),
    })
    summary_rows.append({
        'level': 'targets',
        'metric': 'direction_sell_sum',
        'value': targets.get('direction_sell_sum', 0),
    })
    
    outputs = report.get('outputs', {})
    summary_rows.append({
        'level': 'outputs',
        'metric': 'buy_gt_sell_pct',
        'value': outputs.get('buy_gt_sell_pct', 0),
    })
    summary_rows.append({
        'level': 'outputs',
        'metric': 'collapsed_to_sell',
        'value': int(outputs.get('collapsed_to_sell', False)),
    })
    
    signals = report.get('signals', {})
    sc = signals.get('signal_counts', {})
    summary_rows.append({
        'level': 'signals',
        'metric': 'BUY_count',
        'value': sc.get('BUY', 0),
    })
    summary_rows.append({
        'level': 'signals',
        'metric': 'SELL_count',
        'value': sc.get('SELL', 0),
    })
    summary_rows.append({
        'level': 'signals',
        'metric': 'buy_frac',
        'value': signals.get('buy_frac', 0),
    })
    
    df_summary = pd.DataFrame(summary_rows)
    df_summary.to_csv(csv_path, index=False)
    
    return json_path, csv_path


def main():
    parser = argparse.ArgumentParser(description='LSTM Direction Diagnostics')
    parser.add_argument('--predictions', type=str, help='Path to predictions CSV')
    parser.add_argument('--labels', type=str, help='Path to labels CSV (e.g., 3_labels.csv)')
    parser.add_argument('--output-dir', type=str, default='storage/runs', help='Output directory for reports')
    parser.add_argument('--action-mode', type=str, default='contrarian', help='Action mode (contrarian/label)')
    parser.add_argument('--mode', type=str, default='predictions_only', 
                        choices=['micro_train', 'predictions_only'],
                        help='Execution mode: micro_train (1-2 epochs) or predictions_only')
    parser.add_argument('--feature-cols', type=str, nargs='*', help='Expected training feature columns for schema validation')
    args = parser.parse_args()
    
    # Determine output directory structure
    if args.output_dir and 'direction_diagnostics' not in args.output_dir:
        output_dir = os.path.join(args.output_dir, 'direction_diagnostics')
    else:
        output_dir = args.output_dir
    
    # Load predictions data
    df_predictions = None
    if args.predictions:
        print(f"Loading predictions from {args.predictions}")
        df_predictions = pd.read_csv(args.predictions)
    else:
        # Try default location
        if os.path.exists(DEFAULT_PREDICTIONS_PATH):
            print(f"Loading from default: {DEFAULT_PREDICTIONS_PATH}")
            df_predictions = pd.read_csv(DEFAULT_PREDICTIONS_PATH)
        else:
            print("No predictions file found. Use --predictions to specify.")
            return
    
    # Load labels data (optional, for comprehensive analysis)
    df_labels = None
    if args.labels:
        print(f"Loading labels from {args.labels}")
        df_labels = pd.read_csv(args.labels)
    elif os.path.exists(DEFAULT_LABELS_PATH):
        print(f"Loading labels from {DEFAULT_LABELS_PATH}")
        df_labels = pd.read_csv(DEFAULT_LABELS_PATH)
    
    # Run diagnostics
    print(f"\nRunning diagnostics in mode: {args.mode}")
    if args.mode == 'micro_train':
        print("Note: Micro-train validation expects reduced epochs (1-2) for quick validation")
    
    report = run_full_diagnostics(df_predictions, df_labels=df_labels, action_mode=args.action_mode)
    
    # Print report
    print_report(report)
    
    # Save comprehensive report with all required outputs
    saved_files = save_comprehensive_report(
        report,
        output_dir,
        df_predictions=df_predictions,
        df_labels=df_labels,
        training_feature_cols=args.feature_cols,
    )
    
    print(f"\n{'='*70}")
    print("SAVED FILES:")
    print('='*70)
    for name, path in saved_files.items():
        print(f"  {name:20s}: {path}")
    print()
    
    # Validation gates (as per requirements)
    print('='*70)
    print("VALIDATION GATES:")
    print('='*70)
    
    outputs = report.get('outputs', {})
    signals = report.get('signals', {})
    
    # Gate 1: buy_frac >= 0.05 and sell_frac >= 0.05
    buy_frac = signals.get('buy_frac', 0)
    sell_frac = signals.get('sell_frac', 0)
    gate1_pass = buy_frac >= 0.05 and sell_frac >= 0.05
    print(f"Gate 1 (balance): buy_frac={buy_frac:.4f} (>= 0.05), sell_frac={sell_frac:.4f} (>= 0.05)")
    print(f"  Status: {'✓ PASS' if gate1_pass else '✗ FAIL'}")
    
    # Gate 2: buy > sell percentage > 5% (overall)
    buy_gt_sell_pct = outputs.get('buy_gt_sell_pct', 0)
    gate2_pass = buy_gt_sell_pct > 5.0
    print(f"Gate 2 (separation): buy>sell = {buy_gt_sell_pct:.2f}% (> 5%)")
    print(f"  Status: {'✓ PASS' if gate2_pass else '✗ FAIL'}")
    
    # Gate 3: pivot_prob_separation >= 0.095
    gate3_pass = False
    if 'pivot_prob_separation' in report:
        sep = report['pivot_prob_separation']
        gate3_pass = sep['fraction_above_0095'] >= MIN_PIVOT_SEPARATION_FRACTION
        print(f"Gate 3 (pivot_prob_separation): fraction>=0.095: {100*sep['fraction_above_0095']:.1f}% (also @ 0.10: {100*sep['fraction_above_0100']:.1f}%)")
        print(f"  Status: {'✓ PASS' if gate3_pass else '✗ FAIL'}")
    else:
        print(f"Gate 3 (pivot_prob_separation): N/A (lstm_pivot_prob not in columns)")
    
    # Gate 4: No collapse in first epoch (for micro_train mode)
    if args.mode == 'micro_train':
        direction_balance = not outputs.get('collapsed_to_sell', False) and not outputs.get('collapsed_to_buy', False)
        print(f"Gate 4 (micro-train stability): direction balance not collapsed")
        print(f"  Status: {'✓ PASS' if direction_balance else '✗ FAIL'}")
    
    print()
    
    # Overall status
    all_gates_pass = gate1_pass and gate2_pass
    if 'pivot_prob_separation' in report:
        all_gates_pass = all_gates_pass and gate3_pass
    if args.mode == 'micro_train':
        all_gates_pass = all_gates_pass and direction_balance
    
    print('='*70)
    print(f"OVERALL VALIDATION: {'✓ PASS' if all_gates_pass else '✗ FAIL'}")
    print('='*70)


if __name__ == '__main__':
    main()
