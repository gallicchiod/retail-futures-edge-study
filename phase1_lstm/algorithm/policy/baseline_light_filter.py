from __future__ import annotations

import json
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Deque, Dict, List

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class RollingPercentileGate:
    feature: str
    min_percentile: float
    window: int = 120
    min_history: int = 30
    side_aware: bool = True


@dataclass(frozen=True)
class BaselineLightFilterConfig:
    quality_threshold: float = 0.45
    gates: List[RollingPercentileGate] = field(default_factory=list)


def load_baseline_light_filter_config(
    config_path: Path | str,
) -> BaselineLightFilterConfig | None:
    path = Path(config_path)
    if not path.exists():
        return None
    bundle = json.loads(path.read_text(encoding="utf-8"))
    light_data = bundle.get("baseline_light")
    if not isinstance(light_data, dict) or not bool(light_data.get("enabled", False)):
        return None

    gates: List[RollingPercentileGate] = []
    for gate_data in light_data.get("gates", []):
        if not isinstance(gate_data, dict):
            continue
        gates.append(
            RollingPercentileGate(
                feature=str(gate_data.get("feature")),
                min_percentile=float(gate_data.get("min_percentile", 0.5)),
                window=int(gate_data.get("window", 120)),
                min_history=int(gate_data.get("min_history", 30)),
                side_aware=bool(gate_data.get("side_aware", True)),
            )
        )
    default_quality = float((bundle.get("lstm_quality") or {}).get("threshold", 0.45))
    return BaselineLightFilterConfig(
        quality_threshold=float(light_data.get("quality_threshold", default_quality)),
        gates=gates,
    )


def apply_active_baseline_post_filters(
    selected_df: pd.DataFrame,
    config_path: Path | str,
) -> pd.DataFrame:
    from algorithm.policy.selection_core import apply_quality_filter, load_quality_config_from_bundle

    out = selected_df.copy()
    close_num = pd.to_numeric(out.get("close"), errors="coerce").replace(0, np.nan)
    out["atr_pct"] = pd.to_numeric(out.get("atr"), errors="coerce").fillna(0.0) / close_num
    light_cfg = load_baseline_light_filter_config(config_path)
    quality_cfg = dict(load_quality_config_from_bundle(config_path))
    if light_cfg is not None:
        quality_cfg["threshold"] = float(light_cfg.quality_threshold)
    if quality_cfg:
        out = apply_quality_filter(out, quality_cfg)
    if light_cfg is not None and light_cfg.gates:
        out = apply_baseline_light_filter(out, light_cfg)
    return out


def _signal_side(signal_value: object) -> str:
    try:
        signal_num = int(signal_value)
    except Exception:
        return "FLAT"
    if signal_num > 0:
        return "LONG"
    if signal_num < 0:
        return "SHORT"
    return "FLAT"


def apply_baseline_light_filter(
    selected_df: pd.DataFrame,
    config: BaselineLightFilterConfig,
) -> pd.DataFrame:
    out = selected_df.copy()
    if "signal" not in out.columns:
        raise ValueError("Baseline light filter requires a `signal` column.")
    if "timestamp" in out.columns:
        out["timestamp"] = pd.to_datetime(out["timestamp"], utc=True, errors="coerce")
        out = out.sort_values("timestamp").reset_index(drop=True)

    signal = pd.to_numeric(out["signal"], errors="coerce").fillna(0).astype(int).to_numpy(copy=True)
    keep_mask = np.ones(len(out), dtype=bool)
    reject_reason = np.full(len(out), "", dtype=object)

    histories: Dict[tuple[str, str], Deque[float]] = {}
    for gate in config.gates:
        for side in ("LONG", "SHORT", "ALL"):
            histories[(gate.feature, side)] = deque(maxlen=max(1, int(gate.window)))

    for idx, row in out.iterrows():
        if signal[idx] == 0:
            continue
        side = _signal_side(signal[idx])
        row_reasons: List[str] = []
        for gate in config.gates:
            history_key = (gate.feature, side if gate.side_aware else "ALL")
            history = histories[history_key]
            raw_value = pd.to_numeric(pd.Series([row.get(gate.feature)]), errors="coerce").iloc[0]
            current_value = float(raw_value) if pd.notna(raw_value) else np.nan

            if len(history) >= gate.min_history and np.isfinite(current_value):
                cutoff = float(np.quantile(np.array(history, dtype=float), gate.min_percentile))
                if current_value < cutoff:
                    keep_mask[idx] = False
                    row_reasons.append(f"{gate.feature}<p{int(gate.min_percentile * 100)}")

            if np.isfinite(current_value):
                history.append(current_value)

        if not keep_mask[idx]:
            signal[idx] = 0
            reject_reason[idx] = "|".join(row_reasons)

    out["signal"] = signal
    out["baseline_light_kept"] = keep_mask
    out["baseline_light_reject_reason"] = reject_reason
    return out
