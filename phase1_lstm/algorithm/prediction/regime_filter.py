"""
Regime Filter - Filtro per condizioni di mercato ottimali
Blocca i segnali quando le condizioni di mercato sono avverse.
Includes regime-shift detection to reduce fragility during transitions.
"""
from typing import Dict, Any, Optional, Tuple
import pandas as pd
import numpy as np


class RegimeFilter:
    """
    Filtro semplice per regimi di mercato.
    Blocca i segnali di trading quando le condizioni sono sfavorevoli:
    - Alta volatilità
    - Sessioni non ottimali (weekend/chiusure)
    - Trend fragile
    - Regime shift in corso (transizione di volatilità)
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Inizializza il filtro di regime con configurazione opzionale
        """
        self.config = config or {}
        
        # Parametri di filtro (possono essere sovrascritti dal config)
        self.atr_threshold = float(self.config.get('regime.atr_threshold', 0.8))
        self.volume_threshold = float(self.config.get('regime.volume_threshold', 0.5))
        self.weekend_filter = bool(self.config.get('regime.weekend_filter', True))
        self.after_hours_filter = bool(self.config.get('regime.after_hours_filter', True))
        self.trend_filter = bool(self.config.get('regime.trend_filter', True))
        
        # Regime-shift detection parameters
        self.regime_shift_enabled = bool(self.config.get('regime.shift_detection', True))
        self.regime_shift_lookback = int(self.config.get('regime.shift_lookback', 60))
        self.regime_shift_threshold = float(self.config.get('regime.shift_threshold', 2.0))
        self.regime_shift_cooldown = int(self.config.get('regime.shift_cooldown', 30))
        self.regime_shift_min_relative_change = float(self.config.get('regime.shift_min_relative_change', 0.5))
        
    def is_tradable(self, df: pd.DataFrame, idx: int) -> Tuple[bool, str]:
        """
        Verifica se il regime corrente è adatto al trading
        
        Args:
            df: DataFrame con dati di mercato
            idx: Indice della riga corrente da valutare
            
        Returns:
            (tradable, reason): Tupla con flag e motivazione
        """
        if idx < 0 or idx >= len(df):
            return False, "Indice fuori range"
            
        row = df.iloc[idx]
        
        # Controlla session_boundary
        if 'session_boundary' in df.columns and row.get('session_boundary', False):
            return False, "Sessione boundary (mercato chiuso/riapertura)"
            
        # Controlla synthetic
        if 'synthetic' in df.columns and row.get('synthetic', False):
            return False, "Bar sintetica (non reale)"
            
        # Controlla volatilità eccessiva con ATR
        if 'atr' in df.columns and self.atr_threshold > 0:
            atr = row.get('atr', 0)
            price = row.get('close', 1)
            atr_pct = atr / price if price > 0 else 0
            if atr_pct > self.atr_threshold / 100.0:  # Converti in percentuale
                return False, f"Volatilità eccessiva: ATR {atr_pct:.4%}"
                
        # Controlla volume insufficiente
        if 'volume' in df.columns and self.volume_threshold > 0:
            vol = row.get('volume', 0)
            avg_vol = df['volume'].rolling(20).mean().iloc[idx] if idx >= 20 else df['volume'].mean()
            if vol < avg_vol * self.volume_threshold:
                return False, f"Volume insufficiente: {vol} < {avg_vol * self.volume_threshold:.0f}"
                
        # Controlla tendenza fragile (bassa coerenza tra indicatori)
        if self.trend_filter and all(c in df.columns for c in ['macd', 'macd_signal', 'rsi']):
            macd = row.get('macd', 0)
            macd_signal = row.get('macd_signal', 0)
            rsi = row.get('rsi', 50)
            
            # Trend contrastanti
            macd_bullish = macd > macd_signal
            rsi_bullish = rsi > 50
            
            if macd_bullish != rsi_bullish:  # Contraddizione tra indicatori
                return False, "Trend poco chiaro: indicatori contrastanti"
                
        # Controllo weekend (venerdì sera, sabato, domenica)
        if self.weekend_filter and 'timestamp' in df.columns:
            ts = row.get('timestamp')
            if ts is not None:
                weekday = ts.weekday()
                hour = ts.hour
                
                # Venerdì dopo le 18, sabato o domenica
                if (weekday == 4 and hour >= 18) or weekday >= 5:
                    return False, f"Weekend: {ts.strftime('%a %H:%M')}"
                    
        # Controllo ore notturne (bassa liquidità)
        if self.after_hours_filter and 'timestamp' in df.columns:
            ts = row.get('timestamp')
            if ts is not None:
                hour = ts.hour
                
                # Ore notturne 22-4
                if hour >= 22 or hour < 4:
                    return False, f"Ore non liquide: {hour}:00"
        
        # Tutto OK, regime buono per trading
        return True, "OK"

    def detect_regime_shift(self, df: pd.DataFrame) -> np.ndarray:
        """
        Detect regime shifts based on volatility changes.

        A regime shift is detected when the recent ATR deviates significantly
        from the rolling mean, indicating a structural change in market behavior.
        Both a z-score threshold AND a minimum relative change are required to
        avoid false positives from normal market noise.

        After a shift is detected, a cooldown period blocks signals to avoid
        fragile trades during the transition.

        Parameters (all configurable via config dict):
        - regime.shift_lookback (int, default 60): Window size for rolling stats
        - regime.shift_threshold (float, default 2.0): Z-score threshold
        - regime.shift_cooldown (int, default 30): Bars to block after shift
        - regime.shift_min_relative_change (float, default 0.5): Minimum
          relative change from mean (e.g. 0.5 = 50%) required alongside z-score

        Args:
            df: DataFrame with 'atr' column

        Returns:
            Boolean array where True = regime shift detected (block signals)
        """
        n = len(df)
        blocked = np.zeros(n, dtype=bool)

        if not self.regime_shift_enabled:
            return blocked

        if 'atr' not in df.columns:
            return blocked

        atr = df['atr'].values.astype(float)
        lookback = self.regime_shift_lookback
        threshold = self.regime_shift_threshold
        cooldown = self.regime_shift_cooldown
        min_relative_change = self.regime_shift_min_relative_change

        last_shift_idx = -cooldown  # Allow signals from start

        for i in range(lookback, n):
            window = atr[i - lookback:i]
            window_mean = np.nanmean(window)
            window_std = np.nanstd(window)

            is_shift = False
            if window_mean > 0:
                relative_change = abs(atr[i] - window_mean) / window_mean
                if window_std > 0:
                    z_score = abs(atr[i] - window_mean) / window_std
                    is_shift = z_score >= threshold and relative_change >= min_relative_change
                else:
                    # Zero std means constant window; any meaningful deviation is a shift
                    is_shift = relative_change >= min_relative_change

            if is_shift:
                last_shift_idx = i

            if i - last_shift_idx < cooldown:
                blocked[i] = True

        return blocked
        
    def filter_signals(self, df: pd.DataFrame, signal_col: str = 'gbm_signal', 
                       filtered_col: str = 'filtered_signal') -> pd.DataFrame:
        """
        Filtra i segnali di trading in base al regime corrente
        
        Args:
            df: DataFrame con dati di mercato e segnali
            signal_col: Nome della colonna con segnali originali
            filtered_col: Nome della colonna di output con segnali filtrati
            
        Returns:
            DataFrame con nuova colonna di segnali filtrati
        """
        if signal_col not in df.columns:
            return df
            
        # Crea una copia del dataframe
        result = df.copy()
        
        # Inizializza colonna dei segnali filtrati
        result[filtered_col] = result[signal_col]
        result['regime_status'] = 'OK'

        # Compute regime-shift blocks (vectorized)
        shift_blocked = self.detect_regime_shift(result)
        
        # Applica filtro riga per riga
        for i in range(len(result)):
            # Check regime-shift cooldown first
            if shift_blocked[i]:
                result.loc[result.index[i], filtered_col] = 'HOLD'
                result.loc[result.index[i], 'regime_status'] = 'Regime shift cooldown'
                continue

            tradable, reason = self.is_tradable(result, i)
            if not tradable:
                result.loc[result.index[i], filtered_col] = 'HOLD'  # Blocca il segnale
                result.loc[result.index[i], 'regime_status'] = reason
                
        return result
