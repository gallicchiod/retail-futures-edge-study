#!/usr/bin/env python3
"""
LSTM Training Run Scorecard Generator

Generates comprehensive scorecards for each LSTM training run to compare
baseline vs variants objectively.
"""

import os
import json
import logging
from dataclasses import dataclass, asdict, field
from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class LSTMRunScorecard:
    """Comprehensive scorecard for an LSTM training run."""
    
    # Run identification
    run_id: str
    timestamp: str
    
    # Configuration
    direction_loss_type: str
    direction_loss_params: Dict
    class_balance_enabled: bool
    max_direction_weight: float
    
    # Class balance metrics (timeline)
    timeline_rows: int
    pred_direction_balance: Dict[str, int]  # {0: count, 1: count, 2: count}
    
    # Event balance metrics
    n_events: int
    event_signal_balance: Dict[str, int]  # {BUY: count, SELL: count}
    
    # Direction usefulness @ H={10,60,120,240}
    direction_usefulness: Dict[int, Dict]  # horizon -> {dir_0_mean_edge, dir_1_mean_edge}
    
    # Cost-aware edge
    cost_per_trade_pct: float
    net_edge_by_horizon: Dict[int, float]  # horizon -> mean net edge

    # Per-side net edge (BUY/SELL)
    net_edge_by_horizon_buy: Dict[int, float] = field(default_factory=dict)
    net_edge_by_horizon_sell: Dict[int, float] = field(default_factory=dict)

    # Timeline sniper separation proxy (computed from predictions)
    pivot_prob_separation: Optional[float] = None
    pivot_prob_separation_within_col: Optional[str] = None
    pivot_prob_separation_within_threshold: Optional[float] = None

    # Event-side fractions (events only)
    buy_frac: float = 0.0
    sell_frac: float = 0.0
    
    # Trade activity
    trades_per_day: float = 0.0
    total_trades_in_period: int = 0
    span_days: float = 0.0
    
    # Summary flags
    is_elite: bool = False
    notes: str = ""
    
    def to_dict(self) -> Dict:
        return asdict(self)
    
    def to_summary_row(self) -> Dict:
        """Flatten to a single row for CSV export."""
        row = {
            'run_id': self.run_id,
            'timestamp': self.timestamp,
            'direction_loss': self.direction_loss_type,
            'class_balance': self.class_balance_enabled,
            'max_weight': self.max_direction_weight,
            'timeline_rows': self.timeline_rows,
            'n_events': self.n_events,
            'buy_events': self.event_signal_balance.get('BUY', 0),
            'sell_events': self.event_signal_balance.get('SELL', 0),
            'buy_frac': float(self.buy_frac),
            'sell_frac': float(self.sell_frac),
            'buy_pct': 100.0 * self.event_signal_balance.get('BUY', 0) / self.n_events if self.n_events > 0 else 0.0,
            'sell_pct': 100.0 * self.event_signal_balance.get('SELL', 0) / self.n_events if self.n_events > 0 else 0.0,
            'trades_per_day': self.trades_per_day,
            'total_trades': self.total_trades_in_period,
            'span_days': self.span_days,
            'cost_per_trade_pct': self.cost_per_trade_pct,
            'pivot_prob_separation': self.pivot_prob_separation if self.pivot_prob_separation is not None else np.nan,
        }
        
        # Add horizon-specific metrics
        for h in [10, 60, 120, 240]:
            if h in self.net_edge_by_horizon:
                row[f'net_edge_h{h}'] = self.net_edge_by_horizon[h]
            else:
                row[f'net_edge_h{h}'] = np.nan

            row[f'net_edge_h{h}_buy'] = self.net_edge_by_horizon_buy.get(h, np.nan)
            row[f'net_edge_h{h}_sell'] = self.net_edge_by_horizon_sell.get(h, np.nan)
            
            if h in self.direction_usefulness:
                du = self.direction_usefulness[h]
                row[f'dir0_edge_h{h}'] = du.get('dir_0_mean_edge', np.nan)
                row[f'dir1_edge_h{h}'] = du.get('dir_1_mean_edge', np.nan)
        
        row['is_elite'] = self.is_elite
        row['notes'] = self.notes
        
        return row


class ScorecardGenerator:
    """Generates scorecards for LSTM training runs."""
    
    def __init__(self, cost_per_trade_pct: float = 0.03):
        """
        Initialize scorecard generator.
        
        Args:
            cost_per_trade_pct: Default cost per trade (percentage)
        """
        self.cost_per_trade_pct = cost_per_trade_pct
        self.logger = logging.getLogger(__name__)
    
    def generate(
        self,
        run_id: str,
        predictions_csv: str,
        events_csv: str,
        edge_analysis_dir: str,
        config: Dict,
        output_dir: str
    ) -> LSTMRunScorecard:
        """
        Generate scorecard for a training run.
        
        Args:
            run_id: Unique run identifier
            predictions_csv: Path to 4_lstm_predictions.csv
            events_csv: Path to 4_lstm_events.csv
            edge_analysis_dir: Directory with edge analysis results
            config: Configuration dictionary
            output_dir: Directory to save scorecard
            
        Returns:
            LSTMRunScorecard object
        """
        self.logger.info(f"Generating scorecard for run {run_id}...")
        
        # Load data
        try:
            df_pred = pd.read_csv(predictions_csv, low_memory=False)
        except Exception as e:
            self.logger.error(f"Failed to load predictions: {e}")
            df_pred = pd.DataFrame()
        
        try:
            df_events = pd.read_csv(events_csv, low_memory=False)
        except Exception as e:
            self.logger.error(f"Failed to load events: {e}")
            df_events = pd.DataFrame()
        
        # Load edge analysis
        try:
            with open(os.path.join(edge_analysis_dir, 'edge_analysis_events.json')) as f:
                edge_events = json.load(f)
        except Exception as e:
            self.logger.warning(f"Failed to load edge analysis: {e}")
            edge_events = {}
        
        # Extract configuration (robust across legacy config shapes)
        models_cfg = config.get('models', {}) if isinstance(config, dict) else {}
        lstm_cfg = models_cfg.get('lstm', {}) or {}
        mt_cfg = models_cfg.get('lstm_multitask', {}) or {}

        direction_loss = lstm_cfg.get('direction_loss', 'binary_crossentropy')
        
        if direction_loss == 'focal':
            loss_params = {
                'alpha': lstm_cfg.get('direction_focal_alpha', 0.25),
                'gamma': lstm_cfg.get('direction_focal_gamma', 2.0)
            }
        elif direction_loss == 'margin':
            loss_params = {
                'margin': lstm_cfg.get('direction_margin', 1.0)
            }
        else:
            loss_params = {}

        try:
            dir_bal = mt_cfg.get('direction_balance', {}) or {}
            class_balance_enabled = bool(dir_bal.get('enabled', False))
            max_weight = float(dir_bal.get('max_weight', 1.0) or 1.0)
        except Exception:
            class_balance_enabled = False
            max_weight = 1.0
        
        # Timeline metrics
        timeline_rows = len(df_pred)
        
        # Direction balance (timeline)
        if 'direction_class_pred' in df_pred.columns:
            dir_counts = df_pred['direction_class_pred'].value_counts().to_dict()
            pred_direction_balance = {
                '0_MAX': int(dir_counts.get(0, 0)),
                '1_MIN': int(dir_counts.get(1, 0)),
                '2_UNKNOWN': int(dir_counts.get(2, 0))
            }
        else:
            pred_direction_balance = {}
        
        # Event metrics
        n_events = len(df_events)
        
        if 'signal' in df_events.columns:
            buy_count = int((df_events['signal'] == 1).sum())
            sell_count = int((df_events['signal'] == -1).sum())
            event_signal_balance = {
                'BUY': buy_count,
                'SELL': sell_count
            }
        else:
            event_signal_balance = {'BUY': 0, 'SELL': 0}

        buy_frac = float(event_signal_balance.get('BUY', 0) / max(1, n_events)) if n_events else 0.0
        sell_frac = float(event_signal_balance.get('SELL', 0) / max(1, n_events)) if n_events else 0.0
        
        # Direction usefulness
        direction_usefulness = {}
        if 'direction_metrics' in edge_events:
            for metric in edge_events['direction_metrics']:
                h = metric['horizon']
                direction = metric['direction']
                
                if h not in direction_usefulness:
                    direction_usefulness[h] = {}
                
                key = f'dir_{direction}_mean_edge'
                direction_usefulness[h][key] = metric['mean_signed_edge']
        
        # Cost-aware edge
        cost_pct = self.cost_per_trade_pct
        net_edge_by_horizon: Dict[int, List[float]] = {}
        net_edge_by_horizon_buy: Dict[int, float] = {}
        net_edge_by_horizon_sell: Dict[int, float] = {}
        
        if 'signal_metrics' in edge_events:
            for metric in edge_events['signal_metrics']:
                h = int(metric.get('horizon'))
                sig = int(metric.get('signal'))
                gross_edge = metric.get('mean_signed_edge', np.nan)

                if gross_edge is None or (isinstance(gross_edge, float) and np.isnan(gross_edge)):
                    net_edge = np.nan
                else:
                    net_edge = float(gross_edge) - (cost_pct / 100.0)

                net_edge_by_horizon.setdefault(h, []).append(net_edge)
                if sig == 1:
                    net_edge_by_horizon_buy[h] = float(net_edge)
                elif sig == -1:
                    net_edge_by_horizon_sell[h] = float(net_edge)
        
        # Average net edge across BUY/SELL
        net_edge_by_horizon = {
            h: float(np.nanmean(edges)) if edges else np.nan
            for h, edges in net_edge_by_horizon.items()
        }

        # Pivot-prob separation (same proxy used by the timeline-sniper gate)
        pivot_prob_sep, sep_within_col, sep_within_thr = self._compute_pivot_prob_separation(df_pred, config)
        
        # Trade activity
        if 'timestamp' in df_events.columns:
            try:
                df_events['ts'] = pd.to_datetime(df_events['timestamp'])
                span_days = (df_events['ts'].max() - df_events['ts'].min()).total_seconds() / 86400
            except:
                span_days = len(df_pred) / (24 * 60)  # Assume 1-min bars
        else:
            span_days = len(df_pred) / (24 * 60)
        
        trades_per_day = n_events / max(span_days, 1.0) if span_days > 0 else 0.0
        
        # Elite determination
        # Criteria: 
        # - 300-1000 trades
        # - BUY/SELL balance > 30% each
        # - Positive net edge at H>=120
        is_elite = False
        notes = []
        
        if n_events >= 300 and n_events <= 1000:
            notes.append("✓ Trade count in target range")
        else:
            notes.append(f"✗ Trade count {n_events} outside 300-1000")
        
        buy_pct = 100.0 * event_signal_balance.get('BUY', 0) / max(n_events, 1)
        sell_pct = 100.0 * event_signal_balance.get('SELL', 0) / max(n_events, 1)
        
        if buy_pct >= 30 and sell_pct >= 30:
            notes.append(f"✓ Balanced signals (BUY:{buy_pct:.1f}%, SELL:{sell_pct:.1f}%)")
        else:
            notes.append(f"✗ Imbalanced signals (BUY:{buy_pct:.1f}%, SELL:{sell_pct:.1f}%)")
        
        edge_120 = net_edge_by_horizon.get(120, np.nan)
        edge_240 = net_edge_by_horizon.get(240, np.nan)
        
        if not np.isnan(edge_120) and edge_120 > 0:
            notes.append(f"✓ Positive net edge @ H=120 ({edge_120:.4f})")
        else:
            notes.append(f"✗ Non-positive edge @ H=120 ({edge_120:.4f})")
        
        if not np.isnan(edge_240) and edge_240 > 0:
            notes.append(f"✓ Positive net edge @ H=240 ({edge_240:.4f})")
        
        # Elite if all criteria met
        is_elite = (
            300 <= n_events <= 1000 and
            buy_pct >= 30 and sell_pct >= 30 and
            not np.isnan(edge_120) and edge_120 > 0
        )
        
        # Create scorecard
        scorecard = LSTMRunScorecard(
            run_id=run_id,
            timestamp=datetime.utcnow().isoformat(),
            direction_loss_type=direction_loss,
            direction_loss_params=loss_params,
            class_balance_enabled=class_balance_enabled,
            max_direction_weight=max_weight,
            timeline_rows=timeline_rows,
            pred_direction_balance=pred_direction_balance,
            n_events=n_events,
            event_signal_balance=event_signal_balance,
            direction_usefulness=direction_usefulness,
            cost_per_trade_pct=cost_pct,
            net_edge_by_horizon=net_edge_by_horizon,
            net_edge_by_horizon_buy=net_edge_by_horizon_buy,
            net_edge_by_horizon_sell=net_edge_by_horizon_sell,
            pivot_prob_separation=pivot_prob_sep,
            pivot_prob_separation_within_col=sep_within_col,
            pivot_prob_separation_within_threshold=sep_within_thr,
            buy_frac=buy_frac,
            sell_frac=sell_frac,
            trades_per_day=trades_per_day,
            total_trades_in_period=n_events,
            span_days=span_days,
            is_elite=is_elite,
            notes='; '.join(notes)
        )
        
        # Save scorecard
        os.makedirs(output_dir, exist_ok=True)
        
        # JSON
        json_path = os.path.join(output_dir, 'scorecard.json')
        with open(json_path, 'w') as f:
            json.dump(scorecard.to_dict(), f, indent=2)
        self.logger.info(f"Saved scorecard JSON to {json_path}")
        
        # CSV (single row)
        csv_path = os.path.join(output_dir, 'scorecard.csv')
        row_df = pd.DataFrame([scorecard.to_summary_row()])
        row_df.to_csv(csv_path, index=False)
        self.logger.info(f"Saved scorecard CSV to {csv_path}")
        
        # Summary text
        summary_path = os.path.join(output_dir, 'scorecard_summary.txt')
        with open(summary_path, 'w') as f:
            f.write(f"LSTM Run Scorecard: {run_id}\n")
            f.write("=" * 60 + "\n\n")
            f.write(f"Timestamp: {scorecard.timestamp}\n")
            f.write(f"Direction Loss: {scorecard.direction_loss_type} {scorecard.direction_loss_params}\n")
            f.write(f"Class Balance: {'Enabled' if scorecard.class_balance_enabled else 'Disabled'} (max_weight={scorecard.max_direction_weight})\n")
            f.write("\n")
            f.write(f"Timeline Rows: {scorecard.timeline_rows:,}\n")
            f.write(f"Events: {scorecard.n_events:,}\n")
            f.write(f"  BUY: {scorecard.event_signal_balance.get('BUY', 0):,} ({buy_pct:.1f}%)\n")
            f.write(f"  SELL: {scorecard.event_signal_balance.get('SELL', 0):,} ({sell_pct:.1f}%)\n")
            f.write("\n")
            f.write(f"Trade Activity:\n")
            f.write(f"  Trades/Day: {scorecard.trades_per_day:.1f}\n")
            f.write(f"  Span: {scorecard.span_days:.1f} days\n")
            f.write("\n")
            f.write(f"Net Edge (after {scorecard.cost_per_trade_pct}% costs):\n")
            for h in [10, 60, 120, 240]:
                edge = scorecard.net_edge_by_horizon.get(h, np.nan)
                f.write(f"  H={h:3d}: {edge:8.4f}\n")
            f.write("\n")
            f.write(f"Elite: {'YES ⭐' if scorecard.is_elite else 'NO'}\n")
            f.write("\n")
            f.write("Notes:\n")
            for note in notes:
                f.write(f"  {note}\n")
        
        self.logger.info(f"Saved scorecard summary to {summary_path}")
        
        return scorecard

    @staticmethod
    def _compute_pivot_prob_separation(df_pred: pd.DataFrame, config: Dict) -> Tuple[Optional[float], Optional[str], Optional[float]]:
        """Compute pivot-prob separation proxy from predictions (safe best-effort)."""
        try:
            if df_pred is None or df_pred.empty:
                return None, None, None
            if 'lstm_pivot_prob' not in df_pred.columns:
                return None, None, None

            training_cfg = (config or {}).get('training', {})
            pipeline_cfg = (training_cfg.get('pipeline', {}) or {})
            acc_cfg = (pipeline_cfg.get('timeline_sniper_acceptance', {}) or {})

            within_col = str(acc_cfg.get('within_col', 'pivot_within_N_binary') or 'pivot_within_N_binary')
            within_thr = acc_cfg.get('within_threshold', None)
            try:
                within_thr = float(within_thr) if within_thr is not None else None
            except Exception:
                within_thr = None
            thr = float(within_thr) if within_thr is not None else 0.5

            if within_col in df_pred.columns:
                within = pd.to_numeric(df_pred[within_col], errors='coerce')
            elif 'pivot_within_N_binary' in df_pred.columns:
                within_col = 'pivot_within_N_binary'
                within = pd.to_numeric(df_pred['pivot_within_N_binary'], errors='coerce')
            elif 'pivot_within_N' in df_pred.columns:
                within_col = 'pivot_within_N'
                within = pd.to_numeric(df_pred['pivot_within_N'], errors='coerce')
            else:
                return None, within_col, within_thr

            pp = pd.to_numeric(df_pred['lstm_pivot_prob'], errors='coerce')
            mask = pp.notna() & within.notna()
            pp1 = pp[mask & (within > thr)]
            pp0 = pp[mask & (within <= thr)]
            if len(pp1) < 100 or len(pp0) < 100:
                return None, within_col, within_thr

            sep = float(pp1.mean() - pp0.mean())
            return sep, within_col, within_thr
        except Exception:
            return None, None, None


def compare_scorecards(scorecard_dirs: List[str], output_path: str) -> pd.DataFrame:
    """
    Compare multiple run scorecards.
    
    Args:
        scorecard_dirs: List of directories containing scorecard.csv files
        output_path: Path to save comparison CSV
        
    Returns:
        DataFrame with all scorecards
    """
    logger.info(f"Comparing {len(scorecard_dirs)} scorecards...")
    
    all_scorecards = []
    
    for sc_dir in scorecard_dirs:
        csv_path = os.path.join(sc_dir, 'scorecard.csv')
        if os.path.exists(csv_path):
            try:
                df = pd.read_csv(csv_path)

                # Optional: attach unified-policy backtest PF per side if present for this run.
                try:
                    run_dir = os.path.dirname(sc_dir.rstrip('/'))
                    bt_path = os.path.join(run_dir, '6_backtest_results.json')
                    if os.path.exists(bt_path):
                        with open(bt_path, 'r') as f:
                            bt = json.load(f)
                        df['long_pf'] = float(bt.get('long_pf')) if bt.get('long_pf') is not None else np.nan
                        df['short_pf'] = float(bt.get('short_pf')) if bt.get('short_pf') is not None else np.nan
                except Exception:
                    pass

                all_scorecards.append(df)
            except Exception as e:
                logger.warning(f"Failed to load {csv_path}: {e}")
    
    if not all_scorecards:
        logger.warning("No scorecards found")
        return pd.DataFrame()
    
    comparison = pd.concat(all_scorecards, ignore_index=True)

    # Keep compare robust even if some columns are missing.
    for col in ['sell_frac', 'buy_frac', 'pivot_prob_separation', 'net_edge_h120_buy', 'net_edge_h120_sell', 'long_pf', 'short_pf']:
        if col not in comparison.columns:
            comparison[col] = np.nan

    sort_col = 'net_edge_h120'
    if sort_col not in comparison.columns:
        sort_col = 'pivot_prob_separation'
    comparison = comparison.sort_values(sort_col, ascending=False)
    
    comparison.to_csv(output_path, index=False)
    logger.info(f"Saved comparison to {output_path}")
    
    return comparison
