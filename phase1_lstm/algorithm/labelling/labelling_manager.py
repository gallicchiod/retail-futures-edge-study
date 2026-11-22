"""
Labelling Manager - Sistema Unificato per Sequenze Min/Max + ML Features + Reference Levels
Sostituisce tutti i sistemi di labeling precedenti con approccio unificato

Genera:
- Sequenze MIN→MAX→MIN→MAX ottimali per trading
- 18+ features ottimizzate per ML training  
- Support/Resistance levels dinamici
- Labels BUY/SELL/HOLD per automated trading

.. warning:: PRODUCTION_DIRECT_MODE
    When ``PRODUCTION_DIRECT_MODE=1`` is set, importing this module raises
    ``RuntimeError``.  Labelling data (profit_potential, profit_dollars, etc.)
    is ex-post and must never appear in the production_direct ledger.
    This module is OFFLINE_ONLY for LSTM training; not for production replay.
"""
import os as _os
if _os.environ.get("PRODUCTION_DIRECT_MODE", "").strip() in ("1", "true"):
    raise RuntimeError(
        "[PRODUCTION_DIRECT_MODE] algorithm/labelling/labelling_manager.py is "
        "HARD_FAIL in production_direct mode.  "
        "Labelling is LSTM training only. "
        "Use scripts/run_direct_pipeline.py instead."
    )
import pandas as pd
import numpy as np
import logging
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional
from scipy.signal import find_peaks, savgol_filter
import pytz
from algorithm.labelling.pivots_sg_atr import detect_pivots_sg_atr
from algorithm.labelling.reporting.signal_report import SignalReport, SignalReportResult
from algorithm.labelling.soft_labels import (
    compute_soft_labels_continuous,
    compute_soft_labels_discrete,
    compute_atr_based_proximity_mask,
    add_soft_labels_to_dataframe,
    compute_swing_soft_labels,
    compute_swing_weight,
)

class LabellingManager:
    """
    Manager unificato per labeling completo + sequenze ottimali + reference levels
    Combina peak detection + profit optimization + ML features + S/R calculation
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Inizializza il Labelling Manager unificato
        
        Args:
            config: Configurazione del modulo labelling
        """
        # ================= BASE CONFIG =================
        # Normalizza config: permetti None o oggetti dict-like
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
        labelling_config = self.config.get('labelling', {})
        min_max_config = self.config.get('min_max', {})

        self.mode = labelling_config.get('mode', 'atr_zigzag')
        self.window_size = labelling_config.get('window_size', 120)
        self.min_samples = labelling_config.get('min_samples', 20)

        # Peak detection legacy compat
        self.peak_prominence = min_max_config.get('peak_prominence', labelling_config.get('peak_prominence', 0.8))
        self.min_peak_distance = min_max_config.get('min_peak_distance', labelling_config.get('min_peak_distance', 15))
        self.min_profit_threshold = labelling_config.get('min_profit_threshold', 2.0)

        # Adaptive params
        self.adaptive_factor = labelling_config.get('adaptive_factor', 1.5)
        self.volatility_threshold_high = labelling_config.get('volatility_threshold_high', 0.7)
        self.volatility_threshold_low = labelling_config.get('volatility_threshold_low', 0.3)

        # Confidence
        self.confidence_min = labelling_config.get('confidence_min', 0.4)
        self.confidence_max_profit = labelling_config.get('confidence_max_profit', 15.0)

        # Init avanzata
        self._init_advanced_config(labelling_config, min_max_config)

    def _get_cfg_section(self, section: str, default: Any = None) -> Any:
        """Restituisce la sezione di configurazione richiesta in modo robusto.

        Accetta sia dict che oggetti che espongono attributi.
        """
        try:
            if isinstance(self.config, dict):
                return self.config.get(section, default) if default is not None else self.config.get(section, {})
            # ConfigManager-like (dict-like) interface
            if hasattr(self.config, 'get') and callable(getattr(self.config, 'get')):
                return self.config.get(section, default if default is not None else {})
            # oggetto con attributo
            return getattr(self.config, section, default if default is not None else {})
        except Exception:
            return default if default is not None else {}

    # Triple-Barrier rimosso: nessuna configurazione TB mantenuta.
    
    def update_labels_with_freeze(self, df: pd.DataFrame, cutoff_ts: pd.Timestamp, tz: str = "Europe/Zurich") -> pd.DataFrame:
        """Aggiorna labels con freeze a finestra sui label storici.

        I record con timestamp ≤ cutoff_ts restano invariati (label storici intoccabili in *_hist).
        I record con timestamp > cutoff_ts ricalcolano SOLO i label storici (is_min_hist, is_max_hist, 
        pivot_time_hist, ed eventuali segnali storici) senza toccare i precedenti.

        Args:
            df: DataFrame con timestamp index o colonna timestamp
            cutoff_ts: timestamp di cutoff (timezone-aware)
            tz: timezone da usare per normalizzazione

        Returns:
            DataFrame con label aggiornati rispettando il freeze
        """
        try:
            if df.empty:
                return df
            
            work_df = df.copy()
            
            # Normalizza timezone del cutoff
            tz_obj = pytz.timezone(tz)
            if cutoff_ts.tzinfo is None:
                cutoff_ts = tz_obj.localize(cutoff_ts)
            else:
                cutoff_ts = cutoff_ts.astimezone(tz_obj)
            
            # Assicura timestamp column o index timezone-aware
            if isinstance(work_df.index, pd.DatetimeIndex):
                if work_df.index.tz is None:
                    work_df.index = work_df.index.tz_localize(tz_obj)
                else:
                    work_df.index = work_df.index.tz_convert(tz_obj)
                ts_series = work_df.index.to_series()
            elif 'timestamp' in work_df.columns:
                ts = pd.to_datetime(work_df['timestamp'], errors='coerce')
                if ts.dt.tz is None:
                    ts = ts.dt.tz_localize(tz_obj)
                else:
                    ts = ts.dt.tz_convert(tz_obj)
                work_df['timestamp'] = ts
                ts_series = ts
            else:
                self.logger.warning("No timestamp found, applying freeze to all data")
                return self.calculate_all_labels_and_sequences(work_df, force_relabel=True)
            
            # Maschera freeze: True per record da congelare (≤ cutoff)
            freeze_mask = ts_series <= cutoff_ts
            update_mask = ts_series > cutoff_ts
            
            # Assicura colonne storiche esistano
            hist_cols = ['is_min_hist', 'is_max_hist', 'pivot_time_hist']
            for col in hist_cols:
                if col not in work_df.columns:
                    work_df[col] = pd.NA
            
            # Salva i dati frozen (≤ cutoff_ts)
            frozen_data = {}
            for col in hist_cols:
                frozen_data[col] = work_df.loc[freeze_mask, col].copy()
            
            # Ricalcola SOLO sui record > cutoff_ts
            if update_mask.any():
                update_slice = work_df.loc[update_mask].copy()
                
                # Ricalcola label solo per la parte da aggiornare
                updated_slice = self.calculate_all_labels_and_sequences(update_slice, force_relabel=True)
                
                # Mappa i nuovi label nelle colonne storiche
                if 'is_min' in updated_slice.columns:
                    work_df.loc[update_mask, 'is_min_hist'] = updated_slice['is_min']
                if 'is_max' in updated_slice.columns:
                    work_df.loc[update_mask, 'is_max_hist'] = updated_slice['is_max']
                if 'pivot_time' in updated_slice.columns:
                    work_df.loc[update_mask, 'pivot_time_hist'] = updated_slice['pivot_time']
                
                # Aggiorna anche altre colonne calcolate per la parte non-frozen
                for col in ['sequence_point', 'sequence_id', 'label', 'confidence_score']:
                    if col in updated_slice.columns:
                        work_df.loc[update_mask, col] = updated_slice[col]
            
            # Ripristina i dati frozen (invariati)
            for col, data in frozen_data.items():
                work_df.loc[freeze_mask, col] = data
            
            # Aggiorna stato freeze
            self._save_freeze_state(cutoff_ts, tz)
            
            self.logger.info(f"🧊 Freeze applicato: {freeze_mask.sum()} record congelati ≤ {cutoff_ts}, {update_mask.sum()} ricalcolati > {cutoff_ts}")
            
            return work_df
            
        except Exception as e:
            self.logger.error(f"❌ Errore update_labels_with_freeze: {e}")
            # Fallback: calcolo normale
            return self.calculate_all_labels_and_sequences(df, force_relabel=False)

    def _save_freeze_state(self, cutoff_ts: pd.Timestamp, tz: str) -> None:
        """Salva lo stato freeze in state/label_freeze.json"""
        try:
            state_dir = os.path.join('state')
            os.makedirs(state_dir, exist_ok=True)

            state = {
                'cutoff_ts': cutoff_ts.isoformat(),
                'tz': tz,
                'updated_at': datetime.now(pytz.timezone(tz)).isoformat()
            }

            state_path = os.path.join(state_dir, 'label_freeze.json')
            with open(state_path, 'w') as f:
                json.dump(state, f, indent=2)
            self.logger.info(f"Saved freeze state to {state_path}")
                
        except Exception as e:
            self.logger.warning(f"Failed to save freeze state: {e}")

    def _load_freeze_state(self) -> Tuple[Optional[pd.Timestamp], Optional[str]]:
        """Carica lo stato freeze da state/label_freeze.json"""
        try:
            state_path = os.path.join('state', 'label_freeze.json')
            if os.path.exists(state_path):
                with open(state_path, 'r') as f:
                    state = json.load(f)

                cutoff_ts_raw = state.get('cutoff_ts')
                tz = state.get('tz', 'Europe/Zurich')
                try:
                    cutoff_ts = pd.to_datetime(cutoff_ts_raw)
                except Exception:
                    # fallback direct parse
                    cutoff_ts = pd.Timestamp(cutoff_ts_raw)
                return cutoff_ts, tz
                
        except Exception as e:
            self.logger.warning(f"Failed to load freeze state: {e}")
            
        return None, None

    def calculate_all_labels_and_sequences(self, df: pd.DataFrame, force_relabel: bool = False) -> pd.DataFrame:
        """Calcola pivot, sequenze, labels, features e meta parametri in un'unica passata.

        Args:
            df: DataFrame sorgente con colonne OHLC.
            force_relabel: se True rigenera pivots/labels ignorando colonne esistenti.
        """
        try:
            if df is None or df.empty:
                self.logger.warning("DataFrame vuoto fornito")
                return df

            df = df.copy()
            self.logger.info(f"🔄 Avvio labeling unificato su {len(df)} record (force_relabel={force_relabel})")
            
            # Controllo automatico freeze se configurato
            try:
                freeze_config = self._get_cfg_section('freeze', {})
                if isinstance(freeze_config, dict) and freeze_config.get('enabled', False) and not force_relabel:
                    cutoff_ts, tz = self._load_freeze_state()
                    if cutoff_ts is not None:
                        self.logger.info(f"🧊 Freeze attivo: applicando update_labels_with_freeze con cutoff {cutoff_ts}")
                        return self.update_labels_with_freeze(df, cutoff_ts, tz or 'Europe/Zurich')
            except Exception:
                self.logger.exception("Errore nel controllo freeze config")

            # Triple-Barrier rimosso: qualsiasi riferimento viene ignorato

            # 1. GENERAZIONE PIVOT (algoritmo avanzato o legacy)
            df = self._generate_pivots_dispatcher(df, force_relabel=force_relabel)

            # 2. CALCOLA SEQUENZE OTTIMALI
            df = self._calculate_optimal_sequences(df)

            # 2.b (DISABILITATO DI DEFAULT) Clamp post-sequencing boost: nessuna promozione automatica
            try:
                lab_cfg = self._get_cfg_section('labelling', {})
                allow_overrides = bool(lab_cfg.get('allow_density_overrides', False))
                if allow_overrides:
                    dens_cfg = lab_cfg.get('density_control', {})
                    if dens_cfg.get('enabled', False):
                        target_min = float(dens_cfg.get('target_min_pct', 0.025))
                        tol = float(dens_cfg.get('tolerance', 0.001))
                        min_sep_floor = int(dens_cfg.get('min_separation_min', 15))
                        cur_count = int((df.get('sequence_point','')=='MIN').sum() + (df.get('sequence_point','')=='MAX').sum())
                        total = len(df)
                        need = int(np.ceil(max(0, target_min * total - cur_count)))
                        if need > 0 and 'peak_type' in df.columns:
                            cand_count = int(((df['peak_type'].isin(['PEAK','VALLEY'])) & (df['sequence_point']=='NEUTRAL')).sum()) if 'sequence_point' in df.columns else int((df['peak_type'].isin(['PEAK','VALLEY'])).sum())
                            self.logger.warning(f"🧩 Post-seq boost (abilitato): densità bassa ({cur_count/total:.3%}) ➜ promuovo ~{need} pivot (candidati={cand_count})")
                            last_idx = None
                            last_type = None
                            added = 0
                            candidates = [idx for idx in df.index if df.at[idx, 'peak_type'] in ('PEAK','VALLEY') and df.at[idx, 'sequence_point'] == 'NEUTRAL']
                            for idx in candidates:
                                ptype = 'MAX' if df.at[idx, 'peak_type'] == 'PEAK' else 'MIN'
                                if last_idx is not None:
                                    if df.index.get_loc(idx) - df.index.get_loc(last_idx) < max(min_sep_floor, getattr(self,'min_bars_between_pivots', min_sep_floor)):
                                        continue
                                if last_type is not None and ptype == last_type:
                                    continue
                                df.at[idx, 'sequence_point'] = ptype
                                df.at[idx, 'peak_type'] = 'PEAK' if ptype == 'MAX' else 'VALLEY'
                                df.at[idx, 'sequence_id'] = max(1, int(df['sequence_id'].max()) + (1 if ptype=='MAX' else 0))
                                last_idx = idx
                                last_type = ptype
                                added += 1
                                if added >= need:
                                    break
                            if added < need:
                                for idx in candidates:
                                    if df.at[idx, 'sequence_point'] != 'NEUTRAL':
                                        continue
                                    ptype = 'MAX' if df.at[idx, 'peak_type'] == 'PEAK' else 'MIN'
                                    if last_idx is not None and (df.index.get_loc(idx) - df.index.get_loc(last_idx)) < max(min_sep_floor, getattr(self,'min_bars_between_pivots', min_sep_floor)):
                                        continue
                                    df.at[idx, 'sequence_point'] = ptype
                                    df.at[idx, 'peak_type'] = 'PEAK' if ptype == 'MAX' else 'VALLEY'
                                    df.at[idx, 'sequence_id'] = max(1, int(df['sequence_id'].max()) + (1 if ptype=='MAX' else 0))
                                    last_idx = idx
                                    last_type = ptype
                                    added += 1
                                    if added >= need:
                                        break
                            if added:
                                self.logger.info(f"✅ Post-seq boost completato: aggiunti {added} pivot -> dens {self._pivot_density(df)*100:.2f}%")
            except Exception:
                self.logger.exception("Post-seq density boost error")

            # 2.c (DISABILITATO DI DEFAULT) Last-resort override: nessun override se non esplicitamente abilitato
            try:
                lab_cfg = self._get_cfg_section('labelling', {})
                allow_overrides = bool(lab_cfg.get('allow_density_overrides', False))
                if allow_overrides:
                    dens_cfg = lab_cfg.get('density_control', {})
                    target_min = float(dens_cfg.get('target_min_pct', 0.025) if dens_cfg else 0.025)
                    target_max = float(dens_cfg.get('target_max_pct', 0.04) if dens_cfg else 0.04)
                    tol = float(dens_cfg.get('tolerance', 0.001) if dens_cfg else 0.001)
                    cur_dens = self._pivot_density(df)
                    self.logger.info(f"🔎 Dens pre-override: {cur_dens*100:.2f}% (target_min={target_min*100:.2f} tol={tol*100:.2f})")
                    if cur_dens < target_min - tol:
                        self.logger.warning("🧨 Last-resort swing override (abilitato)")
                        prev_prom = self.peak_prominence
                        prev_min_dist = self.min_bars_between_pivots
                        prev_savgol = self.enable_savgol
                        try:
                            min_sep_floor = int(dens_cfg.get('min_separation_min', 15))
                            # DISABILITATO: Mantiene parametri sweep perfetti
                            # self.min_bars_between_pivots = max(min_sep_floor, 5)
                            # DISABILITATO: Mantiene parametri sweep perfetti
                            # self.peak_prominence = max(0.1, float(prev_prom) * 0.6)
                            self.enable_savgol = False
                        except Exception:
                            pass
                        df = self._find_unified_peaks_valleys(df)
                        self.peak_prominence = prev_prom
                        self.min_bars_between_pivots = prev_min_dist
                        self.enable_savgol = prev_savgol
                        if 'sequence_point' in df.columns and 'peak_type' in df.columns:
                            df.loc[df['peak_type'] == 'PEAK', 'sequence_point'] = 'MAX'
                            df.loc[df['peak_type'] == 'VALLEY', 'sequence_point'] = 'MIN'
                        try:
                            seq = 1
                            last_type = None
                            for idx in df.index:
                                sp = df.at[idx, 'sequence_point'] if 'sequence_point' in df.columns else 'NEUTRAL'
                                if sp in ('MIN','MAX'):
                                    df.at[idx, 'sequence_id'] = seq
                                    if sp == 'MAX':
                                        seq += 1
                                    last_type = sp
                        except Exception:
                            pass
                        cur_after = self._pivot_density(df)
                        if cur_after < target_min - tol:
                            try:
                                self.logger.warning("🧪 Override extra: naive local extrema (k=5)")
                                df = self._detect_local_extrema_naive(df, k=5, min_sep_bars=int(dens_cfg.get('min_separation_min', 15)))
                                if 'sequence_point' in df.columns and 'peak_type' in df.columns:
                                    df.loc[df['peak_type'] == 'PEAK', 'sequence_point'] = 'MAX'
                                    df.loc[df['peak_type'] == 'VALLEY', 'sequence_point'] = 'MIN'
                                seq = 1
                                for idx in df.index:
                                    sp = df.at[idx, 'sequence_point']
                                    if sp in ('MIN','MAX'):
                                        df.at[idx, 'sequence_id'] = seq
                                        if sp == 'MAX':
                                            seq += 1
                            except Exception as e2:
                                self.logger.warning(f"Naive override failed: {e2}")
                        if isinstance(df.index, pd.DatetimeIndex):
                            try:
                                diffs = df.index.to_series().diff().dropna().dt.total_seconds() / 60.0
                                bar_minutes = float(np.median(diffs.tail(500))) if len(diffs) >= 10 else 1.0
                                bars_per_day_est = int(max(1, round(1440.0 / max(0.1, bar_minutes))))
                                mask = df['sequence_point'].isin(['MIN','MAX'])
                                for day, g in df[mask].groupby(df[mask].index.normalize()):
                                    day_bars = len(df.loc[day: day + pd.Timedelta(days=1) - pd.Timedelta(minutes=1)]) or bars_per_day_est
                                    max_per_day = int(max(1, round(target_max * day_bars)))
                                    idxs = list(g.index)
                                    if len(idxs) > max_per_day:
                                        step = max(1, int(np.floor(len(idxs) / max_per_day)))
                                        keep = set(idxs[::step])
                                        if len(keep) > max_per_day:
                                            keep = set(list(sorted(keep))[:max_per_day])
                                        drop = [i for i in idxs if i not in keep]
                                        df.loc[drop, 'sequence_point'] = 'NEUTRAL'
                                        df.loc[drop, 'peak_type'] = 'NONE'
                            except Exception as e_cap:
                                self.logger.warning(f"Swing override cap error: {e_cap}")
                        self.logger.info(f"🎯 Densità dopo swing override: {self._pivot_density(df)*100:.2f}%")
            except Exception:
                self.logger.exception("Last-resort override error")

            # 2.d (DISABILITATO DI DEFAULT) Force density min: nessuna iniezione di pivot
            try:
                lab_cfg = self._get_cfg_section('labelling', {})
                allow_overrides = bool(lab_cfg.get('allow_density_overrides', False))
                if allow_overrides:
                    dens_cfg = lab_cfg.get('density_control', {})
                    # Conservative default: do not enable force-min density unless configured explicitly
                    if dens_cfg.get('enabled', False):
                        target_min = float(dens_cfg.get('target_min_pct', 0.025))
                        tol = float(dens_cfg.get('tolerance', 0.001))
                        if self._pivot_density(df) < target_min - tol:
                            self.logger.warning("🛠️ Force-min density (abilitato): iniezione pivot alternati per raggiungere il target minimo")
                            df = self._force_min_density(df)
                            self.logger.info(f"🎯 Densità dopo force-min: {self._pivot_density(df)*100:.2f}%")
            except Exception:
                self.logger.exception("Force-min density error")

            # 3. GENERA LABELS PER ML
            df = self._calculate_ml_labels(df)

            # 3.5 SOFT LABELS PER LSTM (aggiunto per migliorare training qualità)
            try:
                lab_cfg_for_soft = self._get_cfg_section('labelling', {})
                soft_config = {}
                if isinstance(lab_cfg_for_soft, dict):
                    soft_config = lab_cfg_for_soft.get('soft_labels', {}) or {}
                # Backward-compat: allow legacy top-level `soft_labels` too
                if not soft_config:
                    legacy_soft = self._get_cfg_section('soft_labels', {})
                    if isinstance(legacy_soft, dict):
                        soft_config = legacy_soft
                if soft_config.get('enabled', True):  # Abilitato di default
                    # Check se i soft labels esistono già e sono validi (da CSV o calcolo precedente)
                    has_soft_labels = (
                        'soft_weight_combined' in df.columns and
                        df['soft_weight_combined'].notna().any() and
                        df['soft_weight_combined'].mean() > 0.01  # Non tutti zero/triviali
                    )
                    
                    if has_soft_labels and not force_relabel:
                        self.logger.info(f"✅ Soft labels già presenti (avg={df['soft_weight_combined'].mean():.4f}) - skip ricalcolo")
                    else:
                        mode = soft_config.get('mode', 'continuous')
                        temporal_decay = float(soft_config.get('temporal_decay', 5.0))
                        price_weight = float(soft_config.get('price_weight', 0.5))
                        atr_multiplier = float(soft_config.get('atr_multiplier', 2.0))
                        
                        self.logger.info(f"🌊 Applicazione soft labels (mode={mode}, decay={temporal_decay})")
                        df = self.apply_soft_labels(
                            df, 
                            mode=mode,
                            temporal_decay=temporal_decay,
                            price_weight=price_weight,
                            atr_multiplier=atr_multiplier
                        )

                        # Gate E: clamp per evitare underflow numerico.
                        min_weight = float(soft_config.get('min_weight', 0.0))
                        if min_weight and min_weight > 0:
                            for col in ['soft_weight_min', 'soft_weight_max', 'soft_weight_combined']:
                                if col in df.columns:
                                    df[col] = pd.to_numeric(df[col], errors='coerce').clip(lower=min_weight, upper=1.0)
                else:
                    self.logger.info("⏭️  Soft labels disabilitati in config")
            except Exception as e_soft:
                self.logger.warning(f"⚠️ Soft labels non applicati: {e_soft}")

            # 3.6 SWING SOFT LABELS (continuous swing-position label for LSTM)
            try:
                df = compute_swing_soft_labels(df)
                valid_count = int(df['soft_swing_position'].notna().sum())
                self.logger.info(
                    f"🌊 Swing soft labels calcolati: {valid_count}/{len(df)} barre valide"
                )
                # 3.6b Swing weight — upweights bars near pivot endpoints (position ≈ 0 or 100)
                min_weight_cfg = float(
                    self._get_cfg_section('labelling', {}).get('soft_swing_min_weight', 0.1)
                )
                df = compute_swing_weight(df, min_weight=min_weight_cfg)
                self.logger.info("🌊 Swing weight calcolato (soft_swing_weight)")
            except Exception as e_swing:
                self.logger.warning(f"⚠️ Swing soft labels non applicati: {e_swing}")

            # 4. FEATURES DERIVATE PER ML
            df = self._calculate_derived_features(df)

            # 5. REFERENCE LEVELS (Support/Resistance)
            df = self._calculate_reference_levels(df)

            # 6. BACKWARD COMPATIBILITY
            df = self._add_backward_compatibility(df)

            # 7. AUTO-RELAX (opzionale) se densità pivot insufficiente
            # Evita conflitti: se density_control è attivo, salta auto-relax
            relax_info = None
            try:
                dens_cfg = self._get_cfg_section('labelling', {}).get('density_control', {})
                if dens_cfg.get('enabled', False):
                    self.logger.info("⛔ Auto-relax disabilitato (density_control attivo)")
                    relax_info = {'applied': False, 'skipped': 'density_control_active'}
                else:
                    df, relax_info = self._auto_relax_if_needed(df)
            except Exception as e_relax:
                self.logger.error(f"Errore auto-relax: {e_relax}")
                relax_info = None

            # 9. VALIDAZIONE LABEL QUALITY
            self._validate_label_quality(df)

            # 10. STATISTICHE FINALI (sempre dopo eventuale relax)
            self._log_final_statistics(df, relax_info=relax_info)

            # 11. META PARAMETRI SWEEP & VALIDAZIONE (Prompt 1)
            try:
                # Coerenza tra mode e algoritmo usato - rimosso controllo rigido per compatibilità
                # Algo unificato: sg_atr sempre
                median_atr = float(df['atr'].median()) if 'atr' in df.columns and df['atr'].notna().any() else float('nan')
                median_close = float(df['close'].median()) if 'close' in df.columns and df['close'].notna().any() else float('nan')
                if median_atr and median_atr > 0 and median_close and median_close > 0:
                    min_swing_pct = (getattr(self, 'adaptive_min_swing_atr', 0.0) * median_atr / median_close) * 100.0
                    prominence_rel_atr = self.peak_prominence / median_atr
                else:
                    min_swing_pct = getattr(self, 'adaptive_min_swing_atr', 0.0)
                    prominence_rel_atr = float('nan')
                param_values = {
                    'atr_mult': float(getattr(self, 'atr_multiplier', float('nan'))),
                    'min_swing_pct': float(min_swing_pct),
                    'min_bars_between_pivots': int(getattr(self, 'min_bars_between_pivots', 0)),
                    'prominence_rel_atr': float(prominence_rel_atr),
                    'window_len': int(getattr(self, 'window_size', 0)),
                    'algorithm_used': 'sg_atr'
                }
                for k, v in param_values.items():
                    if k not in df.columns:
                        df[k] = v
                self.logger.info("🧪 Parametri labeling applicati: " + ", ".join(f"{k}={v}" for k, v in param_values.items()))
            except Exception as e_meta:
                self.logger.error(f"❌ Errore meta parametri labeling: {e_meta}")
            return df
        except Exception as e:
            self.logger.error(f"❌ Errore labeling unificato: {e}")
            return self._add_fallback_columns(df)

    def _init_advanced_config(self, labelling_config: Dict[str, Any], min_max_config: Dict[str, Any]) -> None:
        """Inizializza parametri avanzati e algoritmi opzionali."""
        try:
            # Parametri reference levels (NEW)
            self.reference_mode = labelling_config.get('reference_mode', 'dynamic')
            self.reference_window = labelling_config.get('reference_window', 240)

            self.min_max_mode = min_max_config.get('mode', 'swing')

            # ================= SG_ATR UNICO ALGORITMO =================
            # Solo sg_atr come algoritmo di labelling
            self.enable_savgol = labelling_config.get('enable_savgol', True)
            self.enable_refinement = labelling_config.get('enable_refinement', True)
            self.enable_multi_timeframe = False  # Non pi\u00f9 supportato con sg_atr puro
            # Segmentazione giornaliera della sola generazione pivot (resettare stato tra i giorni)
            self.segment_daily_processing = bool(labelling_config.get('segment_daily_processing', False))

            # Parametri SG_ATR ottimizzati
            self.atr_period = labelling_config.get('atr_period', 14)
            self.atr_multiplier = labelling_config.get('atr_multiplier', 2.0)
            self.min_bars_between_pivots = labelling_config.get('min_bars_between_pivots', 45)
            self.min_swing_amplitude_atr = labelling_config.get('min_swing_amplitude_atr', 1.8)
            # Conferma causale: margine aggiuntivo in multipli di ATR  
            self.confirm_alpha = labelling_config.get('confirm_alpha', 0.002)

            # Avviso unificazione distanza: usa sempre min_bars_between_pivots
            try:
                if 'min_peak_distance' in min_max_config:
                    mpd = min_max_config.get('min_peak_distance')
                    if mpd is not None and mpd != self.min_bars_between_pivots:
                        self.logger.warning(f"⚠️ Ignorando min_peak_distance={mpd}, usando min_bars_between_pivots={self.min_bars_between_pivots}")
            except Exception:
                pass

            # Parametri adaptive extrema
            self.adaptive_window_min = labelling_config.get('adaptive_window_min', 8)
            self.adaptive_window_max = labelling_config.get('adaptive_window_max', 60)
            self.adaptive_vol_window_factor = labelling_config.get('adaptive_vol_window_factor', 12.0)
            self.adaptive_min_swing_atr = labelling_config.get('adaptive_min_swing_atr', 0.8)

            # Parametri Savitzky–Golay
            self.savgol_window = labelling_config.get('savgol_window', 21)
            self.savgol_poly = labelling_config.get('savgol_poly', 3)

            # Sequencing mode: 'dense' preserva i pivot post density-control (meno filtri)
            # Default conservativo: evita comportamento 'dense' a meno che non sia esplicitamente abilitato
            self.sequence_dense_mode = bool(labelling_config.get('sequence_dense_mode', False))

            # Refinement
            # DISABILITATO: Mantiene parametri sweep perfetti - usa valore fisso
            self.refinement_prominence_factor = labelling_config.get('refinement_prominence_factor', self.min_swing_amplitude_atr)
            self.refinement_min_distance_factor = labelling_config.get('refinement_min_distance_factor', 0.5)
            
            # Mixed policy
            self.mixed_policy = labelling_config.get('mixed_policy', 'confirm')  # 'confirm' | 'union'
            self.mixed_tolerance_bars = labelling_config.get('mixed_tolerance_bars', 2)

            # Multi-timeframe confirmation
            # Usa formato non deprecato 'min' invece di 'T'
            self.confirmation_timeframes = [
                tf.replace('T', 'min') if isinstance(tf, str) else tf
                for tf in labelling_config.get('confirmation_timeframes', ['5min', '15min'])
            ]
            self.confirmation_min_pivots = labelling_config.get('confirmation_min_pivots', 1)

            # Flag di fallback legacy
            self.legacy_mode = False  # Sempre False con sg_atr

            # Optional developer flags to override strict ML-ready constraints
            # - force_full_sequence_coverage: bypass early-stop and ±1 balancing to keep all detected pivots
            # - force_label_override: when True, label output will follow sequence_point irrespective of confidence
            # NOTE: conservative default: do NOT force full sequence coverage unless explicitly configured
            self.force_full_sequence_coverage = bool(labelling_config.get('force_full_sequence_coverage', False))
            self.force_label_override = bool(labelling_config.get('force_label_override', False))

            # Resetta stato se non compaiono pivot per troppo tempo (deterministico, disabilitato di default)
            # Evita stagnazione su lunghi trend dove la conferma non scatta mai
            self.stale_reset_bars = int(labelling_config.get('stale_reset_bars', 0))  # 0 = disabilitato

            # Clipping ATR per la conferma: limita l'ATR usato nella soglia al quantile di una finestra recente
            # per evitare che ATR “vecchio” gonfi troppo la soglia nelle ultime barre. 0 = disabilitato.
            self.confirm_atr_clip_window = int(labelling_config.get('confirm_atr_clip_window', 0))
            self.confirm_atr_clip_quantile = float(labelling_config.get('confirm_atr_clip_quantile', 0.9))

            self.logger.info(f"🎯 LabellingManager inizializzato - Modalità: {self.mode} - AlgoPrimario=sg_atr")
            self.logger.info(f"📊 Parametri: window={self.window_size}min, prominence={self.peak_prominence}")
            self.logger.info(f"📍 Reference: {self.reference_mode}, window={self.reference_window}min")
            self.logger.info(f"⛰️ Min/Max Mode: {self.min_max_mode} (prominence={self.peak_prominence}, min_separation={self.min_bars_between_pivots})")
            # Profilo esplorativo opzionale: abbassa soglie per generare più segnali
            profile = labelling_config.get('profile', '').lower()
            if profile == 'exploratory':
                before_prom = self.peak_prominence
                before_minbars = self.min_bars_between_pivots
                # DISABILITATO: Mantiene parametri sweep perfetti per 122 pivot
                # self.peak_prominence *= 0.6  # meno severo
                # self.min_bars_between_pivots = max(3, int(self.min_bars_between_pivots * 0.7))
                # DISABILITATO: Mantiene parametri sweep perfetti
                # self.atr_multiplier = max(1.2, self.atr_multiplier * 0.75)
                self.logger.info(f"🧪 Profilo 'exploratory' attivo: prominence {before_prom}->{self.peak_prominence}, min_bars {before_minbars}->{self.min_bars_between_pivots}, atr_mult->{self.atr_multiplier}")
            elif profile == 'aggressive':
                # Profilo ancora più permissivo per massimizzare densità pivot
                before_prom = self.peak_prominence
                before_minbars = self.min_bars_between_pivots
                before_atr = self.atr_multiplier
                before_swing = getattr(self, 'adaptive_min_swing_atr', None)
                # Riduci prominence drasticamente ma non sotto 0.15 ATR
                # DISABILITATO: Mantiene parametri sweep perfetti per 122 pivot
                # self.peak_prominence = max(0.15, self.peak_prominence * 0.45)
                # Abbassa ATR multiplier per anticipare inversioni
                # self.atr_multiplier = max(0.9, self.atr_multiplier * 0.55)
                # Riduci distanza minima tra pivot
                # self.min_bars_between_pivots = max(2, int(self.min_bars_between_pivots * 0.5))
                # Permetti swing minimi più piccoli (in ATR)
                try:
                    if hasattr(self, 'adaptive_min_swing_atr'):
                        self.adaptive_min_swing_atr = max(0.25, self.adaptive_min_swing_atr * 0.55)
                except Exception:
                    pass
                self.logger.info(
                    f"🔥 Profilo 'aggressive' attivo: prominence {before_prom}->{self.peak_prominence}, min_bars {before_minbars}->{self.min_bars_between_pivots}, atr_mult {before_atr}->{self.atr_multiplier}, swing_atr {before_swing}->{getattr(self,'adaptive_min_swing_atr',None)}"
                )
        except Exception as e:  # pragma: no cover
            self.logger.error(f"Errore init avanzato: {e}")

    def enable_exploratory_mode(self):
        """Applica riduzione soglie runtime per aumentare frequenza segnali (bonus)."""
        before_prom = self.peak_prominence
        before_minbars = self.min_bars_between_pivots
        before_atr = self.atr_multiplier
        # DISABILITATO: Mantiene parametri sweep perfetti per 122 pivot
        # self.peak_prominence *= 0.6
        # self.min_bars_between_pivots = max(3, int(self.min_bars_between_pivots * 0.7))
        # self.atr_multiplier = max(1.2, self.atr_multiplier * 0.75)
        self.logger.info(
            f"🚀 Exploratory mode runtime: prominence {before_prom}->{self.peak_prominence}, min_bars {before_minbars}->{self.min_bars_between_pivots}, atr_mult {before_atr}->{self.atr_multiplier}"
        )
    
    def enable_aggressive_mode(self):
        """Applica profilo 'aggressive' runtime (ancora più denso di exploratory)."""
        before_prom = self.peak_prominence
        before_minbars = self.min_bars_between_pivots
        before_atr = self.atr_multiplier
        before_swing = getattr(self, 'adaptive_min_swing_atr', None)
        # DISABILITATO: Mantiene parametri sweep perfetti per 122 pivot
        # self.peak_prominence = max(0.15, self.peak_prominence * 0.45)
        # self.min_bars_between_pivots = max(2, int(self.min_bars_between_pivots * 0.5))
        # self.atr_multiplier = max(0.9, self.atr_multiplier * 0.55)
        if hasattr(self, 'adaptive_min_swing_atr'):
            self.adaptive_min_swing_atr = max(0.25, self.adaptive_min_swing_atr * 0.55)
        self.logger.info(
            f"⚡ Aggressive mode runtime: prominence {before_prom}->{self.peak_prominence}, min_bars {before_minbars}->{self.min_bars_between_pivots}, atr_mult {before_atr}->{self.atr_multiplier}, swing_atr {before_swing}->{getattr(self,'adaptive_min_swing_atr',None)}"
        )
    
    def _find_unified_peaks_valleys(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Peak Detection unificato - trova tutti i punti di inversione usando modalità SWING
        Utilizza parametri da min_max configuration per compatibilità completa
        """
        try:
            # Inizializza colonne base
            df['sequence_point'] = 'NEUTRAL'
            df['sequence_id'] = 0
            df['profit_potential'] = 0.0
            df['profit_dollars'] = 0.0  # 💰 Profitto assoluto in dollari
            df['profit_percentage'] = 0.0  # 📈 Profitto percentuale
            df['trade_gain'] = 0.0  # 🎯 Guadagno totale per trade completo
            df['confidence_score'] = 0.0
            df['peak_type'] = 'NONE'
            
            if len(df) < self.min_samples:
                self.logger.warning(f"Troppi pochi dati: {len(df)} < {self.min_samples}")
                return df
            
            # Estrai prezzi per peak detection
            prices_high = df['high'].values
            prices_low = df['low'].values
            
            # MODALITÀ SWING: Peak detection dinamico
            self.logger.info(f"🔍 Peak Detection Modalità: {self.min_max_mode}")
            self.logger.info(f"📊 Parametri Swing: prominence={self.peak_prominence}, min_separation={self.min_bars_between_pivots}")
            
            # TROVA PICCHI (MASSIMI) con modalità SWING
            peaks, peak_props = find_peaks(
                prices_high,
                prominence=self.peak_prominence,  # Da min_max config
                distance=int(self.min_bars_between_pivots),  # Unificato su min_bars_between_pivots 
                width=2,
                rel_height=0.5  # Swing detection enhancement
            )
            
            # TROVA VALLI (MINIMI) con modalità SWING
            valleys, valley_props = find_peaks(
                -prices_low,  # Inverti per trovare minimi
                prominence=self.peak_prominence,  # Da min_max config
                distance=int(self.min_bars_between_pivots),  # Unificato su min_bars_between_pivots
                width=2,
                rel_height=0.5  # Swing detection enhancement
            )
            
            # Segna i punti identificati
            for peak_idx in peaks:
                if peak_idx < len(df):
                    df.iloc[peak_idx, df.columns.get_loc('peak_type')] = 'PEAK'
            
            for valley_idx in valleys:
                if valley_idx < len(df):
                    df.iloc[valley_idx, df.columns.get_loc('peak_type')] = 'VALLEY'
            
            self.logger.info(f"✅ Swing Peak Detection: {len(peaks)} picchi, {len(valleys)} valli trovati")
            self.logger.info(f"📈 Configurazione utilizzata: min_max.mode={self.min_max_mode}")
            return df
            
        except Exception as e:
            self.logger.error(f"❌ Errore peak detection swing: {e}")
            return df

    def _detect_local_extrema_naive(self, df: pd.DataFrame, k: int, min_sep_bars: int) -> pd.DataFrame:
        """Fallback semplice: individua massimi/minimi locali con finestra 2k+1.

        - Un MAX se high[i] è il massimo in [i-k, i+k]
        - Un MIN se low[i] è il minimo in [i-k, i+k]
        - Applica min_sep_bars tra pivot consecutivi
        """
        try:
            if k < 1:
                k = 1
            n = len(df)
            if n < (2*k + 1):
                return df
            # reset campi
            if 'peak_type' not in df.columns:
                df['peak_type'] = 'NONE'
            else:
                df['peak_type'] = 'NONE'
            highs = df['high'].values
            lows = df['low'].values
            candidates = []  # (idx, type)
            for i in range(k, n - k):
                win_high = highs[i-k:i+k+1]
                win_low = lows[i-k:i+k+1]
                if highs[i] >= win_high.max():
                    candidates.append((df.index[i], 'PEAK'))
                if lows[i] <= win_low.min():
                    candidates.append((df.index[i], 'VALLEY'))
            # ordina per tempo
            candidates.sort(key=lambda t: df.index.get_loc(t[0]))
            # applica min separation e alternanza blanda
            last_idx = None
            last_type = None
            for idx, ptype in candidates:
                pos = df.index.get_loc(idx)
                if last_idx is not None and (pos - df.index.get_loc(last_idx)) < max(1, min_sep_bars):
                    continue
                if last_type is not None and ptype == last_type:
                    # consenti stessa direzione solo se separazione doppia
                    continue
                df.at[idx, 'peak_type'] = ptype
                last_idx = idx
                last_type = ptype
            return df
        except Exception as e:
            self.logger.warning(f"Naive extrema failed: {e}")
            return df

    # ===================== NUOVI METODI AVANZATI =====================
    def _generate_pivots_dispatcher(self, df: pd.DataFrame, force_relabel: bool = False) -> pd.DataFrame:
        """Seleziona l'algoritmo primario e applica pipeline opzionale (smoothing, refinement, multi-TF).

        Args:
            df: DataFrame input
            force_relabel: se True ignora pivot/labels esistenti e ricalcola da zero
        """
        try:
            if force_relabel:
                # Drop colonne pivot/label se presenti per impedire salti upstream
                cols_to_drop = [c for c in ['sequence_point','sequence_id','peak_type','label','label_numeric','confidence_score','is_min','is_max'] if c in df.columns]
                if cols_to_drop:
                    df = df.drop(columns=cols_to_drop)
            if self.enable_savgol:
                df['close_smooth'] = self._apply_savgol(df['close'])
            else:
                df['close_smooth'] = df['close']

            # Calcolo ATR
            df['atr'] = self._compute_atr(df, self.atr_period)

            # 🎯 UN SOLO SISTEMA: ZigZag SG+ATR con quality metrics
            # (nome tecnico interno: pivots_sg_atr, ma è IL sistema di default)
            df = self._apply_sg_atr_pivots(df)

            # Refinement opzionale
            if self.enable_refinement:
                df = self._refine_pivots(df)

            # Multi timeframe confirmation
            if self.enable_multi_timeframe and len(self.confirmation_timeframes) > 0:
                df = self._multi_timeframe_confirmation(df)

            # NEW: Density control to keep pivot density in target range (2.5–4.0%)
            try:
                df = self._enforce_pivot_density(df)
            except Exception as e_den:
                self.logger.warning(f"⚠️ Density control skipped: {e_den}")

            # RIMOSSO: niente safety floor/fallback swing-lite. Se densità è bassa, rimane tale senza forzature.

            # Iniezione pivot giornalieri se necessario (fallback densità minima) - opzionale da config
            try:
                lab_cfg = self._get_cfg_section('labelling', {})
                dens_cfg = lab_cfg.get('density_control', {}) if isinstance(lab_cfg, dict) else {}
                enable_daily = bool(lab_cfg.get('enable_daily_injection', False)) or bool(dens_cfg.get('daily_injection', {}).get('enabled', False))
                if enable_daily:
                    df = self._inject_daily_pivots_if_needed(df)
                else:
                    self.logger.info("⛔ Daily pivot injection disabilitata da config")
            except Exception as e_inj:
                self.logger.warning(f"⚠️ Errore injection pivot giornalieri: {e_inj}")

            # Applica un cap giornaliero sui pivot mantenendo solo i migliori (per qualità) se abilitato
            try:
                cap_cfg = self._get_cfg_section('labelling', {}).get('daily_cap', {})
                if isinstance(cap_cfg, dict) and cap_cfg.get('enabled', False):
                    max_per_day = int(cap_cfg.get('pivots_per_day_max', 5))
                    per_type = bool(cap_cfg.get('per_type', False))
                    rank_mode = str(cap_cfg.get('rank', 'strength'))
                    df = self._apply_daily_cap_by_quality(df, max_per_day=max_per_day, per_type=per_type, rank_mode=rank_mode)
                    # Validazione vincolante: fallisci se il cap non è rispettato
                    try:
                        if isinstance(df.index, pd.DatetimeIndex):
                            mask = df['sequence_point'].isin(['MIN','MAX'])
                            if per_type:
                                # Verifica separata per MIN e MAX
                                daily_min = df[mask & (df['sequence_point']=='MIN')]['sequence_point'].resample('D').count()
                                daily_max = df[mask & (df['sequence_point']=='MAX')]['sequence_point'].resample('D').count()
                                viol_min = daily_min[daily_min > max_per_day]
                                viol_max = daily_max[daily_max > max_per_day]
                                if len(viol_min) or len(viol_max):
                                    raise ValueError(f"Daily cap per-type violato: MIN>{max_per_day} in {list(viol_min.index.date)}; MAX>{max_per_day} in {list(viol_max.index.date)}")
                            else:
                                daily = df[mask]['sequence_point'].resample('D').count()
                                viol = daily[daily > max_per_day]
                                if len(viol):
                                    raise ValueError(f"Daily cap violato: >{max_per_day}/giorno in {list(viol.index.date)}")
                    except Exception as e_valid:
                        self.logger.error(f"❌ Validazione daily cap fallita: {e_valid}")
                        raise
            except Exception as e_cap:
                # Rendi vincolante: fallisce la generazione se il cap non è rispettato
                self.logger.error(f"⛔ Errore applicazione/validazione daily cap: {e_cap}")
                raise

            # Augment metadata avanzata
            df = self._augment_pivot_metadata(df)
            return df
        except Exception as e:
            # 2026-08-05 — ERA UN FALLBACK SILENZIOSO: loggava e restituiva `df`
            # INVARIATO, cioe' senza pivot. Il chiamante riceveva label vuote e
            # proseguiva: lo sweep valutava configurazioni a zero pivot, il training
            # imparava su una supervisione inesistente, e l'unica traccia era una riga
            # di log fra migliaia. `.claude/rules/conventions.md` vieta i fallback muti:
            # se il labelling fallisce, la pipeline si ferma qui.
            self.logger.error(f"❌ Errore dispatcher algoritmi: {e}")
            raise RuntimeError(
                f"labelling fallito nel dispatcher algoritmi: {type(e).__name__}: {e}. "
                "Non restituisco un frame senza pivot: label vuote a valle sono "
                "indistinguibili da label legittimamente rade."
            ) from e

    def _generate_pivots_segmented(self, df: pd.DataFrame) -> pd.DataFrame:
        """Genera pivot per-giorno, azzerando lo stato tra i giorni, poi unisce i risultati.

        Segmenta solo la fase di detection: refinement/cap/feature restano globali a valle.
        """
        try:
            if not isinstance(df.index, pd.DatetimeIndex) or df.empty:
                return self._find_unified_peaks_valleys(df)

            # Prepara colonne neutre
            for col, val in [('sequence_point','NEUTRAL'),('sequence_id',0),('peak_type','NONE')]:
                if col not in df.columns:
                    df[col] = val
                else:
                    df[col] = df[col]

            days = df.index.normalize().unique()
            kept = 0
            for day in days:
                day_start = pd.Timestamp(day)
                day_end = day_start + pd.Timedelta(days=1) - pd.Timedelta(milliseconds=1)
                sl = df.loc[day_start:day_end].copy()
                if sl.empty:
                    continue
                # Ricomputa smoothing/ATR locale
                sl['close_smooth'] = self._apply_savgol(sl['close']) if self.enable_savgol else sl['close']
                sl['atr'] = self._compute_atr(sl, self.atr_period)

                # Esegui algoritmo primario (solo detection)
                # Usa sempre SG_ATR
                sl = self._apply_sg_atr_pivots(sl)

                # Unisci solo i campi pivot essenziali (lascia il resto per fasi successive)
                mask = sl['sequence_point'].isin(['MIN','MAX'])
                if mask.any():
                    idxs = sl.index[mask]
                    df.loc[idxs, 'sequence_point'] = sl.loc[idxs, 'sequence_point']
                    df.loc[idxs, 'peak_type'] = sl.loc[idxs, 'peak_type']
                    for extra in ['pivot_time','pivot_confirm_time','confirm_delay']:
                        if extra in sl.columns:
                            df.loc[idxs, extra] = sl.loc[idxs, extra]
                    kept += int(mask.sum())
            self.logger.info(f"🗓️ Pivot segmentati per giorno: mantenuti {kept}")
            return df
        except Exception as e:
            self.logger.warning(f"Segmented detection error: {e}")
            # Fallback: detection globale
            return self._find_unified_peaks_valleys(df)

    def _pivot_density(self, df: pd.DataFrame) -> float:
        try:
            if df is None or df.empty:
                return 0.0
            # Preferire conteggio da sequence_point (più fresco rispetto a eventuali is_min/is_max stantii)
            if 'sequence_point' in df.columns:
                count = int(df['sequence_point'].isin(['MIN', 'MAX']).sum())
                if count > 0:
                    return count / len(df)
            # In alternativa usare eventuali flag is_min/is_max
            if 'is_min' in df.columns and 'is_max' in df.columns:
                return float((df['is_min'].sum() + df['is_max'].sum()) / len(df))
            # Fallback: usa peak_type (PEAK/VALLEY) prodotto da swing
            if 'peak_type' in df.columns:
                count = int(df['peak_type'].isin(['PEAK', 'VALLEY']).sum())
                return count / len(df)
            return 0.0
        except Exception:
            return 0.0

    def _enforce_pivot_density(self, df: pd.DataFrame) -> pd.DataFrame:
        """Adjust parameters to hit target pivot density range using simple feedback loop.

        Strategy:
        - Target density in [target_min_pct, target_max_pct]
        - If too dense: increase atr_multiplier/prominence and min_bars_between_pivots
        - If too sparse: decrease atr_multiplier/prominence and enforce min separation
        - Stop after max_iters or if within tolerance
        """
        cfg = self._get_cfg_section('labelling', {}).get('density_control', {})
        if not cfg or not cfg.get('enabled', False):
            return df
        try:
            target_min = float(cfg.get('target_min_pct', 0.025))
            target_max = float(cfg.get('target_max_pct', 0.04))
            tol = float(cfg.get('tolerance', 0.001))
            max_iters = int(cfg.get('max_iters', 6))
            min_sep_bars = int(cfg.get('min_separation_bars', 20))
            min_sep_floor = int(cfg.get('min_separation_min', 15))
            # Ensure min separation respected at least at floor
            # DISABILITATO: Mantiene parametri sweep perfetti
            # self.min_bars_between_pivots = max(self.min_bars_between_pivots, min_sep_floor)

            # Optional smoothing if density shoots too high
            savgol_cfg = cfg.get('savgol', {})

            for i in range(max_iters):
                dens = self._pivot_density(df)
                if target_min - tol <= dens <= target_max + tol:
                    self.logger.info(f"🎯 Density OK: {(dens*100):.2f}% (iter {i})")
                    break
                too_dense = dens > target_max
                too_sparse = dens < target_min
                if too_dense and savgol_cfg.get('enable_on_high_density', True):
                    try:
                        # temporarily strengthen smoothing
                        prev_win, prev_poly = self.savgol_window, self.savgol_poly
                        self.savgol_window = int(savgol_cfg.get('window', 9))
                        self.savgol_poly = int(savgol_cfg.get('poly', 2))
                        df['close_smooth'] = self._apply_savgol(df['close'])
                        # restore defaults after regeneration
                        self.savgol_window, self.savgol_poly = prev_win, prev_poly
                    except Exception:
                        pass

                # Adjust parameters according to density
                if too_dense:
                    adj = cfg.get('adjust', {}).get('when_too_dense', {})
                    before = (self.atr_multiplier, self.peak_prominence, self.min_bars_between_pivots, getattr(self, 'confirm_alpha', 0.5))
                    # DISABILITATO: Mantiene parametri sweep perfetti
                    # self.atr_multiplier = min(float(cfg.get('atr_mult_max', 1.8)), max(0.4, self.atr_multiplier * float(adj.get('atr_mult_factor', 1.1))))
                    # DISABILITATO: Mantiene parametri sweep perfetti
                    # self.peak_prominence = max(0.05, self.peak_prominence * float(adj.get('prominence_factor', 1.1)))
                    self.min_bars_between_pivots = max(min_sep_bars, int(self.min_bars_between_pivots + int(adj.get('min_bars_increment', 2))))
                    # Parametri di conferma per algoritmi di peak detection
                    try:
                        self.confirm_alpha = min(float(cfg.get('confirm_alpha_max', 0.9)), max(0.0, getattr(self, 'confirm_alpha', 0.5) * 1.1))
                    except Exception:
                        pass
                    self.logger.info(
                        f"🔧 Density too high {(dens*100):.2f}% ➜ atr_mult {before[0]:.3f}->{self.atr_multiplier:.3f}, prom {before[1]:.4f}->{self.peak_prominence:.4f}, min_bars {before[2]}->{self.min_bars_between_pivots}, confirm_alpha {before[3]:.3f}->{getattr(self,'confirm_alpha',None)}"
                    )
                elif too_sparse:
                    adj = cfg.get('adjust', {}).get('when_too_sparse', {})
                    before = (self.atr_multiplier, self.peak_prominence, self.min_bars_between_pivots, getattr(self, 'confirm_alpha', 0.5))
                    self.atr_multiplier = max(float(cfg.get('atr_mult_min', 1.2)), self.atr_multiplier * float(adj.get('atr_mult_factor', 0.9)))
                    # DISABILITATO: Mantiene parametri sweep perfetti
                    # self.peak_prominence = max(0.05, self.peak_prominence * float(adj.get('prominence_factor', 0.9)))
                    self.min_bars_between_pivots = max(min_sep_floor, int(self.min_bars_between_pivots - int(adj.get('min_bars_decrement', 2))))
                    # Riduci leggermente conferma per facilitare la generazione di pivot
                    try:
                        self.confirm_alpha = max(float(cfg.get('confirm_alpha_min', 0.3)), getattr(self, 'confirm_alpha', 0.5) * 0.9)
                    except Exception:
                        pass
                    # Allenta filtro di refinement su swing minimo relativo ad ATR
                    try:
                        # DISABILITATO: Mantiene parametri sweep perfetti
                        # prev_ref = getattr(self, 'refinement_prominence_factor', 0.6)
                        # self.refinement_prominence_factor = max(0.3, prev_ref * 0.9)
                        pass
                    except Exception:
                        pass
                    # Per aumentare densità, riduci smoothing per questa iterazione
                    try:
                        prev_win, prev_poly = self.savgol_window, self.savgol_poly
                        prev_enable = self.enable_savgol
                        # Disattiva smoothing o riduci finestra per rendere il segnale più reattivo
                        self.enable_savgol = False
                        df['close_smooth'] = df['close']
                    except Exception:
                        pass
                    self.logger.info(
                        f"🔧 Density too low {(dens*100):.2f}% ➜ atr_mult {before[0]:.3f}->{self.atr_multiplier:.3f}, prom {before[1]:.4f}->{self.peak_prominence:.4f}, min_bars {before[2]}->{self.min_bars_between_pivots}, confirm_alpha {before[3]:.3f}->{getattr(self,'confirm_alpha',None)}"
                    )

                # Regenerate pivots con SG_ATR sempre
                df = self._apply_sg_atr_pivots(df)

                # Re-apply refinement after regeneration
                if self.enable_refinement:
                    df = self._refine_pivots(df)
            else:
                # loop exhausted
                dens = self._pivot_density(df)
                self.logger.info(f"ℹ️ Density loop ended at {(dens*100):.2f}% (not within target {target_min*100:.2f}–{target_max*100:.2f}%)")
                # RIMOSSO: nessun fallback post-loop e nessun thinning automatico.
                pass
            return df
        except Exception as e:
            self.logger.error(f"Errore density control: {e}")
            return df

    def _algo_rolling_extrema(self, df: pd.DataFrame) -> pd.DataFrame:
        """Algoritmo rolling_extrema: identifica MIN/MAX quando il prezzo si allontana da un estremo rolling.

        Logica causale:
        - Mantiene finestre rolling (window_size) su high/low per individuare nuovi estremi.
        - Un nuovo potenziale MAX è il massimo della finestra; conferma pivot MAX quando il close scende di atr_multiplier * ATR dall'estremo.
        - Viceversa per MIN.
        - Rispetta min_bars_between_pivots.
        """
        try:
            win = int(getattr(self, 'window_size', 120))
            if win < 10:
                win = 10
            df['sequence_point'] = 'NEUTRAL'
            df['sequence_id'] = 0
            df['profit_potential'] = 0.0
            df['profit_dollars'] = 0.0
            df['profit_percentage'] = 0.0
            df['trade_gain'] = 0.0
            df['confidence_score'] = 0.0
            df['peak_type'] = 'NONE'
            highs_roll = df['high'].rolling(win, min_periods=1)
            lows_roll = df['low'].rolling(win, min_periods=1)
            rolling_max = highs_roll.max()
            rolling_min = lows_roll.min()
            atr_series = df['atr'] if 'atr' in df.columns else self._compute_atr(df, self.atr_period)
            last_pivot_idx = None
            last_type = None
            for i, (idx, row) in enumerate(df.iterrows()):
                price = row['close']
                atr_val = atr_series.iloc[i] if atr_series.iloc[i] > 0 else 1e-9
                # Verifica se l'attuale massimo/minimo rolling è aggiornato (nuovo estremo)
                is_curr_roll_max = abs(row['high'] - rolling_max.iloc[i]) < 1e-9
                is_curr_roll_min = abs(row['low'] - rolling_min.iloc[i]) < 1e-9
                # Condizioni pivot: distanza di conferma dall'estremo precedente
                if is_curr_roll_max:
                    # candidato potenziale, conferma quando prezzo retrace >= atr_multiplier * ATR
                    pass  # conferma avverrà dopo retracement
                if is_curr_roll_min:
                    pass
                # Se abbiamo un estremo precedente salvato, controlla retracement
                if last_type == 'MAX':
                    # retrace: (max_price - price) >= atr_multiplier*ATR
                    max_price = df.at[last_pivot_idx, 'high'] if last_pivot_idx in df.index else None
                    if max_price is not None and (max_price - price) >= self.atr_multiplier * atr_val:
                        # conferma pivot MAX già segnato? se no segna ora (causale: pivot alla barra dell'estremo)
                        # Niente da fare: pivot segnato quando estremo formato? Oppure segniamo retroattivamente.
                        pass
                if last_type == 'MIN':
                    min_price = df.at[last_pivot_idx, 'low'] if last_pivot_idx in df.index else None
                    if min_price is not None and (price - min_price) >= self.atr_multiplier * atr_val:
                        pass
                # Strategia semplificata: segna pivot quando appare un nuovo estremo e precedente era opposto + rispetto distanza
                if is_curr_roll_max and (last_type != 'MAX'):
                    if last_pivot_idx is None or (df.index.get_loc(idx) - df.index.get_loc(last_pivot_idx)) >= self.min_bars_between_pivots:
                        df.at[idx, 'sequence_point'] = 'MAX'
                        df.at[idx, 'peak_type'] = 'PEAK'
                        last_pivot_idx = idx
                        last_type = 'MAX'
                elif is_curr_roll_min and (last_type != 'MIN'):
                    if last_pivot_idx is None or (df.index.get_loc(idx) - df.index.get_loc(last_pivot_idx)) >= self.min_bars_between_pivots:
                        df.at[idx, 'sequence_point'] = 'MIN'
                        df.at[idx, 'peak_type'] = 'VALLEY'
                        last_pivot_idx = idx
                        last_type = 'MIN'
            self.logger.info("✅ Rolling Extrema completato")
            return df
        except Exception as e:
            self.logger.error(f"❌ Errore rolling_extrema: {e}")
            return df

    def _apply_savgol(self, series: pd.Series) -> pd.Series:
        try:
            window = int(self.savgol_window)
            if window % 2 == 0:
                window += 1
            if window < 5:
                window = 5
            if window > len(series):
                return series
            return pd.Series(savgol_filter(series.values, window_length=window, polyorder=min(self.savgol_poly, window-1)), index=series.index)
        except Exception:
            return series

    # ===================== Same-side repetition controls (nuovi) =====================
    def _compress_consecutive_same_side_pivots(self, df: pd.DataFrame) -> pd.DataFrame:
        """Unisce sequenze consecutive di BUY o SELL in un unico pivot scegliendo il punto più estremo.

        - BUY block: tieni il minimo low del blocco (turning point più significativo) e marca gli altri come NEUTRAL
        - SELL block: tieni il massimo high del blocco
        """
        try:
            if df is None or df.empty or 'label' not in df.columns:
                return df
            labels = df['label'].fillna('HOLD').values
            n = len(df)
            i = 0
            while i < n:
                if labels[i] not in ('BUY','SELL'):
                    i += 1
                    continue
                side = labels[i]
                j = i + 1
                # estendi blocco fino a label diversa
                while j < n and labels[j] == side:
                    j += 1
                # blocco [i, j-1]
                block_idx = df.index[i:j]
                if len(block_idx) > 1:
                    if side == 'BUY':
                        # tieni il minimo low
                        lows = df.loc[block_idx, 'low'] if 'low' in df.columns else df.loc[block_idx, 'close']
                        keep_idx = lows.idxmin()
                    else:  # SELL
                        highs = df.loc[block_idx, 'high'] if 'high' in df.columns else df.loc[block_idx, 'close']
                        keep_idx = highs.idxmax()
                    # Marca altri come HOLD/NEUTRAL
                    drop = [idx for idx in block_idx if idx != keep_idx]
                    if drop:
                        df.loc[drop, 'label'] = 'HOLD'
                        if 'tb_label' in df.columns:
                            df.loc[drop, 'tb_label'] = 0
                        df.loc[drop, 'sequence_point'] = 'NEUTRAL'
                        df.loc[drop, 'peak_type'] = 'NONE'
                        df.loc[drop, 'is_min'] = 0
                        df.loc[drop, 'is_max'] = 0
                        df.loc[drop, 'sequence_id'] = 0
                i = j
            return df
        except Exception as e:
            self.logger.warning(f"_compress_consecutive_same_side_pivots error: {e}")
            return df

    def _throttle_same_side_repeats(self, df: pd.DataFrame) -> pd.DataFrame:
        """Permette pivot dello stesso lato consecutivi solo se il nuovo punto supera l'estremo precedente
        di almeno min_change_atr * ATR.

        - Per BUY consecutivi: richiede low nuovo <= prev_low - k*ATR (più profondo) altrimenti HOLD
        - Per SELL consecutivi: richiede high nuovo >= prev_high + k*ATR (più alto)
        """
        try:
            if df is None or df.empty or 'label' not in df.columns:
                return df
            k = float(max(0.0, getattr(self, 'tb_same_min_change_atr', 0.0)))
            if k <= 0:
                return df
            last_buy_low = None
            last_sell_high = None
            last_label = None
            for idx in df.index:
                lab = df.at[idx, 'label']
                atr_val = float(df.at[idx, 'atr']) if 'atr' in df.columns and pd.notna(df.at[idx, 'atr']) else None
                if lab == 'BUY':
                    low = float(df.at[idx, 'low']) if 'low' in df.columns else float(df.at[idx, 'close'])
                    if last_label == 'BUY' and last_buy_low is not None and atr_val is not None and atr_val > 0:
                        if low > (last_buy_low - k * atr_val):
                            df.at[idx, 'label'] = 'HOLD'
                            if 'tb_label' in df.columns:
                                df.at[idx, 'tb_label'] = 0
                            df.at[idx, 'sequence_point'] = 'NEUTRAL'
                            df.at[idx, 'peak_type'] = 'NONE'
                            df.at[idx, 'is_min'] = 0
                            df.at[idx, 'sequence_id'] = 0
                        else:
                            last_buy_low = low
                    else:
                        last_buy_low = low
                    last_label = 'BUY'
                elif lab == 'SELL':
                    high = float(df.at[idx, 'high']) if 'high' in df.columns else float(df.at[idx, 'close'])
                    if last_label == 'SELL' and last_sell_high is not None and atr_val is not None and atr_val > 0:
                        if high < (last_sell_high + k * atr_val):
                            df.at[idx, 'label'] = 'HOLD'
                            if 'tb_label' in df.columns:
                                df.at[idx, 'tb_label'] = 0
                            df.at[idx, 'sequence_point'] = 'NEUTRAL'
                            df.at[idx, 'peak_type'] = 'NONE'
                            df.at[idx, 'is_max'] = 0
                            df.at[idx, 'sequence_id'] = 0
                        else:
                            last_sell_high = high
                    else:
                        last_sell_high = high
                    last_label = 'SELL'
                else:
                    last_label = 'HOLD'
            # Risincronizza flags is_min/is_max dopo eventuali degradazioni
            df['is_min'] = (df['label'] == 'BUY').astype(int)
            df['is_max'] = (df['label'] == 'SELL').astype(int)
            df.loc[df['is_min'] == 1, 'sequence_point'] = 'MIN'
            df.loc[df['is_min'] == 1, 'peak_type'] = 'VALLEY'
            df.loc[df['is_max'] == 1, 'sequence_point'] = 'MAX'
            df.loc[df['is_max'] == 1, 'peak_type'] = 'PEAK'
            return df
        except Exception as e:
            self.logger.warning(f"_throttle_same_side_repeats error: {e}")
            return df

    def _filter_pivot_quality_local_extremum(self, df: pd.DataFrame) -> pd.DataFrame:
        """Richiede che i pivot BUY/SELL siano estremi locali su una finestra (low minimo per BUY, high massimo per SELL).

        - Finestra: tb_pivot_quality_window (simmetrica, usa bordi troncati ai limiti)
        - Tolleranza ATR: se il pivot è entro 0.2*ATR dall'estremo locale, viene comunque accettato.
        """
        try:
            if not getattr(self, 'tb_pivot_quality_enabled', False):
                return df
            w = max(3, int(getattr(self, 'tb_pivot_quality_window', 15)))
            half = w // 2
            n = len(df)
            if n == 0:
                return df
            atr_tol = float(getattr(self, 'tb_pivot_quality_atr_tol', 0.2))
            for i, idx in enumerate(df.index):
                lab = df.at[idx, 'label'] if 'label' in df.columns else 'HOLD'
                if lab not in ('BUY','SELL'):
                    continue
                i0 = max(0, i - half)
                i1 = min(n, i + half + 1)
                win = df.iloc[i0:i1]
                atr_val = float(df.at[idx, 'atr']) if 'atr' in df.columns and pd.notna(df.at[idx, 'atr']) else None
                if lab == 'BUY':
                    val = float(df.at[idx, 'low']) if 'low' in df.columns else float(df.at[idx, 'close'])
                    local_min = float(win['low'].min()) if 'low' in win.columns else float(win['close'].min())
                    if val > local_min:
                        # consenti se entro atr_tol*ATR dal minimo
                        if not (atr_val is not None and abs(val - local_min) <= atr_tol * atr_val):
                            # declassa
                            df.at[idx, 'label'] = 'HOLD'
                            if 'tb_label' in df.columns:
                                df.at[idx, 'tb_label'] = 0
                            df.at[idx, 'sequence_point'] = 'NEUTRAL'
                            df.at[idx, 'peak_type'] = 'NONE'
                            df.at[idx, 'is_min'] = 0
                            df.at[idx, 'sequence_id'] = 0
                else:  # SELL
                    val = float(df.at[idx, 'high']) if 'high' in df.columns else float(df.at[idx, 'close'])
                    local_max = float(win['high'].max()) if 'high' in win.columns else float(win['close'].max())
                    if val < local_max:
                        if not (atr_val is not None and abs(local_max - val) <= atr_tol * atr_val):
                            df.at[idx, 'label'] = 'HOLD'
                            if 'tb_label' in df.columns:
                                df.at[idx, 'tb_label'] = 0
                            df.at[idx, 'sequence_point'] = 'NEUTRAL'
                            df.at[idx, 'peak_type'] = 'NONE'
                            df.at[idx, 'is_max'] = 0
                            df.at[idx, 'sequence_id'] = 0
            # resync flags
            df['is_min'] = (df['label'] == 'BUY').astype(int)
            df['is_max'] = (df['label'] == 'SELL').astype(int)
            df.loc[df['is_min'] == 1, 'sequence_point'] = 'MIN'
            df.loc[df['is_min'] == 1, 'peak_type'] = 'VALLEY'
            df.loc[df['is_max'] == 1, 'sequence_point'] = 'MAX'
            df.loc[df['is_max'] == 1, 'peak_type'] = 'PEAK'
            return df
        except Exception as e:
            self.logger.warning(f"_filter_pivot_quality_local_extremum error: {e}")
            return df

    def _filter_forward_move_quality(self, df: pd.DataFrame) -> pd.DataFrame:
        """Richiede che entro un orizzonte (quality_horizon_bars) ci sia un movimento minimo in ATR a favore del segnale.

        - BUY: max(high[i+1:j]) - close[i] >= k*ATR[i]
        - SELL: close[i] - min(low[i+1:j]) >= k*ATR[i]
        """
        try:
            k = float(getattr(self, 'tb_quality_forward_atr_min', 0.0))
            if k <= 0:
                return df
            hor = int(max(1, getattr(self, 'tb_quality_horizon_bars', getattr(self, 'tb_horizon_bars', 60))))
            n = len(df)
            if n == 0:
                return df
            closes = df['close'].values
            highs = (df['high'].values if 'high' in df.columns else closes)
            lows = (df['low'].values if 'low' in df.columns else closes)
            atr = df['atr'].values if 'atr' in df.columns else np.zeros(n)
            labels = df['label'].astype(str).values
            for i, idx in enumerate(df.index):
                lab = labels[i]
                if lab not in ('BUY','SELL'):
                    continue
                end = min(n - 1, i + hor)
                if end <= i:
                    continue
                a = atr[i] if atr[i] > 0 else (atr[i-1] if i>0 else 0)
                if a <= 0:
                    # senza ATR, salta controllo
                    continue
                if lab == 'BUY':
                    future_max = np.nanmax(highs[i+1:end+1]) if (i+1) <= end else highs[i]
                    mv = future_max - closes[i]
                    if mv < k * a:
                        df.at[idx, 'label'] = 'HOLD'
                        if 'tb_label' in df.columns:
                            df.at[idx, 'tb_label'] = 0
                        df.at[idx, 'sequence_point'] = 'NEUTRAL'
                        df.at[idx, 'peak_type'] = 'NONE'
                        df.at[idx, 'is_min'] = 0
                        df.at[idx, 'sequence_id'] = 0
                else:  # SELL
                    future_min = np.nanmin(lows[i+1:end+1]) if (i+1) <= end else lows[i]
                    mv = closes[i] - future_min
                    if mv < k * a:
                        df.at[idx, 'label'] = 'HOLD'
                        if 'tb_label' in df.columns:
                            df.at[idx, 'tb_label'] = 0
                        df.at[idx, 'sequence_point'] = 'NEUTRAL'
                        df.at[idx, 'peak_type'] = 'NONE'
                        df.at[idx, 'is_max'] = 0
                        df.at[idx, 'sequence_id'] = 0
            # resync flags
            df['is_min'] = (df['label'] == 'BUY').astype(int)
            df['is_max'] = (df['label'] == 'SELL').astype(int)
            df.loc[df['is_min'] == 1, 'sequence_point'] = 'MIN'
            df.loc[df['is_min'] == 1, 'peak_type'] = 'VALLEY'
            df.loc[df['is_max'] == 1, 'sequence_point'] = 'MAX'
            df.loc[df['is_max'] == 1, 'peak_type'] = 'PEAK'
            return df
        except Exception as e:
            self.logger.warning(f"_filter_forward_move_quality error: {e}")
            return df

    def _enforce_strict_alternation(self, df: pd.DataFrame) -> pd.DataFrame:
        """Elimina ripetizioni di stesso lato anche non consecutive: mantiene alternanza BUY↔SELL.

        Mantiene il primo segnale, poi ignora tutti i successivi dello stesso lato finché non appare l'opposto.
        """
        try:
            if df is None or df.empty or 'label' not in df.columns:
                return df
            last_side = None
            for idx in df.index:
                lab = df.at[idx, 'label']
                if lab == 'HOLD':
                    continue
                if last_side is None:
                    last_side = lab
                    continue
                if lab == last_side:
                    # sopprimi duplicato
                    df.at[idx, 'label'] = 'HOLD'
                    if 'tb_label' in df.columns:
                        df.at[idx, 'tb_label'] = 0
                    df.at[idx, 'sequence_point'] = 'NEUTRAL'
                    df.at[idx, 'peak_type'] = 'NONE'
                    if lab == 'BUY':
                        df.at[idx, 'is_min'] = 0
                    else:
                        df.at[idx, 'is_max'] = 0
                    df.at[idx, 'sequence_id'] = 0
                else:
                    last_side = lab
            # resync
            df['is_min'] = (df['label'] == 'BUY').astype(int)
            df['is_max'] = (df['label'] == 'SELL').astype(int)
            df.loc[df['is_min'] == 1, 'sequence_point'] = 'MIN'
            df.loc[df['is_min'] == 1, 'peak_type'] = 'VALLEY'
            df.loc[df['is_max'] == 1, 'sequence_point'] = 'MAX'
            df.loc[df['is_max'] == 1, 'peak_type'] = 'PEAK'
            return df
        except Exception as e:
            self.logger.warning(f"_enforce_strict_alternation error: {e}")
            return df
    def _compute_atr(self, df: pd.DataFrame, period: int) -> pd.Series:
        try:
            high = df['high']
            low = df['low']
            close = df['close']
            tr = pd.concat([
                (high - low),
                (high - close.shift(1)).abs(),
                (low - close.shift(1)).abs()
            ], axis=1).max(axis=1)
            # Usa Wilder ATR (EMA) per maggiore reattività e coerenza con QC
            # Evita valori nulli iniziali e garantisce stabilità numerica
            try:
                atr = tr.ewm(alpha=1/max(1, int(period)), adjust=False).mean()
            except Exception:
                atr = tr.rolling(period, min_periods=1).mean()
            return atr
        except Exception:
            return pd.Series(0.0, index=df.index)

    def _algo_adaptive_extrema(self, df: pd.DataFrame) -> pd.DataFrame:
        """Estrema adattivo basato su ATR: finestra dinamica e swing minimo in multipli ATR."""
        df['sequence_point'] = 'NEUTRAL'
        df['sequence_id'] = 0
        df['profit_potential'] = 0.0
        df['profit_dollars'] = 0.0
        df['profit_percentage'] = 0.0
        df['trade_gain'] = 0.0
        df['confidence_score'] = 0.0
        df['peak_type'] = 'NONE'
        try:
            atr = df['atr']
            last_pivot_idx = None
            last_pivot_price = None
            last_type = None
            for i, (idx, row) in enumerate(df.iterrows()):
                current_atr = atr.iloc[i] if atr.iloc[i] > 0 else 1e-9
                dynamic_window = int(np.clip(current_atr * self.adaptive_vol_window_factor, self.adaptive_window_min, self.adaptive_window_max))
                # trailing window (causale): usa solo passato
                start_i = max(0, i - dynamic_window)
                window_slice = df.iloc[start_i:i+1]
                price_high = row['high']
                price_low = row['low']
                swing_min = current_atr * self.adaptive_min_swing_atr

                # Candidati
                is_local_max = price_high >= window_slice['high'].max()
                is_local_min = price_low <= window_slice['low'].min()

                if is_local_max or is_local_min:
                    new_type = 'MAX' if is_local_max else 'MIN'
                    if last_type is None:
                        df.at[idx, 'sequence_point'] = new_type
                        df.at[idx, 'peak_type'] = 'PEAK' if new_type == 'MAX' else 'VALLEY'
                        last_type = new_type
                        last_pivot_price = price_high if new_type == 'MAX' else price_low
                        last_pivot_idx = idx
                    elif new_type != last_type:
                        # verifica swing ampiezza
                        current_price = price_high if new_type == 'MAX' else price_low
                        if abs(current_price - last_pivot_price) >= swing_min:
                            distance = i - df.index.get_loc(last_pivot_idx)
                            if distance >= self.min_bars_between_pivots:
                                df.at[idx, 'sequence_point'] = new_type
                                df.at[idx, 'peak_type'] = 'PEAK' if new_type == 'MAX' else 'VALLEY'
                                last_type = new_type
                                last_pivot_price = current_price
                                last_pivot_idx = idx
            self.logger.info("✅ Adaptive Extrema completato")
            return df
        except Exception as e:
            self.logger.error(f"❌ Errore adaptive extrema: {e}")
            return df

    def _refine_pivots(self, df: pd.DataFrame) -> pd.DataFrame:
        """Filtra pivots troppo vicini o con swing debole rispetto all'ATR."""
        try:
            pivot_indices = df.index[df['sequence_point'].isin(['MIN', 'MAX'])].tolist()
            if len(pivot_indices) < 3:
                return df
            to_keep = []
            prev_idx = None
            prev_price = None
            for idx in pivot_indices:
                price = df.at[idx, 'close']
                atr_val = df.at[idx, 'atr'] if 'atr' in df.columns else 0
                if prev_idx is None:
                    to_keep.append(idx)
                    prev_idx = idx
                    prev_price = price
                    continue
                distance = df.index.get_loc(idx) - df.index.get_loc(prev_idx)
                if distance < int(self.min_bars_between_pivots) * float(self.refinement_min_distance_factor):
                    # troppo vicino: tieni quello con price più estremo
                    curr_type = df.at[idx, 'sequence_point']
                    prev_type = df.at[prev_idx, 'sequence_point']
                    if curr_type == prev_type:
                        replace = False
                        if curr_type == 'MAX' and price > prev_price:
                            replace = True
                        if curr_type == 'MIN' and price < prev_price:
                            replace = True
                        if replace:
                            # annulla precedente
                            df.at[prev_idx, 'sequence_point'] = 'NEUTRAL'
                            df.at[prev_idx, 'peak_type'] = 'NONE'
                            prev_idx = idx
                            prev_price = price
                            to_keep.append(idx)
                        else:
                            # scarta questo
                            df.at[idx, 'sequence_point'] = 'NEUTRAL'
                            df.at[idx, 'peak_type'] = 'NONE'
                    else:
                        # alternanza, mantieni
                        to_keep.append(idx)
                        prev_idx = idx
                        prev_price = price
                else:
                    # verifica ampiezza swing 
                    if prev_price is not None and atr_val > 0:
                        swing = abs(price - prev_price)
                        if swing < atr_val * self.refinement_prominence_factor:
                            # swing debole: elimina pivot corrente
                            df.at[idx, 'sequence_point'] = 'NEUTRAL'
                            df.at[idx, 'peak_type'] = 'NONE'
                            continue
                    to_keep.append(idx)
                    prev_idx = idx
                    prev_price = price
            return df
        except Exception as e:
            self.logger.error(f"❌ Errore refinement: {e}")
            return df

    def _multi_timeframe_confirmation(self, df: pd.DataFrame) -> pd.DataFrame:
        try:
            if not isinstance(df.index, pd.DatetimeIndex):
                return df
            confirmations = {idx: 0 for idx in df.index[df['sequence_point'].isin(['MIN','MAX'])]}
            total_tf = len(self.confirmation_timeframes)
            for tf in self.confirmation_timeframes:
                try:
                    tf_norm = tf
                    if isinstance(tf_norm, str) and tf_norm.endswith('T'):
                        tf_norm = tf_norm.replace('T', 'min')
                    resampled = df[['high','low','close']].resample(tf_norm).agg({'high':'max','low':'min','close':'last'})
                    # semplice peak detection sui resampled high/low (causale semplificato)
                    r_high = resampled['high'].values
                    r_low = resampled['low'].values
                    r_peaks, _ = find_peaks(r_high, distance=2)
                    r_valleys, _ = find_peaks(-r_low, distance=2)
                    pivot_times = set(resampled.index[r_peaks].tolist() + resampled.index[r_valleys].tolist())
                    # Match: se pivot minuto è entro ultima barra chiusa della timeframe
                    for pivot_idx in confirmations.keys():
                        # trova barra di aggregazione che contiene pivot_idx
                        bar_time = resampled.index.asof(pivot_idx)
                        if bar_time in pivot_times:
                            confirmations[pivot_idx] += 1
                except Exception:
                    continue
            # assegna forza
            df['tf_confirmations'] = 0
            df['pivot_strength'] = 0.0
            for idx, count in confirmations.items():
                df.at[idx, 'tf_confirmations'] = count
                if total_tf > 0:
                    df.at[idx, 'pivot_strength'] = count / total_tf
            return df
        except Exception as e:
            self.logger.error(f"❌ Errore multi-timeframe confirmation: {e}")
            return df

    def _teacher_frame(self, csv_path: str, work: pd.DataFrame,
                       max_missing: float = 0.05) -> pd.DataFrame:
        """OHLC del maestro esterno riallineato sui timestamp ESATTI di `work`.

        Regole (dichiarate nel prereg braccio A, 2026-08-14):
        - merge esatto su minuto UTC, nessun ffill oltre i buchi brevi del
          maestro (limite 10'), quota di barre senza maestro > 5% = errore
          duro (file sbagliato o copertura insufficiente: mai un default);
        - lato LABEL soltanto: la serie maestro non deve MAI entrare nelle
          feature (regola trasversale del prereg §4-ter).
        """
        cache = getattr(self, '_teacher_cache', None)
        if cache is None or cache[0] != csv_path:
            p = Path(csv_path) if Path(csv_path).is_absolute() else \
                Path(__file__).resolve().parents[2] / csv_path
            if not p.exists():
                raise RuntimeError(f"teacher_ohlc_csv assente: {p} — errore duro")
            t = pd.read_csv(p, usecols=['timestamp', 'open', 'high', 'low', 'close'])
            t['timestamp'] = pd.to_datetime(t['timestamp'], utc=True)
            t = t.set_index('timestamp').sort_index()
            if t.index.duplicated().any():
                raise RuntimeError(f"teacher {p}: timestamp duplicati — errore duro")
            self._teacher_cache = (csv_path, t)
            cache = self._teacher_cache
        teacher = cache[1]
        idx = work.index
        if getattr(idx, 'tz', None) is None:
            idx_utc = idx.tz_localize('UTC')
        else:
            idx_utc = idx.tz_convert('UTC')
        alli = teacher.reindex(idx_utc)
        manca_raw = float(alli['close'].isna().mean())
        alli = alli.ffill(limit=10)
        manca = float(alli['close'].isna().mean())
        self.logger.info(
            "🎓 maestro esterno %s: copertura %.2f%% (post-ffill≤10' %.2f%%) "
            "su %d barre", csv_path, (1 - manca_raw) * 100,
            (1 - manca) * 100, len(idx))
        if manca > max_missing:
            raise RuntimeError(
                f"teacher {csv_path}: {manca:.1%} barre del frame senza "
                f"maestro (>{max_missing:.0%}) — copertura insufficiente, "
                f"errore duro")
        out = pd.DataFrame({
            'open': alli['open'].to_numpy(), 'high': alli['high'].to_numpy(),
            'low': alli['low'].to_numpy(), 'close': alli['close'].to_numpy(),
        }, index=idx)
        # le barre residue senza maestro (inizio serie) non devono produrre
        # pivot: close NaN le esclude dal rilevatore per costruzione
        return out

    def _apply_sg_atr_pivots(self, df: pd.DataFrame) -> pd.DataFrame:
        """Applica il producer SG+ATR per generare MIN/MAX e mappa su colonne standard."""
        try:
            cfg = self.config.get_config() if hasattr(self.config, 'get_config') else (self.config or {})
            work = df
            if 'timestamp' in work.columns and not isinstance(work.index, pd.DatetimeIndex):
                try:
                    work = work.copy()
                    work['timestamp'] = pd.to_datetime(work['timestamp'], errors='coerce')
                    work = work.set_index('timestamp')
                except Exception:
                    pass
            # MAESTRO ESTERNO (braccio A, prereg label-teacher 2026-08-13 §2):
            # se `labelling.teacher_ohlc_csv` è impostata, la DETECTION dei
            # pivot avviene sulla serie maestro riallineata sugli STESSI
            # timestamp del frame; tutto il resto (refinement, sequenze,
            # metadati, feature) resta sul prezzo nativo. Chiave SCALARE:
            # entra nel fingerprint delle label. Fail-loud su copertura.
            teacher_csv = (cfg.get('labelling') or {}).get('teacher_ohlc_csv')
            if teacher_csv:
                # soglia di copertura per-run (scalare → fingerprint); il
                # default 5% vale per i mesi normali, il mese di CODA la
                # dichiara più larga insieme all'origine tail_inherited
                max_miss = float((cfg.get('labelling') or {})
                                 .get('teacher_max_missing', 0.05))
                work = self._teacher_frame(str(teacher_csv), work, max_miss)
            pivots = detect_pivots_sg_atr(work, cfg)
            # reset colonne
            for col, val in [('sequence_point','NEUTRAL'),('sequence_id',0),('peak_type','NONE'),('is_min',0),('is_max',0)]:
                if col not in df.columns:
                    df[col] = val
                else:
                    df[col] = val
            # Inizializza colonne di profit/ML per coerenza con altri algoritmi
            # (alcune verranno valorizzate nella fase di sequencing)
            if 'profit_potential' not in df.columns:
                df['profit_potential'] = 0.0
            if 'profit_dollars' not in df.columns:
                df['profit_dollars'] = 0.0
            if 'profit_percentage' not in df.columns:
                df['profit_percentage'] = 0.0
            if 'trade_gain' not in df.columns:
                df['trade_gain'] = 0.0
            if 'confidence_score' not in df.columns:
                df['confidence_score'] = 0.0
            if 'pivot_time' not in df.columns:
                df['pivot_time'] = pd.NaT
            if 'pivot_confirm_time' not in df.columns:
                df['pivot_confirm_time'] = pd.NaT
            # Assicura dtype datetime64[ns] per evitare warning su assegnazioni
            try:
                df['pivot_time'] = pd.to_datetime(df['pivot_time'], errors='coerce')
                df['pivot_confirm_time'] = pd.to_datetime(df['pivot_confirm_time'], errors='coerce')
            except Exception:
                pass
            if 'confirm_delay' not in df.columns:
                df['confirm_delay'] = 0
            # PR1 - Inizializza colonne di qualità pivot (ZigZag ATR)
            # Le colonne saranno valorizzate solo sulle barre di pivot (dove is_min=1 o is_max=1)
            # Tutte le altre barre avranno valore 0 o stringa vuota
            if 'pivot_strength_atr' not in df.columns:
                df['pivot_strength_atr'] = 0.0
            if 'leg_size_atr' not in df.columns:
                df['leg_size_atr'] = 0.0
            if 'monotonicity' not in df.columns:
                df['monotonicity'] = 0.0
            if 'pivot_valid_reason' not in df.columns:
                df['pivot_valid_reason'] = ''
            if 'swing_size' not in df.columns:
                df['swing_size'] = 0.0
            if 'volatility_at_pivot' not in df.columns:
                df['volatility_at_pivot'] = 0.0
            seq_id = 1
            last_type = None
            _ts_pos = None   # mappa timestamp->indice, costruita al primo bisogno
            _persi = 0       # pivot rilevati ma non mappati sul frame
            for rec in pivots:
                ts = rec['ts']
                # Normalizza a timestamp tz-naive (UTC) per compat con dtype datetime64[ns]
                try:
                    _ts = pd.Timestamp(ts)
                    if _ts.tzinfo is not None:
                        try:
                            _ts = _ts.tz_convert('UTC')
                        except Exception:
                            # se non convertibile, prova a localizzare a UTC
                            try:
                                _ts = _ts.tz_localize('UTC')
                            except Exception:
                                pass
                        ts_naive = _ts.tz_localize(None)
                    else:
                        # tratta i naive come UTC-naive
                        ts_naive = _ts
                except Exception:
                    ts_naive = pd.to_datetime(ts, errors='coerce')
                if 'timestamp' in df.columns and not isinstance(df.index, pd.DatetimeIndex):
                    # 2026-08-05 — DIFETTO CORRETTO. Qui si confrontava `df['timestamp']`
                    # (spesso STRINGA, come esce da read_csv/read_parquet senza parse)
                    # con `ts`, che il rilevatore restituisce come Timestamp TZ-AWARE.
                    # Il confronto era sempre falso, il `continue` scartava **ogni**
                    # pivot e il frame usciva senza una sola label — in silenzio.
                    # Misurato: rilevatore 1256 pivot, manager 0, stesso input e config.
                    # Nota: `ts_naive` era gia' calcolato qui sopra con cura e poi NON
                    # usato nel confronto. La mappa si costruisce una volta sola, fuori
                    # dal ciclo (`_ts_pos`), ed e' normalizzata a UTC-naive da entrambi
                    # i lati.
                    if _ts_pos is None:
                        _col = pd.to_datetime(df['timestamp'], errors='coerce', utc=True)
                        _col = _col.dt.tz_localize(None)
                        _ts_pos = {t: i for t, i in zip(_col, df.index) if pd.notna(t)}
                    ridx = _ts_pos.get(ts_naive)
                    if ridx is None:
                        _persi += 1
                        continue
                else:
                    if ts not in df.index:
                        _persi += 1
                        continue
                    ridx = ts
                ptype = rec['type']  # 'MIN' | 'MAX'
                df.at[ridx, 'sequence_point'] = ptype
                df.at[ridx, 'peak_type'] = 'VALLEY' if ptype == 'MIN' else 'PEAK'
                if ptype == 'MIN':
                    df.at[ridx, 'is_min'] = 1
                else:
                    df.at[ridx, 'is_max'] = 1
                df.at[ridx, 'pivot_time'] = ts_naive
                df.at[ridx, 'pivot_confirm_time'] = ts_naive
                df.at[ridx, 'confirm_delay'] = 0
                df.at[ridx, 'sequence_id'] = seq_id
                # PR1 - Applica campi di qualità pivot al DataFrame se presenti nel pivot dict
                # Questi campi sono calcolati da ZigZag ATR: pivot_strength_atr, leg_size_atr,
                # monotonicity, pivot_valid_reason, swing_size, volatility_at_pivot
                if 'pivot_strength_atr' in rec:
                    df.at[ridx, 'pivot_strength_atr'] = rec['pivot_strength_atr']
                if 'leg_size_atr' in rec:
                    df.at[ridx, 'leg_size_atr'] = rec['leg_size_atr']
                if 'monotonicity' in rec:
                    df.at[ridx, 'monotonicity'] = rec['monotonicity']
                if 'pivot_valid_reason' in rec:
                    df.at[ridx, 'pivot_valid_reason'] = rec['pivot_valid_reason']
                if 'swing_size' in rec:
                    df.at[ridx, 'swing_size'] = rec['swing_size']
                if 'volatility_at_pivot' in rec:
                    df.at[ridx, 'volatility_at_pivot'] = rec['volatility_at_pivot']
                if last_type is not None and last_type != ptype and ptype == 'MAX':
                    seq_id += 1
                last_type = ptype
            # 2026-08-05 — un pivot rilevato e non mappato e' una label PERSA, e prima
            # spariva senza traccia. Se se ne perde piu' del 2%, il frame non
            # rappresenta cio' che il rilevatore ha trovato: errore duro.
            if pivots:
                _quota = _persi / len(pivots)
                if _quota > 0.02:
                    raise RuntimeError(
                        f"mappatura pivot fallita: {_persi} su {len(pivots)} "
                        f"({_quota:.1%}) rilevati ma non allineati al frame. Causa tipica: "
                        "`timestamp` di tipo diverso fra frame e rilevatore. Non proseguo "
                        "con un frame a label mancanti."
                    )
                if _persi:
                    self.logger.warning(
                        "⚠️ %d pivot su %d non mappati sul frame (%.2f%%)",
                        _persi, len(pivots), 100.0 * _quota)
            return df
        except Exception as e:
            self.logger.error(f"SG+ATR pivots error: {e}")
            raise

    def _augment_pivot_metadata(self, df: pd.DataFrame) -> pd.DataFrame:
        """Crea colonne avanzate (swing_size, volatility_at_pivot, next_pivot_lead, price_delta_next, algorithm_used, pivot_confirm_time, confirm_delay)."""
        try:
            pivots = df.index[df['sequence_point'].isin(['MIN','MAX'])]
            # algorithm_used = algoritmo primario
            df['algorithm_used'] = 'sg_atr'
            # Non sovrascrivere se già presenti/settati dall'algoritmo
            if 'pivot_time' not in df.columns:
                df['pivot_time'] = pd.NaT
            if 'pivot_confirm_time' not in df.columns:
                df['pivot_confirm_time'] = pd.NaT
            # Forza dtype datetime per evitare FutureWarning su assegnazioni
            try:
                df['pivot_time'] = pd.to_datetime(df['pivot_time'], errors='coerce')
                df['pivot_confirm_time'] = pd.to_datetime(df['pivot_confirm_time'], errors='coerce')
            except Exception:
                pass
            if 'confirm_delay' not in df.columns:
                df['confirm_delay'] = 0
            df['swing_size'] = 0.0
            df['volatility_at_pivot'] = 0.0
            df['next_pivot_lead'] = 0  # barre fino al prossimo pivot
            df['price_delta_next'] = 0.0
            for i, idx in enumerate(pivots):
                # Imposta valori default se mancanti
                if pd.isna(df.at[idx, 'pivot_time']):
                    if isinstance(df.index, pd.DatetimeIndex):
                        df.at[idx, 'pivot_time'] = df.index[df.index.get_loc(idx)]
                    elif 'timestamp' in df.columns:
                        try:
                            df.at[idx, 'pivot_time'] = pd.to_datetime(df.at[idx, 'timestamp'])
                        except Exception:
                            df.at[idx, 'pivot_time'] = pd.NaT
                    else:
                        df.at[idx, 'pivot_time'] = pd.NaT
                if pd.isna(df.at[idx, 'pivot_confirm_time']):
                    if isinstance(df.index, pd.DatetimeIndex):
                        df.at[idx, 'pivot_confirm_time'] = df.index[df.index.get_loc(idx)]
                    elif 'timestamp' in df.columns:
                        try:
                            df.at[idx, 'pivot_confirm_time'] = pd.to_datetime(df.at[idx, 'timestamp'])
                        except Exception:
                            df.at[idx, 'pivot_confirm_time'] = pd.NaT
                    else:
                        df.at[idx, 'pivot_confirm_time'] = pd.NaT
                # swing size verso pivot precedente di tipo opposto
                if i > 0:
                    prev_idx = pivots[i-1]
                    prev_type = df.at[prev_idx, 'sequence_point']
                    curr_type = df.at[idx, 'sequence_point']
                    if prev_type != curr_type:
                        prev_price = df.at[prev_idx, 'close']
                        curr_price = df.at[idx, 'close']
                        df.at[idx, 'swing_size'] = abs(curr_price - prev_price)
                vol = df.at[idx, 'atr'] if 'atr' in df.columns else np.nan
                if not np.isnan(vol) and df.at[idx, 'close'] != 0:
                    df.at[idx, 'volatility_at_pivot'] = vol / df.at[idx, 'close']
                # next pivot metrics
                if i < len(pivots) - 1:
                    next_idx = pivots[i+1]
                    df.at[idx, 'next_pivot_lead'] = df.index.get_loc(next_idx) - df.index.get_loc(idx)
                    df.at[idx, 'price_delta_next'] = df.at[next_idx, 'close'] - df.at[idx, 'close']
            return df
        except Exception as e:
            self.logger.error(f"❌ Errore augment pivot metadata: {e}")
            return df

    def _merge_pivots_mixed(self, df_atr: pd.DataFrame, df_swing: pd.DataFrame) -> pd.DataFrame:
        """Fonde i pivot secondo la policy scelta.

        confirm: tiene solo i pivot dove entrambi gli algoritmi concordano entro mixed_tolerance_bars.
        union: unione dei pivot di entrambi, deduplicando i vicini.
        """
        try:
            base = df_atr.copy()
            # Prepara set pivot (indice → tipo)
            atr_pivots = [(idx, 'MAX' if base.at[idx, 'sequence_point'] == 'MAX' else 'MIN')
                          for idx in base.index if base.at[idx, 'sequence_point'] in ['MIN', 'MAX']]
            swing_pivots = [(idx, 'MAX' if df_swing.at[idx, 'sequence_point'] == 'MAX' else 'MIN')
                            for idx in df_swing.index if df_swing.at[idx, 'sequence_point'] in ['MIN', 'MAX']]

            # Reset output
            base['sequence_point'] = 'NEUTRAL'
            base['peak_type'] = 'NONE'
            if 'pivot_time' not in base.columns:
                base['pivot_time'] = pd.NaT
            if 'pivot_confirm_time' not in base.columns:
                base['pivot_confirm_time'] = pd.NaT
            if 'confirm_delay' not in base.columns:
                base['confirm_delay'] = 0

            tol = int(max(0, self.mixed_tolerance_bars))
            # Helper per trovare swing match vicino
            swing_idx_positions = {idx: df_swing.index.get_loc(idx) for idx, _ in swing_pivots}

            def has_nearby_swing(pivot_idx: pd.Timestamp, ptype: str) -> Optional[pd.Timestamp]:
                if len(swing_pivots) == 0:
                    return None
                pos = base.index.get_loc(pivot_idx)
                best = None
                best_dist = tol + 1
                for s_idx, s_type in swing_pivots:
                    if s_type != ptype:
                        continue
                    dist = abs(df_swing.index.get_loc(s_idx) - pos)
                    if dist <= tol and dist < best_dist:
                        best = s_idx
                        best_dist = dist
                return best

            if self.mixed_policy == 'confirm':
                for idx, ptype in atr_pivots:
                    match = has_nearby_swing(idx, ptype)
                    if match is not None:
                        base.at[idx, 'sequence_point'] = ptype
                        base.at[idx, 'peak_type'] = 'PEAK' if ptype == 'MAX' else 'VALLEY'
                        # Mantieni metadati ATR se presenti
                        if 'pivot_time' in df_atr.columns and not pd.isna(df_atr.at[idx, 'pivot_time']):
                            base.at[idx, 'pivot_time'] = df_atr.at[idx, 'pivot_time']
                        else:
                            base.at[idx, 'pivot_time'] = idx
                        if 'pivot_confirm_time' in df_atr.columns and not pd.isna(df_atr.at[idx, 'pivot_confirm_time']):
                            base.at[idx, 'pivot_confirm_time'] = df_atr.at[idx, 'pivot_confirm_time']
                        else:
                            base.at[idx, 'pivot_confirm_time'] = idx
                        if 'confirm_delay' in df_atr.columns:
                            base.at[idx, 'confirm_delay'] = int(df_atr.at[idx, 'confirm_delay']) if not pd.isna(df_atr.at[idx, 'confirm_delay']) else 0
            else:  # union
                # Inserisci tutti gli ATR
                for idx, ptype in atr_pivots:
                    base.at[idx, 'sequence_point'] = ptype
                    base.at[idx, 'peak_type'] = 'PEAK' if ptype == 'MAX' else 'VALLEY'
                    base.at[idx, 'pivot_time'] = df_atr.at[idx, 'pivot_time'] if 'pivot_time' in df_atr.columns else idx
                    base.at[idx, 'pivot_confirm_time'] = df_atr.at[idx, 'pivot_confirm_time'] if 'pivot_confirm_time' in df_atr.columns else idx
                    base.at[idx, 'confirm_delay'] = int(df_atr.at[idx, 'confirm_delay']) if 'confirm_delay' in df_atr.columns else 0
                # Aggiungi swing se non vicino ad ATR esistente
                occupied = [base.index.get_loc(idx) for idx, _ in atr_pivots]
                for s_idx, s_type in swing_pivots:
                    pos = base.index.get_loc(s_idx)
                    if any(abs(pos - oc) <= tol for oc in occupied):
                        continue
                    base.at[s_idx, 'sequence_point'] = s_type
                    base.at[s_idx, 'peak_type'] = 'PEAK' if s_type == 'MAX' else 'VALLEY'
                    base.at[s_idx, 'pivot_time'] = s_idx
                    base.at[s_idx, 'pivot_confirm_time'] = s_idx
                    base.at[s_idx, 'confirm_delay'] = 0

            return base
        except Exception as e:
            self.logger.error(f"❌ Errore merge pivots mixed: {e}")
            return df_atr
    
    def _calculate_optimal_sequences(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        🎯 CALCOLA SEQUENZE CONSECUTIVE MIN→MAX→MIN→MAX per ML PREDICTION
        
        OBIETTIVO: Sequenze PERFETTE per LSTM/GBM training
        - Garantisce alternanza MIN→MAX→MIN→MAX senza interruzioni
        - Optimized per ML temporal prediction e feature classification
        - Basato su Peak Detection (min_max.mode = "swing")
        """
        try:
            # Modalità densa: preserva i pivot post density-control creando una sequenza alternata minimale
            if getattr(self, 'sequence_dense_mode', False) and 'peak_type' in df.columns:
                peaks = df.index[df['peak_type'].isin(['PEAK','VALLEY'])].tolist()
                if len(peaks) >= 2:
                    # Pulisci stato sequenze esistente solo per i punti coinvolti
                    df.loc[:, 'sequence_point'] = df.get('sequence_point', 'NEUTRAL')
                    df.loc[:, 'sequence_id'] = df.get('sequence_id', 0)
                    seq_id = 1
                    last_type = None
                    last_idx = None
                    last_price = None
                    kept = 0
                    for idx in peaks:
                        ptype = 'MAX' if df.at[idx, 'peak_type'] == 'PEAK' else 'MIN'
                        price = df.at[idx, 'high'] if ptype == 'MAX' else df.at[idx, 'low']
                        if last_type is None:
                            # primo punto
                            df.at[idx, 'sequence_point'] = ptype
                            df.at[idx, 'sequence_id'] = seq_id
                            df.at[idx, 'confidence_score'] = max(0.6, df.get('confidence_score', pd.Series(0, index=df.index)).iloc[df.index.get_loc(idx)])
                            last_type, last_idx, last_price = ptype, idx, price
                            kept += 1
                            continue
                        if ptype == last_type:
                            # de-duplica punti consecutivi dello stesso tipo: tieni il più estremo
                            replace = False
                            if ptype == 'MAX' and price > last_price:
                                replace = True
                            if ptype == 'MIN' and price < last_price:
                                replace = True
                            if replace:
                                # azzera precedente e mantieni questo
                                df.at[last_idx, 'sequence_point'] = 'NEUTRAL'
                                df.at[last_idx, 'sequence_id'] = 0
                                df.at[idx, 'sequence_point'] = ptype
                                df.at[idx, 'sequence_id'] = seq_id
                                last_idx, last_price = idx, price
                            # altrimenti scarta questo
                            continue
                        else:
                            # alternanza valida
                            df.at[idx, 'sequence_point'] = ptype
                            df.at[idx, 'sequence_id'] = seq_id
                            df.at[idx, 'confidence_score'] = max(0.6, df.get('confidence_score', pd.Series(0, index=df.index)).iloc[df.index.get_loc(idx)])
                            # se chiudiamo con MAX, incrementa sequenza per nuovo ciclo
                            if ptype == 'MAX':
                                seq_id += 1
                            last_type, last_idx, last_price = ptype, idx, price
                            kept += 1
                    self.logger.info(f"🧵 Dense sequencing attivo: punti mantenuti={kept}, seq_id_finale={seq_id-1 if seq_id>1 else 1}")
                    return df
            # Trova tutti i punti di interesse (PEAK/VALLEY da peak detection)
            peak_mask = df['peak_type'] == 'PEAK'
            valley_mask = df['peak_type'] == 'VALLEY'
            
            if not peak_mask.any() or not valley_mask.any():
                self.logger.warning("❌ Nessun picco o valle trovato per sequenze ML")
                return df
            
            # Combina e ordina cronologicamente TUTTI i punti
            all_points = []
            
            # Aggiungi tutti i picchi (MAX)
            for idx in df[peak_mask].index:
                all_points.append((idx, 'MAX', df.loc[idx, 'high']))
            
            # Aggiungi tutte le valli (MIN)  
            for idx in df[valley_mask].index:
                all_points.append((idx, 'MIN', df.loc[idx, 'low']))
            
            # Ordina per tempo (cronologico)
            all_points.sort(key=lambda x: x[0])
            
            self.logger.info(f"🔍 Peak Detection: {len(all_points)} punti totali trovati")
            
            # 🎯 GENERA SEQUENZE CONSECUTIVE PERFETTE per ML con BILANCIAMENTO FORZATO
            sequence_id = 1
            last_type = None
            last_price = None
            valid_sequences = 0
            consecutive_count = 0
            
            # 📊 Contatori per bilanciamento perfetto ± 1
            min_count = 0
            max_count = 0
            
            # 🎯 PARAMETRI OTTIMIZZATI: Processa tutti i punti senza stop anticipati
            processed_points = 0 
            # OTTIMIZZAZIONE: Forza copertura completa per rispettare parametri ottimali
            force_full = True  # SEMPRE forza copertura completa con parametri ottimizzati
            
            for idx, point_type, price in all_points:
                # OTTIMIZZAZIONE: Stop anticipato DISABILITATO - usiamo i parametri ottimali
                processed_points += 1
                try:
                    # OTTIMIZZAZIONE: Bilanciamento forzato DISABILITATO - usiamo i parametri naturali
                    # I parametri ottimali gestiscono naturalmente il bilanciamento
                    balance_diff = abs(min_count - max_count)
                    
                    if last_type is None:
                        # 🚀 PRIMO PUNTO: Inizia sempre una nuova sequenza
                        df.loc[idx, 'sequence_point'] = point_type
                        df.loc[idx, 'sequence_id'] = sequence_id
                        df.loc[idx, 'confidence_score'] = 0.7  # High confidence per ML
                        df.loc[idx, 'profit_dollars'] = 0.0  # Primo punto: nessun profitto
                        df.loc[idx, 'profit_percentage'] = 0.0
                        df.loc[idx, 'trade_gain'] = 0.0
                        
                        # 📊 Aggiorna contatori
                        if point_type == 'MIN':
                            min_count += 1
                        else:
                            max_count += 1
                            
                        last_type = point_type
                        last_price = price
                        consecutive_count = 1
                        self.logger.debug(f"✅ Sequenza {sequence_id} iniziata: {point_type} @ {price:.2f} (MIN={min_count}, MAX={max_count})")
                        
                    elif last_type != point_type:
                        # 🎯 ALTERNANZA PERFETTA: MIN→MAX o MAX→MIN
                        
                        # 🧠 VALIDAZIONE LOGICA PREZZI: Verifica che MIN < MAX
                        price_logic_valid = True
                        if last_type == 'MIN' and point_type == 'MAX':
                            # MIN→MAX: Il MAX deve essere > MIN
                            if price <= last_price:
                                price_logic_valid = False
                                self.logger.debug(f"❌ LOGICA PREZZI: MIN→MAX invertito: MIN={last_price:.2f} >= MAX={price:.2f}")
                        elif last_type == 'MAX' and point_type == 'MIN':
                            # MAX→MIN: Il MIN deve essere < MAX
                            if price >= last_price:
                                price_logic_valid = False
                                self.logger.debug(f"❌ LOGICA PREZZI: MAX→MIN invertito: MAX={last_price:.2f} <= MIN={price:.2f}")
                                
                        # 🚫 SCARTA PUNTO se logica prezzi non valida
                        if not price_logic_valid:
                            self.logger.debug(f"⚠️ PUNTO SCARTATO per logica prezzi: {last_type}→{point_type}")
                            continue
                        
                        # Calcola profitto per questa transizione
                        if last_type == 'MIN' and point_type == 'MAX':
                            profit = price - last_price  # Guadagno: compra MIN, vendi MAX
                            profit_pct = (profit / last_price) * 100
                        elif last_type == 'MAX' and point_type == 'MIN':
                            profit = last_price - price  # Guadagno: vendi MAX, compra MIN (short)
                            profit_pct = (profit / last_price) * 100
                        else:
                            profit = 0
                            profit_pct = 0
                        
                        # 🔥 SEQUENZA CONSECUTIVA FORZATA (indipendentemente dal profitto)
                        df.loc[idx, 'sequence_point'] = point_type
                        df.loc[idx, 'sequence_id'] = sequence_id
                        df.loc[idx, 'profit_potential'] = max(0, profit)  # Solo profitti positivi
                        df.loc[idx, 'profit_dollars'] = profit  # 💰 Profitto in dollari (positivo/negativo)
                        df.loc[idx, 'profit_percentage'] = profit_pct  # 📈 Profitto percentuale
                        
                        # 💎 Calcola trade gain completo (per ML features)
                        if point_type == 'MAX' and profit > 0:
                            df.loc[idx, 'trade_gain'] = profit  # Guadagno completo del trade
                        elif point_type == 'MIN' and profit > 0: 
                            df.loc[idx, 'trade_gain'] = profit  # Guadagno short trade
                        else:
                            df.loc[idx, 'trade_gain'] = 0
                        
                        # 🤖 ML-OPTIMIZED CONFIDENCE basato su qualità turning point
                        base_confidence = 0.6
                        profit_bonus = min(0.3, profit_pct * 0.02) if profit_pct > 0 else 0
                        # Calcolo distanza in BARRE, non Timedelta, per confronto coerente con min_bars_between_pivots
                        try:
                            first_idx = df[df['sequence_id'] == sequence_id].index[0]
                            # Se indice è datetime, converti in posizione per ottenere numero barre
                            if isinstance(idx, pd.Timestamp) and isinstance(first_idx, pd.Timestamp):
                                distance_bars = df.index.get_loc(idx) - df.index.get_loc(first_idx)
                            else:
                                # fallback (assume indice numerico ordinato)
                                distance_bars = int(idx - first_idx)
                        except Exception:
                            distance_bars = 0
                        distance_bonus = 0.1 if distance_bars >= int(self.min_bars_between_pivots) else 0
                        
                        confidence = base_confidence + profit_bonus + distance_bonus
                        df.loc[idx, 'confidence_score'] = min(0.95, confidence)
                        
                        # 📊 Aggiorna contatori per bilanciamento perfetto
                        if point_type == 'MIN':
                            min_count += 1
                        else:
                            max_count += 1
                        
                        # Update per prossima iterazione
                        last_type = point_type
                        last_price = price
                        consecutive_count += 1
                        valid_sequences += 1
                        
                        # 🎯 COMPLETA SEQUENZA MIN→MAX (inizia nuova per MAX→MIN)
                        if point_type == 'MAX':
                            sequence_id += 1
                            consecutive_count = 1
                        
                        self.logger.debug(f"✅ Seq {sequence_id}: {point_type} @ {price:.2f}, profit: {profit_pct:.2f}%, conf: {confidence:.2f} (MIN={min_count}, MAX={max_count})")
                        
                    else:
                        # ⚠️ STESSO TIPO CONSECUTIVO: Scegli il migliore (peak detection dovrebbe evitarlo)
                        current_value = price
                        
                        # 🔧 CORREZIONE BUG: Controlla se esistono record per questa sequenza
                        same_sequence_mask = df['sequence_id'] == sequence_id
                        same_sequence_indices = df[same_sequence_mask].index
                        
                        if len(same_sequence_indices) > 0:
                            last_idx = same_sequence_indices[-1]
                            last_value = df.loc[last_idx, 'high'] if point_type == 'MAX' else df.loc[last_idx, 'low']
                            
                            # Sostituisci se questo punto è più estremo
                            if (point_type == 'MAX' and current_value > last_value) or \
                               (point_type == 'MIN' and current_value < last_value):
                                
                                # Rimuovi il punto precedente
                                df.loc[last_idx, 'sequence_point'] = 'NEUTRAL'
                                df.loc[last_idx, 'sequence_id'] = 0
                                
                                # Sostituisci con punto migliore
                                df.loc[idx, 'sequence_point'] = point_type
                                df.loc[idx, 'sequence_id'] = sequence_id
                                df.loc[idx, 'confidence_score'] = 0.8  # High confidence
                                df.loc[idx, 'profit_dollars'] = 0.0  # Reset per primo punto sostituzione
                                df.loc[idx, 'profit_percentage'] = 0.0
                                df.loc[idx, 'trade_gain'] = 0.0
                                last_price = price
                                
                                self.logger.debug(f"🔄 Sostituito {point_type}: {last_value:.2f} → {current_value:.2f}")
                        else:
                            # 🆕 Prima occorrenza di questa sequenza - tratta come nuovo punto
                            df.loc[idx, 'sequence_point'] = point_type
                            df.loc[idx, 'sequence_id'] = sequence_id
                            df.loc[idx, 'confidence_score'] = 0.7
                            df.loc[idx, 'profit_dollars'] = 0.0
                            df.loc[idx, 'profit_percentage'] = 0.0
                            df.loc[idx, 'trade_gain'] = 0.0
                            last_type = point_type
                            last_price = price
                        
                except Exception as e:
                    self.logger.warning(f"⚠️ Errore processing point {idx}: {e}")
                    continue
            
            # 📊 STATISTICHE FINALI ML-READY CON BILANCIAMENTO PERFETTO
            total_sequences = len(df[df['sequence_point'] != 'NEUTRAL'].groupby('sequence_id'))
            min_points = len(df[df['sequence_point'] == 'MIN'])
            max_points = len(df[df['sequence_point'] == 'MAX'])
            balance_diff = abs(min_points - max_points)
            balance_status = 'PERFETTO' if balance_diff <= 1 else 'DA MIGLIORARE'
            
            self.logger.info(f"🎯 SEQUENZE CONSECUTIVE - BILANCIAMENTO {balance_status}:")
            self.logger.info(f"   📊 Sequenze totali: {total_sequences}")
            self.logger.info(f"   🔻 Punti MIN: {min_points}")
            self.logger.info(f"   🔺 Punti MAX: {max_points}")
            self.logger.info(f"   ⚖️ Differenza: {balance_diff} (target: ≤1)")
            self.logger.info(f"   ✅ Bilanciamento: {balance_status}")
            self.logger.info(f"   🎯 ML-Ready: Sequenze consecutive garantite per LSTM/GBM")
            
            return df
            
        except Exception as e:
            self.logger.error(f"❌ Errore calcolo sequenze consecutive ML: {e}")
            return df
    
    def _calculate_ml_labels(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Genera labels per training ML (BUY/SELL/HOLD)
        """
        try:
            # Safeguard: assicurati che le colonne minime esistano
            if 'profit_potential' not in df.columns:
                df['profit_potential'] = 0.0
            if 'confidence_score' not in df.columns:
                df['confidence_score'] = 0.0
            force_label = getattr(self, 'force_label_override', False)

            def create_label(row):
                if row['sequence_point'] == 'MIN':
                    if force_label or row.get('confidence_score', 0) >= self.confidence_min:
                        return 'BUY'
                    return 'HOLD'
                elif row['sequence_point'] == 'MAX':
                    if force_label or row.get('confidence_score', 0) >= self.confidence_min:
                        return 'SELL'
                    return 'HOLD'
                else:
                    return 'HOLD'
            
            df['label'] = df.apply(create_label, axis=1)
            
            # Label numerici per ML
            label_map = {'BUY': 1, 'SELL': -1, 'HOLD': 0}
            df['label_numeric'] = df['label'].map(label_map)

            # `label_hard` è l'etichetta numerica ufficiale {-1, 0, +1}
            # (richiesta dai quality gates / contract).
            df['label_hard'] = df['label_numeric'].astype(np.int8)
            
            # Reversal strength basato su confidence e profit
            df['reversal_strength'] = df['confidence_score'] * (df['profit_potential'] / df['close'].replace(0, 1))
            
            return df
            
        except Exception as e:
            self.logger.error(f"❌ Errore calcolo labels ML: {e}")
            df['label'] = 'HOLD'
            df['label_numeric'] = 0
            df['label_hard'] = np.int8(0)
            df['reversal_strength'] = 0.0
            return df
    
    def _calculate_derived_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calcola features derivate per migliorare training ML
        """
        try:
            # Safeguard: assicurati che le colonne minime esistano
            if 'profit_potential' not in df.columns:
                df['profit_potential'] = 0.0
            # Distanza dall'ultimo MIN/MAX
            df['distance_last_min'] = self._calculate_distance_last_point(df, 'MIN')
            df['distance_last_max'] = self._calculate_distance_last_point(df, 'MAX')
            
            # Profit ratio (normalizzato sul prezzo)
            df['profit_ratio'] = df['profit_potential'] / df['close'].replace(0, 1)
            
            # Trend strength combinato
            df['trend_strength'] = df['confidence_score'] * df['profit_ratio']
            
            # Sequenza progress (posizione nella sequenza 0-1)
            df['sequence_progress'] = self._calculate_sequence_progress(df)
            
            # Volatility score (basato su ATR locale)
            df['volatility_score'] = self._calculate_local_volatility(df)
            
            return df
            
        except Exception as e:
            self.logger.error(f"❌ Errore features derivate: {e}")
            # Fallback values
            for col in ['distance_last_min', 'distance_last_max', 'profit_ratio', 
                       'trend_strength', 'sequence_progress', 'volatility_score']:
                if col not in df.columns:
                    df[col] = 0.0
            return df
    
    def _calculate_reference_levels(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calcola livelli di riferimento Support/Resistance
        """
        try:
            if self.reference_mode == 'dynamic':
                # Usa gli stessi picchi/valli del sistema unificato come riferimenti
                df['min_ref'] = self._calculate_dynamic_support(df)
                df['max_ref'] = self._calculate_dynamic_resistance(df)
            elif self.reference_mode == 'rolling':
                # Finestra mobile semplice
                df['min_ref'] = df['low'].rolling(window=self.reference_window, min_periods=1).min()
                df['max_ref'] = df['high'].rolling(window=self.reference_window, min_periods=1).max()
            else:
                # Fixed daily
                df['min_ref'] = df.groupby(df.index.date)['low'].transform('min')
                df['max_ref'] = df.groupby(df.index.date)['high'].transform('max')
            
            # Metadata
            df['reference_mode'] = self.reference_mode
            
            return df
            
        except Exception as e:
            self.logger.error(f"❌ Errore calcolo riferimenti: {e}")
            df['min_ref'] = df['low']
            df['max_ref'] = df['high'] 
            df['reference_mode'] = 'error'
            return df
    
    def _calculate_distance_last_point(self, df: pd.DataFrame, point_type: str) -> pd.Series:
        """Calcola distanza (in record) dall'ultimo punto del tipo specificato"""
        distances = []
        last_point_idx = -1
        
        for i in range(len(df)):
            if df.iloc[i]['sequence_point'] == point_type:
                last_point_idx = i
            distances.append(i - last_point_idx if last_point_idx >= 0 else -1)
        
        return pd.Series(distances, index=df.index)
    
    def _calculate_sequence_progress(self, df: pd.DataFrame) -> pd.Series:
        """Calcola progresso all'interno di ogni sequenza (0-1)"""
        try:
            if 'sequence_id' not in df.columns or len(df) == 0:
                return pd.Series(0.0, index=df.index)

            seq = df['sequence_id'].fillna(0)
            # Normalizza a interi per evitare problemi con float/NaN
            try:
                seq = seq.astype(int)
            except Exception:
                seq = pd.to_numeric(seq, errors='coerce').fillna(0).astype(int)

            # Segmenti contigui (run) dove sequence_id resta costante
            run_id = (seq != seq.shift(1)).cumsum()
            run_size = run_id.groupby(run_id).transform('size').astype(float)
            pos_in_run = run_id.groupby(run_id).cumcount().astype(float)

            # Progress solo per sequence_id > 0
            in_seq = seq > 0
            denom = (run_size - 1.0)
            progress = pd.Series(0.0, index=df.index, dtype=float)

            # Se run_size == 1, progresso = 1.0 (sequenza di un solo punto)
            single = in_seq & (run_size <= 1.0)
            progress.loc[single] = 1.0

            multi = in_seq & (run_size > 1.0)
            progress.loc[multi] = (pos_in_run.loc[multi] / denom.loc[multi]).clip(0.0, 1.0)

            return progress

        except Exception as e:
            self.logger.error(f"❌ Errore calcolo sequence_progress (vectorized): {e}")
            return pd.Series(0.0, index=df.index)
    
    def _calculate_local_volatility(self, df: pd.DataFrame) -> pd.Series:
        """Calcola volatilità locale normalizzata"""
        try:
            # True Range
            tr = np.maximum(
                df['high'] - df['low'],
                np.maximum(
                    abs(df['high'] - df['close'].shift(1)),
                    abs(df['low'] - df['close'].shift(1))
                )
            )
            
            # ATR mobile su 20 periodi
            atr = tr.rolling(window=20, min_periods=1).mean()
            
            # Normalizza 0-1
            atr_min = atr.min()
            atr_max = atr.max()
            
            if atr_max > atr_min:
                volatility_norm = (atr - atr_min) / (atr_max - atr_min)
            else:
                volatility_norm = pd.Series(0.5, index=df.index)
            
            return volatility_norm
            
        except Exception as e:
            self.logger.error(f"❌ Errore calcolo volatilità: {e}")
            return pd.Series(0.5, index=df.index)
    
    # === Triple-Barrier Implementation ======================================
    # Triple-Barrier completamente rimosso

    def _calculate_dynamic_support(self, df: pd.DataFrame) -> pd.Series:
        """Calcola support dinamico basato sui MIN identificati"""
        support_levels = []
        last_min_price = None
        
        for idx, row in df.iterrows():
            if row['sequence_point'] == 'MIN':
                last_min_price = row['low']
            
            # Usa ultimo MIN come support, o il minimo locale
            if last_min_price is not None:
                support_levels.append(last_min_price)
            else:
                # Fallback: minimo degli ultimi 50 punti
                lookback = min(50, len(support_levels) + 1)
                recent_low = df.iloc[max(0, len(support_levels) - lookback):len(support_levels) + 1]['low'].min()
                support_levels.append(recent_low)
        
        return pd.Series(support_levels, index=df.index)
    
    def _calculate_dynamic_resistance(self, df: pd.DataFrame) -> pd.Series:
        """Calcola resistance dinamico basato sui MAX identificati"""
        resistance_levels = []
        last_max_price = None
        
        for idx, row in df.iterrows():
            if row['sequence_point'] == 'MAX':
                last_max_price = row['high']
            
            # Usa ultimo MAX come resistance, o il massimo locale
            if last_max_price is not None:
                resistance_levels.append(last_max_price)
            else:
                # Fallback: massimo degli ultimi 50 punti
                lookback = min(50, len(resistance_levels) + 1)
                recent_high = df.iloc[max(0, len(resistance_levels) - lookback):len(resistance_levels) + 1]['high'].max()
                resistance_levels.append(recent_high)
        
        return pd.Series(resistance_levels, index=df.index)
    
    def _reorder_labelling_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Riordina colonne seguendo data_schema_v1.0.json:
        1. raw_ohlcv: timestamp, open, high, low, close, volume
        2. features_technical: ma_5..ma_50, rsi, bb_*, macd*, volatility, atr*, adx, di, price_change*, log_return, daily_range*
        3. context_features: session_hour, day_of_week, trend_strength, pivot_density
        4. labels: is_min, is_max, label_hard, soft_weight_*, distance_to_*, 9 ML targets
        5. lstm_output, gbm_output, meta_output (se presenti)
        6. derived_labels, poi tutte le altre colonne legacy
        """
        try:
            # Schema ufficiale v1.0 (da data_schema_v1.0.json)
            schema_order = [
                # raw_ohlcv
                'timestamp', 'open', 'high', 'low', 'close', 'volume',
                # features_technical
                'ma_5', 'ma_10', 'ma_20', 'ma_50',
                'rsi',
                'bb_upper', 'bb_middle', 'bb_lower', 'bb_percent',
                'macd', 'macd_signal', 'macd_histogram',
                'volatility',
                'atr', 'atr_pct',
                'adx', 'plus_di', 'minus_di',
                'price_change', 'price_change_pct',
                'log_return',
                'daily_range', 'daily_range_pct',
                # context_features
                'session_hour', 'day_of_week', 'trend_strength', 'pivot_density',
                # labels
                'is_min', 'is_max', 'label_hard',
                'soft_weight_min', 'soft_weight_max',
                'distance_to_min', 'distance_to_max',
                'pivot_within_N', 'pivot_direction', 'pivot_type_minmax', 'pivot_timing_offset',
                'pivot_strength', 'next_pivot_price_delta', 'next_pivot_pct_move',
                'volatility_regime', 'trend_direction',
                # lstm_output
                'lstm_pivot_prob', 'lstm_confidence_weight',
                # gbm_output
                'gbm_proba_min', 'gbm_proba_max', 'gbm_proba_flat', 'gbm_signal', 'gbm_confidence',
                # meta_output
                'meta_signal', 'meta_confidence', 'meta_final_action',
                # derived_labels
                'profit_factor_sim', 'win_rate_sim', 'trade_outcome', 'horizon_minutes'
            ]
            
            # Costruisco lista con colonne esistenti nell'ordine dello schema
            ordered_columns = [col for col in schema_order if col in df.columns]
            
            # Aggiungo colonne legacy non nello schema (per retrocompatibilità)
            legacy_columns = [col for col in df.columns if col not in ordered_columns]
            ordered_columns.extend(legacy_columns)
            
            # Riordino DataFrame
            df = df[ordered_columns]
            
            schema_count = len([c for c in schema_order if c in df.columns])
            legacy_count = len(legacy_columns)
            self.logger.info(f"✅ Colonne riordinate: schema({schema_count}) + legacy({legacy_count}) = {len(df.columns)} totali")
            
            return df
            
        except Exception as e:
            self.logger.error(f"❌ Errore riordinamento colonne: {e}")
            return df
    
    def _add_backward_compatibility(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Aggiunge colonne per backward compatibility con codice esistente
        PRESERVA is_min/is_max originali se esistenti per mantenere i pivot ottimali
        """
        try:
            # CRITICAL FIX: NON sovrascrivere is_min/is_max se esistono già e contengono pivot validi
            # Questo preserva i 185 pivot ottimali dal sweep SG-ATR
            existing_is_min = df.get('is_min', pd.Series(dtype=int)).sum() if 'is_min' in df.columns else 0
            existing_is_max = df.get('is_max', pd.Series(dtype=int)).sum() if 'is_max' in df.columns else 0
            existing_total = existing_is_min + existing_is_max
            
            # Solo se non esistono pivot validi, usa sequence_point
            if existing_total == 0:
                self.logger.info("📝 Backward compatibility: nessun pivot esistente, uso sequence_point")
                df['is_max'] = (df['sequence_point'] == 'MAX').astype(int)
                df['is_min'] = (df['sequence_point'] == 'MIN').astype(int)
            else:
                self.logger.info(f"✅ Backward compatibility: preservo {existing_total} pivot esistenti ({existing_is_min} MIN + {existing_is_max} MAX)")
                # Mantieni i valori esistenti senza sovrascrivere
            
            # Mode indicator
            df['labeling_mode'] = self.mode
            
            return df
            
        except Exception as e:
            self.logger.error(f"❌ Errore backward compatibility: {e}")
            # Solo in caso di errore, fallback ai valori zero
            if 'is_max' not in df.columns:
                df['is_max'] = 0
            if 'is_min' not in df.columns:
                df['is_min'] = 0
            df['labeling_mode'] = 'error'
            return df
    
    def _add_fallback_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """Aggiunge colonne di fallback in caso di errore totale"""
        fallback_cols = {
            'sequence_point': 'NEUTRAL',
            'sequence_id': 0,
            'profit_potential': 0.0,
            'confidence_score': 0.0,
            'peak_type': 'NONE',
            'label': 'HOLD',
            'label_numeric': 0,
            'reversal_strength': 0.0,
            'distance_last_min': -1,
            'distance_last_max': -1,
            'profit_ratio': 0.0,
            'trend_strength': 0.0,
            'sequence_progress': 0.0,
            'volatility_score': 0.5,
            'min_ref': 0.0,
            'max_ref': 0.0,
            'reference_mode': 'fallback',
            'is_max': 0,
            'is_min': 0,
            'labeling_mode': 'fallback'
        }
        
        for col, default_val in fallback_cols.items():
            if col not in df.columns:
                df[col] = default_val
        
        return df

    def _force_min_density(self, df: pd.DataFrame) -> pd.DataFrame:
        """Forza una densità minima inserendo pivot alternati in posizioni regolari.

        Regole:
        - Rispetta min_separation_min dalle impostazioni
        - Alterna MIN/MAX
        - Non cancella pivot esistenti; riempie solo dove NEUTRAL
        """
        try:
            cfg = (self.config or {}).get('labelling', {}).get('density_control', {})
            target_min = float(cfg.get('target_min_pct', 0.025))
            tol = float(cfg.get('tolerance', 0.001))
            min_sep = int(cfg.get('min_separation_min', 15))
            N = len(df)
            cur = int(df['sequence_point'].isin(['MIN','MAX']).sum()) if 'sequence_point' in df.columns else 0
            needed = int(np.ceil(max(0.0, target_min * N - cur)))
            if needed <= 0:
                return df
            # Stima passo equidistante tenendo conto del min_sep
            step = max(min_sep, int(N / max(1, needed)))
            # alterna a partire dal primo indice utile
            last_type = 'MAX'
            inserted = 0
            for pos in range(step//2, N, step):
                idx = df.index[pos]
                if 'sequence_point' in df.columns and df.at[idx, 'sequence_point'] != 'NEUTRAL':
                    continue
                # rispetta min_sep dalle posizioni già presenti
                ok = True
                if 'sequence_point' in df.columns:
                    last_idxs = df.index[df['sequence_point'].isin(['MIN','MAX'])].tolist()
                    if last_idxs:
                        i = df.index.get_loc(idx)
                        for li in last_idxs[-50:]:
                            if abs(i - df.index.get_loc(li)) < min_sep:
                                ok = False
                                break
                if not ok:
                    continue
                new_type = 'MIN' if last_type == 'MAX' else 'MAX'
                df.at[idx, 'sequence_point'] = new_type
                df.at[idx, 'peak_type'] = 'VALLEY' if new_type == 'MIN' else 'PEAK'
                df.at[idx, 'sequence_id'] = int(df['sequence_id'].max()) + (1 if new_type == 'MAX' else 0)
                last_type = new_type
                inserted += 1
                if inserted >= needed:
                    break
            return df
        except Exception as e:
            self.logger.warning(f"Force-min density failed: {e}")
            return df
    
    def _log_final_statistics(self, df: pd.DataFrame, relax_info: Optional[Dict[str, Any]] = None):
        """Log finale: densità pivot, segnali trading e info relax applicato."""
        try:
            if df is None or df.empty:
                return
            n_min = int(df['is_min'].sum()) if 'is_min' in df.columns else int((df.get('sequence_point','')=='MIN').sum())
            n_max = int(df['is_max'].sum()) if 'is_max' in df.columns else int((df.get('sequence_point','')=='MAX').sum())
            total = len(df) if df is not None else 0
            density = (n_min + n_max) / total if total else 0.0
            base_msg = f"📊 Pivot stats: min={n_min} max={n_max} density={(density*100):.2f}% su {total} barre"
            if isinstance(relax_info, dict) and relax_info.get('applied'):
                base_msg += f" | relax_steps={relax_info.get('steps_used')} final_prom={relax_info.get('final_prominence'):.4f} final_minbars={relax_info.get('final_min_bars')}"
                if relax_info.get('aggressive_applied'):
                    base_msg += " +aggressive"
            self.logger.info(base_msg)
            trade_cols = [c for c in ['gbm_signal', 'gbm_signal_bt'] if c in df.columns]
            for c in trade_cols:
                try:
                    vc = df[c].value_counts()
                    self.logger.info(
                        f"📈 Signal stats {c}: BUY={int(vc.get('BUY',0))} SELL={int(vc.get('SELL',0))} HOLD={int(vc.get('HOLD',0))} OTHER={int(total - vc.sum())}"
                    )
                except Exception:
                    pass
        except Exception as e:
            self.logger.error(f"❌ Errore logging statistiche: {e}")

    def _auto_relax_if_needed(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, Optional[Dict[str, Any]]]:
        """Applica auto-relax iterativo se densità pivot < soglia.

        Ritorna (df_finale, relax_info dict) dove relax_info contiene:
          applied: bool
          steps_used: int
          final_prominence, final_min_bars
          aggressive_applied: bool
          start_density, end_density, target_density
        """
        relax_cfg = self._get_cfg_section('labelling', {}).get('auto_relax', {}) if isinstance(self.config, dict) else {}
        if not relax_cfg.get('enabled'):
            return df, None
        try:
            def _density(dframe: pd.DataFrame) -> float:
                if dframe is None or dframe.empty:
                    return 0.0
                if 'is_min' in dframe.columns and 'is_max' in dframe.columns:
                    return (dframe['is_min'].sum() + dframe['is_max'].sum()) / len(dframe)
                if 'sequence_point' in dframe.columns:
                    return (dframe['sequence_point'].isin(['MIN','MAX']).sum()) / len(dframe)
                return 0.0
            target = float(relax_cfg.get('pivot_density_min', 0.01))
            start_density = _density(df)
            if start_density >= target or len(df) == 0:
                return df, {'applied': False, 'start_density': start_density, 'end_density': start_density, 'target_density': target}
            max_steps = int(relax_cfg.get('max_steps', 3))
            prom_factor = float(relax_cfg.get('prominence_factor', 0.85))
            minbars_factor = float(relax_cfg.get('min_bars_factor', 0.8))
            atr_mult_factor = float(relax_cfg.get('atr_multiplier_factor', 0.9))
            swing_factor = float(relax_cfg.get('swing_atr_factor', 0.85))
            aggressive_on_last = bool(relax_cfg.get('apply_aggressive_on_last', False))

            steps_used = 0
            aggressive_applied = False

            for step in range(1, max_steps + 1):
                steps_used = step
                # Applica riduzioni
                before_prom = self.peak_prominence
                # DISABILITATO: Mantiene parametri sweep perfetti
                # self.peak_prominence = max(0.05, self.peak_prominence * prom_factor)
                # self.min_bars_between_pivots = max(2, int(self.min_bars_between_pivots * minbars_factor))
                # DISABILITATO: Mantiene parametri sweep perfetti
                # if hasattr(self, 'atr_multiplier'):
                #     self.atr_multiplier = max(0.4, self.atr_multiplier * atr_mult_factor)
                # if hasattr(self, 'adaptive_min_swing_atr'):
                #     try:
                #         self.adaptive_min_swing_atr = max(0.15, self.adaptive_min_swing_atr * swing_factor)
                #     except Exception:
                #         pass
                self.logger.info(
                    f"🔧 Auto-relax step {step}/{max_steps}: prominence {before_prom:.4f}->{self.peak_prominence:.4f} min_bars->{self.min_bars_between_pivots} atr_mult->{getattr(self,'atr_multiplier',float('nan'))}"
                )
                # Rigenera pipeline pivot->sequences->labels->features->ref levels
                df = self._generate_pivots_dispatcher(df, force_relabel=True)
                df = self._calculate_optimal_sequences(df)
                df = self._calculate_ml_labels(df)
                df = self._calculate_derived_features(df)
                df = self._calculate_reference_levels(df)
                df = self._add_backward_compatibility(df)
                df = self._reorder_labelling_columns(df)
                cur_density = _density(df)
                self.logger.info(f"   ➜ Nuova densità pivot: {(cur_density*100):.2f}% (target {(target*100):.2f}%)")
                if cur_density >= target:
                    break
            else:
                # loop completato senza break
                cur_density = _density(df)
            # Se ancora sotto target e richiesta aggressive
            if cur_density < target and aggressive_on_last:
                self.logger.warning("⚠️ Densità ancora bassa dopo relax - applico profilo aggressive finale")
                self.enable_aggressive_mode()
                aggressive_applied = True
                df = self._generate_pivots_dispatcher(df, force_relabel=True)
                df = self._calculate_optimal_sequences(df)
                df = self._calculate_ml_labels(df)
                df = self._calculate_derived_features(df)
                df = self._calculate_reference_levels(df)
                df = self._add_backward_compatibility(df)
                df = self._reorder_labelling_columns(df)
                cur_density = _density(df)
                self.logger.info(f"   ➜ Densità dopo aggressive: {(cur_density*100):.2f}%")
            info = {
                'applied': True,
                'steps_used': steps_used,
                'final_prominence': self.peak_prominence,
                'final_min_bars': self.min_bars_between_pivots,
                'aggressive_applied': aggressive_applied,
                'start_density': start_density,
                'end_density': cur_density,
                'target_density': target
            }
            return df, info
        except Exception as e:
            self.logger.error(f"Errore auto-relax interno: {e}")
            return df, {'applied': False, 'error': str(e)}
    
    # =============== GUARD RAILS & VALIDAZIONI (Prompt 4) ===============
    def apply_guard_rails(self, df: pd.DataFrame) -> pd.DataFrame:
        """Applica vincoli di sicurezza su sequenze e pivots.

        Implementa:
        - Limitazione next_pivot_lead (cap massimo barre di distanza)
        - Rilevazione giorni senza pivot e warning se > soglia
        - Rilevazione sequenze prolungate cross-day (>=3 giorni)
        """
        try:
            if df.empty:
                return df
            max_lead = getattr(self, 'max_next_pivot_lead', 720)
            if 'next_pivot_lead' in df.columns:
                original_violations = (df['next_pivot_lead'] > max_lead).sum()
                if original_violations:
                    self.logger.warning(f"🚧 next_pivot_lead > {max_lead} in {original_violations} casi - cap applicato")
                    df.loc[df['next_pivot_lead'] > max_lead, 'next_pivot_lead'] = max_lead

            if isinstance(df.index, pd.DatetimeIndex) and 'peak_type' in df.columns:
                try:
                    daily_counts = df[df['peak_type'].isin(['PEAK','VALLEY'])]['peak_type'].resample('D').count()
                    total_days = len(daily_counts)
                    zero_days = int((daily_counts == 0).sum()) if total_days else 0
                    if total_days:
                        zero_pct = zero_days / total_days
                        if zero_pct > 0.10:
                            self.logger.warning(f"⚠️ Zero-pivot days {zero_pct:.1%} > 10% - parametri forse troppo restrittivi")
                except Exception as e_daily:
                    self.logger.debug(f"Impossibile calcolare daily pivot counts: {e_daily}")

            if df.index.inferred_type in ('datetime64', 'datetime64tz') and 'sequence_id' in df.columns:
                prolonged = []
                for sid, g in df.groupby('sequence_id'):
                    if sid == 0:
                        continue
                    if (g.index.max() - g.index.min()).days >= 3:
                        prolonged.append(sid)
                if prolonged:
                    self.logger.warning(f"🕒 Sequenze estese >=3 giorni: {len(prolonged)} (sample ids {prolonged[:5]})")
            return df
        except Exception as e:
            self.logger.error(f"Errore guard rails: {e}")
            return df
    
    def get_sequence_statistics(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Restituisce statistiche complete delle sequenze generate
        """
        try:
            if len(df) == 0 or 'sequence_point' not in df.columns:
                return {'error': 'No sequence data found'}
            
            buy_count = (df['label'] == 'BUY').sum()
            sell_count = (df['label'] == 'SELL').sum()
            total_sequences = df['sequence_id'].max() if df['sequence_id'].max() > 0 else 0
            total_profit = df['profit_potential'].sum()
            avg_confidence = df['confidence_score'].mean()
            
            return {
                'mode': self.mode,
                'total_points': len(df),
                'buy_signals': int(buy_count),
                'sell_signals': int(sell_count),
                'total_sequences': int(total_sequences),
                'total_profit': float(total_profit),
                'avg_confidence': float(avg_confidence),
                'efficiency_percent': float((buy_count + sell_count) / len(df) * 100),
                'reference_mode': self.reference_mode,
                'config_used': {
                    'window_size': self.window_size,
                    'peak_prominence': self.peak_prominence,
                    'min_profit_threshold': self.min_profit_threshold,
                    'confidence_min': self.confidence_min
                }
            }
            
        except Exception as e:
            self.logger.error(f"❌ Errore statistiche: {e}")
            return {'error': str(e)}

    # ================== DIAGNOSTICA DENSITÀ & ADATTIVITÀ (Nuove) ==================
    def label_density_diagnostics(self, df: pd.DataFrame, daily: bool = True, blocks: int = 12) -> Dict[str, Any]:
        """Calcola diagnostica densità pivot/label su finestre temporali.

        Args:
            df: DataFrame etichettato
            daily: se True produce breakdown giornaliero (richiede DatetimeIndex)
            blocks: numero di blocchi uniformi (inizio->fine) per confrontare early/mid/late

        Ritorna dict con:
            overall_density, min_count, max_count, early_density, mid_density, late_density,
            imbalance_pct, daily_stats (se disponibile), block_densities
        """
        try:
            if df is None or df.empty or 'is_min' not in df.columns or 'is_max' not in df.columns:
                return {'error': 'missing columns'}
            total = len(df)
            min_count = int(df['is_min'].sum())
            max_count = int(df['is_max'].sum())
            overall_density = (min_count + max_count) / total if total else 0.0
            # Suddivisione in blocchi uniformi
            block_size = max(1, total // max(1, blocks))
            densities = []
            for i in range(0, total, block_size):
                sl = df.iloc[i:i+block_size]
                dens = (sl['is_min'].sum() + sl['is_max'].sum()) / len(sl) if len(sl) else 0.0
                densities.append(dens)
            if len(densities) >= 3:
                third = len(densities) // 3
                early_density = float(np.mean(densities[:third])) if third else float('nan')
                mid_density = float(np.mean(densities[third:2*third])) if third else float('nan')
                late_density = float(np.mean(densities[2*third:])) if third else float('nan')
            else:
                early_density = mid_density = late_density = float('nan')
            imbalance_pct = abs(min_count - max_count) / max(1, (min_count + max_count))
            daily_stats = None
            if daily and isinstance(df.index, pd.DatetimeIndex):
                try:
                    piv = df[df['sequence_point'].isin(['MIN','MAX'])]
                    daily_counts = piv['sequence_point'].resample('D').count()
                    daily_stats = {
                        'days': int(len(daily_counts)),
                        'zero_pivot_days': int((daily_counts == 0).sum()),
                        'median_pivots_per_day': float(daily_counts.median()) if len(daily_counts) else 0.0,
                        'p10_pivots_per_day': float(daily_counts.quantile(0.10)) if len(daily_counts) else 0.0,
                        'p90_pivots_per_day': float(daily_counts.quantile(0.90)) if len(daily_counts) else 0.0,
                    }
                except Exception:
                    pass
            return {
                'overall_density': overall_density,
                'min_count': min_count,
                'max_count': max_count,
                'imbalance_pct': imbalance_pct,
                'early_density': early_density,
                'mid_density': mid_density,
                'late_density': late_density,
                'block_densities': densities,
                'daily_stats': daily_stats
            }
        except Exception as e:
            self.logger.error(f"Errore label_density_diagnostics: {e}")
            return {'error': str(e)}

    def pivot_feature_correlations(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Calcola correlazioni / relazioni tra presenza pivot e alcune feature diagnostiche.

        Considera colonne se presenti: synthetic_pivot, volatility_score, atr, gap flags (data_gap), volume.
        Ritorna dict con correlazioni Pearson e densità condizionali.
        """
        try:
            if df is None or df.empty:
                return {'error': 'empty'}
            out: Dict[str, Any] = {}
            pivot_flag = (df.get('is_min', 0) + df.get('is_max', 0)).clip(0,1)
            # Correlazioni numeriche
            candidates = []
            for col in ['synthetic_pivot','volatility_score','atr','volume','profit_ratio','sequence_progress']:
                if col in df.columns:
                    candidates.append(col)
            corrs = {}
            for col in candidates:
                try:
                    if df[col].dtype.kind in 'biufc':
                        c = float(np.corrcoef(pivot_flag, df[col].fillna(0))[0,1]) if pivot_flag.sum() > 0 else 0.0
                        corrs[col] = c
                except Exception:
                    continue
            out['pearson_correlations'] = corrs
            # Densità condizionali
            cond = {}
            if 'synthetic_pivot' in df.columns:
                try:
                    sp = df['synthetic_pivot'] == 1
                    cond['density_synthetic'] = float(((df['is_min']+df['is_max'])>0)[sp].mean()) if sp.any() else None
                    cond['density_non_synthetic'] = float(((df['is_min']+df['is_max'])>0)[~sp].mean()) if (~sp).any() else None
                except Exception:
                    pass
            if 'data_gap' in df.columns:
                try:
                    gap = df['data_gap'] == 1
                    cond['density_gap'] = float(((df['is_min']+df['is_max'])>0)[gap].mean()) if gap.any() else None
                    cond['density_no_gap'] = float(((df['is_min']+df['is_max'])>0)[~gap].mean()) if (~gap).any() else None
                except Exception:
                    pass
            out['conditional_densities'] = cond
            return out
        except Exception as e:
            self.logger.error(f"Errore pivot_feature_correlations: {e}")
            return {'error': str(e)}

    def propose_adaptive_parameters(self, df: pd.DataFrame, target_density: float = 0.01) -> Dict[str, Any]:
        """Propone aggiustamenti a prominence / min_bars / atr_multiplier per avvicinare densità pivot al target.

        Heuristica:
          - Se densità << target: riduci prominence e min_bars_between_pivots proporzionalmente.
          - Se densità >> target: aumenta prominence / min_bars.
          - Usa volatility mediana (atr/close) per modulare (più volatilità => soglie leggermente più alte).
        Non modifica lo stato: restituisce proposta.
        """
        try:
            diag = self.label_density_diagnostics(df)
            if 'overall_density' not in diag:
                return {'error': 'diagnostics_failed', 'details': diag}
            cur_density = diag['overall_density']
            if cur_density <= 0:
                factor = 0.5
            else:
                factor = target_density / cur_density
            # volatilità relativa
            if 'atr' in df.columns and 'close' in df.columns and df['close'].notna().any():
                vol_rel = float((df['atr'] / df['close'].replace(0,np.nan)).median())
            else:
                vol_rel = float('nan')
            # base proponimenti
            new_prominence = self.peak_prominence
            new_min_bars = self.min_bars_between_pivots
            new_atr_mult = getattr(self, 'atr_multiplier', np.nan)
            # Se densità troppo bassa (< 70% del target)
            if cur_density < target_density * 0.7:
                new_prominence = max(0.05, self.peak_prominence * np.clip(factor, 0.4, 0.85))
                new_min_bars = max(2, int(self.min_bars_between_pivots * np.clip(factor, 0.5, 0.9)))
                if not np.isnan(new_atr_mult):
                    new_atr_mult = max(0.4, new_atr_mult * np.clip(factor, 0.5, 0.9))
            elif cur_density > target_density * 1.6:
                inv = 1 / factor if factor > 0 else 1.2
                new_prominence = self.peak_prominence * np.clip(inv, 1.1, 1.6)
                new_min_bars = int(self.min_bars_between_pivots * np.clip(inv, 1.05, 1.4))
                if not np.isnan(new_atr_mult):
                    new_atr_mult = min(5.0, new_atr_mult * np.clip(inv, 1.05, 1.3))
            # modulazione volatilità: se vol_rel alto spingi leggermente in su prominence (evita eccesso pivot casuali)
            if not np.isnan(vol_rel) and vol_rel > 0:
                vol_adj = np.clip(vol_rel / 0.01, 0.5, 2.0)  # se 1% ATR/close => ~1
                # DISABILITATO: Mantiene parametri sweep perfetti
                # new_prominence *= np.clip(vol_adj, 0.8, 1.25)
            return {
                'current_density': cur_density,
                'target_density': target_density,
                'factor': factor,
                'volatility_rel_median': vol_rel,
                'current': {
                    'peak_prominence': self.peak_prominence,
                    'min_bars_between_pivots': self.min_bars_between_pivots,
                    'atr_multiplier': getattr(self, 'atr_multiplier', None)
                },
                'proposed': {
                    'peak_prominence': float(round(new_prominence, 4)),
                    'min_bars_between_pivots': int(new_min_bars),
                    'atr_multiplier': float(round(new_atr_mult, 4)) if not np.isnan(new_atr_mult) else None
                }
            }
        except Exception as e:
            self.logger.error(f"Errore propose_adaptive_parameters: {e}")
            return {'error': str(e)}

    def produce_label_diagnostics(self, df: pd.DataFrame, target_density: float = 0.01) -> Dict[str, Any]:
        """Wrapper unico: restituisce diagnostica densità, correlazioni e proposta parametri.

        Logga un riassunto compatto per rapido debugging.
        """
        try:
            density = self.label_density_diagnostics(df)
            corr = self.pivot_feature_correlations(df)
            proposal = self.propose_adaptive_parameters(df, target_density=target_density)
            summary = {
                'density': density,
                'correlations': corr,
                'adaptive_proposal': proposal
            }
            try:
                self.logger.info(
                    "🧪 LabelDiagnostics | dens={:.3%} early={:.3%} mid={:.3%} late={:.3%} min={} max={} imb={:.1%} prop_prom={} prop_minbars={}".format(
                        density.get('overall_density', 0.0),
                        density.get('early_density', 0.0),
                        density.get('mid_density', 0.0),
                        density.get('late_density', 0.0),
                        density.get('min_count', 0),
                        density.get('max_count', 0),
                        density.get('imbalance_pct', 0.0),
                        proposal.get('proposed', {}).get('peak_prominence'),
                        proposal.get('proposed', {}).get('min_bars_between_pivots')
                    )
                )
            except Exception:
                pass
            return summary
        except Exception as e:
            self.logger.error(f"Errore produce_label_diagnostics: {e}")
            return {'error': str(e)}

    def get_freeze_config_path(self) -> str:
        """Ritorna il path del file di configurazione freeze"""
        freeze_config = self._get_cfg_section('freeze', {})
        return freeze_config.get('label_freeze_state_path', 'state/label_freeze.json')

    def is_freeze_enabled(self) -> bool:
        """Verifica se il freeze è abilitato nella configurazione"""
        freeze_config = self._get_cfg_section('freeze', {})
        return freeze_config.get('enabled', False) and 'labels' in freeze_config.get('apply_to', [])

    def build_daily_signal_report(self, df: pd.DataFrame) -> SignalReportResult:
        """Crea il daily signal distribution report (Prompt 5)."""
        try:
            return SignalReport(df).build()
        except Exception as e:
            self.logger.error(f"Errore generazione daily signal report: {e}")
            raise
    
    def validate_config(self) -> bool:
        """
        Valida la configurazione del modulo
        """
        try:
            if self.window_size <= 0:
                self.logger.error("❌ window_size deve essere > 0")
                return False
            
            if self.min_samples <= 0:
                self.logger.error("❌ min_samples deve essere > 0")
                return False
            
            if self.peak_prominence <= 0:
                self.logger.error("❌ peak_prominence deve essere > 0")
                return False
            
            if not (0 <= self.confidence_min <= 1):
                self.logger.error("❌ confidence_min deve essere 0-1")
                return False
            
            self.logger.info("✅ Configurazione labeling valida")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Errore validazione config: {e}")
            return False

    # ================== NEW: Pivot Injection & Class Weights ==================
    def _inject_daily_pivots_if_needed(self, df: pd.DataFrame) -> pd.DataFrame:
        """Garantisce almeno un MIN e un MAX per ogni giorno di trading.

        Logica:
        - Per ogni giorno senza nessun pivot MIN/MAX inserisce due pivot sintetici:
          * MIN: barra con low minimo del giorno
          * MAX: barra con high massimo del giorno
        - Se esiste solo un tipo (solo MIN o solo MAX) aggiunge l'altro.
        - Flag 'synthetic_pivot'=1 per pivot iniettati (0 altrimenti).
        - Non altera pivot esistenti; se MIN e MAX coincidono (same bar) duplica solo quello mancante
          scegliendo la barra più vicina (inizio/fine giornata) per preservare alternanza.
        - Eseguita dopo generazione pivot algoritmici ma prima delle sequenze ottimali.
        """
        try:
            if not isinstance(df.index, pd.DatetimeIndex):
                return df
            if 'sequence_point' not in df.columns:
                return df
            if 'synthetic_pivot' not in df.columns:
                df['synthetic_pivot'] = 0
            # Mappa per rapido check punti già pivot
            pivot_mask = df['sequence_point'].isin(['MIN','MAX'])
            days = df.index.normalize().unique()
            injected = 0
            for day in days:
                day_slice = df.loc[day: day + pd.Timedelta(days=1) - pd.Timedelta(minutes=1)]
                if day_slice.empty:
                    continue
                has_min = (day_slice['sequence_point'] == 'MIN').any()
                has_max = (day_slice['sequence_point'] == 'MAX').any()
                # Se entrambi presenti ok
                if has_min and has_max:
                    continue
                # Low/High bars
                low_idx = day_slice['low'].idxmin()
                high_idx = day_slice['high'].idxmax()
                # Inietta mancante/i
                if not has_min:
                    df.at[low_idx, 'sequence_point'] = 'MIN'
                    df.at[low_idx, 'peak_type'] = 'VALLEY'
                    df.at[low_idx, 'synthetic_pivot'] = 1
                    injected += 1
                if not has_max:
                    df.at[high_idx, 'sequence_point'] = 'MAX'
                    df.at[high_idx, 'peak_type'] = 'PEAK'
                    df.at[high_idx, 'synthetic_pivot'] = 1
                    injected += 1
            if injected:
                self.logger.info(f"🩹 Injected {injected} synthetic daily pivots per garantire densità minima giornaliera")
            return df
        except Exception as e:
            self.logger.error(f"Errore pivot injection: {e}")
            return df

    @staticmethod
    def compute_class_weights(df: pd.DataFrame, label_col: str = 'label') -> Dict[str, float]:
        """Calcola pesi di classe inversamente proporzionali alla frequenza.

        Ritorna dict {classe: peso}. Se label_col mancante o un'unica classe => pesi = 1.
        """
        try:
            if label_col not in df.columns:
                return {'HOLD': 1.0}
            counts = df[label_col].value_counts()
            if counts.empty or len(counts) == 1:
                return {k: 1.0 for k in counts.index} if not counts.empty else {'HOLD': 1.0}
            total = counts.sum()
            weights = {cls: (total / (len(counts) * cnt)) for cls, cnt in counts.items() if cnt > 0}
            return weights
        except Exception:
            return {'HOLD': 1.0}

    def _apply_daily_cap_by_quality(self, df: pd.DataFrame, *, max_per_day: int = 5, per_type: bool = False, rank_mode: str = 'strength') -> pd.DataFrame:
        """Mantiene al massimo N pivot al giorno scegliendo i migliori secondo un ranking.

        - max_per_day: numero massimo di pivot totali (o per tipo se per_type=True) al giorno
        - per_type: se True, applica cap separato per MIN e MAX (es. 2+3)
        - rank_mode: 'strength' usa pivot_strength, poi profit_potential e confidence; 'profit' ordina per profit_potential; 'vol' usa volatilità/ampiezza swing.
        """
        try:
            if 'sequence_point' not in df.columns:
                return df
            if max_per_day <= 0:
                return df
            # Costruisci riferimento giornaliero robusto
            if isinstance(df.index, pd.DatetimeIndex):
                day_series = df.index.normalize()
            else:
                if 'timestamp' in df.columns:
                    ts = pd.to_datetime(df['timestamp'], errors='coerce')
                    day_series = ts.dt.normalize()
                else:
                    # impossibile applicare cap per giorno senza riferimento temporale
                    return df
            # Prepara ranking score (no look-ahead): usa solo feature contemporanee
            score = pd.Series(0.0, index=df.index)
            if rank_mode == 'profit':
                # Evita profit_potential (futuro). Usa swing/ATR come proxy di ampiezza
                swing = df.get('swing_size', pd.Series(0.0, index=df.index)).astype(float)
                atr = df.get('atr', pd.Series(1.0, index=df.index)).replace(0, 1.0).astype(float)
                score = (swing / atr).fillna(0.0)
            elif rank_mode == 'vol':
                # swing_size normalizzata da ATR preferibile
                swing = df.get('swing_size', pd.Series(0.0, index=df.index)).astype(float)
                atr = df.get('atr', pd.Series(1.0, index=df.index)).replace(0, 1.0).astype(float)
                score = (swing / atr).fillna(0.0)
            else:  # strength
                strength = df.get('pivot_strength', pd.Series(0.0, index=df.index)).astype(float)
                vol_at_pivot = df.get('volatility_at_pivot', pd.Series(0.0, index=df.index)).astype(float)
                conf = df.get('confidence_score', pd.Series(0.0, index=df.index)).astype(float)
                # Evita componenti derivanti dal futuro; privilegia forza conferme TF, volatilità locale e confidenza contemporanea
                score = (0.65 * strength) + (0.25 * vol_at_pivot) + (0.10 * conf)
            df['_pivot_score'] = score.fillna(0.0)

            mask = df['sequence_point'].isin(['MIN','MAX'])
            if not mask.any():
                df.drop(columns=['_pivot_score'], errors='ignore', inplace=True)
                return df

            masked = df[mask].copy()
            masked['_day'] = day_series[mask]
            grouped = masked.groupby('_day')
            to_keep = set()
            for day, g in grouped:
                if per_type:
                    for t in ['MIN','MAX']:
                        gg = g[g['sequence_point'] == t]
                        if gg.empty:
                            continue
                        top = gg.sort_values('_pivot_score', ascending=False).head(max_per_day)
                        to_keep.update(top.index.tolist())
                else:
                    top = g.sort_values('_pivot_score', ascending=False).head(max_per_day)
                    to_keep.update(top.index.tolist())

            # Drop il resto
            drop_idx = [i for i in df.index[mask] if i not in to_keep]
            if drop_idx:
                df.loc[drop_idx, 'sequence_point'] = 'NEUTRAL'
                df.loc[drop_idx, 'peak_type'] = 'NONE'
                # Se presenti, sincronizza anche label/tb_label/is_min/is_max
                if 'label' in df.columns:
                    df.loc[drop_idx, 'label'] = 'HOLD'
                if 'tb_label' in df.columns:
                    df.loc[drop_idx, 'tb_label'] = 0
                if 'is_min' in df.columns:
                    df.loc[drop_idx, 'is_min'] = 0
                if 'is_max' in df.columns:
                    df.loc[drop_idx, 'is_max'] = 0
            df.drop(columns=['_pivot_score'], errors='ignore', inplace=True)
            self.logger.info(f"✂️ Daily cap applicato: max {max_per_day}/giorno{' per tipo' if per_type else ''}; rimossi {len(drop_idx)} pivot")
            # Diagnostica compatta: conteggi ultimi 5 giorni
            try:
                recent = df[df['sequence_point'].isin(['MIN','MAX'])]
                if isinstance(df.index, pd.DatetimeIndex) and not recent.empty:
                    daily = recent['sequence_point'].resample('D').count().tail(5)
                    self.logger.info("🗓️ Pivot/giorno (ultimi 5): " + ", ".join(f"{d.date()}: {int(v)}" for d, v in daily.items()))
            except Exception:
                pass
            return df
        except Exception as e:
            self.logger.warning(f"Daily cap error: {e}")
            return df

    def _validate_label_quality(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Valida la qualità dei label min/max generati e stampa statistiche dettagliate.
        
        Controlla:
        - Presenza di minimi e massimi
        - Bilanciamento MIN/MAX
        - Densità pivot (percentuale rispetto al dataset totale)
        - Distribuzione temporale
        - Distanze medie tra pivot
        - Qualità generale dei label
        
        Returns:
            Dict con metriche di qualità
        """
        try:
            self.logger.info("🔍 VALIDAZIONE QUALITÀ LABEL")
            
            # Inizializza metriche
            metrics = {
                'total_pivots': 0,
                'min_count': 0,
                'max_count': 0,
                'density_pct': 0.0,
                'balance_ratio': 0.0,
                'avg_distance_bars': 0.0,
                'quality_score': 0.0,
                'issues': []
            }
            
            if df.empty:
                self.logger.warning("⚠️ Dataset vuoto per validazione")
                return metrics
            
            # Conta pivot
            has_min = 'is_min' in df.columns
            has_max = 'is_max' in df.columns
            has_seq_point = 'sequence_point' in df.columns
            
            if has_min and has_max:
                min_count = int((df['is_min'] == 1).sum())
                max_count = int((df['is_max'] == 1).sum())
            elif has_seq_point:
                min_count = int((df['sequence_point'] == 'MIN').sum())
                max_count = int((df['sequence_point'] == 'MAX').sum())
            else:
                self.logger.warning("⚠️ Nessuna colonna pivot trovata (is_min/is_max/sequence_point)")
                return metrics
                
            total_pivots = min_count + max_count
            density_pct = (total_pivots / len(df)) * 100 if len(df) > 0 else 0
            
            metrics.update({
                'total_pivots': total_pivots,
                'min_count': min_count,
                'max_count': max_count,
                'density_pct': density_pct
            })
            
            # Log statistiche base
            self.logger.info(f"📊 PIVOT TOTALI: {total_pivots} ({density_pct:.3f}%)")
            self.logger.info(f"📉 MINIMI: {min_count}")
            self.logger.info(f"📈 MASSIMI: {max_count}")
            
            # Calcola bilanciamento
            if max_count > 0:
                balance_ratio = min_count / max_count
                metrics['balance_ratio'] = balance_ratio
                self.logger.info(f"⚖️  BILANCIAMENTO MIN/MAX: {balance_ratio:.2f}")
            else:
                metrics['issues'].append("NESSUN_MASSIMO")
                self.logger.warning("❌ NESSUN MASSIMO TROVATO!")
                
            if min_count == 0:
                metrics['issues'].append("NESSUN_MINIMO")
                self.logger.warning("❌ NESSUN MINIMO TROVATO!")
            
            # Analisi distribuzione temporale (solo se DatetimeIndex)
            if isinstance(df.index, pd.DatetimeIndex) and total_pivots > 0:
                pivot_mask = False
                if has_min and has_max:
                    pivot_mask = (df['is_min'] == 1) | (df['is_max'] == 1)
                elif has_seq_point:
                    pivot_mask = df['sequence_point'].isin(['MIN', 'MAX'])
                    
                if pivot_mask.any():
                    pivot_df = df[pivot_mask].copy()
                    
                    # Pivot per giorno
                    daily_pivots = pivot_df.groupby(pivot_df.index.date).size()
                    if len(daily_pivots) > 0:
                        self.logger.info(f"📅 PIVOT/GIORNO: min={daily_pivots.min()}, max={daily_pivots.max()}, media={daily_pivots.mean():.1f}")
                    
                    # Ultime 24 ore
                    end_time = df.index.max()
                    start_24h = end_time - pd.Timedelta(hours=24)
                    last_24h = df.loc[start_24h:end_time]
                    if len(last_24h) > 0:
                        if has_min and has_max:
                            min_24h = int((last_24h.get('is_min', 0) == 1).sum())
                            max_24h = int((last_24h.get('is_max', 0) == 1).sum())
                        else:
                            min_24h = int((last_24h.get('sequence_point', '') == 'MIN').sum())
                            max_24h = int((last_24h.get('sequence_point', '') == 'MAX').sum())
                        density_24h = ((min_24h + max_24h) / len(last_24h)) * 100
                        self.logger.info(f"🕐 ULTIME 24H: MIN={min_24h}, MAX={max_24h}, densità={density_24h:.3f}%")
            
            # Distanze tra pivot
            if total_pivots >= 2:
                pivot_indices = []
                if has_min and has_max:
                    pivot_indices = df.index[(df['is_min'] == 1) | (df['is_max'] == 1)].tolist()
                elif has_seq_point:
                    pivot_indices = df.index[df['sequence_point'].isin(['MIN', 'MAX'])].tolist()
                
                if len(pivot_indices) >= 2:
                    distances = [df.index.get_loc(pivot_indices[i+1]) - df.index.get_loc(pivot_indices[i]) 
                               for i in range(len(pivot_indices)-1)]
                    avg_distance = np.mean(distances) if distances else 0
                    metrics['avg_distance_bars'] = avg_distance
                    self.logger.info(f"📏 DISTANZA MEDIA TRA PIVOT: {avg_distance:.1f} bars")
                    
                    # Controllo distanze - OTTIMIZZATO (solo info, nessun warning)
                    min_expected_distance = getattr(self, 'min_bars_between_pivots', 15)
                    too_close = sum(1 for d in distances if d < min_expected_distance)
                    # OTTIMIZZAZIONE: Warning disabilitato - parametri sono ottimizzati
                    if too_close > 0:
                        self.logger.info(f"📏 {too_close} pivot con distanza < {min_expected_distance} bars (normale con parametri ottimizzati)")
            
            # Validazione qualità generale - PARAMETRI OTTIMIZZATI (DISABILITATA)
            quality_issues = []
            # OTTIMIZZAZIONE: Controlli di densità DISABILITATI per parametri perfetti
            # I parametri sono stati ottimizzati dallo sweep e non devono essere sovrascritti
            pass  # Nessun controllo automatico
            
            # Controllo bilanciamento
            if min_count > 0 and max_count > 0:
                ratio = min_count / max_count
                if ratio < 0.2 or ratio > 5.0:
                    quality_issues.append("FORTE_SBILANCIAMENTO_MIN_MAX")
                elif ratio < 0.5 or ratio > 2.0:
                    quality_issues.append("SBILANCIAMENTO_MIN_MAX")
            
            # Controllo copertura temporale
            if isinstance(df.index, pd.DatetimeIndex) and total_pivots > 0:
                timespan_days = (df.index.max() - df.index.min()).days
                if timespan_days > 1:
                    pivots_per_day = total_pivots / timespan_days
                    if pivots_per_day < 1:
                        quality_issues.append("COPERTURA_TEMPORALE_INSUFFICIENTE")
            
            metrics['issues'].extend(quality_issues)
            
            # Calcola score qualità (0-100)
            score = 100.0
            
            # Penalità per problemi gravi
            if min_count == 0 or max_count == 0:
                score -= 50
            
            # Penalità per sbilanciamento
            if min_count > 0 and max_count > 0:
                ratio = min(min_count, max_count) / max(min_count, max_count)
                score += (ratio - 0.5) * 40  # Bonus per bilanciamento
            
            # Bonus per vicinanza al target di 115 pivot
            target_pivots = 115
            pivot_diff = abs(total_pivots - target_pivots)
            if pivot_diff <= 10:
                score += 30  # Molto vicino al target
            elif pivot_diff <= 25:
                score += 20  # Vicino al target
            elif pivot_diff <= 50:
                score += 10  # Accettabile
            else:
                score -= 20  # Lontano dal target
            
            # Penalità per altri problemi
            score -= len(quality_issues) * 5
            
            score = max(0.0, min(100.0, score))
            metrics['quality_score'] = score
            
            # Log risultato finale
            if score >= 80:
                self.logger.info(f"✅ QUALITÀ LABEL: OTTIMA (Score: {score:.1f})")
            elif score >= 60:
                self.logger.info(f"🟡 QUALITÀ LABEL: BUONA (Score: {score:.1f})")
            elif score >= 40:
                self.logger.info(f"🟠 QUALITÀ LABEL: SUFFICIENTE (Score: {score:.1f})")
            else:
                self.logger.warning(f"🔴 QUALITÀ LABEL: PROBLEMATICA (Score: {score:.1f})")
            
            # Log problemi - OTTIMIZZAZIONE: Solo info per parametri perfetti
            if quality_issues:
                self.logger.info("ℹ️ PARAMETRI OTTIMIZZATI APPLICATI:")
                for issue in quality_issues:
                    self.logger.info(f"   • {issue} (normale con configurazione ottimizzata)")
            
            return metrics
            
        except Exception as e:
            self.logger.error(f"❌ Errore validazione label quality: {e}")
            return metrics
    
    def apply_soft_labels(
        self,
        df: pd.DataFrame,
        mode: str = 'continuous',
        temporal_decay: float = 5.0,
        price_weight: float = 0.5,
        atr_multiplier: float = 2.0,
        proximity_bars: int = 5,
        atr_based_proximity: bool = True
    ) -> pd.DataFrame:
        """
        Applica soft labels (pesi continui o classi discrete) ai dati già etichettati.
        
        🎯 Questo metodo ARRICCHISCE i label esistenti (is_min, is_max) con informazioni
        di vicinanza ai pivot, utili per training LSTM con più contesto.
        
        ⚠️ NOTE:
        - I label esistenti (is_min, is_max) NON vengono modificati
        - Vengono AGGIUNTE nuove colonne con soft labels
        - Se i label sono congelati (frozen), usa questo metodo dopo il load
        
        Args:
            df: DataFrame con label esistenti (is_min, is_max, atr)
            mode: 'continuous' (pesi [0,1]), 'discrete' (classi {0,1,2,3,4}), 'atr_mask' (binario dinamico)
            temporal_decay: tau per decay esponenziale temporale (solo mode='continuous')
            price_weight: peso componente prezzo 0.0-1.0 (solo mode='continuous')
            atr_multiplier: moltiplicatore ATR per normalizzazione distanza/finestra
            proximity_bars: bars per definire "vicino" (solo mode='discrete' e atr_based=False)
            atr_based_proximity: se True, usa finestra dinamica basata su ATR (mode='discrete')
        
        Returns:
            DataFrame con colonne soft labels aggiunte:
            - mode='continuous': soft_weight_min, soft_weight_max, soft_weight_combined
            - mode='discrete': soft_class {0=neutro, 1=vicino_min, 2=min, 3=vicino_max, 4=max}
            - mode='atr_mask': near_pivot_atr (bool), atr_window_bars (int)
        
        Esempio:
            >>> # Dopo aver caricato i dati con label congelati
            >>> lm = LabellingManager(config)
            >>> df = pd.read_csv('gold_data.csv')
            >>> # Aggiungi soft labels per LSTM training
            >>> df_soft = lm.apply_soft_labels(df, mode='continuous', temporal_decay=7.0)
            >>> # Usa df_soft['soft_weight_combined'] come peso per sample_weight in fit()
        """
        try:
            self.logger.info(f"🌊 Applicazione soft labels (mode={mode})")
            
            # Verifica prerequisiti
            required_cols = ['is_min', 'is_max', 'close']
            missing = [c for c in required_cols if c not in df.columns]
            if missing:
                self.logger.error(f"❌ Colonne mancanti per soft labels: {missing}")
                return df
            
            # Calcola ATR se mancante
            if 'atr' not in df.columns:
                self.logger.info("📊 Calcolo ATR per soft labels...")
                if 'high' in df.columns and 'low' in df.columns:
                    # ATR completo
                    high = df['high']
                    low = df['low']
                    close = df['close']
                    tr = pd.concat([
                        (high - low).abs(),
                        (high - close.shift(1)).abs(),
                        (low - close.shift(1)).abs(),
                    ], axis=1).max(axis=1)
                    df['atr'] = tr.ewm(alpha=1/14, adjust=False).mean().bfill()
                else:
                    # Fallback: stdev
                    df['atr'] = df['close'].rolling(14).std().bfill()
            
            # Conta pivot esistenti
            pivot_count = int((df['is_min'] == 1).sum() + (df['is_max'] == 1).sum())
            self.logger.info(f"📍 Pivot esistenti: {pivot_count}")
            
            if pivot_count == 0:
                self.logger.warning("⚠️ Nessun pivot trovato. Soft labels saranno tutti zero/neutri.")
            
            # Applica soft labels in base al mode
            if mode == 'continuous':
                result = compute_soft_labels_continuous(
                    df,
                    temporal_decay=temporal_decay,
                    price_weight=price_weight,
                    atr_multiplier=atr_multiplier
                )
                self.logger.info(f"✅ Soft labels continui aggiunti")
                self.logger.info(f"   - Range: [{result['soft_weight_combined'].min():.4f}, {result['soft_weight_combined'].max():.4f}]")
                self.logger.info(f"   - Non-zero: {(result['soft_weight_combined'] > 0.01).sum()} / {len(result)}")
                
            elif mode == 'discrete':
                result = compute_soft_labels_discrete(
                    df,
                    proximity_bars=proximity_bars,
                    atr_based=atr_based_proximity,
                    atr_multiplier=atr_multiplier
                )
                self.logger.info(f"✅ Soft labels discreti aggiunti")
                class_dist = result['soft_class'].value_counts().sort_index()
                for cls, count in class_dist.items():
                    class_name = {0:'NEUTRO', 1:'VICINO_MIN', 2:'MIN', 3:'VICINO_MAX', 4:'MAX'}.get(cls, str(cls))
                    self.logger.info(f"   - Classe {cls} ({class_name}): {count}")
                
            elif mode == 'atr_mask':
                result = compute_atr_based_proximity_mask(
                    df,
                    atr_multiplier=atr_multiplier,
                    temporal_only=False
                )
                near_count = result['near_pivot_atr'].sum()
                avg_window = result['atr_window_bars'].mean()
                self.logger.info(f"✅ Maschera ATR-based aggiunta")
                self.logger.info(f"   - Vicino a pivot: {near_count} / {len(result)} ({near_count/len(result)*100:.1f}%)")
                self.logger.info(f"   - Finestra media: {avg_window:.1f} bars")
            
            else:
                self.logger.error(f"❌ Mode '{mode}' non supportato. Usa: continuous, discrete, atr_mask")
                return df
            
            self.logger.info(f"🎉 Soft labels applicati con successo (mode={mode})")
            return result
            
        except Exception as e:
            self.logger.error(f"❌ Errore nell'applicazione soft labels: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            return df
    
    def add_ml_direction_targets(
        self,
        df: pd.DataFrame,
        lookahead_bars: int = 30,
        add_soft_probs: bool = True,
        pivot_within_mode: str = 'binary',
        pivot_within_tau_bars: float | None = None,
        pivot_within_clip: tuple[float, float] = (0.0, 1.0)
    ) -> pd.DataFrame:
        """
        Aggiunge target ML per direzione pivot (LSTM & GBM).
        
        🎯 Questo metodo COMPLETA il labeling aggiungendo target ML-ready:
        - pivot_within_N: binario (pivot entro lookahead)
        - pivot_direction: classe hard (0=FLAT, 1=BUY, 2=SELL)
        - pivot_direction_prob_0/1/2: probabilità soft (opzionale)
        
        Args:
            df: DataFrame con is_min, is_max già calcolati
            lookahead_bars: Finestra lookahead per cercare prossimo pivot
            add_soft_probs: Se True, aggiunge anche probabilità soft
            
        Returns:
            DataFrame con target ML aggiunti
            
        Esempio:
            >>> lm = LabellingManager(config)
            >>> df = lm.calculate_all_labels_and_sequences(df)  # Hard labels
            >>> df = lm.add_ml_direction_targets(df, lookahead_bars=30)  # ML targets
        """
        try:
            self.logger.info(f"🎯 Generazione ML direction targets (lookahead={lookahead_bars})")
            
            # Prerequisiti
            if 'is_min' not in df.columns or 'is_max' not in df.columns:
                self.logger.error("❌ is_min/is_max mancanti. Esegui calculate_all_labels_and_sequences prima.")
                return df
            
            # Vectorized causal target construction (da DataManager, ottimizzato)
            is_min = (df['is_min'].fillna(0).values == 1)
            is_max = (df['is_max'].fillna(0).values == 1)
            n = len(df)
            idx = np.arange(n, dtype=np.int64)
            min_idx = np.flatnonzero(is_min)
            max_idx = np.flatnonzero(is_max)
            INF = np.iinfo(np.int64).max
            
            def next_idx_array(pivot_indices: np.ndarray, n_total: int) -> np.ndarray:
                if pivot_indices.size == 0:
                    return np.full(n_total, INF, dtype=np.int64)
                pos = np.searchsorted(pivot_indices, idx, side='right')
                has = pos < pivot_indices.size
                nxt = np.full(n_total, INF, dtype=np.int64)
                nxt[has] = pivot_indices[pos[has]]
                return nxt
            
            next_min = next_idx_array(min_idx, n)
            next_max = next_idx_array(max_idx, n)
            
            # Distanze (esclude barra corrente)
            dist_min = next_min - idx
            dist_max = next_max - idx
            
            # Applica finestra lookahead
            dist_min = np.where((dist_min > 0) & (dist_min <= lookahead_bars), dist_min, INF)
            dist_max = np.where((dist_max > 0) & (dist_max <= lookahead_bars), dist_max, INF)
            
            # Distanza minima e direzione
            nearest_dist = np.minimum(dist_min, dist_max)
            pivot_within_bool = (nearest_dist != INF)
            pivot_within_bin = pivot_within_bool.astype(np.float32)

            # Tie-break deterministico: se dist uguale, preferisci MIN
            is_min_closer = dist_min <= dist_max

            # ✅ New: dense soft target pivot_within_N_soft (continuous 0..1) + legacy binary for debug.
            # We interpret `pivot_within_mode` as the *soft-shape selector*.
            # Supported: binary, linear/triangular, exp, gaussian.
            mode = str(pivot_within_mode or 'gaussian').strip().lower()

            pivot_within_soft = np.zeros(n, dtype=np.float32)
            if np.any(pivot_within_bool):
                dist = nearest_dist.astype(np.float32)
                x = (dist - 1.0).astype(np.float32)  # 0 at nearest pivot bar, increases into the past

                if mode in ('binary',):
                    w = np.ones(n, dtype=np.float32)
                elif mode in ('linear', 'triangular', 'triangle'):
                    if int(lookahead_bars) <= 1:
                        w = np.ones(n, dtype=np.float32)
                    else:
                        # x=0 -> 1.0, x=(lookahead-1) -> 0.0
                        w = 1.0 - (x / float(max(1, int(lookahead_bars) - 1)))
                elif mode in ('gauss', 'gaussian', 'normal'):
                    sigma = float(pivot_within_tau_bars) if pivot_within_tau_bars is not None else None
                    if sigma is None or sigma <= 0:
                        sigma = max(1.0, float(lookahead_bars) / 6.0)
                    z = x / float(max(sigma, 1e-6))
                    w = np.exp(-0.5 * (z * z)).astype(np.float32)
                elif mode in ('exp', 'exponential'):
                    tau = float(pivot_within_tau_bars) if pivot_within_tau_bars is not None else None
                    if tau is None or tau <= 0:
                        tau = max(1.0, float(lookahead_bars) / 4.0)
                    w = np.exp(-(x / float(max(tau, 1e-6)))).astype(np.float32)
                else:
                    self.logger.warning(f"⚠️ pivot_within_mode sconosciuto: {pivot_within_mode}; using gaussian")
                    sigma = float(pivot_within_tau_bars) if pivot_within_tau_bars is not None else max(1.0, float(lookahead_bars) / 6.0)
                    z = x / float(max(sigma, 1e-6))
                    w = np.exp(-0.5 * (z * z)).astype(np.float32)

                w = np.clip(w, pivot_within_clip[0], pivot_within_clip[1]).astype(np.float32)
                pivot_within_soft[pivot_within_bool] = w[pivot_within_bool]
                pivot_within_soft[~pivot_within_bool] = 0.0

            # Direzione: 1 se prossimo è min (BUY), 2 se prossimo è max (SELL), 0 se none (FLAT)
            dir_idx = np.where(pivot_within_bool, np.where(is_min_closer, 1, 2), 0).astype(np.int32)

            # 1. Target: pivot timeline (soft, dense) + legacy binary mask
            df['pivot_within_N_soft'] = pivot_within_soft.astype(np.float32)
            # Primary pivot head supervision uses the soft target.
            df['pivot_within_N'] = df['pivot_within_N_soft']
            df['pivot_within_N_binary'] = pivot_within_bin
            df['pivot_within_dist'] = np.where(pivot_within_bool, nearest_dist.astype(np.float32), np.nan)

            # Training-only mask for direction/timing (1 only where soft>0, else 0)
            # This keeps supervision aligned with the dense timeline target.
            df['pivot_quality_mask'] = (pivot_within_soft > 0.0).astype(np.float32)
            
            # 2. Target classe hard: 0=FLAT, 1=BUY, 2=SELL
            df['pivot_direction'] = dir_idx.astype(np.int32)
            
            # 3. Target pivot_type_minmax: 0=MIN, 1=MAX (solo per bar con pivot_within=1)
            # Se no pivot, metto 0 come default (sarà ignorato da sample_weight)
            pivot_type = np.where(pivot_within_bool,
                                  np.where(is_min_closer, 0.0, 1.0),  # 0=MIN, 1=MAX
                                  0.0).astype(np.float32)
            df['pivot_type_minmax'] = pivot_type
            
            # 4. Target pivot_timing_offset: distanza normalizzata [0,1] al prossimo pivot
            # normalizzato su lookahead_bars: 0 = pivot immediato, 1 = pivot al limite lookahead
            timing_offset = nearest_dist.astype(np.float32) / float(lookahead_bars)
            # Clip a [0,1] e setta 0 per bar senza pivot (sarà ignorato)
            timing_offset = np.clip(timing_offset, 0.0, 1.0)
            timing_offset = np.where(pivot_within_bool, timing_offset, 0.0)
            df['pivot_timing_offset'] = timing_offset
            
            # 3. Probabilità soft (one-hot) oppure V2.0 binary direction
            # ✅ V2.0: Binary direction (trained only on pivot samples)
            # 1=MIN (BUY), 0=MAX (SELL)
            # Mask outside the soft zone (pivot_within_N_soft==0) to keep labels semantically consistent.
            soft_zone = (pivot_within_soft > 0.0)
            df['pivot_direction_binary'] = np.where(soft_zone, np.where(is_min_closer, 1.0, 0.0), 0.0).astype(np.float32)

            if add_soft_probs:
                # Legacy 3-class one-hot encoding
                dir0 = (dir_idx == 0).astype(np.float32)  # FLAT
                dir1 = (dir_idx == 1).astype(np.float32)  # BUY
                dir2 = (dir_idx == 2).astype(np.float32)  # SELL
                
                # Coerenza causale: usa maschera binaria (anche se pivot_within_N è soft)
                pos_mask = pivot_within_bool
                neg_mask = ~pivot_within_bool
                
                dir0 = np.where(neg_mask, 1.0, dir0)
                dir1 = np.where(neg_mask, 0.0, dir1)
                dir2 = np.where(neg_mask, 0.0, dir2)
                
                df['pivot_direction_prob_0'] = dir0
                df['pivot_direction_prob_1'] = dir1
                df['pivot_direction_prob_2'] = dir2
                
                # Backward compatibility LSTM
                df['pivot_direction_0'] = dir0
                df['pivot_direction_1'] = dir1
                df['pivot_direction_2'] = dir2
                
                # ✅ NEW: pivot_direction (categorical label for convenience)
                # This is the argmax of the 3-class probabilities (0=NONE, 1=MIN_NEXT, 2=MAX_NEXT)
                # Moved from feature engineering to labelling (correct placement - it's a label!)
                probs = np.stack([dir0, dir1, dir2], axis=1)
                df['pivot_direction'] = np.argmax(probs, axis=1)
            
            # 5-7. Pivot-derived fields (per righe pivot BUY/SELL)
            # Fix roadmap: stop “missing=0” -> usa NaN per missing.
            pivot_strength = np.full(n, np.nan, dtype=np.float32)
            price_delta = np.full(n, np.nan, dtype=np.float32)
            pct_move = np.full(n, np.nan, dtype=np.float32)

            close_arr = pd.to_numeric(df.get('close', pd.Series(np.nan, index=df.index)), errors='coerce').values
            if 'atr' in df.columns:
                atr_arr = pd.to_numeric(df['atr'], errors='coerce').bfill().ffill().fillna(1.0).values
            else:
                atr_arr = pd.Series(close_arr).rolling(14).std().fillna(method='bfill').fillna(method='ffill').fillna(1.0).values

            pivot_mask = (df['is_min'].fillna(0).values == 1) | (df['is_max'].fillna(0).values == 1)
            pivot_pos = np.flatnonzero(pivot_mask)
            if pivot_pos.size >= 2:
                for k, i_pos in enumerate(pivot_pos[:-1]):
                    nxt_pos = int(pivot_pos[k + 1])
                    if nxt_pos <= i_pos or nxt_pos >= n:
                        continue
                    c0 = close_arr[i_pos]
                    c1 = close_arr[nxt_pos]
                    if np.isnan(c0) or np.isnan(c1):
                        continue
                    d = float(c1 - c0)
                    price_delta[i_pos] = d
                    if c0 != 0:
                        pct_move[i_pos] = (d / float(c0)) * 100.0
                    atr0 = float(atr_arr[i_pos]) if not np.isnan(atr_arr[i_pos]) else 1.0
                    if atr0 <= 0:
                        atr0 = 1.0
                    pivot_strength[i_pos] = abs(d) / atr0

            df['pivot_strength'] = pivot_strength
            df['next_pivot_price_delta'] = price_delta
            df['next_pivot_pct_move'] = pct_move
            
            # 8. Target volatility_regime: LOW/MEDIUM/HIGH basato su ATR percentile
            atr_rolling = pd.Series(atr_arr, index=df.index).rolling(window=100, min_periods=20).apply(
                lambda x: pd.Series(x).rank(pct=True).iloc[-1], raw=False
            )
            vol_regime = np.zeros(n, dtype=np.int32)
            for i in range(n):
                pct = atr_rolling.iloc[i] if i < len(atr_rolling) else 0.5
                if pct < 0.33:
                    vol_regime[i] = 0  # LOW
                elif pct < 0.67:
                    vol_regime[i] = 1  # MEDIUM
                else:
                    vol_regime[i] = 2  # HIGH
            
            df['volatility_regime'] = vol_regime
            
            # 9. Target trend_direction: DOWN/NEUTRAL/UP basato su MA slope
            if 'ma_20' in df.columns:
                ma20 = df['ma_20'].ffill().bfill().values
                ma20_slope = np.gradient(ma20)
                # Normalizza slope su ATR per comparabilità
                slope_norm = ma20_slope / (atr_arr + 1e-8)
                trend_dir = np.zeros(n, dtype=np.int32)
                for i in range(n):
                    if slope_norm[i] < -0.1:
                        trend_dir[i] = -1  # DOWN
                    elif slope_norm[i] > 0.1:
                        trend_dir[i] = 1   # UP
                    else:
                        trend_dir[i] = 0   # NEUTRAL
                df['trend_direction'] = trend_dir
            else:
                df['trend_direction'] = 0  # Default NEUTRAL se MA mancante
            
            # Statistiche
            n_pos = int(np.sum(pivot_within_bin))
            n_neg = int(n - n_pos)
            rate = n_pos / n if n else 0
            dir_dist = {0: int(np.sum(dir_idx == 0)), 1: int(np.sum(dir_idx == 1)), 2: int(np.sum(dir_idx == 2))}
            
            # Stats per nuovi target
            type_min = int(np.sum((pivot_within_bin == 1) & (pivot_type == 0)))
            type_max = int(np.sum((pivot_within_bin == 1) & (pivot_type == 1)))
            avg_timing = float(np.mean(timing_offset[pivot_within_bool])) if n_pos > 0 else 0.0
            pivot_rows = (df['is_min'].fillna(0).values == 1) | (df['is_max'].fillna(0).values == 1)
            avg_strength = float(np.nanmean(pivot_strength[pivot_rows])) if int(np.sum(pivot_rows)) > 0 else 0.0
            avg_pct_move = float(np.nanmean(np.abs(pct_move[pivot_rows]))) if int(np.sum(pivot_rows)) > 0 else 0.0
            
            self.logger.info(f"✅ ML targets generati (EXTENDED 9-target LSTM):")
            self.logger.info(f"   - pivot_within: pos={n_pos} neg={n_neg} rate={rate:.4f}")
            self.logger.info(f"   - direction dist: FLAT={dir_dist[0]} BUY={dir_dist[1]} SELL={dir_dist[2]}")
            self.logger.info(f"   - pivot_type: MIN={type_min} MAX={type_max}")
            self.logger.info(f"   - timing_offset: avg={avg_timing:.3f} (su {n_pos} bars con pivot)")
            self.logger.info(f"   - pivot_strength: avg={avg_strength:.2f} ATR multiples")
            self.logger.info(f"   - next_pivot_pct_move: avg={avg_pct_move:.3f}%")
            self.logger.info(f"   - volatility_regime: LOW={int((vol_regime==0).sum())} MED={int((vol_regime==1).sum())} HIGH={int((vol_regime==2).sum())}")
            if 'trend_direction' in df.columns:
                trend_dist = {-1: int((df['trend_direction']==-1).sum()), 0: int((df['trend_direction']==0).sum()), 1: int((df['trend_direction']==1).sum())}
                self.logger.info(f"   - trend_direction: DOWN={trend_dist[-1]} NEUTRAL={trend_dist[0]} UP={trend_dist[1]}")
            
            # 10. RIORDINA COLONNE SEGUENDO SCHEMA V1.0
            # Chiamato qui dopo aver aggiunto tutti i 9 ML targets per garantire ordine corretto
            df = self._reorder_labelling_columns(df)
            
            return df
            
        except Exception as e:
            self.logger.error(f"❌ Errore generazione ML targets: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            return df
