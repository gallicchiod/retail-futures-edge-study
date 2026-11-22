from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

from algorithm.direct.engine import DirectScoringConfig
from algorithm.execution.entry_engine_v2 import EntryEngineV2Config


def load_production_direct_config(config_path: Optional[Path] = None) -> dict:
    path = Path(config_path or Path(__file__).resolve().parents[2] / "config" / "production_direct.json")
    with path.open("r", encoding="utf-8") as f:
        cfg = json.load(f)
    if str(cfg.get("mode", "") or "").strip().lower() != "production_direct":
        raise RuntimeError(f"{path} is not a PRODUCTION_DIRECT config")
    return cfg


def load_production_direct_engine_config(config_path: Optional[Path] = None) -> DirectScoringConfig:
    return DirectScoringConfig.from_dict(load_production_direct_config(config_path))


def load_production_entry_engine_config(config_path: Optional[Path] = None) -> dict:
    path = Path(
        config_path
        or Path(__file__).resolve().parents[2] / "config" / "production_entry_engine_v1.json"
    )
    with path.open("r", encoding="utf-8") as f:
        cfg = json.load(f)
    metadata = cfg.get("metadata") if isinstance(cfg, dict) else None
    if not isinstance(cfg.get("entry_engine"), dict):
        raise RuntimeError(f"{path} has no entry_engine section")
    if isinstance(metadata, dict) and str(metadata.get("status", "") or "").strip().upper() != "PRODUCTION_FROZEN":
        raise RuntimeError(f"{path} is not a PRODUCTION_FROZEN entry engine config")
    return cfg


def load_production_entry_engine_runtime_config(config_path: Optional[Path] = None) -> EntryEngineV2Config:
    payload = load_production_entry_engine_config(config_path)
    return EntryEngineV2Config.from_dict(payload.get("entry_engine", {}))


def normalize_direct_prediction_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize a prediction dataframe for use with DirectScoringEngine.

    STRICT CAUSALITY CONTRACT
    -------------------------
    This function uses ONLY model outputs that were available at bar t:
      - lstm_buy_prob   (LSTM probability that next move is bullish)
      - lstm_sell_prob  (LSTM probability that next move is bearish)
      - confidence_score (LSTM confidence weight)

    The following are FORBIDDEN here because they encode future information:
      ❌ signal / is_event / lstm_is_event   — derived from pivot/label logic
      ❌ pivot_within_N_binary               — future pivot detection
      ❌ pivot_direction                     — future pivot direction
      ❌ direction_buy / direction_sell      — pivot-label-derived flags

    All bars are passed through. Signal selection is the job of the
    downstream selection layer (EliteSignalSelector / DirectScoringEngine
    thresholds), not this normalisation step.
    """
    if df is None or df.empty:
        return df.copy() if df is not None else pd.DataFrame()

    out = df.copy()

    if "timestamp" in out.columns:
        out["timestamp"] = pd.to_datetime(out["timestamp"], errors="coerce", utc=True)

    def _series(name: str, default: float = 0.0) -> pd.Series:
        raw = out.get(name, pd.Series(default, index=out.index))
        if isinstance(raw, pd.Series):
            return pd.to_numeric(raw, errors="coerce")
        return pd.Series(raw, index=out.index, dtype=float)

    # ── Use model outputs directly — no gating, no fallback ──────────────────
    buy_prob  = _series("lstm_buy_prob").fillna(0.0).clip(0.0, 1.0)
    sell_prob = _series("lstm_sell_prob").fillna(0.0).clip(0.0, 1.0)

    # confidence_score: use column if present, else derive from buy/sell probs
    if "confidence_score" in out.columns:
        conf = _series("confidence_score").fillna(0.0).clip(0.0, 1.0)
    else:
        conf = pd.concat([buy_prob, sell_prob], axis=1).max(axis=1).clip(0.0, 1.0)
    out["confidence_score"] = conf

    # Re-expose buy/sell probs normalised (no event gate, no pivot fallback)
    out["lstm_buy_prob"]  = buy_prob
    out["lstm_sell_prob"] = sell_prob

    return out
