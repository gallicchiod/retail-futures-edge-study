"""
LSTM Model Metadata Card Management

Provides functions to save and load LSTM model metadata cards
to the models/current directory.
"""
import os
import json
import logging
from datetime import datetime
from typing import Dict, Any, Optional
import hashlib

logger = logging.getLogger(__name__)


def save_lstm_card(
    epochs_ran: int,
    training_params: Dict[str, Any],
    final_metrics: Optional[Dict[str, Any]] = None,
    artifact_path: Optional[str] = None,
    features_schema_hash: Optional[str] = None,
    labels_manifest_hash: Optional[str] = None,
    fingerprint_path: Optional[str] = None
) -> bool:
    """
    Save LSTM model metadata card to models/current/card_lstm.json
    
    Args:
        epochs_ran: Number of epochs completed
        training_params: Training parameters used
        final_metrics: Final training metrics
        artifact_path: Path to the saved model artifact
        features_schema_hash: Hash of the features schema
        labels_manifest_hash: Hash of the labels manifest
        fingerprint_path: Path to the training fingerprint file
        
    Returns:
        True if card saved successfully
    """
    try:
        # Ensure directory exists
        os.makedirs("models/current", exist_ok=True)
        
        # Build metadata card
        card = {
            "version": "1.0",
            "created_at": datetime.utcnow().isoformat(),
            "epochs_ran": epochs_ran,
            "training_params": training_params,
        }
        
        if final_metrics:
            card["metrics"] = final_metrics
        
        if artifact_path:
            card["artifact_path"] = artifact_path
        
        if features_schema_hash:
            card["features_schema_sha256"] = features_schema_hash
        
        if labels_manifest_hash:
            card["labels_manifest_sha256"] = labels_manifest_hash
        
        if fingerprint_path:
            card["fingerprint_path"] = fingerprint_path
        
        # Save card
        card_path = "models/current/card_lstm.json"
        with open(card_path, 'w') as f:
            json.dump(card, f, indent=2)
        
        logger.info(f"✓ LSTM model card saved: {card_path}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to save LSTM model card: {e}")
        return False


def load_lstm_card() -> Optional[Dict[str, Any]]:
    """
    Load LSTM model metadata card from models/current/card_lstm.json
    
    Returns:
        Dictionary with card data, or None if not found
    """
    try:
        card_path = "models/current/card_lstm.json"
        
        if not os.path.exists(card_path):
            logger.warning(f"LSTM model card not found: {card_path}")
            return None
        
        with open(card_path, 'r') as f:
            card = json.load(f)
        
        logger.info(f"✓ LSTM model card loaded: {card_path}")
        return card
        
    except Exception as e:
        logger.error(f"Failed to load LSTM model card: {e}")
        return None
