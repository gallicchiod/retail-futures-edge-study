"""
Post-processing per segnali GBM: garantisce MIN/MAX consecutivi e bilanciati.

Logica:
- GBM predice classi raw (0=FLAT, 1=MIN, 2=MAX) = tipo del *prossimo* pivot.
- Questo modulo forza alternanza: MIN → MAX → MIN → MAX
- Filtra segnali doppi (MIN→MIN diventa MIN→skip→MAX)
- Applica threshold di confidence
- Genera segnali trading puliti: BUY/SELL/HOLD con azione configurabile.
    Importante: se gbm_signal indica il *prossimo* pivot (come in `algorithm/gbm/gbm_model.py`),
    allora l'azione corretta è tipicamente invertita: MIN in arrivo → SELL ora, MAX in arrivo → BUY ora.
"""

import pandas as pd
import numpy as np
from typing import Dict, Any
import logging
import random

logger = logging.getLogger(__name__)


class PivotPostProcessor:
    """
    Post-processa predizioni GBM per garantire segnali alternati e bilanciati.
    """
    
    def __init__(self, config: Dict[str, Any], override_params: Dict[str, Any] = None):
        """
        Args:
            config: Configurazione sistema
            override_params: Parametri da sweep che sovrascrivono config (opzionale)
        """
        self.config = config
        
        # Parametri da config (base)
        strategy_cfg = config.get('strategy', {})
        self.min_confidence = strategy_cfg.get('min_confidence', 0.55)
        # Optional per-action confidence thresholds (if not set, falls back to `min_confidence`).
        # These thresholds are applied to the *action* emitted by this postprocessor
        # (BUY/SELL), not directly to pivot classes.
        self.min_confidence_buy = strategy_cfg.get('min_confidence_buy', None)
        self.min_confidence_sell = strategy_cfg.get('min_confidence_sell', None)
        self.min_bars_between = strategy_cfg.get('min_bars_between_signals', 10)
        self.require_alternation = strategy_cfg.get('require_alternation', True)
        self.lstm_confidence_filter = strategy_cfg.get('lstm_confidence_filter', 0.5)
        self.use_lstm_filter = bool(strategy_cfg.get('use_lstm_filter', False))
        self.use_simple_balance = bool(strategy_cfg.get('use_simple_balance', True))
        # Action semantics:
        # - 'buy_on_min': BUY when pivot_type == MIN, SELL when pivot_type == MAX
        # - 'buy_on_max': BUY when pivot_type == MAX, SELL when pivot_type == MIN
        # Default aligns with GBM meaning "next pivot type" -> action is inverted.
        self.pivot_action_mode = str(strategy_cfg.get('pivot_action_mode', 'buy_on_max')).strip().lower()
        
        # Override da sweep (se presente)
        if override_params:
            if 'min_confidence' in override_params:
                self.min_confidence = override_params['min_confidence']
            if 'min_confidence_buy' in override_params:
                self.min_confidence_buy = override_params['min_confidence_buy']
            if 'min_confidence_sell' in override_params:
                self.min_confidence_sell = override_params['min_confidence_sell']
            if 'min_bars_between' in override_params:
                self.min_bars_between = override_params['min_bars_between']
            if 'require_alternation' in override_params:
                self.require_alternation = override_params['require_alternation']
            if 'lstm_confidence_filter' in override_params:
                self.lstm_confidence_filter = override_params['lstm_confidence_filter']
            if 'use_lstm_filter' in override_params:
                self.use_lstm_filter = bool(override_params['use_lstm_filter'])
            if 'pivot_action_mode' in override_params:
                self.pivot_action_mode = str(override_params['pivot_action_mode']).strip().lower()
            if 'use_simple_balance' in override_params:
                self.use_simple_balance = bool(override_params['use_simple_balance'])
        
        logger.info(
            f"[PivotPostProcessor] Init: min_conf={self.min_confidence:.2%}, "
            f"min_bars={self.min_bars_between}, alternation={self.require_alternation}, "
            f"action_mode={self.pivot_action_mode}"
        )

    def _effective_min_conf(self, action: str) -> float:
        """Return the effective confidence threshold for a given action ('BUY'/'SELL')."""
        base = float(self.min_confidence or 0.0)
        a = (action or '').strip().upper()
        if a == 'BUY' and self.min_confidence_buy is not None:
            try:
                return float(self.min_confidence_buy)
            except Exception:
                return base
        if a == 'SELL' and self.min_confidence_sell is not None:
            try:
                return float(self.min_confidence_sell)
            except Exception:
                return base
        return base
    
    def _simple_balance(self, df: pd.DataFrame, max_signals_per_type: int = None) -> pd.DataFrame:
        """
        Bilanciamento SEMPLICE: prende top N BUY e top N SELL per confidence.
        
        Args:
            max_signals_per_type: Se None, bilancia a min(n_buy, n_sell)
        
        Returns:
            DataFrame con segnali bilanciati
        """
        try:
            min_mask = df['pivot_type'] == 'MIN'
            max_mask = df['pivot_type'] == 'MAX'

            # Respect spacing filter (if present)
            spacing_ok = df['signal_spacing_ok'] if 'signal_spacing_ok' in df.columns else True

            # Respect confidence thresholds by action mapping
            mode = (self.pivot_action_mode or 'buy_on_max').lower()
            if mode not in ('buy_on_min', 'buy_on_max'):
                mode = 'buy_on_max'
            buy_pivot = 'MIN' if mode == 'buy_on_min' else 'MAX'
            sell_pivot = 'MAX' if mode == 'buy_on_min' else 'MIN'
            buy_th = self._effective_min_conf('BUY')
            sell_th = self._effective_min_conf('SELL')

            conf = df['gbm_confidence'] if 'gbm_confidence' in df.columns else None
            if conf is not None:
                # Candidates that pass both spacing and per-action confidence
                min_mask = min_mask & (spacing_ok == True) & (
                    (conf >= buy_th) if (buy_pivot == 'MIN') else (conf >= sell_th)
                )
                max_mask = max_mask & (spacing_ok == True) & (
                    (conf >= buy_th) if (buy_pivot == 'MAX') else (conf >= sell_th)
                )
            else:
                min_mask = min_mask & (spacing_ok == True)
                max_mask = max_mask & (spacing_ok == True)
            
            n_min = min_mask.sum()
            n_max = max_mask.sum()
            
            if max_signals_per_type is None:
                # Auto-balance: usa il minore
                max_signals_per_type = min(n_min, n_max)
            
            # Prendi top N per confidence
            if 'gbm_confidence' in df.columns:
                # MIN: ordina per confidence, prendi top N
                min_indices = df[min_mask].index
                min_sorted = df.loc[min_indices].sort_values('gbm_confidence', ascending=False)
                keep_min = min_sorted.head(max_signals_per_type).index
                
                # MAX: stessa cosa
                max_indices = df[max_mask].index
                max_sorted = df.loc[max_indices].sort_values('gbm_confidence', ascending=False)
                keep_max = max_sorted.head(max_signals_per_type).index
                
                # Dropa tutti tranne i keeps
                drop_min = [i for i in min_indices if i not in keep_min]
                drop_max = [i for i in max_indices if i not in keep_max]
                
                df.loc[drop_min, 'pivot_type'] = 'NONE'
                df.loc[drop_max, 'pivot_type'] = 'NONE'
                
                logger.info(f"[PivotPostProcessor] Simple balance: kept {len(keep_min)} MIN, {len(keep_max)} MAX (balanced)")
            
            return df
            
        except Exception as e:
            logger.error(f"[PivotPostProcessor] Error in _simple_balance: {e}")
            return df
    
    def process(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Processa DataFrame con predizioni GBM per generare segnali puliti.
        
        Input columns required:
            - gbm_signal: classe predetta (0=FLAT, 1=MIN, 2=MAX)
            - gbm_confidence: confidence score [0-1]
        
        Output columns added:
            - strategy_signal: BUY / SELL / HOLD
            - strategy_confidence: confidence filtrata
            - pivot_type: MIN / MAX / NONE (tipo pivot rilevato)
            - signal_valid: True se segnale passa tutti i filtri
        
        Args:
            df: DataFrame con predizioni GBM
            
        Returns:
            DataFrame con colonne strategy aggiunte
        """
        try:
            if df is None or len(df) == 0:
                logger.warning("[PivotPostProcessor] DataFrame vuoto")
                return df
            
            # Check colonne richieste
            if 'gbm_signal' not in df.columns or 'gbm_confidence' not in df.columns:
                logger.error("[PivotPostProcessor] Colonne gbm_signal/gbm_confidence mancanti")
                # Aggiungi colonne vuote per non rompere pipeline
                df['strategy_signal'] = 'HOLD'
                df['strategy_confidence'] = 0.0
                df['pivot_type'] = 'NONE'
                df['signal_valid'] = False
                return df
            
            logger.info(f"[PivotPostProcessor] Processing {len(df)} rows...")
            
            # Copia per lavorare
            work = df.copy()

            # Difesa: se il DataFrame ha colonne duplicate (es. due 'gbm_signal'),
            # `work['gbm_signal']` può diventare un DataFrame e `.map({...})` fallisce.
            if work.columns.duplicated().any():
                work = work.loc[:, ~work.columns.duplicated()].copy()
            
            # 1. Mappa classi GBM a pivot type (tipo di prossimo pivot)
            gbm_sig = work['gbm_signal']
            if isinstance(gbm_sig, pd.DataFrame):
                gbm_sig = gbm_sig.iloc[:, 0]
            gbm_sig = pd.to_numeric(gbm_sig, errors='coerce').fillna(0).astype(int)
            work['pivot_type'] = gbm_sig.map({
                0: 'NONE',   # FLAT
                1: 'MIN',
                2: 'MAX'
            }).fillna('NONE')
            
            # 2. Applica threshold confidence GBM
            # Apply confidence threshold by ACTION (BUY/SELL) based on pivot_action_mode.
            mode = (self.pivot_action_mode or 'buy_on_max').lower()
            if mode not in ('buy_on_min', 'buy_on_max'):
                logger.warning(f"[PivotPostProcessor] Unknown pivot_action_mode='{mode}', defaulting to buy_on_max")
                mode = 'buy_on_max'
            buy_pivot = 'MIN' if mode == 'buy_on_min' else 'MAX'
            sell_pivot = 'MAX' if mode == 'buy_on_min' else 'MIN'
            buy_th = self._effective_min_conf('BUY')
            sell_th = self._effective_min_conf('SELL')

            conf = pd.to_numeric(work.get('gbm_confidence', 0.0), errors='coerce').fillna(0.0)
            conf_pass = (
                ((work['pivot_type'] == buy_pivot) & (conf >= buy_th)) |
                ((work['pivot_type'] == sell_pivot) & (conf >= sell_th))
            )
            work['conf_pass'] = conf_pass
            # Important: drop low-confidence pivots BEFORE spacing, so they don't block better signals.
            work.loc[~work['conf_pass'], 'pivot_type'] = 'NONE'
            
            # 2b. FILTRO ALLINEAMENTO LSTM: usa solo dove LSTM è confidente
            # Usa self.lstm_confidence_filter (può essere overridden da sweep)
            if self.use_lstm_filter and 'lstm_pivot_prob' in work.columns and self.lstm_confidence_filter > 0:
                # Filtra: tieni solo segnali GBM dove LSTM prevede pivot con alta prob
                lstm_mask = work['lstm_pivot_prob'] >= self.lstm_confidence_filter
                work.loc[~lstm_mask, 'pivot_type'] = 'NONE'
                n_filtered = (~lstm_mask).sum()
                logger.info(f"[PivotPostProcessor] LSTM filter: removed {n_filtered} signals (lstm_pivot_prob < {self.lstm_confidence_filter})")
            
            # 3. Filtra segnali troppo vicini PRIMA (altrimenti bilanciamento inutile)
            work = self._filter_close_signals(work)
            
            # 4. Bilanciamento strategia (DOPO spacing filter)
            use_simple_balance = bool(self.use_simple_balance)
            
            if use_simple_balance:
                # NUOVO: bilanciamento semplice per confidence (garantisce N_BUY = N_SELL)
                work = self._simple_balance(work)
            elif self.require_alternation:
                # LEGACY: alternanza forzata (può squilibrare)
                work = self._enforce_alternation(work)
            
            # 5. Genera segnali trading finali (azione configurabile)
            work['strategy_signal'] = 'HOLD'
            work['strategy_confidence'] = 0.0
            work['signal_valid'] = False

            # `buy_pivot`/`sell_pivot` already computed above.
            
            # Se simple_balance, NON applicare conf_pass (già bilanciato per confidence)
            use_conf_filter = not use_simple_balance
            
            # BUY su pivot_type selezionato
            if use_conf_filter:
                buy_mask = (work['pivot_type'] == buy_pivot) & work['conf_pass'] & work['signal_spacing_ok']
            else:
                # Even in simple-balance mode, spacing must still be respected.
                buy_mask = (work['pivot_type'] == buy_pivot) & work['signal_spacing_ok']
            
            work.loc[buy_mask, 'strategy_signal'] = 'BUY'
            work.loc[buy_mask, 'strategy_confidence'] = work.loc[buy_mask, 'gbm_confidence']
            work.loc[buy_mask, 'signal_valid'] = True
            
            # SELL su pivot_type selezionato
            if use_conf_filter:
                sell_mask = (work['pivot_type'] == sell_pivot) & work['conf_pass'] & work['signal_spacing_ok']
            else:
                # Even in simple-balance mode, spacing must still be respected.
                sell_mask = (work['pivot_type'] == sell_pivot) & work['signal_spacing_ok']
            
            work.loc[sell_mask, 'strategy_signal'] = 'SELL'
            work.loc[sell_mask, 'strategy_confidence'] = work.loc[sell_mask, 'gbm_confidence']
            work.loc[sell_mask, 'signal_valid'] = True
            
            # Stats
            n_buy = (work['strategy_signal'] == 'BUY').sum()
            n_sell = (work['strategy_signal'] == 'SELL').sum()
            n_hold = (work['strategy_signal'] == 'HOLD').sum()
            
            logger.info(f"[PivotPostProcessor] Generated signals: BUY={n_buy}, SELL={n_sell}, HOLD={n_hold}")
            logger.info(f"[PivotPostProcessor] Balance ratio: {min(n_buy, n_sell) / max(n_buy, n_sell, 1):.2%}")
            
            # Drop colonne temporanee
            work = work.drop(columns=['conf_pass', 'signal_spacing_ok'], errors='ignore')
            
            return work
            
        except Exception as e:
            logger.error(f"[PivotPostProcessor] Error in process: {e}", exc_info=True)
            # Fallback: aggiungi colonne vuote
            df['strategy_signal'] = 'HOLD'
            df['strategy_confidence'] = 0.0
            df['pivot_type'] = 'NONE'
            df['signal_valid'] = False
            return df
    
    def _enforce_alternation(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Forza alternanza MIN → MAX → MIN → MAX PERFETTA con bilanciamento.
        
        NUOVA LOGICA (ORDINE IMPORTANTE):
        1. BILANCIA PRIMA: se MIN > MAX, dropa i MIN meno confidenti PRIMA di alternanza
        2. POI rimuovi consecutivi: MIN→MIN diventa MIN→skip
        3. Garantisce sempre n_MIN ≈ n_MAX ± 1 E alternanza perfetta
        
        Modifica in-place la colonna 'pivot_type'.
        """
        try:
            logger.info("[PivotPostProcessor] Enforcing PERFECT MIN/MAX alternation + balance...")
            
            # STEP 1: BILANCIA PRIMA (raw counts)
            min_mask = df['pivot_type'] == 'MIN'
            max_mask = df['pivot_type'] == 'MAX'
            n_min = min_mask.sum()
            n_max = max_mask.sum()
            
            logger.info(f"[PivotPostProcessor] Raw counts: MIN={n_min}, MAX={n_max}")
            
            # Dropa eccessi PRIMA di alternanza
            if n_min > n_max + 1:
                # Troppi MIN → dropa i meno confidenti
                excess = n_min - n_max
                min_indices = df[min_mask].index.tolist()
                
                if 'gbm_confidence' in df.columns:
                    min_conf = df.loc[min_indices, 'gbm_confidence']
                    drop_indices = min_conf.nsmallest(excess).index
                else:
                    drop_indices = random.sample(min_indices, excess)
                
                df.loc[drop_indices, 'pivot_type'] = 'NONE'
                logger.info(f"[PivotPostProcessor] Pre-balanced: dropped {excess} excess MIN")
            
            elif n_max > n_min + 1:
                # Troppi MAX → dropa i meno confidenti
                excess = n_max - n_min
                max_indices = df[max_mask].index.tolist()
                
                if 'gbm_confidence' in df.columns:
                    max_conf = df.loc[max_indices, 'gbm_confidence']
                    drop_indices = max_conf.nsmallest(excess).index
                else:
                    drop_indices = random.sample(max_indices, excess)
                
                df.loc[drop_indices, 'pivot_type'] = 'NONE'
                logger.info(f"[PivotPostProcessor] Pre-balanced: dropped {excess} excess MAX")
            
            # STEP 2: Rimuovi consecutivi mantenendo quello con confidence massima nel gruppo
            pivot_mask = df['pivot_type'] != 'NONE'
            pivot_indices = df.index[pivot_mask].tolist()
            
            if len(pivot_indices) < 2:
                return df
            
            # Trova gruppi consecutivi di stesso tipo
            groups = []
            current_group = [pivot_indices[0]]
            current_type = df.loc[pivot_indices[0], 'pivot_type']
            
            for idx in pivot_indices[1:]:
                ptype = df.loc[idx, 'pivot_type']
                if ptype == current_type:
                    current_group.append(idx)
                else:
                    groups.append((current_type, current_group))
                    current_group = [idx]
                    current_type = ptype
            
            groups.append((current_type, current_group))
            
            # Per ogni gruppo con size>1, tiene solo quello con max confidence
            removed = 0
            for ptype, group_indices in groups:
                if len(group_indices) > 1:
                    # Trova quello con max confidence
                    if 'gbm_confidence' in df.columns:
                        confs = df.loc[group_indices, 'gbm_confidence']
                        best_idx = confs.idxmax()
                    else:
                        # Tiene il primo
                        best_idx = group_indices[0]
                    
                    # Dropa tutti gli altri
                    to_drop = [i for i in group_indices if i != best_idx]
                    df.loc[to_drop, 'pivot_type'] = 'NONE'
                    removed += len(to_drop)
            
            logger.info(f"[PivotPostProcessor] Removed {removed} consecutive duplicates (kept best confidence)")
            
            # Final count
            final_min = (df['pivot_type'] == 'MIN').sum()
            final_max = (df['pivot_type'] == 'MAX').sum()
            logger.info(f"[PivotPostProcessor] FINAL balance: MIN={final_min}, MAX={final_max}")
            
            return df
            
        except Exception as e:
            logger.error(f"[PivotPostProcessor] Error in _enforce_alternation: {e}")
            return df
    
    def _filter_close_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Filtra segnali troppo vicini nel tempo.
        
        Se due segnali sono distanti < min_bars_between, tiene solo il primo.
        
        Aggiunge colonna 'signal_spacing_ok' (bool).
        """
        try:
            logger.info(f"[PivotPostProcessor] Filtering signals closer than {self.min_bars_between} bars...")

            # NOTE: This is a hot path during Stage3 sweeps. Avoid per-row pandas writes.
            spacing_ok = np.ones(len(df), dtype=bool)

            # Trova posizioni dove pivot != NONE
            pivot_positions = np.flatnonzero((df['pivot_type'] != 'NONE').to_numpy(dtype=bool, na_value=False))
            if pivot_positions.size < 2:
                df['signal_spacing_ok'] = True
                return df

            last_kept = int(pivot_positions[0])
            removed = 0
            min_bars = int(self.min_bars_between) if self.min_bars_between is not None else 0

            for pos in pivot_positions[1:]:
                pos_i = int(pos)
                if (pos_i - last_kept) < min_bars:
                    spacing_ok[pos_i] = False
                    removed += 1
                else:
                    last_kept = pos_i

            df['signal_spacing_ok'] = spacing_ok
            logger.info(f"[PivotPostProcessor] Removed {removed} signals too close")
            return df
            
        except Exception as e:
            logger.error(f"[PivotPostProcessor] Error in _filter_close_signals: {e}")
            df['signal_spacing_ok'] = True
            return df
    
    def get_trade_summary(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Genera summary statistiche sui segnali generati.
        
        Args:
            df: DataFrame processato
            
        Returns:
            Dict con metriche
        """
        try:
            if 'strategy_signal' not in df.columns:
                return {}
            
            n_buy = (df['strategy_signal'] == 'BUY').sum()
            n_sell = (df['strategy_signal'] == 'SELL').sum()
            n_hold = (df['strategy_signal'] == 'HOLD').sum()
            
            # Trova segnali actionable (BUY/SELL)
            actionable = df[df['strategy_signal'].isin(['BUY', 'SELL'])]
            
            if len(actionable) > 0:
                avg_confidence = actionable['strategy_confidence'].mean()
                min_confidence = actionable['strategy_confidence'].min()
                max_confidence = actionable['strategy_confidence'].max()
            else:
                avg_confidence = min_confidence = max_confidence = 0.0
            
            # Balance ratio
            balance_ratio = min(n_buy, n_sell) / max(n_buy, n_sell, 1)
            
            summary = {
                'total_signals': len(df),
                'n_buy': int(n_buy),
                'n_sell': int(n_sell),
                'n_hold': int(n_hold),
                'n_actionable': int(n_buy + n_sell),
                'balance_ratio': float(balance_ratio),
                'avg_confidence': float(avg_confidence),
                'min_confidence': float(min_confidence),
                'max_confidence': float(max_confidence),
                'signals_per_day': float(len(actionable) / (len(df) / 1440)) if len(df) > 0 else 0.0
            }
            
            return summary
            
        except Exception as e:
            logger.error(f"[PivotPostProcessor] Error in get_trade_summary: {e}")
            return {}
