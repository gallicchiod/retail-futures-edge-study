"""
Backtest Manager PRO - Walk-forward causale su segnali LSTM/GBM/Final.

Questo modulo è la sede definitiva del motore di backtest usato da Predictions
e dai wrapper GBM/GBM Final. Sostituisce algorithm.backtest.backtest_manager.

Funzioni principali:
- enrich_backtest_columns(df): colonne rapide 1-bar avanti (trend correctness, pnl atteso).
- simulate_walkforward(df, params): simulazione trade-by-trade con entry/exit, TP/SL, time stop, equity M2M.
- run_backtest(df, params): wrapper che esegue simulate_walkforward e produce output pronto per API/UI.
- update_incremental(df_old, df_new): aggiornamento derivati per nuove righe.

Nota: usa segnali presenti nel dataframe (default: gbm_signal). Niente rete esterna.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, Dict, Any, List
import pandas as pd
import numpy as np


def _normalize_signal_series(sig: pd.Series) -> pd.Series:
    """Normalize signal values to 'BUY'/'SELL'/'HOLD'.

    Supports common numeric encodings:
    - {0,1,2}: 0=HOLD/FLAT, 1=SELL, 2=BUY (project convention)
    - {-1,0,1}: -1=SELL, 0=HOLD, 1=BUY
    - {0,1}: 0=HOLD, 1=BUY
    """
    if sig is None:
        return pd.Series(dtype='object')

    s_num = pd.to_numeric(sig, errors='coerce')
    if s_num.notna().sum() > 0:
        uniq = set(int(x) for x in s_num.dropna().unique().tolist())
        if uniq.issubset({0, 1, 2}):
            mapped = s_num.map({0: 'HOLD', 1: 'SELL', 2: 'BUY'})
            return mapped.astype('object')
        if uniq.issubset({-1, 0, 1}):
            mapped = s_num.map({-1: 'SELL', 0: 'HOLD', 1: 'BUY'})
            return mapped.astype('object')
        if uniq.issubset({0, 1}):
            mapped = s_num.map({0: 'HOLD', 1: 'BUY'})
            return mapped.astype('object')

    return sig.astype(str).str.strip().str.upper().replace({'': 'HOLD'})


@dataclass
class BacktestParams:
    commission_pct: float = 0.0005  # 5 basis points (0.05%) - più realistico
    slippage_pct: float = 0.0003    # 3 basis points (0.03%) - più realistico per oro
    hourly_cost: bool = False       # use per-UTC-hour MGC cost (IS↔OOS parity)
    allow_short: bool = True
    position_size: float = 1.0  # numero di unità asset
    enter_on: str = "next_open"   # "next_open" | "next_close" | "current_close"
    exit_on: str = "next_close"    # "next_open" | "next_close" | "current_close"
    exit_policy: str = "opposite_or_tp_sl"  # "opposite_only" | "opposite_or_tp_sl" | "tp_sl_only"
    stop_loss_pct: Optional[float] = None    # es. 0.01 = 1%
    take_profit_pct: Optional[float] = None  # es. 0.02 = 2%
    time_stop_bars: Optional[int] = None     # chiudi dopo N barre
    # STEP3 policy: cooldown + confirmation (FIX-003: defaults production-grade)
    cooldown_bars: int = 2                   # dopo una chiusura, ignora entry per N barre
    loss_cluster_cooldown_enabled: bool = False
    loss_cluster_trigger_consecutive_losses: int = 0
    loss_cluster_extra_cooldown_bars: int = 0
    loss_cluster_side_specific: bool = True
    entry_confirm_bars: int = 2              # richiede N segnali consecutivi per entrare
    exit_confirm_bars: int = 1               # richiede N segnali opposti consecutivi per uscire
    intrabar_priority: str = "stop_first"    # "stop_first" | "take_first"
    mark_to_market: bool = True              # equity M2M per barra
    force_close_last: bool = True            # forza chiusura posizione all’ultima barra
    # Default = 'signal' (pre-GBM unified policy). Era 'gbm_signal' (direction-GBM,
    # rimossa 2026-07-05); tutti i caller passano comunque col_signal esplicito.
    col_signal: str = "signal"
    col_close: str = "close"
    col_open: Optional[str] = "open"
    col_high: Optional[str] = "high"
    col_low: Optional[str] = "low"
    # Regole market-safe
    skip_synthetic_bars: bool = True
    post_reopen_mask_bars: int = 3  # salta le prime N barre dopo session_boundary

    # Execution realism guards
    # When enter_on/exit_on are next_* we must not use future prices at the signal bar.
    # This engine implements pending orders to execute on the future bar.
    forbid_same_bar_reentry: bool = True


def _exec_price(df: pd.DataFrame, i: int, when: str, col_open: Optional[str], col_close: str) -> Optional[float]:
    if when == "next_open":
        j = i + 1
        if j < len(df) and col_open and col_open in df.columns and pd.notnull(df.iloc[j][col_open]):
            return float(df.iloc[j][col_open])
        elif j < len(df) and pd.notnull(df.iloc[j][col_close]):
            return float(df.iloc[j][col_close])
        return None
    elif when == "next_close":
        j = i + 1
        if j < len(df) and pd.notnull(df.iloc[j][col_close]):
            return float(df.iloc[j][col_close])
        return None
    else:
        # current close
        return float(df.iloc[i][col_close]) if pd.notnull(df.iloc[i][col_close]) else None


def _compute_tradable_mask(df: pd.DataFrame, skip_synth: bool, post_mask_bars: int) -> np.ndarray:
    """Ritorna maschera booleana di barre tradabili: False su synthetic e sulle prime N barre dopo session boundary."""
    n = len(df)
    if n == 0:
        return np.array([], dtype=bool)
    synth = df['synthetic'].values.astype(int) if 'synthetic' in df.columns else np.zeros(n, dtype=int)
    boundary = df['session_boundary'].values.astype(int) if 'session_boundary' in df.columns else np.zeros(n, dtype=int)
    last_boundary_idx = -10_000_000
    tradable = np.ones(n, dtype=bool)
    for i in range(n):
        if boundary[i] == 1:
            last_boundary_idx = i
        post_reopen = (i - last_boundary_idx) <= max(0, int(post_mask_bars))
        t = True
        if skip_synth and synth[i] == 1:
            t = False
        if post_reopen:
            t = False
        tradable[i] = t
    return tradable


def _next_tradable_index(tradable: np.ndarray, start_idx: int) -> Optional[int]:
    j = start_idx
    n = len(tradable)
    while j < n and not tradable[j]:
        j += 1
    return j if j < n else None


def _exec_price_tradable(df: pd.DataFrame, i: int, when: str, col_open: Optional[str], col_close: str, tradable: np.ndarray) -> Optional[float]:
    """Versione exec che salta barre non tradabili per determinare il prezzo di esecuzione."""
    if when == 'current_close':
        # usa solo se corrente tradabile
        if 0 <= i < len(df) and tradable[i] and pd.notnull(df.iloc[i][col_close]):
            return float(df.iloc[i][col_close])
        return None
    elif when in ('next_open', 'next_close'):
        # trova prossima barra tradabile
        j = _next_tradable_index(tradable, i + 1)
        if j is None:
            return None
        if when == 'next_open' and col_open and col_open in df.columns and pd.notnull(df.iloc[j][col_open]):
            return float(df.iloc[j][col_open])
        if pd.notnull(df.iloc[j][col_close]):
            return float(df.iloc[j][col_close])
        return None
    else:
        return None


def _exec_price_tradable_fast(
    i: int,
    when: str,
    *,
    open_vals: Optional[np.ndarray],
    close_vals: np.ndarray,
    tradable: np.ndarray,
) -> Optional[float]:
    """Fast exec-price lookup using pre-extracted numpy arrays.

    This avoids slow per-bar pandas indexing (`df.iloc[...]`) in tight loops.
    """
    n = int(close_vals.shape[0])
    if n == 0:
        return None

    if when == 'current_close':
        if 0 <= i < n and bool(tradable[i]):
            cv = close_vals[i]
            return float(cv) if not np.isnan(cv) else None
        return None

    if when in ('next_open', 'next_close'):
        j = _next_tradable_index(tradable, i + 1)
        if j is None:
            return None

        if when == 'next_open' and open_vals is not None:
            ov = open_vals[j]
            if not np.isnan(ov):
                return float(ov)

        cv = close_vals[j]
        return float(cv) if not np.isnan(cv) else None

    return None


def enrich_backtest_columns(df_in: pd.DataFrame, params: Optional[BacktestParams] = None) -> pd.DataFrame:
    """Aggiunge colonne derivate utili per analisi rapida dei segnali.
    Colonne create:
    - predicted_direction (UP/DOWN/HOLD)
    - next_close, next_open
    - trend_correct_close (bool), trend_correct_open (bool)
    - pnl_next_close_long/short, pnl_next_open_long/short (percentuali)
    - final_expected_pnl (pnl coerente con segnale BUY/SELL su exit_on)
    """
    params = params or BacktestParams()
    df = df_in.copy()
    if df.empty:
        return df

    # Predicted direction
    sig_col = params.col_signal
    if sig_col not in df.columns:
        # fallback: se non c'è, deriviamo HOLD e non rompiamo
        df[sig_col] = 'HOLD'
    sig_norm = _normalize_signal_series(df[sig_col])
    df['predicted_direction'] = sig_norm.map(lambda s: 'UP' if s == 'BUY' else ('DOWN' if s == 'SELL' else 'HOLD'))

    # Next prices
    df['next_close'] = df[params.col_close].shift(-1)
    df['next_open'] = df[params.col_open].shift(-1) if params.col_open and params.col_open in df.columns else df['next_close']

    # PNL semplici verso la prossima barra
    close = df[params.col_close]
    nclose = df['next_close']
    nopen = df['next_open']
    with np.errstate(divide='ignore', invalid='ignore'):
        df['pnl_next_close_long'] = (nclose / close - 1.0)
        df['pnl_next_close_short'] = (close / nclose - 1.0)
        df['pnl_next_open_long'] = (nopen / close - 1.0)
        df['pnl_next_open_short'] = (close / nopen - 1.0)

    # Trend correctness
    delta = nclose - close
    hold_mask = (df['predicted_direction'] == 'HOLD')
    tc_close = (((df['predicted_direction'] == 'UP') & (delta > 0)) | ((df['predicted_direction'] == 'DOWN') & (delta < 0))).astype(float)
    tc_close = tc_close.astype('float64')
    df['trend_correct_close'] = tc_close
    df.loc[hold_mask, 'trend_correct_close'] = np.nan

    delta_o = nopen - close
    tc_open = (((df['predicted_direction'] == 'UP') & (delta_o > 0)) | ((df['predicted_direction'] == 'DOWN') & (delta_o < 0))).astype(float)
    tc_open = tc_open.astype('float64')
    df['trend_correct_open'] = tc_open
    df.loc[hold_mask, 'trend_correct_open'] = np.nan

    # Expected pnl
    exit_on = params.exit_on
    if exit_on == 'next_open':
        pnl_long = df['pnl_next_open_long']
        pnl_short = df['pnl_next_open_short']
    else:
        pnl_long = df['pnl_next_close_long']
        pnl_short = df['pnl_next_close_short']

    df['final_expected_pnl'] = 0.0
    df.loc[df['predicted_direction'] == 'UP', 'final_expected_pnl'] = pnl_long
    df.loc[df['predicted_direction'] == 'DOWN', 'final_expected_pnl'] = pnl_short

    # Costi base
    costs = params.commission_pct + params.slippage_pct
    df['final_expected_pnl_net'] = df['final_expected_pnl'] - costs

    return df


def simulate_walkforward(df_in: pd.DataFrame, params: Optional[BacktestParams] = None, *, progress_cb: Optional[callable] = None) -> Dict[str, Any]:
    """Simulazione PRO: esegue una strategia che entra su BUY/SELL e chiude su segnale opposto
    o su TP/SL/time stop. Equity mark-to-market opzionale.

    Output:
    - per_bar: DataFrame con colonne aggiunte (position, entry_price, signal_exec_px, unrealized_pnl, realized_pnl_cum)
    - trades: DataFrame con log dei trade (entry/exit, ritorni, durata)
    - equity: DataFrame (time, equity) cumulata
    - summary: metriche sintetiche
    """
    params = params or BacktestParams()
    # sanitize STEP3 policy params
    try:
        params.cooldown_bars = int(max(0, params.cooldown_bars or 0))
    except Exception:
        params.cooldown_bars = 0
    try:
        params.entry_confirm_bars = int(max(1, params.entry_confirm_bars or 1))
    except Exception:
        params.entry_confirm_bars = 1
    try:
        params.exit_confirm_bars = int(max(1, params.exit_confirm_bars or 1))
    except Exception:
        params.exit_confirm_bars = 1
    if df_in is None or df_in.empty:
        empty = pd.DataFrame({'time': [], 'equity': []})
        return {'per_bar': df_in.copy(), 'trades': pd.DataFrame(), 'equity': empty, 'summary': {}}

    df = df_in.copy()
    cols_required = [params.col_close]
    for c in [params.col_open, params.col_high, params.col_low]:
        if c: cols_required.append(c)
    for c in cols_required:
        if c and c not in df.columns:
            raise ValueError(f"Colonna richiesta assente: {c}")

    sig_col = params.col_signal
    if sig_col not in df.columns:
        df[sig_col] = 'HOLD'
    sig_norm = _normalize_signal_series(df[sig_col]).values

    # Pre-extract frequently used series to avoid per-row pandas overhead in the loop.
    close_vals = pd.to_numeric(df[params.col_close], errors='coerce').to_numpy(dtype=float, copy=False)
    has_open = bool(params.col_open) and params.col_open in df.columns
    open_vals = pd.to_numeric(df[params.col_open], errors='coerce').to_numpy(dtype=float, copy=False) if has_open else None
    has_high = bool(params.col_high) and params.col_high in df.columns
    has_low = bool(params.col_low) and params.col_low in df.columns
    high_vals = pd.to_numeric(df[params.col_high], errors='coerce').to_numpy(dtype=float, copy=False) if has_high else None
    low_vals = pd.to_numeric(df[params.col_low], errors='coerce').to_numpy(dtype=float, copy=False) if has_low else None

    if df.index.name:
        ts_vals = df.index.to_numpy(copy=False)
    elif 'timestamp' in df.columns:
        # Be careful: tz-aware datetime columns can trigger very slow object conversion.
        # For backtest logic we only need a stable label; use fast datetime64[ns] when possible.
        ts_col = df['timestamp']
        try:
            # tz-aware
            if hasattr(ts_col.dtype, 'tz') and ts_col.dtype.tz is not None:
                ts_vals = ts_col.dt.tz_convert(None).to_numpy(dtype='datetime64[ns]', copy=False)
            else:
                ts_vals = pd.to_datetime(ts_col, errors='coerce').to_numpy(dtype='datetime64[ns]', copy=False)
        except Exception:
            ts_vals = np.arange(len(df), dtype=np.int64)
    else:
        ts_vals = np.arange(len(df), dtype=np.int64)

    # Stato simulazione
    position = 0  # 1=long, -1=short, 0=flat
    entry_price = None
    entry_time = None
    entry_idx = None
    bars_held = 0
    cooldown_left = 0
    entry_buy_streak = 0
    entry_sell_streak = 0
    exit_buy_streak = 0
    exit_sell_streak = 0
    equity = 1.0
    realized_pnl_cum = 0.0
    # Equity curve: store as arrays to avoid slow list-of-dicts + pandas inference.
    eq_equity_arr = np.empty(len(df), dtype=np.float64)
    trades: List[Dict[str, Any]] = []

    # Colonne per-bar (fast path): preallocate arrays, assign once at end.
    position_arr = np.zeros(len(df), dtype=np.int8)
    entry_price_arr = np.full(len(df), np.nan, dtype=np.float64)
    signal_exec_px_arr = np.full(len(df), np.nan, dtype=np.float64)
    unrealized_pnl_arr = np.zeros(len(df), dtype=np.float64)
    realized_pnl_cum_arr = np.zeros(len(df), dtype=np.float64)

    # Helpers
    tradable_mask = _compute_tradable_mask(df, params.skip_synthetic_bars, params.post_reopen_mask_bars)
    def get_exec(i: int, when: str) -> Optional[float]:
        return _exec_price_tradable_fast(i, when, open_vals=open_vals, close_vals=close_vals, tradable=tradable_mask)

    def costs_factor() -> float:
        # Applica costi su entry e exit (semplificazione): (1 - cost) su ciascun lato
        cost = params.commission_pct + params.slippage_pct
        return max(0.0, 1.0 - cost)

    cfac = costs_factor()

    # Hourly cost model (IS↔OOS parity): when enabled, the round-trip cost depends on
    # the UTC hour of entry (tight spread in the liquid US/EU overlap, wide overnight),
    # using the SAME cost_for_hour curve as the OOS canonical_replay. This keeps the IS
    # sweep honest — it optimises against the real per-hour cost the OOS will pay.
    _hourly_cost_is = bool(getattr(params, 'hourly_cost', False))
    _cfh_is = None
    if _hourly_cost_is:
        try:
            from algorithm.policy.unified_edge_policy import cost_for_hour as _cfh_is
        except Exception:
            _hourly_cost_is = False

    def _cfac_for_entry(entry_ts) -> float:
        if not _hourly_cost_is or _cfh_is is None or entry_ts is None:
            return cfac
        try:
            import pandas as _pd
            h = _pd.Timestamp(entry_ts).hour
            c = float(_cfh_is(h)) / 100.0
            # split round-trip across entry+exit so (cfac*cfac) reproduces it
            return max(0.0, 1.0 - c / 2.0)
        except Exception:
            return cfac

    n = len(df)
    # Track TP/SL pending from previous bar (forward-only logic)
    pending_tp_sl_check = None  # {'bar_idx': j, 'tp': X, 'sl': Y, 'position': 1/-1}

    # Pending entry/exit to avoid using future prices immediately when using next_open/next_close.
    pending_entry = None  # {'bar_idx': j, 'side': 1/-1}
    pending_exit = None   # {'bar_idx': j, 'reason': str}
    
    for i in range(n):
        cv = close_vals[i]
        close_i = float(cv) if not np.isnan(cv) else None
        ts = ts_vals[i]
        s = sig_norm[i] if i < len(sig_norm) else 'HOLD'
        sig = 'BUY' if s == 'BUY' else ('SELL' if s == 'SELL' else 'HOLD')

        # Cooldown: when flat, ignore entries for N bars after a close
        if position == 0 and cooldown_left > 0:
            cooldown_left -= 1
            entry_buy_streak = 0
            entry_sell_streak = 0

        # Aggiorna unrealized PnL (mark-to-market) prima di nuove azioni
        if params.mark_to_market and position != 0 and close_i is not None and entry_price is not None:
            ret = (close_i / entry_price - 1.0) if position == 1 else (entry_price / close_i - 1.0)
            unrealized_pnl_arr[i] = float(ret)
        else:
            unrealized_pnl_arr[i] = 0.0

        exit_reason = None
        exit_px = None

        closed_this_bar = False

        # Execute pending entry at the scheduled bar (realistic next_* execution)
        if pending_entry is not None and position == 0 and pending_entry.get('bar_idx') == i:
            side = int(pending_entry.get('side', 0) or 0)
            if side in (1, -1):
                # Execute at bar i using the requested enter_on price convention.
                # For pending entries we always execute on the scheduled bar index.
                if params.enter_on == 'next_open' and open_vals is not None:
                    epx = open_vals[i]
                    if np.isnan(epx):
                        epx = close_vals[i]
                else:
                    epx = close_vals[i]
                if epx is not None and not np.isnan(epx):
                    position = 1 if side == 1 else -1
                    entry_price = float(epx)
                    entry_time = ts
                    entry_idx = int(i)
                    bars_held = 0
                    exit_buy_streak = 0
                    exit_sell_streak = 0
                    # reset entry streaks after entry
                    entry_buy_streak = 0
                    entry_sell_streak = 0
                    signal_exec_px_arr[i] = float(entry_price)
            pending_entry = None

        # Execute pending exit at the scheduled bar (realistic next_* execution)
        if pending_exit is not None and position != 0 and pending_exit.get('bar_idx') == i:
            reason = str(pending_exit.get('reason') or 'EXIT')
            # Execute at bar i using the requested exit_on price convention.
            if params.exit_on == 'next_open' and open_vals is not None:
                xpx = open_vals[i]
                if np.isnan(xpx):
                    xpx = close_vals[i]
            else:
                xpx = close_vals[i]
            if xpx is not None and not np.isnan(xpx) and entry_price is not None:
                exit_px = float(xpx)
                exit_reason = reason
            pending_exit = None

        # ✅ FORWARD-ONLY TP/SL: Check if THIS bar triggers TP/SL set on PREVIOUS bar
        if position != 0 and pending_tp_sl_check and pending_tp_sl_check['bar_idx'] == i:
            check = pending_tp_sl_check
            # Now we have actual OHLC for THIS bar - check if TP/SL triggered
            if has_high and has_low:
                bar_high = high_vals[i]
                bar_low = low_vals[i]
            else:
                bar_open = (open_vals[i] if has_open else close_i)
                if close_i is not None and bar_open is not None and not np.isnan(bar_open):
                    bar_high = max(float(bar_open), float(close_i))
                    bar_low = min(float(bar_open), float(close_i))
                else:
                    bar_high = close_i
                    bar_low = close_i
            
            if bar_high is not None and bar_low is not None and (not np.isnan(bar_high)) and (not np.isnan(bar_low)):
                tp = check['tp']
                sl = check['sl']
                hit_tp = tp is not None and ((bar_high >= tp) if position == 1 else (bar_low <= tp))
                hit_sl = sl is not None and ((bar_low <= sl) if position == 1 else (bar_high >= sl))
                
                if hit_tp or hit_sl:
                    if hit_tp and hit_sl:
                        # Both triggered: use priority policy
                        if params.intrabar_priority == 'take_first':
                            exit_px = tp
                            exit_reason = 'TP'
                        else:
                            exit_px = sl
                            exit_reason = 'SL'
                    elif hit_tp:
                        exit_px = tp
                        exit_reason = 'TP'
                    elif hit_sl:
                        exit_px = sl
                        exit_reason = 'SL'
            
            # Clear pending check after processing
            pending_tp_sl_check = None

        # Set TP/SL for NEXT bar (if still in position after any exits above)
        if position != 0 and exit_reason is None and (params.stop_loss_pct or params.take_profit_pct):
            # Find next tradable bar index
            j = _next_tradable_index(tradable_mask, i + 1)
            if j is not None and entry_price is not None:
                tp = None
                sl = None
                if params.take_profit_pct:
                    tp = entry_price * (1.0 + params.take_profit_pct) if position == 1 else entry_price * (1.0 - params.take_profit_pct)
                if params.stop_loss_pct:
                    sl = entry_price * (1.0 - params.stop_loss_pct) if position == 1 else entry_price * (1.0 + params.stop_loss_pct)
                # Schedule check for bar j (will be processed when i==j)
                pending_tp_sl_check = {'bar_idx': j, 'tp': tp, 'sl': sl, 'position': position}

        # Time stop
        if position != 0 and exit_reason is None and pending_exit is None and params.time_stop_bars and bars_held >= params.time_stop_bars:
            if params.exit_on in ('next_open', 'next_close'):
                j = _next_tradable_index(tradable_mask, i + 1)
                if j is not None:
                    pending_exit = {'bar_idx': j, 'reason': 'TIME'}
            else:
                exit_px = get_exec(i, params.exit_on)
                if exit_px is not None:
                    exit_reason = 'TIME'

        # Opposite signal exit (with confirmation)
        if position != 0 and exit_reason is None and pending_exit is None and params.exit_policy in ('opposite_only', 'opposite_or_tp_sl'):
            if position == 1:
                if sig == 'SELL':
                    exit_sell_streak += 1
                else:
                    exit_sell_streak = 0
                if exit_sell_streak >= params.exit_confirm_bars:
                    if params.exit_on in ('next_open', 'next_close'):
                        j = _next_tradable_index(tradable_mask, i + 1)
                        if j is not None:
                            pending_exit = {'bar_idx': j, 'reason': 'OPPOSITE'}
                    else:
                        exit_px = get_exec(i, params.exit_on)
                        if exit_px is not None:
                            exit_reason = 'OPPOSITE'
            else:  # position == -1
                if sig == 'BUY':
                    exit_buy_streak += 1
                else:
                    exit_buy_streak = 0
                if exit_buy_streak >= params.exit_confirm_bars:
                    if params.exit_on in ('next_open', 'next_close'):
                        j = _next_tradable_index(tradable_mask, i + 1)
                        if j is not None:
                            pending_exit = {'bar_idx': j, 'reason': 'OPPOSITE'}
                    else:
                        exit_px = get_exec(i, params.exit_on)
                        if exit_px is not None:
                            exit_reason = 'OPPOSITE'

        # Esegui exit se definita
        if position != 0 and exit_px is not None:
            gross = (exit_px / entry_price - 1.0) if position == 1 else (entry_price / exit_px - 1.0)
            _cf = _cfac_for_entry(entry_time)  # per-hour cost when enabled, else flat
            net = (gross + 1.0) * _cf * _cf - 1.0  # costi su entry e exit
            realized_pnl_cum += net
            equity *= (1.0 + net)
            trades.append({
                'entry_i': int(entry_idx) if entry_idx is not None else None,
                'exit_i': int(i),
                'entry_time': entry_time,
                'exit_time': ts,
                'side': 'LONG' if position == 1 else 'SHORT',
                'entry_price': entry_price,
                'exit_price': exit_px,
                'ret_gross': gross,
                'ret_net': net,
                'bars_held': bars_held,
                'exit_reason': exit_reason
            })
            # Reset stato
            position = 0
            entry_price = None
            entry_time = None
            entry_idx = None
            bars_held = 0
            cooldown_left = params.cooldown_bars
            entry_buy_streak = 0
            entry_sell_streak = 0
            exit_buy_streak = 0
            exit_sell_streak = 0
            signal_exec_px_arr[i] = float(exit_px)

            # When we exit, cancel any pending exit (defensive) and prevent same-bar reentry.
            pending_exit = None
            closed_this_bar = True

        # Entry confirmation (streak on tradable bars only)
        enter_sig = None
        if position == 0 and tradable_mask[i] and cooldown_left == 0:
            if sig == 'BUY':
                entry_buy_streak += 1
                entry_sell_streak = 0
            elif sig == 'SELL':
                entry_sell_streak += 1
                entry_buy_streak = 0
            else:
                entry_buy_streak = 0
                entry_sell_streak = 0

            if entry_buy_streak >= params.entry_confirm_bars:
                enter_sig = 'BUY'
            elif entry_sell_streak >= params.entry_confirm_bars:
                enter_sig = 'SELL'

        # Entry se flat e segnale confermato coerente con policy
        if position == 0 and pending_entry is None and enter_sig in ('BUY', 'SELL'):
            if params.forbid_same_bar_reentry and closed_this_bar:
                enter_sig = None
            if enter_sig == 'BUY' or (enter_sig == 'SELL' and params.allow_short):
                # For next_* execution, schedule entry on the next tradable bar.
                if params.enter_on in ('next_open', 'next_close'):
                    j = _next_tradable_index(tradable_mask, i + 1)
                    if j is not None:
                        pending_entry = {'bar_idx': j, 'side': (1 if enter_sig == 'BUY' else -1)}
                else:
                    epx = get_exec(i, params.enter_on)
                    if epx is not None and pd.notnull(epx):
                        position = 1 if enter_sig == 'BUY' else -1
                        entry_price = float(epx)
                        entry_time = ts
                        entry_idx = int(i)
                        bars_held = 0
                        exit_buy_streak = 0
                        exit_sell_streak = 0
                        # reset entry streaks after entry
                        entry_buy_streak = 0
                        entry_sell_streak = 0
                        signal_exec_px_arr[i] = float(entry_price)

        # Aggiorna marker stato per-bar
        position_arr[i] = int(position)
        entry_price_arr[i] = float(entry_price) if entry_price is not None else np.nan
        realized_pnl_cum_arr[i] = float(realized_pnl_cum)

        # Equity M2M: marca al close corrente
        if params.mark_to_market and close_i is not None and position != 0 and entry_price is not None:
            ret = (close_i / entry_price - 1.0) if position == 1 else (entry_price / close_i - 1.0)
            eq_equity_arr[i] = float(equity * (1.0 + ret))
        else:
            eq_equity_arr[i] = float(equity)

        if position != 0:
            bars_held += 1

        # Report progress occasionally to allow UI updates for long backtests
        try:
            # report more frequently for better UI responsiveness on large datasets
            if progress_cb and (i % 50 == 0 or i == n - 1):
                # local progress [0..1]
                progress_cb((i + 1) / max(1, n))
        except Exception:
            pass

    # Forza chiusura ultima barra se richiesto
    if params.force_close_last and position != 0 and entry_price is not None:
        last_i = len(df) - 1
        # trova ultima barra tradabile per chiusura forzata
        j = last_i
        while j >= 0 and not tradable_mask[j]:
            j -= 1
        if j < 0:
            j = last_i
        last_ts = ts_vals[j]
        last_px = _exec_price_tradable_fast(j, 'current_close', open_vals=open_vals, close_vals=close_vals, tradable=tradable_mask)
        if last_px is not None:
            gross = (last_px / entry_price - 1.0) if position == 1 else (entry_price / last_px - 1.0)
            net = (gross + 1.0) * cfac * cfac - 1.0
            realized_pnl_cum += net
            equity *= (1.0 + net)
            trades.append({
                'entry_i': int(entry_idx) if entry_idx is not None else None,
                'exit_i': int(j),
                'entry_time': entry_time,
                'exit_time': last_ts,
                'side': 'LONG' if position == 1 else 'SHORT',
                'entry_price': entry_price,
                'exit_price': last_px,
                'ret_gross': gross,
                'ret_net': net,
                'bars_held': bars_held,
                'exit_reason': 'FORCED_LAST'
            })
            position = 0

    # Assign per-bar arrays back to df (single shot)
    df['position'] = position_arr
    df['entry_price'] = entry_price_arr
    df['signal_exec_px'] = signal_exec_px_arr
    df['unrealized_pnl'] = unrealized_pnl_arr
    df['realized_pnl_cum'] = realized_pnl_cum_arr

    eq_df = pd.DataFrame({'time': ts_vals, 'equity': eq_equity_arr})
    trades_df = pd.DataFrame(trades)

    # Metriche sintetiche
    def _max_drawdown_arr(equity_arr: np.ndarray) -> float:
        if equity_arr.size == 0:
            return 0.0
        roll_max = np.maximum.accumulate(equity_arr)
        dd = equity_arr / roll_max - 1.0
        return float(np.min(dd))

    n_trades = int(len(trades_df))
    win_rate = float((trades_df['ret_net'] > 0).mean()) if n_trades > 0 else 0.0
    avg_win = float(trades_df.loc[trades_df['ret_net'] > 0, 'ret_net'].mean()) if n_trades > 0 else 0.0
    avg_loss = float(trades_df.loc[trades_df['ret_net'] <= 0, 'ret_net'].mean()) if n_trades > 0 else 0.0
    profit_factor = (trades_df.loc[trades_df['ret_net'] > 0, 'ret_net'].sum() / abs(trades_df.loc[trades_df['ret_net'] <= 0, 'ret_net'].sum())) if n_trades > 0 and abs(trades_df.loc[trades_df['ret_net'] <= 0, 'ret_net'].sum()) > 0 else None
    total_return = float(eq_equity_arr[-1] - 1.0) if eq_equity_arr.size else 0.0
    mdd = _max_drawdown_arr(eq_equity_arr)
    avg_bars = float(trades_df['bars_held'].mean()) if n_trades > 0 else 0.0

    # Diagnostics to detect unrealistic mechanics (stacking/same-bar churn).
    same_bar_trades = 0
    min_hold_bars = None
    consec_same_side = 0
    try:
        if n_trades > 0 and {'entry_i', 'exit_i'}.issubset(trades_df.columns):
            hold_bars = (pd.to_numeric(trades_df['exit_i'], errors='coerce') - pd.to_numeric(trades_df['entry_i'], errors='coerce'))
            hold_bars = hold_bars.dropna()
            if len(hold_bars):
                same_bar_trades = int((hold_bars <= 0).sum())
                min_hold_bars = int(hold_bars.min())
        if n_trades > 1 and 'side' in trades_df.columns:
            sides = trades_df['side'].astype(str).values
            consec_same_side = int(np.sum(sides[1:] == sides[:-1]))
    except Exception:
        pass

    summary = {
        'n_trades': n_trades,
        'win_rate': win_rate,
        'avg_win': avg_win,
        'avg_loss': avg_loss,
        'profit_factor': profit_factor,
        'max_drawdown': mdd,
        'total_return': total_return,
        'avg_holding_bars': avg_bars
        ,
        'diag_same_bar_trades': int(same_bar_trades),
        'diag_min_hold_bars': (int(min_hold_bars) if min_hold_bars is not None else None),
        'diag_consecutive_same_side': int(consec_same_side),
    }

    return {'per_bar': df, 'trades': trades_df, 'equity': eq_df, 'summary': summary}


def run_backtest(df_in: pd.DataFrame, params: Optional[BacktestParams] = None, *, progress_cb: Optional[callable] = None) -> Dict[str, Any]:
    """Wrapper: esegue simulazione PRO e arricchimento colonne veloci per compatibility."""
    params = params or BacktestParams()
    sim = simulate_walkforward(df_in, params, progress_cb=progress_cb)
    # Aggiungi colonne rapide (trend correctness) senza sovrascrivere quelle pro
    frame = enrich_backtest_columns(sim['per_bar'], params)
    return {
        'summary': sim['summary'],
        'equity': sim['equity'],
        'trades': sim['trades'],
        'frame': frame
    }


def update_incremental(df_existing: pd.DataFrame, df_new: pd.DataFrame, params: Optional[BacktestParams] = None) -> pd.DataFrame:
    """Aggiorna le colonne derivate solo per le nuove righe mancanti in df_existing (match su timestamp/index)."""
    params = params or BacktestParams()
    if df_existing is None or df_existing.empty:
        return enrich_backtest_columns(df_new, params)
    # Allinea per indice e concatena le parti nuove
    idx_existing = set(df_existing.index)
    df_add = df_new[~df_new.index.isin(idx_existing)].copy()
    if df_add.empty:
        return df_existing
    df_add = enrich_backtest_columns(pd.concat([df_existing.tail(2), df_add], axis=0), params).iloc[2:]
    out = pd.concat([df_existing, df_add], axis=0)
    return out
