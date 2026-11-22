#!/usr/bin/env python3
"""
Unified Config Loader — Single Source of Truth for Prediction Engine Config
============================================================================

This module provides a single, unified way to load signal/execution config
for the PredictionEngine. It eliminates config fragmentation by enforcing:

    1. PRIMARY SOURCE: storage/runs/<active_train_id>/sweep/best_config.json
    2. FALLBACK: config/production_unified_policy.json (only if sweep not found)
    3. NO OTHER SOURCES: side_thresholds.json, regime_thresholds.json are NOT used

This ensures that live, backtest, and simulator ALL use the same config.

ARCHITECTURE:
    global_config.json → active_train_id
                              ↓
    storage/runs/<active_train_id>/sweep/best_config.json
                              ↓
    UnifiedConfigLoader.load_signal_config()
                              ↓
    PredictionEngine (same config for live/backtest/simulator)

PERCENTILE-BASED THRESHOLDS:
    To handle calibration drift between months, this module supports
    percentile-based thresholds instead of absolute values:
    
    Instead of:  piv_prob_min_buy = 0.10  (absolute)
    Use:         piv_prob_percentile_buy = 90  (top 10%)
    
    The loader computes percentile thresholds from the training data distribution.

Usage:
    from algorithm.prediction.unified_config_loader import UnifiedConfigLoader
    
    loader = UnifiedConfigLoader()
    signal_cfg, exec_cfg = loader.load_configs()
    
    # Or with percentile thresholds:
    signal_cfg, exec_cfg = loader.load_configs_with_percentiles(df_predictions)
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass
class ConfigSource:
    """Information about where config was loaded from."""
    path: Path
    source_type: str  # 'sweep_best', 'production_policy', 'fallback_default'
    train_id: Optional[str] = None
    loaded_at: str = field(default_factory=lambda: pd.Timestamp.now().isoformat())


class UnifiedConfigLoader:
    """Single Source of Truth config loader for PredictionEngine.
    
    This class enforces a strict config loading hierarchy:
    1. Active train's sweep/best_config.json (PRIMARY)
    2. config/production_unified_policy.json (FALLBACK)
    3. Built-in defaults (LAST RESORT)
    
    All other config files (side_thresholds.json, etc.) are IGNORED.
    """
    
    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = Path(project_root) if project_root else _PROJECT_ROOT
        self._cached_config: Optional[Dict[str, Any]] = None
        self._config_source: Optional[ConfigSource] = None
    
    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    
    def load_configs(self, force_reload: bool = False) -> Tuple[Any, Any]:
        """Load signal and execution configs from the single source of truth.
        
        Returns:
            Tuple of (V4PivotEventSignalConfig, V4PivotEventExecutionConfig)
        
        Raises:
            RuntimeError: If no valid config can be found
        """
        if self._cached_config is not None and not force_reload:
            return self._build_config_objects(self._cached_config)
        
        config_dict, source = self._load_raw_config()
        self._cached_config = config_dict
        self._config_source = source
        
        logger.info(f"[UnifiedConfigLoader] Loaded config from: {source.path} ({source.source_type})")
        
        return self._build_config_objects(config_dict)
    
    def load_configs_with_percentiles(
        self,
        df_predictions: pd.DataFrame,
        pivot_prob_percentile: float = 90.0,
        force_reload: bool = False,
    ) -> Tuple[Any, Any]:
        """Load configs and compute percentile-based thresholds from data.
        
        This handles calibration drift by using relative thresholds (top N%)
        instead of absolute probability values.
        
        Args:
            df_predictions: DataFrame with pivot_prob column (from LSTM predictions)
            pivot_prob_percentile: Percentile threshold (90 = top 10% events pass)
            force_reload: If True, reload config from disk
        
        Returns:
            Tuple of (V4PivotEventSignalConfig, V4PivotEventExecutionConfig)
        """
        signal_cfg, exec_cfg = self.load_configs(force_reload=force_reload)
        
        # Compute percentile-based threshold
        if 'pivot_prob' in df_predictions.columns:
            probs = df_predictions['pivot_prob'].dropna()
            if len(probs) > 0:
                percentile_threshold = np.percentile(probs, pivot_prob_percentile)
                
                logger.info(
                    f"[UnifiedConfigLoader] Percentile-based threshold: "
                    f"p{pivot_prob_percentile:.0f} = {percentile_threshold:.4f} "
                    f"(data range: {probs.min():.4f} - {probs.max():.4f}, mean: {probs.mean():.4f})"
                )
                
                # Apply percentile threshold to both sides
                signal_cfg.piv_prob_min = percentile_threshold
                if signal_cfg.piv_prob_min_buy is not None:
                    signal_cfg.piv_prob_min_buy = percentile_threshold
                if signal_cfg.piv_prob_min_sell is not None:
                    signal_cfg.piv_prob_min_sell = percentile_threshold
        
        return signal_cfg, exec_cfg
    
    def get_config_source(self) -> Optional[ConfigSource]:
        """Return information about where the config was loaded from."""
        return self._config_source
    
    def get_active_train_id(self) -> Optional[str]:
        """Return the active train ID from global_config.json."""
        config_path = self.project_root / "config" / "global_config.json"
        if not config_path.exists():
            return None
        try:
            cfg = json.loads(config_path.read_text(encoding="utf-8"))
            return cfg.get("training", {}).get("active_train_id")
        except Exception:
            return None
    
    def validate_config_consistency(self) -> Dict[str, Any]:
        """Check for config inconsistencies across different sources.
        
        Returns a diagnostic dict showing which files exist and their key values.
        """
        result = {
            "active_train_id": self.get_active_train_id(),
            "sources_checked": [],
            "inconsistencies": [],
            "recommended_action": None,
        }
        
        # Check sweep/best_config.json
        train_id = self.get_active_train_id()
        if train_id:
            sweep_path = self.project_root / "storage" / "runs" / train_id / "sweep" / "best_config.json"
            if sweep_path.exists():
                try:
                    sweep_cfg = json.loads(sweep_path.read_text())
                    sig = sweep_cfg.get("signal_config", {})
                    result["sources_checked"].append({
                        "path": str(sweep_path),
                        "type": "sweep_best",
                        "piv_prob_min_buy": sig.get("piv_prob_min_buy"),
                        "piv_prob_min_sell": sig.get("piv_prob_min_sell"),
                    })
                except Exception as e:
                    result["sources_checked"].append({
                        "path": str(sweep_path),
                        "error": str(e),
                    })
        
        # Check production_unified_policy.json
        prod_path = self.project_root / "config" / "production_unified_policy.json"
        if prod_path.exists():
            try:
                prod_cfg = json.loads(prod_path.read_text())
                sig = prod_cfg.get("signal_config", {})
                result["sources_checked"].append({
                    "path": str(prod_path),
                    "type": "production_policy",
                    "piv_prob_min_buy": sig.get("piv_prob_min_buy"),
                    "piv_prob_min_sell": sig.get("piv_prob_min_sell"),
                })
            except Exception as e:
                result["sources_checked"].append({
                    "path": str(prod_path),
                    "error": str(e),
                })
        
        # Check side_thresholds.json (DEPRECATED but check for inconsistency)
        side_path = self.project_root / "config" / "side_thresholds.json"
        if side_path.exists():
            try:
                side_cfg = json.loads(side_path.read_text())
                thr = side_cfg.get("thresholds", {})
                result["sources_checked"].append({
                    "path": str(side_path),
                    "type": "side_thresholds_DEPRECATED",
                    "piv_prob_min_buy": thr.get("piv_prob_min_buy"),
                    "piv_prob_min_sell": thr.get("piv_prob_min_sell"),
                })
            except Exception as e:
                result["sources_checked"].append({
                    "path": str(side_path),
                    "error": str(e),
                })
        
        # Detect inconsistencies
        values = {}
        for src in result["sources_checked"]:
            if "error" in src:
                continue
            key = f"{src.get('piv_prob_min_buy')}_{src.get('piv_prob_min_sell')}"
            if key not in values:
                values[key] = []
            values[key].append(src["path"])
        
        if len(values) > 1:
            result["inconsistencies"].append(
                f"Found {len(values)} different threshold configurations across {len(result['sources_checked'])} files"
            )
            result["recommended_action"] = (
                "Run sweep and ensure production_unified_policy.json is auto-updated. "
                "Delete or archive side_thresholds.json to avoid confusion."
            )
        
        return result
    
    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    
    def _load_raw_config(self) -> Tuple[Dict[str, Any], ConfigSource]:
        """Load config dict from the hierarchy of sources."""
        
        # 1. Try active train's sweep/best_config.json
        train_id = self.get_active_train_id()
        if train_id:
            sweep_path = self.project_root / "storage" / "runs" / train_id / "sweep" / "best_config.json"
            if sweep_path.exists():
                try:
                    cfg = json.loads(sweep_path.read_text(encoding="utf-8"))
                    return cfg, ConfigSource(
                        path=sweep_path,
                        source_type="sweep_best",
                        train_id=train_id,
                    )
                except Exception as e:
                    logger.warning(f"[UnifiedConfigLoader] Failed to load sweep config: {e}")
        
        # 2. Fallback to production_unified_policy.json
        prod_path = self.project_root / "config" / "production_unified_policy.json"
        if prod_path.exists():
            try:
                cfg = json.loads(prod_path.read_text(encoding="utf-8"))
                return cfg, ConfigSource(
                    path=prod_path,
                    source_type="production_policy",
                    train_id=train_id,
                )
            except Exception as e:
                logger.warning(f"[UnifiedConfigLoader] Failed to load production policy: {e}")
        
        # 3. Return default config
        logger.warning("[UnifiedConfigLoader] No config found, using defaults")
        return self._get_default_config(), ConfigSource(
            path=Path("(built-in defaults)"),
            source_type="fallback_default",
        )
    
    def _get_default_config(self) -> Dict[str, Any]:
        """Return sensible default config if no files are found."""
        return {
            "engine": "v4_pivot_event",
            "signal_config": {
                "piv_prob_min": 0.12,
                "piv_prob_min_buy": 0.10,
                "piv_prob_min_sell": 0.30,
                "min_quality_tier": 1,
                "min_confidence": 0.1,
            },
            "execution_config": {
                "min_gap_bars": 60,
                "time_stop_bars": 60,
                "stop_loss_atr_mult": 1.25,
                "take_profit_atr_mult": 2.5,
            },
        }
    
    def _build_config_objects(self, config_dict: Dict[str, Any]) -> Tuple[Any, Any]:
        """Build V4PivotEventSignalConfig and V4PivotEventExecutionConfig from dict."""
        from algorithm.policy.unified_policy_v4_pivot_event import (
            V4PivotEventSignalConfig,
            V4PivotEventExecutionConfig,
        )
        
        sig_dict = config_dict.get("signal_config", {})
        exec_dict = config_dict.get("execution_config", {})
        
        signal_cfg = V4PivotEventSignalConfig.from_dict(sig_dict)
        exec_cfg = V4PivotEventExecutionConfig.from_dict(exec_dict)
        
        return signal_cfg, exec_cfg


# ---------------------------------------------------------------------------
# Module-level convenience functions
# ---------------------------------------------------------------------------

def load_unified_config() -> Tuple[Any, Any]:
    """Convenience function to load signal and execution configs.
    
    Returns:
        Tuple of (V4PivotEventSignalConfig, V4PivotEventExecutionConfig)
    """
    loader = UnifiedConfigLoader()
    return loader.load_configs()


def diagnose_config_sources() -> Dict[str, Any]:
    """Diagnose config inconsistencies across different source files.
    
    Returns:
        Diagnostic dict with sources checked and any inconsistencies found.
    """
    loader = UnifiedConfigLoader()
    return loader.validate_config_consistency()


def compute_percentile_threshold(
    df_predictions: pd.DataFrame,
    percentile: float = 90.0,
    column: str = "pivot_prob",
) -> float:
    """Compute percentile-based threshold for calibration-robust filtering.
    
    Args:
        df_predictions: DataFrame with prediction probabilities
        percentile: Percentile value (90 = top 10% pass)
        column: Column name containing probabilities
    
    Returns:
        Threshold value at the specified percentile
    """
    if column not in df_predictions.columns:
        raise ValueError(f"Column '{column}' not found in DataFrame")
    
    probs = df_predictions[column].dropna()
    if len(probs) == 0:
        raise ValueError(f"No valid values in column '{column}'")
    
    return float(np.percentile(probs, percentile))
