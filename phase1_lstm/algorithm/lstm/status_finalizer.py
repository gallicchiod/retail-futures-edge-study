"""
Training Status Finalization Utilities

Provides functions to properly finalize training status by writing
progress files and orchestrator status.
"""
import os
import json
import logging
from datetime import datetime
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


def finalize_lstm_training_status(
    epochs_ran: Optional[int] = None,
    final_metrics: Optional[Dict[str, Any]] = None
) -> bool:
    """
    Finalize LSTM training status by writing progress files.
    
    Writes two files:
    1. storage/runtime/progress_lstm.json - Training completion status
    2. storage/runtime/orchestrator_status.json - System idle status
    
    Args:
        epochs_ran: Number of epochs completed
        final_metrics: Final training metrics (loss, accuracy, etc.)
        
    Returns:
        True if status finalized successfully
    """
    try:
        timestamp = datetime.now().timestamp()
        
        # Ensure directory exists
        os.makedirs("storage/runtime", exist_ok=True)
        
        # 1. Write progress_lstm.json with SUCCESS state
        progress_lstm = {
            "timestamp": timestamp,
            "phase": "lstm_train",
            "step": 7,
            "total": 7,
            "progress_pct": 100.0,
            "message": "LSTM training completed",
            "state": "SUCCESS"
        }
        
        if epochs_ran is not None:
            progress_lstm["epochs_ran"] = epochs_ran
        
        if final_metrics:
            progress_lstm["metrics"] = final_metrics
        
        progress_path = "storage/runtime/progress_lstm.json"
        with open(progress_path, 'w') as f:
            json.dump(progress_lstm, f, indent=2)
        
        logger.info(f"✓ LSTM training status finalized: {progress_path}")
        
        # 2. Write orchestrator_status.json with IDLE state
        orchestrator_status = {
            "timestamp": timestamp,
            "phase": "idle",
            "step": 0,
            "total": 0,
            "progress_pct": 0.0,
            "message": "Idle",
            "state": "IDLE"
        }
        
        status_path = "storage/runtime/orchestrator_status.json"
        with open(status_path, 'w') as f:
            json.dump(orchestrator_status, f, indent=2)
        
        logger.info(f"✓ Orchestrator status set to IDLE: {status_path}")
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to finalize LSTM training status: {e}")
        return False


def update_readiness_report(lstm_ready: bool = True, gbm_ready: bool = True) -> bool:
    """
    Update the readiness report with current model status.
    
    Args:
        lstm_ready: Whether LSTM model is ready
        gbm_ready: Whether GBM model is ready
        
    Returns:
        True if report updated successfully
    """
    try:
        # Ensure directory exists
        os.makedirs("storage", exist_ok=True)
        
        readiness_report = {
            "timestamp_utc": datetime.utcnow().isoformat(),
            "model_status": {
                "lstm": lstm_ready,
                "gbm": gbm_ready
            }
        }
        
        report_path = "storage/readiness_report.json"
        with open(report_path, 'w') as f:
            json.dump(readiness_report, f, indent=2)
        
        logger.info(f"✓ Readiness report updated: {report_path}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to update readiness report: {e}")
        return False
