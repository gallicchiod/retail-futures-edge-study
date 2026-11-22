"""
LSTM Model Loader with Robust Artifact Resolution

Provides functions to resolve and load LSTM model artifacts with automatic
fallback to different file formats (.keras, .h5).
"""
import os
import logging
from typing import Optional, Iterable, List, Tuple

logger = logging.getLogger(__name__)


def _metadata_path_for_candidate(candidate: str) -> str:
    """Match LSTMGoldPredictor.load_model() metadata path semantics.

    load_model() derives metadata from the *filepath argument* (not the resolved artifact path):
      base_path = filepath.replace('.keras','').replace('.h5','')
      metadata  = f"{base_path}_metadata.pkl"
    """
    base = (candidate or '').replace('.keras', '').replace('.h5', '')
    return f"{base}_metadata.pkl"


def is_lstm_candidate_causal(candidate: str) -> bool:
    """Return True if candidate's saved feature_columns pass causality guard.

    If metadata is missing, returns False (cannot validate).
    Respects ALLOW_NON_CAUSAL_FEATURES=1 (guard bypass) to avoid surprising users.
    """
    try:
        meta_path = _metadata_path_for_candidate(candidate)
        if not os.path.exists(meta_path):
            return False
        import joblib
        from algorithm.utils.causality_guard import filter_causal_feature_columns

        metadata = joblib.load(meta_path)
        feat_cols = metadata.get('feature_columns') or []
        if not isinstance(feat_cols, (list, tuple)):
            return False
        causal = filter_causal_feature_columns(list(feat_cols))
        return len(causal.removed) == 0
    except Exception:
        return False


def select_best_lstm_candidate(
    candidates: Iterable[str],
    *,
    require_causal: bool = True,
) -> Optional[str]:
    """Pick the first existing candidate (optionally causal).

    Candidates are strings passed to LSTMGoldPredictor.load_model().
    """
    cand_list = [c for c in candidates if isinstance(c, str) and c.strip()]
    if not cand_list:
        return None

    existing: List[str] = []
    for c in cand_list:
        # candidate may be a base-path; resolve_lstm_artifact decides actual artifact
        if resolve_lstm_artifact(c):
            existing.append(c)

    if not existing:
        return None

    if not require_causal:
        return existing[0]

    for c in existing:
        if is_lstm_candidate_causal(c):
            return c

    # No causal candidate found
    return None


def resolve_lstm_artifact(base_path: str) -> Optional[str]:
    """
    Resolve the actual LSTM model file from a base path.
    
    ✅ FIX: If base_path already has extension (.keras/.h5), use it directly!
    Otherwise, tries multiple file extensions in order of preference:
    1. base_path (if already complete with extension)
    2. base_path + "_model.keras"
    3. base_path + ".keras"
    4. base_path + ".h5"
    
    Args:
        base_path: Base path for the model file (with or without extension)
        
    Returns:
        Full path to the existing model file, or None if not found
        
    Examples:
        >>> resolve_lstm_artifact("models/lstm/lstm_model.keras")
        "models/lstm/lstm_model.keras"  # use as-is
        >>> resolve_lstm_artifact("models/lstm/lstm_model")
        "models/lstm/lstm_model_model.keras"  # if this file exists
    """
    if not base_path:
        logger.warning("resolve_lstm_artifact called with empty base_path")
        return None
    
    # ✅ FIX: If path already complete with extension, check it first
    if base_path.endswith(('.keras', '.h5')) and os.path.exists(base_path):
        logger.info(f"✅ Resolved LSTM artifact (direct): {base_path}")
        return base_path
    
    # Try different file extensions in order of preference
    candidates = [
        f"{base_path}_model.keras",  # Current training produces this
        f"{base_path}.keras",         # Alternative keras format
        f"{base_path}.h5",            # Legacy HDF5 format
    ]
    
    for candidate in candidates:
        if os.path.exists(candidate):
            logger.info(f"Resolved LSTM artifact: {candidate}")
            return candidate
    
    # None found
    logger.warning(f"No LSTM artifact found for base_path: {base_path} (tried: {candidates})")
    return None


def resolve_lstm_metadata(base_path: str) -> Optional[str]:
    """
    Resolve the LSTM metadata file path.
    
    Args:
        base_path: Base path for the model file (without extension)
        
    Returns:
        Full path to the metadata file, or None if not found
    """
    if not base_path:
        return None
    
    metadata_path = f"{base_path}_metadata.pkl"
    
    if os.path.exists(metadata_path):
        logger.info(f"Resolved LSTM metadata: {metadata_path}")
        return metadata_path
    
    logger.warning(f"No LSTM metadata found at: {metadata_path}")
    return None
