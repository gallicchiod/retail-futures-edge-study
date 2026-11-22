"""DEPRECATED legacy promotion module.

This module previously promoted artifacts into ``storage/active/``.

The project now enforces a strict Single Source of Truth (SSOT):

- ``config/global_config.json → training.active_train_id`` selects the active run
- All artifacts are read from ``storage/runs/<active_train_id>/``
- Promotion is performed by ``algorithm.utils.active_artifacts.promote_run_to_active``

Any runtime use of this module is blocked to prevent silent divergence.
"""

import json
import os
import shutil
from datetime import datetime
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


def _blocked(*, fn: str) -> None:
    raise RuntimeError(
        f"❌ {fn} is DEPRECATED and blocked.\n"
        "\n"
        "SSOT no longer uses storage/active/. Use:\n"
        "  from algorithm.utils.active_artifacts import promote_run_to_active\n"
        "  promote_run_to_active(run_dir=Path('storage/runs/<train_id>'), force=True)\n"
    )


def backup_current_active(storage_path='storage/active', backup_path='storage/backups'):
    _blocked(fn='backup_current_active')
    """
    Backup current active configurations before promotion.
    
    Args:
        storage_path: Path to active storage directory
        backup_path: Path to backups directory
    
    Returns:
        backup_timestamp: Timestamp of backup
    """
    os.makedirs(backup_path, exist_ok=True)
    timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
    
    files_to_backup = [
        'best_lstm_config.json',
        'best_signals_config.json',
        'best_full_optimization.json',
        'best_lstm_model.keras'
    ]
    
    backed_up = []
    for filename in files_to_backup:
        source = os.path.join(storage_path, filename)
        if os.path.exists(source):
            dest = os.path.join(backup_path, f"{filename.replace('.json', '')}_{timestamp}.json")
            if filename.endswith('.keras'):
                dest = os.path.join(backup_path, f"best_lstm_model_{timestamp}.keras")
            shutil.copy2(source, dest)
            backed_up.append(filename)
            logger.info(f"Backed up {filename} to {dest}")
    
    return timestamp


def promote_best_to_active(best_config, storage_path='storage/active'):
    _blocked(fn='promote_best_to_active')
    """
    Promote best optimization result to storage/active/ as SSOT.
    
    Args:
        best_config: Dictionary containing:
            - oos_score: OOS score (0-100)
            - lstm_config: LSTM configuration
            - signals_config: Signals configuration
            - metrics: Dictionary of performance metrics
            - lstm_model_path: Path to trained LSTM model (optional)
        storage_path: Path to active storage directory
    
    Returns:
        success: Boolean indicating success
    """
    try:
        os.makedirs(storage_path, exist_ok=True)
        
        # Backup current active
        logger.info("Backing up current active configurations...")
        backup_timestamp = backup_current_active(storage_path)
        
        # Add metadata
        timestamp = datetime.utcnow().isoformat()
        
        # Save LSTM config
        lstm_config_with_meta = {
            **best_config.get('lstm_config', {}),
            'promoted_at': timestamp,
            'oos_score': best_config.get('oos_score', 0.0),
            'backup_timestamp': backup_timestamp
        }
        lstm_config_path = os.path.join(storage_path, 'best_lstm_config.json')
        with open(lstm_config_path, 'w') as f:
            json.dump(lstm_config_with_meta, f, indent=2)
        logger.info(f"Saved LSTM config to {lstm_config_path}")
        
        # Save signals config
        signals_config_with_meta = {
            **best_config.get('signals_config', {}),
            'promoted_at': timestamp,
            'oos_score': best_config.get('oos_score', 0.0),
            'backup_timestamp': backup_timestamp
        }
        signals_config_path = os.path.join(storage_path, 'best_signals_config.json')
        with open(signals_config_path, 'w') as f:
            json.dump(signals_config_with_meta, f, indent=2)
        logger.info(f"Saved signals config to {signals_config_path}")
        
        # Save complete optimization result
        full_result = {
            'oos_score': best_config.get('oos_score', 0.0),
            'lstm_config': best_config.get('lstm_config', {}),
            'signals_config': best_config.get('signals_config', {}),
            'metrics': best_config.get('metrics', {}),
            'promoted_at': timestamp,
            'backup_timestamp': backup_timestamp
        }
        full_result_path = os.path.join(storage_path, 'best_full_optimization.json')
        with open(full_result_path, 'w') as f:
            json.dump(full_result, f, indent=2)
        logger.info(f"Saved full optimization result to {full_result_path}")
        
        # Copy LSTM model if provided
        if 'lstm_model_path' in best_config and os.path.exists(best_config['lstm_model_path']):
            model_dest = os.path.join(storage_path, 'best_lstm_model.keras')
            shutil.copy2(best_config['lstm_model_path'], model_dest)
            logger.info(f"Copied LSTM model to {model_dest}")
        
        logger.info(f"✅ Successfully promoted best config (OOS: {best_config.get('oos_score', 0.0):.1f}) to {storage_path}")
        return True
        
    except Exception as e:
        logger.error(f"Error promoting best config: {e}")
        return False


def load_active_config(config_type='full', storage_path='storage/active'):
    _blocked(fn='load_active_config')
    """
    Load active configuration from storage/active/.
    
    Args:
        config_type: Type of config to load ('lstm', 'signals', or 'full')
        storage_path: Path to active storage directory
    
    Returns:
        config: Loaded configuration dictionary
    """
    filename_map = {
        'lstm': 'best_lstm_config.json',
        'signals': 'best_signals_config.json',
        'full': 'best_full_optimization.json'
    }
    
    filename = filename_map.get(config_type)
    if not filename:
        raise ValueError(f"Invalid config_type: {config_type}. Must be 'lstm', 'signals', or 'full'.")
    
    config_path = os.path.join(storage_path, filename)
    
    if not os.path.exists(config_path):
        logger.warning(f"Active config not found: {config_path}")
        return None
    
    with open(config_path, 'r') as f:
        config = json.load(f)
    
    logger.info(f"Loaded active {config_type} config from {config_path}")
    return config
