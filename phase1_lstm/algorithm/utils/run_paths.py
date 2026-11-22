from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict

# ── PRODUCTION COST MODEL ─────────────────────────────────────────────────────
# Single source of truth: config/execution_config.json
# spread=0.0164% + slippage=0.01% = 0.0264% round-trip per trade
PRODUCTION_COST_PCT = 0.0264


def load_execution_cost(repo_root: Any = None) -> float:
    """Load and validate the production cost from config/execution_config.json.

    Returns cost_per_trade (0.0264).
    Raises RuntimeError if the value deviates from the production standard.
    """
    root = _repo_root(repo_root)
    cfg_path = root / "config" / "execution_config.json"
    cost: float = PRODUCTION_COST_PCT
    if cfg_path.exists():
        with open(cfg_path) as fh:
            data = json.load(fh)
        cost = float(data.get("cost_per_trade", PRODUCTION_COST_PCT))
    if abs(cost - PRODUCTION_COST_PCT) > 1e-9:
        raise RuntimeError(
            f"COST MODEL VIOLATION: execution_config.json cost_per_trade={cost} "
            f"!= production standard {PRODUCTION_COST_PCT}. "
            "Edit config/execution_config.json to correct this."
        )
    return cost


def _config_dict(config_obj: Any) -> Dict[str, Any]:
    if isinstance(config_obj, dict):
        return config_obj
    cfg = getattr(config_obj, "config", None)
    return cfg if isinstance(cfg, dict) else {}


def _repo_root(repo_root: Any = None) -> Path:
    if repo_root is not None:
        return Path(repo_root).resolve()
    return Path.cwd().resolve()


def ensure_no_deprecated_training_csv(config_obj: Any) -> None:
    cfg = _config_dict(config_obj)
    training_csv = (
        ((cfg.get("models") or {}).get("lstm_multitask") or {}).get("training_csv_file", "")
        if isinstance(cfg, dict)
        else ""
    )
    if isinstance(training_csv, str) and training_csv.strip():
        raise RuntimeError(
            "models.lstm_multitask.training_csv_file is deprecated. "
            "Use training.active_train_id only."
        )


def ensure_no_training_csv_env_override() -> None:
    env_csv = (os.getenv("LSTM_TRAINING_CSV_FILE") or os.getenv("LSTM_TRAIN_CSV") or "").strip()
    if env_csv:
        raise RuntimeError(
            "LSTM_TRAINING_CSV_FILE/LSTM_TRAIN_CSV are deprecated. "
            "Use training.active_train_id only."
        )


def resolve_active_train_id(config_obj: Any) -> str:
    cfg = _config_dict(config_obj)
    train_id = ""
    if isinstance(cfg, dict):
        train_id = str(((cfg.get("training") or {}).get("active_train_id", "")) or "").strip()
    if not train_id:
        if hasattr(config_obj, "get"):
            train_id = str(config_obj.get("training.active_train_id", "") or "").strip()
    if not train_id:
        raise RuntimeError("training.active_train_id is required.")
    if "train_" not in train_id:
        raise RuntimeError(f"Invalid training.active_train_id: {train_id!r}")
    return train_id


def resolve_run_paths(train_id: str, repo_root: Any = None) -> Dict[str, Path]:
    if not isinstance(train_id, str) or not train_id.strip():
        raise RuntimeError("training.active_train_id is required.")
    if "train_" not in train_id:
        raise RuntimeError(f"Invalid training.active_train_id: {train_id!r}")

    root = _repo_root(repo_root)
    # Per-asset run namespace (fix 2026-07-23): a hardcoded "storage/runs" made every
    # non-gold train_id that collides with a gold run silently resolve to GOLD's run —
    # SP500 LSTMs were trained on gold's 3_labels.csv. Gold: active_runs_root() ==
    # "storage/runs" → byte-identical (parity-gated).
    from algorithm.storage.artifact_resolver import active_runs_root
    run_dir = root / active_runs_root() / train_id
    labels = run_dir / "3_labels.csv"

    if not run_dir.exists():
        raise FileNotFoundError(f"Run dir not found: {run_dir}")
    if not labels.exists():
        raise FileNotFoundError(f"Missing labels: {labels}")

    return {
        "train_id": Path(train_id),
        "run_dir": run_dir,
        "labels_csv": labels,
        "config_dir": run_dir / "config",
        "model_dir": run_dir / "model",
    }


def resolve_run_paths_from_config(config_obj: Any, repo_root: Any = None) -> Dict[str, Path]:
    ensure_no_deprecated_training_csv(config_obj)
    ensure_no_training_csv_env_override()
    train_id = resolve_active_train_id(config_obj)
    return resolve_run_paths(train_id, repo_root=repo_root)
