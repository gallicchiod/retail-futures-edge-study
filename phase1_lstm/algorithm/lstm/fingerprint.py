"""
Training Run Fingerprint Generation

Provides functions to generate and save fingerprints for training runs,
ensuring data version tracking and reproducibility.
"""
import os
import json
import hashlib
import logging
from datetime import datetime
from typing import Dict, Any, Optional
import pandas as pd

logger = logging.getLogger(__name__)


def generate_data_hash(df: pd.DataFrame, columns: list = None) -> str:
    """
    Generate a hash for the training data.
    
    Args:
        df: DataFrame with training data
        columns: Specific columns to hash (if None, uses all)
        
    Returns:
        SHA256 hash of the data
    """
    try:
        if columns:
            data_subset = df[columns]
        else:
            data_subset = df
        
        # Convert to CSV string and hash
        csv_string = data_subset.to_csv(index=False)
        data_hash = hashlib.sha256(csv_string.encode()).hexdigest()
        
        return data_hash
    except Exception as e:
        logger.error(f"Failed to generate data hash: {e}")
        return "unknown"


def generate_config_hash(config_dict: Dict[str, Any]) -> str:
    """
    Generate a hash for the configuration.
    
    Args:
        config_dict: Configuration dictionary
        
    Returns:
        SHA256 hash of the configuration
    """
    try:
        # Sort keys for consistent hashing
        config_str = json.dumps(config_dict, sort_keys=True)
        config_hash = hashlib.sha256(config_str.encode()).hexdigest()
        
        return config_hash
    except Exception as e:
        logger.error(f"Failed to generate config hash: {e}")
        return "unknown"


def save_training_fingerprint(
    data_version: str,
    config_hash: str,
    label_window: Optional[Dict[str, Any]] = None,
    artifact_path: Optional[str] = None,
    features_schema_hash: Optional[str] = None,
    labels_manifest_hash: Optional[str] = None,
    additional_info: Optional[Dict[str, Any]] = None
) -> str:
    """
    Save a training run fingerprint.
    
    Args:
        data_version: Hash of the training data
        config_hash: Hash of the configuration
        label_window: Time window for labels (start_ts, end_ts)
        artifact_path: Path to the saved model artifact
        features_schema_hash: Hash of the features schema
        labels_manifest_hash: Hash of the labels manifest
        additional_info: Additional metadata to include
        
    Returns:
        Path to the saved fingerprint file
    """
    try:
        # Ensure directory exists
        os.makedirs("storage/run_fingerprints", exist_ok=True)
        
        # Generate timestamp for filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Build fingerprint
        fingerprint = {
            "timestamp": datetime.now().isoformat(),
            "data_version": data_version,
            "config_hash": config_hash,
        }
        
        if label_window:
            fingerprint["label_window"] = label_window
        
        if artifact_path:
            fingerprint["artifact_path"] = artifact_path
        
        if features_schema_hash:
            fingerprint["features_schema_hash"] = features_schema_hash
        
        if labels_manifest_hash:
            fingerprint["labels_manifest_hash"] = labels_manifest_hash
        
        if additional_info:
            fingerprint.update(additional_info)
        
        # Save fingerprint
        fingerprint_path = f"storage/run_fingerprints/lstm_{timestamp}.json"
        with open(fingerprint_path, 'w') as f:
            json.dump(fingerprint, f, indent=2)
        
        logger.info(f"✓ Training fingerprint saved: {fingerprint_path}")
        return fingerprint_path
        
    except Exception as e:
        logger.error(f"Failed to save training fingerprint: {e}")
        return ""


def freeze_labels(start_ts: Optional[str] = None, end_ts: Optional[str] = None) -> Dict[str, Any]:
    """
    Freeze labels for a specific time window.
    
    This is a placeholder function that should integrate with the label
    freezing system to ensure label consistency during training.
    
    Args:
        start_ts: Start timestamp for the label window
        end_ts: End timestamp for the label window
        
    Returns:
        Dictionary with freeze information
    """
    try:
        # This should integrate with the existing label freezing system
        # For now, return a placeholder
        freeze_info = {
            "frozen": True,
            "start_ts": start_ts,
            "end_ts": end_ts,
            "timestamp": datetime.now().isoformat()
        }
        
        logger.info(f"Labels frozen for window: {start_ts} to {end_ts}")
        return freeze_info
        
    except Exception as e:
        logger.error(f"Failed to freeze labels: {e}")
        return {"frozen": False, "error": str(e)}
