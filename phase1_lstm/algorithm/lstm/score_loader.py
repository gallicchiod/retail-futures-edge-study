from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Tuple

import pandas as pd


def _config_dict(config_obj: Any) -> Dict[str, Any]:
    if isinstance(config_obj, dict):
        return config_obj
    if hasattr(config_obj, "config") and isinstance(getattr(config_obj, "config"), dict):
        return getattr(config_obj, "config")
    if hasattr(config_obj, "get"):
        try:
            cfg = config_obj.get("", None)
            if isinstance(cfg, dict):
                return cfg
        except Exception:
            pass
    return {}


def resolve_lstm_score_filter_config(config_obj: Any) -> Dict[str, Any]:
    cfg = _config_dict(config_obj)
    raw = cfg.get("lstm_score_filter") or {}
    if not isinstance(raw, dict):
        raw = {}
    enabled = bool(raw.get("enabled", False))
    mode = str(raw.get("mode", "percentile") or "percentile").strip().lower()
    threshold = float(raw.get("threshold", 0.0) or 0.0)
    return {
        "enabled": enabled,
        "mode": mode,
        "threshold": threshold,
    }


def resolve_lstm_target_mode(config_obj: Any) -> str:
    """Modalita' di target dell'LSTM. Una sola ammessa: multitask.

    Raises:
        RuntimeError: se un config chiede `score_only` (strada morta dal 01/09).
    """
    lstm_cfg = (_config_dict(config_obj).get("models", {}) or {}).get("lstm", {}) or {}
    modo = str(lstm_cfg.get("target_mode", "legacy") or "legacy").strip().lower()
    if modo == "score_only":
        raise RuntimeError(
            "models.lstm.target_mode='score_only' non e' piu' ammesso: e' una "
            "seconda strada mai usata in produzione e senza cancelli propri. "
            "Togliere la chiave dal config (multitask e' l'unica strada)."
        )
    return modo


def load_lstm_scores(train_id: str) -> pd.DataFrame:
    """Load LSTM quality scores, merging IS and OOS score files when both exist.

    Looks for:
    1. ``storage/runs/<train_id>/4_lstm_predictions_score.csv`` (IS scores)
    2. ``storage/runs/<train_id>/oos/4_lstm_predictions_score_oos.csv`` (OOS scores)

    Both files are combined when available so that OOS replays can find scores
    for OOS timestamps (which are not present in the IS score file).

    La radice esce da ``active_runs_root()`` (2026-08-13). Prima era cablata su
    ``storage/runs``, cioe' gold SPOT, mentre il chiamante (``gold_train.py``,
    ``attach_lstm_scores``) gira su QUALSIASI asset: e siccome i ``train_id``
    sono omonimi fra i namespace, per un asset in catena non falliva — trovava
    il file di gold e **attaccava gli ``lstm_score`` di gold ai segnali
    dell'altro asset**, in silenzio. Il gate P-ROLL seleziona proprio su
    ``lstm_score``: la contaminazione arriva fino alla decisione.
    """
    from algorithm.storage.artifact_resolver import active_runs_root

    run_root = Path(str(active_runs_root())) / train_id
    candidates = [
        run_root / "4_lstm_predictions_score.csv",
        run_root / "oos" / "4_lstm_predictions_score_oos.csv",
    ]

    frames = []
    for path in candidates:
        if not path.exists():
            continue
        df = pd.read_csv(path, usecols=lambda c: c in {"timestamp", "lstm_score"}, low_memory=False)
        required = {"timestamp", "lstm_score"}
        if required - set(df.columns):
            continue
        df = df.copy()
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce", utc=True)
        df["lstm_score"] = pd.to_numeric(df["lstm_score"], errors="coerce")
        df = df.dropna(subset=["timestamp", "lstm_score"])
        if len(df) > 0:
            frames.append(df[["timestamp", "lstm_score"]])

    if not frames:
        raise FileNotFoundError(
            f"No LSTM score file found for {train_id}. "
            f"Checked: {[str(c) for c in candidates]}"
        )

    combined = pd.concat(frames, ignore_index=True)
    combined = combined.drop_duplicates(subset=["timestamp"], keep="last")
    return combined[["timestamp", "lstm_score"]]


def attach_lstm_scores(
    signals_df: pd.DataFrame,
    *,
    train_id: str,
    max_missing_ratio: float = 0.01,
    scores_df: pd.DataFrame | None = None,
) -> Tuple[pd.DataFrame, Dict[str, float]]:
    if "timestamp" not in signals_df.columns:
        raise ValueError("Signals DataFrame is missing required 'timestamp' column")

    out = signals_df.copy()
    out["timestamp"] = pd.to_datetime(out["timestamp"], errors="coerce", utc=True)
    if out["timestamp"].isna().any():
        raise ValueError("Signals DataFrame contains invalid timestamps")

    if "lstm_score" in out.columns:
        out["lstm_score"] = pd.to_numeric(out["lstm_score"], errors="coerce")
        existing_missing_ratio = float(out["lstm_score"].isna().mean()) if len(out) else 0.0
        if existing_missing_ratio <= float(max_missing_ratio):
            return out, {
                "rows_before": float(len(signals_df)),
                "rows_after": float(len(out)),
                "missing_ratio": existing_missing_ratio,
            }

    scores = scores_df.copy() if scores_df is not None else load_lstm_scores(train_id)

    out = out.merge(scores, on="timestamp", how="left", suffixes=("", "_score_src"))
    if "lstm_score_score_src" in out.columns:
        if "lstm_score" in out.columns:
            out["lstm_score"] = pd.to_numeric(out["lstm_score"], errors="coerce").fillna(
                pd.to_numeric(out["lstm_score_score_src"], errors="coerce")
            )
        else:
            out["lstm_score"] = pd.to_numeric(out["lstm_score_score_src"], errors="coerce")
        out = out.drop(columns=["lstm_score_score_src"])
    missing_ratio = float(out["lstm_score"].isna().mean()) if len(out) else 0.0
    if missing_ratio > float(max_missing_ratio):
        raise RuntimeError(f"Too many missing lstm_score after merge ({missing_ratio:.2%})")

    return out, {
        "rows_before": float(len(signals_df)),
        "rows_after": float(len(out)),
        "missing_ratio": missing_ratio,
    }


def apply_lstm_score_filter(
    signals_df: pd.DataFrame,
    *,
    train_id: str,
    config_obj: Any,
    max_missing_ratio: float = 0.01,
    scores_df: pd.DataFrame | None = None,
) -> Tuple[pd.DataFrame, Dict[str, float]]:
    filter_cfg = resolve_lstm_score_filter_config(config_obj)
    attached, stats = attach_lstm_scores(
        signals_df,
        train_id=train_id,
        max_missing_ratio=max_missing_ratio,
        scores_df=scores_df,
    )

    if not filter_cfg["enabled"]:
        stats.update(
            {
                "filter_enabled": 0.0,
                "threshold_applied": float("nan"),
                "rows_kept": float(len(attached)),
            }
        )
        return attached, stats

    mode = str(filter_cfg["mode"]).strip().lower()
    threshold = float(filter_cfg["threshold"])
    if mode == "percentile":
        if not 0.0 <= threshold <= 1.0:
            raise ValueError(f"Invalid percentile threshold: {threshold}")
        threshold_applied = float(attached["lstm_score"].quantile(threshold)) if len(attached) else float("nan")
    elif mode in {"absolute", "value"}:
        threshold_applied = threshold
    else:
        raise ValueError(f"Unsupported lstm_score_filter mode: {mode}")

    filtered = attached[attached["lstm_score"] >= threshold_applied].copy()
    stats.update(
        {
            "filter_enabled": 1.0,
            "threshold_applied": float(threshold_applied),
            "rows_kept": float(len(filtered)),
            "rows_dropped": float(len(attached) - len(filtered)),
        }
    )
    return filtered, stats


def prepare_score_only_signal_input(df: pd.DataFrame) -> pd.DataFrame:
    if "timestamp" not in df.columns:
        raise ValueError("Score-only signal input is missing required 'timestamp' column")
    if "lstm_score" not in df.columns:
        raise ValueError("Score-only signal input is missing required 'lstm_score' column")

    out = df.copy()
    out["timestamp"] = pd.to_datetime(out["timestamp"], errors="coerce", utc=True)
    out["lstm_score"] = pd.to_numeric(out["lstm_score"], errors="coerce")
    out = out.dropna(subset=["timestamp", "lstm_score"]).copy()
    if len(out) == 0:
        raise ValueError("Score-only signal input has no valid rows after dropping NaN score/timestamp")

    if "event_score" not in out.columns:
        out["event_score"] = out["lstm_score"]

    if "signal" not in out.columns:
        if "pivot_direction_binary" in out.columns:
            pdb = pd.to_numeric(out["pivot_direction_binary"], errors="coerce").fillna(0.0)
            out["signal"] = (pdb < 0.5).astype(int).replace({0: -1})
        else:
            buy_col = None
            sell_col = None
            for b, s in (
                ("lstm_buy_prob", "lstm_sell_prob"),
                ("lstm_dir_prob_2", "lstm_dir_prob_1"),
                ("meta_prob_buy", "meta_prob_sell"),
                ("direction_buy", "direction_sell"),
            ):
                if b in out.columns and s in out.columns:
                    buy_col, sell_col = b, s
                    break
            if buy_col is None or sell_col is None:
                raise ValueError(
                    "Score-only signal input cannot infer direction: missing pivot_direction_binary "
                    "or buy/sell probability columns."
                )
            buy = pd.to_numeric(out[buy_col], errors="coerce").fillna(0.0)
            sell = pd.to_numeric(out[sell_col], errors="coerce").fillna(0.0)
            out["signal"] = pd.Series(
                pd.NA,
                index=out.index,
                dtype="Int64",
            )
            out.loc[buy > sell, "signal"] = 1
            out.loc[sell > buy, "signal"] = -1
            out.loc[(buy <= 0.0) & (sell <= 0.0), "signal"] = 0
            out["signal"] = out["signal"].fillna(0)

    out["signal"] = pd.to_numeric(out["signal"], errors="coerce").fillna(0).astype(int)
    return out
