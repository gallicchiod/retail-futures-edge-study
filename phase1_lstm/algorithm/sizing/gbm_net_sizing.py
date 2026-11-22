"""
gbm_net_sizing.py — GBM NET-based position sizing (deterministic, causal).
=========================================================================
Captures the +16-23% net margin above the frozen +47.17 LSTM by allocating
MORE position size to signals the net-GBM predicts will be more profitable,
LESS to the weak ones — same average capital, higher total net.

Method (validated in docs/GBM_SIZING_SYSTEM.md):
  • net-GBM = GradientBoosting predicting per-signal net (pnl_pct) from CAUSAL
    features (all LSTM I/O + policy + regime; forward-pivot excluded = no leakage).
  • Trained CUMULATIVELY & CAUSALLY: for month M, fit only on trades BEFORE M
    (walk-forward, no look-ahead). Deterministic (fixed seed).
  • Size = quintile of predicted-net -> bounded multiplier (default med 0.5..1.5x,
    mean 1x = same average capital). Simple, interpretable, overfitting-resistant.

SHAP top net drivers: volatility structure (bb_width, compression/expansion ratio,
daily_range, atr_pct) + momentum (price_change). No leakage detected.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, Sequence
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor

SEED = 42

# Sizing schemes: quintile (0..4) -> position multiplier. Mean ~1x = same avg capital.
SCHEMES = {
    "mild": lambda q: 0.70 + 0.15 * q,   # 0.70..1.30  (+~10% net)
    "med":  lambda q: 0.50 + 0.25 * q,   # 0.50..1.50  (+~16% net)  ← default
    "aggr": lambda q: 0.30 + 0.35 * q,   # 0.30..1.70  (+~23% net, more concentration risk)
}

# SSOT feature list (2026-07-15, docs/SIZING_STUDY_VERDICT.md): le 81 feature NATIVE
# del frame OOS di pipeline (oos/gold_data_oos_upto_now.csv). Nessuna feature derivata
# a mano: identiche in replay e live per costruzione. Validate: 11 mesi +17.01
# (11/11 positivi, LOMO +11.4), holdout Jul26 +0.73 (CI90 day-block > 0).
NATIVE_FEATURES: list[str] = [
    'volume', 'rsi', 'macd', 'macd_signal', 'macd_histogram', 'bb_width', 'atr',
    'volatility', 'stoch_k', 'stoch_d', 'adx', 'cci', 'williams_r', 'roc', 'momentum',
    'obv', 'bb_percent', 'price_change', 'price_change_pct', 'log_return', 'daily_range',
    'daily_range_pct', 'atr_pct', 'plus_di', 'minus_di', 'range_ratio', 'volatility_shift',
    'ma_200', 'rsi_ma', 'rsi14', 'price_norm', 'macd_hist', 'volume_ma', 'volatility_regime',
    'ma_5_dist_pct', 'ma_10_dist_pct', 'ma_20_dist_pct', 'ma_50_dist_pct', 'ma_200_dist_pct',
    'bb_width_pct', 'macd_norm', 'macd_signal_norm', 'macd_hist_norm', 'macd_hist_atr',
    'momentum_atr', 'price_change_atr', 'vwap_dist_pct', 'high_dist_pct', 'low_dist_pct',
    'atr_percentile_52w', 'volume_rel_log', 'lstm_pivot_prob', 'lstm_score',
    'lstm_confidence_weight', 'lstm_buy_prob', 'lstm_sell_prob', 'lstm_dir_prob_0',
    'lstm_dir_prob_1', 'lstm_dir_prob_2', 'lstm_direction_pred', 'pivot_quality_tier_pred',
    'signal', 'signal_score', 'lstm_direction_pred_effective', 'lstm_event_score',
    'lstm_direction', 'prev_signal', 'bars_since_prev_signal', 'minutes_since_prev_signal',
    'price_delta_from_prev_signal', 'prev_signal_strength', 'normalized_move_from_prev_signal',
    'buy_signal', 'sell_signal', 'meta_prob_buy', 'meta_prob_sell', 'meta_prob_hold',
    'direction_buy', 'direction_sell', 'lstm_timing_offset_pred', 'lstm_timing_offset',
]


@dataclass
class NetSizingModel:
    """A fitted net-GBM + the feature list it consumes."""
    model: GradientBoostingRegressor
    features: list[str]
    medians: pd.Series

    def predict_net(self, X: pd.DataFrame) -> np.ndarray:
        Xf = X.reindex(columns=self.features).astype(float).fillna(self.medians).fillna(0.0)
        return self.model.predict(Xf)


def fit_net_gbm(trades: pd.DataFrame, features: Sequence[str],
                target: str = "pnl") -> NetSizingModel:
    """Fit the net-GBM on a set of PAST trades (causal — caller guarantees no look-ahead)."""
    feats = [f for f in features if f in trades.columns]
    X = trades[feats].astype(float)
    med = X.median()
    Xf = X.fillna(med).fillna(0.0)  # all-NaN columns -> 0
    m = GradientBoostingRegressor(
        n_estimators=200, max_depth=3, learning_rate=0.05, random_state=SEED
    ).fit(Xf, trades[target].astype(float).values)
    return NetSizingModel(model=m, features=feats, medians=med)


def selfcal_multipliers(preds: Sequence[float], scheme: str = "med",
                        warmup: int = 25, quant: Optional[float] = 0.5) -> np.ndarray:
    """S1d — mapping AUTO-CALIBRANTE (docs/SIZING_STUDY_VERDICT.md, 2026-07-15).

    Per il trade i del mese corrente: confini quintile = quantili [.2,.4,.6,.8]
    dei pred dei trade PRECEDENTI dello stesso mese (stessa generazione di modello).
    I primi `warmup` trade restano a 1.0x. Causale puro, replicabile live (i pred
    passati sono nel ledger), immune allo shift di distribuzione tra generazioni
    di modello — i confini FISSI (train in-sample o OOS storici) degenerano sul
    mese nuovo (Jul26: 104-151/154 trade nel bucket top).

    quant: passo di quantizzazione del moltiplicatore (0.5 = contratti interi su
    base 2 MGC: 1/2/3). None = continuo.
    """
    pr = np.asarray(preds, dtype=float)
    w = np.ones(len(pr))
    for i in range(warmup, len(pr)):
        b = np.quantile(pr[:i], [.2, .4, .6, .8])
        w[i] = SCHEMES[scheme](float(np.searchsorted(b, pr[i])))
    if quant:
        w = np.round(w / quant) * quant
    return w


def size_from_predicted_net(pred_net: np.ndarray, scheme: str = "med",
                            per_group: Optional[np.ndarray] = None) -> np.ndarray:
    """Map predicted net -> bounded position multiplier via quintiles.

    DEPRECATO per uso live (2026-07-15): con per_group=mese i confini usano i pred
    dell'INTERO mese = hindsight intra-mese, non replicabile live. Tenuto solo per
    analisi retrospettive. Usare `selfcal_multipliers` (S1d) per live/replay.

    per_group: optional group id (e.g. month) to quintile WITHIN each group
    (avoids cross-period leakage in the quintile boundaries). If None, global."""
    pred = pd.Series(pred_net)
    if per_group is None:
        q = pd.qcut(pred, 5, labels=False, duplicates="drop")
    else:
        q = (pd.DataFrame({"p": pred, "g": per_group})
             .groupby("g")["p"]
             .transform(lambda s: pd.qcut(s, 5, labels=False, duplicates="drop")))
    q = q.fillna(2).astype(float).values  # degenerate group -> neutral (q=2 -> 1x)
    return SCHEMES[scheme](q)


def walk_forward_sizes(trades: pd.DataFrame, features: Sequence[str],
                       month_col: str = "mo", scheme: str = "med",
                       min_train: int = 60) -> pd.Series:
    """CAUSAL walk-forward sizing: for each month, fit on all prior months, predict,
    map to size. Returns a size multiplier per trade (NaN where untrainable)."""
    sizes = pd.Series(np.nan, index=trades.index)
    months = sorted(trades[month_col].unique())
    for i, m in enumerate(months):
        past = trades[trades[month_col] < m]
        cur = trades[trades[month_col] == m]
        if len(past) < min_train or len(cur) == 0:
            continue
        model = fit_net_gbm(past, features)
        pred = model.predict_net(cur)
        sizes.loc[cur.index] = size_from_predicted_net(pred, scheme=scheme)
    return sizes


def evaluate(trades: pd.DataFrame, sizes: pd.Series, pnl_col: str = "pnl") -> dict:
    """Net (same avg capital), Sharpe*, maxDD for a sizing vs equal-weight."""
    m = sizes.notna()
    p = trades.loc[m, pnl_col].astype(float).values
    def stats(w):
        w = np.asarray(w, float); w = w / w.mean()
        c = w * p
        eq = np.cumsum(c)
        return dict(net=float(c.sum()),
                    sharpe=float(c.mean() / (c.std() + 1e-9)),
                    maxdd=float((np.maximum.accumulate(eq) - eq).max()))
    base = stats(np.ones(m.sum()))
    sized = stats(sizes.loc[m].values)
    return {"equal": base, "sized": sized,
            "net_gain_pct": 100 * (sized["net"] - base["net"]) / abs(base["net"])}
