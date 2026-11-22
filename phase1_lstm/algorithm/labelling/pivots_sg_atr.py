"""
Pivot detection MULTI-SCALE con finestre crescenti

🎯 LOGICA SEQUENZIALE SEMPLICE E FUNZIONALE:
- Scansione forward del dataset da sinistra a destra
- Finestre crescenti: [21, 41, 61, 81, 101] bars
- Trova MIN/MAX nella finestra corrente
- Se diff_ratio >= min_threshold (es. 0.003) → VALIDO, salva e avanza
- Altrimenti → espandi finestra e riprova
- Alternanza forzata MIN→MAX→MIN garantita

ZERO fronzoli: no ATR adattivo, no smoothing obbligatorio, solo matematica che funziona.

API (una sola): detect_pivots_sg_atr(df, cfg) -> List[pivot_dict]
detect_pivots_multiscale(df, cfg) e' l'implementazione sottostante.

Requisiti input:
- df con colonne: ['close'] (idealmente 'high','low')
- index: DatetimeIndex timezone-aware preferibilmente Europe/Zurich
"""
from __future__ import annotations
from typing import List, Dict, Any
import numpy as np
import pandas as pd
from scipy.signal import find_peaks, savgol_filter
import logging

_LOG = logging.getLogger(__name__)



def _atr(series_high: pd.Series, series_low: pd.Series, series_close: pd.Series, period: int) -> pd.Series:
    high = series_high.fillna(series_close)
    low = series_low.fillna(series_close)
    close = series_close
    tr = pd.concat([
        (high - low).abs(),
        (high - close.shift(1)).abs(),
        (low - close.shift(1)).abs(),
    ], axis=1).max(axis=1)
    try:
        # Wilder ATR (EMA)
        atr = tr.ewm(alpha=1 / max(1, int(period)), adjust=False).mean()
    except Exception:
        atr = tr.rolling(int(period), min_periods=1).mean()
    return atr.bfill().fillna(0.0)


def _savgol(series: pd.Series, window: int, polyorder: int) -> pd.Series:
    """Enhanced Savitzky-Golay filter with fallback to rolling mean for NaN edges."""
    w = int(window)
    if w % 2 == 0:
        w += 1
    if w < 5:
        w = 5
    if w > len(series):
        # Fallback to rolling mean if window too large
        return series.rolling(window=min(len(series), 5), center=True, min_periods=1).mean().fillna(series)
    
    po = min(polyorder, w - 1)
    try:
        # Check if scipy is available
        from scipy.signal import savgol_filter
        sm = savgol_filter(series.values, window_length=w, polyorder=po)
        result = pd.Series(sm, index=series.index)
        
        # Handle NaN edges with rolling fallback
        if result.isna().any():
            # Fill NaN edges with rolling mean
            edge_size = w // 2
            if edge_size > 0:
                rolling_smooth = series.rolling(window=min(w, len(series)), center=True, min_periods=1).mean()
                result.iloc[:edge_size] = rolling_smooth.iloc[:edge_size]
                result.iloc[-edge_size:] = rolling_smooth.iloc[-edge_size:]
        
        return result.fillna(series)
    except ImportError:
        # Fallback to rolling mean if scipy not available
        return series.rolling(window=w, center=True, min_periods=1).mean().fillna(series)
    except Exception:
        # Fallback for any other errors
        return series.rolling(window=min(w, len(series)), center=True, min_periods=1).mean().fillna(series)


def _adaptive_window(atr60: float, cfg: Dict[str, Any]) -> int:
    # Scala nell'intervallo [min,max] con soglie semplici sull'ATR60 (normalizzazione grezza)
    wmin = int(cfg.get('labelling', {}).get('sg', {}).get('window_min', 21))
    wmax = int(cfg.get('labelling', {}).get('sg', {}).get('window_max', 61))
    if wmin % 2 == 0:
        wmin += 1
    if wmax % 2 == 0:
        wmax += 1
    # Map atr60 (valore assoluto) a [0,1] usando quantili fissi
    # Se atr60 non disponibile, usa media
    # Nota: la funzione chiamante passerà un valore puntuale; qui applichiamo una funzione monotona
    try:
        # euristica: con atr piccolo usa finestra piccola, con atr grande finestra grande
        # clamp su [wmin, wmax]
        if atr60 is None or not np.isfinite(atr60):
            return wmin
        # Soglie euristiche: percentile rough
        # Normalizza su scala di prezzo implicita: qui manteniamo semplice
        # Se atr60 < 0.25*mediana → wmin; se > 2*mediana → wmax; altrimenti interpola
        # Poiché non abbiamo mediana qui, usiamo step semplice
        if atr60 <= 0:
            return wmin
        # Usa 3 livelli grossolani
        if atr60 < 0.2:
            return wmin
        if atr60 > 1.0:
            return wmax
        # Interpola linearmente tra i due
        frac = (atr60 - 0.2) / (1.0 - 0.2)
        val = int(round(wmin + frac * (wmax - wmin)))
        if val % 2 == 0:
            val += 1
        return int(np.clip(val, wmin, wmax))
    except Exception:
        return wmin


def detect_pivots_multiscale(df: pd.DataFrame, cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    🎯 PIVOT DETECTION MULTI-FINESTRA SEQUENZIALE
    
    Logica semplice e robusta:
    1. Scansione forward da i=0
    2. Prova finestre crescenti [21, 41, 61, 81, 101]
    3. Trova MIN/MAX nella finestra
    4. Se diff_ratio >= min_diff_ratio → VALIDO, salva entrambi pivot
    5. Avanza oltre il secondo pivot, ricomincia con finestra minima
    6. Alternanza MIN→MAX→MIN forzata
    
    Args:
        df: DataFrame con 'close' (opzionalmente 'high'/'low')
        cfg: Config dict con parametri opzionali:
            - labelling.window_list: lista finestre (default: [21,41,61,81,101])
            - labelling.min_diff_ratio: soglia movimento minimo (default: 0.003 = 0.3%)
            - labelling.strict_alternation: forza MIN→MAX→MIN (default: True)
    
    Returns:
        Lista pivot dict con: ts, type, price, window_used, diff_ratio, index
    """
    if df is None or df.empty:
        return []
    
    work = df.copy()
    
    # Normalizza index
    if 'timestamp' in work.columns and not isinstance(work.index, pd.DatetimeIndex):
        try:
            work['timestamp'] = pd.to_datetime(work['timestamp'], errors='coerce')
            work = work.set_index('timestamp')
        except Exception as e:
            _LOG.warning("indice temporale non normalizzato: %s", e)
    
    # Verifica colonne
    if 'close' not in work.columns:
        return []
    if 'high' not in work.columns:
        work['high'] = work['close']
    if 'low' not in work.columns:
        work['low'] = work['close']
    
    # Parametri da config
    lab_cfg = cfg.get('labelling', {}) if isinstance(cfg, dict) else {}
    window_list = lab_cfg.get('window_list', [21, 41, 61, 81, 101])
    min_diff_ratio = float(lab_cfg.get('min_diff_ratio', 0.005))  # 🆕 Default alzato a 0.5%
    strict_alternation = bool(lab_cfg.get('strict_alternation', True))
    min_pivot_strength_atr = float(lab_cfg.get('min_pivot_strength_atr', 0.0))
    
    # Prepara ATR per calcolo quality metrics (opzionale)
    # Use a configurable period for pivot strength normalization.
    # On 1-min data, ATR(60) can be too large vs short-window swings and can suppress all pivots.
    try:
        atr_strength_period = int(lab_cfg.get('pivot_strength_atr_period', lab_cfg.get('atr_period', 60)))
    except Exception:
        atr_strength_period = 60
    atr_strength_period = max(1, atr_strength_period)
    atr_ref = _atr(work['high'], work['low'], work['close'], atr_strength_period)
    
    n_bars = len(work)
    
    # CRITICAL FIX: Valida dati sufficienti per finestra minima
    if n_bars < min(window_list):
        return []  # Insufficient data, cannot find valid pivots with minimum window
    
    pivots = []
    i = 0
    last_type = None
    
    while i < n_bars:
        pivot_found = False
        
        # Prova finestre crescenti
        for window in window_list:
            end_idx = min(i + window, n_bars)
            if end_idx - i < 2:
                break  # Fine dataset
            
            # Estrai slice
            slice_data = work.iloc[i:end_idx]
            
            # Trova MIN e MAX nella finestra
            low_vals = slice_data['low'].values
            high_vals = slice_data['high'].values
            
            min_price = low_vals.min()
            max_price = high_vals.max()
            
            # Posizioni relative
            min_rel_idx = np.argmin(low_vals)
            max_rel_idx = np.argmax(high_vals)
            
            # Posizioni assolute
            min_abs_idx = i + min_rel_idx
            max_abs_idx = i + max_rel_idx
            
            # Timestamp
            min_ts = work.index[min_abs_idx]
            max_ts = work.index[max_abs_idx]
            
            # Calcola differenza relativa
            if min_price > 0:
                diff_ratio = (max_price - min_price) / min_price
            else:
                diff_ratio = 0.0
            
            # Verifica soglia minima (con tolleranza 0.1% per arrotondamenti float)
            tolerance = min_diff_ratio * 0.001  # 0.1% della soglia (e.g., 0.000005 per 0.005)
            if diff_ratio >= (min_diff_ratio - tolerance):
                # MOVIMENTO VALIDO - Determina ordine temporale
                if min_abs_idx < max_abs_idx:
                    # MIN prima, poi MAX
                    first_type, first_idx, first_price, first_ts = 'MIN', min_abs_idx, min_price, min_ts
                    second_type, second_idx, second_price, second_ts = 'MAX', max_abs_idx, max_price, max_ts
                else:
                    # MAX prima, poi MIN
                    first_type, first_idx, first_price, first_ts = 'MAX', max_abs_idx, max_price, max_ts
                    second_type, second_idx, second_price, second_ts = 'MIN', min_abs_idx, min_price, min_ts
                
                # STRICT ALTERNATION CHECK
                if strict_alternation and last_type is not None:
                    if first_type == last_type:
                        # Primo pivot duplica ultimo tipo - usa solo secondo
                        if second_type != last_type:
                            # Calcola quality metrics
                            atr_val = float(atr_ref.iloc[second_idx]) if second_idx < len(atr_ref) and np.isfinite(atr_ref.iloc[second_idx]) else 0.0
                            if atr_val > 0:
                                if pivots:
                                    pivot_strength = abs(second_price - pivots[-1]['price']) / atr_val
                                else:
                                    # First pivot: use leg amplitude within current window
                                    pivot_strength = abs(max_price - min_price) / atr_val
                            else:
                                pivot_strength = 0.0

                            if min_pivot_strength_atr > 0 and atr_val > 0 and np.isfinite(atr_val) and pivot_strength < min_pivot_strength_atr:
                                continue
                            
                            pivot = {
                                'ts': second_ts,
                                'type': second_type,
                                'price': float(second_price),
                                'window_used': window,
                                'diff_ratio': float(diff_ratio),
                                'index': second_idx,
                                'atr60': atr_val,
                                'atr_period_used': int(atr_strength_period),
                                'pivot_strength_atr': float(pivot_strength),
                                'leg_size_atr': float(pivot_strength),
                                'monotonicity': 0.7,  # Default, può essere calcolato se necessario
                                'pivot_valid_reason': f'multiscale_w{window}_alt'
                            }
                            pivots.append(pivot)
                            last_type = second_type
                            i = second_idx + 1
                            pivot_found = True
                            break
                        # Entrambi stessa direzione → prova finestra più grande
                        continue
                    else:
                        # Primo è opposto - aggiungi entrambi SE secondo è opposto
                        if second_type != first_type:
                            # Aggiungi primo pivot
                            atr_val_1 = float(atr_ref.iloc[first_idx]) if first_idx < len(atr_ref) and np.isfinite(atr_ref.iloc[first_idx]) else 0.0
                            if atr_val_1 > 0:
                                if pivots:
                                    pivot_strength_1 = abs(first_price - pivots[-1]['price']) / atr_val_1
                                else:
                                    pivot_strength_1 = abs(second_price - first_price) / atr_val_1
                            else:
                                pivot_strength_1 = 0.0

                            if min_pivot_strength_atr > 0 and atr_val_1 > 0 and np.isfinite(atr_val_1) and pivot_strength_1 < min_pivot_strength_atr:
                                continue
                            
                            pivot1 = {
                                'ts': first_ts,
                                'type': first_type,
                                'price': float(first_price),
                                'window_used': window,
                                'diff_ratio': float(diff_ratio),
                                'index': first_idx,
                                'atr60': atr_val_1,
                                'atr_period_used': int(atr_strength_period),
                                'pivot_strength_atr': float(pivot_strength_1),
                                'leg_size_atr': float(pivot_strength_1),
                                'monotonicity': 0.7,
                                'pivot_valid_reason': f'multiscale_w{window}_pair1'
                            }
                            pivots.append(pivot1)
                            
                            # Aggiungi secondo pivot
                            atr_val_2 = float(atr_ref.iloc[second_idx]) if second_idx < len(atr_ref) and np.isfinite(atr_ref.iloc[second_idx]) else 0.0
                            pivot_strength_2 = abs(second_price - first_price) / atr_val_2 if atr_val_2 > 0 else 0.0

                            if min_pivot_strength_atr > 0 and atr_val_2 > 0 and np.isfinite(atr_val_2) and pivot_strength_2 < min_pivot_strength_atr:
                                continue
                            
                            pivot2 = {
                                'ts': second_ts,
                                'type': second_type,
                                'price': float(second_price),
                                'window_used': window,
                                'diff_ratio': float(diff_ratio),
                                'index': second_idx,
                                'atr60': atr_val_2,
                                'atr_period_used': int(atr_strength_period),
                                'pivot_strength_atr': float(pivot_strength_2),
                                'leg_size_atr': float(pivot_strength_2),
                                'monotonicity': 0.7,
                                'pivot_valid_reason': f'multiscale_w{window}_pair2'
                            }
                            pivots.append(pivot2)
                            
                            last_type = second_type
                            i = second_idx + 1
                            pivot_found = True
                            break
                        # Stesso tipo → prova finestra più grande
                        continue
                else:
                    # Primo pivot della serie O no strict alternation
                    if first_type != second_type:
                        # Aggiungi entrambi
                        atr_val_1 = float(atr_ref.iloc[first_idx]) if first_idx < len(atr_ref) and np.isfinite(atr_ref.iloc[first_idx]) else 0.0
                        if atr_val_1 > 0:
                            if pivots:
                                pivot_strength_1 = abs(first_price - pivots[-1]['price']) / atr_val_1
                            else:
                                pivot_strength_1 = abs(second_price - first_price) / atr_val_1
                        else:
                            pivot_strength_1 = 0.0

                        if min_pivot_strength_atr > 0 and atr_val_1 > 0 and np.isfinite(atr_val_1) and pivot_strength_1 < min_pivot_strength_atr:
                            continue
                        
                        pivot1 = {
                            'ts': first_ts,
                            'type': first_type,
                            'price': float(first_price),
                            'window_used': window,
                            'diff_ratio': float(diff_ratio),
                            'index': first_idx,
                            'atr60': atr_val_1,
                            'atr_period_used': int(atr_strength_period),
                            'pivot_strength_atr': float(pivot_strength_1),
                            'leg_size_atr': float(pivot_strength_1),
                            'monotonicity': 0.7,
                            'pivot_valid_reason': f'multiscale_w{window}_init1'
                        }
                        pivots.append(pivot1)
                        
                        atr_val_2 = float(atr_ref.iloc[second_idx]) if second_idx < len(atr_ref) and np.isfinite(atr_ref.iloc[second_idx]) else 0.0
                        pivot_strength_2 = abs(second_price - first_price) / atr_val_2 if atr_val_2 > 0 else 0.0

                        if min_pivot_strength_atr > 0 and atr_val_2 > 0 and np.isfinite(atr_val_2) and pivot_strength_2 < min_pivot_strength_atr:
                            continue
                        
                        pivot2 = {
                            'ts': second_ts,
                            'type': second_type,
                            'price': float(second_price),
                            'window_used': window,
                            'diff_ratio': float(diff_ratio),
                            'index': second_idx,
                            'atr60': atr_val_2,
                            'atr_period_used': int(atr_strength_period),
                            'pivot_strength_atr': float(pivot_strength_2),
                            'leg_size_atr': float(pivot_strength_2),
                            'monotonicity': 0.7,
                            'pivot_valid_reason': f'multiscale_w{window}_init2'
                        }
                        pivots.append(pivot2)
                        
                        last_type = second_type
                        i = second_idx + 1
                        pivot_found = True
                        break
                    # Stesso tipo → prova finestra più grande
                    continue
            # diff_ratio insufficiente → prova finestra più grande
        
        # Se nessun pivot trovato con tutte le finestre, avanza
        if not pivot_found:
            i += window_list[0]  # Salta avanti della finestra minima
    
    return pivots


def detect_pivots_sg_atr(df: pd.DataFrame, cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    🔄 LEGACY WRAPPER - chiama detect_pivots_multiscale()
    
    Mantenuto per backward compatibility con codice esistente.
    La nuova implementazione usa logica multi-finestra sequenziale.
    
    Features ereditate:
    - ATR-based quality metrics (pivot_strength_atr, monotonicity)
    - Guaranteed MIN→MAX→MIN alternation
    - Window scaling basato su movimento reale, non su smoothing
    
    Returns list of pivot dicts with:
    - ts, type, price, window_used, diff_ratio
    - atr60: ATR a 60 bar per quality metrics
    - pivot_strength_atr: leg amplitude / ATR
    - leg_size_atr: alias di pivot_strength_atr
    - monotonicity: coerenza direzionale (default 0.7)
    - pivot_valid_reason: debug info
    """
    # Chiama la nuova implementazione multi-finestra
    return detect_pivots_multiscale(df, cfg)


# =============================================================================
# 🗑️ LEGACY FUNCTION RIMOSSA - detect_pivots_sg_atr_legacy() eliminata
# =============================================================================
# La vecchia implementazione ZigZag ATR con hysteresis (584 righe) è stata
# completamente rimossa perché:
# 1) Conteneva riferimenti a min_strength_atr non più supportato
# 2) Era troppo complessa (hysteresis, timeout, relax_factor, monotonicity)
# 3) Causava NameError bloccanti
# 4) detect_pivots_multiscale() è più semplice e funziona meglio
#
# Se hai bisogno della vecchia logica, vedi git history prima di questo commit.
# =============================================================================



