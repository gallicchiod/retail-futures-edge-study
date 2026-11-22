"""
LSTM Model per Gold Prediction System
Modello LSTM per predire il timing delle inversioni di prezzo
"""
import os
import json
import traceback
import numpy as np
import pandas as pd
from typing import Tuple, List, Dict, Optional, Union, Any
import logging
from datetime import datetime
from sklearn.preprocessing import MinMaxScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error, average_precision_score, confusion_matrix, classification_report
import tensorflow as tf
from algorithm.lstm import inizializzatori  # noqa: F401 — registra gold>OrtogonaleDeterministico per il LOAD (04/09/2026: il decoratore agisce solo a modulo importato; senza questo import il caricamento del modello fallisce fuori dal percorso di training)
import pytz
# Usa API tf.keras per evitare problemi di risoluzione con namespace tensorflow.keras.*
# Nota: manteniamo alias locali per ridurre diff nelle chiamate successive
K = tf.keras
Sequential = K.Sequential
LSTM = K.layers.LSTM
Dense = K.layers.Dense
Dropout = K.layers.Dropout
EarlyStopping = K.callbacks.EarlyStopping
ReduceLROnPlateau = K.callbacks.ReduceLROnPlateau
ModelCheckpoint = K.callbacks.ModelCheckpoint
import joblib

# Import manifest builder for production-ready tracking
from algorithm.lstm.manifest import LSTMManifestBuilder


def _normalize_output_name(name: str) -> str:
    """Strip tensor suffixes like ':0' and op type suffixes after '/'.

    Used throughout the module to match model.output_names against
    user-provided dict keys in targets and sample weights.
    """
    import re
    return re.split(r'[:/]', str(name))[0].strip()


class LogDrivenModelCheckpoint(tf.keras.callbacks.Callback):
    """Checkpoint che sceglie automaticamente la metrica migliore dai logs.

    Utile quando il monitor Keras può ricadere su val_loss anche se AUPRC esiste.
    Priorità tipica per task sbilanciati:
      1) val_pivot_within_N_aucpr
      2) val_pivot_within_N_auc_roc
      3) val_loss
    """

    def __init__(
        self,
        filepath: str,
        candidates: Optional[List[str]] = None,
        verbose: int = 1,
        save_weights_only: bool = False,
        min_delta: float = 0.0,
        *,
        scaler: object = None,
        feature_columns: Optional[List[str]] = None,
        sequence_length: Optional[int] = None,
        sync_standard_artifacts: bool = True,
    ):
        super().__init__()
        self.filepath = filepath
        self.candidates = candidates or [
            'val_pivot_within_N_aucpr',
            'val_pivot_within_N_auc_roc',
            'val_loss',
        ]
        self.verbose = int(verbose)
        self.save_weights_only = bool(save_weights_only)
        self.min_delta = float(min_delta)
        self._best_value: Optional[float] = None
        self._best_key: Optional[str] = None

        # Optional sidecar artifacts for robust recovery after interrupts.
        self.scaler = scaler
        self.feature_columns = feature_columns
        self.sequence_length = sequence_length
        self.sync_standard_artifacts = bool(sync_standard_artifacts)

    @staticmethod
    def _atomic_joblib_dump(obj: object, out_path: str) -> None:
        """Best-effort atomic dump to avoid partial files on interruption."""
        import tempfile
        import os

        out_dir = os.path.dirname(out_path) or '.'
        os.makedirs(out_dir, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(prefix='.tmp_', suffix='.pkl', dir=out_dir)
        os.close(fd)
        try:
            joblib.dump(obj, tmp_path)
            os.replace(tmp_path, out_path)
        finally:
            try:
                if os.path.exists(tmp_path):
                    os.unlink(tmp_path)
            except Exception:
                pass

    def _write_sidecars(self, *, chosen_key: str, chosen_val: float) -> None:
        """Persist scaler+metadata alongside the checkpoint, and optionally sync standard paths."""
        try:
            from pathlib import Path
            import shutil

            ckpt_path = Path(self.filepath)
            ckpt_dir = ckpt_path.parent
            stem = ckpt_path.stem

            scaler = self.scaler
            feature_columns = list(self.feature_columns) if isinstance(self.feature_columns, list) else None
            sequence_length = int(self.sequence_length) if self.sequence_length is not None else None

            if scaler is None or not feature_columns or sequence_length is None:
                return

            ckpt_scaler = ckpt_dir / f"{stem}_scaler.pkl"
            ckpt_meta = ckpt_dir / f"{stem}_metadata.pkl"
            self._atomic_joblib_dump(scaler, str(ckpt_scaler))

            meta = {
                'scaler': scaler,
                'feature_columns': feature_columns,
                'sequence_length': sequence_length,
                'saved_via': 'LogDrivenModelCheckpoint',
                'saved_timestamp': datetime.utcnow().isoformat(),
                'checkpoint_path': str(ckpt_path),
                'monitor_metric': str(chosen_key),
                'monitor_value': float(chosen_val),
            }
            self._atomic_joblib_dump(meta, str(ckpt_meta))

            if not self.sync_standard_artifacts:
                return

            # Sync to standard loader paths so the rest of the pipeline can proceed
            # even if training gets interrupted mid-run.
            std_dir = Path('models/lstm')
            std_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(str(ckpt_path), str(std_dir / 'lstm_model.keras'))
            self._atomic_joblib_dump(scaler, str(std_dir / 'lstm_model_scaler.pkl'))
            self._atomic_joblib_dump(meta, str(std_dir / 'lstm_model_metadata.pkl'))
        except Exception:
            # Never crash training due to checkpoint sidecar persistence issues.
            return

    @staticmethod
    def _mode_for_key(key: str) -> str:
        if key is None:
            return 'min'
        k = str(key).lower()
        if 'loss' in k:
            return 'min'
        # auc / aucpr / accuracy / precision / recall → maximize
        return 'max'

    def on_epoch_end(self, epoch, logs=None):
        logs = logs or {}
        chosen_key = None
        chosen_val = None
        for k in self.candidates:
            if k in logs and logs[k] is not None:
                chosen_key = k
                chosen_val = logs[k]
                break

        if chosen_key is None:
            return

        try:
            chosen_val_f = float(chosen_val)
        except Exception:
            return

        mode = self._mode_for_key(chosen_key)
        improved = False
        prev = self._best_value

        if prev is None or self._best_key != chosen_key:
            improved = True
        else:
            if mode == 'max':
                improved = chosen_val_f > (prev + self.min_delta)
            else:
                improved = chosen_val_f < (prev - self.min_delta)

        if improved:
            self._best_key = chosen_key
            self._best_value = chosen_val_f
            try:
                os.makedirs(os.path.dirname(self.filepath), exist_ok=True)
            except Exception:
                pass
            if self.save_weights_only:
                self.model.save_weights(self.filepath)
            else:
                self.model.save(self.filepath)

            # Persist scaler/metadata sidecars + sync standard artifacts for robustness.
            self._write_sidecars(chosen_key=chosen_key, chosen_val=chosen_val_f)
            if self.verbose:
                if prev is None or self._best_key != chosen_key:
                    prev_str = 'None'
                else:
                    prev_str = f"{prev:.5f}"
                print(
                    f"Epoch {epoch + 1}: {chosen_key} improved from {prev_str} to {chosen_val_f:.5f}, "
                    f"saving model to {self.filepath}"
                )


def sanitize_dataframe_for_lstm_inference(df: pd.DataFrame, logger=None) -> pd.DataFrame:
    """
    🔧 Patch: Sanitizza DataFrame rimuovendo colonne problematiche per inferenza LSTM
    
    Rimuove automaticamente:
    - Colonne datetime64 (causano "Invalid dtype: datetime64[ns]")
    - Colonne object/string (non numeriche, eccetto quelle mappabili)
    - Colonne con solo NaN
    
    Args:
        df: DataFrame da sanitizzare
        logger: Logger opzionale per warnings
        
    Returns:
        DataFrame sanitizzato (solo colonne numeriche valide)
    """
    if df is None or df.empty:
        return df
    
    work = df.copy()
    dropped = []
    
    # 1. Rimuovi colonne datetime
    datetime_cols = [c for c in work.columns if pd.api.types.is_datetime64_any_dtype(work[c])]
    if datetime_cols:
        work = work.drop(columns=datetime_cols)
        dropped.extend(datetime_cols)
    
    # 2. Seleziona solo colonne numeriche (int, float, bool)
    numeric_cols = work.select_dtypes(include=[np.number]).columns.tolist()
    non_numeric = [c for c in work.columns if c not in numeric_cols]
    
    if non_numeric:
        work = work[numeric_cols]
        dropped.extend(non_numeric)
    
    # 3. Rimuovi colonne con solo NaN
    all_nan_cols = [c for c in work.columns if work[c].isna().all()]
    if all_nan_cols:
        work = work.drop(columns=all_nan_cols)
        dropped.extend(all_nan_cols)
    
    if dropped and logger:
        logger.debug(f"[LSTM Sanitize] Rimosse {len(dropped)} colonne: {dropped[:10]}")
    
    return work


class ValidationDiagnosticsCallback(tf.keras.callbacks.Callback):
    """Callback di valutazione avanzata su validation set."""

    def __init__(
        self,
        logger: logging.Logger,
        X_val: np.ndarray,
        y_val: Dict[str, np.ndarray],
        interval: int = 1,
        max_samples: int = 2048,  # 🔧 Ridotto 8192→2048 per prevenire OOM
        seed: int = 42
    ):
        super().__init__()
        self.logger = logger
        self.interval = max(1, int(interval))
        self.seed = seed
        self.X_val = X_val
        self.y_val = y_val
        self._prepare_subset(max_samples)

    def _prepare_subset(self, max_samples: int) -> None:
        try:
            n = len(self.X_val)
            if n == 0:
                self.subset_idx = np.array([], dtype=np.int64)
                return
            rng = np.random.default_rng(self.seed)
            if n > max_samples:
                self.subset_idx = np.sort(rng.choice(n, size=max_samples, replace=False))
            else:
                self.subset_idx = np.arange(n)
            if hasattr(self.X_val, '__getitem__'):
                self.X_subset = self.X_val[self.subset_idx]
            else:
                self.X_subset = np.asarray(self.X_val)[self.subset_idx]
            if isinstance(self.y_val, dict):
                self.y_subset = {k: v[self.subset_idx] for k, v in self.y_val.items()}
            else:
                self.y_subset = self.y_val[self.subset_idx]
        except Exception as err:
            self.logger.debug(f"Validation subset preparation failed: {err}")
            self.subset_idx = np.array([], dtype=np.int64)
            self.X_subset = self.X_val
            self.y_subset = self.y_val

    def on_epoch_end(self, epoch, logs=None):
        try:
            if ((epoch + 1) % self.interval) != 0 or self.subset_idx.size == 0:
                return

            preds = self.model.predict(self.X_subset, verbose=0)

            if isinstance(preds, dict):
                y_piv_pred = preds.get('pivot_within_N')
                y_dir_pred = preds.get('pivot_direction_binary')
            elif isinstance(preds, (list, tuple)) and len(preds) >= 2:
                y_piv_pred, y_dir_pred = preds[0], preds[1]
            else:
                return

            y_piv_pred = np.asarray(y_piv_pred).reshape(-1)
            y_dir_pred = np.asarray(y_dir_pred).reshape(-1)

            if isinstance(self.y_subset, dict):
                # 2026-08-07 — stessa ricostruzione del target usata nel generator:
                # il modulo binario `lstm_orchestrator` non emette `pivot_within_N`,
                # e tier 0 e' per definizione "non-pivot". Senza questa riga la
                # callback sollevava KeyError appena la head e' stata aggiunta.
                if 'pivot_within_N' in self.y_subset:
                    y_piv_true = np.asarray(self.y_subset['pivot_within_N']).reshape(-1)
                elif 'pivot_quality_tier' in self.y_subset:
                    _t = np.asarray(self.y_subset['pivot_quality_tier']).reshape(-1)
                    y_piv_true = (_t > 0).astype(np.float32)
                else:
                    return
                y_dir_true = self.y_subset.get('pivot_direction_binary')
            else:
                return

            if y_dir_true is None:
                return

            # Pivot metrics
            y_piv_true_bin = (y_piv_true > 0.5).astype(int)
            y_piv_pred_bin = (y_piv_pred >= 0.5).astype(int)
            cm_pivot = confusion_matrix(y_piv_true_bin, y_piv_pred_bin)
            report_pivot = classification_report(y_piv_true_bin, y_piv_pred_bin, zero_division=0)
            try:
                pr_auc = float(average_precision_score(y_piv_true, y_piv_pred))
            except Exception:
                pr_auc = float('nan')

            # Direction metrics (binary) - evaluate only on pivot samples
            y_dir_true_bin = (np.asarray(y_dir_true).reshape(-1) > 0.5).astype(int)
            y_dir_pred_bin = (y_dir_pred >= 0.5).astype(int)
            mask_pos = (y_piv_true_bin == 1)
            masked_acc = float((y_dir_pred_bin[mask_pos] == y_dir_true_bin[mask_pos]).mean()) if mask_pos.any() else 0.0

            self.logger.info(
                f"[ValDiag][epoch={epoch+1}] pr_auc={pr_auc:.4f} masked_acc={masked_acc:.4f} subset={self.subset_idx.size}"
            )
            self.logger.info(f"[ValDiag] Pivot confusion matrix:\n{cm_pivot}")
            self.logger.info(f"[ValDiag] Pivot classification report:\n{report_pivot}")
        except Exception as err:
            self.logger.debug(f"Validation diagnostics skipped: {err}")


class PivotValMetricsCallback(tf.keras.callbacks.Callback):
    """Validation-only metrics that are robust to extreme class imbalance.

    - Computes best-threshold F1/precision/recall for `pivot_within_N` on a subset.
    - Computes direction metrics ONLY on true pivot samples (`pivot_within_N==1`).

    This avoids relying on fixed 0.5 thresholds (often yields 0 precision/recall)
    and avoids TF/Keras issues with dict sample_weight on validation.
    """

    def __init__(
        self,
        logger: logging.Logger,
        X_val: np.ndarray,
        y_val: Dict[str, np.ndarray],
        interval: int = 1,
        max_samples: int = 4096,
        seed: int = 42,
        thr_grid: Optional[List[float]] = None,
    ):
        super().__init__()
        self.logger = logger
        self.X_val = X_val
        self.y_val = y_val or {}
        self.interval = max(1, int(interval))
        self.max_samples = int(max_samples)
        self.seed = int(seed)
        self.thr_grid = thr_grid or [float(t) for t in np.linspace(0.05, 0.95, 19)]
        self._subset_idx = None

    def _subset(self):
        if self._subset_idx is not None:
            return
        n = int(len(self.X_val)) if self.X_val is not None else 0
        if n <= 0:
            self._subset_idx = np.array([], dtype=np.int64)
            return
        rng = np.random.default_rng(self.seed)
        if n > self.max_samples:
            self._subset_idx = np.sort(rng.choice(n, size=self.max_samples, replace=False))
        else:
            self._subset_idx = np.arange(n, dtype=np.int64)

    @staticmethod
    def _safe_prf(tp: int, fp: int, fn: int):
        precision = float(tp / (tp + fp)) if (tp + fp) > 0 else 0.0
        recall = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
        f1 = float((2 * precision * recall) / (precision + recall)) if (precision + recall) > 0 else 0.0
        return precision, recall, f1

    def on_epoch_end(self, epoch, logs=None):
        logs = logs or {}
        try:
            if ((epoch + 1) % self.interval) != 0:
                return
            if self.X_val is None or not isinstance(self.y_val, dict):
                return
            if 'pivot_within_N' not in self.y_val:
                return

            self._subset()
            if self._subset_idx.size == 0:
                return

            Xs = self.X_val[self._subset_idx]
            y_piv_true = np.asarray(self.y_val['pivot_within_N'])[self._subset_idx].reshape(-1)
            y_piv_true_bin = (y_piv_true > 0.5).astype(np.int32)

            preds = self.model.predict(Xs, verbose=0)
            if isinstance(preds, dict):
                y_piv_pred = np.asarray(preds.get('pivot_within_N')).reshape(-1)
                y_dir_pred = preds.get('pivot_direction_binary', None)
            elif isinstance(preds, (list, tuple)) and len(preds) >= 1:
                y_piv_pred = np.asarray(preds[0]).reshape(-1)
                y_dir_pred = preds[1] if len(preds) > 1 else None
            else:
                return

            # Best-threshold pivot metrics
            best = {'thr': 0.5, 'precision': 0.0, 'recall': 0.0, 'f1': -1.0}
            for thr in self.thr_grid:
                y_hat = (y_piv_pred >= thr).astype(np.int32)
                tp = int(((y_hat == 1) & (y_piv_true_bin == 1)).sum())
                fp = int(((y_hat == 1) & (y_piv_true_bin == 0)).sum())
                fn = int(((y_hat == 0) & (y_piv_true_bin == 1)).sum())
                p, r, f1 = self._safe_prf(tp, fp, fn)
                if f1 > best['f1']:
                    best = {'thr': float(thr), 'precision': p, 'recall': r, 'f1': f1}

            logs['val_pivot_within_N_best_thr'] = best['thr']
            logs['val_pivot_within_N_best_f1'] = best['f1']
            logs['val_pivot_within_N_best_precision'] = best['precision']
            logs['val_pivot_within_N_best_recall'] = best['recall']

            # Direction metrics (masked to true pivots)
            if y_dir_pred is not None and 'pivot_direction_binary' in self.y_val:
                y_dir_pred = np.asarray(y_dir_pred).reshape(-1)
                y_dir_true = np.asarray(self.y_val['pivot_direction_binary'])[self._subset_idx].reshape(-1)
                mask = (y_piv_true_bin == 1)
                if mask.any():
                    y_dir_true_bin = (y_dir_true > 0.5).astype(np.int32)
                    y_dir_hat = (y_dir_pred >= 0.5).astype(np.int32)
                    tp = int(((y_dir_hat == 1) & (y_dir_true_bin == 1) & mask).sum())
                    fp = int(((y_dir_hat == 1) & (y_dir_true_bin == 0) & mask).sum())
                    fn = int(((y_dir_hat == 0) & (y_dir_true_bin == 1) & mask).sum())
                    tn = int(((y_dir_hat == 0) & (y_dir_true_bin == 0) & mask).sum())
                    acc = float((tp + tn) / int(mask.sum())) if int(mask.sum()) > 0 else 0.0
                    p, r, f1 = self._safe_prf(tp, fp, fn)
                    logs['val_pivot_direction_binary_masked_acc'] = acc
                    logs['val_pivot_direction_binary_masked_precision'] = p
                    logs['val_pivot_direction_binary_masked_recall'] = r
                    logs['val_pivot_direction_binary_masked_f1'] = f1

            # Emit a concise one-liner to stdout (reliable in nohup/tail)
            try:
                msg = (
                    "[ValMetrics][epoch=%d] piv_best_f1=%.4f thr=%.2f p=%.3f r=%.3f" % (
                        epoch + 1,
                        float(logs.get('val_pivot_within_N_best_f1', 0.0)),
                        float(logs.get('val_pivot_within_N_best_thr', 0.5)),
                        float(logs.get('val_pivot_within_N_best_precision', 0.0)),
                        float(logs.get('val_pivot_within_N_best_recall', 0.0)),
                    )
                )

                if 'val_pivot_direction_binary_masked_acc' in logs:
                    msg += (
                        " | dir@piv acc=%.3f f1=%.3f p=%.3f r=%.3f" % (
                            float(logs.get('val_pivot_direction_binary_masked_acc', 0.0)),
                            float(logs.get('val_pivot_direction_binary_masked_f1', 0.0)),
                            float(logs.get('val_pivot_direction_binary_masked_precision', 0.0)),
                            float(logs.get('val_pivot_direction_binary_masked_recall', 0.0)),
                        )
                    )

                print(msg)
                try:
                    # Keep logger in sync if it's configured
                    self.logger.info(msg)
                except Exception:
                    pass
            except Exception:
                pass
        except Exception as err:
            try:
                self.logger.debug(f"PivotValMetricsCallback skipped: {err}")
            except Exception:
                pass


class DirectionDualBalanceCallback(tf.keras.callbacks.Callback):
    """Monitor direction_dual head output balance during training.
    
    This callback tracks whether the BUY/SELL outputs are collapsing to one side,
    which is a common failure mode for the dual-sigmoid direction head.
    """

    def __init__(
        self,
        logger: logging.Logger,
        X_val: np.ndarray,
        y_val: Dict[str, np.ndarray],
        interval: int = 1,
        max_samples: int = 2048,
        seed: int = 42,
        collapse_threshold: float = 0.05,
    ):
        super().__init__()
        self.logger = logger
        self.X_val = X_val
        self.y_val = y_val or {}
        self.interval = max(1, int(interval))
        self.max_samples = int(max_samples)
        self.seed = int(seed)
        self.collapse_threshold = float(collapse_threshold)
        self._subset_idx = None

    def _subset(self):
        if self._subset_idx is not None:
            return
        n = int(len(self.X_val)) if self.X_val is not None else 0
        if n <= 0:
            self._subset_idx = np.array([], dtype=np.int64)
            return
        rng = np.random.default_rng(self.seed)
        if n > self.max_samples:
            self._subset_idx = np.sort(rng.choice(n, size=self.max_samples, replace=False))
        else:
            self._subset_idx = np.arange(n, dtype=np.int64)

    def on_epoch_end(self, epoch, logs=None):
        logs = logs or {}
        try:
            if ((epoch + 1) % self.interval) != 0:
                return
            if self.X_val is None:
                return

            self._subset()
            if self._subset_idx.size == 0:
                return

            Xs = self.X_val[self._subset_idx]
            preds = self.model.predict(Xs, verbose=0)

            # Find direction_dual output
            output_names = getattr(self.model, 'output_names', []) or []
            dir_idx = None
            for i, name in enumerate(output_names):
                if name == 'direction_dual':
                    dir_idx = i
                    break

            if dir_idx is None:
                return

            if isinstance(preds, (list, tuple)):
                dir_preds = np.asarray(preds[dir_idx])
            elif isinstance(preds, dict):
                dir_preds = np.asarray(preds.get('direction_dual'))
            else:
                return

            if dir_preds is None or dir_preds.ndim != 2 or dir_preds.shape[1] != 2:
                return

            buy_probs = dir_preds[:, 0]
            sell_probs = dir_preds[:, 1]

            # Compute balance metrics
            buy_gt_sell = (buy_probs > sell_probs).astype(float)
            buy_frac = float(buy_gt_sell.mean())
            sell_frac = 1.0 - buy_frac

            logs['val_direction_dual_buy_frac'] = buy_frac
            logs['val_direction_dual_sell_frac'] = sell_frac
            logs['val_direction_dual_buy_mean'] = float(buy_probs.mean())
            logs['val_direction_dual_sell_mean'] = float(sell_probs.mean())

            # Check for collapse
            collapsed = buy_frac < self.collapse_threshold or sell_frac < self.collapse_threshold
            if collapsed:
                collapse_side = "SELL" if buy_frac < self.collapse_threshold else "BUY"
                self.logger.warning(
                    f"[DirectionBalance][epoch={epoch+1}] ⚠️ COLLAPSE DETECTED: "
                    f"buy_frac={buy_frac:.4f}, sell_frac={sell_frac:.4f} -> collapsed to {collapse_side}"
                )

            msg = (
                f"[DirectionBalance][epoch={epoch+1}] "
                f"buy_frac={buy_frac:.4f} sell_frac={sell_frac:.4f} "
                f"buy_mean={float(buy_probs.mean()):.4f} sell_mean={float(sell_probs.mean()):.4f}"
            )
            print(msg)
            self.logger.info(msg)

        except Exception as err:
            try:
                self.logger.debug(f"DirectionDualBalanceCallback skipped: {err}")
            except Exception:
                pass


class LSTMGoldPredictor:
    """
    Modello LSTM per predire il momento della prossima inversione di prezzo dell'oro
    """
    
    def __init__(self, config_manager=None, verbose=False):
        """
        Inizializza il modello LSTM
        
        Args:
            config_manager: Istanza del ConfigManager
            verbose: Se True, abilita logging dettagliato (ignorato, mantenuto per compatibilità)
        """
        self.config = config_manager
        self.logger = logging.getLogger(__name__)
        self._config_fingerprint = None  # Cache fingerprint config
        
        # Parametri da config o default
        if self.config:
            try:
                if hasattr(self.config, 'get_model_config'):
                    lstm_config = self.config.get_model_config("lstm") or {}
                elif isinstance(self.config, dict):
                    lstm_config = (self.config.get('models', {}) or {}).get('lstm', {}) or {}
                else:
                    lstm_config = {}
            except Exception:
                lstm_config = {}
            self.sequence_length = lstm_config.get("sequence_length", 60)
            self.batch_size = lstm_config.get("batch_size", 32)
            self.epochs = lstm_config.get("epochs", 100)
            self.validation_split = lstm_config.get("validation_split", 0.2)
            # Supporto nuovo schema layers (lista di dict) oppure fallback units/dropout legacy
            layers_cfg = lstm_config.get("layers")
            self.layers_config: List[Dict] = []
            if isinstance(layers_cfg, list) and layers_cfg:
                for layer in layers_cfg:
                    try:
                        units = int(layer.get("units", 0))
                        if units <= 0:
                            continue
                        dropout = float(layer.get("dropout", lstm_config.get("dropout", 0.2)))
                        self.layers_config.append({"units": units, "dropout": dropout})
                    except Exception:
                        continue
            # Fallback: usa units legacy se layers_config vuoto
            if not self.layers_config:
                self.logger.warning("layers_config is empty; using production default [96u, dropout=0.2]")
                self.layers_config = [{"units": 96, "dropout": 0.2}]
            self.dropout = lstm_config.get("dropout", 0.2)
            # Early stopping config
            self.early_cfg = lstm_config.get("early_stopping", {})
            self.checkpoint_cfg = lstm_config.get("checkpoint", {})
            self.incremental_cfg = lstm_config.get("incremental", {})
            # Class weights config
            self.class_weights_cfg = lstm_config.get("class_weights", {})
            # Evaluation config
            self.evaluation_cfg = lstm_config.get("evaluation", {})
            self.logger.info(f"LSTM config normalizzata: sequence_length={self.sequence_length}, layers={self.layers_config}, epochs={self.epochs}")
        else:
            # Default values
            self.sequence_length = 60
            self.batch_size = 32
            self.epochs = 100
            self.validation_split = 0.2
            self.layers_config = [
                {"units": 50, "dropout": 0.2},
                {"units": 50, "dropout": 0.2}
            ]
            self.dropout = 0.2
            self.early_cfg = {"monitor": "val_loss", "patience": 20, "min_delta": 1e-4}
            self.checkpoint_cfg = {"enabled": False}
            self.incremental_cfg = {}
            self.class_weights_cfg = {}
            self.evaluation_cfg = {}
        
        self.model = None
        self.scaler = None
        self.feature_columns = None
        self.is_trained = False

    def prepare_sequences(self, df: pd.DataFrame, 
                         feature_cols: List[str],
                         target_col: Union[str, List[str]] = "future_direction",
                         auto_fit_scaler: bool = True,
                         train_split_ratio: float = 0.8) -> Tuple[np.ndarray, np.ndarray]:
        """
        Prepara sequenze per training LSTM con gestione intelligente del scaler
        
        Args:
            df: DataFrame con feature e target (DEVE essere ordinato cronologicamente)
            feature_cols: Lista colonne feature
            target_col: Colonna target (str) o lista colonne per multitask
            auto_fit_scaler: Se True, fitta automaticamente il scaler sui dati di training
            train_split_ratio: Percentuale dati per training (default 0.8 = 80% train, 20% val)
            
        Returns:
            Tuple (X_sequences, y_sequences)
        """
        try:
            # 🔧 PATCH: Sanitizza DataFrame rimuovendo colonne datetime PRIMA di procedere
            df_clean_input = sanitize_dataframe_for_lstm_inference(df, self.logger)
            
            # Verifica colonne dopo sanitizzazione - usa solo quelle disponibili
            missing_cols = [col for col in feature_cols if col not in df_clean_input.columns]
            if missing_cols:
                # DEBUG: Log solo a livello debug, non warning (evita confusione)
                self.logger.debug(f"Alcune features non disponibili (OK, verranno escluse): {len(missing_cols)} colonne")
                # Usa solo le colonne disponibili
                feature_cols = [col for col in feature_cols if col in df_clean_input.columns]

                if not feature_cols:
                    self.logger.error("❌ Nessuna feature valida dopo sanitizzazione")
                    return np.array([]), np.array([])
                else:
                    self.logger.info(f"✅ {len(feature_cols)} features valide selezionate")

            # B (2026-06-11): explicit feature whitelist. The validated frozen models
            # trained on a curated 34-feature scale-free set; a retrain without this
            # filter picked 86 features incl. raw-scale ones (atr, bb_lower, ...) —
            # a silent recipe drift. When models.lstm.feature_whitelist is set in the
            # config, training uses EXACTLY whitelist ∩ available. Empty/missing = off.
            try:
                _wl = None
                if self.config is not None:
                    if hasattr(self.config, 'get'):
                        _wl = self.config.get('models.lstm.feature_whitelist', None)
                    if _wl is None and hasattr(self.config, 'config'):
                        _wl = (((getattr(self.config, 'config', {}) or {}).get('models') or {}).get('lstm') or {}).get('feature_whitelist')
                    if _wl is None and isinstance(self.config, dict):
                        _wl = ((self.config.get('models') or {}).get('lstm') or {}).get('feature_whitelist')
                if _wl:
                    _wl = [str(x) for x in _wl]
                    _before = len(feature_cols)
                    feature_cols = [c for c in feature_cols if c in _wl]
                    _missing_wl = [c for c in _wl if c not in feature_cols]
                    self.logger.info(
                        f"🔒 Feature whitelist attiva: {_before} → {len(feature_cols)} feature"
                        + (f" (assenti dal frame: {len(_missing_wl)})" if _missing_wl else "")
                    )
                    if not feature_cols:
                        self.logger.error("❌ Whitelist non interseca le colonne disponibili")
                        return np.array([]), np.array([])
            except Exception as _we:
                self.logger.warning(f"⚠️ feature_whitelist non applicabile: {_we}")
            
            multitask = isinstance(target_col, (list, tuple))
            if multitask:
                missing_targets = [t for t in target_col if t not in df_clean_input.columns]
                if missing_targets:
                    self.logger.error(f"Target columns mancanti: {missing_targets}")
                    return np.array([]), np.array([])
            else:
                if target_col not in df_clean_input.columns:
                    self.logger.error(f"Target column {target_col} non trovata")
                    return np.array([]), np.array([])
            
            # Rimuovi righe con NaN
            target_cols_list = list(target_col) if multitask else [target_col]
            _before = len(df_clean_input)
            df_clean = df_clean_input[feature_cols + target_cols_list].dropna()
            # Questo dropna era SILENZIOSO (2026-07-28). Toglie righe dal mezzo della
            # serie, e la segmentazione più sotto spezza solo sui gap > 2h: un buco di
            # pochi minuti non viene visto e le finestre da 60 barre si saldano
            # scavalcandolo. Oltre al warmup atteso degli indicatori (~200 righe) ogni
            # perdita va dichiarata, perché è supervisione su sequenze che non esistono.
            _dropped = _before - len(df_clean)
            if _dropped:
                _nan_by_col = df_clean_input[feature_cols + target_cols_list].isna().sum()
                _worst = _nan_by_col[_nan_by_col > 0].sort_values(ascending=False).head(5)
                self.logger.warning(
                    "🕳️  dropna ha rimosso %d righe su %d (%.3f%%) prima di costruire le "
                    "sequenze — le finestre da %d barre possono saldarsi sui buchi. "
                    "Colonne responsabili: %s",
                    _dropped, _before, 100.0 * _dropped / max(_before, 1),
                    self.sequence_length, dict(_worst))
            
            if len(df_clean) < self.sequence_length:
                self.logger.error(f"Dati insufficienti: {len(df_clean)} < {self.sequence_length}")
                return np.array([]), np.array([])
            
            # GESTIONE INTELLIGENTE DEL SCALER - Soluzione architettonica pulita
            if self.scaler is None and auto_fit_scaler:
                # Fit scaler SOLO sui dati di training per prevenire data leakage
                train_end_idx = int(len(df_clean) * train_split_ratio)
                train_features = df_clean[feature_cols].iloc[:train_end_idx]
                
                # Pulisci i dati di training 
                train_clean = train_features.replace([np.inf, -np.inf], np.nan).dropna()
                
                if len(train_clean) < self.sequence_length:
                    self.logger.warning(f"Dati training limitati per scaler: {len(train_clean)} campioni")
                
                # Fit scaler
                from sklearn.preprocessing import MinMaxScaler
                self.scaler = MinMaxScaler()
                self.scaler.fit(train_clean)
                self.feature_columns = feature_cols
                
                self.logger.info(f"✅ Scaler auto-fitted su training data: {len(train_clean)}/{len(df_clean)} campioni (ratio: {len(train_clean)/len(df_clean):.3f})")
                self.logger.info(f"✅ SCALER SAVED: fitted={self.scaler is not None}, features={len(self.feature_columns)} = {self.feature_columns[:5]}...")
                
                # Force immediate scaler persistence check
                try:
                    test_transform = self.scaler.transform(train_clean[:1])
                    self.logger.info(f"✅ Scaler validation: transform test passed, output shape={test_transform.shape}")
                except Exception as e:
                    self.logger.error(f"❌ Scaler validation failed: {e}")
                    raise ValueError(f"Scaler non valido dopo fit: {e}")
                
            elif self.scaler is None:
                # 🔧 FIX: Auto-fit scaler come fallback per evitare blocchi
                self.logger.warning("⚠️ Scaler mancante - auto-fitting su dati completi come fallback")
                self.scaler = MinMaxScaler()
                clean_data = df_clean[feature_cols].replace([np.inf, -np.inf], np.nan).dropna()
                if len(clean_data) > 0:
                    self.scaler.fit(clean_data)
                    self.feature_columns = feature_cols
                    self.logger.info(f"🔧 Scaler auto-fitted come fallback: {len(clean_data)} samples")
                else:
                    raise RuntimeError("Impossibile auto-fit scaler: dati insufficienti dopo pulizia")
            
            feature_data = self.scaler.transform(df_clean[feature_cols])
            
            if multitask:
                target_data = df_clean[target_cols_list].values  # shape (n, k)
            else:
                target_data = df_clean[target_cols_list[0]].values
            
            # 🚀 TEMPORAL FILTERING: gestione weekend e gap
            # XAU/USD mercato aperto: Lun 00:00 - Ven 22:00 UTC
            df_indexed = df_clean.copy()
            
            # Se ha colonna timestamp, usala come index temporaneo per filtering
            has_timestamp = 'timestamp' in df_indexed.columns
            if has_timestamp and not isinstance(df_indexed.index, pd.DatetimeIndex):
                df_indexed = df_indexed.set_index('timestamp')
                if not isinstance(df_indexed.index, pd.DatetimeIndex):
                    df_indexed.index = pd.to_datetime(df_indexed.index)
            
            # Se index è DatetimeIndex, applica filtri temporali
            if isinstance(df_indexed.index, pd.DatetimeIndex):
                # 1. Filtra i giorni non di mercato. Asset-driven via
                # live.market_hours.trading_days (0=Mon..6=Sun). Gold = [0..4] (Mon-Fri),
                # identico al vecchio dayofweek<5; un asset 24/7 (BTC) usa [0..6] = nessun filtro.
                _td = None
                _cfg = getattr(self, 'config', None)
                if _cfg is not None:
                    if hasattr(_cfg, 'get'):
                        _mh = _cfg.get('live.market_hours', None) or _cfg.get('live', {})
                        _td = (_mh or {}).get('trading_days') if isinstance(_mh, dict) else None
                    if _td is None and hasattr(_cfg, 'config'):
                        _td = (((getattr(_cfg, 'config', {}) or {}).get('live') or {}).get('market_hours') or {}).get('trading_days')
                    if _td is None and isinstance(_cfg, dict):
                        _td = ((_cfg.get('live') or {}).get('market_hours') or {}).get('trading_days')
                if not _td:
                    _td = [0, 1, 2, 3, 4]  # gold default (Mon-Fri) — preserves legacy behaviour
                original_len = len(df_indexed)
                df_indexed = df_indexed[df_indexed.index.dayofweek.isin(_td)]
                weekend_filtered = original_len - len(df_indexed)
                
                # 2. Segmenta gap > 2h (weekend reopen, festività)
                gap_threshold_seconds = 2 * 3600  # 2 ore
                time_diffs = df_indexed.index.to_series().diff().dt.total_seconds()
                df_indexed['_gap_marker'] = time_diffs.gt(gap_threshold_seconds).astype(int)
                df_indexed['_segment_id'] = df_indexed['_gap_marker'].cumsum()
                
                segment_ids = df_indexed['_segment_id'].values
                gap_count = int(df_indexed['_gap_marker'].sum())
                
                self.logger.debug(f"🕒 Temporal filter: removed {weekend_filtered} weekend bars, detected {gap_count} gaps")
                
                # Pulisci colonne helper e reset index
                df_indexed = df_indexed.drop(columns=['_gap_marker', '_segment_id'])
                if has_timestamp:
                    df_indexed = df_indexed.reset_index()  # timestamp ritorna colonna
            else:
                # Se non è DatetimeIndex, crea segmento unico
                segment_ids = np.zeros(len(df_indexed), dtype=int)
                gap_count = 0
            
            # Ricalcola feature_data e target_data dopo filtering
            # IMPORTANTE: df_indexed può avere meno righe ora (weekend filtrati)
            feature_data = self.scaler.transform(df_indexed[feature_cols])
            if multitask:
                target_data = df_indexed[target_cols_list].values
            else:
                target_data = df_indexed[target_cols_list[0]].values
            
            # 3. Crea sequenze SOLO all'interno dello stesso segmento
            # 🔧 OTTIMIZZAZIONE CRITICA: Pre-alloca array invece di liste Python
            # Con 175K+ righe, append() causa memory fragmentation e crash VS Code
            
            n_potential = len(feature_data) - self.sequence_length
            
            # Pre-alloca array con dimensioni massime
            n_features = feature_data.shape[1]
            X_preallocated = np.empty((n_potential, self.sequence_length, n_features), dtype=np.float32)
            
            if multitask:
                n_targets = target_data.shape[1]
                y_preallocated = np.empty((n_potential, n_targets), dtype=np.float32)
            else:
                y_preallocated = np.empty((n_potential,), dtype=np.float32)
            
            # Riempi array pre-allocato
            valid_count = 0
            for i in range(self.sequence_length, len(feature_data)):
                # Verifica: window [i-seq_len, i) tutto nello stesso segmento
                window_segments = segment_ids[i-self.sequence_length:i]
                if len(np.unique(window_segments)) == 1:  # Stesso segmento
                    X_preallocated[valid_count] = feature_data[i-self.sequence_length:i]
                    y_preallocated[valid_count] = target_data[i]
                    valid_count += 1
            
            # Tronca agli elementi validi
            X_sequences = X_preallocated[:valid_count]
            y_sequences = y_preallocated[:valid_count]
            
            if gap_count > 0:
                self.logger.debug(f"📊 Sequences: {len(X_sequences)} kept (filtered {len(feature_data)-self.sequence_length-len(X_sequences)} crossing gaps)")
            
            self.logger.info(f"✅ Memory-efficient sequence creation: {valid_count}/{n_potential} valid sequences")
            
            # 🔧 FIX: Assegna sempre feature_columns per sicurezza
            self.feature_columns = feature_cols
            
            # Validazione finale scaler e features
            if self.scaler is None:
                self.logger.error("❌ CRITICO: scaler ancora None dopo prepare_sequences!")
            if not self.feature_columns:
                self.logger.error("❌ CRITICO: feature_columns ancora vuoto dopo prepare_sequences!")
            
            self.logger.info(f"Preparate {len(X_sequences)} sequenze di lunghezza {self.sequence_length}")
            self.logger.info(f"✅ PREPARE_SEQUENCES: scaler={self.scaler is not None}, features={len(self.feature_columns)}")
            return X_sequences, y_sequences
            
        except Exception as e:
            self.logger.error(f"Errore nella preparazione sequenze: {e}")
            return np.array([]), np.array([])
    
    def fit_scaler_on_training_data(self, df: pd.DataFrame, feature_cols: List[str], train_split_ratio: float = 0.8) -> None:
        """
        Fit scaler only on training portion of chronologically sorted data to prevent data leakage.
        
        Args:
            df: Chronologically sorted DataFrame
            feature_cols: Feature columns to fit scaler on
            train_split_ratio: Split ratio for training data (0.8 = 80% train)
        """
        try:
            # Calculate training split point
            train_end_idx = int(len(df) * train_split_ratio)
            
            # Get training portion only
            train_data = df[feature_cols].iloc[:train_end_idx]
            
            # Clean training data
            train_clean = train_data.replace([np.inf, -np.inf], np.nan).dropna()
            
            if len(train_clean) < self.sequence_length:
                self.logger.warning(f"Limited training data for scaler: {len(train_clean)} samples")
            
            # Fit scaler only on training data
            self.scaler = MinMaxScaler()
            self.scaler.fit(train_clean)
            self.feature_columns = feature_cols
            
            self.logger.info(f"[LSTM] Scaler fitted on training data only: {len(train_clean)}/{len(df)} samples (ratio: {len(train_clean)/len(df):.3f})")
            
        except Exception as e:
            self.logger.error(f"Error fitting scaler on training data: {e}")
            raise
    
    @staticmethod
    def _ricorrente_deterministico(idx: int):
        """Inizializzatore ricorrente riproducibile per il layer `idx`.

        Sostituisce `keras.initializers.Orthogonal`, non deterministico.

        Args:
            idx: indice del layer, cosi' layer di pari forma non nascono uguali.
        """
        from algorithm.lstm.inizializzatori import OrtogonaleDeterministico
        return OrtogonaleDeterministico(seed=1000 + idx)

    def build_model(self, input_shape: Tuple[int, int], multitask: bool = False) -> None:
        """
        Costruisce l'architettura del modello LSTM
        
        Args:
            input_shape: Forma input (sequence_length, n_features)
        """
        try:
            if not multitask:
                self.model = Sequential(name="lstm_gold_predictor")
                for idx, layer in enumerate(self.layers_config):
                    return_seq = idx < len(self.layers_config) - 1
                    if idx == 0:
                        self.model.add(LSTM(units=layer["units"], return_sequences=return_seq, input_shape=input_shape,
                                            recurrent_initializer=self._ricorrente_deterministico(idx), name=f"lstm_{idx}"))
                    else:
                        self.model.add(LSTM(units=layer["units"], return_sequences=return_seq,
                                            recurrent_initializer=self._ricorrente_deterministico(idx), name=f"lstm_{idx}"))
                    dr = float(layer.get("dropout", self.dropout))
                    if dr > 0:
                        self.model.add(Dropout(dr, name=f"dropout_{idx}"))
                    # Add LayerNormalization after last LSTM layer for better generalization
                    if idx == len(self.layers_config) - 1:
                        self.model.add(tf.keras.layers.LayerNormalization(name="layer_norm"))
                self.model.add(Dense(units=1, activation='tanh', name="output_direction"))
                # Usa metriche esplicite per evitare incompatibilità sample_weight
                self.model.compile(
                    optimizer=tf.keras.optimizers.Adam(),
                    loss='mse',
                    metrics=[tf.keras.metrics.MeanAbsoluteError(name='mae')]
                )
            else:
                # Usa tf.keras API direttamente per evitare problemi di risoluzione import
                inputs = tf.keras.Input(shape=input_shape, name="input_seq")
                x = inputs
                for idx, layer in enumerate(self.layers_config):
                    # ✅ UPGRADE: return_sequences=True sempre per abilitare Attention
                    # L'ultimo layer LSTM restituisce l'intera sequenza (batch, seq, units)
                    return_seq = True  # Era: idx < len(self.layers_config) - 1
                    x = LSTM(units=layer["units"], return_sequences=return_seq,
                             recurrent_initializer=self._ricorrente_deterministico(idx),
                             name=f"lstm_{idx}")(x)
                    dr = float(layer.get("dropout", self.dropout))
                    if dr > 0:
                        x = Dropout(dr, name=f"dropout_{idx}")(x)
                
                # ✅ UPGRADE: Self-Attention dopo LSTM
                # Cattura dipendenze temporali fini e migliora precision su timing pivot
                attention_out = tf.keras.layers.MultiHeadAttention(
                    num_heads=4,
                    key_dim=64,
                    dropout=0.1,
                    name="self_attention"
                )(x, x)  # Self-attention: Query=Key=Value
                
                # Add & Norm (residual connection)
                x = tf.keras.layers.Add(name="attention_residual")([x, attention_out])
                x = tf.keras.layers.LayerNormalization(name="attention_layer_norm")(x)
                
                # Global Average Pooling per aggregare la sequenza
                x = tf.keras.layers.GlobalAveragePooling1D(name="global_pooling")(x)
                
                # ✅ Dense layer intermedio prima degli output (se configurato)
                # Migliora la capacità di astrazione e separazione delle task
                dense_cfg = self.config.get("models.lstm.dense_before_output", {})
                if isinstance(dense_cfg, dict) and dense_cfg.get("units", 0) > 0:
                    x = Dense(
                        units=dense_cfg["units"],
                        activation=dense_cfg.get("activation", "relu"),
                        name="dense_before_output"
                    )(x)
                    dropout_pre_out = dense_cfg.get("dropout", 0.0)
                    if dropout_pre_out > 0:
                        x = Dropout(dropout_pre_out, name="dropout_before_output")(x)

                # Schema V3: pivot_quality_tier (4-class) + pivot_time_bucket (2-class) + direction_dual (2-unit sigmoid)
                quality_out = Dense(units=4, activation='softmax', name='pivot_quality_tier')(x)
                time_out = Dense(units=2, activation='softmax', name='pivot_time_bucket')(x)
                direction_out = Dense(units=2, activation='sigmoid', name='direction_dual')(x)
                # ── 2026-08-07: head `pivot_within_N` REINTRODOTTA ────────────────
                # Mancava, e la sua assenza produceva due difetti misurati:
                #
                # 1. `lstm_pivot_prob` — il numero su cui la policy decide con soglie
                #    assolute (`buy_min_prob`, `sell_min_prob`) — non era una
                #    probabilita' di pivot: era DERIVATA come `1 - P(quality_tier==0)`
                #    (predict_dataframe, ramo schema v3). Da qui la calibrazione
                #    disastrosa misurata il 2026-08-05: skill NEGATIVO in 8 casi su 8
                #    fra i due asset, ECE fino a 0,64 — dichiarava 0,91 dove la
                #    frequenza vera era 0,27. Una quantita' non puo' essere calibrata
                #    su un target che non e' il suo.
                # 2. Lo scorer `pivot_prob` del pre-sweep — l'unico allineato all'head
                #    che la policy consuma — era inoperabile perche'
                #    `val_pivot_within_N_aucpr` non veniva mai emessa. Il codice la
                #    cerca in tre punti (lstm_model:48,69,1421) ma nessuno la creava.
                #
                # Il target esiste gia' nei 3_labels (`pivot_within_N` soft 0..1,
                # piu' `_binary`) ed e' gia' presente in y_train: mancava solo l'uscita.
                # sigmoid a 1 unita' + BCE: il target soft sta in [0,1] ed e' una
                # probabilita' per costruzione (peso esponenziale sulla distanza dal
                # pivot piu' vicino, tau=2, lookahead=35).
                # STATO 2026-08-07: implementata ma DIETRO FLAG, default SPENTO.
                # Motivo: con la quarta uscita `keras.compile_utils.build` solleva
                # KeyError('pivot_within_N'). La causa e' a monte ed e' un difetto
                # PREESISTENTE che ho isolato oggi: in Keras 3 `model.output_names`
                # torna VUOTO, quindi la mappatura fra loss/metrics (dict, per nome) e
                # le uscite non regge appena il numero di teste cambia. Con tre teste
                # il disallineamento era invisibile perche' il conteggio coincideva.
                # Va risolto prima di accendere la testa, non aggirato.
                #   accendere con  models.lstm_multitask.pivot_head = true
                _use_pivot_head = False
                try:
                    _use_pivot_head = bool(
                        (self.config.get_config() if hasattr(self.config, 'get_config') else (self.config or {}))
                        .get('models', {}).get('lstm_multitask', {}).get('pivot_head', False))
                except Exception:
                    _use_pivot_head = False
                _outs = [quality_out, time_out, direction_out]
                if _use_pivot_head:
                    _outs.append(Dense(units=1, activation='sigmoid', name='pivot_within_N')(x))
                self.model = tf.keras.Model(
                    inputs=inputs,
                    outputs=_outs,
                    name='lstm_gold_predictor_multitask_schema_v3_dual_sigmoid',
                )
                self._pivot_head_on = _use_pivot_head

                self._compile_multitask_model()
            
            self.logger.info(f"Modello LSTM costruito: layers={self.layers_config}")
            
        except Exception as e:
            self.logger.error(f"Errore nella costruzione modello: {e}")
    
    def _compile_multitask_model(self) -> None:
        """Compila il modello multitask con optimizer, loss e metriche stabilizzate."""
        try:
            if self.model is None:
                raise RuntimeError("Model not built")

            # Base LSTM config
            lstm_config: Dict[str, Any] = {}
            if self.config:
                try:
                    if hasattr(self.config, 'get_model_config'):
                        lstm_config = self.config.get_model_config("lstm") or {}
                    elif isinstance(self.config, dict):
                        lstm_config = (self.config.get('models', {}) or {}).get('lstm', {}) or {}
                except Exception:
                    lstm_config = {}

            lr = float(lstm_config.get('learning_rate', 1e-3))
            clipn = lstm_config.get('clipnorm', None)
            if clipn is not None:
                try:
                    clipn = float(clipn)
                except Exception:
                    clipn = None
            weight_decay = float(lstm_config.get('weight_decay', 1e-4))

            optimizer = tf.keras.optimizers.AdamW(learning_rate=lr, weight_decay=weight_decay)
            if clipn is not None:
                optimizer.clipnorm = clipn

            # Multitask config (optional)
            mt_cfg: Dict[str, Any] = {}
            try:
                if self.config:
                    if hasattr(self.config, 'get'):
                        mt_cfg = (self.config.get('models', {}) or {}).get('lstm_multitask', {}) or {}
                    elif isinstance(self.config, dict):
                        mt_cfg = (self.config.get('models', {}) or {}).get('lstm_multitask', {}) or {}
            except Exception:
                mt_cfg = {}

            output_names = list(getattr(self.model, 'output_names', []) or [])

            # Always use schema_v3 + direction_dual + DualSigmoidMarginLoss
            direction_loss_mode = str(lstm_config.get('direction_loss', 'margin') or 'margin').lower()
            try:
                from algorithm.lstm.lstm_improvements import DualSigmoidMarginLoss
                direction_margin = float(lstm_config.get('direction_margin', 1.0))
                direction_bce_weight = float(lstm_config.get('direction_bce_weight', 0.1))
                direction_loss_obj = DualSigmoidMarginLoss(
                    margin=direction_margin,
                    bce_weight=direction_bce_weight,
                    name='direction_dual_margin_loss'
                )
                self.logger.info(f"⚖️ Direction head (schema-v3 dual) using Margin Loss: margin={direction_margin}, bce_weight={direction_bce_weight}")
            except Exception as e:
                self.logger.warning(f"DualSigmoidMarginLoss not available ({e}); using BinaryCrossentropy")
                direction_loss_obj = tf.keras.losses.BinaryCrossentropy(name='direction_dual_bce')

            focal_gamma = float(lstm_config.get('focal_gamma', 2.0))
            losses = {
                'pivot_quality_tier': tf.keras.losses.SparseCategoricalCrossentropy(name='pivot_quality_tier_loss'),
                'pivot_time_bucket': tf.keras.losses.SparseCategoricalCrossentropy(name='pivot_time_bucket_loss'),
                'direction_dual': direction_loss_obj,
            }
            if getattr(self, '_pivot_head_on', False):
                losses['pivot_within_N'] = tf.keras.losses.BinaryCrossentropy(name='pivot_within_N_loss')
            loss_weights = {
                'pivot_quality_tier': 0.2,
                'pivot_time_bucket': 0.05,
                'direction_dual': 1.0,
            }
            if getattr(self, '_pivot_head_on', False):
                loss_weights['pivot_within_N'] = 0.2
            try:
                lw = mt_cfg.get('loss_weights')
                if isinstance(lw, dict):
                    dir_w = lw.get('direction_dual', lw.get('direction', loss_weights['direction_dual']))
                    # 2026-08-07 — questo blocco RICOSTRUIVA il dict da zero con tre
                    # sole chiavi, cancellando `pivot_within_N` appena aggiunta sopra:
                    # il compile poi sollevava KeyError. Si aggiorna in luogo, cosi'
                    # una testa nuova non sparisce perche' qualcuno riscrive il dict.
                    loss_weights.update({
                        'pivot_quality_tier': float(lw.get('pivot_quality_tier', loss_weights['pivot_quality_tier'])),
                        'pivot_time_bucket': float(lw.get('pivot_time_bucket', loss_weights['pivot_time_bucket'])),
                        'direction_dual': float(dir_w),
                    })
                    if getattr(self, '_pivot_head_on', False):
                        loss_weights['pivot_within_N'] = float(
                            lw.get('pivot_within_N', loss_weights.get('pivot_within_N', 0.2)))
            except Exception:
                raise

            metrics = {
                'pivot_quality_tier': [tf.keras.metrics.SparseCategoricalAccuracy(name='acc')],
                # 2026-08-07: le metriche che il pre-sweep CERCAVA da sempre senza
                # trovarle — `val_pivot_within_N_aucpr` e `_auc_roc`. Con queste lo
                # scorer `pivot_prob` diventa operativo: e' l'unico allineato alla
                # testa che la policy consuma. PR-AUC prima di ROC perche' i pivot
                # sono rari e la ROC su classi sbilanciate lusinga.
            }
            if getattr(self, '_pivot_head_on', False):
                metrics['pivot_within_N'] = [
                    tf.keras.metrics.AUC(name='aucpr', curve='PR'),
                    tf.keras.metrics.AUC(name='auc_roc', curve='ROC'),
                    tf.keras.metrics.BinaryAccuracy(name='bin_acc'),
                ]
            weighted_metrics = {
                'pivot_quality_tier': [
                    tf.keras.metrics.SparseCategoricalAccuracy(name='w_acc'),
                    tf.keras.metrics.SparseCategoricalAccuracy(name='acc_on_pivot'),
                ],
                'pivot_time_bucket': [
                    tf.keras.metrics.SparseCategoricalAccuracy(name='w_acc'),
                    tf.keras.metrics.SparseCategoricalAccuracy(name='acc_on_pivot'),
                ],
                'direction_dual': [
                    tf.keras.metrics.CategoricalAccuracy(name='w_acc'),
                    tf.keras.metrics.CategoricalAccuracy(name='argmax_acc_on_pivot'),
                ],
                # 2026-08-07 — la nuova head deve comparire ANCHE qui: Keras pretende
                # che `metrics` e `weighted_metrics` coprano lo stesso insieme di
                # output, altrimenti `compile_utils.build` solleva KeyError sul nome
                # mancante. Le AUC pesate misurano la testa come la vede la loss.
            }
            if getattr(self, '_pivot_head_on', False):
                weighted_metrics['pivot_within_N'] = [tf.keras.metrics.AUC(name='w_aucpr', curve='PR')]
            schema_version = 'v3'

            # ── 2026-08-07: si compila per POSIZIONE, non per nome ────────────────
            # Keras 3 non popola `model.output_names`, quindi la mappatura dei dict
            # loss/metrics sulle uscite fallisce con KeyError in
            # `compile_utils.build` appena il numero di teste cambia. Con tre teste
            # il difetto era invisibile (la mappatura finiva per indice e il conteggio
            # coincideva); con quattro esplode.
            # Le liste ordinate come `outputs` non hanno questo problema: sono
            # l'unica forma che non dipende da nomi che Keras non espone piu'.
            _ordine = ['pivot_quality_tier', 'pivot_time_bucket', 'direction_dual']
            if getattr(self, '_pivot_head_on', False):
                _ordine.append('pivot_within_N')
            if len(_ordine) != len(getattr(self.model, 'outputs', []) or []):
                raise RuntimeError(
                    f"ordine delle teste ({_ordine}) incoerente con le uscite del "
                    f"modello ({len(getattr(self.model,'outputs',[]) or [])}). "
                    "Non compilo: assegnerei loss e metriche alla testa sbagliata."
                )
            _losses_l = [losses[k] for k in _ordine]
            _lw_l = [loss_weights[k] for k in _ordine]
            _metrics_l = [metrics.get(k, []) for k in _ordine]
            _wmetrics_l = [weighted_metrics.get(k, []) for k in _ordine]
            output_names = list(_ordine)

            self.model.compile(
                optimizer=optimizer,
                loss=_losses_l,
                loss_weights=_lw_l,
                metrics=_metrics_l,
                weighted_metrics=_wmetrics_l,
            )
            self.loss_weights = loss_weights

            try:
                mets = list(getattr(self.model, 'metrics_names', []) or [])
                self.logger.info(f"[LSTM][Compile] schema=v3 outputs={output_names} metrics={mets} lr={lr} wd={weight_decay} loss_weights={loss_weights}")
            except Exception:
                pass
        except Exception as e:
            self.logger.error(f"Errore nella compilazione multitask: {e}")

    def _log_dataset_distributions(self, y_train: Dict, y_val: Optional[Dict]) -> None:
        """Logga distribuzioni di classe e masking per train/val una sola volta per run."""
        try:
            if not isinstance(y_train, dict):
                return

            # --- V3 schema logging (PR #4: per-head masked stats) ---
            if 'pivot_quality_tier' in y_train:
                tier = np.asarray(y_train['pivot_quality_tier']).reshape(-1)
                tier_valid = int((tier > 0).sum())
                self.logger.info(
                    "[LSTM][Run][V3] pivot_quality_tier: valid=%d/%d (%.2f%%)",
                    tier_valid, tier.size, 100.0 * tier_valid / max(tier.size, 1),
                )
            if 'pivot_time_bucket' in y_train:
                bucket = np.asarray(y_train['pivot_time_bucket']).reshape(-1)
                bucket_valid = int((bucket >= 0).sum())
                self.logger.info(
                    "[LSTM][Run][V3] pivot_time_bucket: valid=%d/%d (%.2f%%)",
                    bucket_valid, bucket.size, 100.0 * bucket_valid / max(bucket.size, 1),
                )
            if 'direction_dual' in y_train:
                arr = np.asarray(y_train['direction_dual'])
                self.logger.info(
                    "[LSTM][Run][V3] %s shape=%s dtype=%s",
                    'direction_dual', arr.shape, arr.dtype,
                )

            if 'pivot_within_N' not in y_train:
                return

            train_pivot = y_train['pivot_within_N'].reshape(-1)
            train_pos = float(np.mean(train_pivot)) if train_pivot.size else float('nan')
            train_count = train_pivot.size
            train_mask = (train_pivot > 0.5).astype(np.float32)
            pos_dir_train = int(train_mask.sum())

            val_pos = None
            val_count = 0
            pos_dir_val = None
            if isinstance(y_val, dict) and 'pivot_within_N' in y_val:
                val_pivot = y_val['pivot_within_N'].reshape(-1)
                val_pos = float(np.mean(val_pivot)) if val_pivot.size else None
                val_count = val_pivot.size
                val_mask = (val_pivot > 0.5).astype(np.float32)
                pos_dir_val = int(val_mask.sum())

            loss_weights = getattr(self, 'loss_weights', {'pivot_within_N': 1.0, 'pivot_direction_binary': 1.0})
            self.logger.info(
                "[LSTM][Run] pivot_within_N pos_rate train=%.4f (%d/%d) val=%s (%s/%d)" % (
                    train_pos,
                    pos_dir_train,
                    train_count,
                    f"{val_pos:.4f}" if val_pos is not None else "n/a",
                    str(pos_dir_val) if pos_dir_val is not None else "n/a",
                    val_count
                )
            )

            self.logger.info(f"[LSTM][Run] loss_weights={loss_weights}")
        except Exception as log_err:
            self.logger.debug(f"Dataset distribution logging failed: {log_err}")
    
    def train_with_generator(self, train_generator, train_steps: int,
                            val_generator=None, val_steps: int = None) -> Dict:
        """
        Addestra il modello LSTM usando generator per evitare materializzazione in RAM.
        
        Args:
            train_generator: Generator che yield (X_batch, y_batch_dict[, sample_weight_dict])
            train_steps: Steps per epoch (n_sequences / batch_size)
            val_generator: Validation generator (opzionale)
            val_steps: Validation steps (opzionale)
            
        Returns:
            Storia del training
        """
        try:
            if train_steps <= 0:
                self.logger.error("train_steps must be > 0")
                return {}
            
            # Verifica freeze
            should_skip, cutoff_ts = self.should_skip_training()
            if should_skip:
                self.logger.info(f"🧊 Training LSTM saltato per freeze (cutoff: {cutoff_ts})")
                return {'skipped': True, 'reason': 'freeze_active', 'cutoff_ts': str(cutoff_ts)}
            
            # Re-imposta seeds
            try:
                from utils.determinism import set_global_seeds
                seed = 42
                try:
                    # Prefer runtime.seed when available (used by elite/smoke runs and sweeps)
                    if self.config is not None:
                        if hasattr(self.config, 'get'):
                            try:
                                seed = int(self.config.get('runtime.seed', seed) or seed)
                            except Exception:
                                pass
                        if hasattr(self.config, 'config'):
                            cfg_dict = getattr(self.config, 'config', {}) or {}
                            seed = int((cfg_dict.get('runtime') or {}).get('seed', seed) or seed)
                        elif isinstance(self.config, dict):
                            seed = int((self.config.get('runtime') or {}).get('seed', seed) or seed)
                except Exception:
                    seed = 42

                set_global_seeds(seed=seed)
                # A1 (2026-06-11): set_global_seeds only covers python/numpy. For
                # bit-reproducible training TF needs its OWN seed and deterministic
                # kernels (oneDNN already disabled via env in gold_train/gold_live).
                try:
                    tf.keras.utils.set_random_seed(seed)  # python+numpy+tf together
                except Exception:
                    try:
                        tf.random.set_seed(seed)
                    except Exception:
                        pass
                try:
                    tf.config.experimental.enable_op_determinism()
                    self._tf_determinism_on = True
                except Exception as _de:
                    # DETERMINISMO (2026-08-17): era un warning che nessuno
                    # leggeva; senza kernel deterministici il training non e'
                    # riproducibile e il resto della catena mente.
                    raise RuntimeError(
                        f"enable_op_determinism non disponibile: {_de} — "
                        f"training rifiutato (determinismo obbligatorio)")
                self.logger.info(
                    f"🔒 Seed globali reimpostati ({seed}) prima del training LSTM "
                    f"(tf_seed=on, op_determinism={'on' if getattr(self,'_tf_determinism_on',False) else 'OFF'})"
                )
            except Exception as _se:
                # DETERMINISMO (2026-08-17): questo `except: pass` inghiottiva
                # l'INTERO blocco dei seed — un import fallito allenava senza
                # seme, in silenzio.
                raise RuntimeError(
                    f"impostazione dei seed fallita: {_se} — training rifiutato")
            
            # Consume one batch up-front (used for model build if needed + signature inference)
            first_item = next(train_generator)
            if isinstance(first_item, tuple) and len(first_item) == 3:
                fb_x, fb_y, fb_sw = first_item
            else:
                fb_x, fb_y = first_item
                fb_sw = None

            # Costruisci modello se non esiste (multitask assumed per generator)
            if self.model is None:
                input_shape = (fb_x.shape[1], fb_x.shape[2])
                self.build_model(input_shape, multitask=True)
                self.logger.info(f"[Generator] Built multitask model with input_shape={input_shape}")

            # Ricompila modello PRIMA di scegliere la metrica di monitor per i callbacks
            # (altrimenti metrics_names può non contenere pivot_within_N_aucpr e si ricade su val_loss)
            try:
                self._compile_multitask_model()
                self.logger.info("♻️ Re-compiled multitask LSTM model (pre-callbacks)")
            except Exception as e:
                self.logger.warning(f"Re-compile failed (pre-callbacks): {e}")
            
            # Callbacks
            # Prefer monitoring pivot PR-AUC on validation (better for imbalance) when available.
            # Fallback to (val_)loss if the metric is not compiled.
            monitor_metric = 'val_loss' if val_generator is not None else 'loss'
            monitor_mode = 'min'
            patience = int(self.early_cfg.get("patience", 6))
            min_delta = float(self.early_cfg.get("min_delta", 1e-4))
            early_stopping_enabled = self.early_cfg.get("enabled", True)
            callbacks = []
            
            # Select monitor metric after compile (so metrics_names are available)
            try:
                output_names = set(getattr(self.model, 'output_names', []) or [])
                compiled_metric_names = set(getattr(self.model, 'metrics_names', []) or [])

                # V3: direction-first monitoring (aligns with trading objective)
                if val_generator is not None and 'direction_dual' in output_names:
                    monitor_metric = 'val_direction_dual_w_acc'
                    monitor_mode = 'max'
            except Exception:
                pass

            # Reduce LR
            lr_schedule_cfg = self.config.get("models.lstm.lr_schedule", {})
            if isinstance(lr_schedule_cfg, dict) and lr_schedule_cfg.get("enabled", True):
                callbacks.append(ReduceLROnPlateau(
                    monitor=monitor_metric,
                    factor=float(lr_schedule_cfg.get("factor", 0.3)),
                    patience=int(lr_schedule_cfg.get("patience", 5)),
                    mode=monitor_mode,
                    min_lr=float(lr_schedule_cfg.get("min_lr", 1e-6)),
                    verbose=1
                ))
            else:
                callbacks.append(ReduceLROnPlateau(
                    monitor=monitor_metric, factor=0.5, patience=3,
                    mode=monitor_mode, min_lr=1e-5, verbose=1
                ))
            
            # Early stopping
            if early_stopping_enabled:
                callbacks.append(EarlyStopping(
                    monitor=monitor_metric, patience=patience,
                    min_delta=min_delta, restore_best_weights=True,
                    mode=monitor_mode, verbose=1
                ))
            
            # Checkpoint
            ckpt_cfg = self.checkpoint_cfg if isinstance(self.checkpoint_cfg, dict) else {}
            if ckpt_cfg.get("enabled", True):
                ckpt_path = ckpt_cfg.get("path", "models/lstm/checkpoints/best.keras")
                if ckpt_path.endswith('.h5'):
                    ckpt_path = ckpt_path[:-3] + '.keras'
                os.makedirs(os.path.dirname(ckpt_path), exist_ok=True)
                callbacks.append(LogDrivenModelCheckpoint(
                    filepath=ckpt_path,
                    candidates=[
                        'val_direction_softmax_w_acc',
                        'val_direction_dual_w_acc',
                        'val_direction_class_w_acc',
                        'val_pivot_quality_tier_w_acc',
                        'val_pivot_time_bucket_w_acc',
                        'val_pivot_within_N_aucpr',
                        'val_pivot_within_N_auc_roc',
                        'val_loss',
                    ],
                    verbose=1,
                    save_weights_only=False,
                    scaler=getattr(self, 'scaler', None),
                    feature_columns=getattr(self, 'feature_columns', None),
                    sequence_length=getattr(self, 'sequence_length', None),
                    sync_standard_artifacts=bool(ckpt_cfg.get('sync_standard_artifacts', True)),
                ))
            
            # TensorBoard — skip silently if not installed (avoids fit() crash)
            try:
                import tensorboard  # noqa: F401 — probe only
                tb_root = ckpt_cfg.get('tensorboard_root', os.path.join('logs', 'tensorboard', 'lstm'))
                tb_dir = os.path.join(tb_root, datetime.utcnow().strftime("%Y%m%d-%H%M%S"))
                os.makedirs(tb_dir, exist_ok=True)
                callbacks.append(tf.keras.callbacks.TensorBoard(
                    log_dir=tb_dir, histogram_freq=0,
                    write_graph=False, profile_batch=0
                ))
            except Exception:
                pass
            
            # ✅ Create tf.data.Dataset from generator with dynamic output signature.
            # IMPORTANT: yield y and sample_weight as tuples aligned to model.output_names.
            # 2026-08-07 — DIFETTO RADICE CORRETTO.
            # In Keras 3 `model.output_names` NON e' piu' popolato: qui tornava sempre
            # vuoto e il codice ricadeva su una lista LEGACY hardcoded
            # (`pivot_within_N, pivot_direction_binary, pivot_timing_offset`) che con
            # lo schema v3 e' semplicemente sbagliata — i suoi output sono
            # `pivot_quality_tier, pivot_time_bucket, direction_dual`. Con tre head il
            # disallineamento passava inosservato perche' il NUMERO coincideva e la
            # mappatura finiva per indice; appena se ne aggiunge una quarta, Keras
            # solleva KeyError in `compile_utils.build`.
            # I nomi veri si ricavano dai layer che producono gli output.
            out_order = list(getattr(self.model, 'output_names', []) or [])
            if not out_order:
                try:
                    outs = list(getattr(self.model, 'outputs', []) or [])
                    for o in outs:
                        nm = None
                        hist = getattr(o, '_keras_history', None)
                        if hist is not None:
                            lay = hist[0] if isinstance(hist, (tuple, list)) else getattr(hist, 'operation', None)
                            nm = getattr(lay, 'name', None)
                        if not nm:
                            nm = str(getattr(o, 'name', '')).split('/')[0].split(':')[0]
                        out_order.append(nm)
                except Exception:
                    out_order = []
            if not out_order or len(out_order) != len(getattr(self.model, 'outputs', []) or []):
                raise RuntimeError(
                    "impossibile determinare i nomi delle uscite del modello "
                    f"(ricavati: {out_order}, uscite: {len(getattr(self.model,'outputs',[]) or [])}). "
                    "Non uso una lista di ripiego: allineerebbe i target alle head "
                    "sbagliate, e il modello imparerebbe la testa di un altro obiettivo "
                    "senza che nulla lo segnali."
                )

            def _norm_name(n: str) -> str:
                try:
                    import re
                    return re.split(r'[:/]', str(n))[0].strip()
                except Exception:
                    return str(n)

            # Infer per-output TensorSpecs from the first observed batch
            def _infer_signature_from_batch(bx, by, sw):
                # X spec
                x_spec = tf.TensorSpec(shape=(None, None, None), dtype=tf.float32)

                # Normalize y into dict aligned to out_order
                y_map = {}
                if isinstance(by, dict):
                    by_norm = {_norm_name(k): v for k, v in by.items()}
                    for nm in out_order:
                        key = nm if nm in by else _norm_name(nm)
                        if key in by:
                            y_map[nm] = by[key]
                        elif _norm_name(nm) in by_norm:
                            y_map[nm] = by_norm[_norm_name(nm)]
                    # ── 2026-08-07: target della head `pivot_within_N` ────────────
                    # Il generator (`algorithm/lstm/lstm_orchestrator`, modulo BINARIO
                    # senza sorgente) CALCOLA pivot_within_N — lo usa per mascherare
                    # direction e timing, e le sue stringhe lo documentano — ma emette
                    # solo quality_tier / time_bucket / direction_class / direction_mask.
                    # Non potendo modificarlo, il target si ricostruisce qui dal tier:
                    # tier 0 e' per definizione "non-pivot", quindi (tier > 0) E' il
                    # target di pivot_within_N, non una sua approssimazione.
                    #
                    # Perche' vale comunque la pena: `1 - P(tier==0)` (cio' che si
                    # usava prima) e' la marginalizzazione post-hoc di una softmax a 4
                    # classi allenata con cross-entropy categorica — non e' calibrata
                    # come probabilita' binaria. Una sigmoid allenata con BCE su questo
                    # stesso evento lo e'. E' esattamente il difetto misurato il
                    # 2026-08-05: skill negativo 8/8, ECE fino a 0,64.
                    if 'pivot_within_N' in out_order and 'pivot_within_N' not in y_map:
                        _tier = y_map.get('pivot_quality_tier')
                        if _tier is None:
                            raise KeyError(
                                "la head `pivot_within_N` e' nel modello ma il generator "
                                "non fornisce ne' il suo target ne' `pivot_quality_tier` "
                                "da cui ricostruirlo. Non alleno una testa senza "
                                "supervisione: sarebbe rumore con un nome."
                            )
                        _t = np.asarray(_tier).reshape(-1)
                        y_map['pivot_within_N'] = (_t > 0).astype(np.float32).reshape(-1, 1)
                elif isinstance(by, (list, tuple)):
                    for i, nm in enumerate(out_order[:len(by)]):
                        y_map[nm] = by[i]

                # Build y_specs
                y_specs = []
                for nm in out_order:
                    arr = y_map.get(nm)
                    if arr is None:
                        # Default float32 (batch,1)
                        y_specs.append(tf.TensorSpec(shape=(None, 1), dtype=tf.float32))
                        continue
                    arr_np = np.asarray(arr)
                    shp = list(arr_np.shape)
                    if len(shp) == 1:
                        shp = [None]
                    else:
                        shp[0] = None
                    # Prefer int32 for categorical sparse targets, float32 otherwise
                    if np.issubdtype(arr_np.dtype, np.integer):
                        dt = tf.int32
                    else:
                        dt = tf.float32
                    y_specs.append(tf.TensorSpec(shape=tuple(shp), dtype=dt))

                # sample weight specs (always float32)
                sw_specs = [tf.TensorSpec(shape=(None,), dtype=tf.float32) for _ in out_order]
                return x_spec, tuple(y_specs), tuple(sw_specs)

            sig = _infer_signature_from_batch(fb_x, fb_y, fb_sw)
            output_signature = (sig[0], sig[1], sig[2])

            # Re-inject the consumed first batch back into the stream
            def _chain_first_then_rest(first_x, first_y, first_sw, rest_gen):
                if first_sw is None:
                    yield first_x, first_y
                else:
                    yield first_x, first_y, first_sw
                for it in rest_gen:
                    yield it

            train_generator = _chain_first_then_rest(fb_x, fb_y, fb_sw, train_generator)

            def _ensure_tuple_y_sw(gen):
                for item in gen:
                    if isinstance(item, tuple) and len(item) == 3:
                        bx, by, sw = item
                    else:
                        bx, by = item
                        sw = None

                    # y: dict -> tuple (ordered)
                    if isinstance(by, dict):
                        by_norm = {_norm_name(k): v for k, v in by.items()}
                        y_tuple = []
                        for nm in out_order:
                            if nm in by:
                                v = by[nm]
                            elif _norm_name(nm) in by_norm:
                                v = by_norm[_norm_name(nm)]
                            elif nm == 'pivot_within_N':
                                # 2026-08-07 — ricostruzione per-batch, la stessa usata
                                # per le signature. Senza questa riga il ramo cadeva sul
                                # `np.zeros` qui sotto e la testa veniva allenata su un
                                # target TUTTO ZERO: si allenava, produceva metriche, e
                                # l'AUC usciva 0,0 — un modello che impara il nulla
                                # senza che nulla lo segnali.
                                _src = by.get('pivot_quality_tier',
                                              by_norm.get('pivot_quality_tier'))
                                if _src is None:
                                    raise KeyError(
                                        "batch senza `pivot_within_N` ne' "
                                        "`pivot_quality_tier`: la testa resterebbe "
                                        "senza supervisione.")
                                _t = np.asarray(_src).reshape(-1)
                                v = (_t > 0).astype(np.float32).reshape(-1, 1)
                            else:
                                # Default
                                v = np.zeros((int(bx.shape[0]), 1), dtype=np.float32)
                            v_np = np.asarray(v)
                            if np.issubdtype(v_np.dtype, np.integer):
                                v_np = v_np.astype(np.int32)
                            else:
                                v_np = v_np.astype(np.float32)
                            y_tuple.append(v_np)
                        y_tuple = tuple(y_tuple)
                    else:
                        y_tuple = tuple(by)

                    # sample weights: dict -> tuple (ordered), default all-ones
                    bsz = int(bx.shape[0])
                    if sw is None:
                        sw_tuple = tuple(np.ones((bsz,), dtype=np.float32) for _ in out_order)
                    elif isinstance(sw, dict):
                        sw_norm = {_norm_name(k): v for k, v in sw.items()}
                        sw_list = []
                        for nm in out_order:
                            if nm in sw:
                                v = sw[nm]
                            elif _norm_name(nm) in sw_norm:
                                v = sw_norm[_norm_name(nm)]
                            else:
                                v = np.ones((bsz,), dtype=np.float32)
                            sw_list.append(np.asarray(v).astype(np.float32).reshape(-1))
                        sw_tuple = tuple(sw_list)
                    else:
                        sw_tuple = tuple(sw)

                    # Sanitize inf/nan before casting: MinMaxScaler or ratio
                    # features can produce ±inf when a feature has zero variance
                    # (min==max) or when ROC/ATR is computed on flat bars.
                    # Replace any non-finite value with 0 so TF never sees inf.
                    bx_np = np.asarray(bx, dtype=np.float64)
                    if not np.all(np.isfinite(bx_np)):
                        n_bad = int(np.sum(~np.isfinite(bx_np)))
                        self.logger.warning(
                            f"[Generator] ⚠️  {n_bad} non-finite values in batch X "
                            f"(shape={bx_np.shape}) — replacing with 0"
                        )
                        bx_np = np.where(np.isfinite(bx_np), bx_np, 0.0)
                    yield bx_np.astype(np.float32), y_tuple, sw_tuple
            
            train_dataset = tf.data.Dataset.from_generator(
                lambda: _ensure_tuple_y_sw(train_generator),
                output_signature=output_signature
            )
            train_dataset = train_dataset.prefetch(tf.data.AUTOTUNE)
            
            validation_data = None
            if val_generator is not None and val_steps is not None and val_steps > 0:
                val_dataset = tf.data.Dataset.from_generator(
                    lambda: _ensure_tuple_y_sw(val_generator),
                    output_signature=output_signature
                )
                val_dataset = val_dataset.prefetch(tf.data.AUTOTUNE)
                validation_data = val_dataset
            
            self.logger.info(f"[Generator] Starting training: epochs={self.epochs}, "
                           f"train_steps={train_steps}, val_steps={val_steps}")
            
            # Training
            history = self.model.fit(
                train_dataset,
                steps_per_epoch=train_steps,
                epochs=self.epochs,
                validation_data=validation_data,
                validation_steps=val_steps,
                callbacks=callbacks,
                verbose=1
            )
            
            self.is_trained = True
            self.logger.info(f"✅ Training completato con generator: {len(history.history.get('loss', []))} epochs")
            return history.history
            
        except Exception as e:
            # 2026-08-07 — lo stack era su DEBUG, quindi invisibile in esercizio: un
            # training che fallisce lasciava una riga di log e un dict vuoto, e il
            # chiamante proseguiva. Lo stack va in ERROR con il messaggio, e il
            # fallimento si propaga invece di diventare "nessun modello, pazienza".
            import traceback
            self.logger.error(
                "❌ Errore training con generator: %s\n%s", e, traceback.format_exc())
            raise
    
    def train(self, X_train: np.ndarray, y_train: np.ndarray,
              X_val: np.ndarray = None, y_val: np.ndarray = None) -> Dict:
        """
        Addestra il modello LSTM
        
        Args:
            X_train: Sequenze di training
            y_train: Target di training
            X_val: Sequenze di validazione (opzionale)
            y_val: Target di validazione (opzionale)
            
        Returns:
            Storia del training
        """
        try:
            if len(X_train) == 0 or len(y_train) == 0:
                self.logger.error("Dati di training vuoti")
                return {}
            
            # Verifica freeze prima del training
            should_skip, cutoff_ts = self.should_skip_training()
            if should_skip:
                self.logger.info(f"🧊 Training LSTM saltato per freeze (cutoff: {cutoff_ts})")
                return {'skipped': True, 'reason': 'freeze_active', 'cutoff_ts': str(cutoff_ts)}
            
            # Re-imposta seeds per sicurezza (ri-determinismo intra-processo)
            try:
                from utils.determinism import set_global_seeds
                seed = 42
                try:
                    if self.config is not None:
                        if hasattr(self.config, 'get'):
                            try:
                                seed = int(self.config.get('runtime.seed', seed) or seed)
                            except Exception:
                                pass
                        if hasattr(self.config, 'config'):
                            cfg_dict = getattr(self.config, 'config', {}) or {}
                            seed = int((cfg_dict.get('runtime') or {}).get('seed', seed) or seed)
                        elif isinstance(self.config, dict):
                            seed = int((self.config.get('runtime') or {}).get('seed', seed) or seed)
                except Exception:
                    seed = 42

                set_global_seeds(seed=seed)
                # A1 (2026-06-11): set_global_seeds only covers python/numpy. For
                # bit-reproducible training TF needs its OWN seed and deterministic
                # kernels (oneDNN already disabled via env in gold_train/gold_live).
                try:
                    tf.keras.utils.set_random_seed(seed)  # python+numpy+tf together
                except Exception:
                    try:
                        tf.random.set_seed(seed)
                    except Exception:
                        pass
                try:
                    tf.config.experimental.enable_op_determinism()
                    self._tf_determinism_on = True
                except Exception as _de:
                    # DETERMINISMO (2026-08-17): era un warning che nessuno
                    # leggeva; senza kernel deterministici il training non e'
                    # riproducibile e il resto della catena mente.
                    raise RuntimeError(
                        f"enable_op_determinism non disponibile: {_de} — "
                        f"training rifiutato (determinismo obbligatorio)")
                self.logger.info(
                    f"🔒 Seed globali reimpostati ({seed}) prima del training LSTM "
                    f"(tf_seed=on, op_determinism={'on' if getattr(self,'_tf_determinism_on',False) else 'OFF'})"
                )
            except Exception as _se:
                # Era `except: pass`: spegneva i seed in silenzio.
                raise RuntimeError(
                    f"impostazione dei seed fallita: {_se} — training rifiutato")

            # Costruisci modello se non esiste
            # Detect multitask: dizionario o modello già multi-task
            inferred_multitask = isinstance(y_train, dict) or isinstance(y_train, (list, tuple))
            if self.model is None:
                input_shape = (X_train.shape[1], X_train.shape[2])
                self.build_model(input_shape, multitask=inferred_multitask)

            # Parametri ottimizzatore per eventuale re-compile (ri-estratti da config)
            # (serve anche più sotto per pivot_upweight_factor)
            lr = 0.001
            clipn = None
            lstm_config = {}
            try:
                if self.config:
                    if hasattr(self.config, 'get_model_config'):
                        lstm_config = self.config.get_model_config("lstm") or {}
                    elif isinstance(self.config, dict):
                        lstm_config = (self.config.get('models', {}) or {}).get('lstm', {}) or {}
                lr = float(lstm_config.get('learning_rate', lr))
                c = lstm_config.get('clipnorm', None)
                if c is not None:
                    clipn = float(c)
            except Exception:
                pass

            # Ricompila garantendo coerenza di optimizer/loss/metriche PRIMA dei callbacks
            try:
                multi_out = isinstance(getattr(self.model, 'outputs', []), (list, tuple)) and len(self.model.outputs) > 1
            except Exception:
                multi_out = False

            try:
                if multi_out:
                    self._compile_multitask_model()
                else:
                    self.model.compile(optimizer=tf.keras.optimizers.Adam(), loss='mse', metrics=[tf.keras.metrics.MeanAbsoluteError(name='mae')])
                self.logger.info(f"♻️ Re-compiled LSTM model (pre-callbacks, multi_out={multi_out})")
            except Exception as e:
                self.logger.debug(f"Re-compile skipped/failed (pre-callbacks): {e}")
            
            # Callbacks
            # Prefer monitoring pivot PR-AUC on validation (better for imbalance) when available.
            # Fallback to (val_)loss if the metric is not compiled.
            monitor_metric = 'val_loss' if X_val is not None else 'loss'
            monitor_mode = 'min'
            patience = int(self.early_cfg.get("patience", 6))
            min_delta = float(self.early_cfg.get("min_delta", 1e-4))
            early_stopping_enabled = self.early_cfg.get("enabled", True)

            callbacks = []
            ckpt_cfg = self.checkpoint_cfg if isinstance(self.checkpoint_cfg, dict) else {}

            # Select monitor metric after model is built/compiled (so metrics_names are available)
            try:
                output_names = set(getattr(self.model, 'output_names', []) or [])
                compiled_metric_names = set(getattr(self.model, 'metrics_names', []) or [])

                # V3: direction-first monitoring (aligns with trading objective)
                if X_val is not None and 'direction_dual' in output_names:
                    monitor_metric = 'val_direction_dual_w_acc'
                    monitor_mode = 'max'
            except Exception:
                pass

            # ✅ Reduce LR on plateau - usa config se disponibile
            lr_schedule_cfg = self.config.get("models.lstm.lr_schedule", {})
            if isinstance(lr_schedule_cfg, dict) and lr_schedule_cfg.get("enabled", True):
                callbacks.append(ReduceLROnPlateau(
                    monitor=monitor_metric,
                    factor=float(lr_schedule_cfg.get("factor", 0.3)),
                    patience=int(lr_schedule_cfg.get("patience", 5)),
                    mode=monitor_mode,
                    min_lr=float(lr_schedule_cfg.get("min_lr", 1e-6)),
                    verbose=1
                ))
                self.logger.info(f"LR scheduler attivo: factor={lr_schedule_cfg.get('factor', 0.3)}, "
                               f"patience={lr_schedule_cfg.get('patience', 5)}")
            else:
                # Fallback valori originali
                callbacks.append(ReduceLROnPlateau(
                    monitor=monitor_metric,
                    factor=0.5,
                    patience=3,
                    mode=monitor_mode,
                    min_lr=1e-5,
                    verbose=1
                ))

            if early_stopping_enabled:
                callbacks.append(EarlyStopping(
                    monitor=monitor_metric,
                    patience=patience,
                    min_delta=min_delta,
                    restore_best_weights=True,
                    mode=monitor_mode,
                    verbose=1
                ))
                self.logger.info(f"Early stopping attivo: monitor={monitor_metric}, patience={patience}, min_delta={min_delta}")
            else:
                self.logger.info("⚠️ Early stopping DISABLED - training will run for full epochs")

            # Checkpoint best model in formato .keras
            try:
                if ckpt_cfg.get("enabled", True):
                    ckpt_path = ckpt_cfg.get("path", "models/lstm/checkpoints/best.keras")
                    if ckpt_path.endswith('.h5'):
                        ckpt_path = ckpt_path[:-3] + '.keras'
                    os.makedirs(os.path.dirname(ckpt_path), exist_ok=True)
                    callbacks.append(LogDrivenModelCheckpoint(
                        filepath=ckpt_path,
                        candidates=[
                            'val_direction_softmax_w_acc',
                            'val_direction_dual_w_acc',
                            'val_direction_class_w_acc',
                            'val_pivot_quality_tier_w_acc',
                            'val_pivot_time_bucket_w_acc',
                            'val_pivot_within_N_aucpr',
                            'val_pivot_within_N_auc_roc',
                            'val_loss',
                        ],
                        verbose=1,
                        save_weights_only=False,
                        scaler=getattr(self, 'scaler', None),
                        feature_columns=getattr(self, 'feature_columns', None),
                        sequence_length=getattr(self, 'sequence_length', None),
                        sync_standard_artifacts=bool(ckpt_cfg.get('sync_standard_artifacts', True)),
                    ))
                    self.logger.info(f"[LSTM] Checkpoint attivo: {ckpt_path}")
            except Exception as e:
                self.logger.warning(f"Checkpoint non attivato: {e}")

            # TensorBoard per diagnostica — skip silently if not installed
            try:
                import tensorboard  # noqa: F401 — probe only
                tb_root = ckpt_cfg.get('tensorboard_root', os.path.join('logs', 'tensorboard', 'lstm'))
                tb_dir = os.path.join(tb_root, datetime.utcnow().strftime("%Y%m%d-%H%M%S"))
                os.makedirs(tb_dir, exist_ok=True)
                callbacks.append(tf.keras.callbacks.TensorBoard(log_dir=tb_dir, histogram_freq=0, write_graph=False, profile_batch=0))
                self.logger.info(f"[LSTM] TensorBoard logdir: {tb_dir}")
            except Exception as tb_err:
                self.logger.warning(f"TensorBoard non inizializzato: {tb_err}")
            
            # Training
            if X_val is not None and y_val is not None:
                validation_data = (X_val, y_val)
            else:
                validation_data = None

            # ---- Target coercion (legacy compatibility) ----
            # Accept legacy keys:
            # - pivot_direction (3-class one-hot: [no_pivot, min, max]) -> pivot_direction_binary
            # - missing pivot_timing_offset -> zeros (will be masked by pivot_within_N)
            def _coerce_targets(y: Any) -> Any:
                if not isinstance(y, dict):
                    return y
                if 'pivot_within_N' not in y:
                    return y

                out = dict(y)

                # 2026-08-07 — ricostruzione del target `pivot_within_N`.
                # Il generator (`lstm_orchestrator`, modulo binario senza sorgente)
                # lo calcola internamente per mascherare direzione e timing, ma non lo
                # emette. Tier 0 e' per definizione "non-pivot": (tier > 0) E' quel
                # target, non un suo surrogato. Va ricostruito QUI, prima di ogni uso,
                # perche' piu' punti a valle lo davano per presente e sollevavano
                # KeyError appena la head e' stata aggiunta al modello.
                if 'pivot_within_N' not in out:
                    if 'pivot_quality_tier' in out:
                        _t = np.asarray(out['pivot_quality_tier']).reshape(-1)
                        out['pivot_within_N'] = (_t > 0).astype(np.float32).reshape(-1, 1)
                    else:
                        raise KeyError(
                            "target `pivot_within_N` assente e `pivot_quality_tier` "
                            "non disponibile per ricostruirlo: la head resterebbe senza "
                            "supervisione. Non alleno una testa su target vuoti."
                        )

                # Ensure pivot_direction_binary
                if 'pivot_direction_binary' not in out:
                    if 'pivot_direction' in out:
                        arr = np.asarray(out['pivot_direction'])
                        if arr.ndim == 2 and arr.shape[1] == 3:
                            # [no_pivot, min, max] -> binary: 1 when min
                            out['pivot_direction_binary'] = (arr[:, 1:2] > 0.5).astype(np.float32)
                        else:
                            # Best-effort: treat as already-binary
                            out['pivot_direction_binary'] = np.asarray(out['pivot_direction']).reshape(-1, 1).astype(np.float32)
                    else:
                        out['pivot_direction_binary'] = np.zeros_like(np.asarray(out['pivot_within_N']).reshape(-1, 1), dtype=np.float32)

                # Ensure pivot_timing_offset
                if 'pivot_timing_offset' not in out:
                    out['pivot_timing_offset'] = np.zeros_like(np.asarray(out['pivot_within_N']).reshape(-1, 1), dtype=np.float32)

                return out

            if isinstance(y_train, dict):
                y_train = _coerce_targets(y_train)
            if validation_data is not None and isinstance(validation_data[1], dict):
                validation_data = (validation_data[0], _coerce_targets(validation_data[1]))
            
            # Abilita esecuzione eager durante il fit per compatibilità con callback/metriche
            prev_eager = None
            try:
                if hasattr(tf.config, 'functions_run_eagerly') and hasattr(tf.config, 'run_functions_eagerly'):
                    prev_eager = tf.config.functions_run_eagerly()
                    # Abilita eager per evitare errori su tensor.numpy() in modalità graph
                    tf.config.run_functions_eagerly(True)
            except Exception:
                prev_eager = None

            # Normalizza dtype dei target a float32 per compatibilità TF/Keras
            try:
                if isinstance(y_train, dict):
                    y_train = {k: np.asarray(v).astype(np.float32) for k, v in y_train.items()}
                else:
                    y_train = np.asarray(y_train).astype(np.float32)
                if validation_data is not None and isinstance(validation_data, (tuple, list)) and len(validation_data) >= 2:
                    yv = validation_data[1]
                    if isinstance(yv, dict):
                        yv = {k: np.asarray(v).astype(np.float32) for k, v in yv.items()}
                    else:
                        yv = np.asarray(yv).astype(np.float32)
                    # ricostruisci validation_data con y normalizzato (e preserva sample weights se presenti)
                    if len(validation_data) == 3:
                        validation_data = (validation_data[0], yv, validation_data[2])
                    else:
                        validation_data = (validation_data[0], yv)
                    y_val_for_log = yv
                else:
                    y_val_for_log = None
            except Exception as _ydt:
                self.logger.warning(f"Normalizzazione dtype target fallita: {_ydt}")
                y_val_for_log = None

            # Log iniziale distribuzioni e seed
            try:
                if isinstance(y_train, dict):
                    self._log_dataset_distributions(y_train, y_val_for_log if isinstance(y_val_for_log, dict) else None)
            except Exception as log_err:
                self.logger.debug(f"Dataset logging skipped: {log_err}")

            # Costruisci sample weights per multi-output (pesa la direzione solo quando pivot_within_N == 1)
            # Shuffle configurabile (per serie temporali in genere False)
            shuffle_flag = True
            try:
                if self.config:
                    if hasattr(self.config, 'get'):
                        mt_cfg = (self.config.get('models', {}) or {}).get('lstm_multitask', {})
                    elif isinstance(self.config, dict):
                        mt_cfg = (self.config.get('models', {}) or {}).get('lstm_multitask', {})
                    else:
                        mt_cfg = {}
                    shuffle_flag = bool(mt_cfg.get('shuffle', False))
            except Exception:
                shuffle_flag = False

            fit_kwargs = dict(
                epochs=self.epochs,
                batch_size=self.batch_size,
                validation_split=self.validation_split if validation_data is None else 0,
                validation_data=validation_data,
                callbacks=callbacks,
                verbose=1,
                shuffle=shuffle_flag
            )

            # Add robust validation-only metrics (best threshold + masked direction)
            try:
                if validation_data is not None and isinstance(validation_data, (tuple, list)) and len(validation_data) >= 2:
                    yv = validation_data[1]
                    if isinstance(y_train, dict) and isinstance(yv, dict) and 'pivot_within_N' in yv:
                        interval = 1
                        max_diag_samples = 4096
                        try:
                            if self.config:
                                if hasattr(self.config, 'get'):
                                    mt_cfg = (self.config.get('models', {}) or {}).get('lstm_multitask', {})
                                elif isinstance(self.config, dict):
                                    mt_cfg = (self.config.get('models', {}) or {}).get('lstm_multitask', {})
                                else:
                                    mt_cfg = {}
                                interval = int(mt_cfg.get('val_diag_interval', 1))
                                max_diag_samples = int(mt_cfg.get('val_diag_max_samples', max_diag_samples))
                        except Exception:
                            interval = 1
                        callbacks.append(
                            PivotValMetricsCallback(
                                logger=self.logger,
                                X_val=validation_data[0],
                                y_val=yv,
                                interval=interval,
                                max_samples=max_diag_samples,
                                seed=42,
                            )
                        )
            except Exception as _pvm:
                self.logger.debug(f"PivotValMetricsCallback not attached: {_pvm}")
            
            # Calculate and apply class weights if configured
            try:
                from sklearn.utils.class_weight import compute_class_weight
                
                is_multi = isinstance(y_train, dict) and 'pivot_within_N' in y_train and 'pivot_direction_binary' in y_train
                
                if is_multi:
                    # Peso extra configurabile per i casi positivi della testa direzione
                    pos_w = 1.0
                    try:
                        if self.config:
                            if hasattr(self.config, 'get'):
                                mt_cfg = (self.config.get('models', {}) or {}).get('lstm_multitask', {})
                            elif isinstance(self.config, dict):
                                mt_cfg = (self.config.get('models', {}) or {}).get('lstm_multitask', {})
                            else:
                                mt_cfg = {}
                            pos_w = float(mt_cfg.get('direction_positive_weight', 1.0))
                    except Exception:
                        pos_w = 1.0

                    # Optional: balance MIN vs MAX inside pivot_direction_binary (only on pivot samples)
                    direction_balance_enabled = True
                    direction_balance_mode = 'auto'  # 'auto' | 'on' | 'off'
                    direction_balance_max_weight = 5.0
                    direction_balance_auto_min_samples = 50
                    direction_balance_auto_min_ratio = 0.85
                    try:
                        if self.config:
                            if hasattr(self.config, 'get'):
                                mt_cfg = (self.config.get('models', {}) or {}).get('lstm_multitask', {})
                            elif isinstance(self.config, dict):
                                mt_cfg = (self.config.get('models', {}) or {}).get('lstm_multitask', {})
                            else:
                                mt_cfg = {}
                            dir_bal = mt_cfg.get('direction_balance', None)
                            if isinstance(dir_bal, dict):
                                if 'enabled' in dir_bal:
                                    direction_balance_enabled = bool(dir_bal.get('enabled', False))
                                    direction_balance_mode = 'on' if direction_balance_enabled else 'off'
                                else:
                                    # Missing explicit flag -> auto mode
                                    direction_balance_enabled = True
                                    direction_balance_mode = 'auto'

                                if 'max_weight' in dir_bal:
                                    direction_balance_max_weight = float(dir_bal.get('max_weight', direction_balance_max_weight))
                                if 'auto_min_samples' in dir_bal:
                                    direction_balance_auto_min_samples = int(dir_bal.get('auto_min_samples', direction_balance_auto_min_samples))
                                if 'auto_min_ratio' in dir_bal:
                                    direction_balance_auto_min_ratio = float(dir_bal.get('auto_min_ratio', direction_balance_auto_min_ratio))
                    except Exception:
                        # Keep safe defaults (auto)
                        direction_balance_enabled = True
                        direction_balance_mode = 'auto'
                        direction_balance_max_weight = 5.0
                        direction_balance_auto_min_samples = 50
                        direction_balance_auto_min_ratio = 0.85
                    
                    # ✅ PIVOT WEIGHTING: Aumenta peso dei pivot reali senza duplicare righe
                    # Con ~0.17% di pivot (157 su 89k), usiamo un upweighting factor per bilanciare
                    use_class_weights = self.class_weights_cfg.get('enabled', True)
                    pivot_upweight_factor = float(lstm_config.get('pivot_upweight_factor', 10.0))  # default 10x
                    
                    if use_class_weights:
                        try:
                            y_pivot_binary = (y_train['pivot_within_N'].reshape(-1) > 0.5).astype(int)
                            pos_ratio = float(np.mean(y_pivot_binary)) if y_pivot_binary.size else 0.0
                            imbalance = max(pos_ratio, 1.0 - pos_ratio)
                            classes = np.unique(y_pivot_binary)
                            
                            # Calcola class weights bilanciati
                            if len(classes) > 1 and imbalance >= 0.6:
                                class_weights_arr = compute_class_weight(
                                    class_weight='balanced',
                                    classes=classes,
                                    y=y_pivot_binary
                                )
                                # Crea dizionario class -> weight
                                class_weights = {int(cls): float(w) for cls, w in zip(classes, class_weights_arr)}
                                
                                # Applica upweighting addizionale sui pivot positivi
                                sample_weights_pivot = np.ones(len(y_pivot_binary), dtype=np.float32)
                                for cls in classes:
                                    mask = y_pivot_binary == cls
                                    if cls == 1:  # Pivot positivi
                                        # Combina class weight + upweight factor
                                        sample_weights_pivot[mask] = class_weights[cls] * pivot_upweight_factor
                                    else:
                                        sample_weights_pivot[mask] = class_weights[cls]
                                
                                self.logger.info(
                                    f"⚖️ Pivot weighting: pos_ratio={pos_ratio:.4f}, "
                                    f"class_weights={class_weights}, "
                                    f"upweight_factor={pivot_upweight_factor:.1f}x"
                                )
                            else:
                                sample_weights_pivot = np.ones(len(y_pivot_binary), dtype=np.float32)
                                if imbalance < 0.6:
                                    self.logger.info(f"⚖️ Class weights non necessari (ratio={pos_ratio:.4f})")
                        except Exception as cw_err:
                            self.logger.warning(f"Class weight calculation failed: {cw_err}, using uniform weights")
                            sample_weights_pivot = np.ones(len(y_train['pivot_within_N']), dtype=np.float32)
                    else:
                        sample_weights_pivot = np.ones(len(y_train['pivot_within_N']), dtype=np.float32)
                    
                    n = y_train['pivot_within_N'].shape[0]
                    # Sample weights per direction: SOLO pivot (come baseline 0d19aa29e)
                    # Non-pivot hanno weight=0 → ignorati dalla testa direction
                    # Pivot hanno weight=pos_w → focus su MIN/MAX classification
                    pivot_mask = (y_train['pivot_within_N'].reshape(-1) > 0.5).astype(np.float32)

                    # Direction weighting (binary): optionally balance classes among pivots.
                    sw_dir = pivot_mask * pos_w
                    if direction_balance_enabled:
                        try:
                            # pivot_direction_binary: 1=MIN, 0=MAX (trained only where pivot_mask==1)
                            y_dir = np.asarray(y_train['pivot_direction_binary']).reshape(-1)
                            piv = pivot_mask.reshape(-1) > 0.5
                            y_dir_p = (y_dir[piv] > 0.5).astype(int)
                            classes_dir = np.unique(y_dir_p)
                            if classes_dir.size >= 2:
                                # Auto mode: only balance when we have enough pivot samples and
                                # class imbalance is meaningful (avoid injecting noise on tiny sets).
                                if direction_balance_mode == 'auto':
                                    if y_dir_p.size < int(direction_balance_auto_min_samples):
                                        self.logger.info(
                                            f"⚖️ Direction balance AUTO skipped: pivots={int(y_dir_p.size)} < min_samples={int(direction_balance_auto_min_samples)}"
                                        )
                                        raise RuntimeError('direction_balance_auto_skip_insufficient_samples')

                                    # Compute min/max ratio among pivot directions
                                    _, _counts = np.unique(y_dir_p, return_counts=True)
                                    if _counts.size >= 2:
                                        ratio = float(_counts.min() / max(_counts.max(), 1))
                                    else:
                                        ratio = 1.0
                                    if ratio >= float(direction_balance_auto_min_ratio):
                                        self.logger.info(
                                            "⚖️ Direction balance AUTO skipped: class_ratio=%.3f >= %.3f",
                                            ratio,
                                            float(direction_balance_auto_min_ratio),
                                        )
                                        raise RuntimeError('direction_balance_auto_skip_ratio_ok')

                                cw_arr = compute_class_weight(class_weight='balanced', classes=classes_dir, y=y_dir_p)
                                cw_dir = {int(c): float(w) for c, w in zip(classes_dir, cw_arr)}
                                # Clamp extreme weights for stability
                                cw_dir = {k: min(float(v), float(direction_balance_max_weight)) for k, v in cw_dir.items()}

                                w_piv = np.ones(piv.sum(), dtype=np.float32)
                                for cls, w in cw_dir.items():
                                    m = (y_dir_p == int(cls))
                                    w_piv[m] = float(w)
                                sw_dir = np.zeros(n, dtype=np.float32)
                                sw_dir[piv] = w_piv * float(pos_w)
                                self.logger.info(
                                    f"⚖️ Direction balance {direction_balance_mode.upper()} applied: class_weights={cw_dir} max_weight={direction_balance_max_weight}"
                                )
                            else:
                                self.logger.info("⚖️ Direction balance skipped: only one class present on pivots")
                        except Exception as dir_cw_err:
                            # Auto-skip uses a RuntimeError sentinel; keep logs quiet and proceed.
                            if 'direction_balance_auto_skip_' in str(dir_cw_err):
                                sw_dir = pivot_mask * pos_w
                            else:
                                self.logger.warning(f"Direction class-weight failed: {dir_cw_err}; using pivot_mask only")
                                sw_dir = pivot_mask * pos_w

                    sw_train = {
                        'pivot_within_N': sample_weights_pivot,
                        'pivot_direction_binary': sw_dir,  # 0 per non-pivot; optionally balanced on pivots
                        'pivot_timing_offset': pivot_mask * 0.5  # lower weight for regression task
                    }
                    # Keras accepts dict or list for sample_weight. Some TF versions
                    # may try integer indexing on dict and raise KeyError: 0.
                    # To be robust, map dict -> list following model.output_names order
                    # ✅ FIX: Keras RICHIEDE sample_weight come DICT quando y è dict (multi-head multitask)
                    # Usa sempre dict per compatibilità con y_train={'pivot_within_N': ..., 'pivot_direction_binary': ..., ...}
                    try:
                        if hasattr(self.model, 'output_names') and isinstance(sw_train, dict):
                            # Robust mapping from model.output_names to provided sample-weight dict
                            import re
                            def _normalize(name):
                                s = str(name)
                                # Strip tensor suffixes like ':0' and op type suffixes after '/'
                                s = re.split(r'[:/]', s)[0]
                                return s.strip()

                            # Ensure arrays and float32 dtype
                            sw_map = {k: np.asarray(v).astype(np.float32) for k, v in sw_train.items()}
                            sw_norm_map = {_normalize(k): v for k, v in sw_map.items()}

                            # Build dict aligned to model.output_names (keys = model.output_names)
                            sw_aligned = {}
                            for orig_nm in self.model.output_names:
                                nm_norm = _normalize(orig_nm)
                                if orig_nm in sw_map:
                                    sw_aligned[orig_nm] = sw_map[orig_nm]
                                elif nm_norm in sw_norm_map:
                                    sw_aligned[orig_nm] = sw_norm_map[nm_norm]
                                else:
                                    # Try partial/contains match
                                    found = None
                                    for k_norm, v in sw_norm_map.items():
                                        if k_norm.endswith(nm_norm) or nm_norm.endswith(k_norm) or (nm_norm in k_norm) or (k_norm in nm_norm):
                                            found = v
                                            break
                                    if found is not None:
                                        sw_aligned[orig_nm] = found
                                    else:
                                        # last resort: uniform weights
                                        sw_aligned[orig_nm] = np.ones(len(y_train['pivot_within_N']), dtype=np.float32)
                            fit_kwargs['sample_weight'] = sw_aligned
                        else:
                            # Ensure numpy arrays as dict
                            fit_kwargs['sample_weight'] = {k: np.asarray(v).astype(np.float32) for k, v in sw_train.items()}
                    except Exception:
                        fit_kwargs['sample_weight'] = {k: np.asarray(v).astype(np.float32) for k, v in sw_train.items()}
                    # Evita validation_split con sample_weight dict (può causare errori di split interni)
                    fit_kwargs['validation_split'] = 0
                    # Validation sample weights: enable masking for direction/timing on validation too.
                    # If Keras hits the known dict/KeyError:0 bug, the retry logic below will convert to positional lists.
                    if validation_data is not None and isinstance(validation_data, (tuple, list)) and len(validation_data) >= 2:
                        yv = validation_data[1]
                        if isinstance(yv, dict) and 'pivot_within_N' in yv:
                            nv = int(yv['pivot_within_N'].shape[0])
                            # Keep pivot-head validation metrics unweighted (more interpretable)
                            sample_weights_val_pivot = np.ones((nv,), dtype=np.float32)

                            pivot_mask_val = (np.asarray(yv['pivot_within_N']).reshape(-1) > 0.5).astype(np.float32)
                            sw_val = {
                                'pivot_within_N': sample_weights_val_pivot,
                                'pivot_direction_binary': pivot_mask_val * float(pos_w),
                                'pivot_timing_offset': pivot_mask_val * 0.5,
                            }
                            try:
                                import re

                                def _normalize_val(n):
                                    return re.split(r'[:/]', str(n))[0].strip()

                                sw_val_map = {k: np.asarray(v).astype(np.float32) for k, v in sw_val.items()}
                                sw_val_norm_map = {_normalize_val(k): v for k, v in sw_val_map.items()}
                                sw_val_aligned = {}
                                for orig_nm in getattr(self.model, 'output_names', list(sw_val_map.keys())):
                                    nm_norm = _normalize_val(orig_nm)
                                    if orig_nm in sw_val_map:
                                        sw_val_aligned[orig_nm] = sw_val_map[orig_nm]
                                    elif nm_norm in sw_val_norm_map:
                                        sw_val_aligned[orig_nm] = sw_val_norm_map[nm_norm]
                                    else:
                                        sw_val_aligned[orig_nm] = np.ones((nv,), dtype=np.float32)
                                fit_kwargs['validation_data'] = (validation_data[0], validation_data[1], sw_val_aligned)
                            except Exception:
                                fit_kwargs['validation_data'] = (validation_data[0], validation_data[1], {k: np.asarray(v).astype(np.float32) for k, v in sw_val.items()})
            except Exception as _swerr:
                self.logger.warning(f"sample_weight setup skipped: {_swerr}")

            # ---- V3 schema sample weight masking (PR #4: LOSS_MASKING_HARD_SOFT) ----
            # When y_train has V3 keys but no V2 keys, build_multitask_sample_weights
            # ensures quality_tier/time_bucket/direction are masked to valid pivot rows.
            try:
                is_v3 = (
                    isinstance(y_train, dict)
                    and 'pivot_within_N' not in y_train
                    and ('pivot_quality_tier' in y_train or 'pivot_time_bucket' in y_train)
                )
                if is_v3 and 'sample_weight' not in fit_kwargs:
                    from algorithm.lstm.loss_masking import build_multitask_sample_weights
                    sw_v3 = build_multitask_sample_weights(y_train, schema='v3')
                    if sw_v3:
                        def _summarize_sw(tag: str, sw_map: Dict[str, np.ndarray]) -> None:
                            try:
                                summary = {}
                                for k, v in sw_map.items():
                                    arr = np.asarray(v).reshape(-1)
                                    n = int(arr.size)
                                    nz = int(np.count_nonzero(arr > 0))
                                    pct = float(100.0 * (nz / n)) if n else 0.0
                                    summary[k] = {
                                        'n': n,
                                        'nonzero': nz,
                                        'pct_supervised': pct,
                                        'mean': float(arr.mean()) if n else 0.0,
                                    }
                                self.logger.info(f"[V3 Masking][{tag}] supervision summary: {summary}")
                            except Exception as _sum_err:
                                self.logger.debug(f"[V3 Masking][{tag}] summary failed: {_sum_err}")

                        sw_v3_map = {k: np.asarray(v).astype(np.float32) for k, v in sw_v3.items()}
                        sw_v3_norm = {_normalize_output_name(k): v for k, v in sw_v3_map.items()}
                        sw_aligned_v3 = {}
                        for orig_nm in getattr(self.model, 'output_names', list(sw_v3_map.keys())):
                            nm_n = _normalize_output_name(orig_nm)
                            if orig_nm in sw_v3_map:
                                sw_aligned_v3[orig_nm] = sw_v3_map[orig_nm]
                            elif nm_n in sw_v3_norm:
                                sw_aligned_v3[orig_nm] = sw_v3_norm[nm_n]
                            else:
                                # Determine fallback length from first available target
                                fallback_n = next(iter(sw_v3_map.values())).size
                                sw_aligned_v3[orig_nm] = np.ones(fallback_n, dtype=np.float32)
                        fit_kwargs['sample_weight'] = sw_aligned_v3
                        fit_kwargs['validation_split'] = 0
                        self.logger.info(
                            "[V3 Masking] Applied TRAIN sample_weight masks: %s",
                            {k: f"mean={float(v.mean()):.3f}" for k, v in sw_aligned_v3.items()},
                        )
                        _summarize_sw('TRAIN', sw_aligned_v3)

                        # Also apply masking on validation if available so that val_* weighted metrics
                        # (and monitors like val_direction_dual_w_acc) are truly on-pivot.
                        try:
                            vdata = fit_kwargs.get('validation_data', None)
                            if isinstance(vdata, (tuple, list)) and len(vdata) == 2:
                                xv, yv = vdata
                                if isinstance(yv, dict):
                                    sw_v3_val = build_multitask_sample_weights(yv, schema='v3')
                                    if sw_v3_val:
                                        sw_v3_val_map = {k: np.asarray(v).astype(np.float32) for k, v in sw_v3_val.items()}
                                        sw_v3_val_norm = {_normalize_output_name(k): v for k, v in sw_v3_val_map.items()}
                                        sw_val_aligned_v3 = {}
                                        for orig_nm in getattr(self.model, 'output_names', list(sw_v3_val_map.keys())):
                                            nm_n = _normalize_output_name(orig_nm)
                                            if orig_nm in sw_v3_val_map:
                                                sw_val_aligned_v3[orig_nm] = sw_v3_val_map[orig_nm]
                                            elif nm_n in sw_v3_val_norm:
                                                sw_val_aligned_v3[orig_nm] = sw_v3_val_norm[nm_n]
                                            else:
                                                fallback_n = next(iter(sw_v3_val_map.values())).size
                                                sw_val_aligned_v3[orig_nm] = np.ones(fallback_n, dtype=np.float32)
                                        fit_kwargs['validation_data'] = (xv, yv, sw_val_aligned_v3)
                                        self.logger.info(
                                            "[V3 Masking] Applied VAL sample_weight masks: %s",
                                            {k: f"mean={float(v.mean()):.3f}" for k, v in sw_val_aligned_v3.items()},
                                        )
                                        _summarize_sw('VAL', sw_val_aligned_v3)
                        except Exception as _v3_val_err:
                            self.logger.warning(f"V3 validation sample_weight setup skipped: {_v3_val_err}")
            except Exception as _v3_sw_err:
                self.logger.warning(f"V3 sample_weight setup skipped: {_v3_sw_err}")

            # Callback di diagnostica validation (confusion matrix, report, LR feedback)
            try:
                is_multi = isinstance(y_train, dict) and 'pivot_direction_binary' in y_train
                val_tuple = fit_kwargs.get('validation_data', None)
                if is_multi and isinstance(val_tuple, (tuple, list)) and len(val_tuple) >= 2:
                    Xv = val_tuple[0]
                    yv = val_tuple[1]
                    if isinstance(yv, dict) and 'pivot_direction_binary' in yv and 'pivot_within_N' in yv:
                        interval = 1
                        max_diag_samples = 8192
                        try:
                            if self.config:
                                if hasattr(self.config, 'get'):
                                    mt_cfg = (self.config.get('models', {}) or {}).get('lstm_multitask', {})
                                elif isinstance(self.config, dict):
                                    mt_cfg = (self.config.get('models', {}) or {}).get('lstm_multitask', {})
                                else:
                                    mt_cfg = {}
                                interval = int(mt_cfg.get('val_diag_interval', mt_cfg.get('val_masked_acc_interval', 1)))
                                max_diag_samples = int(mt_cfg.get('val_diag_max_samples', max_diag_samples))
                        except Exception:
                            interval = 1
                        # DISABLED: ValidationDiagnosticsCallback causes KeyError: 0 with dict validation_data
                        # callbacks.append(
                        #     ValidationDiagnosticsCallback(
                        #         logger=self.logger,
                        #         X_val=Xv,
                        #         y_val=yv,
                        #         interval=interval,
                        #         max_samples=max_diag_samples,
                        #         seed=42
                        #     )
                        # )
            except Exception as _vcb:
                self.logger.debug(f"Validation diagnostics callback skipped: {_vcb}")

            # Primo tentativo di fit (con sample_weight se impostato)
            try:
                # ===== Sample Weight & Loss Weights Audit =====
                # Log model.output_names, loss_weights, sample_weight keys for debugging
                if hasattr(self.model, 'output_names'):
                    output_names = list(self.model.output_names)
                    self.logger.info(f"[AUDIT] Model output_names: {output_names}")
                
                # Log loss_weights if available
                if hasattr(self, 'loss_weights') and self.loss_weights:
                    self.logger.info(f"[AUDIT] Loss weights: {self.loss_weights}")
                
                # Log sample_weight structure
                if 'sample_weight' in fit_kwargs:
                    sw = fit_kwargs['sample_weight']
                    if isinstance(sw, dict):
                        sw_info = {k: {'shape': getattr(v, 'shape', None), 'mean': float(np.mean(v)) if hasattr(v, 'mean') else None} 
                                   for k, v in sw.items()}
                        self.logger.info(f"[AUDIT] sample_weight (dict) keys: {list(sw.keys())}")
                        self.logger.info(f"[AUDIT] sample_weight details: {sw_info}")
                        
                        # Verify direction_dual head receives correct weights
                        if hasattr(self.model, 'output_names'):
                            for out_name in output_names:
                                if 'direction' in out_name.lower():
                                    if out_name in sw:
                                        self.logger.info(f"[AUDIT] ✓ Direction head '{out_name}' has sample_weight assigned")
                                    else:
                                        self.logger.warning(f"[AUDIT] ⚠️ Direction head '{out_name}' MISSING sample_weight!")
                    elif isinstance(sw, (list, tuple)):
                        sw_info = [{'shape': getattr(v, 'shape', None), 'mean': float(np.mean(v)) if hasattr(v, 'mean') else None} 
                                   for v in sw]
                        self.logger.info(f"[AUDIT] sample_weight (list) length: {len(sw)}")
                        self.logger.info(f"[AUDIT] sample_weight details: {sw_info}")
                    else:
                        self.logger.info(f"[AUDIT] sample_weight type: {type(sw)}")
                else:
                    self.logger.info(f"[AUDIT] No sample_weight specified in fit()")
                
                # Debug specifico per KeyError negli output
                if hasattr(self.model, 'output_names'):
                    self.logger.debug(f"Model output names: {self.model.output_names}")
                if isinstance(y_train, dict):
                    self.logger.debug(f"y_train keys: {list(y_train.keys())}")
                    if 'sample_weight' in fit_kwargs:
                        sw = fit_kwargs['sample_weight']
                        try:
                            if isinstance(sw, dict):
                                self.logger.debug(f"sample_weight is dict keys={list(sw.keys())} lengths={[getattr(v,'shape',None) for v in sw.values()]}")
                            else:
                                self.logger.debug(f"sample_weight is list len={len(sw)} shapes={[getattr(v,'shape',None) for v in sw]}")
                        except Exception:
                            self.logger.debug(f"sample_weight present of type {type(sw)}")
                
                history = self.model.fit(X_train, y_train, **fit_kwargs)
            except Exception as fit_err:
                # ✅ Robust retry for Keras KeyError: 0 when using dict targets with multi-output models.
                # Some Keras/TF combos internally treat outputs as positional and try y[0] even if y is a dict.
                def _normalize_out_name(name: str) -> str:
                    import re
                    return re.split(r'[:/]', str(name))[0].strip()

                def _dict_to_output_list(d: dict, out_names: list[str], fallback_len: int) -> list:
                    if not isinstance(d, dict):
                        return d
                    norm_map = {_normalize_out_name(k): v for k, v in d.items()}
                    out = []
                    for nm in out_names:
                        nm_norm = _normalize_out_name(nm)
                        if nm in d:
                            out.append(d[nm])
                        elif nm_norm in norm_map:
                            out.append(norm_map[nm_norm])
                        else:
                            out.append(np.ones((fallback_len,), dtype=np.float32))
                    return out

                do_positional_retry = False
                try:
                    do_positional_retry = isinstance(fit_err, KeyError) and bool(getattr(fit_err, 'args', None)) and fit_err.args[0] == 0
                except Exception:
                    do_positional_retry = False

                if do_positional_retry and isinstance(y_train, dict) and hasattr(self.model, 'output_names'):
                    try:
                        out_names = list(self.model.output_names)
                        # V3 schemas do not have pivot_within_N; infer batch length from any target.
                        fallback_len = 0
                        try:
                            for _v in y_train.values():
                                arr = np.asarray(_v)
                                if arr.ndim >= 1 and arr.shape[0] is not None:
                                    fallback_len = int(arr.shape[0])
                                    break
                        except Exception:
                            fallback_len = int(len(next(iter(y_train.values()), [])))

                        y_train_list = _dict_to_output_list(y_train, out_names, fallback_len)

                        # Convert validation_data y (and optional sample_weight) to lists
                        if isinstance(fit_kwargs.get('validation_data', None), (tuple, list)) and len(fit_kwargs['validation_data']) >= 2:
                            xv = fit_kwargs['validation_data'][0]
                            yv = fit_kwargs['validation_data'][1]
                            yv_list = _dict_to_output_list(yv, out_names, fallback_len)
                            if len(fit_kwargs['validation_data']) == 3:
                                swv = fit_kwargs['validation_data'][2]
                                swv_list = _dict_to_output_list(swv, out_names, fallback_len)
                                fit_kwargs['validation_data'] = (xv, yv_list, swv_list)
                            else:
                                fit_kwargs['validation_data'] = (xv, yv_list)

                        # Convert training sample_weight to list
                        if isinstance(fit_kwargs.get('sample_weight', None), dict):
                            fit_kwargs['sample_weight'] = _dict_to_output_list(fit_kwargs['sample_weight'], out_names, fallback_len)

                        # Ensure no validation_split with explicit validation_data
                        fit_kwargs['validation_split'] = 0

                        self.logger.warning("Keras KeyError:0 detected; retrying fit() with positional (list) targets/weights")
                        history = self.model.fit(X_train, y_train_list, **fit_kwargs)

                        # Restore eager state below and continue normal post-training path
                        fit_err = None
                    except Exception as _retry_err:
                        # If retry fails, continue with normal fallback below
                        self.logger.error(f"Positional retry after KeyError:0 failed: {_retry_err}")

                if fit_err is None:
                    # successful retry
                    pass
                else:
                    # Log dettagliato e fallback senza sample_weight
                    try:
                        msg = f"fit error: {type(fit_err).__name__}: {fit_err} | X_train={getattr(X_train,'shape',None)}"
                        if isinstance(y_train, dict):
                            msg += " | y_train shapes=" + ",".join([f"{k}:{np.shape(v)}" for k, v in y_train.items()])
                        else:
                            msg += f" | y_train={getattr(y_train,'shape',None)}"
                        if isinstance(validation_data, (tuple, list)) and len(validation_data) >= 2:
                            yv = validation_data[1]
                            if isinstance(yv, dict):
                                msg += " | y_val shapes=" + ",".join([f"{k}:{np.shape(v)}" for k, v in yv.items()])
                            else:
                                msg += f" | y_val={getattr(yv,'shape',None)}"
                        self.logger.error(f"Training fallito (primo tentativo) — {msg}")
                    except Exception as log_err:
                        self.logger.exception(f"Errore durante logging di fit_err: {log_err}")

                    # Rimuovi sample_weight ed eventuale sw_val per retry
                    if 'sample_weight' in fit_kwargs:
                        fit_kwargs.pop('sample_weight', None)
                    if isinstance(fit_kwargs.get('validation_data', None), (tuple, list)) and len(fit_kwargs['validation_data']) == 3:
                        xvv, yvv, _sw = fit_kwargs['validation_data']
                        fit_kwargs['validation_data'] = (xvv, yvv)
                    # Forza validation_split=0 se c'è già validation_data
                    fit_kwargs['validation_split'] = 0 if fit_kwargs.get('validation_data') is not None else self.validation_split
                    # Secondo tentativo di fit senza pesi
                    history = self.model.fit(X_train, y_train, **fit_kwargs)

            # Ripristina stato eager precedente
            try:
                if prev_eager is not None and hasattr(tf.config, 'run_functions_eagerly'):
                    tf.config.run_functions_eagerly(prev_eager)
            except Exception as eager_err:
                self.logger.exception(f"Impossibile ripristinare run_functions_eagerly: {eager_err}")
            
            self.is_trained = True
            
            # ✅ VALIDAZIONE CRITICA: Scaler e metadata DEVONO esistere per freeze
            if self.scaler is None:
                self.logger.error("❌ CRITICAL: Scaler is None dopo training - modello NON freezable!")
                raise RuntimeError("Scaler mancante dopo training - impossibile salvare modello per freeze")
            
            if not hasattr(self, 'feature_columns') or self.feature_columns is None or len(self.feature_columns) == 0:
                self.logger.error("❌ CRITICAL: feature_columns mancanti dopo training")
                raise RuntimeError("feature_columns non impostate - impossibile salvare modello per freeze")
            
            # Validazione scaler funzionante
            try:
                test_data = np.random.randn(1, len(self.feature_columns)).astype(np.float32)
                test_transform = self.scaler.transform(test_data)
                self.logger.info(f"✅ Scaler validation passed: {len(self.feature_columns)} features")
            except Exception as scaler_err:
                self.logger.error(f"❌ Scaler validation FAILED: {scaler_err}")
                raise RuntimeError(f"Scaler non valido: {scaler_err}")
            
            if not hasattr(self, 'feature_columns') or self.feature_columns is None or len(self.feature_columns) == 0:
                self.logger.warning("⚠️ feature_columns vuoto dopo training - controllo se già disponibile nei metadati...")
                # Disabilita il controllo critico per ora
                self.logger.info("ℹ️ Feature columns check temporaneamente disabilitato - verifica salvataggio metadati")
            
            # Log stato scaler e feature_columns
            scaler_status = "fitted" if self.scaler is not None else "None"
            features_count = len(self.feature_columns) if hasattr(self, 'feature_columns') and self.feature_columns is not None else 0
            self.logger.info(f"✅ POST-TRAINING: scaler={scaler_status}, feature_columns={features_count} cols")
            
            # Aggiorna model_meta.json dopo training successful
            self.update_model_meta()
            # Dopo training, prova a salvare il modello finale (inclusi scaler e metadata)
            try:
                final_path = None
                try:
                    final_path = self.checkpoint_cfg.get('final_model_path') if isinstance(self.checkpoint_cfg, dict) else None
                except Exception:
                    final_path = None
                if not final_path:
                    final_path = os.path.join('models', 'lstm', 'lstm')
                saved = False
                try:
                    saved = self.save_model(final_path)
                except Exception as _sse:
                    self.logger.warning(f"Errore salvataggio modello finale: {_sse}")
                    saved = False
                if not saved:
                    self.logger.warning(f"Salvataggio finale modello LSTM non riuscito per path {final_path}. Verificare scaler e feature_columns.")

            except Exception:
                pass

            try:
                seed = 42
                if self.config is not None:
                    if hasattr(self.config, 'get'):
                        try:
                            seed = int(self.config.get('runtime.seed', seed) or seed)
                        except Exception:
                            pass
                    if hasattr(self.config, 'config'):
                        cfg_dict = getattr(self.config, 'config', {}) or {}
                        seed = int((cfg_dict.get('runtime') or {}).get('seed', seed) or seed)
                    elif isinstance(self.config, dict):
                        seed = int((self.config.get('runtime') or {}).get('seed', seed) or seed)
                self.logger.info(f"Training LSTM completato (seed={seed}, deterministic ops attivati se supportati)")
            except Exception:
                self.logger.info("Training LSTM completato (deterministic ops attivati se supportati)")
            if self.checkpoint_cfg.get("enabled"):
                self.logger.info("Checkpoint attivato: potrebbe essere stato salvato il best model.")
            
            return history.history
            
        except Exception as e:
            self.logger.error(f"Errore nel training: {e}")
            return {}
    
    def predict(self, X: np.ndarray) -> np.ndarray:
        """
        Effettua predizioni
        
        Args:
            X: Sequenze input
            
        Returns:
            Array predizioni
        """
        try:
            if not self.is_trained or self.model is None:
                self.logger.error("Modello non addestrato")
                return np.array([])
            
            if len(X) == 0:
                return np.array([])
            
            predictions = self.model.predict(X, verbose=0)
            # Multitask: ritorna prima testa (pivot probability) se multi-output
            if isinstance(predictions, list):
                return predictions[0].flatten()
            return predictions.flatten()
            
        except Exception as e:
            self.logger.error(f"Errore nelle predizioni: {e}")
            return np.array([])

    def predict_dataframe(self, df: pd.DataFrame, return_all_heads: bool = False) -> np.ndarray:
        """Effettua predizioni allineate al dataframe completo usando finestre scorrevoli.

        Restituisce un array lungo quanto df con NaN nelle prime sequence_length righe
        (finestra iniziale insufficiente) e valori previsti nel resto.

        Gestisce automaticamente:
        - Coercizione colonne non numeriche (label -> mapping BUY=1, SELL=-1, altri=0)
        - Allineamento feature_columns salvate a runtime (ignora feature mancanti)
        - Multi-task: prende sempre il primo output (coerente con predict()) se return_all_heads=False
        
        Args:
            df: DataFrame with input data
            return_all_heads: If True, returns dict with all 4 head outputs for multi-task model.
                             If False, returns only pivot_within_N probabilities (backward compatible)
        
        Returns:
            If return_all_heads=False: np.ndarray of shape (len(df),) with pivot probabilities
            If return_all_heads=True: dict with keys:
                - 'pivot_within_N': np.ndarray of shape (len(df),) - pivot probabilities
                - 'pivot_direction': np.ndarray of shape (len(df),) - argmax direction (0=NONE, 1=MIN, 2=MAX)
                - 'pivot_direction_probs': np.ndarray of shape (len(df), 3) - direction probabilities
                - 'pivot_type_minmax': np.ndarray of shape (len(df),) - type predictions (0=MIN, 1=MAX)
                - 'pivot_timing_offset': np.ndarray of shape (len(df),) - timing predictions
        """
        try:
            if df is None or len(df) == 0:
                return np.array([])
            if (not self.is_trained) or self.model is None or not self.feature_columns:
                self.logger.warning("predict_dataframe: modello non pronto (is_trained/feature_columns mancanti)")
                return np.full(len(df), np.nan)
            # IMPORTANT: keep the exact training-time feature order.
            # Using .values drops feature names and can silently mis-order columns, which changes
            # scaling (and therefore predictions) without an error.
            feats = list(self.feature_columns or [])
            if len(feats) < 3:
                self.logger.warning(f"predict_dataframe: feature insufficienti nel model metadata: {feats}")
                return np.full(len(df), np.nan)
            # Reindex keeps order and inserts missing columns as NaN (then we fill).
            work = df.reindex(columns=feats).copy()
            # Coercizione non numerici
            for c in feats:
                if not pd.api.types.is_numeric_dtype(work[c]):
                    if c == 'label':
                        work[c] = work[c].map({'BUY': 1, 'SELL': -1}).fillna(0)
                    else:
                        work[c] = pd.to_numeric(work[c], errors='coerce')
            work = work.replace([np.inf, -np.inf], np.nan)
            # Fill missing values deterministically.
            # ffill/bfill preserves continuity; fallback to 0 for columns still fully NaN.
            work = work.ffill().bfill()
            try:
                if work.isna().any().any():
                    work = work.fillna(0.0)
            except Exception:
                pass
            # Fail-fast: do not allow a silent quick-fit of the scaler here.
            if self.scaler is None:
                self.logger.error("predict_dataframe: scaler assente - aborting (missing fitted scaler). Avoiding silent quick-fit fallback.")
                raise RuntimeError("Scaler not initialized for LSTM model. Model metadata must include a fitted scaler before prediction.")
            try:
                # Prefer DataFrame input to preserve feature names and enforce correct ordering.
                # If scaler was fitted with names, sklearn will validate compatibility.
                feat_arr = self.scaler.transform(work)
            except Exception as se:
                # Fallback: attempt to align to scaler.feature_names_in_ if available.
                try:
                    fn = list(getattr(self.scaler, 'feature_names_in_', []) or [])
                    if fn:
                        work2 = work.reindex(columns=fn)
                        work2 = work2.ffill().bfill().fillna(0.0)
                        feat_arr = self.scaler.transform(work2)
                    else:
                        raise se
                except Exception:
                    self.logger.error(f"predict_dataframe: scaler.transform fallita: {se}")
                    return np.full(len(df), np.nan)
            seq = self.sequence_length
            if len(feat_arr) <= seq:
                return np.full(len(df), np.nan)
            # 🔧 FIX: Costruzione batch sliding windows - uso manual method più robusto
            n_windows = len(feat_arr) - seq + 1
            if n_windows <= 0:
                self.logger.warning(f"Finestre insufficienti: feat_arr={feat_arr.shape}, seq={seq}, n_windows={n_windows}")
                return np.full(len(df), np.nan)
            
            # 🔧 BATCH PREDICTION per evitare OOM (max 8k finestre per volta)
            batch_size = 8192
            n_batches = (n_windows + batch_size - 1) // batch_size
            
            # Check if multi-task model
            output_names = list(getattr(self.model, 'output_names', []) or [])
            n_out = len(getattr(self.model, 'outputs', []) or [])
            is_multitask = n_out >= 3
            # Legacy 4-head is detected by name, not by count (schema-v3 also has 3 heads)
            def _norm_out_name(nm: str) -> str:
                try:
                    return str(nm).split(':')[0].split('/')[0].strip()
                except Exception:
                    return str(nm)

            def _as_pred_map(raw_preds):
                if isinstance(raw_preds, list):
                    names = list(getattr(self.model, 'output_names', []) or [])
                    if len(names) == len(raw_preds):
                        return {_norm_out_name(n): p for n, p in zip(names, raw_preds)}
                return {}
            
            if n_windows > 50000:
                from tqdm import tqdm
                print(f"🔄 Predizioni LSTM in {n_batches} batch da max {batch_size} finestre...")
                
                if return_all_heads and is_multitask:
                    # Collect all heads
                    preds_pivot_list = []
                    preds_dir_list = []
                    preds_type_list = []
                    preds_timing_list = []
                    preds_quality_list = []
                    preds_time_bucket_list = []
                    
                    for batch_idx in tqdm(range(n_batches), desc="LSTM Batch Predict (multi-head)"):
                        start_idx = batch_idx * batch_size
                        end_idx = min(start_idx + batch_size, n_windows)
                        X_batch = np.array([feat_arr[i:i+seq] for i in range(start_idx, end_idx)])
                        preds_batch_raw = self.model.predict(X_batch, verbose=0)
                        pmap = _as_pred_map(preds_batch_raw)

                        # Schema v3: [pivot_quality_tier, pivot_time_bucket, direction_dual, pivot_within_N]
                        if 'pivot_quality_tier' in pmap and 'direction_dual' in pmap:
                            q = np.asarray(pmap['pivot_quality_tier'])
                            d = np.asarray(pmap.get('direction_dual'))
                            t = np.asarray(pmap.get('pivot_time_bucket')) if 'pivot_time_bucket' in pmap else None
                            # 2026-08-07 — si usa la HEAD VERA quando c'e'.
                            # Prima si derivava sempre `1 - P(tier==0)`: una quantita'
                            # che porta il nome di una probabilita' di pivot senza
                            # esserlo, ed e' la causa misurata della calibrazione
                            # fallita (skill negativo 8/8, ECE fino a 0,64).
                            # Nessun fallback silenzioso: se la head manca ed e' un
                            # modello schema-v3 nuovo, e' un errore, non una derivazione.
                            if 'pivot_within_N' in pmap:
                                pivot_prob = np.asarray(pmap['pivot_within_N']).reshape(-1)
                            else:
                                # modello v3 LEGACY, allenato prima del 2026-08-07:
                                # non ha la head. Si dichiara, non si nasconde.
                                if not getattr(self, '_warned_derived_pivot', False):
                                    self.logger.warning(
                                        "⚠️  modello v3 LEGACY senza head `pivot_within_N`: "
                                        "`lstm_pivot_prob` viene DERIVATA come 1-P(tier0). "
                                        "Non e' una probabilita' calibrata di pivot — "
                                        "riallenare per avere la testa vera.")
                                    self._warned_derived_pivot = True
                                pivot_prob = 1.0 - q[:, 0]
                            preds_pivot_list.append(pivot_prob.reshape(-1))
                            preds_quality_list.append(q)
                            if t is not None:
                                preds_time_bucket_list.append(t)
                            preds_dir_list.append(d)
                        # Legacy 4-head
                        elif 'pivot_within_N' in pmap and 'pivot_direction' in pmap:
                            preds_pivot_list.append(np.asarray(pmap['pivot_within_N']).reshape(-1))
                            preds_dir_list.append(np.asarray(pmap['pivot_direction']))
                            if 'pivot_type_minmax' in pmap:
                                preds_type_list.append(np.asarray(pmap['pivot_type_minmax']).reshape(-1))
                            if 'pivot_timing_offset' in pmap:
                                preds_timing_list.append(np.asarray(pmap['pivot_timing_offset']).reshape(-1))
                        # V2.0: [pivot_within_N, pivot_direction_binary, pivot_timing_offset]
                        elif 'pivot_within_N' in pmap and 'pivot_direction_binary' in pmap:
                            preds_pivot_list.append(np.asarray(pmap['pivot_within_N']).reshape(-1))
                            preds_dir_list.append(np.asarray(pmap['pivot_direction_binary']).reshape(-1))
                            if 'pivot_timing_offset' in pmap:
                                preds_timing_list.append(np.asarray(pmap['pivot_timing_offset']).reshape(-1))
                        else:
                            # Fallback to first output only
                            if isinstance(preds_batch_raw, list) and len(preds_batch_raw) > 0:
                                preds_pivot_list.append(np.asarray(preds_batch_raw[0]).reshape(-1))
                            else:
                                preds_pivot_list.append(np.asarray(preds_batch_raw).reshape(-1))
                    
                    preds_pivot = np.concatenate(preds_pivot_list) if len(preds_pivot_list) > 0 else np.array([])
                    preds_dir = None
                    if len(preds_dir_list) > 0:
                        # If direction was categorical probs, stack to (n, k)
                        if any((isinstance(x, np.ndarray) and x.ndim == 2) for x in preds_dir_list):
                            preds_dir = np.vstack([np.asarray(x) for x in preds_dir_list])
                        else:
                            preds_dir = np.concatenate([np.asarray(x).reshape(-1) for x in preds_dir_list])
                    preds_type = np.concatenate(preds_type_list) if len(preds_type_list) > 0 else None
                    preds_timing = np.concatenate(preds_timing_list) if len(preds_timing_list) > 0 else None
                    preds_quality = np.vstack(preds_quality_list) if len(preds_quality_list) > 0 else None
                    preds_time_bucket = np.vstack(preds_time_bucket_list) if len(preds_time_bucket_list) > 0 else None
                else:
                    # Backward compatible: only pivot probabilities
                    preds_list = []
                    for batch_idx in tqdm(range(n_batches), desc="LSTM Batch Predict"):
                        start_idx = batch_idx * batch_size
                        end_idx = min(start_idx + batch_size, n_windows)
                        X_batch = np.array([feat_arr[i:i+seq] for i in range(start_idx, end_idx)])
                        preds_batch_raw = self.model.predict(X_batch, verbose=0)
                        if isinstance(preds_batch_raw, list):
                            preds_batch = preds_batch_raw[0].reshape(-1)
                        else:
                            preds_batch = preds_batch_raw.reshape(-1)
                        preds_list.append(preds_batch)
                    preds_pivot = np.concatenate(preds_list)
                    preds_dir = None
                    preds_type = None
                    preds_timing = None
                    preds_quality = None
                    preds_time_bucket = None
            else:
                # Per dataset piccoli usa metodo standard
                X = np.array([feat_arr[i:i+seq] for i in range(n_windows)])
                if len(X) == 0:
                    self.logger.warning(f"Nessuna finestra generata: feat_arr={feat_arr.shape}, seq={seq}")
                    if return_all_heads:
                        return {
                            'pivot_within_N': np.full(len(df), np.nan),
                            'pivot_direction_binary': np.full(len(df), np.nan),
                            'pivot_timing_offset': np.full(len(df), np.nan)
                        }
                    return np.full(len(df), np.nan)
                
                preds_raw = self.model.predict(X, verbose=0)
                pmap = _as_pred_map(preds_raw)

                if return_all_heads and is_multitask:
                    # Schema v3
                    if 'pivot_quality_tier' in pmap and 'direction_dual' in pmap:
                        q = np.asarray(pmap['pivot_quality_tier'])
                        d = np.asarray(pmap.get('direction_dual'))
                        t = np.asarray(pmap.get('pivot_time_bucket')) if 'pivot_time_bucket' in pmap else None
                        preds_pivot = (1.0 - q[:, 0]).reshape(-1)
                        preds_quality = q
                        preds_time_bucket = t
                        preds_dir = d
                        preds_type = None
                        preds_timing = None
                    # Legacy 4-head
                    elif 'pivot_within_N' in pmap and 'pivot_direction' in pmap:
                        preds_pivot = np.asarray(pmap['pivot_within_N']).reshape(-1)
                        preds_dir = np.asarray(pmap['pivot_direction'])
                        preds_type = np.asarray(pmap.get('pivot_type_minmax')).reshape(-1) if 'pivot_type_minmax' in pmap else None
                        preds_timing = np.asarray(pmap.get('pivot_timing_offset')).reshape(-1) if 'pivot_timing_offset' in pmap else None
                        preds_quality = None
                        preds_time_bucket = None
                    # V2.0
                    elif 'pivot_within_N' in pmap and 'pivot_direction_binary' in pmap:
                        preds_pivot = np.asarray(pmap['pivot_within_N']).reshape(-1)
                        preds_dir = np.asarray(pmap['pivot_direction_binary']).reshape(-1)
                        preds_type = None
                        preds_timing = np.asarray(pmap.get('pivot_timing_offset')).reshape(-1) if 'pivot_timing_offset' in pmap else None
                        preds_quality = None
                        preds_time_bucket = None
                    else:
                        # Fallback
                        if isinstance(preds_raw, list):
                            preds_pivot = np.asarray(preds_raw[0]).reshape(-1)
                        else:
                            preds_pivot = np.asarray(preds_raw).reshape(-1)
                        preds_dir = None
                        preds_type = None
                        preds_timing = None
                        preds_quality = None
                        preds_time_bucket = None
                else:
                    # Backward compatible
                    if isinstance(preds_raw, list):
                        preds_pivot = preds_raw[0].reshape(-1)
                    else:
                        preds_pivot = preds_raw.reshape(-1)
                    preds_dir = None
                    preds_type = None
                    preds_timing = None
                    preds_quality = None
                    preds_time_bucket = None

            
            # Align predictions to dataframe length
            if return_all_heads and is_multitask and preds_dir is not None:
                out_pivot = np.full(len(df), np.nan)
                out_timing = np.full(len(df), np.nan)

                if len(preds_pivot) > 0:
                    end_idx = min(seq + len(preds_pivot), len(df))
                    out_pivot[seq:end_idx] = preds_pivot[:end_idx-seq]
                    if preds_timing is not None:
                        out_timing[seq:end_idx] = preds_timing[:end_idx-seq]

                valid_count = int((~np.isnan(out_pivot)).sum())
                self.logger.info(f"✅ LSTM predict_dataframe (multi-head): {valid_count}/{len(df)} valori generati")

                # ===== Schema v3: pivot_quality_tier/time_bucket + direction_* =====
                if isinstance(preds_dir, np.ndarray) and preds_dir.ndim == 2 and ('pivot_quality_tier' in output_names):
                        # --- Dual-sigmoid direction head: direction_dual = [BUY, SELL] ---
                    if preds_dir.shape[1] == 2 and ('direction_dual' in output_names):
                        # Pivot probability from quality tier: 1 - P(tier0)
                        buy_raw = np.asarray(preds_dir[:, 0], dtype=float)
                        sell_raw = np.asarray(preds_dir[:, 1], dtype=float)
                        buy_raw = np.clip(buy_raw, 0.0, 1.0)
                        sell_raw = np.clip(sell_raw, 0.0, 1.0)

                        denom = buy_raw + sell_raw
                        eps = 1e-9
                        buy_cond = np.where(denom > eps, buy_raw / (denom + eps), 0.5)
                        sell_cond = np.where(denom > eps, sell_raw / (denom + eps), 0.5)

                        # Action scores incorporate pivot probability mass (this is the score used for event extraction)
                        pivot_prob = preds_pivot.reshape(-1)
                        buy_score = pivot_prob * buy_cond
                        sell_score = pivot_prob * sell_cond

                        # Map BUY/SELL scores back to NEXT_MIN/NEXT_MAX probabilities for compatibility
                        action_mode = 'label'
                        try:
                            if self.config is not None:
                                if hasattr(self.config, 'get'):
                                    det = self.config.get('lstm_signal_detection', {}) or {}
                                    action_mode = str(det.get('action_mode', action_mode) or action_mode)
                                elif isinstance(self.config, dict):
                                    det = (self.config.get('lstm_signal_detection', {}) or {})
                                    action_mode = str(det.get('action_mode', action_mode) or action_mode)
                        except Exception:
                            action_mode = 'label'
                        action_mode = str(action_mode).strip().lower()

                        if action_mode == 'contrarian':
                            # CONTRARIAN: BUY implies NEXT_MAX, SELL implies NEXT_MIN
                            p_min_cond = sell_cond
                            p_max_cond = buy_cond
                            p_min = sell_score
                            p_max = buy_score
                        else:
                            # LABEL: BUY implies NEXT_MIN, SELL implies NEXT_MAX
                            p_min_cond = buy_cond
                            p_max_cond = sell_cond
                            p_min = buy_score
                            p_max = sell_score

                        p_none = (1.0 - pivot_prob)
                        probs3 = np.stack([p_none, p_min, p_max], axis=1)
                        dir_pred = np.where(p_min >= p_max, 1, 2).astype(np.int32)

                        out_dir = np.full(len(df), np.nan)
                        out_dir_probs = np.full((len(df), 3), np.nan)
                        out_action_probs = np.full((len(df), 2), np.nan)
                        out_action_cond = np.full((len(df), 2), np.nan)
                        out_dir_class_probs = np.full((len(df), 3), np.nan)
                        out_dir[seq:end_idx] = dir_pred[:end_idx-seq]
                        out_dir_probs[seq:end_idx, :] = probs3[:end_idx-seq, :]
                        out_action_probs[seq:end_idx, :] = np.stack([buy_score, sell_score], axis=1)[:end_idx-seq, :]
                        out_action_cond[seq:end_idx, :] = np.stack([buy_cond, sell_cond], axis=1)[:end_idx-seq, :]

                        # Derived direction_class_probs for downstream compatibility:
                        # [NEXT_MAX, NEXT_MIN, UNKNOWN]. Unknown mass is 0 in dual head.
                        dir_cls_probs = np.stack([
                            np.clip(p_max_cond, 0.0, 1.0),
                            np.clip(p_min_cond, 0.0, 1.0),
                            np.zeros_like(p_min_cond),
                        ], axis=1)
                        out_dir_class_probs[seq:end_idx, :] = dir_cls_probs[:end_idx-seq, :]

                        out_quality_probs = None
                        out_time_probs = None
                        if preds_quality is not None:
                            out_quality_probs = np.full((len(df), 4), np.nan)
                            out_quality_probs[seq:end_idx, :] = preds_quality[:end_idx-seq, :]
                        if preds_time_bucket is not None and getattr(preds_time_bucket, 'ndim', 0) == 2 and preds_time_bucket.shape[1] >= 2:
                            k = int(preds_time_bucket.shape[1])
                            out_time_probs = np.full((len(df), k), np.nan)
                            out_time_probs[seq:end_idx, :] = preds_time_bucket[:end_idx-seq, :]

                        out = {
                            'pivot_within_N': out_pivot,
                            # Compatibility keys expected by gold_train.py
                            'pivot_direction': out_dir,
                            'pivot_direction_probs': out_dir_probs,
                            # Dual direction exports (action space)
                            'direction_dual_probs': out_action_probs,
                            'direction_dual_cond_probs': out_action_cond,
                            # Schema-v3 quality/time
                            'pivot_quality_tier_probs': out_quality_probs,
                            'pivot_time_bucket_probs': out_time_probs,
                            # Compatibility (schema-v3 legacy exports)
                            'direction_class_probs': out_dir_class_probs,
                        }
                        if preds_timing is not None:
                            out['pivot_timing_offset'] = out_timing
                        return out

            else:
                # Backward compatible: return only pivot probabilities
                out = np.full(len(df), np.nan)
                if len(preds_pivot) > 0:
                    end_idx = min(seq + len(preds_pivot), len(df))
                    out[seq:end_idx] = preds_pivot[:end_idx-seq]
                    valid_count = int((~np.isnan(out)).sum())
                    self.logger.info(f"✅ LSTM predict_dataframe: {valid_count}/{len(df)} valori generati (seq_skip={seq})")
                else:
                    self.logger.warning(f"⚠️ LSTM predict_dataframe: 0 predizioni generate")
                return out
        except Exception as e:
            self.logger.error(f"predict_dataframe errore: {e}")
            return np.full(len(df) if df is not None else 0, np.nan)
    
    def predict_next(self, window_data: pd.DataFrame) -> float:
        """
        Predice il prossimo valore LSTM data una finestra temporale
        
        Args:
            window_data: DataFrame con finestra di input_window righe
            
        Returns:
            Valore LSTM predetto
        """
        try:
            if not self.is_trained or self.model is None:
                self.logger.error("Modello LSTM non addestrato")
                return 0.0
            
            if not self.feature_columns:
                self.logger.error("Feature columns non definite")
                return 0.0
            
            if len(window_data) != self.sequence_length:
                self.logger.error(f"Finestra incorretta: {len(window_data)} != {self.sequence_length}")
                return 0.0
            
            # Verifica presenza feature
            missing_features = [col for col in self.feature_columns if col not in window_data.columns]
            if missing_features:
                self.logger.error(f"Feature mancanti: {missing_features}")
                return 0.0
            
            # Prepara input - filtro colonne non numeriche
            try:
                feature_data = window_data[self.feature_columns]
                # Filtra colonne datetime/object per sicurezza
                numeric_cols = feature_data.select_dtypes(include=[np.number]).columns
                if len(numeric_cols) != len(self.feature_columns):
                    self.logger.warning(f"Feature non numeriche filtrate: {set(self.feature_columns) - set(numeric_cols)}")
                feature_data = feature_data[numeric_cols].values
            except Exception as e:
                self.logger.error(f"Errore preparazione feature: {e}")
                return 0.0
            
            # Normalizza
            if self.scaler is None:
                self.logger.error("Scaler non inizializzato")
                raise RuntimeError("Scaler not initialized for LSTM model. Cannot predict_next without a fitted scaler.")
            
            normalized_data = self.scaler.transform(feature_data)
            X_input = normalized_data.reshape(1, self.sequence_length, len(self.feature_columns))
            
            # Predizione
            prediction = self.model.predict(X_input, verbose=0)
            
            # Gestisci modello multi-task (prediction è lista) vs single-task
            if isinstance(prediction, list):
                # Multi-task: prendi il primo output (price prediction)
                lstm_value = prediction[0][0, 0]
            else:
                # Single-task: accesso standard
                lstm_value = prediction[0, 0]
            
            return float(lstm_value)
            
        except Exception as e:
            self.logger.error(f"Errore nella predizione LSTM: {e}")
            return 0.0
    
    def reindex_historical_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Reindicizza tutti i dati storici con valori LSTM
        Implementa la logica dal README per indicizzazione iniziale
        
        Args:
            df: DataFrame con dati storici
            
        Returns:
            DataFrame con colonna lstm_value aggiunta
        """
        try:
            if not self.is_trained:
                self.logger.error("Modello non addestrato per reindicizzazione")
                return df
            
            df_result = df.copy()
            df_result['lstm_value'] = np.nan
            
            self.logger.info(f"Avvio reindicizzazione LSTM per {len(df)} righe")
            
            # Scorri tutte le righe dello storico
            for i in range(len(df)):
                # Estrai finestra temporale
                window_start = max(0, i - self.sequence_length)
                past_window = df.iloc[window_start:i]
                
                # Se la finestra ha lunghezza corretta, calcola LSTM
                if len(past_window) == self.sequence_length:
                    lstm_value = self.predict_next(past_window)
                    df_result.at[df_result.index[i], 'lstm_value'] = lstm_value
                
                # Log progresso ogni 100 righe
                if (i + 1) % 100 == 0:
                    self.logger.info(f"Reindicizzazione progresso: {i+1}/{len(df)} righe")
            
            # Statistiche finali
            valid_predictions = df_result['lstm_value'].notna().sum()
            self.logger.info(f"Reindicizzazione completata: {valid_predictions}/{len(df)} valori LSTM calcolati")
            
            return df_result
            
        except Exception as e:
            self.logger.error(f"Errore nella reindicizzazione: {e}")
            return df
    
    def update_real_time(self, df: pd.DataFrame, new_row: Dict) -> Tuple[pd.DataFrame, float]:
        """
        Aggiornamento real-time: appende nuovo dato e calcola LSTM
        Implementa la logica dal README per aggiornamento real-time
        
        Args:
            df: DataFrame esistente
            new_row: Nuovo record da appendere
            
        Returns:
            Tuple (DataFrame aggiornato, lstm_value calcolato)
        """
        try:
            # Appende nuovo dato
            df_updated = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
            
            # Recupera finestra per LSTM
            if len(df_updated) >= self.sequence_length:
                past_window = df_updated.iloc[-self.sequence_length:]
                lstm_value = self.predict_next(past_window)
                
                # Aggiorna ultima riga con valore LSTM
                df_updated.at[df_updated.index[-1], 'lstm_value'] = lstm_value
                
                self.logger.info(f"Aggiornamento real-time: LSTM value = {lstm_value:.6f}")
            else:
                lstm_value = np.nan
                df_updated.at[df_updated.index[-1], 'lstm_value'] = lstm_value
                self.logger.warning(f"Dati insufficienti per LSTM: {len(df_updated)}/{self.sequence_length}")
            
            return df_updated, lstm_value
            
        except Exception as e:
            self.logger.error(f"Errore nell'aggiornamento real-time: {e}")
            return df, 0.0

    def predict_next_reversal_timing(self, df: pd.DataFrame, 
                                   n_periods: int = 50) -> Dict:
        """
        Predice il timing della prossima inversione
        
        Args:
            df: DataFrame con dati recenti
            n_periods: Periodi futuri da predire
            
        Returns:
            Dizionario con predizioni timing
        """
        try:
            if not self.feature_columns:
                self.logger.error("Feature columns non definite")
                return {}
            
            # Prepara ultima sequenza
            recent_data = df[self.feature_columns].tail(self.sequence_length)
            
            if len(recent_data) < self.sequence_length:
                self.logger.error(f"Dati insufficienti per predizione: {len(recent_data)}")
                return {}
            
            # Predizioni multiple usando predict_next
            predictions = []
            current_df = df.copy()
            
            for period in range(n_periods):
                # Usa predict_next per ogni step
                window = current_df[self.feature_columns].tail(self.sequence_length)
                next_value = self.predict_next(window)
                predictions.append(next_value)
                
                # Simula nuovo record per prossima predizione
                last_row = current_df.iloc[-1].copy()
                last_row['close'] = next_value  # Aggiorna prezzo con predizione
                
                # Appendi alla simulazione
                new_row_df = pd.DataFrame([last_row])
                current_df = pd.concat([current_df, new_row_df], ignore_index=True)
            
            predictions = np.array(predictions)
            
            # Trova punto di inversione
            reversal_indices = []
            for i in range(1, len(predictions)-1):
                if (predictions[i-1] < predictions[i] > predictions[i+1]) or \
                   (predictions[i-1] > predictions[i] < predictions[i+1]):
                    reversal_indices.append(i)
            
            result = {
                "predictions": predictions.tolist(),
                "reversal_periods": reversal_indices,
                "next_reversal_period": reversal_indices[0] if reversal_indices else None,
                "confidence": self._calculate_prediction_confidence(predictions)
            }
            
            self.logger.info(f"Predetto timing inversione: {result['next_reversal_period']} periodi")
            return result
            
        except Exception as e:
            self.logger.error(f"Errore nella predizione timing: {e}")
            return {}
    
    def _calculate_prediction_confidence(self, predictions: np.ndarray) -> float:
        """
        Calcola confidenza delle predizioni
        
        Args:
            predictions: Array predizioni
            
        Returns:
            Confidenza (0-1)
        """
        try:
            # Confidenza basata su consistenza del trend
            if len(predictions) < 3:
                return 0.0
            
            # Calcola variazioni consecutive
            changes = np.diff(predictions)
            
            # Consistenza direzione
            positive_changes = np.sum(changes > 0)
            negative_changes = np.sum(changes < 0)
            total_changes = len(changes)
            
            if total_changes == 0:
                return 0.0
            
            # Confidenza come massima consistenza direzionale
            max_consistent = max(positive_changes, negative_changes)
            confidence = max_consistent / total_changes
            
            return float(confidence)
            
        except Exception as e:
            self.logger.error(f"Errore nel calcolo confidenza: {e}")
            return 0.0
    
    def evaluate(self, X_test: np.ndarray, y_test, sample_weight=None) -> Dict:
        """
        Valuta le performance del modello con metriche comprehensive
        
        Args:
            X_test: Sequenze di test
            y_test: Target di test (single task array OR multitask list/tuple/dict)
            sample_weight: Optional sample weights (single array OR dict keyed by output name)
            
        Returns:
            Dizionario con metriche complete
        """
        try:
            if not self.is_trained:
                self.logger.error("Modello non addestrato")
                return {}
            
            # Import comprehensive metrics
            try:
                from algorithm.lstm.metrics_comprehensive import ComprehensiveMetrics
                use_comprehensive = True
            except ImportError:
                self.logger.warning("Comprehensive metrics not available, using basic metrics")
                use_comprehensive = False
            
            # Predizioni
            # Supporto multitask: y_test può essere list/tuple OR dict (Keras multi-output)
            multitask = isinstance(y_test, (list, tuple, dict))
            if not multitask:
                y_pred = self.predict(X_test)
                if len(y_pred) == 0:
                    return {}

                if use_comprehensive:
                    # Use comprehensive metrics for binary task
                    y_pred_binary = (y_pred > 0.5).astype(int)
                    y_test_binary = (y_test > 0.5).astype(int) if y_test.ndim == 1 else y_test
                    
                    metrics = ComprehensiveMetrics.calculate_all_metrics(
                        y_true=y_test_binary,
                        y_pred=y_pred_binary,
                        y_pred_proba=y_pred.reshape(-1, 1) if y_pred.ndim == 1 else y_pred,
                        threshold=0.5,
                        task_name="LSTM Prediction"
                    )
                else:
                    # Fallback to basic metrics
                    mae = mean_absolute_error(y_test, y_pred)
                    mse = mean_squared_error(y_test, y_pred)
                    rmse = np.sqrt(mse)
                    y_test_direction = np.sign(y_test)
                    y_pred_direction = np.sign(y_pred)
                    directional_accuracy = np.mean(y_test_direction == y_pred_direction)
                    metrics = {"mae": float(mae), "mse": float(mse), "rmse": float(rmse), "directional_accuracy": float(directional_accuracy), "samples": len(y_test)}
            else:
                # Multitask: prefer compiled Keras evaluate (supports v2 and v3 if targets match outputs)
                try:
                    y_eval = y_test
                    sw_eval = sample_weight
                    try:
                        # Some TF/Keras versions are finicky about dict-shaped y/sample_weight.
                        # Convert to lists aligned with model.output_names when possible.
                        if isinstance(y_test, dict) and hasattr(self.model, 'output_names'):
                            out_names = list(getattr(self.model, 'output_names', []) or [])
                            if out_names and all((n in y_test) for n in out_names):
                                y_eval = [y_test[n] for n in out_names]
                                if isinstance(sample_weight, dict) and all((n in sample_weight) for n in out_names):
                                    sw_eval = [sample_weight[n] for n in out_names]
                    except Exception:
                        y_eval = y_test
                        sw_eval = sample_weight
                    return self.model.evaluate(
                        X_test,
                        y_eval,
                        sample_weight=sw_eval,
                        verbose=0,
                        return_dict=True,
                    )
                except Exception as e:
                    # Fall through to legacy handlers below
                    self.logger.warning(f"Multitask evaluate (direct) failed: {e!r}")

                # V2 multitask (3 heads): rely on compiled Keras metrics (supports sample_weight masking)
                if isinstance(y_test, dict):
                    if {'pivot_within_N', 'pivot_direction_binary', 'pivot_timing_offset'}.issubset(set(y_test.keys())):
                        try:
                            return self.model.evaluate(
                                X_test,
                                {
                                    'pivot_within_N': y_test['pivot_within_N'],
                                    'pivot_direction_binary': y_test['pivot_direction_binary'],
                                    'pivot_timing_offset': y_test['pivot_timing_offset'],
                                },
                                sample_weight=sample_weight,
                                verbose=0,
                                return_dict=True,
                            )
                        except Exception as e:
                            self.logger.warning(f"V2 evaluate (dict) failed: {e!r}")
                            return {}

                    # Legacy multitask dict shape: {'pivot_within_N': ..., 'pivot_direction': ...}
                    if 'pivot_within_N' in y_test and 'pivot_direction' in y_test:
                        y_test = [y_test['pivot_within_N'], y_test['pivot_direction']]
                    else:
                        # Unknown dict shape: try single-key fallback
                        if len(y_test) == 1:
                            only_val = next(iter(y_test.values()))
                            y_pred = self.predict(X_test)
                            if len(y_pred) == 0:
                                return {}
                            if use_comprehensive:
                                y_pred_binary = (y_pred > 0.5).astype(int)
                                y_true_arr = np.asarray(only_val)
                                y_test_binary = (y_true_arr > 0.5).astype(int) if getattr(y_true_arr, 'ndim', 1) == 1 else y_true_arr
                                metrics = ComprehensiveMetrics.calculate_all_metrics(
                                    y_true=y_test_binary,
                                    y_pred=y_pred_binary,
                                    y_pred_proba=y_pred.reshape(-1, 1) if y_pred.ndim == 1 else y_pred,
                                    threshold=0.5,
                                    task_name="LSTM Prediction"
                                )
                            else:
                                mae = mean_absolute_error(only_val, y_pred)
                                mse = mean_squared_error(only_val, y_pred)
                                rmse = np.sqrt(mse)
                                y_test_direction = np.sign(only_val)
                                y_pred_direction = np.sign(y_pred)
                                directional_accuracy = np.mean(y_test_direction == y_pred_direction)
                                metrics = {"mae": float(mae), "mse": float(mse), "rmse": float(rmse), "directional_accuracy": float(directional_accuracy), "samples": len(only_val)}
                            return metrics
                        return {}

                # Legacy multitask list/tuple path (expected 2 heads: pivot + 3-class direction)
                preds = self.model.predict(X_test, verbose=0)
                if not isinstance(preds, list) or len(preds) != 2:
                    return {}
                y_pivot_true, y_dir_true = y_test[0], y_test[1]
                y_pivot_pred = preds[0].flatten()
                y_dir_pred = preds[1]  # shape (n,3)
                
                if use_comprehensive:
                    # Comprehensive metrics for multitask
                    metrics = {}
                    
                    # Pivot detection metrics
                    pivot_bin_pred = (y_pivot_pred >= 0.5).astype(int)
                    pivot_bin_true = (y_pivot_true.flatten() >= 0.5).astype(int)
                    
                    pivot_metrics = ComprehensiveMetrics.calculate_all_metrics(
                        y_true=pivot_bin_true,
                        y_pred=pivot_bin_pred,
                        y_pred_proba=y_pivot_pred.reshape(-1, 1),
                        threshold=0.5,
                        task_name="Pivot Detection"
                    )
                    
                    # Add prefix to pivot metrics
                    for k, v in pivot_metrics.items():
                        metrics[f'pivot_{k}'] = v
                    
                    # Direction metrics (masked)
                    dir_true_labels = y_dir_true.argmax(axis=1)
                    dir_pred_labels = y_dir_pred.argmax(axis=1)
                    
                    masked_metrics = ComprehensiveMetrics.calculate_masked_direction_accuracy(
                        y_true_direction=y_dir_true,
                        y_pred_direction=y_dir_pred,
                        y_true_pivot=y_pivot_true,
                        threshold=0.5
                    )
                    
                    # Add prefix to direction metrics
                    for k, v in masked_metrics.items():
                        metrics[f'direction_{k}'] = v
                    
                    # Overall samples
                    metrics['samples'] = int(len(X_test))
                    
                    # Legacy compatibility metrics
                    metrics['pivot_precision'] = metrics.get('pivot_precision', 0.0)
                    metrics['pivot_recall'] = metrics.get('pivot_recall', 0.0)
                    metrics['pivot_f1'] = metrics.get('pivot_f1', 0.0)
                    metrics['direction_accuracy'] = metrics.get('direction_masked_direction_accuracy', 0.0)
                    
                else:
                    # Fallback to basic multitask metrics
                    # Pivot classification metrics
                    pivot_bin_pred = (y_pivot_pred >= 0.5).astype(int)
                    pivot_bin_true = (y_pivot_true.flatten() >= 0.5).astype(int)
                    tp = int(((pivot_bin_pred == 1) & (pivot_bin_true == 1)).sum())
                    fp = int(((pivot_bin_pred == 1) & (pivot_bin_true == 0)).sum())
                    fn = int(((pivot_bin_pred == 0) & (pivot_bin_true == 1)).sum())
                    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
                    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
                    # Direzione: accuracy sui casi dove pivot_true=1 (exclude none class 0)
                    # y_dir onehot: [none, up, down]
                    dir_true_labels = y_dir_true.argmax(axis=1)
                    dir_pred_labels = y_dir_pred.argmax(axis=1)
                    mask_pivot_cases = dir_true_labels != 0
                    if mask_pivot_cases.any():
                        direction_accuracy = float((dir_true_labels[mask_pivot_cases] == dir_pred_labels[mask_pivot_cases]).mean())
                    else:
                        direction_accuracy = 0.0
                    metrics = {
                        'pivot_precision': float(precision),
                        'pivot_recall': float(recall),
                        'pivot_f1': float(2*precision*recall/(precision+recall)) if (precision+recall)>0 else 0.0,
                        'direction_accuracy': direction_accuracy,
                        'samples': int(len(X_test))
                    }
            
            # Logging adattivo
            if 'mae' in metrics:
                self.logger.info(f"Valutazione completata: MAE={metrics['mae']:.4f}, Acc. Dir.={metrics.get('directional_accuracy',0):.4f}")
            else:
                self.logger.info(
                    f"Valutazione multitask: pivot_P={metrics.get('pivot_precision',0):.3f} pivot_R={metrics.get('pivot_recall',0):.3f} F1={metrics.get('pivot_f1',0):.3f} dirAcc={metrics.get('direction_accuracy',0):.3f}"
                )
            
            # Add comprehensive report if available
            if use_comprehensive:
                try:
                    report = ComprehensiveMetrics.format_metrics_report(
                        {k: v for k, v in metrics.items() if not k.startswith('direction_')},
                        title="LSTM Evaluation Metrics"
                    )
                    self.logger.info(f"\n{report}")
                except Exception as e:
                    self.logger.debug(f"Failed to generate metrics report: {e}")
            
            return metrics
            
        except Exception as e:
            self.logger.error(f"Errore nella valutazione: {e}")
            return {}
    
    def _compute_fingerprint(self) -> Dict[str, Any]:
        """
        Calcola fingerprint del modello basato su config e architettura.
        
        Returns:
            Dict con fingerprint info (config hash, architecture, training params)
        """
        import hashlib
        
        fingerprint = {
            "timestamp": datetime.now().isoformat(),
            "config": {},
            "architecture": {},
            "data": {}
        }
        
        # Config fingerprint
        try:
            config_dict = {
                "sequence_length": self.sequence_length,
                "batch_size": self.batch_size,
                "epochs": self.epochs,
                "layers_config": self.layers_config,
                "validation_split": self.validation_split,
                "early_stopping": self.early_cfg,
                "checkpoint": self.checkpoint_cfg
            }
            config_str = json.dumps(config_dict, sort_keys=True)
            config_hash = hashlib.sha256(config_str.encode()).hexdigest()[:16]
            fingerprint["config"] = {
                "hash": config_hash,
                "params": config_dict
            }
        except Exception as e:
            fingerprint["config"]["error"] = str(e)
        
        # Architecture fingerprint
        try:
            if self.model:
                arch_info = {
                    "total_params": int(self.model.count_params()),
                    "layers_count": len(self.model.layers),
                    "input_shape": [int(d) if d else None for d in self.model.input_shape[1:]],
                    "output_shape": [int(d) if d else None for d in self.model.output_shape[1:]] if hasattr(self.model, 'output_shape') else "multi"
                }
                fingerprint["architecture"] = arch_info
        except Exception as e:
            fingerprint["architecture"]["error"] = str(e)
        
        # Data fingerprint
        try:
            fingerprint["data"] = {
                "feature_count": len(self.feature_columns) if self.feature_columns else 0,
                "feature_columns": self.feature_columns[:10] if self.feature_columns else [],  # First 10
                "scaler_fitted": self.scaler is not None
            }
        except Exception as e:
            fingerprint["data"]["error"] = str(e)
        
        return fingerprint
    
    def save_model(
        self,
        filepath: str,
        manifest_data: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Salva il modello addestrato con manifest production-ready
        
        Args:
            filepath: Percorso base di salvataggio
            manifest_data: Dati per manifest completo (input_csv_path, df_original, 
                          rows counts, target_config, sampling_config, training_history, etc.)
            
        Returns:
            True se salvato con successo
        """
        try:
            if not self.is_trained:
                self.logger.error("❌ Modello non addestrato (is_trained=False)")
                print("[LSTM][Save] ❌ Skip: modello non addestrato (is_trained=False)")
                return False
            
            # VERIFICA CRITICA: scaler e feature_columns DEVONO esistere
            if self.scaler is None:
                self.logger.error("❌ SCALER è None - impossibile salvare modello!")
                print("[LSTM][Save] ❌ CRITICAL: scaler is None")
                return False
            
            if not self.feature_columns or len(self.feature_columns) == 0:
                self.logger.error("❌ FEATURE_COLUMNS vuoto - impossibile salvare modello!")
                print("[LSTM][Save] ❌ CRITICAL: feature_columns is empty")
                return False
            
            print(f"[LSTM][Save] ✅ Pre-check OK: scaler={type(self.scaler).__name__}, features={len(self.feature_columns)}")
            
            # Salva modello Keras (formato nativo .keras)
            base = filepath if str(filepath).endswith('_model') else f"{filepath}_model"
            model_path = f"{base}.keras"
            
            # Crea directory
            target_dir = os.path.abspath(os.path.dirname(model_path))
            os.makedirs(target_dir, exist_ok=True)
            
            # Log diagnostica
            print(f"[LSTM][Save] CWD={os.getcwd()}")
            print(f"[LSTM][Save] filepath arg={filepath}")
            print(f"[LSTM][Save] model_path(.keras)={os.path.abspath(model_path)}")
            
            # Salva modello
            self.model.save(model_path)
            
            # Verifica scaler + feature_columns
            if self.scaler is None or not self.feature_columns:
                missing = []
                if self.scaler is None: missing.append("scaler")
                if not self.feature_columns: missing.append("feature_columns")
                self.logger.error(f"Impossibile salvare: {', '.join(missing)} mancanti")
                print(f"[LSTM][Save] Abort: missing {', '.join(missing)}")
                return False

            # Salva scaler separatamente
            scaler_path = f"{filepath}_scaler.pkl"
            joblib.dump(self.scaler, scaler_path)
            print(f"[LSTM][Save] scaler saved: {os.path.abspath(scaler_path)} size={os.path.getsize(scaler_path)}")
            
            # 🔥 BUILD COMPREHENSIVE MANIFEST 🔥
            manifest_path = f"{filepath}_manifest.json"
            
            if manifest_data:
                try:
                    builder = LSTMManifestBuilder(verbose=False)
                    
                    # Input data
                    if 'input_csv_path' in manifest_data and 'df_original' in manifest_data:
                        builder.add_input_data(
                            manifest_data['input_csv_path'],
                            manifest_data['df_original']
                        )
                    
                    # Features
                    if self.feature_columns:
                        target_cols = manifest_data.get('target_columns', [])
                        builder.add_features(self.feature_columns, target_cols)
                    
                    # Data processing pipeline
                    if all(k in manifest_data for k in ['rows_before', 'rows_after_mask', 'rows_train']):
                        builder.add_data_processing(
                            rows_before=manifest_data['rows_before'],
                            rows_after_time_slice=manifest_data.get('rows_after_time_slice', manifest_data['rows_before']),
                            rows_after_dropna=manifest_data.get('rows_after_dropna', manifest_data['rows_after_mask']),
                            rows_after_mask=manifest_data['rows_after_mask'],
                            rows_train=manifest_data['rows_train'],
                            rows_val=manifest_data.get('rows_val', 0),
                            rows_test=manifest_data.get('rows_test', 0),
                            dropped_cols=manifest_data.get('dropped_cols', [])
                        )
                    
                    # Target building config
                    if 'target_config' in manifest_data:
                        tc = manifest_data['target_config']
                        builder.add_target_config(
                            pivot_lookahead_bars=tc.get('pivot_lookahead_bars', 30),
                            sequence_length=tc.get('sequence_length', self.sequence_length),
                            target_names=tc.get('target_names', []),
                            additional_params=tc.get('additional_params', {})
                        )
                    
                    # Sampling config
                    if 'sampling_config' in manifest_data:
                        sc = manifest_data['sampling_config']
                        builder.add_sampling_config(
                            oversample_factor=sc.get('oversample_factor', 1),
                            use_sample_weights=sc.get('use_sample_weights', False),
                            class_weights=sc.get('class_weights', {}),
                            pivot_rate_train=sc.get('pivot_rate_train'),
                            pivot_rate_val=sc.get('pivot_rate_val')
                        )
                    
                    # Model config
                    builder.add_model_config(
                        sequence_length=self.sequence_length,
                        units=self.units,
                        dropout=self.dropout,
                        learning_rate=self.learning_rate,
                        epochs=self.epochs,
                        batch_size=self.batch_size,
                        early_stopping=self.early_cfg
                    )
                    
                    # Training results
                    if 'training_history' in manifest_data:
                        builder.add_training_results(
                            history=manifest_data['training_history'],
                            final_metrics=manifest_data.get('final_metrics', {}),
                            training_time_seconds=manifest_data.get('training_time', 0),
                            epochs_completed=manifest_data.get('epochs_completed', 0)
                        )
                    
                    # Environment (auto-detect git, versions, etc.)
                    builder.add_environment(seed=manifest_data.get('seed'))
                    
                    # Artifacts
                    builder.add_artifacts(model_path, scaler_path, f"{filepath}_metadata.pkl")
                    
                    # Save manifest
                    builder.save(manifest_path)
                    
                    # Log summary
                    manifest = builder.get_manifest()
                    self.logger.info(f"✅ Manifest salvato: {manifest_path}")
                    self.logger.info(f"   Hash: {manifest.get('manifest_hash', 'N/A')}")
                    self.logger.info(f"   Git: {manifest.get('environment', {}).get('git_commit', 'N/A')}")
                    
                    if 'data_processing' in manifest:
                        dp = manifest['data_processing']
                        self.logger.info(f"   Rows: {dp['pipeline'][0]['rows']} → {dp['pipeline'][-1]['rows']} ({dp['pipeline'][-1]['pct']}%)")
                    
                except Exception as manifest_err:
                    self.logger.warning(f"⚠️ Manifest creation failed: {manifest_err}")
                    print(f"[LSTM][Save] Manifest error: {manifest_err}")
            
            # Salva metadata legacy (retrocompatibilità)
            try:
                multitask_check = any(out.name in ['pivot_within_N','pivot_direction'] for out in getattr(self.model, 'outputs', []) if hasattr(out,'name'))
            except Exception:
                multitask_check = len(getattr(self.model, 'outputs', [])) > 1
            
            fingerprint = self._compute_fingerprint()
            
            metadata = {
                "scaler": self.scaler,
                "feature_columns": self.feature_columns,
                "sequence_length": self.sequence_length,
                "layers_config": self.layers_config,
                "is_trained": self.is_trained,
                "early_cfg": self.early_cfg,
                "checkpoint_cfg": self.checkpoint_cfg,
                "multitask": multitask_check,
                "model_outputs": len(getattr(self.model, 'outputs', [])),
                "calibrated_thresholds": getattr(self, 'calibrated_thresholds', None),
                "calibration_report": getattr(self, 'calibration_report', None),
                "saved_timestamp": datetime.now().isoformat(),
                "fingerprint": fingerprint
            }
            
            metadata_path = f"{filepath}_metadata.pkl"
            joblib.dump(metadata, metadata_path)
            print(f"[LSTM][Save] metadata saved: {os.path.abspath(metadata_path)} size={os.path.getsize(metadata_path)}")
            
            # ✅ VERIFICA FINALE ROBUSTA - Tutti e 3 i file devono esistere
            required_files = {
                'model': model_path,
                'scaler': scaler_path,
                'metadata': metadata_path
            }
            
            all_exist = True
            for name, path in required_files.items():
                exists = os.path.exists(path)
                if exists:
                    size_kb = os.path.getsize(path) / 1024
                    print(f"[LSTM][Save] ✅ {name}: {os.path.basename(path)} ({size_kb:.1f} KB)")
                else:
                    print(f"[LSTM][Save] ❌ {name}: {os.path.basename(path)} NOT FOUND")
                    self.logger.error(f"File {name} non trovato dopo salvataggio: {path}")
                    all_exist = False
            
            if not all_exist:
                self.logger.error("❌ Salvataggio incompleto: alcuni file mancanti!")
                return False
            
            print(f"[LSTM][Save] ✅✅✅ SALVATAGGIO COMPLETO: 3/3 file verificati")
            self.logger.info(f"✅ Modello LSTM salvato completamente: {model_path}")
            return True
            
        except Exception as e:
            tb = traceback.format_exc()
            self.logger.error(f"Errore nel salvataggio: {type(e).__name__}: {e}\n{tb}")
            print(f"[LSTM][Save][ERROR] {type(e).__name__}: {e}\n{tb}")
            return False
    
    def load_model(self, filepath: str) -> bool:
        """
        Carica un modello salvato con compile=False e poi ricompila
        
        Args:
            filepath: Percorso file del modello
            
        Returns:
            True se caricato con successo
        """
        try:
            # Use resolver to find the model artifact
            from algorithm.lstm.loader import resolve_lstm_artifact
            model_path = resolve_lstm_artifact(filepath)
            
            if not model_path:
                self.logger.error(f"No LSTM artifact found for: {filepath}")
                return False
            
            # Carica con compile=False e custom_objects per masked_cat_acc
            # ✅ Define custom metric class here for loading (allineata con training)
            class MaskedCategoricalAccuracy(tf.keras.metrics.Metric):
                """Calcola accuracy solo su sample con pivot presente (MIN o MAX, non NONE)"""
                
                def __init__(self, threshold=0.05, name='masked_cat_acc', **kwargs):
                    super().__init__(name=name, **kwargs)
                    self.threshold = threshold
                    self.total_correct = self.add_weight(name='total_correct', initializer='zeros')
                    self.total_count = self.add_weight(name='total_count', initializer='zeros')
                
                def update_state(self, y_true, y_pred, sample_weight=None):
                    y_true = tf.cast(y_true, tf.float32)
                    y_pred = tf.cast(y_pred, tf.float32)
                    true_labels = tf.argmax(y_true, axis=-1)
                    pred_labels = tf.argmax(y_pred, axis=-1)
                    # ✅ FIX RESTORED from 7655491b2: mask=1 quando direction != NONE
                    mask = tf.cast(y_true[:, 0] < 0.5, tf.float32)
                    correct = tf.cast(tf.equal(true_labels, pred_labels), tf.float32)
                    self.total_correct.assign_add(tf.reduce_sum(correct * mask))
                    self.total_count.assign_add(tf.reduce_sum(mask))
                
                def result(self):
                    return tf.math.divide_no_nan(self.total_correct, self.total_count)
                
                def reset_state(self):
                    self.total_correct.assign(0.0)
                    self.total_count.assign(0.0)
                
                def get_config(self):
                    config = super().get_config()
                    config.update({'threshold': self.threshold})
                    return config
            
            custom_objects = {'MaskedCategoricalAccuracy': MaskedCategoricalAccuracy}
            self.model = tf.keras.models.load_model(model_path, compile=False, custom_objects=custom_objects)
            
            # Ricompila con optimizer e loss come da progetto
            self._recompile_model()
            
            # Carica metadati
            # ✅ FIX: If filepath is "models/lstm/lstm_model.keras", metadata is "models/lstm/lstm_model_metadata.pkl"
            base_path = filepath.replace('.keras', '').replace('.h5', '')
            metadata_path = f"{base_path}_metadata.pkl"
            if not os.path.exists(metadata_path):
                self.logger.error(
                    f"Metadata file non trovato: {metadata_path}. "
                    f"Refusing to continue without scaler/feature_columns. Re-train LSTM to regenerate metadata."
                )
                return False
            metadata = joblib.load(metadata_path)
            
            self.scaler = metadata.get("scaler")
            self.feature_columns = metadata.get("feature_columns")
            self.sequence_length = metadata.get("sequence_length", self.sequence_length)
            self.layers_config = metadata.get("layers_config", self.layers_config)
            self.early_cfg = metadata.get("early_cfg", self.early_cfg)
            self.checkpoint_cfg = metadata.get("checkpoint_cfg", self.checkpoint_cfg)
            self.calibrated_thresholds = metadata.get("calibrated_thresholds")
            self.calibration_report = metadata.get("calibration_report")
            self.is_trained = metadata["is_trained"]
            # Ricostruisci se necessario (per compat vecchia potremmo rigenerare architettura)
            if self.model is None:
                try:
                    input_shape = (self.sequence_length, len(self.feature_columns or []))
                    self.build_model(input_shape)
                except Exception:
                    pass
            
            if self.scaler is None or not self.feature_columns:
                self.logger.error("Caricamento modello incompleto: scaler o feature_columns mancanti nei metadati. Refusing to load model without preprocessing artifacts.")
                return False

            # ✅ Causality guard: refuse to load models trained with known leaky features
            try:
                from algorithm.utils.causality_guard import filter_causal_feature_columns
                causal = filter_causal_feature_columns(self.feature_columns)
                if causal.removed:
                    self.logger.error(
                        "❌ Refusing to load NON-CAUSAL LSTM model: saved feature_columns contain future/label-derived fields. "
                        "Re-train with the updated causal whitelist, or set ALLOW_NON_CAUSAL_FEATURES=1 to bypass (research only). "
                        f"Examples: {causal.removed[:15]}"
                    )
                    return False
            except Exception as e:
                # If the guard fails for any reason, do not block loading.
                self.logger.warning(f"Causality guard check skipped due to error: {e}")

            self.logger.info(f"🤖 Modello LSTM caricato e ricompilato: {model_path}")
            return True
            
        except Exception as e:
            self.logger.error(f"Errore nel caricamento: {e}")
            return False
    
    def _recompile_model(self) -> None:
        """Ricompila il modello con optimizer e loss come da progetto"""
        try:
            if self.model is None:
                return
                
            # Determina se è multitask dalle uscite del modello
            is_multitask = len(self.model.outputs) > 1
            
            if is_multitask:
                # Multitask: pivot_within_N + pivot_direction
                losses = {
                    'pivot_within_N': 'binary_crossentropy',
                    'pivot_direction': 'categorical_crossentropy'
                }
                loss_weights = {'pivot_within_N': 1.0, 'pivot_direction': 0.7}

                # Recreate the MaskedCategoricalAccuracy used at build time so that
                # model reload/recopile uses the same masking logic (pivot-present mask)
                class MaskedCategoricalAccuracy(tf.keras.metrics.Metric):
                    def __init__(self, threshold=1e-6, name='masked_cat_acc', **kwargs):
                        super().__init__(name=name, **kwargs)
                        self.threshold = threshold
                        self.total_correct = self.add_weight(name='total_correct', initializer='zeros')
                        self.total_count = self.add_weight(name='total_count', initializer='zeros')

                    def update_state(self, y_true, y_pred, sample_weight=None):
                        y_true = tf.cast(y_true, tf.float32)
                        y_pred = tf.cast(y_pred, tf.float32)
                        true_labels = tf.argmax(y_true, axis=-1)
                        pred_labels = tf.argmax(y_pred, axis=-1)
                        # mask = 1 when direction != NONE (y_true[:,0] is NONE prob)
                        mask = tf.cast(y_true[:, 0] < 0.5, tf.float32)
                        correct = tf.cast(tf.equal(true_labels, pred_labels), tf.float32)
                        self.total_correct.assign_add(tf.reduce_sum(correct * mask))
                        self.total_count.assign_add(tf.reduce_sum(mask))

                    def result(self):
                        return tf.math.divide_no_nan(self.total_correct, self.total_count)

                    def reset_state(self):
                        self.total_correct.assign(0.0)
                        self.total_count.assign(0.0)

                metrics = {
                    'pivot_within_N': tf.keras.metrics.BinaryAccuracy(name='bin_acc'),
                    'pivot_direction': [MaskedCategoricalAccuracy(name='masked_cat_acc'), tf.keras.metrics.CategoricalAccuracy(name='cat_acc')]
                }
            else:
                # Single task
                losses = 'mse'
                loss_weights = None
                metrics = [tf.keras.metrics.MeanAbsoluteError(name='mae')]
            
            # Ottimizzatore da config
            lr = 0.001
            clipn = None
            try:
                lstm_config = {}
                if self.config:
                    if hasattr(self.config, 'get_model_config'):
                        lstm_config = self.config.get_model_config("lstm") or {}
                    elif isinstance(self.config, dict):
                        lstm_config = (self.config.get('models', {}) or {}).get('lstm', {}) or {}
                lr = float(lstm_config.get('learning_rate', lr))
                clipn = lstm_config.get('clipnorm', None)
                if clipn is not None:
                    clipn = float(clipn)
            except Exception:
                pass
                
            optimizer = tf.keras.optimizers.Adam(learning_rate=lr, clipnorm=clipn) if clipn is not None else tf.keras.optimizers.Adam(learning_rate=lr)
            
            self.model.compile(
                optimizer=optimizer,
                loss=losses,
                loss_weights=loss_weights,
                metrics=metrics
            )
            
            self.logger.info(f"🔧 Modello ricompilato: multitask={is_multitask}")
            
        except Exception as e:
            self.logger.warning(f"Errore ricompilazione modello: {e}")
    
    def should_skip_training(self) -> Tuple[bool, Optional[pd.Timestamp]]:
        """Verifica se il training deve essere saltato per freeze e ritorna cutoff_ts
        
        Returns:
            Tuple (should_skip, cutoff_ts)
        """
        try:
            # Verifica freeze config
            freeze_config = self._get_freeze_config()
            if not freeze_config.get('enabled', False):
                return False, None
                
            # Verifica se "lstm" è in apply_to
            apply_to = freeze_config.get('apply_to', [])
            if 'lstm' not in apply_to:
                return False, None
                
            # Determina cutoff_ts
            cutoff_ts = self._determine_cutoff_ts(freeze_config)
            if cutoff_ts is None:
                return False, None
                
            self.logger.info(f"🧊 LSTM freeze attivo: training saltato, cutoff_ts={cutoff_ts}")
            return True, cutoff_ts
            
        except Exception as e:
            self.logger.warning(f"Errore verifica freeze: {e}")
            return False, None
    
    def _get_freeze_config(self) -> Dict:
        """Ottiene la configurazione freeze"""
        try:
            if hasattr(self.config, 'get'):
                return self.config.get('freeze', {})
            elif hasattr(self.config, 'freeze'):
                return getattr(self.config, 'freeze', {})
            else:
                return {}
        except Exception:
            return {}
    
    def _determine_cutoff_ts(self, freeze_config: Dict) -> Optional[pd.Timestamp]:
        """Determina cutoff_ts da config o model_meta.lstm.trained_at"""
        try:
            tz_str = freeze_config.get('tz', 'Europe/Zurich')
            tz = pytz.timezone(tz_str)
            
            # 1. Prova config.freeze.cutoff_ts
            config_cutoff = freeze_config.get('cutoff_ts')
            if config_cutoff:
                cutoff = pd.to_datetime(config_cutoff)
                if cutoff.tzinfo is None:
                    cutoff = tz.localize(cutoff)
                else:
                    cutoff = cutoff.astimezone(tz)
                return cutoff
                
            # 2. Prova model_meta.lstm.trained_at
            meta_path = self._get_model_meta_path()
            if os.path.exists(meta_path):
                with open(meta_path, 'r') as f:
                    model_meta = json.load(f)
                    
                trained_at = model_meta.get('lstm', {}).get('trained_at')
                if trained_at:
                    cutoff = pd.to_datetime(trained_at)
                    if cutoff.tzinfo is None:
                        cutoff = tz.localize(cutoff)
                    else:
                        cutoff = cutoff.astimezone(tz)
                    return cutoff
                    
            return None
            
        except Exception as e:
            self.logger.warning(f"Errore determinazione cutoff_ts: {e}")
            return None
    
    def _get_model_meta_path(self) -> str:
        """Ottiene il path del file model_meta.json"""
        try:
            freeze_config = self._get_freeze_config()
            return freeze_config.get('model_state_path', 'state/model_meta.json')
        except Exception:
            return 'state/model_meta.json'
    
    def update_model_meta(self) -> None:
        """Aggiorna model_meta.json con timestamp di training"""
        try:
            meta_path = self._get_model_meta_path()
            os.makedirs(os.path.dirname(meta_path), exist_ok=True)
            
            # Carica existing o crea nuovo
            model_meta = {}
            if os.path.exists(meta_path):
                try:
                    with open(meta_path, 'r') as f:
                        model_meta = json.load(f)
                except Exception:
                    model_meta = {}
            
            # Aggiorna sezione LSTM
            if 'lstm' not in model_meta:
                model_meta['lstm'] = {}
                
            # Timestamp timezone-aware
            tz_str = self._get_freeze_config().get('tz', 'Europe/Zurich')
            tz = pytz.timezone(tz_str)
            now = datetime.now(tz)
            
            model_meta['lstm']['trained_at'] = now.isoformat()
            model_meta['lstm']['version'] = getattr(self, 'model_version', '1.0.0')
            model_meta['lstm']['hash'] = self._calculate_model_hash()
            
            # Salva
            with open(meta_path, 'w') as f:
                json.dump(model_meta, f, indent=2)
                
            self.logger.info(f"📝 Model meta aggiornato: {meta_path}")
            
        except Exception as e:
            self.logger.warning(f"Errore aggiornamento model_meta: {e}")
    
    def _calculate_model_hash(self) -> str:
        """Calcola hash del modello per identificazione univoca"""
        try:
            if self.model is None:
                return "no_model"
                
            # Hash basato su architettura e pesi
            import hashlib
            
            # Config architettura
            arch_str = str({
                'layers': self.layers_config,
                'sequence_length': self.sequence_length,
                'input_shape': str(self.model.input_shape) if hasattr(self.model, 'input_shape') else None
            })
            
            # Aggiungi signature dei pesi
            weights_signature = ""
            try:
                weights = self.model.get_weights()
                weights_signature = str([w.shape for w in weights])
            except Exception:
                pass
                
            combined = arch_str + weights_signature
            return hashlib.sha256(combined.encode()).hexdigest()[:12]
            
        except Exception:
            return "hash_error"
