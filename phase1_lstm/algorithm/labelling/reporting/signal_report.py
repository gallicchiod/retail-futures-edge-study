"""Daily Signal Distribution Report

Genera un riepilogo giornaliero della distribuzione di segnali e pivot:
- Conteggi BUY / SELL / HOLD
- Conteggi PEAK / VALLEY (pivots)
- Pivots per giorno + densità
- Imbalance warnings se rapporto BUY:SELL > soglia o se (BUY+SELL)==0

Uso rapido:
    from algorithm.labelling.reporting.signal_report import SignalReport
    report = SignalReport(df).build()
    print(report['table'].head())
"""
from __future__ import annotations
import pandas as pd
from dataclasses import dataclass, field
from typing import Dict, Any, Optional

@dataclass
class SignalReportResult:
    table: pd.DataFrame
    summary: Dict[str, Any]
    warnings: list[str] = field(default_factory=list)

class SignalReport:
    def __init__(self, df: pd.DataFrame, buy_sell_imbalance_ratio: float = 3.0, min_signals_per_day: int = 1):
        if df.index.inferred_type not in ('datetime64', 'datetime64tz'):
            raise ValueError("DataFrame index must be datetime for SignalReport")
        self.df = df
        self.buy_sell_imbalance_ratio = buy_sell_imbalance_ratio
        self.min_signals_per_day = min_signals_per_day

    def build(self) -> SignalReportResult:
        d = self.df
        if 'label' not in d.columns:
            raise ValueError('Missing label column')
        if 'peak_type' not in d.columns:
            raise ValueError('Missing peak_type column')

        day = d.index.normalize()
        buy = (d['label'] == 'BUY').groupby(day).sum()
        sell = (d['label'] == 'SELL').groupby(day).sum()
        hold = (d['label'] == 'HOLD').groupby(day).sum()
        peaks = (d['peak_type'] == 'PEAK').groupby(day).sum()
        valleys = (d['peak_type'] == 'VALLEY').groupby(day).sum()
        total = buy.add(sell, fill_value=0).add(hold, fill_value=0)
        pivots = peaks.add(valleys, fill_value=0)

        table = pd.DataFrame({
            'buy': buy,
            'sell': sell,
            'hold': hold,
            'peaks': peaks,
            'valleys': valleys,
            'pivots': pivots,
            'signals': buy + sell,
            'pivot_density': pivots,  # alias
        }).fillna(0).astype(int)

        warnings: list[str] = []
        # Imbalance e giornate senza segnali
        for idx, row in table.iterrows():
            if row['signals'] == 0:
                warnings.append(f"No BUY/SELL signals on {idx.date()}")
            elif row['sell'] > 0 and row['buy'] / max(1, row['sell']) > self.buy_sell_imbalance_ratio:
                warnings.append(f"BUY:SELL imbalance {row['buy']}:{row['sell']} on {idx.date()}")
            elif row['buy'] > 0 and row['sell'] / max(1, row['buy']) > self.buy_sell_imbalance_ratio:
                warnings.append(f"SELL:BUY imbalance {row['sell']}:{row['buy']} on {idx.date()}")

        summary = {
            'days': int(table.shape[0]),
            'total_buy': int(table['buy'].sum()),
            'total_sell': int(table['sell'].sum()),
            'total_hold': int(table['hold'].sum()),
            'total_pivots': int(table['pivots'].sum()),
            'median_pivots_per_day': float(table['pivots'].median()) if table.shape[0] else 0.0,
            'zero_signal_days': int((table['signals'] == 0).sum()),
            'zero_signal_days_pct': float(((table['signals'] == 0).mean()) if table.shape[0] else 0.0),
        }

        return SignalReportResult(table=table, summary=summary, warnings=warnings)

__all__ = ['SignalReport', 'SignalReportResult']
