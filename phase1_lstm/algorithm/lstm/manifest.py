"""
LSTM Training Manifest System - Production & Debug Ready

Tracks complete training provenance for:
- Reproducibility (exact input data + config → same output)
- Debugging (inspect what went wrong)
- Audit (verify training legitimacy)
- Comparison (diff between runs)
"""
import os
import json
import hashlib
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
import pandas as pd
import numpy as np


class LSTMManifestBuilder:
    """Build comprehensive LSTM training manifest"""
    
    def __init__(self, verbose: bool = True):
        self.verbose = verbose
        self.manifest = {
            "version": "2.0",
            "created_at": datetime.now().isoformat(),
            "type": "lstm_training"
        }
    
    def add_input_data(
        self,
        csv_path: str,
        df: pd.DataFrame,
        time_col: str = 'timestamp'
    ) -> 'LSTMManifestBuilder':
        """Track input data provenance"""
        
        # File metadata
        csv_path = Path(csv_path)
        file_stats = csv_path.stat() if csv_path.exists() else None
        
        # Data hash (content-based)
        data_hash = self._compute_dataframe_hash(df)
        
        # Time range
        if time_col in df.columns or (isinstance(df.index, pd.DatetimeIndex)):
            ts = df[time_col] if time_col in df.columns else pd.Series(df.index)
            time_min = ts.min()
            time_max = ts.max()
        else:
            time_min = time_max = None
        
        self.manifest['input_data'] = {
            "csv_path": str(csv_path.absolute()),
            "csv_size_bytes": file_stats.st_size if file_stats else -1,
            "csv_mtime": datetime.fromtimestamp(file_stats.st_mtime).isoformat() if file_stats else None,
            "data_hash": data_hash,
            "rows_total": len(df),
            "columns_total": len(df.columns),
            "time_range": {
                "min": time_min.isoformat() if time_min else None,
                "max": time_max.isoformat() if time_max else None,
                "duration_hours": (time_max - time_min).total_seconds() / 3600 if (time_min and time_max) else None
            },
            "memory_mb": df.memory_usage(deep=True).sum() / 1024 / 1024
        }
        
        return self
    
    def add_features(
        self,
        feature_columns: List[str],
        target_columns: Optional[List[str]] = None
    ) -> 'LSTMManifestBuilder':
        """Track feature engineering"""
        
        self.manifest['features'] = {
            "feature_columns": sorted(feature_columns),
            "feature_count": len(feature_columns),
            "target_columns": sorted(target_columns) if target_columns else [],
            "feature_hash": self._compute_list_hash(sorted(feature_columns))
        }
        
        return self
    
    def add_data_processing(
        self,
        rows_before: int,
        rows_after_time_slice: int,
        rows_after_dropna: int,
        rows_after_mask: int,
        rows_train: int,
        rows_val: int,
        rows_test: int,
        dropped_cols: Optional[List[str]] = None
    ) -> 'LSTMManifestBuilder':
        """Track data filtering/processing steps"""
        
        self.manifest['data_processing'] = {
            "pipeline": [
                {"step": "initial", "rows": rows_before, "pct": 100.0},
                {"step": "time_slice", "rows": rows_after_time_slice, "pct": round(100 * rows_after_time_slice / rows_before, 2)},
                {"step": "dropna_inf", "rows": rows_after_dropna, "pct": round(100 * rows_after_dropna / rows_before, 2)},
                {"step": "mask_filter", "rows": rows_after_mask, "pct": round(100 * rows_after_mask / rows_before, 2)}
            ],
            "dropped_rows": {
                "time_slice": rows_before - rows_after_time_slice,
                "dropna_inf": rows_after_time_slice - rows_after_dropna,
                "mask_filter": rows_after_dropna - rows_after_mask
            },
            "split": {
                "train": {"rows": rows_train, "pct": round(100 * rows_train / rows_after_mask, 2)},
                "val": {"rows": rows_val, "pct": round(100 * rows_val / rows_after_mask, 2)},
                "test": {"rows": rows_test, "pct": round(100 * rows_test / rows_after_mask, 2)}
            },
            "dropped_columns": dropped_cols if dropped_cols else []
        }
        
        return self
    
    def add_target_config(
        self,
        pivot_lookahead_bars: int,
        sequence_length: int,
        target_names: List[str],
        additional_params: Optional[Dict[str, Any]] = None
    ) -> 'LSTMManifestBuilder':
        """Track target building configuration"""
        
        config = {
            "pivot_lookahead_bars": pivot_lookahead_bars,
            "sequence_length": sequence_length,
            "target_names": target_names,
            "causal": True,  # Always causal in current implementation
            "vectorized": True  # Always vectorized
        }
        
        if additional_params:
            config.update(additional_params)
        
        self.manifest['target_config'] = config
        
        return self
    
    def add_sampling_config(
        self,
        oversample_factor: int,
        use_sample_weights: bool,
        class_weights: Optional[Dict[str, float]] = None,
        pivot_rate_train: Optional[float] = None,
        pivot_rate_val: Optional[float] = None
    ) -> 'LSTMManifestBuilder':
        """Track sampling/balancing configuration"""
        
        self.manifest['sampling'] = {
            "oversample_factor": oversample_factor,
            "use_sample_weights": use_sample_weights,
            "class_weights": class_weights if class_weights else {},
            "pivot_rates": {
                "train": round(pivot_rate_train, 4) if pivot_rate_train else None,
                "val": round(pivot_rate_val, 4) if pivot_rate_val else None
            }
        }
        
        return self
    
    def add_model_config(
        self,
        sequence_length: int,
        units: int,
        dropout: float,
        learning_rate: float,
        epochs: int,
        batch_size: int,
        early_stopping: Optional[Dict[str, Any]] = None
    ) -> 'LSTMManifestBuilder':
        """Track model architecture and training config"""
        
        self.manifest['model'] = {
            "architecture": {
                "sequence_length": sequence_length,
                "lstm_units": units,
                "dropout": dropout,
                "multitask": True  # Current implementation always multitask
            },
            "training": {
                "learning_rate": learning_rate,
                "epochs": epochs,
                "batch_size": batch_size,
                "optimizer": "adam"
            },
            "early_stopping": early_stopping if early_stopping else {}
        }
        
        return self
    
    def add_training_results(
        self,
        history: Dict[str, List[float]],
        final_metrics: Dict[str, float],
        training_time_seconds: float,
        epochs_completed: int
    ) -> 'LSTMManifestBuilder':
        """Track training results"""
        
        # Extract key metrics from history
        best_epoch = -1
        best_val_loss = float('inf')
        
        if 'val_loss' in history and history['val_loss']:
            val_losses = history['val_loss']
            best_epoch = int(np.argmin(val_losses))
            best_val_loss = float(val_losses[best_epoch])
        
        self.manifest['training_results'] = {
            "epochs_completed": epochs_completed,
            "training_time_seconds": round(training_time_seconds, 2),
            "training_time_per_epoch": round(training_time_seconds / epochs_completed, 2) if epochs_completed > 0 else 0,
            "best_epoch": best_epoch,
            "best_val_loss": round(best_val_loss, 6),
            "final_metrics": {k: round(float(v), 6) for k, v in final_metrics.items()},
            "converged": epochs_completed < self.manifest.get('model', {}).get('training', {}).get('epochs', 999)
        }
        
        return self
    
    def add_environment(
        self,
        seed: Optional[int] = None,
        git_commit: Optional[str] = None,
        python_version: Optional[str] = None,
        tf_version: Optional[str] = None
    ) -> 'LSTMManifestBuilder':
        """Track execution environment"""
        
        # Auto-detect git commit if not provided
        if git_commit is None:
            git_commit = self._get_git_commit()
        
        # Auto-detect versions if not provided
        if python_version is None:
            import sys
            python_version = sys.version.split()[0]
        
        if tf_version is None:
            import tensorflow as tf
            tf_version = tf.__version__
        
        self.manifest['environment'] = {
            "seed": seed,
            "git_commit": git_commit,
            "git_dirty": self._is_git_dirty(),
            "python_version": python_version,
            "tensorflow_version": tf_version,
            "hostname": os.environ.get('HOSTNAME', 'unknown')
        }
        
        return self
    
    def add_artifacts(
        self,
        model_path: str,
        scaler_path: str,
        metadata_path: str
    ) -> 'LSTMManifestBuilder':
        """Track saved artifacts"""
        
        def file_info(path: str) -> Dict[str, Any]:
            p = Path(path)
            if p.exists():
                stats = p.stat()
                return {
                    "path": str(p.absolute()),
                    "exists": True,
                    "size_bytes": stats.st_size,
                    "mtime": datetime.fromtimestamp(stats.st_mtime).isoformat()
                }
            else:
                return {
                    "path": str(p.absolute()),
                    "exists": False,
                    "size_bytes": -1,
                    "mtime": None
                }
        
        self.manifest['artifacts'] = {
            "model": file_info(model_path),
            "scaler": file_info(scaler_path),
            "metadata": file_info(metadata_path)
        }
        
        return self
    
    def compute_manifest_hash(self) -> str:
        """Compute hash of complete manifest for reproducibility checks"""
        
        # Serialize manifest deterministically (sorted keys)
        serialized = json.dumps(self.manifest, sort_keys=True)
        
        # Compute SHA256
        return hashlib.sha256(serialized.encode()).hexdigest()[:16]
    
    def save(self, output_path: str) -> bool:
        """Save manifest to JSON file"""
        
        # Add manifest hash before saving
        self.manifest['manifest_hash'] = self.compute_manifest_hash()
        
        try:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_path, 'w') as f:
                json.dump(self.manifest, f, indent=2)
            
            if self.verbose:
                print(f"✅ Manifest salvato: {output_path}")
                print(f"   Hash: {self.manifest['manifest_hash']}")
            
            return True
            
        except Exception as e:
            if self.verbose:
                print(f"❌ Errore salvataggio manifest: {e}")
            return False
    
    def get_manifest(self) -> Dict[str, Any]:
        """Get manifest dict"""
        return self.manifest.copy()
    
    # ==================== PRIVATE HELPERS ====================
    
    def _compute_dataframe_hash(self, df: pd.DataFrame) -> str:
        """Compute hash of DataFrame content"""
        try:
            # Hash based on values + dtypes (robust to index changes)
            content = pd.util.hash_pandas_object(df, index=False).values
            return hashlib.sha256(content.tobytes()).hexdigest()[:16]
        except Exception:
            # Fallback: hash shape + column names
            info = f"{df.shape}_{sorted(df.columns.tolist())}"
            return hashlib.sha256(info.encode()).hexdigest()[:16]
    
    def _compute_list_hash(self, items: List[str]) -> str:
        """Compute hash of sorted list"""
        content = json.dumps(sorted(items), sort_keys=True)
        return hashlib.sha256(content.encode()).hexdigest()[:16]
    
    def _get_git_commit(self) -> Optional[str]:
        """Get current git commit hash"""
        try:
            result = subprocess.run(
                ['git', 'rev-parse', 'HEAD'],
                capture_output=True,
                text=True,
                timeout=2
            )
            if result.returncode == 0:
                return result.stdout.strip()[:8]
        except Exception:
            pass
        return None
    
    def _is_git_dirty(self) -> bool:
        """Check if git working directory is dirty"""
        try:
            result = subprocess.run(
                ['git', 'diff', '--quiet'],
                capture_output=True,
                timeout=2
            )
            return result.returncode != 0
        except Exception:
            return False


def compare_manifests(manifest1: Dict[str, Any], manifest2: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare two LSTM training manifests to identify differences
    
    Returns dict with:
    - 'identical': bool
    - 'differences': list of diffs
    - 'reproducible': bool (can reproduce despite diffs)
    """
    
    diffs = []
    
    # Critical fields for reproducibility
    critical_fields = [
        ('input_data', 'data_hash'),
        ('features', 'feature_hash'),
        ('target_config', 'pivot_lookahead_bars'),
        ('target_config', 'sequence_length'),
        ('sampling', 'oversample_factor'),
        ('model', 'architecture'),
        ('environment', 'seed')
    ]
    
    # Check critical fields
    reproducible = True
    for field_path in critical_fields:
        val1 = _get_nested(manifest1, field_path)
        val2 = _get_nested(manifest2, field_path)
        
        if val1 != val2:
            diffs.append({
                "field": '.'.join(field_path),
                "manifest1": val1,
                "manifest2": val2,
                "critical": True
            })
            reproducible = False
    
    # Check non-critical but interesting fields
    interesting_fields = [
        ('input_data', 'rows_total'),
        ('data_processing', 'split'),
        ('training_results', 'final_metrics'),
        ('environment', 'git_commit')
    ]
    
    for field_path in interesting_fields:
        val1 = _get_nested(manifest1, field_path)
        val2 = _get_nested(manifest2, field_path)
        
        if val1 != val2:
            diffs.append({
                "field": '.'.join(field_path),
                "manifest1": val1,
                "manifest2": val2,
                "critical": False
            })
    
    return {
        "identical": len(diffs) == 0,
        "reproducible": reproducible,
        "differences": diffs,
        "manifest1_hash": manifest1.get('manifest_hash'),
        "manifest2_hash": manifest2.get('manifest_hash')
    }


def _get_nested(d: Dict, keys: Tuple) -> Any:
    """Get nested dict value"""
    result = d
    for key in keys:
        if isinstance(result, dict) and key in result:
            result = result[key]
        else:
            return None
    return result
