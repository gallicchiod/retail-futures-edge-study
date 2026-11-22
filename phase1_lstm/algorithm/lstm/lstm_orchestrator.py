"""LSTM Orchestrator — coordina modello e dati per training e inferenza.

Sorgente ricostruito il 01/09/2026: prima esisteva solo come `.pyc`. La
ricostruzione e' verificabile con `scripts/verifica_sorgente_orchestrator.py`
(tutti i blocchi producono lo stesso bytecode dell'originale).

Metodo e correzioni: docs/PERCORSO_LSTM_PULITO_20260901.md
"""
import pandas as pd
import numpy as np
from typing import Any, Dict, Optional, Tuple, List
import logging
from datetime import datetime
import tensorflow as tf
import os
import json
from pathlib import Path
import json
import hashlib

import math
from algorithm.lstm.lstm_model import LSTMGoldPredictor
from algorithm.lstm.lstm_balancing import balance_lstm_sequences
from algorithm.lstm.pivot_quality_scorer import LSTM_MODE_SCORE_ONLY, PivotQualityScorer
from algorithm.utils.run_paths import resolve_run_paths_from_config
from algorithm.utils.causality_guard import filter_causal_feature_columns
# from models.registry.model_registry import ModelRegistry  # REMOVED: module not found
from algorithm.features.feature_engineering import FeatureEngineer
from data.data_manager import GoldDataManager
from config.config_manager import ConfigManager


def _v3_time_supervision_mask(
    y_arr: np.ndarray,
    target_cols: List[str],
    y_q: np.ndarray,
) -> np.ndarray:
    """Schema-v3 timing supervision mask.

    Prefer dense within-N supervision when available; otherwise fall back to pivot presence
    inferred from quality tier (tier>0).
    """
    sw_time = None
    try:
        if 'pivot_within_N_binary' in target_cols:
            within_idx = target_cols.index('pivot_within_N_binary')
            within = np.asarray(y_arr[:, within_idx], dtype=float).reshape(-1)
            sw_time = (np.isfinite(within) & (within > 0.5)).astype(np.float32)
        elif 'pivot_within_N' in target_cols:
            within_idx = target_cols.index('pivot_within_N')
            within = np.asarray(y_arr[:, within_idx], dtype=float).reshape(-1)
            sw_time = (np.isfinite(within) & (within > 0.5)).astype(np.float32)
    except Exception:
        sw_time = None

    if sw_time is None:
        q_lbl = np.clip(np.asarray(y_q).reshape(-1), 0, 3)
        sw_time = (q_lbl > 0).astype(np.float32)

    return sw_time


def _resolve_lstm_target_mode(config_obj: Any) -> str:
    """Resolve the opt-in LSTM target mode without colliding with training speed config."""
    try:
        if isinstance(config_obj, dict):
            lstm_cfg = (config_obj.get('models', {}) or {}).get('lstm', {}) or {}
        elif hasattr(config_obj, 'get_model_config'):
            lstm_cfg = config_obj.get_model_config('lstm') or {}
        elif hasattr(config_obj, 'get'):
            lstm_cfg = config_obj.get('models.lstm', {}) or {}
        else:
            lstm_cfg = {}
    except Exception:
        lstm_cfg = {}

    mode = str(lstm_cfg.get('target_mode', 'legacy') or 'legacy').strip().lower()
    return LSTM_MODE_SCORE_ONLY if mode == LSTM_MODE_SCORE_ONLY else 'legacy'


def prepare_score_only_targets(data: pd.DataFrame, config_obj: Any) -> pd.DataFrame:
    """Attach score-only target/weight columns using the validated pivot scorer."""
    try:
        if isinstance(config_obj, dict):
            lstm_cfg = (config_obj.get('models', {}) or {}).get('lstm', {}) or {}
        elif hasattr(config_obj, 'get_model_config'):
            lstm_cfg = config_obj.get_model_config('lstm') or {}
        elif hasattr(config_obj, 'get'):
            lstm_cfg = config_obj.get('models.lstm', {}) or {}
        else:
            lstm_cfg = {}
    except Exception:
        lstm_cfg = {}

    score_cfg = lstm_cfg.get('score_target', {}) if isinstance(lstm_cfg.get('score_target', {}), dict) else {}
    horizon = int(score_cfg.get('horizon', lstm_cfg.get('score_horizon', 60)) or 60)
    max_clip = float(score_cfg.get('max_clip', lstm_cfg.get('score_max_clip', 5.0)) or 5.0)
    epsilon = float(score_cfg.get('epsilon', lstm_cfg.get('score_epsilon', 0.01)) or 0.01)
    weight_alpha = float(score_cfg.get('weight_alpha', lstm_cfg.get('score_weight_alpha', 1.0)) or 1.0)
    direction = str(score_cfg.get('direction', lstm_cfg.get('score_direction', 'best')) or 'best').strip().lower()
    target_formula = str(
        score_cfg.get('target_formula', lstm_cfg.get('score_target_formula', 'dominance_x_max')) or 'dominance_x_max'
    ).strip().lower()
    reward_transform = str(
        score_cfg.get('reward_transform', lstm_cfg.get('score_reward_transform', 'linear')) or 'linear'
    ).strip().lower()

    scorer = PivotQualityScorer(
        horizon=horizon,
        epsilon=epsilon,
        max_clip=max_clip,
        weight_alpha=weight_alpha,
        reward_transform=reward_transform,
        target_formula=target_formula,
    )
    return scorer.compute_weighted_target(data, direction=direction, target_formula=target_formula)

class LSTMOrchestrator:
    """
    Orchestratore per operazioni LSTM secondo logica README
    Gestisce reindicizzazione storica e aggiornamenti real-time
    """
    
    def __init__(self, config_manager: Optional[ConfigManager] = None, *, autoload_model: bool = True):
        """
        Inizializza orchestratore LSTM
        
        Args:
            config_manager: Istanza ConfigManager
        """
        self.config = config_manager or ConfigManager()
        self.logger = logging.getLogger(__name__)
        
        # Inizializza componenti
        self.data_manager = GoldDataManager(self.config)
        self.feature_engineer = FeatureEngineer(self.config)
        self.lstm_model = LSTMGoldPredictor(self.config)
        
        # Configurazione
        try:
            if hasattr(self.config, 'get_model_config'):
                lstm_config = self.config.get_model_config("lstm") or {}
            elif isinstance(self.config, dict):
                lstm_config = (self.config.get('models', {}) or {}).get('lstm', {}) or {}
            else:
                lstm_config = {}
        except Exception:
            lstm_config = {}
        self.input_window = lstm_config.get("sequence_length", 60)
        
        self.logger.info(f"LSTM Orchestrator inizializzato - window size: {self.input_window}")
        self.model_registry = None  # Simplified (no registry module)
        
        # Policy retrain
        self.retrain_policy = {
            'new_data_ratio': 0.15,
            'max_age_hours': 12,
            'performance_decay': 0.10,
            'feature_drift_pct': 0.15,
            'label_drift_pct': 0.25,
            'metric_priority': 'directional_accuracy',
            'min_hours_between_retrain': 2
        }
        try:
            pol_cfg = getattr(self.config, 'config', {}).get('models', {}).get('lstm_retrain_policy', {}) if hasattr(self.config, 'config') else {}
            if pol_cfg:
                self.retrain_policy.update(pol_cfg)
        except Exception:
            pass
        
        # Config incremental
        try:
            self.incremental_cfg = getattr(self.config, 'config', {}).get('models', {}).get('lstm', {}).get('incremental', {}) if hasattr(self.config, 'config') else {}
        except Exception:
            self.incremental_cfg = {}

        # Autoload diretto (difensivo)
        # NOTE: during training (force=True) we must not load a stale model/scaler with mismatched features.
        if autoload_model:
            try:
                from algorithm.lstm.loader import resolve_lstm_artifact, resolve_lstm_metadata
                base = 'models/lstm/lstm_model'
                artifact = resolve_lstm_artifact(base)
                metadata = resolve_lstm_metadata(base)
                if (not self.lstm_model.is_trained and artifact and metadata):
                    if self.lstm_model.load_model(base):
                        self.logger.info("🤖 LSTM autoload (orchestrator) riuscito")
            except Exception as e_al:
                self.logger.warning(f"Autoload LSTM orchestrator fallito: {e_al}")

        # Computed per-training-run; used by generator sample-weights
        self._pivot_class_weights: Optional[Tuple[float, float]] = None
        self._direction_class_weights: Optional[Tuple[float, float]] = None
        self._direction_dual_class_weights_v3: Optional[Tuple[float, float]] = None
        self._quality_class_weights_v3: Optional[np.ndarray] = None
        self._quality_pivot_subset_class_weights_v3: Optional[np.ndarray] = None
        self._time_class_weights_v3: Optional[np.ndarray] = None

    def _resolve_artifact_base_path(self) -> str:
        """Resolve the base path used to persist LSTM artifacts.

        Defaults to the standard production path (models/lstm/lstm_model).
        Elite/smoke runs can override via config: models.lstm.artifact_base_path.
        """
        base = 'models/lstm/lstm_model'
        try:
            cfg = getattr(self.config, 'config', {}) if hasattr(self.config, 'config') else {}
            models = (cfg.get('models') or {}) if isinstance(cfg, dict) else {}
            lstm_cfg = (models.get('lstm') or {}) if isinstance(models, dict) else {}
            override = str(lstm_cfg.get('artifact_base_path', '') or '').strip()
            if override:
                base = override
        except Exception:
            pass
        return base
    
    def _load_training_data(self) -> pd.DataFrame:
        """Load a training-ready dataframe.
        """
        resolved_paths = resolve_run_paths_from_config(self.config)
        chosen = resolved_paths['labels_csv']
        df = pd.read_csv(chosen, low_memory=False)
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
        if df is None or df.empty:
            raise RuntimeError(f"[LSTM] Training dataset is empty: {chosen}")
        self.logger.info(f"[LSTM] Training dataset: {chosen} ({len(df)} rows, {df.shape[1]} cols)")
        return df

    def _create_sequence_generator(self, df: pd.DataFrame, feature_cols: List[str], 
                                   target_cols: List[str], batch_size: int = 64,
                                   split: str = 'train', train_ratio: float = 0.8):
        """
        Generator che produce batch di sequenze on-the-fly senza materializzare tutto in RAM.
        
        Args:
            df: DataFrame con features e targets già pulito
            feature_cols: Lista colonne features
            target_cols: Lista colonne target (multitask: pivot_within_N + onehot)
            batch_size: Numero sequenze per batch
            split: 'train' o 'val' per dividere cronologicamente
            train_ratio: Ratio split (0.8 = 80% train, 20% val)
            
        Yields:
            (X_batch, y_batch_dict, sample_weight_dict) dove:
            - X_batch: (batch_size, seq_len, n_features)
                        - y_batch_dict: multitask targets (schema-dependent)
            - sample_weight_dict: per-output sample weights (shape (batch_size,))
              * direction/timing masked to 0 when pivot_within_N==0
        """
        # Split cronologico
        split_idx = int(len(df) * train_ratio)
        if split == 'train':
            df_subset = df.iloc[:split_idx]
        else:  # val
            df_subset = df.iloc[split_idx:]
        
        # Normalizza features con scaler (già fittato in lstm_model)
        if self.lstm_model.scaler is None:
            # Fallback: fit su training portion se scaler non esiste
            from sklearn.preprocessing import MinMaxScaler
            train_data = df.iloc[:split_idx][feature_cols].replace([np.inf, -np.inf], np.nan).dropna()
            self.lstm_model.scaler = MinMaxScaler()
            self.lstm_model.scaler.fit(train_data)
            self.lstm_model.feature_columns = feature_cols
            self.logger.info(f"[Generator] Scaler fitted on {len(train_data)} training samples")
        
        _transform_input = df_subset[feature_cols].replace([np.inf, -np.inf], np.nan).fillna(0)
        feature_data = self.lstm_model.scaler.transform(_transform_input)
        # Stabilize out-of-range MinMax scaling (common under regime shifts): clip to [0,1]
        try:
            clip_scaled = True
            try:
                mt_cfg = getattr(self.config, 'config', {}).get('models', {}).get('lstm_multitask', {}) if hasattr(self.config, 'config') else {}
                clip_scaled = bool(mt_cfg.get('clip_scaled_features', True))
            except Exception:
                clip_scaled = True
            if clip_scaled:
                feature_data = np.clip(feature_data, 0.0, 1.0)
        except Exception:
            pass
        target_data = df_subset[target_cols].values
        # Optional: binary pivot presence mask (useful when pivot_within_N is soft)
        pivot_bin_data = None
        try:
            if 'pivot_within_N_binary' in df_subset.columns:
                pivot_bin_data = pd.to_numeric(df_subset['pivot_within_N_binary'], errors='coerce').fillna(0).to_numpy(dtype=np.float32)
        except Exception:
            pivot_bin_data = None
        
        seq_len = self.lstm_model.sequence_length
        n_sequences = len(feature_data) - seq_len
        target_mode = self._get_lstm_target_mode()
        
        if n_sequences <= 0:
            self.logger.warning(f"[Generator] No sequences for split={split}")
            return
        
        # Shuffle train indices (default behavior depends on schema).
        # For schema-v3 we *default to shuffling* because direction/time supervision is masked and
        # can be extremely sparse; strict temporal batching can create long stretches of batches with
        # zero supervised samples (0.0 loss/metrics), slowing or preventing learning.
        shuffle_indices = False
        shuffle_seed = 42
        try:
            mt_cfg = getattr(self.config, 'config', {}).get('models', {}).get('lstm_multitask', {}) if hasattr(self.config, 'config') else {}
            mt_schema_cfg = str(mt_cfg.get('schema_version', mt_cfg.get('schema', 'v2')) or 'v2').lower()
            default_shuffle = bool(
                (mt_schema_cfg in ('v3', 'schema_v3', 'labels_v2', 'labels_schema_v2'))
                or (
                    ('pivot_quality_tier' in target_cols)
                    and ('pivot_time_bucket' in target_cols)
                    and ('direction_class' in target_cols)
                )
            )
            shuffle_indices = bool(mt_cfg.get('shuffle_generator_indices', default_shuffle))
            shuffle_seed = int(mt_cfg.get('shuffle_seed', 42) or 42)
        except Exception:
            shuffle_indices = False
            shuffle_seed = 42

        # Sempre seedato: prima cadeva su np.random.shuffle (globale) quando
        # shuffle_indices era spento, e i pool uscivano diversi a ogni corsa.
        rng = np.random.default_rng(shuffle_seed)

        # Pivot-aware batching (schema-v3 only, train split only)
        # Goal: make sparse-event supervision stable by ensuring each batch contains
        # a controlled fraction of supervised direction samples (tier>=2 / mask==1).
        pivot_ratio_per_batch = 0.0
        pivot_aware_enabled = False
        pivot_aware_flag = None  # tri-state: None=auto, True/False=user
        v3_is_dual = False
        v3_sup_mask = None  # boolean mask aligned to absolute row indices (len(feature_data),)
        v3_idx_pivot = None
        v3_idx_nonpivot = None
        v3_idx_buy = None
        v3_idx_sell = None
        try:
            mt_cfg = getattr(self.config, 'config', {}).get('models', {}).get('lstm_multitask', {}) if hasattr(self.config, 'config') else {}
            pivot_ratio_per_batch = float(mt_cfg.get('pivot_ratio_per_batch', 0.0) or 0.0)
            pivot_aware_flag = mt_cfg.get('pivot_aware_batching', None)
            pivot_aware_enabled = bool(pivot_aware_flag) if pivot_aware_flag is not None else bool(pivot_ratio_per_batch > 0.0)
        except Exception:
            pivot_ratio_per_batch = 0.0
            pivot_aware_enabled = False
            pivot_aware_flag = None

        # Clamp ratio
        try:
            if pivot_ratio_per_batch < 0.0:
                pivot_ratio_per_batch = 0.0
            if pivot_ratio_per_batch > 1.0:
                pivot_ratio_per_batch = 1.0
        except Exception:
            pivot_ratio_per_batch = 0.0

        try:
            mt_cfg = getattr(self.config, 'config', {}).get('models', {}).get('lstm_multitask', {}) if hasattr(self.config, 'config') else {}
            mt_schema_cfg = str(mt_cfg.get('schema_version', mt_cfg.get('schema', 'v2')) or 'v2').lower()
            is_v3 = mt_schema_cfg in ('v3', 'schema_v3', 'labels_v2', 'labels_schema_v2') and (
                ('pivot_quality_tier' in target_cols) and ('pivot_time_bucket' in target_cols)
            )

            # Direction head selection (needed for correct output key mapping)
            direction_head_mode = 'dual_sigmoid'
            try:
                direction_head_mode = str((getattr(self.config, 'config', {}) or {}).get('models', {}).get('lstm', {}).get('direction_head_mode', direction_head_mode) or direction_head_mode).strip().lower()
            except Exception:
                direction_head_mode = 'dual_sigmoid'
            v3_dir_out = 'direction_softmax' if direction_head_mode in ('softmax2', 'direction_softmax', 'softmax_2', '2class_softmax') else None

            # Default behavior (Stage-2 close): enable pivot-aware batching for schema-v3 train split
            # unless the user explicitly disables it.
            if is_v3 and split == 'train' and pivot_aware_flag is None:
                pivot_aware_enabled = True

            # If enabled but ratio is not provided, use a conservative default.
            # (Over-oversampling supervised direction can increase seed variance.)
            if is_v3 and split == 'train' and pivot_aware_enabled and pivot_ratio_per_batch <= 0.0:
                pivot_ratio_per_batch = 0.10

            if is_v3 and split == 'train' and pivot_aware_enabled and pivot_ratio_per_batch > 0.0:
                # Determine supervision mask for direction head.
                # Dual head: supervised when direction_mask==1 and (buy or sell == 1)
                # Softmax head: supervised when direction_mask==1 and direction_class != 2
                v3_is_dual = ('direction_buy' in target_cols) and ('direction_sell' in target_cols) and ('direction_mask' in target_cols)
                mask_col = target_cols.index('direction_mask') if 'direction_mask' in target_cols else None
                if mask_col is not None:
                    m_all = target_data[:, mask_col]
                    if v3_is_dual:
                        buy_col = target_cols.index('direction_buy')
                        sell_col = target_cols.index('direction_sell')
                        buy_all = target_data[:, buy_col]
                        sell_all = target_data[:, sell_col]

                        # Sniper supervision: optionally gate direction supervision by pivot distance.
                        # Default is permissive (no gating) unless configured.
                        dist_sup = None
                        try:
                            max_dist = None
                            try:
                                mt_cfg2 = getattr(self.config, 'config', {}).get('models', {}).get('lstm_multitask', {}) if hasattr(self.config, 'config') else {}
                                max_dist = (mt_cfg2.get('v3_direction_max_dist', None) if isinstance(mt_cfg2, dict) else None)
                            except Exception:
                                max_dist = None
                            if max_dist is not None:
                                max_dist = float(max_dist)
                                if not np.isfinite(max_dist) or max_dist <= 0:
                                    max_dist = None
                            if max_dist is not None and 'pivot_within_dist' in target_cols:
                                dist_col = target_cols.index('pivot_within_dist')
                                dist_all = np.asarray(target_data[:, dist_col], dtype=float)
                                dist_sup = np.isfinite(dist_all) & (dist_all <= max_dist)
                        except Exception:
                            dist_sup = None

                        base_sup = (m_all > 0.5) & ((buy_all > 0.5) | (sell_all > 0.5))
                        v3_sup_mask = base_sup if dist_sup is None else (base_sup & dist_sup)
                    else:
                        cls_col = target_cols.index('direction_class') if 'direction_class' in target_cols else None
                        if cls_col is not None:
                            d_all = target_data[:, cls_col]
                            dist_sup = None
                            try:
                                max_dist = None
                                try:
                                    mt_cfg2 = getattr(self.config, 'config', {}).get('models', {}).get('lstm_multitask', {}) if hasattr(self.config, 'config') else {}
                                    max_dist = (mt_cfg2.get('v3_direction_max_dist', None) if isinstance(mt_cfg2, dict) else None)
                                except Exception:
                                    max_dist = None
                                if max_dist is not None:
                                    max_dist = float(max_dist)
                                    if not np.isfinite(max_dist) or max_dist <= 0:
                                        max_dist = None
                                if max_dist is not None and 'pivot_within_dist' in target_cols:
                                    dist_col = target_cols.index('pivot_within_dist')
                                    dist_all = np.asarray(target_data[:, dist_col], dtype=float)
                                    dist_sup = np.isfinite(dist_all) & (dist_all <= max_dist)
                            except Exception:
                                dist_sup = None
                            base_sup = (m_all > 0.5) & (d_all != 2)
                            v3_sup_mask = base_sup if dist_sup is None else (base_sup & dist_sup)

                if v3_sup_mask is not None:
                    abs_idx = np.arange(seq_len, len(feature_data))
                    sup = v3_sup_mask[abs_idx]
                    v3_idx_pivot = abs_idx[sup]
                    v3_idx_nonpivot = abs_idx[~sup]

                    # Optional extra stratification for dual head: split supervised indices into BUY vs SELL.
                    # This reduces per-batch class-imbalance noise without changing labels or losses.
                    if v3_is_dual:
                        try:
                            buy_col = target_cols.index('direction_buy')
                            sell_col = target_cols.index('direction_sell')
                            buy_all = target_data[:, buy_col]
                            sell_all = target_data[:, sell_col]
                            v3_idx_buy = abs_idx[sup & (buy_all[abs_idx] > 0.5)]
                            v3_idx_sell = abs_idx[sup & (sell_all[abs_idx] > 0.5)]
                        except Exception:
                            v3_idx_buy = None
                            v3_idx_sell = None

                    self.logger.info(
                        f"[Generator][V3] pivot-aware batching enabled: ratio={pivot_ratio_per_batch:.2f} "
                        f"supervised_dir_idx={len(v3_idx_pivot)} non_supervised_dir_idx={len(v3_idx_nonpivot)}"
                    )
        except Exception:
            v3_sup_mask = None
            v3_idx_pivot = None
            v3_idx_nonpivot = None
            v3_idx_buy = None
            v3_idx_sell = None
            pivot_aware_enabled = False
            pivot_ratio_per_batch = 0.0

        # Pre-compute epoch-level pools for pivot-aware batching.
        pivot_pool = None
        nonpivot_pool = None
        buy_pool = None
        sell_pool = None
        pivot_ptr = 0
        nonpivot_ptr = 0
        buy_ptr = 0
        sell_ptr = 0

        def _refresh_pools() -> None:
            nonlocal pivot_pool, nonpivot_pool, buy_pool, sell_pool
            nonlocal pivot_ptr, nonpivot_ptr, buy_ptr, sell_ptr

            pivot_ptr = 0
            nonpivot_ptr = 0
            buy_ptr = 0
            sell_ptr = 0

            if v3_idx_pivot is not None:
                pivot_pool = np.asarray(v3_idx_pivot, dtype=np.int64).copy()
            else:
                pivot_pool = None
            if v3_idx_nonpivot is not None:
                nonpivot_pool = np.asarray(v3_idx_nonpivot, dtype=np.int64).copy()
            else:
                nonpivot_pool = None

            if v3_idx_buy is not None:
                buy_pool = np.asarray(v3_idx_buy, dtype=np.int64).copy()
            else:
                buy_pool = None
            if v3_idx_sell is not None:
                sell_pool = np.asarray(v3_idx_sell, dtype=np.int64).copy()
            else:
                sell_pool = None

            for pool in (pivot_pool, nonpivot_pool, buy_pool, sell_pool):
                if pool is not None:
                    rng.shuffle(pool)

        def _take(pool: np.ndarray, ptr: int, k: int) -> Tuple[np.ndarray, int]:
            if pool is None or k <= 0:
                return np.zeros((0,), dtype=np.int64), ptr
            n = int(len(pool))
            if n <= 0:
                return np.zeros((0,), dtype=np.int64), ptr
            if k >= n:
                return pool.copy(), 0
            end = ptr + k
            if end <= n:
                return pool[ptr:end], end
            # Wrap-around
            part1 = pool[ptr:]
            part2 = pool[: max(0, k - len(part1))]
            return np.concatenate([part1, part2], axis=0), int(len(part2))

        # Genera batch infinitamente (Keras richiede generator infinito)
        epoch_counter = 0
        while True:
            # Shuffle indices se train (opzionale)
            indices = np.arange(seq_len, len(feature_data))
            if split == 'train' and shuffle_indices:
                rng.shuffle(indices)

            # Refresh pools at each epoch pass for pivot-aware batching.
            try:
                if (
                    split == 'train'
                    and v3_idx_pivot is not None
                    and v3_idx_nonpivot is not None
                    and len(v3_idx_pivot) > 0
                    and len(v3_idx_nonpivot) > 0
                    and pivot_ratio_per_batch > 0.0
                ):
                    _refresh_pools()
            except Exception:
                pass

            pivot_counts = []
            
            # Genera batch
            for start_idx in range(0, len(indices), batch_size):
                batch_indices = indices[start_idx:start_idx + batch_size]

                # If enabled, override batch composition with pivot-aware stratified sampling.
                # This uses per-epoch shuffled pools (less duplication than random choice with replacement).
                if (
                    split == 'train'
                    and v3_idx_pivot is not None
                    and v3_idx_nonpivot is not None
                    and len(v3_idx_pivot) > 0
                    and len(v3_idx_nonpivot) > 0
                    and pivot_ratio_per_batch > 0.0
                ):
                    cur_bs = int(len(batch_indices))
                    if cur_bs > 0:
                        k = int(round(cur_bs * pivot_ratio_per_batch))
                        if k < 1:
                            k = 1
                        if k > cur_bs - 1:
                            k = cur_bs - 1

                        try:
                            if (
                                v3_is_dual
                                and buy_pool is not None
                                and sell_pool is not None
                                and len(buy_pool) > 0
                                and len(sell_pool) > 0
                                and k >= 2
                            ):
                                k_buy = int(k // 2)
                                k_sell = int(k - k_buy)
                                piv_buy, buy_ptr = _take(buy_pool, buy_ptr, k_buy)
                                piv_sell, sell_ptr = _take(sell_pool, sell_ptr, k_sell)
                                piv = np.concatenate([piv_buy, piv_sell], axis=0)
                            else:
                                piv, pivot_ptr = _take(pivot_pool, pivot_ptr, k)

                            non, nonpivot_ptr = _take(nonpivot_pool, nonpivot_ptr, (cur_bs - k))
                            batch_indices = np.concatenate([piv, non], axis=0)
                            rng.shuffle(batch_indices)
                        except Exception:
                            pass

                # Track supervised direction density per batch (schema-v3 pivot-aware diagnostics)
                try:
                    if split == 'train' and v3_sup_mask is not None and len(batch_indices) > 0:
                        pivot_counts.append(int(np.sum(v3_sup_mask[batch_indices])))
                except Exception:
                    pass
                
                X_batch = []
                y_batch = []
                
                for i in batch_indices:
                    X_seq = feature_data[i-seq_len:i]
                    y_seq = target_data[i]
                    X_batch.append(X_seq)
                    y_batch.append(y_seq)
                
                X_batch = np.array(X_batch, dtype=np.float32)
                y_batch = np.array(y_batch, dtype=np.float32)
                
                # Determine multitask schema from config (default v2 for backward compatibility)
                mt_schema = 'v2'
                try:
                    mt_cfg = getattr(self.config, 'config', {}).get('models', {}).get('lstm_multitask', {}) if hasattr(self.config, 'config') else {}
                    mt_schema = str(mt_cfg.get('schema_version', mt_cfg.get('schema', 'v2')) or 'v2').lower()
                except Exception:
                    mt_schema = 'v2'

                if target_mode == LSTM_MODE_SCORE_ONLY:
                    y_batch_dict = {
                        'lstm_score': y_batch[:, 0:1].astype(np.float32),
                    }
                    score_weights = (
                        y_batch[:, 1].astype(np.float32)
                        if y_batch.shape[1] >= 2
                        else np.ones((len(y_batch),), dtype=np.float32)
                    )
                    sample_weight_dict = {
                        'lstm_score': np.clip(score_weights, 0.0, None).astype(np.float32),
                    }
                elif mt_schema in ('v3', 'schema_v3', 'labels_v2', 'labels_schema_v2') and (
                    'pivot_quality_tier' in target_cols and 'pivot_time_bucket' in target_cols
                ):
                    # ✅ Schema V3: categorical heads with masked direction supervision
                    # Column order depends on configured direction head:
                    # - legacy softmax: [pivot_quality_tier, pivot_time_bucket, direction_class, direction_mask]
                    # - dual sigmoid:   [pivot_quality_tier, pivot_time_bucket, direction_buy, direction_sell, direction_mask]
                    y_q = y_batch[:, 0:1].astype(np.int32)
                    y_t_raw = y_batch[:, 1:2].astype(np.int32)
                    # `pivot_time_bucket` can contain -1 to explicitly mark "no supervision".
                    # Keras losses/metrics still see y_true values even when sample_weight=0,
                    # so we must sanitize to a valid class index.
                    y_t = np.clip(y_t_raw, 0, 1).astype(np.int32)

                    is_dual = ('direction_buy' in target_cols) and ('direction_sell' in target_cols)
                    if is_dual:
                        y_d2_raw = y_batch[:, 2:4].astype(np.float32)
                        y_m = y_batch[:, 4].astype(np.float32)

                        # Sniper supervision gating: optionally gate by pivot_within_dist <= max_dist
                        dist_ok = np.ones((len(y_batch),), dtype=bool)
                        try:
                            max_dist = None
                            try:
                                mt_cfg2 = getattr(self.config, 'config', {}).get('models', {}).get('lstm_multitask', {}) if hasattr(self.config, 'config') else {}
                                max_dist = (mt_cfg2.get('v3_direction_max_dist', None) if isinstance(mt_cfg2, dict) else None)
                            except Exception:
                                max_dist = None
                            if max_dist is not None:
                                max_dist = float(max_dist)
                                if not np.isfinite(max_dist) or max_dist <= 0:
                                    max_dist = None
                            if max_dist is not None and 'pivot_within_dist' in target_cols:
                                dist_col = target_cols.index('pivot_within_dist')
                                dist = np.asarray(y_batch[:, dist_col], dtype=float).reshape(-1)
                                dist_ok = np.isfinite(dist) & (dist <= max_dist)
                        except Exception:
                            dist_ok = np.ones((len(y_batch),), dtype=bool)

                        # Hard-fail invalid direction targets:
                        # - no [1,1]
                        # - no supervised [0,0]
                        raw_sum = np.sum(y_d2_raw > 0.5, axis=1)
                        if int(np.sum(raw_sum >= 2.0)) > 0:
                            raise RuntimeError("Invalid direction targets: found [1,1] rows in direction_buy/sell")
                        supervised_sniper = (y_m > 0.5) & dist_ok
                        if int(np.sum(supervised_sniper & (raw_sum < 1.0))) > 0:
                            raise RuntimeError("Invalid direction targets: supervised rows with [0,0] direction_buy/sell")

                        # Build clean 1-hot targets for the softmax head (and for dual head argmax metrics).
                        # For non-supervised rows, fill a stable dummy class so y is always one-hot.
                        y_d2 = (y_d2_raw > 0.5).astype(np.float32)
                        fill = (raw_sum < 1.0)
                        if int(np.sum(fill)) > 0:
                            y_d2[fill, 0] = 1.0
                            y_d2[fill, 1] = 0.0

                        dir_key = v3_dir_out or 'direction_dual'
                        y_batch_dict = {
                            'pivot_quality_tier': y_q,
                            'pivot_time_bucket': y_t,
                            dir_key: y_d2,
                        }
                    else:
                        y_d = y_batch[:, 2:3].astype(np.int32)
                        y_m = y_batch[:, 3].astype(np.float32) if y_batch.shape[1] >= 4 else np.ones((len(y_batch),), dtype=np.float32)
                        y_batch_dict = {
                            'pivot_quality_tier': y_q,
                            'pivot_time_bucket': y_t,
                            'direction_class': y_d,
                        }

                    # Weights:
                    # - quality: all rows
                    # - time: only when lead exists (bucket>0)
                    # - direction: only when direction_mask==1 AND direction_class != 2 (unknown)
                    sw_quality = np.ones((len(y_batch),), dtype=np.float32)
                    v3_quality_pivot_boost = 1.0
                    v3_quality_nonpivot_weight = 1.0
                    v3_quality_max_pivot_to_nonpivot_ratio = 10.0
                    v3_use_quality_pivot_subset_weights = False
                    v3_use_time_class_weights = False
                    try:
                        mt_cfg = getattr(self.config, 'config', {}).get('models', {}).get('lstm_multitask', {}) if hasattr(self.config, 'config') else {}
                        v3_quality_pivot_boost = float(mt_cfg.get('v3_quality_pivot_boost_factor', 1.0) or 1.0)
                        v3_quality_nonpivot_weight = float(mt_cfg.get('v3_quality_nonpivot_weight', 1.0) or 1.0)
                        v3_quality_max_pivot_to_nonpivot_ratio = float(mt_cfg.get('v3_quality_max_pivot_to_nonpivot_ratio', 10.0) or 10.0)
                        v3_use_quality_pivot_subset_weights = bool(mt_cfg.get('v3_quality_use_pivot_subset_weights', False))
                        v3_use_time_class_weights = bool(mt_cfg.get('v3_time_use_class_weights', False))
                    except Exception:
                        v3_quality_pivot_boost = 1.0
                        v3_quality_nonpivot_weight = 1.0
                        v3_quality_max_pivot_to_nonpivot_ratio = 10.0
                        v3_use_quality_pivot_subset_weights = False
                        v3_use_time_class_weights = False

                    # Defensive cap: avoid collapsing the quality head into "always pivot".
                    # With dense schema-v3 targets, tier>0 can already be ~15% of rows; stacking:
                    #   - class weights (up to 6x),
                    #   - pivot boost (e.g. 5x),
                    #   - and nonpivot downweight (e.g. 0.35x)
                    # can make pivot-present rows dominate the loss and wipe out tier-0 learning.
                    try:
                        max_ratio = float(v3_quality_max_pivot_to_nonpivot_ratio or 10.0)
                        if not np.isfinite(max_ratio) or max_ratio <= 0.0:
                            max_ratio = 10.0

                        # Only consider active multipliers (if config disables them, treat as 1).
                        eff_nonpivot_w = float(v3_quality_nonpivot_weight) if (0.0 < float(v3_quality_nonpivot_weight) < 1.0) else 1.0
                        eff_pivot_boost = float(v3_quality_pivot_boost) if (float(v3_quality_pivot_boost) > 1.0) else 1.0

                        # Include capped class weights (if enabled) when estimating worst-case ratio.
                        cw0 = 1.0
                        cwp = 1.0
                        if self._quality_class_weights_v3 is not None and len(self._quality_class_weights_v3) >= 4:
                            cw = np.asarray(self._quality_class_weights_v3, dtype=float).reshape(-1)
                            cw0 = float(cw[0]) if np.isfinite(cw[0]) and cw[0] > 0 else 1.0
                            cwp = float(np.nanmax(cw[1:4])) if np.isfinite(np.nanmax(cw[1:4])) and np.nanmax(cw[1:4]) > 0 else 1.0

                        def _ratio(pivot_boost: float, nonpivot_w: float) -> float:
                            return (cwp * float(pivot_boost)) / max(1e-9, (cw0 * float(nonpivot_w)))

                        ratio0 = _ratio(eff_pivot_boost, eff_nonpivot_w)
                        orig_eff_nonpivot_w = eff_nonpivot_w
                        orig_eff_pivot_boost = eff_pivot_boost

                        # Step 1: never downweight non-pivots if it makes the ratio too extreme.
                        if ratio0 > max_ratio and eff_nonpivot_w < 1.0:
                            eff_nonpivot_w = 1.0
                            ratio0 = _ratio(eff_pivot_boost, eff_nonpivot_w)

                        # Step 2: cap pivot boost if still too extreme.
                        if ratio0 > max_ratio and eff_pivot_boost > 1.0:
                            eff_pivot_boost = max(1.0, (max_ratio * cw0 * eff_nonpivot_w) / max(1e-9, cwp))
                            ratio0 = _ratio(eff_pivot_boost, eff_nonpivot_w)

                        # Persist effective values back (used below).
                        v3_quality_pivot_boost = eff_pivot_boost
                        v3_quality_nonpivot_weight = eff_nonpivot_w

                        if (
                            (abs(orig_eff_pivot_boost - eff_pivot_boost) > 1e-9)
                            or (abs(orig_eff_nonpivot_w - eff_nonpivot_w) > 1e-9)
                        ):
                            # Avoid per-step log spam; the cap is static for the run.
                            if not getattr(self, '_v3_quality_weight_cap_logged', False):
                                self._v3_quality_weight_cap_logged = True
                                self.logger.warning(
                                    "[Generator][V3] Capped quality weighting to preserve tier-0 learning: "
                                    f"pivot_boost_eff={orig_eff_pivot_boost:.3f}->{eff_pivot_boost:.3f} "
                                    f"nonpivot_w_eff={orig_eff_nonpivot_w:.3f}->{eff_nonpivot_w:.3f} "
                                    f"(class_w0={cw0:.3f} class_w_pivot_max={cwp:.3f} max_ratio={max_ratio:.1f})"
                                )
                    except Exception:
                        pass

                    # Optional class weights for quality tiers (0..3)
                    if self._quality_class_weights_v3 is not None and len(self._quality_class_weights_v3) >= 4:
                        q_lbl = y_q.reshape(-1)
                        q_lbl = np.clip(q_lbl, 0, 3)
                        sw_quality = sw_quality * self._quality_class_weights_v3[q_lbl].astype(np.float32)

                    # Optional: boost all pivot-present rows (tier>0) to counter extreme dominance of tier=0
                    if v3_quality_pivot_boost > 1.0:
                        q_lbl = np.clip(y_q.reshape(-1), 0, 3)
                        sw_quality = sw_quality * np.where(q_lbl > 0, np.float32(v3_quality_pivot_boost), np.float32(1.0)).astype(np.float32)

                    # Optional: downweight non-pivot rows (tier==0) without fully masking them.
                    # We still need class-0 supervision to learn pivot presence (pivot_prob = 1 - P(tier0)).
                    if 0.0 < v3_quality_nonpivot_weight < 1.0:
                        q_lbl = np.clip(y_q.reshape(-1), 0, 3)
                        sw_quality = sw_quality * np.where(q_lbl == 0, np.float32(v3_quality_nonpivot_weight), np.float32(1.0)).astype(np.float32)

                    # Optional: extra class weights computed only on pivot subset (tiers 1..3)
                    if (
                        v3_use_quality_pivot_subset_weights
                        and self._quality_pivot_subset_class_weights_v3 is not None
                        and len(self._quality_pivot_subset_class_weights_v3) >= 4
                    ):
                        q_lbl = np.clip(y_q.reshape(-1), 0, 3)
                        sw_quality = sw_quality * self._quality_pivot_subset_class_weights_v3[q_lbl].astype(np.float32)

                    t_lbl = np.clip(y_t.reshape(-1), 0, 1)
                    # Train time-bucket on the *dense within-N supervision stream* when present.
                    # Reason: strict pivot rows can be <1% of data, making the time head unlearnable.
                    # NOTE: bucket==0 is a valid class, so we must NOT use (bucket>0) as a mask.
                    sw_time = _v3_time_supervision_mask(y_batch, target_cols, y_q)
                    # Respect explicit masking sentinel (-1) in the labels.
                    sw_time = sw_time * (y_t_raw.reshape(-1) >= 0).astype(np.float32)

                    if v3_use_time_class_weights and self._time_class_weights_v3 is not None and len(self._time_class_weights_v3) >= 2:
                        sw_time = sw_time * self._time_class_weights_v3[t_lbl].astype(np.float32)
                    if is_dual:
                        # Sniper supervision mask: optionally gate by pivot_within_dist <= max_dist
                        dist_ok_f = np.ones((len(y_batch),), dtype=np.float32)
                        try:
                            max_dist = None
                            try:
                                mt_cfg2 = getattr(self.config, 'config', {}).get('models', {}).get('lstm_multitask', {}) if hasattr(self.config, 'config') else {}
                                max_dist = (mt_cfg2.get('v3_direction_max_dist', None) if isinstance(mt_cfg2, dict) else None)
                            except Exception:
                                max_dist = None
                            if max_dist is not None:
                                max_dist = float(max_dist)
                                if not np.isfinite(max_dist) or max_dist <= 0:
                                    max_dist = None
                            if max_dist is not None and 'pivot_within_dist' in target_cols:
                                dist_col = target_cols.index('pivot_within_dist')
                                dist = np.asarray(y_batch[:, dist_col], dtype=float).reshape(-1)
                                dist_ok_f = (np.isfinite(dist) & (dist <= max_dist)).astype(np.float32)
                        except Exception:
                            dist_ok_f = np.ones((len(y_batch),), dtype=np.float32)

                        sup = (y_m > 0.5).astype(np.float32) * dist_ok_f * (np.sum(y_d2, axis=1) > 0.5).astype(np.float32)
                        sw_dir = sup
                        try:
                            w_buy, w_sell = getattr(self, '_direction_dual_class_weights_v3', None) or (1.0, 1.0)
                            is_buy = y_d2[:, 0] > 0.5
                            is_sell = y_d2[:, 1] > 0.5
                            sw_dir = sw_dir * np.where(is_buy, float(w_buy), 1.0).astype(np.float32)
                            sw_dir = sw_dir * np.where(is_sell, float(w_sell), 1.0).astype(np.float32)
                        except Exception:
                            pass
                    else:
                        sw_dir = (y_m > 0.5).astype(np.float32) * (y_d.reshape(-1) != 2).astype(np.float32)
                        if self._direction_class_weights is not None:
                            dw0, dw1 = self._direction_class_weights
                            d_lbl = np.clip(y_d.reshape(-1), 0, 2)
                            sw_dir = sw_dir * np.where(d_lbl == 1, float(dw1), float(dw0)).astype(np.float32)

                    # 🔧 Normalize masked weights so loss scale is stable.
                    # Keras' default reduction can make masked-head losses artificially tiny when
                    # most samples are unsupervised (weights are mostly 0). We rescale weights so
                    # that, when there is supervision in the batch, the average effective weight is ~1.
                    # This keeps gradients comparable without changing weighted accuracies.
                    v3_normalize_masked_losses = True
                    try:
                        mt_cfg = getattr(self.config, 'config', {}).get('models', {}).get('lstm_multitask', {}) if hasattr(self.config, 'config') else {}
                        v3_normalize_masked_losses = bool(mt_cfg.get('v3_normalize_masked_losses', True))
                    except Exception:
                        v3_normalize_masked_losses = True

                    if v3_normalize_masked_losses:
                        def _normalize_masked_weights(sw: np.ndarray) -> np.ndarray:
                            try:
                                sw = sw.astype(np.float32, copy=False)
                                denom = float(np.sum(sw))
                                if denom <= 0.0:
                                    return sw
                                return sw * (float(len(sw)) / denom)
                            except Exception:
                                return sw

                        sw_time = _normalize_masked_weights(sw_time)
                        sw_dir = _normalize_masked_weights(sw_dir)

                    sample_weight_dict = {
                        'pivot_quality_tier': sw_quality,
                        'pivot_time_bucket': sw_time,
                        ((v3_dir_out or 'direction_dual') if is_dual else 'direction_class'): sw_dir,
                    }
                else:
                    # ✅ PRODUCTION V2.0: Split target in dict format per 3-HEAD binary direction multitask
                    # Assume column order: [pivot_within_N, pivot_direction_binary, timing_offset] (+ optional pivot_quality_mask)
                    y_batch_dict = {
                        'pivot_within_N': y_batch[:, 0:1],              # Binary: pivot within lookahead
                        'pivot_direction_binary': y_batch[:, 1:2],      # Binary: 0=MAX, 1=MIN (trained only on pivot samples)
                        'pivot_timing_offset': y_batch[:, 2:3]          # Regression: normalized timing [0,1]
                    }

                    # Optional quality mask column (computed from future pivots; used only to weight direction/timing loss)
                    if y_batch.shape[1] >= 4:
                        quality_mask = np.clip(y_batch[:, 3], 0.0, 1.0).astype(np.float32)
                    else:
                        quality_mask = np.ones((len(y_batch),), dtype=np.float32)

                    # Sample weights:
                    # Use binary pivot mask if available (keeps supervision stable even with soft pivot_within_N labels)
                    if pivot_bin_data is not None:
                        pivot_mask = (pivot_bin_data[batch_indices] > 0.5).astype(np.float32)
                    else:
                        pivot_mask = (y_batch[:, 0] > 0.5).astype(np.float32)
                    effective_pivot_mask = pivot_mask * quality_mask
                    if self._pivot_class_weights is not None:
                        w0, w1 = self._pivot_class_weights
                        sw_pivot = np.where(pivot_mask > 0.5, w1, w0).astype(np.float32)
                    else:
                        sw_pivot = np.ones((len(pivot_mask),), dtype=np.float32)

                    if self._direction_class_weights is not None:
                        dw0, dw1 = self._direction_class_weights
                        dir_lbl = (y_batch[:, 1] > 0.5).astype(np.float32)
                        sw_dir = effective_pivot_mask * np.where(dir_lbl > 0.5, dw1, dw0).astype(np.float32)
                    else:
                        sw_dir = effective_pivot_mask

                    sample_weight_dict = {
                        'pivot_within_N': sw_pivot,
                        'pivot_direction_binary': sw_dir,
                        'pivot_timing_offset': effective_pivot_mask,
                    }

                yield X_batch, y_batch_dict, sample_weight_dict

            # Per-epoch diagnostics for pivot-aware batching
            try:
                if split == 'train' and v3_sup_mask is not None and len(pivot_counts) > 0:
                    pc = np.asarray(pivot_counts, dtype=np.float32)
                    mean_pc = float(np.mean(pc))
                    std_pc = float(np.std(pc))
                    total_sup = int(np.sum(pc))
                    self.logger.info(
                        f"[Generator][V3] epoch_pass={epoch_counter} dir_supervised_per_batch mean={mean_pc:.2f} std={std_pc:.2f} "
                        f"total_supervised_samples={total_sup} (batch_size={batch_size})"
                    )

                    # Persist to artifact for post-run inspection
                    try:
                        artifact_base = None
                        cfg_models = getattr(self.config, 'config', {}).get('models', {}) if hasattr(self.config, 'config') else {}
                        lstm_cfg = cfg_models.get('lstm', {}) if isinstance(cfg_models, dict) else {}
                        artifact_base = lstm_cfg.get('artifact_base_path') if isinstance(lstm_cfg, dict) else None
                        if artifact_base:
                            out_dir = Path(str(artifact_base)).parent
                            out_dir.mkdir(parents=True, exist_ok=True)
                            out_path = out_dir / 'pivot_batching_stats.jsonl'
                            rec = {
                                'epoch_pass': int(epoch_counter),
                                'batch_size': int(batch_size),
                                'pivot_ratio_per_batch': float(pivot_ratio_per_batch),
                                'dir_supervised_per_batch_mean': float(mean_pc),
                                'dir_supervised_per_batch_std': float(std_pc),
                                'dir_supervised_samples_total': int(total_sup),
                                'n_batches': int(len(pc)),
                            }
                            with open(out_path, 'a') as f:
                                f.write(json.dumps(rec) + "\n")
                    except Exception:
                        pass
            except Exception:
                pass
            epoch_counter += 1

    def _get_lstm_target_mode(self) -> str:
        return _resolve_lstm_target_mode(self.config)
    
    # ---------------- Retrain Intelligente ----------------
    def _decide_and_train_if_needed(self, data: pd.DataFrame, force: bool = False) -> Tuple[bool, Dict[str, any]]:
        """Decide se addestrare (o ri-addestrare) il modello sulla base del registry.

        Ritorna (trained, reasons_dict).
        """
        reasons = {}
        try:
            # When forcing training, never reuse an existing model/scaler (prevents feature-mismatch and leakage)
            if force:
                try:
                    self.lstm_model.is_trained = False
                    self.lstm_model.model = None
                    self.lstm_model.scaler = None
                    self.lstm_model.feature_columns = None
                except Exception:
                    pass

            # ✅ LOAD LSTM FEATURE WHITELIST (defines exactly which features to use)
            whitelist_candidates = [
                'lstm_features_whitelist.json',
                'config/lstm_feature_whitelist.json',
            ]
            whitelist_path = None
            whitelist_features = None
            feature_columns = []

            for candidate in whitelist_candidates:
                if not os.path.exists(candidate):
                    continue
                try:
                    import json
                    with open(candidate) as f:
                        whitelist_data = json.load(f)

                    # Canonical grouped format or legacy flat list.
                    if isinstance(whitelist_data.get('features'), list):
                        whitelist_features = whitelist_data.get('features', [])
                    else:
                        grouped = []
                        for key in ('core_features', 'technical_features', 'derived_features'):
                            vals = whitelist_data.get(key)
                            if isinstance(vals, list):
                                grouped.extend(list(vals))
                        whitelist_features = grouped

                    whitelist_path = candidate
                    # Use only whitelisted features that exist in data
                    feature_columns = [
                        c for c in (whitelist_features or [])
                        if c in data.columns and data[c].dtype in [np.float64, np.float32, np.int64, np.int32]
                    ]
                    self.logger.info(
                        f"📋 Using LSTM whitelist ({whitelist_path}): {len(feature_columns)}/{len(whitelist_features or [])} features available"
                    )
                    break
                except Exception as e:
                    self.logger.warning(f"Failed to load LSTM whitelist ({candidate}): {e}, trying next...")
                    whitelist_features = None
                    whitelist_path = None

            if whitelist_path is None:
                self.logger.warning("LSTM whitelist not found, using auto-detection")
            
            # Fallback: auto-detect features ONLY if whitelist is unavailable.
            # If a whitelist exists, we must not silently train on unintended columns.
            if not whitelist_features:
                self.logger.info("Using fallback auto-detection for features")
                exclude_cols = {'timestamp', 'is_min', 'is_max', 'pivot_type', 'pivot_confidence'}
                # Never auto-select label/target-derived columns as features.
                # These are either non-causal (leakage) and/or sparse (NaNs on most rows),
                # which can collapse training to a tiny pivot-only subset after dropna().
                exclude_prefixes = (
                    'pivot_',
                    'label_',
                    'sequence_',
                    'soft_weight_',
                    'soft_swing_',   # soft_swing_position / soft_swing_weight — label-derived, not features
                )
                feature_columns = [c for c in data.columns 
                                 if c not in exclude_cols 
                                 and data[c].dtype in [np.float64, np.float32, np.int64, np.int32]
                                 and not c.startswith(exclude_prefixes)
                                 and not c.startswith('lstm_')  # Exclude previous LSTM predictions
                                 and not c.startswith('gbm_')]  # Exclude GBM predictions
                
                # ✅ Filter out features that are COMPLETELY empty (all NaN)
                feature_columns = [c for c in feature_columns if data[c].notna().any()]
            else:
                if len(feature_columns) == 0:
                    self.logger.error(
                        f"Whitelist present ({whitelist_path}) but none of the whitelisted features are available in data. "
                        f"Whitelist={whitelist_features}"
                    )
                    return False, {'error': 'whitelist_features_missing_in_data'}

            # ✅ Causality guard: drop known future/label-derived columns even if whitelisted
            causal = filter_causal_feature_columns(feature_columns)
            if causal.removed:
                self.logger.warning(
                    f"⚠️  Causality guard removed {len(causal.removed)} non-causal LSTM features "
                    f"(set ALLOW_NON_CAUSAL_FEATURES=1 to bypass)"
                )
            feature_columns = causal.kept

            # Guard-rail: remove feature columns that are too sparse.
            # If a feature is NaN on most rows (common for pivot diagnostics), dropna(subset=...)
            # would throw away most negatives and the model will learn degenerate pivot_prob≈1.
            try:
                max_nan_frac = float(os.getenv('LSTM_MAX_FEATURE_NAN_FRAC', '0.05') or 0.05)
            except Exception:
                max_nan_frac = 0.05
            if max_nan_frac < 0.0:
                max_nan_frac = 0.0
            if max_nan_frac < 1.0 and len(feature_columns) > 0:
                try:
                    nan_fracs = data[feature_columns].isna().mean()
                    drop_sparse = [c for c in feature_columns if float(nan_fracs.get(c, 0.0)) > max_nan_frac]
                    if drop_sparse:
                        feature_columns = [c for c in feature_columns if c not in set(drop_sparse)]
                        self.logger.warning(
                            f"⚠️  Dropped {len(drop_sparse)} sparse LSTM features (nan_frac>{max_nan_frac:.3f}); "
                            f"example={drop_sparse[:5]}"
                        )
                except Exception:
                    pass

            self.logger.info(f"✅ Selected {len(feature_columns)} features for LSTM training")
            
            # Optionally include labels/sequence points as features so LSTM "sees" MIN/MAX
            try:
                include_labels = getattr(self.config, 'config', {}).get('models', {}).get('lstm', {}).get('include_label_in_features', False) if hasattr(self.config, 'config') else False
            except Exception:
                include_labels = False
            if include_labels:
                # Note: including labels as features is non-causal. Guard will remove unless explicitly allowed.
                if 'label' in data.columns and 'label' not in feature_columns:
                    feature_columns.append('label')
                if 'sequence_point' in data.columns and 'sequence_point' not in feature_columns:
                    feature_columns.append('sequence_point')

            # Re-apply causality guard in case include_labels appended non-causal cols
            causal2 = filter_causal_feature_columns(feature_columns)
            feature_columns = causal2.kept
            if len(feature_columns) < 3:
                self.logger.error(f"Feature insufficienti per LSTM: {feature_columns}")
                return False, {'error': 'insufficient_features'}

            target_mode = self._get_lstm_target_mode()

            # ========== GENERAZIONE TARGET MULTITASK PIVOT ==========
            # Config da global_config (fallback defaults)
            mt_cfg = getattr(self.config, 'config', {}).get('models', {}).get('lstm_multitask', {}) if hasattr(self.config, 'config') else {}
            lookahead_N = int(mt_cfg.get('pivot_lookahead_bars', 30))
            lockout_after_pivot = int(mt_cfg.get('lockout_bars_after_pivot', 2))
            
            # Schema selection (default v2 for backward compatibility)
            mt_schema = str(mt_cfg.get('schema_version', mt_cfg.get('schema', 'v2')) or 'v2').lower()

            direction_head_mode = 'dual_sigmoid'
            try:
                direction_head_mode = str((getattr(self.config, 'config', {}) or {}).get('models', {}).get('lstm', {}).get('direction_head_mode', direction_head_mode) or direction_head_mode).strip().lower()
            except Exception:
                direction_head_mode = 'dual_sigmoid'

            if target_mode == LSTM_MODE_SCORE_ONLY:
                import warnings as _w
                _w.warn(
                    "score_only LSTM mode is NOT recommended for production. "
                    "Remove models.lstm.target_mode from config to use multitask mode.",
                    DeprecationWarning,
                    stacklevel=2,
                )
                data = prepare_score_only_targets(data, self.config)
                target_cols = ['lstm_score_target', 'lstm_score_weight']
            elif mt_schema in ('v3', 'schema_v3', 'labels_v2', 'labels_schema_v2'):
                # ✅ Schema V3: categorical heads + direction mask
                # OFFICIAL: direction_buy/direction_sell -> model output direction_softmax (2-class)
                if direction_head_mode in ('softmax', 'direction_class', 'legacy_softmax'):
                    target_cols = ['pivot_quality_tier', 'pivot_time_bucket', 'direction_class', 'direction_mask']
                else:
                    target_cols = ['pivot_quality_tier', 'pivot_time_bucket', 'direction_buy', 'direction_sell', 'direction_mask']
                data = self._ensure_labels_schema_v2_targets(data)

                # Sniper supervision needs pivot_within_dist for gating (dist<=2).
                # Add as an extra target-only column (NOT a model output).
                if 'pivot_within_dist' in data.columns and 'pivot_within_dist' not in target_cols:
                    target_cols = list(target_cols) + ['pivot_within_dist']

                # Timing supervision can be dense (within-N stream). Add within flag as a target-only
                # column so generator/eval can mask pivot_time_bucket coherently.
                if 'pivot_within_N_binary' in data.columns and 'pivot_within_N_binary' not in target_cols:
                    target_cols = list(target_cols) + ['pivot_within_N_binary']
                elif 'pivot_within_N' in data.columns and 'pivot_within_N' not in target_cols:
                    target_cols = list(target_cols) + ['pivot_within_N']
            else:
                # ✅ V2.0: 3-head architecture with binary direction
                target_cols = [
                    'pivot_within_N',
                    'pivot_direction_binary',
                    'pivot_timing_offset',
                    'pivot_quality_mask'
                ]
                # Ensure targets exist and are non-degenerate (rebuild if needed)
                data = self._ensure_multitask_targets(data, mt_cfg)

            # Validate all target columns exist
            missing = [c for c in target_cols if c not in data.columns]
            if missing:
                return False, {'error': f'missing_target_columns: {missing}'}

            # IMPORTANT (schema-v3): do NOT include auxiliary gating targets like pivot_within_dist
            # in the global dropna subset. That column is often NaN for non-pivot rows by design;
            # dropping on it silently discards tier-0 negatives and makes pivot_prob collapse ~1.
            dropna_targets = list(target_cols)
            try:
                is_v3 = mt_schema in ('v3', 'schema_v3', 'labels_v2', 'labels_schema_v2')
                if is_v3 and 'pivot_within_dist' in dropna_targets:
                    dropna_targets = [c for c in dropna_targets if c != 'pivot_within_dist']
            except Exception:
                dropna_targets = list(target_cols)

            before = int(len(data))
            data_clean = data.dropna(subset=dropna_targets + feature_columns)
            after = int(len(data_clean))

            # Schema-v3 structural diagnostics (non-blocking):
            # - rows_before/after_clean
            # - tier0_frac_after (quality tier == 0)
            # - nan_frac(pivot_within_dist)
            try:
                if mt_schema in ('v3', 'schema_v3', 'labels_v2', 'labels_schema_v2'):
                    q = pd.to_numeric(data_clean.get('pivot_quality_tier', np.nan), errors='coerce') if 'pivot_quality_tier' in data_clean.columns else None
                    tier0_frac_after = float((q.fillna(0) <= 0).mean()) if q is not None and len(q) else float('nan')

                    pw = None
                    if 'pivot_within_dist' in data.columns:
                        pw = pd.to_numeric(data.get('pivot_within_dist', np.nan), errors='coerce')
                    nan_frac_dist = float(pw.isna().mean()) if pw is not None and len(pw) else float('nan')

                    drop_frac = (1.0 - (after / float(max(1, before)))) if before > 0 else float('nan')
                    self.logger.info(
                        f"[Clean][V3] rows_before={before} rows_after={after} drop_frac={drop_frac:.4f} "
                        f"tier0_frac_after={tier0_frac_after:.4f} nan_frac_pivot_within_dist={nan_frac_dist:.4f}"
                    )
                    if np.isfinite(tier0_frac_after) and tier0_frac_after < 0.30:
                        self.logger.warning(
                            "[Clean][V3] RED FLAG: tier0_frac_after < 0.30. "
                            "This often indicates unintended cleaning/masking that can collapse pivot_prob learning."
                        )
            except Exception:
                pass

            # Light diagnostics: flag when cleaning removes an unexpectedly large fraction.
            try:
                if mt_schema in ('v3', 'schema_v3', 'labels_v2', 'labels_schema_v2') and 'pivot_quality_tier' in data.columns:
                    if before > 0:
                        dropped = before - after
                        frac = dropped / float(before)
                        if frac > 0.10:
                            self.logger.warning(
                                f"[Clean][V3] dropna removed {dropped}/{before} rows ({frac*100:.1f}%). "
                                f"dropna_targets={dropna_targets}"
                            )
            except Exception:
                pass

            # Guard-rail: schema-v3 official dual-head must have both BUY and SELL supervision.
            # This prevents silent degenerate training runs (e.g., all BUY=0 or all SELL=0).
            try:
                is_v3 = mt_schema in ('v3', 'schema_v3', 'labels_v2', 'labels_schema_v2')
                is_buy_sell = direction_head_mode not in ('softmax', 'direction_class', 'legacy_softmax')
                if is_v3 and is_buy_sell and ('direction_buy' in data_clean.columns) and ('direction_sell' in data_clean.columns):
                    seq_len = int(self.lstm_model.sequence_length)
                    if len(data_clean) > seq_len:
                        buy_all = pd.to_numeric(data_clean['direction_buy'], errors='coerce').fillna(0).astype(int).values[seq_len:]
                        sell_all = pd.to_numeric(data_clean['direction_sell'], errors='coerce').fillna(0).astype(int).values[seq_len:]
                        mask_all = pd.to_numeric(data_clean.get('direction_mask', 1), errors='coerce').fillna(1).astype(int).values[seq_len:]

                        supervised = (mask_all > 0) & ((buy_all > 0) | (sell_all > 0))
                        n_sup = int(np.sum(supervised))
                        n_buy = int(np.sum(buy_all[supervised] > 0)) if n_sup > 0 else 0
                        n_sell = int(np.sum(sell_all[supervised] > 0)) if n_sup > 0 else 0

                        min_sup = int(os.getenv('LSTM_MIN_SUPERVISED_DIR_SAMPLES', '500') or 500)
                        if n_sup >= min_sup and (n_buy == 0 or n_sell == 0):
                            return False, {
                                'error': (
                                    'degenerate_direction_dual_targets: '
                                    f'supervised={n_sup} buy_pos={n_buy} sell_pos={n_sell} '
                                    f'(min_required={min_sup}). '
                                    'Check label generation and action_mode mapping.'
                                )
                            }
            except Exception:
                pass

            # Optional cap for smoke runs (does not change defaults)
            try:
                max_rows_env = int(os.getenv('LSTM_MAX_ROWS', '0') or 0)
            except Exception:
                max_rows_env = 0
            try:
                max_rows_cfg = int((getattr(self.config, 'config', {}) or {}).get('training', {}).get('pipeline', {}).get('lstm_max_rows', 0) or 0)
            except Exception:
                max_rows_cfg = 0
            max_rows = max(max_rows_env, max_rows_cfg)
            if max_rows > 0 and len(data_clean) > max_rows:
                self.logger.info(f"[Generator] LSTM_MAX_ROWS cap active: {len(data_clean)} -> {max_rows} (tail)")
                data_clean = data_clean.iloc[-max_rows:].copy()

            # Log schema-v3 target distributions (helps diagnose masked-head collapse)
            try:
                if mt_schema in ('v3', 'schema_v3', 'labels_v2', 'labels_schema_v2'):
                    seq_len = int(self.lstm_model.sequence_length)
                    if len(data_clean) > seq_len:
                        q_all = pd.to_numeric(data_clean.get('pivot_quality_tier', 0), errors='coerce').fillna(0).astype(int).values[seq_len:]
                        t_all = pd.to_numeric(data_clean.get('pivot_time_bucket', 0), errors='coerce').fillna(0).astype(int).values[seq_len:]
                        d_all = pd.to_numeric(data_clean.get('direction_class', 2), errors='coerce').fillna(2).astype(int).values[seq_len:]
                        m_all = pd.to_numeric(data_clean.get('direction_mask', 1), errors='coerce').fillna(1).astype(int).values[seq_len:]

                        # pivot presence is encoded by quality tier (>0)
                        pivot_rate = float(np.mean(q_all > 0)) if len(q_all) else float('nan')
                        # direction supervision is encoded by direction_class != 2 (unknown)
                        sup_dir = (m_all > 0) & (d_all != 2)
                        sup_dir_rate = float(np.mean(sup_dir)) if len(sup_dir) else float('nan')

                        q_counts = np.bincount(np.clip(q_all, 0, 3), minlength=4).tolist()
                        d_counts = np.bincount(np.clip(d_all[sup_dir], 0, 2), minlength=3).tolist() if np.any(sup_dir) else [0, 0, 0]
                        t_sup = (q_all > 0)
                        t_counts = np.bincount(np.clip(t_all[t_sup], 0, 3), minlength=4).tolist() if np.any(t_sup) else [0, 0, 0, 0]

                        self.logger.info(
                            f"[Targets][V3] pivot_rate={pivot_rate:.4f} supervised_dir_rate={sup_dir_rate:.4f} "
                            f"quality_counts(0..3)={q_counts} dir_counts(0..2, supervised)={d_counts} time_counts(0..3, pivots)={t_counts}"
                        )

                        # Optional: compute BUY/SELL class weights for official dual head
                        self._direction_dual_class_weights_v3 = None
                        try:
                            dir_bal = (mt_cfg.get('direction_balance', {}) or {}) if isinstance(mt_cfg, dict) else {}
                            if bool(dir_bal.get('enabled', False)) and ('direction_buy' in data_clean.columns) and ('direction_sell' in data_clean.columns):
                                max_w = float(dir_bal.get('max_weight', 10.0) or 10.0)
                                buy_all = pd.to_numeric(data_clean.get('direction_buy', 0), errors='coerce').fillna(0).astype(int).values[seq_len:]
                                sell_all = pd.to_numeric(data_clean.get('direction_sell', 0), errors='coerce').fillna(0).astype(int).values[seq_len:]
                                # Use train split only
                                buy_tr = buy_all[:train_sequences]
                                sell_tr = sell_all[:train_sequences]
                                n_buy = int(np.sum(buy_tr > 0))
                                n_sell = int(np.sum(sell_tr > 0))
                                n_sup = int(n_buy + n_sell)
                                if n_sup > 0 and n_buy > 0 and n_sell > 0:
                                    w_buy = n_sup / (2.0 * n_buy)
                                    w_sell = n_sup / (2.0 * n_sell)
                                    mn = min(w_buy, w_sell)
                                    w_buy = float(min(w_buy / mn, max_w))
                                    w_sell = float(min(w_sell / mn, max_w))
                                    self._direction_dual_class_weights_v3 = (w_buy, w_sell)
                                    self.logger.info(f"[Targets][V3] direction_dual class weights (capped): w_buy={w_buy:.3f}, w_sell={w_sell:.3f}")
                        except Exception:
                            self._direction_dual_class_weights_v3 = None
            except Exception:
                pass

            if len(data_clean) < self.input_window * 2:
                return False, {'error': 'not_enough_data'}
            
            # ✅ GENERATOR-BASED: Nessuna materializzazione, calcolo steps
            seq_len = self.lstm_model.sequence_length
            n_sequences = len(data_clean) - seq_len
            if n_sequences <= 0:
                return False, {'error': 'sequence_build_failed'}
            
            # Calcola steps per epoch coerenti con _create_sequence_generator()
            # (split per righe, poi n_seq = len(subset)-seq_len, batches = ceil(n_seq/batch_size))
            split_idx = int(len(data_clean) * 0.8)
            train_sequences = max(0, split_idx - seq_len)
            val_sequences = max(0, (len(data_clean) - split_idx) - seq_len)
            batch_size = int(self.lstm_model.batch_size)
            train_steps = max(1, int(math.ceil(train_sequences / max(1, batch_size))))
            val_steps = max(1, int(math.ceil(val_sequences / max(1, batch_size))))

            # Optional step caps (smoke/debug runs; keeps temporal split intact)
            try:
                max_train_steps_env = int(os.getenv('LSTM_MAX_TRAIN_STEPS_PER_EPOCH', '0') or 0)
            except Exception:
                max_train_steps_env = 0
            try:
                max_val_steps_env = int(os.getenv('LSTM_MAX_VAL_STEPS_PER_EPOCH', '0') or 0)
            except Exception:
                max_val_steps_env = 0
            try:
                max_train_steps_cfg = int(mt_cfg.get('max_train_steps_per_epoch', 0) or 0)
            except Exception:
                max_train_steps_cfg = 0
            try:
                max_val_steps_cfg = int(mt_cfg.get('max_val_steps_per_epoch', 0) or 0)
            except Exception:
                max_val_steps_cfg = 0
            max_train_steps = max(max_train_steps_env, max_train_steps_cfg)
            max_val_steps = max(max_val_steps_env, max_val_steps_cfg)
            if max_train_steps > 0:
                train_steps = min(train_steps, max_train_steps)
            if max_val_steps > 0:
                val_steps = min(val_steps, max_val_steps)
            
            self.logger.info(f"[Generator] {n_sequences} sequences total: "
                           f"train={train_sequences} ({train_steps} steps), "
                           f"val={val_sequences} ({val_steps} steps), "
                           f"batch_size={batch_size}")

            diagnostics: Dict[str, any] = {}

            # Quick sanity on label balance in train/val split (helps catch degenerate targets)
            try:
                if target_mode == LSTM_MODE_SCORE_ONLY:
                    score_all = pd.to_numeric(data_clean['lstm_score_target'], errors='coerce').fillna(0.0).values
                    seq_score = score_all[seq_len:]
                    tr_score = seq_score[:train_sequences]
                    va_score = seq_score[train_sequences:train_sequences + val_sequences]
                    diagnostics['score_train_mean'] = float(np.mean(tr_score)) if len(tr_score) else None
                    diagnostics['score_val_mean'] = float(np.mean(va_score)) if len(va_score) else None
                    diagnostics['score_train_std'] = float(np.std(tr_score)) if len(tr_score) else None
                    diagnostics['score_val_std'] = float(np.std(va_score)) if len(va_score) else None
                    self.logger.info(
                        "[Targets][score_only] train mean=%.4f std=%.4f | val mean=%.4f std=%.4f",
                        diagnostics['score_train_mean'] or 0.0,
                        diagnostics['score_train_std'] or 0.0,
                        diagnostics['score_val_mean'] or 0.0,
                        diagnostics['score_val_std'] or 0.0,
                    )
                    self._pivot_class_weights = None
                    self._direction_class_weights = None
                    self._quality_class_weights_v3 = None
                    self._quality_pivot_subset_class_weights_v3 = None
                    self._time_class_weights_v3 = None
                    self._direction_dual_class_weights_v3 = None
                else:
                    piv_col = 'pivot_within_N_binary' if 'pivot_within_N_binary' in data_clean.columns else 'pivot_within_N'
                    piv = pd.to_numeric(data_clean[piv_col], errors='coerce').fillna(0).values
                    seq_piv = piv[seq_len:]
                    tr = seq_piv[:train_sequences]
                    va = seq_piv[train_sequences:train_sequences + val_sequences]
                    tr_pos = int(np.sum(tr > 0.5))
                    va_pos = int(np.sum(va > 0.5))
                    diagnostics['pivot_within_train_pos'] = tr_pos
                    diagnostics['pivot_within_train_total'] = int(len(tr))
                    diagnostics['pivot_within_val_pos'] = va_pos
                    diagnostics['pivot_within_val_total'] = int(len(va))
                    self.logger.info(
                        f"[Targets] {piv_col} positives: train={tr_pos}/{len(tr)} ({(tr_pos/max(1,len(tr)))*100:.3f}%), "
                        f"val={va_pos}/{len(va)} ({(va_pos/max(1,len(va)))*100:.3f}%)"
                    )

                    tr_total = int(len(tr))
                    tr_neg = int(tr_total - tr_pos)
                    if tr_total > 0 and tr_pos > 0 and tr_neg > 0:
                        w0 = tr_total / (2.0 * tr_neg)
                        w1 = tr_total / (2.0 * tr_pos)
                        mn = min(w0, w1)
                        w0 = float(min(w0 / mn, float(mt_cfg.get('max_pivot_class_weight', 3.0) or 3.0)))
                        w1 = float(min(w1 / mn, float(mt_cfg.get('max_pivot_class_weight', 3.0) or 3.0)))
                        self._pivot_class_weights = (w0, w1)
                        self.logger.info(f"[Targets] pivot_within_N class weights (capped): w0={w0:.3f}, w1={w1:.3f}")
                    else:
                        self._pivot_class_weights = None

                    try:
                        dir_all = pd.to_numeric(data_clean['pivot_direction_binary'], errors='coerce').fillna(0).values
                        seq_dir = dir_all[seq_len:]
                        tr_dir = seq_dir[:train_sequences]
                        tr_mask = (tr > 0.5)
                        q_seq = None
                        if 'pivot_quality_mask' in data_clean.columns:
                            q_all = pd.to_numeric(data_clean['pivot_quality_mask'], errors='coerce').fillna(0).values
                            q_seq = q_all[seq_len:]
                        tr_eff_mask = tr_mask if q_seq is None else (tr_mask & (q_seq[:train_sequences] > 0.5))
                        n_eff = int(tr_eff_mask.sum())
                        if n_eff > 0:
                            tr_on = (tr_dir[tr_eff_mask] > 0.5).astype(int)
                            n_pos = int((tr_on == 1).sum())
                            n_neg = int((tr_on == 0).sum())
                            if n_pos > 0 and n_neg > 0:
                                dw0 = n_eff / (2.0 * n_neg)
                                dw1 = n_eff / (2.0 * n_pos)
                                mn = min(dw0, dw1)
                                cap = float(mt_cfg.get('max_direction_class_weight', 3.0) or 3.0)
                                self._direction_class_weights = (float(min(dw0 / mn, cap)), float(min(dw1 / mn, cap)))
                                self.logger.info(
                                    "[Targets] pivot_direction_binary class weights (capped, on effective pivots): "
                                    f"w0(MAX)={self._direction_class_weights[0]:.3f}, w1(MIN)={self._direction_class_weights[1]:.3f}"
                                )
                            else:
                                self._direction_class_weights = None
                        else:
                            self._direction_class_weights = None
                    except Exception:
                        self._direction_class_weights = None

                    self._direction_dual_class_weights_v3 = None
                    self._quality_class_weights_v3 = None
                    self._quality_pivot_subset_class_weights_v3 = None
                    self._time_class_weights_v3 = None

                    is_v3 = str(mt_cfg.get('schema_version', mt_cfg.get('schema', 'v2')) or 'v2').lower() in (
                        'v3', 'schema_v3', 'labels_v2', 'labels_schema_v2'
                    )
                    if is_v3 and len(data_clean) > seq_len:
                        q_all = pd.to_numeric(data_clean.get('pivot_quality_tier', 0), errors='coerce').fillna(0).astype(int).values
                        q_seq = q_all[seq_len:]
                        q_tr = q_seq[:train_sequences]
                        counts = np.bincount(np.clip(q_tr, 0, 3), minlength=4).astype(np.float64)
                        total = float(np.sum(counts))
                        if total > 0 and np.all(counts > 0):
                            w = total / (4.0 * counts)
                            w = w / float(np.min(w))
                            cap = float(mt_cfg.get('max_quality_class_weight', 6.0) or 6.0)
                            self._quality_class_weights_v3 = np.minimum(w, cap).astype(np.float32)
                            self.logger.info(f"[Targets][V3] pivot_quality_tier class weights (capped): {self._quality_class_weights_v3.tolist()}")

                        if bool(mt_cfg.get('v3_quality_use_pivot_subset_weights', False)):
                            piv_mask = (np.clip(q_tr, 0, 3) > 0)
                            if int(piv_mask.sum()) > 0:
                                q_piv = np.clip(q_tr[piv_mask], 0, 3)
                                piv_counts = np.bincount(q_piv, minlength=4).astype(np.float64)
                                if np.all(piv_counts[1:] > 0):
                                    piv_total = float(np.sum(piv_counts[1:]))
                                    w_p = piv_total / (3.0 * piv_counts[1:])
                                    w_p = w_p / float(np.min(w_p))
                                    cap = float(mt_cfg.get('max_quality_pivot_subset_weight', 200.0) or 200.0)
                                    w_vec = np.ones((4,), dtype=np.float32)
                                    w_vec[1:] = np.minimum(w_p, cap).astype(np.float32)
                                    self._quality_pivot_subset_class_weights_v3 = w_vec

                        if bool(mt_cfg.get('v3_time_use_class_weights', False)) and 'pivot_time_bucket' in data_clean.columns:
                            t_all = pd.to_numeric(data_clean['pivot_time_bucket'], errors='coerce').fillna(-1).astype(int).values
                            t_seq = t_all[seq_len:]
                            t_tr_raw = t_seq[:train_sequences]
                            t_tr = np.clip(t_tr_raw, 0, 1)
                            sup_mask = None
                            if 'pivot_within_N_binary' in data_clean.columns:
                                w_all = pd.to_numeric(data_clean['pivot_within_N_binary'], errors='coerce').fillna(0.0).values
                                sup_mask = (w_all[seq_len:][:train_sequences] > 0.5)
                            elif 'pivot_within_N' in data_clean.columns:
                                w_all = pd.to_numeric(data_clean['pivot_within_N'], errors='coerce').fillna(0.0).values
                                sup_mask = (w_all[seq_len:][:train_sequences] > 0.5)
                            if sup_mask is None:
                                sup_mask = (np.clip(q_tr, 0, 3) > 0)
                            sup_mask = sup_mask & (t_tr_raw >= 0)
                            if int(sup_mask.sum()) > 0:
                                t_sup = t_tr[sup_mask]
                                t_counts = np.bincount(np.clip(t_sup, 0, 1), minlength=2).astype(np.float64)
                                if np.all(t_counts > 0):
                                    total = float(np.sum(t_counts))
                                    w = total / (2.0 * t_counts)
                                    w = w / float(np.min(w))
                                    cap = float(mt_cfg.get('max_time_class_weight', 30.0) or 30.0)
                                    self._time_class_weights_v3 = np.minimum(w, cap).astype(np.float32)
                                    self.logger.info(f"[Targets][V3] pivot_time_bucket class weights (capped): {self._time_class_weights_v3.tolist()}")

                        try:
                            dir_bal = (mt_cfg.get('direction_balance', {}) or {}) if isinstance(mt_cfg, dict) else {}
                            if bool(dir_bal.get('enabled', False)) and ('direction_buy' in data_clean.columns) and ('direction_sell' in data_clean.columns):
                                max_w = float(dir_bal.get('max_weight', 10.0) or 10.0)
                                buy_all = pd.to_numeric(data_clean.get('direction_buy', 0), errors='coerce').fillna(0).astype(int).values[seq_len:]
                                sell_all = pd.to_numeric(data_clean.get('direction_sell', 0), errors='coerce').fillna(0).astype(int).values[seq_len:]
                                buy_tr = buy_all[:train_sequences]
                                sell_tr = sell_all[:train_sequences]
                                n_buy = int(np.sum(buy_tr > 0))
                                n_sell = int(np.sum(sell_tr > 0))
                                n_sup = int(n_buy + n_sell)
                                if n_sup > 0 and n_buy > 0 and n_sell > 0:
                                    w_buy = n_sup / (2.0 * n_buy)
                                    w_sell = n_sup / (2.0 * n_sell)
                                    mn = min(w_buy, w_sell)
                                    self._direction_dual_class_weights_v3 = (
                                        float(min(w_buy / mn, max_w)),
                                        float(min(w_sell / mn, max_w)),
                                    )
                                    self.logger.info(
                                        "[Targets][V3] direction_dual class weights (capped): "
                                        f"w_buy={self._direction_dual_class_weights_v3[0]:.3f}, "
                                        f"w_sell={self._direction_dual_class_weights_v3[1]:.3f}"
                                    )
                        except Exception:
                            self._direction_dual_class_weights_v3 = None
            except Exception:
                pass

            # Valutazione rapida per decidere retrain (usa piccolo subset materialized)
            latest_meta = None  # self.model_registry.latest('lstm') if self.model_registry else None
            new_metrics_sample = None
            if self.lstm_model.is_trained and latest_meta and False:  # DISABLED registry check
                try:
                    # Materializza solo 500 sequenze per eval veloce
                    eval_size = min(500, val_sequences)
                    X_eval_list, y_eval_list = [], []
                    
                    # Fit scaler se necessario SU SAMPLE RIDOTTO (max 20k righe)
                    if self.lstm_model.scaler is None:
                        from sklearn.preprocessing import MinMaxScaler
                        train_portion = data_clean.iloc[:int(len(data_clean)*0.8)]
                        # Campiona max 20k righe per fit scaler
                        if len(train_portion) > 20000:
                            train_sample = train_portion.sample(n=20000, random_state=42)
                        else:
                            train_sample = train_portion
                        
                        # Replace inf/nan e dropna su righe
                        train_feat = train_sample[feature_columns].replace([np.inf, -np.inf], np.nan)
                        train_data = train_feat.dropna(axis=0, how='any')
                        
                        if len(train_data) == 0:
                            self.logger.warning("[Eval] No valid data for scaler fit, skipping eval")
                            new_metrics_sample = None
                            raise ValueError("No valid training data for scaler (eval path)")
                        
                        self.lstm_model.scaler = MinMaxScaler()
                        self.lstm_model.scaler.fit(train_data)
                        self.lstm_model.feature_columns = feature_columns
                        self.logger.info(f"[Generator] Scaler fitted on {len(train_data)} clean rows (eval path)")
                    
                    # Transform SOLO validation subset per eval
                    val_start_idx = int(len(data_clean) * 0.8)
                    val_subset = data_clean.iloc[val_start_idx:]
                    _val_input = val_subset[feature_columns].replace([np.inf, -np.inf], np.nan).fillna(0)
                    feature_data = self.lstm_model.scaler.transform(_val_input)
                    target_data = val_subset[target_cols].values
                    
                    # Prendi ultime eval_size sequenze (validation set)
                    eval_start = len(feature_data) - eval_size - seq_len
                    for i in range(eval_start, len(feature_data) - seq_len, max(1, eval_size // 100)):
                        if len(X_eval_list) >= eval_size:
                            break
                        X_eval_list.append(feature_data[i:i+seq_len])
                        y_eval_list.append(target_data[i+seq_len])
                    
                    X_eval = np.array(X_eval_list[:eval_size], dtype=np.float32)
                    y_eval_arr = np.array(y_eval_list[:eval_size], dtype=np.float32)
                    if target_mode == LSTM_MODE_SCORE_ONLY:
                        y_score = y_eval_arr[:, 0:1].astype(np.float32)
                        sw_eval = (
                            np.clip(y_eval_arr[:, 1].astype(np.float32), 0.0, None)
                            if y_eval_arr.shape[1] >= 2
                            else np.ones((len(y_eval_arr),), dtype=np.float32)
                        )
                        eval_metrics = self.lstm_model.evaluate(X_eval, y_score, sample_weight=sw_eval)
                    else:
                        y_eval = [y_eval_arr[:, 0:1], y_eval_arr[:, 1:]]
                        eval_metrics = self.lstm_model.evaluate(X_eval, y_eval)
                    new_metrics_sample = eval_metrics
                    self.logger.info(f"[Eval] {len(X_eval)} sequences: {eval_metrics}")
                except Exception as e_eval:
                    self.logger.warning(f"Quick eval failed: {e_eval}")
                    new_metrics_sample = None

            # ---------------- Fingerprint gate (prima della decisione finale) ----------------
            current_fp = self._compute_training_fingerprint(
                data_clean,
                feature_columns,
                target_signature=(
                    {
                        'target_mode': LSTM_MODE_SCORE_ONLY,
                        'task': 'score_only',
                    }
                    if target_mode == LSTM_MODE_SCORE_ONLY
                    else {
                        'pivot_lookahead': lookahead_N,
                        'lockout': lockout_after_pivot,
                        'task': 'multitask_pivot_v1',
                    }
                ),
            )
            try:
                base = self._resolve_artifact_base_path()
                fp_dir = os.path.abspath(os.path.dirname(base))
                fp_file = os.path.join(fp_dir, 'last_training_meta.json')
            except Exception:
                fp_file = 'models/lstm/last_training_meta.json'
            prev_fp_data = None
            if os.path.exists(fp_file):
                try:
                    with open(fp_file, 'r') as fpf:
                        prev_fp_data = json.load(fpf)
                except Exception:
                    prev_fp_data = None
            prev_fp = prev_fp_data.get('fingerprint') if isinstance(prev_fp_data, dict) else None
            prev_size = prev_fp_data.get('data_size') if isinstance(prev_fp_data, dict) else None
            # Heuristic: se fingerprint identico e crescita dati < policy.new_data_ratio => skip subito
            if (not force and self.lstm_model.is_trained and prev_fp == current_fp and prev_size and prev_size > 0):
                growth_ratio = (len(data_clean) - prev_size) / prev_size if len(data_clean) > prev_size else 0.0
                min_ratio = float(self.retrain_policy.get('new_data_ratio', 0.15))
                if growth_ratio < (min_ratio * 0.8):  # usa margine -20% per essere un po' più permissivi
                    self.logger.info(f"⏭️ Skip LSTM training (fingerprint invariato, growth {growth_ratio:.3f} < threshold {min_ratio})")
                    # Se file fingerprint manca (raro) lo scriviamo ora
                    if not os.path.exists(fp_file):
                        try:
                            os.makedirs(os.path.dirname(fp_file), exist_ok=True)
                            with open(fp_file, 'w') as fpf:
                                json.dump({'fingerprint': current_fp, 'saved_at': datetime.utcnow().isoformat(timespec='seconds'), 'data_size': len(data_clean)}, fpf, indent=2)
                        except Exception:
                            pass
                    return False, {'skipped': True, 'reason': 'fingerprint_unchanged', 'growth_ratio': growth_ratio}
            # Verifica retrain (SIMPLIFIED without registry)
            should = True  # Always train when called (registry logic disabled)
            crit = {'forced': force, 'reason': 'registry_disabled'}
            
            if not force and self.lstm_model.is_trained:
                # Skip only if already trained and not forced
                self.logger.info(f"⏭️ Skip retrain LSTM - already trained")
                return False, {'skipped': True, 'reason': 'already_trained'}

            # Tentativo retrain incrementale se modello già esiste ed è addestrato
            if self.lstm_model.is_trained and not force:
                try:
                    inc_done, inc_info = self._attempt_incremental_retrain(data_clean, feature_columns, label_col='label' if 'label' in data_clean.columns else 'target')
                    if inc_done:
                        self.logger.info(f"♻️ Incremental retrain completato: {inc_info}")
                        self._save_lstm_model_safe()
                        return True, {'retrain_reasons': crit, 'incremental': True, 'metrics': inc_info.get('metrics')}
                except Exception as e:
                    self.logger.warning(f"Incremental retrain fallito, fallback full: {e}")

            # Adjust training speed depending on mode (quick|full)
            try:
                mode = getattr(self.config, 'config', {}).get('models', {}).get('lstm', {}).get('mode', 'quick') if hasattr(self.config, 'config') else 'quick'
            except Exception:
                mode = 'quick'
            if mode == 'quick':
                self.lstm_model.epochs = min(30, int(getattr(self.lstm_model, 'epochs', 50)))
            else:
                self.lstm_model.epochs = max(50, int(getattr(self.lstm_model, 'epochs', 50)))

            # Optional epoch caps (smoke/debug runs)
            try:
                max_epochs_env = int(os.getenv('LSTM_MAX_EPOCHS', '0') or 0)
            except Exception:
                max_epochs_env = 0
            try:
                max_epochs_cfg = int(mt_cfg.get('max_epochs', 0) or 0)
            except Exception:
                max_epochs_cfg = 0
            max_epochs = max(max_epochs_env, max_epochs_cfg)
            if max_epochs > 0:
                self.lstm_model.epochs = min(int(self.lstm_model.epochs), int(max_epochs))
            self.logger.info(f"🧠 Avvio training LSTM con GENERATOR (force={force}, mode={mode}, epochs={self.lstm_model.epochs}) - motivi: {crit}")
            
            # ✅ GENERATOR-BASED TRAINING: Zero materializzazione, RAM usage < 500MB
            # Fit scaler su SAMPLE ridotto (max 20k righe)
            if self.lstm_model.scaler is None:
                from sklearn.preprocessing import MinMaxScaler
                train_portion = data_clean.iloc[:int(len(data_clean)*0.8)]
                # Campiona max 20k righe per fit scaler efficiente
                if len(train_portion) > 20000:
                    train_sample = train_portion.sample(n=20000, random_state=42)
                else:
                    train_sample = train_portion
                
                # Replace inf/nan SOLO nelle features, poi dropna solo su righe incomplete
                train_feat = train_sample[feature_columns].replace([np.inf, -np.inf], np.nan)
                # Dropna su RIGHE (axis=0) che hanno QUALSIASI NaN
                train_data = train_feat.dropna(axis=0, how='any')
                
                if len(train_data) == 0:
                    return False, {'error': 'No valid training data after cleaning (all NaN/inf)'}
                
                self.lstm_model.scaler = MinMaxScaler()
                self.lstm_model.scaler.fit(train_data)
                self.lstm_model.feature_columns = feature_columns
                self.logger.info(f"[Generator] Scaler fitted on {len(train_data)} clean rows (from {len(train_sample)} sampled, {len(data_clean)} total)")
            
            # Crea generators
            train_gen = self._create_sequence_generator(
                df=data_clean,
                feature_cols=feature_columns,
                target_cols=target_cols,
                batch_size=batch_size,
                split='train',
                train_ratio=0.8
            )
            
            val_gen = self._create_sequence_generator(
                df=data_clean,
                feature_cols=feature_columns,
                target_cols=target_cols,
                batch_size=batch_size,
                split='val',
                train_ratio=0.8
            )
            
            # Train con generator
            history = self.lstm_model.train_with_generator(
                train_generator=train_gen,
                train_steps=train_steps,
                val_generator=val_gen,
                val_steps=val_steps
            )
            
            if not history:
                return False, {'error': 'training_failed'}

            # If training was skipped (e.g., freeze), do not proceed to evaluation/saving as if trained.
            try:
                if isinstance(history, dict) and history.get('skipped'):
                    return False, {
                        'skipped': True,
                        'reason': history.get('reason', 'unknown'),
                        'history': history,
                        'retrain_reasons': crit,
                        'features_count': int(len(feature_columns)),
                    }
            except Exception:
                pass

            # Log last-epoch metrics (useful for quick experiment comparisons)
            last_epoch_metrics: Dict[str, any] = {}
            try:
                def _last(v):
                    return v[-1] if isinstance(v, (list, tuple)) and len(v) else v
                last_metrics = {k: _last(v) for k, v in (history or {}).items()}
                keys = [
                    'loss', 'val_loss',
                    'pivot_within_N_loss', 'val_pivot_within_N_loss',
                    'pivot_within_N_bin_acc', 'val_pivot_within_N_bin_acc',
                    'pivot_within_N_aucpr', 'val_pivot_within_N_aucpr',
                    'pivot_within_N_precision', 'val_pivot_within_N_precision',
                    'pivot_within_N_recall', 'val_pivot_within_N_recall',
                    'pivot_direction_binary_loss', 'val_pivot_direction_binary_loss',
                    'pivot_direction_binary_bin_acc', 'val_pivot_direction_binary_bin_acc',
                    'pivot_direction_binary_dir_bin_acc', 'val_pivot_direction_binary_dir_bin_acc',
                    'pivot_direction_binary_dir_precision', 'val_pivot_direction_binary_dir_precision',
                    'pivot_direction_binary_dir_recall', 'val_pivot_direction_binary_dir_recall',
                    'pivot_timing_offset_loss', 'val_pivot_timing_offset_loss',
                    'pivot_timing_offset_timing_mae', 'val_pivot_timing_offset_timing_mae',
                ]
                brief = {k: last_metrics.get(k) for k in keys if k in last_metrics}
                last_epoch_metrics = brief or last_metrics
                if brief:
                    self.logger.info(f"[Train] Last-epoch metrics: {brief}")
                else:
                    self.logger.debug(f"[Train] History keys: {list(last_metrics.keys())}")
            except Exception:
                pass
            
            # Evaluate su validation set (materializza solo per metriche finali)
            try:
                eval_size = min(1000, val_sequences)
                X_eval_list, y_eval_list = [], []
                # Transform SOLO validation subset (evita 3GB allocation su full dataset)
                val_start_idx = int(len(data_clean) * 0.8)
                val_subset = data_clean.iloc[val_start_idx:]
                _val2_input = val_subset[feature_columns].replace([np.inf, -np.inf], np.nan).fillna(0)
                feature_data = self.lstm_model.scaler.transform(_val2_input)
                try:
                    clip_scaled = True
                    try:
                        mt_cfg = getattr(self.config, 'config', {}).get('models', {}).get('lstm_multitask', {}) if hasattr(self.config, 'config') else {}
                        clip_scaled = bool(mt_cfg.get('clip_scaled_features', True))
                    except Exception:
                        clip_scaled = True
                    if clip_scaled:
                        feature_data = np.clip(feature_data, 0.0, 1.0)
                except Exception:
                    pass
                target_data = val_subset[target_cols].values
                eval_start = max(0, len(feature_data) - eval_size - seq_len)
                
                for i in range(eval_start, len(feature_data) - seq_len, max(1, eval_size // 200)):
                    if len(X_eval_list) >= eval_size:
                        break
                    X_eval_list.append(feature_data[i:i+seq_len])
                    y_eval_list.append(target_data[i+seq_len])
                
                X_eval = np.array(X_eval_list[:eval_size], dtype=np.float32)
                y_eval_arr = np.array(y_eval_list[:eval_size], dtype=np.float32)
                if target_mode == LSTM_MODE_SCORE_ONLY:
                    y_score = y_eval_arr[:, 0:1].astype(np.float32)
                    sw_eval = (
                        np.clip(y_eval_arr[:, 1].astype(np.float32), 0.0, None)
                        if y_eval_arr.shape[1] >= 2
                        else np.ones((len(y_eval_arr),), dtype=np.float32)
                    )
                    final_metrics = self.lstm_model.evaluate(X_eval, y_score, sample_weight=sw_eval)
                elif mt_schema in ('v3', 'schema_v3', 'labels_v2', 'labels_schema_v2'):
                    # ✅ Schema V3: categorical heads (quality/time) + direction head (dual or softmax)
                    y_q = y_eval_arr[:, 0:1].astype(np.int32)
                    y_t_raw = y_eval_arr[:, 1:2].astype(np.int32)
                    y_t = np.clip(y_t_raw, 0, 1).astype(np.int32)

                    is_dual = not (direction_head_mode in ('softmax', 'direction_class', 'legacy_softmax'))
                    if is_dual:
                        y_d2 = y_eval_arr[:, 2:4].astype(np.float32)
                        y_m = y_eval_arr[:, 4].astype(np.float32) if y_eval_arr.shape[1] >= 5 else np.ones((len(y_eval_arr),), dtype=np.float32)
                        y_eval = {
                            'pivot_quality_tier': y_q,
                            'pivot_time_bucket': y_t,
                            'direction_dual': y_d2,
                        }
                    else:
                        y_d = y_eval_arr[:, 2:3].astype(np.int32)
                        y_m = y_eval_arr[:, 3].astype(np.float32) if y_eval_arr.shape[1] >= 4 else np.ones((len(y_eval_arr),), dtype=np.float32)
                        y_eval = {
                            'pivot_quality_tier': y_q,
                            'pivot_time_bucket': y_t,
                            'direction_class': y_d,
                        }

                    # Sample weights mirror training:
                    # - quality: all rows
                    # - time: within-N supervision when available; else pivot-present (tier>0)
                    # - direction: only when supervised (mask=1; plus valid label)
                    sw_quality = np.ones((len(y_eval_arr),), dtype=np.float32)
                    sw_time = _v3_time_supervision_mask(y_eval_arr, target_cols, y_q)
                    sw_time = sw_time * (y_t_raw.reshape(-1) >= 0).astype(np.float32)

                    if is_dual:
                        sup = (y_m > 0.5).astype(np.float32) * (np.sum(y_d2, axis=1) > 0.5).astype(np.float32)
                        sw_dir = sup
                        dir_key = 'direction_dual'
                    else:
                        sup = (y_m > 0.5).astype(np.float32) * (y_d.reshape(-1) != 2).astype(np.float32)
                        sw_dir = sup
                        dir_key = 'direction_class'

                    v3_normalize_masked_losses = True
                    try:
                        mt_cfg = getattr(self.config, 'config', {}).get('models', {}).get('lstm_multitask', {}) if hasattr(self.config, 'config') else {}
                        v3_normalize_masked_losses = bool(mt_cfg.get('v3_normalize_masked_losses', True))
                    except Exception:
                        v3_normalize_masked_losses = True

                    if v3_normalize_masked_losses:
                        def _normalize_masked_weights(sw: np.ndarray) -> np.ndarray:
                            try:
                                sw = sw.astype(np.float32, copy=False)
                                denom = float(np.sum(sw))
                                if denom <= 0.0:
                                    return sw
                                return sw * (float(len(sw)) / denom)
                            except Exception:
                                return sw

                        sw_time = _normalize_masked_weights(sw_time)
                        sw_dir = _normalize_masked_weights(sw_dir)

                    sw_eval = {
                        'pivot_quality_tier': sw_quality,
                        'pivot_time_bucket': sw_time,
                        dir_key: sw_dir,
                    }

                    final_metrics = self.lstm_model.evaluate(X_eval, y_eval, sample_weight=sw_eval)
                else:
                    # ✅ PRODUCTION V2.0: Split targets correctly for 3-HEAD binary direction evaluation
                    y_eval = [
                        y_eval_arr[:, 0:1],
                        y_eval_arr[:, 1:2],
                        y_eval_arr[:, 2:3],
                    ]

                    # Match training masking: direction/timing are evaluated only on (quality) pivots
                    pivot_mask = (y_eval_arr[:, 0] > 0.5).astype(np.float32)
                    if y_eval_arr.shape[1] >= 4:
                        quality_mask = np.clip(y_eval_arr[:, 3], 0.0, 1.0).astype(np.float32)
                    else:
                        quality_mask = np.ones((len(pivot_mask),), dtype=np.float32)
                    eff_mask = pivot_mask * quality_mask
                    sw_eval = [
                        np.ones((len(pivot_mask),), dtype=np.float32),
                        eff_mask,
                        eff_mask,
                    ]

                    final_metrics = self.lstm_model.evaluate(X_eval, y_eval, sample_weight=sw_eval)
            except Exception as e_eval:
                self.logger.warning(f"Final evaluation failed: {e_eval}")
                final_metrics = {}

            # Simple pivot threshold calibration (density-matching on validation tail)
            try:
                preds = self.lstm_model.model.predict(X_eval, verbose=0)
                # Detect schema by prediction shapes (v2: 3 heads with scalars; v3: categorical heads).
                is_v3 = False
                try:
                    is_v3 = (isinstance(preds, (list, tuple)) and len(preds) >= 3 and np.asarray(preds[0]).ndim == 2 and np.asarray(preds[0]).shape[1] == 4)
                except Exception:
                    is_v3 = False

                if target_mode == LSTM_MODE_SCORE_ONLY:
                    y_score_pred = np.asarray(preds).reshape(-1)
                    y_score_true = np.asarray(y_eval_arr[:, 0]).reshape(-1)
                    calib = {
                        'lstm_score_pred_mean': float(np.mean(y_score_pred)) if len(y_score_pred) else None,
                        'lstm_score_pred_p10': float(np.quantile(y_score_pred, 0.10)) if len(y_score_pred) else None,
                        'lstm_score_pred_p50': float(np.quantile(y_score_pred, 0.50)) if len(y_score_pred) else None,
                        'lstm_score_pred_p90': float(np.quantile(y_score_pred, 0.90)) if len(y_score_pred) else None,
                        'lstm_score_true_mean': float(np.mean(y_score_true)) if len(y_score_true) else None,
                        'calibrated_on': 'validation_tail',
                        'calibration_n': int(len(y_score_pred)),
                        'schema': LSTM_MODE_SCORE_ONLY,
                    }
                    setattr(self.lstm_model, 'calibrated_thresholds', {'lstm_score': 0.5})
                    setattr(self.lstm_model, 'calibration_report', calib)
                    self.logger.info(
                        "[Calib][score_only] pred_mean=%.4f true_mean=%.4f",
                        calib['lstm_score_pred_mean'] or 0.0,
                        calib['lstm_score_true_mean'] or 0.0,
                    )
                elif is_v3:
                    # Schema-v3: pivot_prob = 1 - P(tier0)
                    q_probs = np.asarray(preds[0])
                    pivot_prob_pred = np.clip(1.0 - q_probs[:, 0], 0.0, 1.0).reshape(-1)
                    q_true = np.asarray(y_eval_arr[:, 0]).reshape(-1)
                    pivot_true = (q_true > 0.0)

                    true_rate = float(np.mean(pivot_true)) if len(pivot_true) else 0.0
                    if true_rate <= 0.0:
                        thr = 1.0
                    elif true_rate >= 1.0:
                        thr = 0.0
                    else:
                        thr = float(np.quantile(pivot_prob_pred, 1.0 - true_rate))
                        thr = float(np.clip(thr, 0.0, 1.0))

                    calib = {
                        'pivot_prob_threshold_density_match': thr,
                        'pivot_prob_true_rate': true_rate,
                        'pivot_prob_pred_mean': float(np.mean(pivot_prob_pred)) if len(pivot_prob_pred) else None,
                        'pivot_prob_pred_p10': float(np.quantile(pivot_prob_pred, 0.10)) if len(pivot_prob_pred) else None,
                        'pivot_prob_pred_p50': float(np.quantile(pivot_prob_pred, 0.50)) if len(pivot_prob_pred) else None,
                        'pivot_prob_pred_p90': float(np.quantile(pivot_prob_pred, 0.90)) if len(pivot_prob_pred) else None,
                        'calibrated_on': 'validation_tail',
                        'calibration_n': int(len(pivot_prob_pred)),
                        'schema': 'v3',
                    }
                    # Compatibility: gold_train reads 'pivot_within_N' as the calibrated event threshold.
                    setattr(self.lstm_model, 'calibrated_thresholds', {
                        'pivot_within_N': thr,
                        'pivot_prob': thr,
                    })
                    setattr(self.lstm_model, 'calibration_report', calib)
                    self.logger.info(f"[Calib][V3] pivot_prob density-match threshold={thr:.4f} (true_rate={true_rate:.4f})")
                else:
                    # V2 calibration (legacy)
                    y_piv_pred = np.asarray(preds[0]).reshape(-1)
                    y_dir_pred = np.asarray(preds[1]).reshape(-1)
                    y_piv_true = np.asarray(y_eval_arr[:, 0]).reshape(-1)
                    y_dir_true = np.asarray(y_eval_arr[:, 1]).reshape(-1)

                    true_rate = float(np.mean(y_piv_true > 0.5)) if len(y_piv_true) else 0.0
                    if true_rate <= 0.0:
                        thr = 1.0
                    elif true_rate >= 1.0:
                        thr = 0.0
                    else:
                        thr = float(np.quantile(y_piv_pred, 1.0 - true_rate))
                        thr = float(np.clip(thr, 0.0, 1.0))

                    # Direction threshold calibration on effective pivots (pivot * quality mask)
                    eff = (y_piv_true > 0.5)
                    try:
                        eff = eff & (np.asarray(quality_mask).reshape(-1) > 0.5)
                    except Exception:
                        pass

                    dir_thr = None
                    if int(np.sum(eff)) > 0:
                        dir_true_rate = float(np.mean(y_dir_true[eff] > 0.5))
                        if dir_true_rate <= 0.0:
                            dir_thr = 1.0
                        elif dir_true_rate >= 1.0:
                            dir_thr = 0.0
                        else:
                            dir_thr = float(np.quantile(y_dir_pred[eff], 1.0 - dir_true_rate))
                            dir_thr = float(np.clip(dir_thr, 0.0, 1.0))

                    calib = {
                        'pivot_within_N_threshold_density_match': thr,
                        'pivot_within_N_true_rate': true_rate,
                        'pivot_within_N_pred_mean': float(np.mean(y_piv_pred)) if len(y_piv_pred) else None,
                        'pivot_within_N_pred_p10': float(np.quantile(y_piv_pred, 0.10)) if len(y_piv_pred) else None,
                        'pivot_within_N_pred_p50': float(np.quantile(y_piv_pred, 0.50)) if len(y_piv_pred) else None,
                        'pivot_within_N_pred_p90': float(np.quantile(y_piv_pred, 0.90)) if len(y_piv_pred) else None,
                        'pivot_direction_binary_threshold_density_match': dir_thr,
                        'pivot_direction_binary_true_rate_on_effective_pivots': float(np.mean(y_dir_true[eff] > 0.5)) if int(np.sum(eff)) > 0 else None,
                        'pivot_direction_binary_pred_mean_on_effective_pivots': float(np.mean(y_dir_pred[eff])) if int(np.sum(eff)) > 0 else None,
                        'calibrated_on': 'validation_tail',
                        'calibration_n': int(len(y_piv_pred)),
                        'schema': 'v2',
                    }
                    setattr(self.lstm_model, 'calibrated_thresholds', {
                        'pivot_within_N': calib['pivot_within_N_threshold_density_match'],
                        'pivot_direction_binary': calib['pivot_direction_binary_threshold_density_match'],
                    })
                    setattr(self.lstm_model, 'calibration_report', calib)
                    self.logger.info(f"[Calib] pivot_within_N density-match threshold={thr:.4f} (true_rate={true_rate:.4f})")
                    if dir_thr is not None:
                        self.logger.info(f"[Calib] pivot_direction_binary density-match threshold={dir_thr:.4f}")
            except Exception as e_cal:
                self.logger.debug(f"[Calib] calibration skipped: {e_cal}")
            # Salva metadata (SIMPLIFIED without registry)
            # meta = self.model_registry.build_metadata(...) if self.model_registry else None
            # if meta:
            #     self.model_registry.add(meta)
            self.logger.info(f"✅ LSTM retrain completato metrics={final_metrics}")
            # Salvataggio automatico
            self._save_lstm_model_safe()
            
            # Save LSTM metadata card
            try:
                from algorithm.lstm.metadata_card import save_lstm_card
                from algorithm.lstm.fingerprint import save_training_fingerprint, generate_data_hash, generate_config_hash
                
                training_params = {
                    'sequence_length': self.lstm_model.sequence_length,
                    'epochs': self.lstm_model.epochs,
                    'batch_size': self.lstm_model.batch_size
                }
                
                # Generate training fingerprint
                data_hash = generate_data_hash(data_clean, feature_columns)
                config_hash = generate_config_hash(training_params)
                
                fingerprint_path = save_training_fingerprint(
                    data_version=data_hash,
                    config_hash=config_hash,
                    artifact_path=self._resolve_artifact_base_path(),
                    features_schema_hash=current_fp[:16] if current_fp else None,
                    additional_info={
                        'num_samples': len(data_clean),
                        'num_features': len(feature_columns),
                        'feature_columns': sorted(feature_columns),  # Save ALL features (not truncated)
                        'feature_source': 'whitelist' if (os.path.exists('lstm_features_whitelist.json') or os.path.exists('config/lstm_feature_whitelist.json')) else 'auto_detect'
                    }
                )
                
                save_lstm_card(
                    epochs_ran=self.lstm_model.epochs,
                    training_params=training_params,
                    final_metrics=final_metrics,
                    artifact_path=self._resolve_artifact_base_path(),
                    features_schema_hash=current_fp[:16] if current_fp else None,
                    fingerprint_path=fingerprint_path
                )
            except Exception as e_card:
                self.logger.warning(f"Failed to save LSTM metadata card: {e_card}")
            
            # Persiste fingerprint
            try:
                os.makedirs('models/lstm', exist_ok=True)
                with open(fp_file, 'w') as fpf:
                    json.dump({'fingerprint': current_fp, 'saved_at': datetime.utcnow().isoformat(timespec='seconds'), 'data_size': len(data_clean)}, fpf, indent=2)
            except Exception as e_fp:
                self.logger.warning(f"Persistenza fingerprint LSTM fallita: {e_fp}")
            return True, {
                'retrain_reasons': crit,
                'history': history,
                'epochs_run': int(len(history.get('loss', []))) if isinstance(history, dict) and isinstance(history.get('loss'), (list, tuple)) else None,
                'epochs_planned': int(getattr(self.lstm_model, 'epochs', 0) or 0),
                'features_count': int(len(feature_columns)),
                'metrics': final_metrics,
                'last_epoch_metrics': last_epoch_metrics,
                'diagnostics': diagnostics,
            }
        except Exception as e:
            self.logger.error(f"Errore _decide_and_train_if_needed: {e}")
            return False, {'error': str(e)}

    # ---------------- Supporto fingerprint & salvataggio ----------------
    def _save_lstm_model_safe(self):
        """Salva modello LSTM su percorso standard se addestrato.
        
        Con fallback automatico da checkpoints se save_model() fallisce.
        Verifica esistenza file dopo salvataggio per garantire persistenza.
        """
        import shutil
        try:
            if not getattr(self.lstm_model, 'is_trained', False):
                self.logger.error("❌ LSTM model NON addestrato (is_trained=False), skip save")
                return False

            artifact_base = self._resolve_artifact_base_path()
            os.makedirs(os.path.abspath(os.path.dirname(artifact_base)), exist_ok=True)
            
            # TENTATIVO 1: save_model() standard
            self.logger.info("💾 Salvataggio LSTM model via save_model()...")
            save_success = self.lstm_model.save_model(artifact_base)
            
            if save_success:
                self.logger.info("✅ save_model() completato")
            else:
                self.logger.error("❌ save_model() ritornato False (probabile: scaler/feature_columns mancanti)")
            
            # VERIFICA esistenza file dopo save_model()
            base_for_model = artifact_base if str(artifact_base).endswith('_model') else f"{artifact_base}_model"
            required_files = [
                f"{base_for_model}.keras",
                f"{artifact_base}_scaler.pkl",
                f"{artifact_base}_metadata.pkl",
            ]
            
            missing = [f for f in required_files if not os.path.exists(f)]
            
            if missing:
                self.logger.warning(f"⚠️  File mancanti dopo save_model(): {missing}")
                
                # FALLBACK: Copia da checkpoints se disponibile
                checkpoint_model = None
                try:
                    ckpt_cfg = getattr(self.lstm_model, 'checkpoint_cfg', {}) if hasattr(self.lstm_model, 'checkpoint_cfg') else {}
                    if isinstance(ckpt_cfg, dict):
                        checkpoint_model = str(ckpt_cfg.get('path', '') or '').strip() or None
                except Exception:
                    checkpoint_model = None
                if not checkpoint_model:
                    checkpoint_model = 'models/lstm/checkpoints/best.keras'
                if os.path.exists(checkpoint_model):
                    self.logger.info("♻️  FALLBACK: Copiando da checkpoints/best.keras...")
                    
                    try:
                        # Copia modello
                        shutil.copy2(checkpoint_model, f"{base_for_model}.keras")
                        self.logger.info(f"   ✅ Copiato: {os.path.basename(base_for_model)}.keras ({os.path.getsize(f'{base_for_model}.keras')/1024:.1f} KB)")
                        
                        # Salva scaler e metadata se disponibili in memoria
                        if hasattr(self.lstm_model, 'scaler') and self.lstm_model.scaler is not None:
                            import joblib
                            joblib.dump(self.lstm_model.scaler, f"{artifact_base}_scaler.pkl")
                            self.logger.info("   ✅ Scaler salvato da memoria")
                        
                        if hasattr(self.lstm_model, 'feature_columns') and self.lstm_model.feature_columns:
                            import joblib
                            metadata = {
                                'scaler': self.lstm_model.scaler,
                                'feature_columns': self.lstm_model.feature_columns,
                                'sequence_length': self.lstm_model.sequence_length,
                                'is_trained': True,
                                'saved_via': 'fallback_checkpoint',
                                'saved_timestamp': datetime.utcnow().isoformat()
                            }
                            joblib.dump(metadata, f"{artifact_base}_metadata.pkl")
                            self.logger.info("   ✅ Metadata salvato da memoria")
                        
                        save_success = True
                        
                    except Exception as e_fallback:
                        self.logger.error(f"❌ Fallback da checkpoint fallito: {e_fallback}")
                        return False
                else:
                    self.logger.error(f"❌ Checkpoint non disponibile: {checkpoint_model}")
                    self.logger.error("❌ NESSUN modello disponibile per salvataggio!")
                    return False
            else:
                self.logger.info(f"✅ Tutti i file LSTM presenti: {len(required_files)} file")

            # ✅ Keep checkpoint metadata in sync.
            # Many loaders prefer models/lstm/checkpoints/best.keras, and they expect a matching
            # models/lstm/checkpoints/best_metadata.pkl. If we don't refresh it, an older metadata
            # file can cause feature-mismatch or non-causality refusal at load time.
            try:
                checkpoint_model = 'models/lstm/checkpoints/best.keras'
                checkpoint_meta = 'models/lstm/checkpoints/best_metadata.pkl'
                if os.path.exists(checkpoint_model) and os.path.exists('models/lstm/lstm_model_metadata.pkl'):
                    os.makedirs('models/lstm/checkpoints', exist_ok=True)
                    shutil.copy2('models/lstm/lstm_model_metadata.pkl', checkpoint_meta)
                    self.logger.info(f"   ✅ Synced checkpoint metadata: {checkpoint_meta}")
            except Exception as e_sync:
                self.logger.warning(f"Failed to sync checkpoint metadata: {e_sync}")
            
            # Verifica finale dimensioni
            for fpath in required_files:
                if os.path.exists(fpath):
                    size_kb = os.path.getsize(fpath) / 1024
                    self.logger.info(f"   📦 {os.path.basename(fpath)}: {size_kb:.1f} KB")
            
            # Finalize training status
            if save_success:
                try:
                    from algorithm.lstm.status_finalizer import finalize_lstm_training_status, update_readiness_report
                    finalize_lstm_training_status()
                    update_readiness_report(lstm_ready=True, gbm_ready=True)
                except Exception as e_status:
                    self.logger.warning(f"Failed to finalize training status: {e_status}")
            
            return save_success
            
        except Exception as e:
            self.logger.error(f"❌ Salvataggio LSTM fallito con eccezione: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            return False

    def _compute_training_fingerprint(self, data: pd.DataFrame, feature_columns, target_signature: Optional[Dict[str, any]] = None) -> str:
        """Crea un fingerprint hash della configurazione/training set per eventuale skip futuro.

        Nota: attualmente solo calcolato (non ancora usato in gate) per introdurre step incremental.
        """
        try:
            # Costruisce firma label (counts principali) in modo stabile
            label_sig = {}
            try:
                if 'label' in data.columns:
                    vc = data['label'].value_counts().to_dict()
                    for k in sorted(vc.keys()):
                        label_sig[f'label_{k}'] = int(vc[k])
                if 'sequence_point' in data.columns:
                    sp = data['sequence_point'].value_counts().to_dict()
                    label_sig['seq_MIN'] = int(sp.get('MIN', 0))
                    label_sig['seq_MAX'] = int(sp.get('MAX', 0))
            except Exception:
                pass
            meta = {
                'sequence_length': self.lstm_model.sequence_length,
                'layers': self.lstm_model.layers_config,
                'features': sorted(feature_columns),
                'data_size': int(len(data)),
                'label_sig': label_sig,
                'label_cols_present': [c for c in ['label','label_numeric','pivot_within_N'] if c in data.columns],
                'target_signature': target_signature or {}
            }
            raw = json.dumps(meta, sort_keys=True)
            return hashlib.sha1(raw.encode('utf-8')).hexdigest()
        except Exception:
            return 'fingerprint_error'

    def _build_multitask_targets(self, df: pd.DataFrame, lookahead_N: int, lockout_bars: int) -> pd.DataFrame:
        """Crea colonne multitask V2.0 (BINARY DIRECTION):
        - pivot_within_N: 1 se un pivot (MIN o MAX) avverrà entro N barre future (causale: usa sequence_point futura)
        - pivot_direction_binary: binario {0=MAX, 1=MIN} del pivot più vicino entro N barre (se nessuno -> 0; ignorato via sample_weight)
        - pivot_timing_offset: distanza normalizzata in [0,1] fino al pivot più vicino entro N barre (dist/lookahead_N; se nessuno -> 0; ignorato via sample_weight)
        Requisiti: df deve già contenere 'sequence_point'.
        Criteri:
        - Lockout: le prime 'lockout_bars' barre successive a un pivot attuale hanno pivot_within_N=0 per evitare leakage di conferma.
        """
        try:
            if 'sequence_point' not in df.columns:
                self.logger.error("sequence_point mancante per target multitask")
                for col in [
                    'pivot_within_N',
                    'pivot_direction_binary',
                    'pivot_timing_offset',
                    'pivot_quality_mask'
                ]:
                    df[col] = np.nan
                return df
            seq_points = df['sequence_point'].astype(str).values
            n = len(df)
            idx = np.arange(n, dtype=np.int64)

            min_idx = np.flatnonzero(seq_points == 'MIN').astype(np.int64)
            max_idx = np.flatnonzero(seq_points == 'MAX').astype(np.int64)
            INF = np.iinfo(np.int64).max

            def _next_idx_array(pivot_indices: np.ndarray) -> np.ndarray:
                if pivot_indices.size == 0:
                    return np.full(n, INF, dtype=np.int64)
                pos = np.searchsorted(pivot_indices, idx, side='right')
                has = pos < pivot_indices.size
                nxt = np.full(n, INF, dtype=np.int64)
                nxt[has] = pivot_indices[pos[has]]
                return nxt

            next_min = _next_idx_array(min_idx)
            next_max = _next_idx_array(max_idx)
            dist_min = next_min - idx
            dist_max = next_max - idx

            # Keep only future pivots within lookahead window
            dist_min = np.where((dist_min > 0) & (dist_min <= lookahead_N), dist_min, INF)
            dist_max = np.where((dist_max > 0) & (dist_max <= lookahead_N), dist_max, INF)
            nearest_dist = np.minimum(dist_min, dist_max)
            pivot_within = (nearest_dist != INF)

            # Tie-break: if both exist at same distance, prefer MIN (down) to keep deterministic
            is_min_closer = dist_min <= dist_max

            # Optional label-quality gating for direction/timing (training-only via sample_weight)
            # Uses only future-derived quantities (allowed for targets), never used as input features.
            label_quality_cfg = {}
            try:
                label_quality_cfg = getattr(self.config, 'config', {}).get('models', {}).get('lstm_multitask', {}).get('label_quality', {}) if hasattr(self.config, 'config') else {}
            except Exception:
                label_quality_cfg = {}

            # Env overrides (useful for quick experiments)
            env_min_strength = os.getenv('LSTM_LABEL_MIN_PIVOT_STRENGTH_ATR')
            env_amb_margin = os.getenv('LSTM_LABEL_AMBIGUITY_MARGIN_BARS')

            enable_quality = bool(label_quality_cfg.get('enabled', False))
            min_strength_atr = float(label_quality_cfg.get('min_pivot_strength_atr', 0.0))
            ambiguity_margin_bars = int(label_quality_cfg.get('ambiguity_margin_bars', 0))

            if env_min_strength is not None and env_min_strength != '':
                try:
                    min_strength_atr = float(env_min_strength)
                    enable_quality = True
                except Exception:
                    pass
            if env_amb_margin is not None and env_amb_margin != '':
                try:
                    ambiguity_margin_bars = int(float(env_amb_margin))
                    enable_quality = True
                except Exception:
                    pass

            # Lockout after a pivot bar (avoid confirmation leakage)
            if lockout_bars and lockout_bars > 0:
                piv_all = np.sort(np.concatenate([min_idx, max_idx]))
                if piv_all.size:
                    pos_prev = np.searchsorted(piv_all, idx, side='left') - 1
                    prev = np.where(pos_prev >= 0, piv_all[pos_prev], -1)
                    delta = idx - prev
                    in_lockout = (prev >= 0) & (delta >= 1) & (delta <= int(lockout_bars))
                    pivot_within = pivot_within & (~in_lockout)

            # ✅ PRODUCTION V2.0: Binary direction (0=MAX, 1=MIN) for the nearest pivot within window
            pivot_direction_binary = np.zeros(n, dtype=np.float32)
            pivot_direction_binary[pivot_within] = is_min_closer[pivot_within].astype(np.float32)

            # Normalized timing offset to nearest pivot (0..1). If none, 0.
            timing = np.zeros(n, dtype=np.float32)
            if lookahead_N > 0:
                timing[pivot_within] = (nearest_dist[pivot_within].astype(np.float32) / float(lookahead_N))

            # Default: no gating (all pivot samples contribute)
            pivot_quality_mask = pivot_within.astype(np.float32)
            if enable_quality and np.any(pivot_within):
                # Ambiguity: both MIN and MAX exist within window and are too close in time
                ambiguous = np.zeros(n, dtype=bool)
                if ambiguity_margin_bars and ambiguity_margin_bars > 0:
                    both = (dist_min != INF) & (dist_max != INF)
                    ambiguous = both & (np.abs(dist_min - dist_max) <= int(ambiguity_margin_bars))

                # Strength: require nearest pivot to have sufficient ATR-normalized leg size
                strength_bad = np.zeros(n, dtype=bool)
                if min_strength_atr and min_strength_atr > 0.0 and ('pivot_strength_atr' in df.columns):
                    nearest_idx = np.where(is_min_closer, next_min, next_max)
                    valid = pivot_within & (nearest_idx != INF)
                    strength = np.zeros(n, dtype=np.float32)
                    try:
                        svals = df['pivot_strength_atr'].fillna(0.0).values.astype(np.float32)
                        strength[valid] = svals[nearest_idx[valid]]
                    except Exception:
                        strength[valid] = 0.0
                    strength_bad = valid & (strength < float(min_strength_atr))

                good = pivot_within & (~ambiguous) & (~strength_bad)
                pivot_quality_mask = good.astype(np.float32)

            df['pivot_within_N'] = pivot_within.astype(np.float32)
            df['pivot_direction_binary'] = pivot_direction_binary
            df['pivot_timing_offset'] = timing

            # Optional: blend soft_swing_weight into pivot_quality_mask.
            # soft_swing_weight = |soft_swing_position - 50| / 50, max at pivot endpoints.
            # Blending: multiply the binary quality mask by the swing proximity weight so
            # bars near actual price pivots (position ≈ 0 or 100) get full weight, while
            # mid-swing bars get downweighted even if they are "within lookahead window".
            # This directly fixes the timing-labels gap identified in STEP 3 analysis.
            if 'soft_swing_weight' in df.columns:
                try:
                    sw = pd.to_numeric(df['soft_swing_weight'], errors='coerce').fillna(0.1).values.astype(np.float32)
                    sw = np.clip(sw, 0.0, 1.0)
                    blended = pivot_quality_mask * sw
                    # Preserve binary structure: keep as-is for bars with pivot_quality_mask=0;
                    # for pivot bars, weight by swing proximity.  Don't hard-clip to 0/1 — keep
                    # the continuous value so the generator can use it as a soft weight.
                    pivot_quality_mask = blended
                    self.logger.info(
                        f"[pivot_quality_mask] Blended with soft_swing_weight: "
                        f"mean={float(blended[pivot_within].mean()) if pivot_within.any() else 0.0:.3f} "
                        f"(on pivot rows)"
                    )
                except Exception as e_sw:
                    self.logger.warning(f"[pivot_quality_mask] soft_swing_weight blend failed: {e_sw}")

            df['pivot_quality_mask'] = pivot_quality_mask
            # Convenience 3-class label encoding:
            # 0 = no pivot within window
            # 1 = NEXT_MAX
            # 2 = NEXT_MIN
            pivot_label_012 = np.zeros(n, dtype=np.int8)
            if np.any(pivot_within):
                is_min = (pivot_direction_binary >= 0.5) & pivot_within
                is_max = (pivot_direction_binary < 0.5) & pivot_within
                pivot_label_012[is_max] = 1
                pivot_label_012[is_min] = 2
            df['pivot_label_012'] = pivot_label_012
            return df
        except Exception as e:
            self.logger.error(f"Errore build multitask targets: {e}")
            for col in [
                'pivot_within_N',
                'pivot_direction_binary',
                'pivot_timing_offset',
                'pivot_quality_mask'
            ]:
                df[col] = np.nan
            return df

    def _ensure_multitask_targets(self, data: pd.DataFrame, mt_cfg: Dict[str, any]) -> pd.DataFrame:
        """Assicura che le colonne target multitask esistano e siano sane.

        Se mancano o risultano degenerate (es. nessun positivo in pivot_within_N, timing tutti 0, type fuori range),
        rigenera i target a partire da `sequence_point` (o da `is_min`/`is_max` se `sequence_point` manca).
        """
        lookahead_N = int(mt_cfg.get('pivot_lookahead_bars', 30))
        lockout_after_pivot = int(mt_cfg.get('lockout_bars_after_pivot', 2))

        # Ensure sequence_point
        if 'sequence_point' not in data.columns:
            if 'is_min' in data.columns and 'is_max' in data.columns:
                sp = np.where(data['is_min'].fillna(0).values.astype(int) == 1, 'MIN',
                              np.where(data['is_max'].fillna(0).values.astype(int) == 1, 'MAX', 'NEUTRAL'))
                data = data.copy()
                data['sequence_point'] = sp
            else:
                return data

        target_cols = [
            'pivot_within_N',
            'pivot_direction_binary',
            'pivot_timing_offset',
            'pivot_quality_mask'
        ]

        missing = [c for c in target_cols if c not in data.columns]

        # Fast-path: many pipelines generate the 3 core targets but omit pivot_quality_mask.
        # In that case, do NOT rebuild everything; just create a reasonable default mask.
        if missing == ['pivot_quality_mask']:
            try:
                data = data.copy()
                piv = data['pivot_within_N'].fillna(0).values.astype(np.float32)
                qmask = (piv > 0.5).astype(np.float32)
                # Blend with soft_swing_weight if available (continuous timing quality)
                if 'soft_swing_weight' in data.columns:
                    try:
                        sw = pd.to_numeric(data['soft_swing_weight'], errors='coerce').fillna(0.1).values.astype(np.float32)
                        sw = np.clip(sw, 0.0, 1.0)
                        qmask = qmask * sw
                    except Exception:
                        pass
                data['pivot_quality_mask'] = qmask
                return data
            except Exception:
                # Fall back to normal rebuild logic below
                pass
        needs_rebuild = bool(missing)
        if not needs_rebuild:
            piv = data['pivot_within_N'].fillna(0).values
            pos = float(np.sum(piv > 0.5))
            if pos <= 0:
                needs_rebuild = True
            else:
                # timing should not be all-zero if there are positives
                if float(np.nanmax(data['pivot_timing_offset'].values)) <= 0.0:
                    needs_rebuild = True
                # direction_binary should be in [0,1]
                try:
                    if float(np.nanmax(data['pivot_direction_binary'].values)) > 1.0:
                        needs_rebuild = True
                except Exception:
                    needs_rebuild = True

        if needs_rebuild:
            self.logger.warning(
                "⚠️ Multitask targets missing/degenerate; rebuilding from sequence_point "
                f"(lookahead={lookahead_N}, lockout={lockout_after_pivot})"
            )
            data = self._build_multitask_targets(data.copy(), lookahead_N=lookahead_N, lockout_bars=lockout_after_pivot)

            # Log quick stats
            try:
                piv = data['pivot_within_N'].fillna(0).values
                rate = float(np.mean(piv > 0.5)) if len(piv) else 0.0
                npos = int(np.sum(piv > 0.5))
                self.logger.info(f"✅ Rebuilt targets: pivot_within_N_pos={npos}/{len(piv)} ({rate*100:.3f}%)")
            except Exception:
                pass
        return data

    def _ensure_labels_schema_v2_targets(self, data: pd.DataFrame) -> pd.DataFrame:
        """Ensure label-schema v2 enrichment columns exist (derivative only).

                Required columns for schema-v3 training:
                    - pivot_quality_tier, pivot_time_bucket, direction_class, direction_mask
                    - (official dual head) direction_buy, direction_sell

        If missing, we compute them from already-present label/diagnostic columns.
        """
        required = ['pivot_quality_tier', 'pivot_time_bucket', 'direction_class', 'direction_mask']
        try:
            # 1) Ensure enrichment columns exist (quality/time) if missing.
            missing = [c for c in required if c not in data.columns]
            out = data
            if missing:
                from algorithm.labelling.labels_enrichment_v2 import add_labels_schema_v2_columns

            cfg_dict = None
            try:
                if hasattr(self.config, 'get_config'):
                    cfg_dict = self.config.get_config()
                elif hasattr(self.config, 'config'):
                    cfg_dict = getattr(self.config, 'config', None)
            except Exception:
                cfg_dict = None

            if missing:
                out = add_labels_schema_v2_columns(out, config=cfg_dict, overwrite=False)

            # 1b) Ensure V2 multitask targets exist (we reuse them to build dense V3 targets).
            try:
                mt_cfg = getattr(self.config, 'config', {}).get('models', {}).get('lstm_multitask', {}) if hasattr(self.config, 'config') else {}
            except Exception:
                mt_cfg = {}
            try:
                out = self._ensure_multitask_targets(out, mt_cfg)
            except Exception:
                pass

            # 1c) Optional: make schema-v3 pivot targets dense using the lookahead window.
            # This makes pivot_prob learn "pivot within N" (soft), not just exact pivot bars (hard).
            try:
                mode = str(mt_cfg.get('v3_pivot_presence', 'within_N') or 'within_N').lower()
                use_within_pivot_targets = mode in ('within_n', 'within', 'lookahead', 'pivot_within_n')
            except Exception:
                use_within_pivot_targets = True

            if use_within_pivot_targets and ('pivot_within_N' in out.columns) and ('pivot_timing_offset' in out.columns):
                pv_src = 'pivot_within_N_binary' if 'pivot_within_N_binary' in out.columns else 'pivot_within_N'
                pv_with = pd.to_numeric(out[pv_src], errors='coerce').fillna(0.0).to_numpy(dtype=float) > 0.5
                timing = pd.to_numeric(out['pivot_timing_offset'], errors='coerce').fillna(0.0).to_numpy(dtype=float)

                # Time bucket: 4 buckets (0..3). We keep 0 as a valid class.
                num_buckets = 4
                try:
                    num_buckets = int(mt_cfg.get('v3_time_buckets', 4) or 4)
                    if num_buckets < 2:
                        num_buckets = 4
                except Exception:
                    num_buckets = 4

                time_bucket = np.zeros(len(out), dtype=np.int32)
                # pivot_timing_offset in [0,1]; bucketize only when within window.
                t = np.clip(timing, 0.0, 0.999999)
                time_bucket[pv_with] = np.floor(t[pv_with] * float(num_buckets)).astype(np.int32)
                time_bucket = np.clip(time_bucket, 0, num_buckets - 1).astype(np.int32)
                out['pivot_time_bucket'] = time_bucket

                # Quality tier: 0 when no pivot within window; else 1..3.
                # Prefer next-pivot strength if available; otherwise fall back to imminence (1 - timing).
                quality_tier = np.zeros(len(out), dtype=np.int32)
                if np.any(pv_with):
                    quality_score = None
                    # Try strength-at-next-pivot (ATR-normalized) using future pivot indices.
                    if 'pivot_strength_atr' in out.columns and ('sequence_point' in out.columns or ('is_min' in out.columns and 'is_max' in out.columns)):
                        try:
                            # Ensure sequence_point
                            if 'sequence_point' not in out.columns:
                                sp = np.where(pd.to_numeric(out['is_min'], errors='coerce').fillna(0).values.astype(int) == 1, 'MIN',
                                              np.where(pd.to_numeric(out['is_max'], errors='coerce').fillna(0).values.astype(int) == 1, 'MAX', 'NEUTRAL'))
                                out = out.copy()
                                out['sequence_point'] = sp
                            seq_points = out['sequence_point'].astype(str).values
                            n = len(out)
                            idx = np.arange(n, dtype=np.int64)
                            min_idx = np.flatnonzero(seq_points == 'MIN').astype(np.int64)
                            max_idx = np.flatnonzero(seq_points == 'MAX').astype(np.int64)
                            INF = np.iinfo(np.int64).max

                            def _next_idx_array(pivot_indices: np.ndarray) -> np.ndarray:
                                if pivot_indices.size == 0:
                                    return np.full(n, INF, dtype=np.int64)
                                pos = np.searchsorted(pivot_indices, idx, side='right')
                                has = pos < pivot_indices.size
                                nxt = np.full(n, INF, dtype=np.int64)
                                nxt[has] = pivot_indices[pos[has]]
                                return nxt

                            lookahead_N = int(mt_cfg.get('pivot_lookahead_bars', 30) or 30)
                            next_min = _next_idx_array(min_idx)
                            next_max = _next_idx_array(max_idx)
                            dist_min = next_min - idx
                            dist_max = next_max - idx
                            dist_min = np.where((dist_min > 0) & (dist_min <= lookahead_N), dist_min, INF)
                            dist_max = np.where((dist_max > 0) & (dist_max <= lookahead_N), dist_max, INF)
                            is_min_closer = dist_min <= dist_max
                            nearest_idx = np.where(is_min_closer, next_min, next_max)

                            svals = pd.to_numeric(out['pivot_strength_atr'], errors='coerce').fillna(0.0).values.astype(np.float32)
                            strength = np.zeros(n, dtype=np.float32)
                            valid = pv_with & (nearest_idx != INF)
                            strength[valid] = svals[nearest_idx[valid]]

                            # Use strength only if we have enough non-zero samples.
                            nz = strength[valid] > 0
                            if int(np.sum(nz)) >= 200:
                                quality_score = strength
                        except Exception:
                            quality_score = None

                    if quality_score is None:
                        # Fallback: imminence (closer pivot => higher score)
                        quality_score = (1.0 - np.clip(timing, 0.0, 1.0)).astype(np.float32)

                    # Bucketize into 3 tiers using robust quantiles on pivot-present rows.
                    qs = quality_score[pv_with]
                    try:
                        q1, q2 = np.quantile(qs, [0.33, 0.66])
                        # Avoid degenerate thresholds
                        if float(q2 - q1) < 1e-9:
                            q1, q2 = np.quantile(qs, [0.50, 0.80])
                    except Exception:
                        q1, q2 = 0.33, 0.66

                    tier = np.ones(len(out), dtype=np.int32)
                    tier[pv_with & (quality_score >= q1)] = 2
                    tier[pv_with & (quality_score >= q2)] = 3
                    tier[~pv_with] = 0
                    quality_tier = tier

                out['pivot_quality_tier'] = quality_tier

            # 2) Prefer dense, causal direction supervision:
            #    Use existing V2 targets already present in 3_labels.csv:
            #      - pivot_within_N: 1 when a pivot happens within lookahead window
            #      - pivot_direction: 0=NONE, 1=NEXT_MIN, 2=NEXT_MAX
            #    Map to schema-v3 direction_class encoding used by inference:
            #      - direction_class probs are [NEXT_MAX, NEXT_MIN, UNKNOWN]
            #      - so: NEXT_MAX->0, NEXT_MIN->1, UNKNOWN->2
            use_within = True
            try:
                mt_cfg = getattr(self.config, 'config', {}).get('models', {}).get('lstm_multitask', {}) if hasattr(self.config, 'config') else {}
                mode = str(mt_cfg.get('v3_direction_supervision', 'within_N') or 'within_N').lower()
                use_within = (mode in ('within_n', 'within', 'lookahead', 'pivot_within_n'))
            except Exception:
                use_within = True

            if use_within and ('pivot_within_N' in out.columns) and ('pivot_direction' in out.columns):
                pv_src = 'pivot_within_N_binary' if 'pivot_within_N_binary' in out.columns else 'pivot_within_N'
                pv_with = pd.to_numeric(out[pv_src], errors='coerce').fillna(0.0).to_numpy(dtype=float) > 0.5
                pv_dir = pd.to_numeric(out['pivot_direction'], errors='coerce').fillna(0.0).to_numpy(dtype=float).astype(int)

                direction_class = np.full(len(out), 2, dtype=np.int32)  # UNKNOWN by default
                # pivot_direction==2 => NEXT_MAX
                direction_class[pv_with & (pv_dir == 2)] = 0
                # pivot_direction==1 => NEXT_MIN
                direction_class[pv_with & (pv_dir == 1)] = 1

                out['direction_class'] = direction_class
                # Direction mask must be coherent with direction targets.
                # Only supervise direction where we actually have a BUY/SELL label.
                # (If you set this to all-ones, non-pivot rows will appear supervised with [0,0] buy/sell.)
                direction_mask = (pv_with & ((pv_dir == 1) | (pv_dir == 2))).astype(np.int32)
                out['direction_mask'] = direction_mask

                # Official dual-direction targets in ACTION space (BUY/SELL), derived from pivot_direction.
                try:
                    from algorithm.utils.pivot_semantics import action_from_next_pivot

                    action_mode = 'label'
                    try:
                        det = (getattr(self.config, 'config', {}) or {}).get('lstm_signal_detection', {})
                        if isinstance(det, dict):
                            action_mode = str(det.get('action_mode', action_mode) or action_mode)
                    except Exception:
                        action_mode = 'label'
                    action_mode = str(action_mode).strip().lower()

                    actions = np.array([action_from_next_pivot(int(v), action_mode) for v in pv_dir], dtype=np.int8)
                    buy = (pv_with & (actions == 1)).astype(np.int32)
                    sell = (pv_with & (actions == -1)).astype(np.int32)
                    out['direction_buy'] = buy
                    out['direction_sell'] = sell

                    # Final mask: only rows with an actual BUY or SELL target.
                    out['direction_mask'] = ((buy > 0) | (sell > 0)).astype(np.int32)
                except Exception:
                    # Fallback: keep columns present but unsupervised
                    out['direction_buy'] = np.zeros(len(out), dtype=np.int32)
                    out['direction_sell'] = np.zeros(len(out), dtype=np.int32)
                    out['direction_mask'] = np.zeros(len(out), dtype=np.int32)

            # 3) Defensive: ensure dtype sane
            for c in required:
                if c in out.columns:
                    out[c] = pd.to_numeric(out[c], errors='coerce').fillna(0).astype(int)
            for c in ('direction_buy', 'direction_sell'):
                if c in out.columns:
                    out[c] = pd.to_numeric(out[c], errors='coerce').fillna(0).astype(int)
            return out
        except Exception as e:
            self.logger.warning(f"[LSTM] Failed ensuring labels schema v2 targets: {e}")
            return data

    # Wrapper pubblico per compatibilità con orchestrator esterno
    def decide_and_train_if_needed(self, force: bool = False) -> Tuple[bool, Dict[str, any]]:
        """Wrapper pubblico che carica i dati correnti dal data manager e invoca la logica decisionale.
        Rende disponibile il metodo chiamato da run_unified_orchestrator mantenendo incapsulata la logica privata.
        """
        try:
            data = self._load_training_data()
            if data is None or data.empty:
                return False, {'error': 'no_data'}
            return self._decide_and_train_if_needed(data, force=force)
        except Exception as e:
            self.logger.error(f"Errore decide_and_train_if_needed: {e}")
            return False, {'error': str(e)}

    # ---------------- Incremental Training ----------------
    def _attempt_incremental_retrain(self, data_clean: pd.DataFrame, feature_columns, label_col: str) -> Tuple[bool, Dict]:
        """Prova un retraining incrementale se sufficiente nuovo dato.

        Strategia:
        - Confronta indice ultima riga usata nel registry vs len attuale
        - Se ratio nuovo >= min_new_ratio e nuove sequenze >= min_new_sequences
        - Prepara SOLO le ultime N sequenze e usa poche epoche con LR ridotto
        - Valuta su piccolo holdout e se migliora o non peggiora oltre soglia accetta
        """
        try:
            min_new_ratio = float(self.incremental_cfg.get('min_new_ratio', 0.05))
            min_new_sequences = int(self.incremental_cfg.get('min_new_sequences', 25))
            lr_reduction_factor = float(self.incremental_cfg.get('lr_reduction_factor', 0.5))
            max_epochs_inc = int(self.incremental_cfg.get('max_epochs_incremental', 30))

            latest_meta = self.model_registry.latest('lstm')
            if not latest_meta:
                return False, {'reason': 'no_previous_meta'}

            prev_size = latest_meta.data_size
            current_size = len(data_clean)
            new_size = current_size - prev_size
            if new_size <= 0:
                return False, {'reason': 'no_new_data'}
            ratio_new = new_size / prev_size if prev_size > 0 else 1.0
            if ratio_new < min_new_ratio:
                return False, {'reason': 'ratio_below_threshold', 'ratio_new': ratio_new}

            # Prepara sequenze complete per definire finestra nuova
            X_all, y_all = self.lstm_model.prepare_sequences(data_clean, feature_columns, label_col)
            if len(X_all) == 0:
                return False, {'reason': 'sequence_build_failed'}

            # Determina quante sequenze sono nuove: approssima usando new_size
            approx_new_sequences = max(0, min(len(X_all), new_size))
            if approx_new_sequences < min_new_sequences:
                return False, {'reason': 'not_enough_new_sequences', 'approx_new_sequences': approx_new_sequences}

            # Prende solo coda di sequenze
            tail_sequences = min(len(X_all), max(approx_new_sequences * 2, min_new_sequences * 2))
            X_tail = X_all[-tail_sequences:]
            y_tail = y_all[-tail_sequences:]
            # Split semplice train/val
            split_idx = int(len(X_tail) * 0.8)
            X_train_inc, X_val_inc = X_tail[:split_idx], X_tail[split_idx:]
            y_train_inc, y_val_inc = y_tail[:split_idx], y_tail[split_idx:]

            if len(X_train_inc) < 10 or len(X_val_inc) < 5:
                return False, {'reason': 'insufficient_tail_sequences'}

            # Salva stato ottimizzatore e riduce LR
            try:
                old_lr = float(tf.keras.backend.get_value(self.lstm_model.model.optimizer.lr))
                tf.keras.backend.set_value(self.lstm_model.model.optimizer.lr, old_lr * lr_reduction_factor)
                self.logger.info(f"LR ridotto per incremental retrain: {old_lr} -> {old_lr * lr_reduction_factor}")
            except Exception:
                pass

            # Bilanciamento opzionale
            balance_cfg = getattr(self.config, 'config', {}).get('models', {}).get('lstm_balance', {}) if hasattr(self.config, 'config') else {}
            X_train_bal, y_train_bal, bal_report, _ = balance_lstm_sequences(X_train_inc, y_train_inc, balance_cfg)
            self.logger.info(f"⚖️ Incremental balance: counts={bal_report.class_counts} oversampling={bal_report.applied_oversampling}")

            # Fit con poche epoche
            original_epochs = self.lstm_model.epochs
            self.lstm_model.epochs = max_epochs_inc
            history = self.lstm_model.train(X_train_bal, y_train_bal, X_val_inc, y_val_inc)
            self.lstm_model.epochs = original_epochs
            if not history:
                return False, {'reason': 'incremental_training_failed'}

            # Valuta miglioramento (usa metrica prioritaria)
            metrics_new = self.lstm_model.evaluate(X_val_inc, y_val_inc)
            metric_priority = self.retrain_policy.get('metric_priority', 'directional_accuracy')
            prev_metric = latest_meta.metrics.get(metric_priority) if latest_meta.metrics else None
            improved = prev_metric is None or metrics_new.get(metric_priority, 0) >= prev_metric * (1 - self.retrain_policy.get('performance_decay', 0.1))
            if not improved:
                self.logger.info(f"Incremental retrain scartato: {metric_priority} {metrics_new.get(metric_priority)} < soglia accettazione")
                return False, {'reason': 'no_improvement', 'metric_new': metrics_new.get(metric_priority), 'metric_prev': prev_metric}

            # Aggiorna registry con nuova entry (tag incremental)
            meta = self.model_registry.build_metadata(
                model_type='lstm',
                df=data_clean,
                config={'sequence_length': self.lstm_model.sequence_length, 'layers': self.lstm_model.layers_config},
                feature_cols=feature_columns,
                label_col=label_col,
                metrics=metrics_new,
                notes='incremental_retrain'
            )
            self.model_registry.add(meta)
            return True, {'metrics': metrics_new, 'version': meta.version}
        except Exception as e:
            return False, {'reason': 'exception', 'error': str(e)}
    
    def perform_initial_indexing(self, csv_path: str = None) -> bool:
        """
        Esegue indicizzazione iniziale completa dei dati storici
        Implementa pseudocode dal README per indicizzazione iniziale
        
        Args:
            csv_path: Percorso CSV (opzionale, usa default da config)
            
        Returns:
            True se indicizzazione completata con successo
        """
        try:
            self.logger.info("🔄 AVVIO INDICIZZAZIONE INIZIALE LSTM")
            
            # 1. Caricamento storico
            self.logger.info("📂 Caricamento dati storici...")
            data = self.data_manager.load_csv_data()
            
            if data.empty:
                self.logger.error("Nessun dato storico trovato")
                return False
            
            self.logger.info(f"📊 Caricati {len(data)} record storici")
            
            # 2. Feature engineering se necessario
            if not self._has_required_features(data):
                self.logger.info("⚙️ Calcolo feature mancanti...")
                data = self.feature_engineer.calculate_all_features(data)
            
            # 3. Verifica/training intelligente LSTM
            trained, info = self._decide_and_train_if_needed(data, force=False)
            if not self.lstm_model.is_trained:
                # Se dopo decisione ancora non allenato, forziamo
                self.logger.info("⚠️ Modello non allenato - forzo primo training")
                trained, info = self._decide_and_train_if_needed(data, force=True)
                if not trained:
                    self.logger.error(f"Training LSTM fallito: {info}")
                    return False
            
            # 4. Reindicizzazione LSTM
            self.logger.info("🔢 Reindicizzazione valori LSTM...")
            data_with_lstm = self.lstm_model.reindex_historical_data(data)
            
            # 5. Salvataggio
            self.logger.info("💾 Salvataggio dati indicizzati...")
            success = self.data_manager.save_csv_data(data_with_lstm)
            
            if success:
                # Statistiche finali
                lstm_values_count = data_with_lstm['lstm_value'].notna().sum()
                self.logger.info(f"✅ INDICIZZAZIONE COMPLETATA!")
                self.logger.info(f"📈 Valori LSTM calcolati: {lstm_values_count}/{len(data_with_lstm)}")
                return True
            else:
                self.logger.error("Errore nel salvataggio dati indicizzati")
                return False
                
        except Exception as e:
            self.logger.error(f"Errore nell'indicizzazione iniziale: {e}")
            return False
    
    def process_real_time_update(self, new_gold_price: float, 
                                additional_data: Dict = None) -> Tuple[bool, float]:
        """
        Processa aggiornamento real-time secondo logica README
        
        Args:
            new_gold_price: Nuovo prezzo oro
            additional_data: Dati aggiuntivi (timestamp, volume, etc.)
            
        Returns:
            Tuple (success, lstm_value_calculated)
        """
        try:
            self.logger.info(f"📡 AGGIORNAMENTO REAL-TIME: ${new_gold_price:.2f}")
            
            # 1. Prepara nuovo record
            current_time = datetime.now()
            new_row = {
                'timestamp': current_time,
                'close': new_gold_price,
                'open': new_gold_price,  # Semplificazione
                'high': new_gold_price,
                'low': new_gold_price,
                'volume': additional_data.get('volume', 0) if additional_data else 0
            }
            
            # Aggiungi dati extra se forniti
            if additional_data:
                new_row.update(additional_data)
            
            # 2. Carica dati esistenti
            existing_data = self.data_manager.load_csv_data()
            
            # 3. Calcola feature per nuovo record se necessario
            temp_df = pd.concat([existing_data, pd.DataFrame([new_row])], ignore_index=True)
            temp_df = self.feature_engineer.calculate_all_features(temp_df)
            new_row_with_features = temp_df.iloc[-1].to_dict()
            
            # 4. Update real-time con LSTM
            if self.lstm_model.is_trained:
                updated_data, lstm_value = self.lstm_model.update_real_time(
                    existing_data, new_row_with_features
                )
                
                # 5. Salva dati aggiornati
                save_success = self.data_manager.save_csv_data(updated_data)
                
                if save_success:
                    self.logger.info(f"✅ Update completato - LSTM: {lstm_value:.6f}")
                    return True, lstm_value
                else:
                    self.logger.error("Errore nel salvataggio update real-time")
                    return False, 0.0
            else:
                # Salva senza LSTM se modello non addestrato
                success = self.data_manager.append_new_data(new_row_with_features)
                self.logger.warning("LSTM non addestrato, salvato solo nuovo dato")
                return success, np.nan
                
        except Exception as e:
            self.logger.error(f"Errore nell'update real-time: {e}")
            return False, 0.0
    
    def get_current_lstm_prediction(self) -> Dict:
        """
        Ottiene predizione LSTM corrente basata sugli ultimi dati
        
        Returns:
            Dizionario con predizione corrente
        """
        try:
            # Carica ultimi dati
            data = self.data_manager.load_csv_data()
            
            if len(data) < self.input_window:
                self.logger.warning(f"Dati insufficienti per predizione: {len(data)}")
                return {"error": "Dati insufficienti"}
            
            # Usa finestra corrente per predizione
            current_window = data.tail(self.input_window)
            lstm_value = self.lstm_model.predict_next(current_window)
            
            # Predizioni future
            future_predictions = self.lstm_model.predict_next_reversal_timing(data)
            
            result = {
                "current_lstm_value": float(lstm_value),
                "current_price": float(data['close'].iloc[-1]),
                "prediction_timestamp": datetime.now().isoformat(),
                "window_size": self.input_window,
                "future_predictions": future_predictions
            }
            
            return result
            
        except Exception as e:
            self.logger.error(f"Errore nella predizione corrente: {e}")
            return {"error": str(e)}
    
    def _has_required_features(self, df: pd.DataFrame) -> bool:
        """Verifica presenza feature necessarie per LSTM"""
        required_features = ['close']  # Minimo richiesto
        
        # Feature tecniche base
        technical_features = ['ma_20', 'rsi', 'macd']
        
        # Verifica presenza feature base
        has_basic = all(col in df.columns for col in required_features)
        
        # Verifica almeno alcune feature tecniche
        has_technical = any(col in df.columns for col in technical_features)
        
        return has_basic and has_technical
    
    def run_continuous_monitoring(self, check_interval: int = 60):
        """
        Avvia monitoraggio continuo per aggiornamenti automatici
        
        Args:
            check_interval: Intervallo controllo in secondi
        """
        import time
        
        self.logger.info(f"🔄 Avvio monitoraggio continuo (intervallo: {check_interval}s)")
        
        try:
            while True:
                # Verifica nuovi dati da API
                latest_price = self.data_manager.get_latest_price()
                
                if latest_price is not None:
                    # Controlla se è un nuovo prezzo
                    existing_data = self.data_manager.load_csv_data()
                    
                    if not existing_data.empty:
                        last_price = existing_data['close'].iloc[-1]
                        
                        # Se prezzo diverso, processa update
                        if abs(latest_price - last_price) > 0.01:  # Soglia minima
                            success, lstm_val = self.process_real_time_update(latest_price)
                            
                            if success:
                                self.logger.info(f"📈 Nuovo prezzo processato: ${latest_price:.2f}")
                    
                time.sleep(check_interval)
                
        except KeyboardInterrupt:
            self.logger.info("⏹️ Monitoraggio interrotto dall'utente")
        except Exception as e:
            self.logger.error(f"Errore nel monitoraggio continuo: {e}")

# Funzioni di utilità per uso diretto
def run_initial_indexing():
    """Esegue indicizzazione iniziale standalone"""
    orchestrator = LSTMOrchestrator()
    return orchestrator.perform_initial_indexing()

def process_new_price(price: float):
    """Processa nuovo prezzo standalone"""
    orchestrator = LSTMOrchestrator()
    return orchestrator.process_real_time_update(price)

if __name__ == "__main__":
    # Test orchestrator
    orchestrator = LSTMOrchestrator()
    
    print("🧪 Test LSTM Orchestrator")
    
    # Test indicizzazione
    print("1. Test indicizzazione iniziale...")
    indexing_result = orchestrator.perform_initial_indexing()
    print(f"   Risultato: {'✅ Successo' if indexing_result else '❌ Fallito'}")
    
    # Test predizione corrente
    print("2. Test predizione corrente...")
    current_pred = orchestrator.get_current_lstm_prediction()
    print(f"   LSTM Value: {current_pred.get('current_lstm_value', 'N/A')}")
    
    print("🏁 Test completato")
