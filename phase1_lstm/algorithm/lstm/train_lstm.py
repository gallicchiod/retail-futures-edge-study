#!/usr/bin/env python3
"""
LSTM Training Module
Trains LSTM model on prepared dataset (features + labels)
"""
import os
import sys
import numpy as np
import pandas as pd
from pathlib import Path
from typing import Optional, Dict, Any
import logging
import json
import pickle
import hashlib
from datetime import datetime

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from config.config_manager import ConfigManager


logger = logging.getLogger(__name__)


def _drop_all_nan_columns(df: pd.DataFrame, keep: Optional[set] = None) -> pd.DataFrame:
    """Drop columns that are entirely NaN to prevent silent schema drift."""
    keep = keep or set()
    all_nan = [c for c in df.columns if c not in keep and df[c].isna().all()]
    if all_nan:
        return df.drop(columns=all_nan)
    return df


def _export_dataset_artifact(
    *,
    out_dir: Path,
    X_train: np.ndarray,
    y_train: Dict[str, np.ndarray],
    X_val: np.ndarray,
    y_val: Dict[str, np.ndarray],
    scaler: object,
    feature_cols: list,
    seq_len: int,
    val_split: float,
    df_source: pd.DataFrame,
) -> None:
    """Export a reproducible dataset pack under 3_lstm_dataset_filtered/."""
    out_dir.mkdir(parents=True, exist_ok=True)

    np.save(out_dir / 'X_train.npy', X_train)
    np.save(out_dir / 'X_val.npy', X_val)

    # Save multitask targets as separate arrays (stable, explicit)
    np.save(out_dir / 'y_pivot_train.npy', y_train['pivot_within_N'])
    np.save(out_dir / 'y_pivot_val.npy', y_val['pivot_within_N'])

    # Direction head: prefer V2.0 binary, fall back to legacy categorical
    if 'pivot_direction_binary' in y_train and 'pivot_direction_binary' in y_val:
        np.save(out_dir / 'y_dir_binary_train.npy', y_train['pivot_direction_binary'])
        np.save(out_dir / 'y_dir_binary_val.npy', y_val['pivot_direction_binary'])
    elif 'pivot_direction' in y_train and 'pivot_direction' in y_val:
        np.save(out_dir / 'y_dir_train.npy', y_train['pivot_direction'])
        np.save(out_dir / 'y_dir_val.npy', y_val['pivot_direction'])

    # Optional legacy type head
    if 'pivot_type_minmax' in y_train and 'pivot_type_minmax' in y_val:
        np.save(out_dir / 'y_type_train.npy', y_train['pivot_type_minmax'])
        np.save(out_dir / 'y_type_val.npy', y_val['pivot_type_minmax'])

    # Timing head
    if 'pivot_timing_offset' in y_train and 'pivot_timing_offset' in y_val:
        np.save(out_dir / 'y_timing_train.npy', y_train['pivot_timing_offset'])
        np.save(out_dir / 'y_timing_val.npy', y_val['pivot_timing_offset'])

    # Save scaler
    with open(out_dir / 'scaler.pkl', 'wb') as f:
        pickle.dump(scaler, f)

    # Manifest
    ts_min = str(df_source['timestamp'].min()) if 'timestamp' in df_source.columns else None
    ts_max = str(df_source['timestamp'].max()) if 'timestamp' in df_source.columns else None
    manifest = {
        'created_at': datetime.utcnow().isoformat() + 'Z',
        'sequence_length': int(seq_len),
        'val_split': float(val_split),
        'feature_cols': list(feature_cols),
        'source_rows': int(len(df_source)),
        'source_ts_min': ts_min,
        'source_ts_max': ts_max,
        'shapes': {
            'X_train': list(X_train.shape),
            'X_val': list(X_val.shape),
        },
    }
    # Lightweight hash for traceability (not huge/slow)
    try:
        manifest['source_hash16'] = hashlib.sha256(df_source.head(2000).to_string().encode()).hexdigest()[:16]
    except Exception:
        manifest['source_hash16'] = None

    with open(out_dir / 'manifest.json', 'w') as f:
        json.dump(manifest, f, indent=2)


def _train_lstm_from_df(df: pd.DataFrame,
                        config: Optional[ConfigManager] = None,
                        config_manager: Optional[ConfigManager] = None,
                        verbose: bool = True) -> Dict[str, Any]:
    """Train LSTM model from an in-memory DataFrame.

    This avoids expensive intermediate CSV serialization when the pipeline already
    has the labeled dataset loaded in memory.
    """
    import tensorflow as tf
    # FIX: Set threading BEFORE any TF operations
    # DETERMINISMO (2026-08-18, CORRETTO): 2 thread FORZATI e VERIFICATI.
    # Il difetto non era "2 thread": era "1 O 2 a seconda di cosa aveva gia'
    # toccato TF nel processo". Chiuderlo a 1 cambia l'aritmetica rispetto
    # alle catene che hanno prodotto +36,23 e +32,98 (misurato: stessa
    # ricetta, stesse label, stesso scorer -> +9,98). Fissarlo a 2 da'
    # determinismo E l'aritmetica storica.
    # Prima erano 2 dentro `except RuntimeError: pass`: il set riesce solo se
    # il contesto TF non e' ancora inizializzato, quindi il numero di thread
    # EFFETTIVO dipendeva da quali step avevano gia' toccato TF nel processo
    # (1 o 2) -> ordine di somma float diverso -> pesi diversi a parita' di
    # seme. E' il candidato n.1 della banda di 10,31 punti fra estrazioni.
    import os as _os_thr
    # 2026-08-31: default allineato a `gold_train.py` (1 = riproducibile). I due
    # default DEVONO restare uguali: quando divergevano (env 1 / API 2) il numero
    # effettivo dipendeva da chi inizializzava TF per primo — difetto chiuso il
    # 18/08 e da non ricreare. A 2 thread il training non è bit-riproducibile.
    _n_thr = int(_os_thr.environ.get("DET_THREADS", "1"))
    try:
        tf.config.threading.set_intra_op_parallelism_threads(_n_thr)
        tf.config.threading.set_inter_op_parallelism_threads(_n_thr)
    except RuntimeError:
        pass
    _intra = tf.config.threading.get_intra_op_parallelism_threads()
    _inter = tf.config.threading.get_inter_op_parallelism_threads()
    if (_intra, _inter) != (_n_thr, _n_thr):
        raise RuntimeError(
            f"thread TF non deterministici: intra={_intra} inter={_inter} "
            f"(attesi {_n_thr}/{_n_thr}, da DET_THREADS). Il contesto TF era gia' inizializzato: il training "
            f"NON e' riproducibile. Avviare il processo con TF non toccato.")

    gpus = tf.config.list_physical_devices('GPU')
    if gpus:
        try:
            for gpu in gpus:
                tf.config.experimental.set_memory_growth(gpu, True)
        except RuntimeError:
            pass

    logger = logging.getLogger(__name__)

    # Accept either `config` or legacy caller name `config_manager`
    if config is None:
        # 2026-08-08 — era `config_manager or ConfigManager()`: senza config passato
        # si allenava con la SSOT condivisa di gold spot invece che col config del
        # run. Sul percorso vero i due invocanti lo passano sempre, quindi il ramo
        # era dormiente — ma e' la stessa classe di difetto che ha fatto valutare
        # allo sweep una ricetta diversa da quella eseguita. Meglio un errore che un
        # modello allenato di nascosto sugli iperparametri di un altro asset.
        config = config_manager
    if config is None:
        raise RuntimeError(
            "train_lstm: nessun config passato. Serve il ConfigManager DEL RUN "
            "(`config=` o `config_manager=`). Nessun ripiego su ConfigManager(), "
            "che caricherebbe la config/global_config.json condivisa di gold spot.")
    lstm_cfg = config.get('models', {}).get('lstm', {})

    epochs = lstm_cfg.get('epochs', 100)
    seq_len = lstm_cfg.get('sequence_length', 60)
    batch_size = lstm_cfg.get('batch_size', 64)
    val_split = lstm_cfg.get('validation_split', 0.2)

    early_stopping_cfg = lstm_cfg.get('early_stopping', {})
    es_enabled = early_stopping_cfg.get('enabled', True)
    es_patience = early_stopping_cfg.get('patience', 15)

    if verbose:
        print(f"\n📊 Configuration:")
        print(f"   Epochs: {epochs}")
        print(f"   Sequence length: {seq_len}")
        print(f"   Batch size: {batch_size}")
        print(f"   Validation split: {val_split}")
        print(f"   Early stopping: {es_enabled} (patience={es_patience})")

    if not isinstance(df, pd.DataFrame) or df.empty:
        error_msg = "Empty DataFrame passed to LSTM training"
        logger.error(error_msg)
        if verbose:
            print(f"\n❌ {error_msg}")
        return {'success': False, 'error': error_msg}

    df = df.copy()
    if 'timestamp' in df.columns:
        try:
            df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True)
        except Exception:
            pass

    # Drop all-NaN columns to avoid confusion / feature drift
    required_keep = {
        'timestamp',
        'is_min', 'is_max',
        'pivot_within_N',
        'pivot_direction_binary',
        'pivot_timing_offset',
    }
    df = _drop_all_nan_columns(df, keep=required_keep)

    if verbose:
        print(f"✅ Loaded: {len(df):,} rows × {len(df.columns)} columns")

    # Check labels
    if 'is_min' not in df.columns or 'is_max' not in df.columns:
        error_msg = "Labels (is_min, is_max) not found in dataset"
        logger.error(error_msg)
        if verbose:
            print(f"\n❌ {error_msg}")
            print("   Run labeling first")
        return {'success': False, 'error': error_msg}

    pivots_min = df['is_min'].sum()
    pivots_max = df['is_max'].sum()
    pivots_total = pivots_min + pivots_max
    density = (pivots_total / len(df)) * 100

    if verbose:
        print(f"\n📍 Pivot Labels:")
        print(f"   MIN pivots: {int(pivots_min)}")
        print(f"   MAX pivots: {int(pivots_max)}")
        print(f"   TOTAL: {int(pivots_total)} ({density:.4f}% density)")

    if verbose:
        mt_cfg = (config.get('models', {}) or {}).get('lstm_multitask', {}) or {}
        mt_schema = str(mt_cfg.get('schema_version', mt_cfg.get('schema', 'v2')) or 'v2').lower()
        print(f"\n🎯 Starting training with LSTMOrchestrator (schema={mt_schema})...")
        print(f"{'─'*60}")

    try:
        from algorithm.lstm.lstm_orchestrator import LSTMOrchestrator

        # Sonde di diagnostica: inerti senza `DIAG_DET=1`. Separano
        # inizializzazione / dati / calcolo quando due training divergono —
        # sono lo strumento che ha localizzato il difetto del 01/09.
        from utils.diagnostica_det import attiva_se_richiesto
        attiva_se_richiesto()

        orch = LSTMOrchestrator(config_manager=config, autoload_model=False)
        trained, result_dict = orch._decide_and_train_if_needed(df, force=True)

        if not trained:
            error_msg = f"Orchestrator training failed: {result_dict.get('error', 'Unknown')}"
            logger.error(error_msg)
            if verbose:
                print(f"\n❌ {error_msg}")
                print(f"   Reason: {result_dict.get('reason', 'N/A')}")
                print(f"   Full result: {result_dict}")
            return {'success': False, 'error': error_msg, 'details': result_dict}

        history = result_dict.get('history') if isinstance(result_dict, dict) else None
        final_metrics = result_dict.get('metrics', {}) if isinstance(result_dict, dict) else {}
        diagnostics = result_dict.get('diagnostics', {}) if isinstance(result_dict, dict) else {}

        features_count = result_dict.get('features_count') if isinstance(result_dict, dict) else None

        # Some older callers wrapped history under {'history': ...}; normalize.
        if isinstance(history, dict) and isinstance(history.get('history'), dict) and not any(
            k in history for k in ('loss', 'val_loss')
        ):
            history = history.get('history')

        skipped = bool(history.get('skipped')) if isinstance(history, dict) else False
        if skipped:
            if verbose:
                print(f"\n⚠️  Training skipped or failed")
                if isinstance(history, dict) and history.get('skipped'):
                    print(f"   Reason: {history.get('reason', 'unknown')}")
            return {'success': False, 'error': 'Training skipped or failed', 'history': history or {}}

        if verbose:
            print(f"\n{'='*60}")
            print(f"✅ TRAINING COMPLETED!")
            print(f"{'='*60}")
            if isinstance(history, dict) and len(history) > 0:
                last = {k: v[-1] if isinstance(v, list) and len(v) > 0 else v
                        for k, v in history.items()}
                print(f"\n📊 Final Metrics:")
                for metric, value in sorted(last.items()):
                    if isinstance(value, (int, float)):
                        print(f"   {metric}: {value:.6f}")
            elif isinstance(final_metrics, dict) and final_metrics:
                print(f"\n📊 Final Metrics:")
                for metric, value in sorted(final_metrics.items()):
                    if isinstance(value, (int, float)):
                        print(f"   {metric}: {value:.6f}")
            model_path = lstm_cfg.get('model_path', 'models/lstm/lstm_model.keras')
            print(f"\n💾 Model saved to: {model_path}")

        return {
            'success': True,
            'history': history or {},
            'metrics': final_metrics,
            'train_samples': int(diagnostics.get('pivot_within_train_total')) if isinstance(diagnostics, dict) and diagnostics.get('pivot_within_train_total') is not None else None,
            'val_samples': int(diagnostics.get('pivot_within_val_total')) if isinstance(diagnostics, dict) and diagnostics.get('pivot_within_val_total') is not None else None,
            'epochs_run': len(history.get('loss', [])) if isinstance(history, dict) and isinstance(history.get('loss'), list) else 0,
            'features_count': int(features_count) if isinstance(features_count, (int, np.integer)) else (int(features_count) if isinstance(features_count, str) and str(features_count).isdigit() else None),
            'model_path': lstm_cfg.get('model_path', 'models/lstm/lstm_model.keras')
        }

    except Exception as e:
        error_msg = f"Error during training: {e}"
        logger.error(error_msg)
        if verbose:
            print(f"\n❌ {error_msg}")
            import traceback
            traceback.print_exc()
        return {'success': False, 'error': error_msg}


def train_lstm_from_df(df: pd.DataFrame,
                       config: Optional[ConfigManager] = None,
                       config_manager: Optional[ConfigManager] = None,
                       verbose: bool = True) -> Dict[str, Any]:
    """Public API: train LSTM from an in-memory DataFrame."""
    return _train_lstm_from_df(df=df, config=config, config_manager=config_manager, verbose=verbose)


def train_lstm_from_csv(csv_path: str, 
                        config: Optional[ConfigManager] = None,
                        config_manager: Optional[ConfigManager] = None,
                        verbose: bool = True) -> Dict[str, Any]:
    """
    Train LSTM model from prepared CSV file.
    
    Args:
        csv_path: Path to CSV with features and labels
        config: Configuration manager instance
        verbose: Enable detailed output
        
    Returns:
        Dictionary with training results and metrics
    """
    # 🔧 TensorFlow memory growth: alloca RAM progressivamente invece che tutto subito
    import tensorflow as tf
    # FIX: Set threading BEFORE any TF operations
    try:
        # DETERMINISMO (2026-08-18): 2 thread FORZATI, come il percorso principale.
        tf.config.threading.set_intra_op_parallelism_threads(2)
        tf.config.threading.set_inter_op_parallelism_threads(2)
    except RuntimeError:
        # Already initialized, skip
        pass
    
    gpus = tf.config.list_physical_devices('GPU')
    if gpus:
        try:
            for gpu in gpus:
                tf.config.experimental.set_memory_growth(gpu, True)
        except RuntimeError:
            pass
    
    logger = logging.getLogger(__name__)
    
    # Accept either `config` or legacy caller name `config_manager` (some callers pass config_manager)
    if config is None:
        # 2026-08-08 — era `config_manager or ConfigManager()`: senza config passato
        # si allenava con la SSOT condivisa di gold spot invece che col config del
        # run. Sul percorso vero i due invocanti lo passano sempre, quindi il ramo
        # era dormiente — ma e' la stessa classe di difetto che ha fatto valutare
        # allo sweep una ricetta diversa da quella eseguita. Meglio un errore che un
        # modello allenato di nascosto sugli iperparametri di un altro asset.
        config = config_manager
    if config is None:
        raise RuntimeError(
            "train_lstm: nessun config passato. Serve il ConfigManager DEL RUN "
            "(`config=` o `config_manager=`). Nessun ripiego su ConfigManager(), "
            "che caricherebbe la config/global_config.json condivisa di gold spot.")
    lstm_cfg = config.get('models', {}).get('lstm', {})
    
    epochs = lstm_cfg.get('epochs', 100)
    seq_len = lstm_cfg.get('sequence_length', 60)
    batch_size = lstm_cfg.get('batch_size', 64)
    val_split = lstm_cfg.get('validation_split', 0.2)
    
    early_stopping_cfg = lstm_cfg.get('early_stopping', {})
    es_enabled = early_stopping_cfg.get('enabled', True)
    es_patience = early_stopping_cfg.get('patience', 15)
    
    if verbose:
        print(f"\n📊 Configuration:")
        print(f"   Epochs: {epochs}")
        print(f"   Sequence length: {seq_len}")
        print(f"   Batch size: {batch_size}")
        print(f"   Validation split: {val_split}")
        print(f"   Early stopping: {es_enabled} (patience={es_patience})")
    
    # Load data
    csv_file = Path(csv_path)
    if not csv_file.exists():
        error_msg = f"CSV not found: {csv_path}"
        logger.error(error_msg)
        if verbose:
            print(f"\n❌ {error_msg}")
        return {'success': False, 'error': error_msg}
    
    if verbose:
        print(f"\n📂 Loading: {csv_path}")
    
    df = pd.read_csv(csv_path, low_memory=False)
    return _train_lstm_from_df(df=df, config=config, config_manager=config_manager, verbose=verbose)


def main():
    """Command line entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Train LSTM model on gold prediction data')
    parser.add_argument('--csv', type=str, default='gold_data.csv',
                       help='Path to CSV file with features and labels')
    parser.add_argument('--verbose', action='store_true', default=True,
                       help='Print detailed output')
    
    args = parser.parse_args()
    
    result = train_lstm_from_csv(
        csv_path=args.csv,
        verbose=args.verbose
    )
    
    sys.exit(0 if result['success'] else 1)


if __name__ == "__main__":
    main()
