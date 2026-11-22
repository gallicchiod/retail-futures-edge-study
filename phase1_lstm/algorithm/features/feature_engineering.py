"""
Feature Engineering per Gold Prediction System
Calcolo indicatori tecnici standard per analisi oro
"""
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
import logging

# Rimuovi dipendenza talib per evitare problemi installazione
try:
    import talib
    HAS_TALIB = True
except ImportError:
    HAS_TALIB = False
    # Implementazione custom degli indicatori

class FeatureEngineer:
    """
    Classe per il calcolo di indicatori tecnici e feature engineering
    """
    
    def __init__(self, config_manager=None):
        """
        Inizializza il feature engineer
        
        Args:
            config_manager: Istanza del ConfigManager
        """
        self.config = config_manager
        self.logger = logging.getLogger(__name__)
        
        # Parametri default o da config
        if self.config:
            # Supporta sia ConfigManager che semplice dict
            try:
                feature_config = {}
                if hasattr(self.config, 'get_model_config'):
                    feature_config = self.config.get_model_config("features") or {}
                # Integra con config annidata models.features (se disponibile)
                if hasattr(self.config, 'get'):
                    try:
                        mf = self.config.get('models.features', {}) or {}
                        if isinstance(mf, dict):
                            feature_config = {**feature_config, **mf}
                    except Exception as e:
                        self.logger.warning(f"models.features non letta: {e}")
                    # Supporta anche features.moving_averages top-level (usato in alcuni test)
                    try:
                        moving = self.config.get('features.moving_averages', None)
                        if isinstance(moving, list) and moving:
                            feature_config['ma_periods'] = moving
                    except Exception as e:
                        self.logger.warning(f"features.moving_averages non letta: {e}")
                elif isinstance(self.config, dict):
                    models = self.config.get('models', {}) or {}
                    feature_config = models.get('features', {}) or {}
                    if 'moving_averages' in self.config.get('features', {}):
                        feature_config['ma_periods'] = self.config['features']['moving_averages']
            except Exception:
                feature_config = {}
            self.ma_periods = feature_config.get("ma_periods", [5, 10, 20, 50])
            self.rsi_period = feature_config.get("rsi_period", 14)
            # Support alias bollinger_period/std
            self.bb_period = feature_config.get("bb_period", feature_config.get("bollinger_period", 20))
            self.bb_std = feature_config.get("bb_std", feature_config.get("bollinger_std", 2))
            # MACD params: accept specific keys
            if all(k in feature_config for k in ("macd_fast","macd_slow","macd_signal")):
                self.macd_params = [feature_config["macd_fast"], feature_config["macd_slow"], feature_config["macd_signal"]]
            else:
                self.macd_params = feature_config.get("macd", [12, 26, 9])

            # Additional indicator periods (LEGACY28 support)
            self.stoch_k_period = int(feature_config.get("stoch_k_period", 14))
            self.stoch_d_period = int(feature_config.get("stoch_d_period", 3))
            self.cci_period = int(feature_config.get("cci_period", 20))
            self.williams_period = int(feature_config.get("williams_period", 14))
            self.roc_period = int(feature_config.get("roc_period", 10))
            self.momentum_period = int(feature_config.get("momentum_period", 10))
        else:
            # Default values
            self.ma_periods = [5, 10, 20, 50]
            self.rsi_period = 14
            self.bb_period = 20
            self.bb_std = 2
            self.macd_params = [12, 26, 9]

            # Additional indicator periods
            self.stoch_k_period = 14
            self.stoch_d_period = 3
            self.cci_period = 20
            self.williams_period = 14
            self.roc_period = 10
            self.momentum_period = 10

    @staticmethod
    def _col_missing_or_all_nan(df: pd.DataFrame, col: str) -> bool:
        return (col not in df.columns) or (df[col].isna().all())

    @staticmethod
    def _safe_div(numer, denom, default=0.0):
        return np.divide(numer, denom, out=np.full_like(numer, default, dtype=float), where=(denom != 0))

    def calculate_stochastic(self, df: pd.DataFrame,
                             k_period: Optional[int] = None,
                             d_period: Optional[int] = None,
                             high_col: str = "high",
                             low_col: str = "low",
                             close_col: str = "close") -> pd.DataFrame:
        """Calcola Stochastic Oscillator (%K, %D)."""
        try:
            df_result = df.copy()
            if not all(c in df_result.columns for c in [high_col, low_col, close_col]):
                return df_result

            k_period = int(k_period or self.stoch_k_period)
            d_period = int(d_period or self.stoch_d_period)

            if self._col_missing_or_all_nan(df_result, 'stoch_k'):
                ll = df_result[low_col].rolling(window=k_period, min_periods=1).min()
                hh = df_result[high_col].rolling(window=k_period, min_periods=1).max()
                denom = (hh - ll)
                k = 100.0 * self._safe_div((df_result[close_col] - ll).to_numpy(dtype=float), denom.to_numpy(dtype=float), default=50.0)
                df_result['stoch_k'] = pd.Series(k, index=df_result.index).clip(0, 100)

            if self._col_missing_or_all_nan(df_result, 'stoch_d'):
                if 'stoch_k' in df_result.columns:
                    df_result['stoch_d'] = df_result['stoch_k'].rolling(window=d_period, min_periods=1).mean()

            return df_result
        except Exception as e:
            self.logger.warning(f"Errore nel calcolo Stochastic: {e}")
            return df

    def calculate_cci(self, df: pd.DataFrame,
                      period: Optional[int] = None,
                      high_col: str = "high",
                      low_col: str = "low",
                      close_col: str = "close") -> pd.DataFrame:
        """Calcola Commodity Channel Index (CCI)."""
        try:
            df_result = df.copy()
            if not all(c in df_result.columns for c in [high_col, low_col, close_col]):
                return df_result

            if not self._col_missing_or_all_nan(df_result, 'cci'):
                return df_result

            period = int(period or self.cci_period)
            tp = (df_result[high_col] + df_result[low_col] + df_result[close_col]) / 3.0
            sma = tp.rolling(window=period, min_periods=1).mean()

            def mean_dev(x: np.ndarray) -> float:
                m = float(np.mean(x))
                return float(np.mean(np.abs(x - m)))

            md = tp.rolling(window=period, min_periods=1).apply(mean_dev, raw=True)
            denom = (0.015 * md).to_numpy(dtype=float)
            cci = self._safe_div((tp - sma).to_numpy(dtype=float), denom, default=0.0)
            df_result['cci'] = pd.Series(cci, index=df_result.index)
            return df_result
        except Exception as e:
            self.logger.warning(f"Errore nel calcolo CCI: {e}")
            return df

    def calculate_williams_r(self, df: pd.DataFrame,
                             period: Optional[int] = None,
                             high_col: str = "high",
                             low_col: str = "low",
                             close_col: str = "close") -> pd.DataFrame:
        """Calcola Williams %R."""
        try:
            df_result = df.copy()
            if not all(c in df_result.columns for c in [high_col, low_col, close_col]):
                return df_result

            if not self._col_missing_or_all_nan(df_result, 'williams_r'):
                return df_result

            period = int(period or self.williams_period)
            hh = df_result[high_col].rolling(window=period, min_periods=1).max()
            ll = df_result[low_col].rolling(window=period, min_periods=1).min()
            denom = (hh - ll).to_numpy(dtype=float)
            wr = -100.0 * self._safe_div((hh - df_result[close_col]).to_numpy(dtype=float), denom, default=0.0)
            df_result['williams_r'] = pd.Series(wr, index=df_result.index).clip(-100, 0)
            return df_result
        except Exception as e:
            self.logger.warning(f"Errore nel calcolo Williams %R: {e}")
            return df

    def calculate_roc(self, df: pd.DataFrame,
                      period: Optional[int] = None,
                      price_col: str = "close") -> pd.DataFrame:
        """Calcola Rate of Change (ROC) in percentuale."""
        try:
            df_result = df.copy()
            if price_col not in df_result.columns:
                return df_result

            if not self._col_missing_or_all_nan(df_result, 'roc'):
                return df_result

            period = int(period or self.roc_period)
            prev = df_result[price_col].shift(period)
            denom = prev.to_numpy(dtype=float)
            roc = 100.0 * (self._safe_div(df_result[price_col].to_numpy(dtype=float), denom, default=np.nan) - 1.0)
            s = pd.Series(roc, index=df_result.index).replace([np.inf, -np.inf], np.nan)
            df_result['roc'] = s.bfill().ffill()
            return df_result
        except Exception as e:
            self.logger.warning(f"Errore nel calcolo ROC: {e}")
            return df

    def calculate_momentum(self, df: pd.DataFrame,
                           period: Optional[int] = None,
                           price_col: str = "close") -> pd.DataFrame:
        """Calcola Momentum (close - close.shift(n))."""
        try:
            df_result = df.copy()
            if price_col not in df_result.columns:
                return df_result

            if not self._col_missing_or_all_nan(df_result, 'momentum'):
                return df_result

            period = int(period or self.momentum_period)
            mom = (df_result[price_col] - df_result[price_col].shift(period)).replace([np.inf, -np.inf], np.nan)
            df_result['momentum'] = mom.bfill().ffill()
            return df_result
        except Exception as e:
            self.logger.warning(f"Errore nel calcolo Momentum: {e}")
            return df

    def calculate_obv(self, df: pd.DataFrame,
                      price_col: str = "close",
                      volume_col: str = "volume") -> pd.DataFrame:
        """Calcola On-Balance Volume (OBV)."""
        try:
            df_result = df.copy()
            if price_col not in df_result.columns:
                return df_result

            if not self._col_missing_or_all_nan(df_result, 'obv'):
                return df_result

            vol = df_result[volume_col] if volume_col in df_result.columns else 0.0
            direction = np.sign(df_result[price_col].diff().fillna(0.0))
            obv = (direction * vol).fillna(0.0).cumsum()
            df_result['obv'] = obv
            return df_result
        except Exception as e:
            self.logger.warning(f"Errore nel calcolo OBV: {e}")
            return df

    @staticmethod
    def _session_start_mask(df: pd.DataFrame, gap_minutes: float = 60.0) -> pd.Series:
        """True on the FIRST bar after a trading-session gap (inter-bar gap > gap_minutes).

        Session-aware feature layer (2026-07-24, decision: SAME logic for every asset):
        boundaries are detected FROM THE DATA (timestamp gaps), not per-asset config —
        for a session asset (SPY RTH) this fires at every open, for gold's gap-filled
        24/7 feed NEVER (proven no-op, full-frame A/B zero-diff + parity PASS), for
        24/7 assets never. Consumers use it to stop return/True-Range/VWAP computations
        from crossing the gap as if it were one ordinary bar (measured pre-fix: ATR 2x
        inflated in the first ~14 bars of each SPY session; fetch-anchored VWAP bias)."""
        ts = None
        if "timestamp" in getattr(df, "columns", []):
            ts = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
        elif isinstance(df.index, pd.DatetimeIndex):
            ts = pd.Series(df.index, index=df.index)
        if ts is None:
            return pd.Series(False, index=df.index)
        gaps = ts.diff().dt.total_seconds()
        return (gaps > gap_minutes * 60.0).fillna(False)

    def calculate_vwap(self, df: pd.DataFrame,
                       high_col: str = "high",
                       low_col: str = "low",
                       close_col: str = "close",
                       volume_col: str = "volume") -> pd.DataFrame:
        """Calcola VWAP per-sessione (riparte a ogni gap di sessione; 2026-07-24).
        Se il volume è tutto zero, fallback su typical price (identico a prima)."""
        try:
            df_result = df.copy()

            if not self._col_missing_or_all_nan(df_result, 'vwap'):
                return df_result

            if not all(c in df_result.columns for c in [high_col, low_col, close_col]):
                return df_result

            tp = (df_result[high_col] + df_result[low_col] + df_result[close_col]) / 3.0
            vol = df_result[volume_col] if volume_col in df_result.columns else pd.Series(0.0, index=df_result.index)
            vol = pd.to_numeric(vol, errors='coerce').fillna(0.0)

            # Per-session cumulative (session id = cumsum of gap-start mask). Pre-fix the
            # cumsum ran over the WHOLE frame: on an asset with real volume (SPY) that
            # made vwap_dist_pct a fetch-anchored macro trend (chronically +1.77% in a
            # rising market — prime suspect for the all-SELL 2026 models). Zero-volume
            # assets (gold spot) unaffected: cum_vol stays 0 → NaN → typical-price
            # fallback, byte-identical.
            session_id = self._session_start_mask(df_result).cumsum()
            cum_vol = vol.groupby(session_id).cumsum().to_numpy(dtype=float)
            cum_pv = (tp * vol).groupby(session_id).cumsum().to_numpy(dtype=float)
            vwap = self._safe_div(cum_pv, cum_vol, default=np.nan)
            s = pd.Series(vwap, index=df_result.index)

            # Fallback se cum_vol è sempre 0
            if s.isna().all():
                s = tp
            df_result['vwap'] = s.bfill().ffill()
            return df_result
        except Exception as e:
            self.logger.warning(f"Errore nel calcolo VWAP: {e}")
            return df
    
    def calculate_moving_averages(self, df: pd.DataFrame, 
                                price_col: str = "close") -> pd.DataFrame:
        """
        Calcola medie mobili semplici
        
        Args:
            df: DataFrame con dati OHLC
            price_col: Colonna prezzo da utilizzare
            
        Returns:
            DataFrame con colonne MA aggiunte
        """
        try:
            df_result = df.copy()
            
            if price_col not in df.columns:
                self.logger.error(f"Colonna {price_col} non trovata")
                return df_result
            
            for period in self.ma_periods:
                col_name = f"ma_{period}"
                df_result[col_name] = df[price_col].rolling(window=period).mean()
                
            self.logger.debug(f"Calcolate MA per periodi: {self.ma_periods}")
            return df_result
            
        except Exception as e:
            self.logger.error(f"Errore nel calcolo MA: {e}")
            return df
    
    def calculate_rsi(self, df: pd.DataFrame, 
                     price_col: str = "close") -> pd.DataFrame:
        """
        Calcola Relative Strength Index
        
        Args:
            df: DataFrame con dati OHLC
            price_col: Colonna prezzo da utilizzare
            
        Returns:
            DataFrame con colonna RSI aggiunta
        """
        try:
            df_result = df.copy()
            
            if price_col not in df.columns:
                self.logger.error(f"Colonna {price_col} non trovata")
                return df_result
            
            # Calcola RSI - implementazione custom sempre
            delta = df[price_col].diff()
            # Usa EMA per maggiore stabilità e meno NaN in coda
            gain = (delta.where(delta > 0, 0)).ewm(span=self.rsi_period, adjust=False).mean()
            loss = (-delta.where(delta < 0, 0)).ewm(span=self.rsi_period, adjust=False).mean()
            # Divisione sicura: rs = gain/loss con gestione loss==0
            rs = np.divide(gain, loss, out=np.full_like(gain, np.nan, dtype=float), where=(loss != 0))
            rsi = 100 - (100 / (1 + rs))
            # Gestione casi limite: se loss==0 e gain>0 => RSI=100; se gain==0 e loss>0 => RSI=0; se entrambi 0 => 50
            both_zero = (gain == 0) & (loss == 0)
            only_gain = (gain > 0) & (loss == 0)
            only_loss = (gain == 0) & (loss > 0)
            rsi = rsi.where(~only_gain, 100.0)
            rsi = rsi.where(~only_loss, 0.0)
            rsi = rsi.where(~both_zero, 50.0)
            # Evita NaN residui con bfill/ffill e default 50
            rsi = rsi.bfill().ffill().fillna(50.0)
            df_result["rsi"] = rsi
            
            self.logger.debug(f"RSI calcolato con periodo {self.rsi_period}")
            return df_result
            
        except Exception as e:
            self.logger.error(f"Errore nel calcolo RSI: {e}")
            return df
    
    def calculate_bollinger_bands(self, df: pd.DataFrame,
                                 price_col: str = "close") -> pd.DataFrame:
        """
        Calcola Bollinger Bands
        
        Args:
            df: DataFrame con dati OHLC
            price_col: Colonna prezzo da utilizzare
            
        Returns:
            DataFrame con colonne BB aggiunte
        """
        try:
            df_result = df.copy()
            
            if price_col not in df.columns:
                self.logger.error(f"Colonna {price_col} non trovata")
                return df_result
            
            # Calcola media mobile e deviazione standard
            rolling_mean = df[price_col].rolling(window=self.bb_period).mean()
            rolling_std = df[price_col].rolling(window=self.bb_period).std()
            
            # Bande di Bollinger
            df_result["bb_upper"] = rolling_mean + (rolling_std * self.bb_std)
            df_result["bb_middle"] = rolling_mean
            df_result["bb_lower"] = rolling_mean - (rolling_std * self.bb_std)
            
            # Percentuale posizione nelle bande. Banda di larghezza ZERO = finestra
            # perfettamente piatta: non e' un dato mancante, e' uno stato di mercato
            # reale (un minuto senza movimento). Prima dava NaN, e il `dropna()`
            # silenzioso del dataset builder LSTM cancellava la riga saldando le
            # finestre da 60 barre sopra il buco (la sua guardia spezza solo oltre le
            # 2h). Il valore neutro e' 0,5: prezzo al centro della banda. (2026-07-28)
            # Su gold e' un no-op dimostrato: zero barre con high==low in 13 mesi,
            # quindi il denominatore non e' mai zero e il ramo non scatta.
            _bb_width = df_result["bb_upper"] - df_result["bb_lower"]
            df_result["bb_percent"] = np.where(
                _bb_width.to_numpy(dtype=float) != 0,
                self._safe_div((df[price_col] - df_result["bb_lower"]).to_numpy(dtype=float),
                               _bb_width.to_numpy(dtype=float), default=0.5),
                0.5,
            )
            # il warmup (finestra incompleta) resta NaN come su gold: e' in testa e
            # non spezza nulla in mezzo alla serie
            df_result.loc[_bb_width.isna(), "bb_percent"] = np.nan
            
            self.logger.debug(f"Bollinger Bands calcolate: periodo {self.bb_period}, std {self.bb_std}")
            return df_result
            
        except Exception as e:
            self.logger.error(f"Errore nel calcolo Bollinger Bands: {e}")
            return df
    
    def calculate_macd(self, df: pd.DataFrame,
                      price_col: str = "close") -> pd.DataFrame:
        """
        Calcola MACD (Moving Average Convergence Divergence)
        
        Args:
            df: DataFrame con dati OHLC
            price_col: Colonna prezzo da utilizzare
            
        Returns:
            DataFrame con colonne MACD aggiunte
        """
        try:
            df_result = df.copy()
            
            if price_col not in df.columns:
                self.logger.error(f"Colonna {price_col} non trovata")
                return df_result
            
            fast_period, slow_period, signal_period = self.macd_params
            
            # Calcola EMA
            ema_fast = df[price_col].ewm(span=fast_period).mean()
            ema_slow = df[price_col].ewm(span=slow_period).mean()
            
            # MACD line
            df_result["macd"] = ema_fast - ema_slow
            
            # Signal line
            df_result["macd_signal"] = df_result["macd"].ewm(span=signal_period).mean()
            
            # Histogram
            df_result["macd_histogram"] = df_result["macd"] - df_result["macd_signal"]
            
            self.logger.debug(f"MACD calcolato: {fast_period}/{slow_period}/{signal_period}")
            return df_result
            
        except Exception as e:
            self.logger.error(f"Errore nel calcolo MACD: {e}")
            return df
    
    def calculate_volatility(self, df: pd.DataFrame,
                           price_col: str = "close",
                           window: int = 20) -> pd.DataFrame:
        """
        Calcola volatilità storica
        
        Args:
            df: DataFrame con dati OHLC
            price_col: Colonna prezzo da utilizzare
            window: Finestra per calcolo volatilità
            
        Returns:
            DataFrame con colonna volatilità aggiunta
        """
        try:
            df_result = df.copy()
            
            if price_col not in df.columns:
                self.logger.error(f"Colonna {price_col} non trovata")
                return df_result
            
            # Calcola rendimenti logaritmici
            returns = np.log(df[price_col] / df[price_col].shift(1))
            
            # Volatilità come deviazione standard rolling
            df_result["volatility"] = returns.rolling(window=window).std() * np.sqrt(252)  # Annualizzata
            
            self.logger.debug(f"Volatilità calcolata con finestra {window}")
            return df_result
            
        except Exception as e:
            self.logger.error(f"Errore nel calcolo volatilità: {e}")
            return df
    
    def calculate_price_changes(self, df: pd.DataFrame,
                              price_col: str = "close") -> pd.DataFrame:
        """
        Calcola cambiamenti di prezzo e rendimenti
        
        Args:
            df: DataFrame con dati OHLC
            price_col: Colonna prezzo da utilizzare
            
        Returns:
            DataFrame con colonne cambiamenti aggiunte
        """
        try:
            df_result = df.copy()
            
            if price_col not in df.columns:
                self.logger.error(f"Colonna {price_col} non trovata")
                return df_result
            
            # Cambiamenti assoluti
            df_result["price_change"] = df[price_col].diff()
            df_result["price_change_pct"] = df[price_col].pct_change() * 100

            # Rendimenti logaritmici
            df_result["log_return"] = np.log(df[price_col] / df[price_col].shift(1))

            # Session-aware (2026-07-24): the first bar after a session gap must not
            # book the overnight/weekend jump as a 1-minute return (pre-fix: median
            # |ret| 18x inflated at SPY opens; the shock then decays through every EWM
            # feature). Neutralized to 0 = "no intra-session move" — inputs fixed, no
            # indicator reset. Gold gap-filled feed: mask never fires (proven no-op).
            _gap_mask = self._session_start_mask(df_result)
            if bool(_gap_mask.any()):
                df_result.loc[_gap_mask, ["price_change", "price_change_pct", "log_return"]] = 0.0
            
            # Range giornaliero (se abbiamo high/low)
            if "high" in df.columns and "low" in df.columns:
                df_result["daily_range"] = df["high"] - df["low"]
                df_result["daily_range_pct"] = (df_result["daily_range"] / df[price_col]) * 100
            
            self.logger.debug("Cambiamenti di prezzo calcolati")
            return df_result
            
        except Exception as e:
            self.logger.error(f"Errore nel calcolo cambiamenti prezzo: {e}")
            return df
    
    def calculate_atr(self, df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
        """
        Calcola Average True Range (ATR) e ATR%
        
        Args:
            df: DataFrame con dati OHLC
            period: Periodo per il calcolo ATR
            
        Returns:
            DataFrame con colonne ATR e ATR% aggiunte
        """
        try:
            df_result = df.copy()
            
            # Verifica colonne necessarie
            required = ['high', 'low', 'close']
            if not all(col in df.columns for col in required):
                self.logger.error(f"Colonne mancanti per ATR: {required}")
                return df_result
            
            # True Range — session-aware (2026-07-24): on the first bar after a session
            # gap the prev-close terms reference the PREVIOUS session and inject the
            # overnight jump into TR (pre-fix: TR 12x median at SPY opens, ATR 2x for
            # the first ~14 bars of every day → SL/TP brackets systematically wrong at
            # the open). Masked to NaN → max() falls back to high-low for that bar.
            high_low = df['high'] - df['low']
            high_close = np.abs(df['high'] - df['close'].shift())
            low_close = np.abs(df['low'] - df['close'].shift())
            _gap_mask = self._session_start_mask(df)
            if bool(_gap_mask.any()):
                high_close = high_close.mask(_gap_mask)
                low_close = low_close.mask(_gap_mask)

            true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
            
            # ATR come media mobile del True Range
            df_result['atr'] = true_range.rolling(window=period).mean()
            
            # ATR% (volatilità relativa)
            df_result['atr_pct'] = (df_result['atr'] / df['close']) * 100
            
            self.logger.debug(f"ATR calcolato con periodo {period}")
            return df_result
            
        except Exception as e:
            self.logger.error(f"Errore nel calcolo ATR: {e}")
            return df
    
    def calculate_adx(self, df: pd.DataFrame, period: int = 14) -> pd.DataFrame:
        """
        Calcola Average Directional Index (ADX) con Wilder smoothing causale.
        
        Args:
            df: DataFrame con dati OHLC
            period: Periodo per il calcolo ADX
            
        Returns:
            DataFrame con colonne ADX, +DI, -DI aggiunte
        """
        try:
            df_result = df.copy()
            
            # Verifica colonne necessarie
            required = ['high', 'low', 'close']
            if not all(col in df.columns for col in required):
                self.logger.error(f"Colonne mancanti per ADX: {required}")
                return df_result
            
            # Calcola +DM e -DM
            high_diff = df['high'].diff()
            low_diff = -df['low'].diff()
            
            plus_dm = high_diff.copy()
            plus_dm[(high_diff < low_diff) | (high_diff < 0)] = 0
            
            minus_dm = low_diff.copy()
            minus_dm[(low_diff < high_diff) | (low_diff < 0)] = 0
            
            # Calcola ATR se non esiste già
            if 'atr' not in df_result.columns:
                df_result = self.calculate_atr(df_result, period)
            
            # Wilder smoothing (ewm alpha=1/period) — causale, no look-ahead
            alpha = 1.0 / period
            smoothed_plus_dm = plus_dm.ewm(alpha=alpha, adjust=False).mean()
            smoothed_minus_dm = minus_dm.ewm(alpha=alpha, adjust=False).mean()

            # Calcola +DI e -DI
            # 2026-08-05 — ATR NULLO: su barre perfettamente piatte l'ATR vale 0 e la
            # divisione produceva INFINITI, che entravano fra le 34 feature curate.
            # Misurati: 27 (gold_mgc 202507), 91 (gold_mgc 202604), **1139 (btc 202507)**.
            # Non esplodevano — `lstm_model.py:1572` azzera i non-finiti nei batch — ma
            # passavano per lo scaler, e il `dropna` di `lstm_model.py:785` toglie righe
            # dal MEZZO della serie: la segmentazione spezza solo sui gap > 2h, quindi un
            # buco di pochi minuti non viene visto e le finestre da 60 barre si saldano
            # scavalcandolo (supervisione su sequenze che non esistono).
            # Un ATR nullo significa "nessun movimento": il DI non e' definito, e NaN lo
            # dice onestamente. Infinito no: mente, e sopravvive fino al modello.
            # Riempire con NaN sposterebbe soltanto il difetto: il `dropna` a monte
            # toglierebbe quelle righe dal MEZZO della serie e le finestre da 60 barre
            # si salderebbero lo stesso. ATR nullo significa "nessun movimento", quindi
            # **nessuna forza direzionale**: zero e' la lettura semanticamente corretta,
            # e mantiene la riga — la continuita' temporale conta piu' del valore.
            _atr_safe = df_result['atr'].replace(0, np.nan)
            plus_di = (100 * (smoothed_plus_dm / _atr_safe)).fillna(0.0)
            minus_di = (100 * (smoothed_minus_dm / _atr_safe)).fillna(0.0)

            # DX: se entrambi i DI sono nulli non c'e' direzione da misurare -> 0
            _di_sum = (plus_di + minus_di).replace(0, np.nan)
            dx = (100 * np.abs(plus_di - minus_di) / _di_sum).fillna(0.0)
            
            # ADX: Wilder smoothing di DX
            df_result['adx'] = dx.ewm(alpha=alpha, adjust=False).mean()
            df_result['plus_di'] = plus_di
            df_result['minus_di'] = minus_di
            
            self.logger.debug(f"ADX calcolato con periodo {period} (Wilder smoothing)")
            return df_result
            
        except Exception as e:
            self.logger.error(f"Errore nel calcolo ADX: {e}")
            return df
    
    def calculate_regime_features(self, df: pd.DataFrame, atr_period: int = 14) -> pd.DataFrame:
        """
        Calcola feature specifiche per il riconoscimento del regime di mercato
        
        Args:
            df: DataFrame con dati OHLC
            atr_period: Periodo per il calcolo ATR
            
        Returns:
            DataFrame con feature regime-aware aggiunte
        """
        try:
            df_result = df.copy()
            
            # Verifica colonne necessarie
            required = ['high', 'low', 'close']
            if not all(col in df.columns for col in required):
                self.logger.error(f"Colonne mancanti per regime features: {required}")
                return df_result
            
            # Calcola ATR se non esiste già
            if 'atr' not in df_result.columns or 'atr_pct' not in df_result.columns:
                df_result = self.calculate_atr(df_result, atr_period)
            
            # Range_ratio = (high - low) / close
            df_result['range_ratio'] = (df['high'] - df['low']) / df['close']
            
            # Volatility_shift = ATR% / SMA(ATR%, 20). SMA a zero = venti minuti
            # perfettamente piatti: stato reale, non dato mancante. Valore neutro 1,0
            # (volatilita' pari alla propria media). Stessa ragione di bb_percent:
            # il NaN finiva nel dropna silenzioso e saldava le finestre. (2026-07-28)
            # No-op su gold: zero barre piatte, la SMA non e' mai zero.
            atr_sma = df_result['atr_pct'].rolling(window=20).mean()
            df_result['volatility_shift'] = np.where(
                atr_sma.to_numpy(dtype=float) != 0,
                self._safe_div(df_result['atr_pct'].to_numpy(dtype=float),
                               atr_sma.to_numpy(dtype=float), default=1.0),
                1.0,
            )
            df_result.loc[atr_sma.isna(), 'volatility_shift'] = np.nan
            
            # Volume change ratio (se disponibile)
            if 'volume' in df.columns:
                volume_sma = df['volume'].rolling(window=20).mean()
                df_result['volume_change_ratio'] = df['volume'] / volume_sma
            
            self.logger.debug("Regime features calcolate")
            return df_result
            
        except Exception as e:
            self.logger.error(f"Errore nel calcolo regime features: {e}")
            return df
    
    def calculate_all_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calcola tutti gli indicatori tecnici
        
        Args:
            df: DataFrame con dati OHLC
            
        Returns:
            DataFrame con tutte le feature aggiunte
        """
        try:
            result_df = df.copy()
            
            # Verifica colonne minime
            required_columns = ["close"]
            missing_cols = [col for col in required_columns if col not in df.columns]
            if missing_cols:
                self.logger.error(f"Colonne mancanti: {missing_cols}")
                return result_df
            
            # Calcola tutti gli indicatori
            result_df = self.calculate_moving_averages(result_df)
            result_df = self.calculate_rsi(result_df)
            result_df = self.calculate_bollinger_bands(result_df)
            result_df = self.calculate_macd(result_df)
            result_df = self.calculate_volatility(result_df)
            result_df = self.calculate_price_changes(result_df)
            
            # Aggiungi feature regime-aware per migliorare generalizzazione
            result_df = self.calculate_atr(result_df)
            result_df = self.calculate_adx(result_df)

            # ✅ Legacy indicators (28-feature set support)
            result_df = self.calculate_stochastic(result_df)
            result_df = self.calculate_cci(result_df)
            result_df = self.calculate_williams_r(result_df)
            result_df = self.calculate_roc(result_df)
            result_df = self.calculate_momentum(result_df)
            result_df = self.calculate_obv(result_df)
            result_df = self.calculate_vwap(result_df)
            result_df = self.calculate_regime_features(result_df)
            
            # Aggiungi features derivate richieste dal modello GBM
            try:
                # ma_200 (media mobile lunga)
                if 'ma_200' not in result_df.columns and 'close' in result_df.columns:
                    result_df['ma_200'] = result_df['close'].rolling(window=200).mean()
                
                # rsi_ma (media mobile dell'RSI)
                if 'rsi_ma' not in result_df.columns and 'rsi' in result_df.columns:
                    result_df['rsi_ma'] = result_df['rsi'].rolling(window=14).mean()
                
                # bb_width (larghezza Bollinger Bands)
                if self._col_missing_or_all_nan(result_df, 'bb_width'):
                    if all(c in result_df.columns for c in ['bb_upper', 'bb_lower']):
                        result_df['bb_width'] = result_df['bb_upper'] - result_df['bb_lower']
                
                # rsi14 - alias per rsi (CORE12 standard)
                if 'rsi14' not in result_df.columns and 'rsi' in result_df.columns:
                    result_df['rsi14'] = result_df['rsi']
                
                # price_norm - normalized close price (CORE12 standard)
                if 'price_norm' not in result_df.columns and 'close' in result_df.columns:
                    # Normalize close price using rolling window
                    window = 100  # lookback window for normalization
                    rolling_min = result_df['close'].rolling(window=window, min_periods=1).min()
                    rolling_max = result_df['close'].rolling(window=window, min_periods=1).max()
                    price_range = rolling_max - rolling_min
                    # Avoid division by zero
                    price_range = price_range.replace(0, 1)
                    result_df['price_norm'] = (result_df['close'] - rolling_min) / price_range
                
                # macd_hist (istogramma MACD) - alias per macd_histogram
                if self._col_missing_or_all_nan(result_df, 'macd_hist'):
                    if all(c in result_df.columns for c in ['macd', 'macd_signal']):
                        result_df['macd_hist'] = result_df['macd'] - result_df['macd_signal']
                    elif 'macd_histogram' in result_df.columns:
                        result_df['macd_hist'] = result_df['macd_histogram']
                
                # volume_ma (media mobile del volume)
                if 'volume_ma' not in result_df.columns and 'volume' in result_df.columns:
                    result_df['volume_ma'] = result_df['volume'].rolling(window=20).mean()
                
            except Exception as e:
                self.logger.warning(f"Errore calcolo features derivate GBM: {e}")
            
            # ✅ META FEATURES per GBM (proxy predictions senza modello meta)
            # Queste sono backward-looking quindi OK in feature engineering
            try:
                # 1. Meta prediction probabilities (proxy se non abbiamo meta model)
                if 'meta_prob_buy' not in result_df.columns:
                    # Proxy: RSI + trend strength
                    result_df['meta_prob_buy'] = 0.0
                    if 'rsi' in result_df.columns and 'trend_strength' in result_df.columns:
                        rsi_norm = (result_df['rsi'] - 30) / 40  # normalize 30-70 → 0-1
                        trend_norm = (result_df['trend_strength'] + 1) / 2  # normalize -1,1 → 0-1
                        result_df['meta_prob_buy'] = (rsi_norm * 0.5 + trend_norm * 0.5).clip(0, 1)
                
                if 'meta_prob_sell' not in result_df.columns:
                    if 'meta_prob_buy' in result_df.columns:
                        result_df['meta_prob_sell'] = 1.0 - result_df['meta_prob_buy']
                    else:
                        result_df['meta_prob_sell'] = 0.0
                
                if 'meta_prob_hold' not in result_df.columns:
                    # Hold quando prob buy/sell sono entrambe basse
                    if 'meta_prob_buy' in result_df.columns and 'meta_prob_sell' in result_df.columns:
                        result_df['meta_prob_hold'] = 1.0 - (result_df['meta_prob_buy'] + result_df['meta_prob_sell']).clip(0, 1)
                    else:
                        result_df['meta_prob_hold'] = 0.5
                
                # ❌ REMOVED: pivot_direction_prob_* (moved to labelling - requires is_min/is_max)
                # ❌ REMOVED: pivot_direction (moved to labelling - derives from pivot_direction_prob_*)
                # These are LABELS, not features - they look forward and depend on future pivots
                
                # 2. Next pivot predictions (estimate using ATR - NO actual pivot labels)
                if 'next_pivot_pct_move' not in result_df.columns:
                    # Stima del % move al prossimo pivot usando volatility
                    result_df['next_pivot_pct_move'] = 0.0
                    if 'volatility' in result_df.columns and 'atr_pct' in result_df.columns:
                        # Proxy: 2x ATR% come stima del move al pivot
                        result_df['next_pivot_pct_move'] = (result_df['atr_pct'] * 2.0).fillna(0)
                
                if 'next_pivot_price_delta' not in result_df.columns:
                    # Delta assoluto al prossimo pivot
                    result_df['next_pivot_price_delta'] = 0.0
                    if 'close' in result_df.columns and 'next_pivot_pct_move' in result_df.columns:
                        result_df['next_pivot_price_delta'] = result_df['close'] * (result_df['next_pivot_pct_move'] / 100.0)
                
                # 3. Volatility regime (low/normal/high) - backward-looking
                if 'volatility_regime' not in result_df.columns:
                    result_df['volatility_regime'] = 1  # default: normal
                    if 'volatility' in result_df.columns:
                        vol_q33 = result_df['volatility'].quantile(0.33)
                        vol_q67 = result_df['volatility'].quantile(0.67)
                        result_df['volatility_regime'] = 1  # normal
                        result_df.loc[result_df['volatility'] <= vol_q33, 'volatility_regime'] = 0  # low
                        result_df.loc[result_df['volatility'] >= vol_q67, 'volatility_regime'] = 2  # high
                
                self.logger.info("✅ Added meta features (meta_prob_*, next_pivot_estimate_*, volatility_regime)")
                
            except Exception as e:
                self.logger.error(f"❌ Failed to calculate meta features: {e}")
            
            # ============================================================
            # ✅ PRICE-INVARIANT NORMALIZED FEATURES (anti-drift, OOS-safe)
            # These features are dimensionless / relative so the model works
            # regardless of the absolute price level (e.g. 3800 IS vs 4500 OOS)
            # ============================================================
            try:
                close = result_df['close']

                # 1. MA distance as % of price → replaces absolute ma_N in LSTM input
                for period in self.ma_periods + [200]:
                    col_ma = f'ma_{period}'
                    col_dist = f'ma_{period}_dist_pct'
                    if col_ma in result_df.columns and col_dist not in result_df.columns:
                        result_df[col_dist] = self._safe_div(
                            (close - result_df[col_ma]).to_numpy(dtype=float),
                            close.to_numpy(dtype=float),
                            default=0.0
                        ) * 100.0  # in %

                # 2. Bollinger Band width as % of price (replace absolute bb_upper/lower/middle)
                if 'bb_upper' in result_df.columns and 'bb_lower' in result_df.columns:
                    if 'bb_width_pct' not in result_df.columns:
                        bb_width = result_df['bb_upper'] - result_df['bb_lower']
                        result_df['bb_width_pct'] = self._safe_div(
                            bb_width.to_numpy(dtype=float),
                            close.to_numpy(dtype=float),
                            default=0.0
                        ) * 100.0
                    # bb_percent already exists (0-1 range), just ensure it's present

                # 3. MACD / ATR normalization (MACD is in price-diff units → normalize by ATR)
                if 'atr' in result_df.columns:
                    atr_arr = result_df['atr'].to_numpy(dtype=float)
                    for src_col, norm_col in [
                        ('macd', 'macd_norm'),
                        ('macd_signal', 'macd_signal_norm'),
                        ('macd_histogram', 'macd_hist_norm'),
                        ('macd_hist', 'macd_hist_atr'),
                    ]:
                        if src_col in result_df.columns and norm_col not in result_df.columns:
                            result_df[norm_col] = self._safe_div(
                                result_df[src_col].to_numpy(dtype=float),
                                atr_arr,
                                default=0.0
                            )
                    # Momentum / absolute price-diff features → ATR normalized
                    for src_col, norm_col in [
                        ('momentum', 'momentum_atr'),
                        ('price_change', 'price_change_atr'),
                    ]:
                        if src_col in result_df.columns and norm_col not in result_df.columns:
                            result_df[norm_col] = self._safe_div(
                                result_df[src_col].to_numpy(dtype=float),
                                atr_arr,
                                default=0.0
                            )

                # 4. VWAP distance as % of price (replace absolute vwap)
                if 'vwap' in result_df.columns and 'vwap_dist_pct' not in result_df.columns:
                    result_df['vwap_dist_pct'] = self._safe_div(
                        (close - result_df['vwap']).to_numpy(dtype=float),
                        close.to_numpy(dtype=float),
                        default=0.0
                    ) * 100.0

                # 5. Intrabar range (high-low) normalized
                if 'high' in result_df.columns and 'low' in result_df.columns:
                    if 'high_dist_pct' not in result_df.columns:
                        result_df['high_dist_pct'] = self._safe_div(
                            (result_df['high'] - close).to_numpy(dtype=float),
                            close.to_numpy(dtype=float),
                            default=0.0
                        ) * 100.0
                    if 'low_dist_pct' not in result_df.columns:
                        result_df['low_dist_pct'] = self._safe_div(
                            (close - result_df['low']).to_numpy(dtype=float),
                            close.to_numpy(dtype=float),
                            default=0.0
                        ) * 100.0

                # 6. Rolling ATR percentile rank (volatility regime, 0-1, price-invariant)
                if 'atr' in result_df.columns and 'atr_percentile_52w' not in result_df.columns:
                    window_52w = 52 * 5 * 24  # ≈52 weeks × 5 days × 24h (for 1h bars)
                    # rank = fraction of values in rolling window below current value
                    atr_s = result_df['atr'].copy()
                    result_df['atr_percentile_52w'] = (
                        atr_s.rolling(window=min(window_52w, len(atr_s)), min_periods=50)
                        .apply(lambda x: float(np.sum(x[:-1] <= x[-1])) / max(len(x) - 1, 1), raw=True)
                    )

                # 7. Log volume relative to rolling median (replace raw volume / obv)
                # Gracefully handles zero-volume markets (gold spot/forex)
                if 'volume' in result_df.columns and 'volume_rel_log' not in result_df.columns:
                    vol = result_df['volume']
                    vol_nonzero = vol.replace(0, np.nan)
                    non_zero_count = vol_nonzero.notna().sum()
                    if non_zero_count > 20:
                        vol_med = vol_nonzero.rolling(window=200, min_periods=20).median().replace(0, np.nan)
                        # Il NUMERATORE è il volume grezzo, non `vol_nonzero` (fix 2026-07-28).
                        # `vol_nonzero` serve solo a non far entrare gli zeri nella MEDIANA.
                        # Usandolo anche al numeratore, una barra a volume 0 dava NaN
                        # (`default=1.0` di _safe_div scatta sul denominatore, non sul
                        # numeratore) e finiva nel `dropna()` silenzioso del dataset builder
                        # LSTM, la cui guardia di segmento spezza solo sui gap > 2h: un buco
                        # di un minuto restava invisibile e le finestre da 60 barre si
                        # saldavano scavalcandolo. Misurato su MGC: 4.129 righe su 1.512.247.
                        # Col volume grezzo una barra vuota vale ratio 0 → log1p(0) = 0, cioè
                        # "partecipazione nulla", che è il valore semanticamente corretto.
                        # Verificato: dove la formula precedente era definita il risultato è
                        # IDENTICO (max|diff| = 0 su 115.590 righe). Su un asset senza volume
                        # (gold spot) questo ramo non viene mai raggiunto → no-op.
                        vol_ratio = self._safe_div(vol.to_numpy(dtype=float), vol_med.to_numpy(dtype=float), default=1.0)
                        result_df['volume_rel_log'] = np.log1p(np.clip(vol_ratio, 0, 100))
                    else:
                        # No real volume data available — fill with 0 (= neutral)
                        result_df['volume_rel_log'] = 0.0

                self.logger.info("✅ Added price-invariant normalized features (ma_N_dist_pct, macd_norm, vwap_dist_pct, bb_width_pct, atr_percentile_52w, volume_rel_log)")
            except Exception as e:
                self.logger.warning(f"⚠️  Price-invariant feature normalization partial failure: {e}")


            # Conta le feature aggiunte
            original_cols = len(df.columns)
            new_cols = len(result_df.columns)
            added_features = new_cols - original_cols

            self.logger.info(f"Feature engineering completato: {added_features} nuove feature aggiunte")
            return result_df
            
        except Exception as e:
            self.logger.error(f"Errore nel calcolo completo feature: {e}")
            return df
    
    def normalize_features(self, df: pd.DataFrame,
                          feature_columns: List[str] = None) -> Tuple[pd.DataFrame, Dict]:
        """
        Normalizza le feature usando MinMaxScaler
        
        Args:
            df: DataFrame con feature
            feature_columns: Lista colonne da normalizzare (None = auto-detect)
            
        Returns:
            Tuple (DataFrame normalizzato, dict scalers)
        """
        try:
            from sklearn.preprocessing import MinMaxScaler
            
            df_result = df.copy()
            scalers = {}
            
            # Auto-detect feature columns se non specificate
            if feature_columns is None:
                # Considera tutte le colonne numeriche eccetto timestamp
                numeric_columns = df.select_dtypes(include=[np.number]).columns.tolist()
                exclude_columns = ["timestamp"]
                feature_columns = [col for col in numeric_columns if col not in exclude_columns]
            
            # Normalizza ogni feature
            for col in feature_columns:
                if col in df.columns:
                    scaler = MinMaxScaler()
                    df_result[col] = scaler.fit_transform(df[[col]])
                    scalers[col] = scaler
            
            self.logger.info(f"Normalizzate {len(feature_columns)} feature")
            return df_result, scalers
            
        except Exception as e:
            self.logger.error(f"Errore nella normalizzazione: {e}")
            return df, {}
    
    def get_feature_importance(self, df: pd.DataFrame,
                             target_col: str = "close") -> Dict[str, float]:
        """
        Calcola importanza delle feature usando correlazione
        
        Args:
            df: DataFrame con feature
            target_col: Colonna target
            
        Returns:
            Dizionario con importanza feature
        """
        try:
            if target_col not in df.columns:
                self.logger.error(f"Target column {target_col} non trovata")
                return {}
            
            # Calcola correlazione con target
            numeric_df = df.select_dtypes(include=[np.number])
            correlations = numeric_df.corr()[target_col].abs().sort_values(ascending=False)
            
            # Rimuovi il target stesso
            if target_col in correlations:
                correlations = correlations.drop(target_col)
            
            importance_dict = correlations.to_dict()
            
            self.logger.info(f"Calcolata importanza per {len(importance_dict)} feature")
            return importance_dict
            
        except Exception as e:
            self.logger.error(f"Errore nel calcolo importanza feature: {e}")
            return {}
    
    def calculate_local_extremes(self, df, extremes_config=None):
        """
        Calcola punti di massimo e minimo locali
        
        Args:
            df: DataFrame con i dati OHLC
            extremes_config: Configurazione per il calcolo degli estremi
            
        Returns:
            DataFrame con colonne is_max, is_min, reversal_strength aggiunte
        """
        try:
            # Configurazione di default se non fornita
            if extremes_config is None:
                extremes_config = {
                    'analysis_window_size': 20,
                    'min_distance_between_extremes': 5,
                    'threshold_percentage': 0.15
                }
            
            window_size = extremes_config.get('analysis_window_size', 20)
            min_distance = extremes_config.get('min_distance_between_extremes', 5)
            threshold_pct = extremes_config.get('threshold_percentage', 0.15)
            
            print(f"🔺🔻 FeatureEngineer: Calcolo estremi locali")
            print(f"📊 Parametri: window={window_size}, distance={min_distance}, threshold={threshold_pct}%")
            
            # Inizializza colonne
            df['is_max'] = 0
            df['is_min'] = 0
            df['reversal_strength'] = 0.0
            
            if len(df) < window_size:
                print("⚠️ Dati insufficienti per calcolo estremi")
                return df
            
            # Calcola rolling max/min
            rolling_max = df['high'].rolling(window=window_size, center=True).max()
            rolling_min = df['low'].rolling(window=window_size, center=True).min()
            
            # Trova punti dove prezzo è al massimo/minimo del rolling window
            potential_max = df['high'] == rolling_max
            potential_min = df['low'] == rolling_min
            
            # Applica soglia percentuale per filtrare piccole oscillazioni
            price_range = df['high'].rolling(window=window_size).max() - df['low'].rolling(window=window_size).min()
            threshold_value = price_range * (threshold_pct / 100)
            
            max_points = []
            min_points = []
            
            # Filtra massimi locali con distanza minima
            for i in range(len(df)):
                if potential_max.iloc[i] and not pd.isna(rolling_max.iloc[i]):
                    # Verifica che non ci siano altri massimi troppo vicini
                    too_close = any(abs(i - prev_max) < min_distance for prev_max in max_points)
                    
                    if not too_close and not pd.isna(threshold_value.iloc[i]):
                        # Verifica che sia un vero picco significativo
                        current_high = df['high'].iloc[i]
                        local_avg = df['high'].iloc[max(0, i-window_size//2):i+window_size//2+1].mean()
                        
                        if current_high - local_avg >= threshold_value.iloc[i]:
                            max_points.append(i)
                            df.iloc[i, df.columns.get_loc('is_max')] = 1
                            
                            # Calcola forza di reversione
                            prominence = (current_high - local_avg) / local_avg * 100
                            df.iloc[i, df.columns.get_loc('reversal_strength')] = min(prominence, 10.0)
            
            # Filtra minimi locali con distanza minima
            for i in range(len(df)):
                if potential_min.iloc[i] and not pd.isna(rolling_min.iloc[i]):
                    # Verifica che non ci siano altri minimi troppo vicini
                    too_close = any(abs(i - prev_min) < min_distance for prev_min in min_points)
                    
                    if not too_close and not pd.isna(threshold_value.iloc[i]):
                        # Verifica che sia un vero valle significativo
                        current_low = df['low'].iloc[i]
                        local_avg = df['low'].iloc[max(0, i-window_size//2):i+window_size//2+1].mean()
                        
                        if local_avg - current_low >= threshold_value.iloc[i]:
                            min_points.append(i)
                            df.iloc[i, df.columns.get_loc('is_min')] = 1
                            
                            # Calcola forza di reversione
                            prominence = (local_avg - current_low) / local_avg * 100
                            df.iloc[i, df.columns.get_loc('reversal_strength')] = min(prominence, 10.0)
            
            print(f"🔺 Trovati {len(max_points)} massimi locali")
            print(f"🔻 Trovati {len(min_points)} minimi locali")
            
            return df
            
        except Exception as e:
            print(f"❌ Errore calcolo estremi locali in FeatureEngineer: {e}")
            # Fallback: imposta valori zero
            df['is_max'] = 0
            df['is_min'] = 0
            df['reversal_strength'] = 0.0
            return df