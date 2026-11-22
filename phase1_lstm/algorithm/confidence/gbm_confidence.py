"""GBM signal-confidence meta-model — per-signal WIN probability (no sizing).

═══════════════════════════════════════════════════════════════════════════════
DEPRECATO 2026-07-29 — decisione esplicita: UN SOLO GBM, quello di SIZING
(algorithm/sizing/gbm_net_sizing.py). Questo modulo non viene piu' allenato
(gold_train step 6b rimosso) ne' interrogato al live OPEN (gold_live rimosso);
lo stage CLI (scripts/gbm_confidence_stage.py) e' uno stub che esce.

Motivo di merito, oltre alla pulizia: misurato col protocollo congela-poi-misura
(scripts/gbm_shap_study.py), l'abilita' apparente del modello era un PEEK di 1-4
minuti — le feature della barra d'ingresso si conoscono solo alla sua chiusura,
ma il fill avviene all'apertura. AUC causale: 0,522 su gold (dentro il null
circolare 6/7 mesi), 0,491 su MGC (dentro 6/6). Su MGC lo scoring non era
comunque mai atterrato (nessun gbm_prob nei trade, nessun file di soglie).

Il modulo resta importabile SOLO per leggere artefatti storici (pkl nei run,
gbm_prob nei ledger passati). Non aggiungere nuovi call-site.
═══════════════════════════════════════════════════════════════════════════════


A per-run GBM predicts WIN vs LOSS of each trade from entry-time features the LSTM
already produced. Its output ``gbm_prob`` is the **win probability of the signal** —
shown in the UI as the signal's confidence, and used (downstream / by the user) to
filter or tier signals. It NEVER changes the staked value: this is a signal service,
the user decides position size.

Training data (refined cumulative scheme): for run T the GBM is trained on
[all prior runs' OOS trades] ∪ [run T's own IS backtest trades (the 4-month LSTM
window)]. Both are strictly causal (close before run T's OOS month). Maximises data
and includes the current-regime context; even the first run gets a model (its IS).

Shared by gold_train (step 6b: train), gold_live_run / gold_live_automate (post-replay:
score). All gated by ``models.gbm_confidence.enabled`` (default false).
"""
from __future__ import annotations

import json
import os
import pickle
import re
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

# Canonical production run id: train_<YYYYMMDD>_<HHMMSS>. Hardening (2026-07-12): a bare
# ``glob("train_*")`` also matches scratch clones / hand-made copies (e.g. the removed
# "train_20260301_000000 (Copy)"), which would DOUBLE-COUNT a month in the cumulative GBM
# training set and threshold pool. Only canonical ids are ever pooled — no silent fallback.
_CANONICAL_RUN_RE = re.compile(r"^train_\d{8}_\d{6}$")


def _canonical_run_dirs(runs_root: Path) -> list[Path]:
    """All canonical production run dirs under runs_root, sorted (scratch/copies excluded)."""
    return sorted(d for d in runs_root.glob("train_*")
                  if d.is_dir() and _CANONICAL_RUN_RE.match(d.name))

DEFAULT_FEATURES: list[str] = [
    "lstm_buy_prob", "lstm_sell_prob", "vwap_dist_pct",
    "atr_pct", "daily_range_pct", "macd_hist_atr",
]
_HYPER = dict(max_iter=200, max_depth=4, learning_rate=0.05,
              l2_regularization=1.0, random_state=42)
_MIN_TRAIN = 150


def get_confidence_config(config: dict[str, Any] | None) -> dict[str, Any]:
    """Resolve ``models.gbm_confidence`` with safe defaults."""
    cfg = (((config or {}).get("models") or {}).get("gbm_confidence") or {})
    return {
        "enabled": bool(cfg.get("enabled", False)),
        "features": list(cfg.get("features", DEFAULT_FEATURES)),
        "prob_field": str(cfg.get("prob_field", "gbm_prob")),
        "tier_thresholds": cfg.get("tier_thresholds"),
        "max_iter": int(cfg.get("max_iter", _HYPER["max_iter"])),
        "max_depth": int(cfg.get("max_depth", _HYPER["max_depth"])),
        "learning_rate": float(cfg.get("learning_rate", _HYPER["learning_rate"])),
        "l2_regularization": float(cfg.get("l2_regularization", _HYPER["l2_regularization"])),
        "random_state": int(cfg.get("random_state", _HYPER["random_state"])),
    }


# ── core model ────────────────────────────────────────────────────────────────
def train_confidence_gbm(X: np.ndarray, y: np.ndarray, cfg: dict[str, Any]
                         ) -> HistGradientBoostingClassifier:
    """Fit the WIN/LOSS confidence GBM (HistGradientBoosting handles NaN natively)."""
    if len(np.unique(y)) < 2:
        raise ValueError("training labels are single-class; cannot fit confidence GBM")
    model = HistGradientBoostingClassifier(
        max_iter=cfg["max_iter"], max_depth=cfg["max_depth"],
        learning_rate=cfg["learning_rate"], l2_regularization=cfg["l2_regularization"],
        random_state=cfg["random_state"])
    model.fit(X, y)
    return model


def win_prob(model: HistGradientBoostingClassifier, X: np.ndarray) -> np.ndarray:
    """Per-signal WIN probability in [0, 1] — the value exposed as gbm_prob."""
    return model.predict_proba(X)[:, 1]


def tier_label(prob: float, thresholds: dict[str, float] | None) -> str:
    """Map a probability to a confidence tier using post-sweep thresholds."""
    if not thresholds or prob != prob:  # NaN guard
        return "n/a"
    if prob >= thresholds.get("high", 1.1):
        return "high"
    if prob >= thresholds.get("medium", 1.1):
        return "medium"
    return "low"


def save_model(model: HistGradientBoostingClassifier, model_path: Path) -> None:
    model_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = model_path.with_suffix(model_path.suffix + ".tmp")
    with open(tmp, "wb") as fh:
        pickle.dump(model, fh)
    tmp.replace(model_path)


def load_model(model_path: Path) -> HistGradientBoostingClassifier:
    with open(model_path, "rb") as fh:
        return pickle.load(fh)


# ── data assembly ───────────────────────────────────────────────────────────--
def _dt(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, utc=True, format="ISO8601").astype("datetime64[ns, UTC]")


def _merge(trades: pd.DataFrame, feat_csv: Path, feats: list[str]) -> pd.DataFrame:
    cols = [c for c in (["timestamp"] + feats) if c in pd.read_csv(feat_csv, nrows=0).columns]
    feat = pd.read_csv(feat_csv, usecols=cols, low_memory=False)
    feat["timestamp"] = _dt(feat["timestamp"])
    m = pd.merge_asof(trades.sort_values("entry_time"), feat.sort_values("timestamp"),
                      left_on="entry_time", right_on="timestamp", direction="nearest",
                      tolerance=pd.Timedelta(minutes=2))
    for c in feats:
        m[c] = pd.to_numeric(m[c], errors="coerce") if c in m else np.nan
    return m


def _load_oos(run_dir: Path, feats: list[str]) -> pd.DataFrame | None:
    tp, cp = run_dir / "oos" / "trades.json", run_dir / "oos" / "gold_data_oos_upto_now.csv"
    if not tp.exists() or not cp.exists():
        return None
    raw = json.loads(tp.read_text())
    tr = pd.DataFrame(raw if isinstance(raw, list) else raw.get("trades", raw))
    if tr.empty:
        return None
    tr["_idx"] = np.arange(len(tr))
    tr["entry_time"] = _dt(tr["entry_time"])
    m = _merge(tr, cp, feats)
    m["win"] = (m["pnl_pct"].astype(float) > 0).astype(int)
    return m


def _load_is(run_dir: Path, feats: list[str]) -> pd.DataFrame | None:
    tp, fp = run_dir / "6_backtest_trades.json", run_dir / "4_lstm_predictions.csv"
    if not tp.exists() or not fp.exists():
        return None
    tr = pd.DataFrame(json.loads(tp.read_text()))
    if tr.empty:
        return None
    pcol = next((c for c in ("pnl_pct_net", "net_pnl", "pnl_pct") if c in tr), None)
    if pcol is None:
        return None
    tr["entry_time"] = _dt(tr["entry_time"])
    m = _merge(tr, fp, feats)
    m["win"] = (m[pcol].astype(float) > 0).astype(int)
    return m


def _prior_run_dirs(runs_root: Path, train_id: str) -> list[Path]:
    return [d for d in _canonical_run_dirs(runs_root) if d.name < train_id]


# ── pipeline orchestration (shared by train + live) ─────────────────────────────
def train_run_confidence(train_id: str, runs_root: Path,
                         config: dict[str, Any] | None) -> Path | None:
    """STEP 6b: train this run's confidence GBM on [prior OOS] ∪ [this IS]; save it.

    Returns the saved model path, or None if not enabled / insufficient data.
    """
    cfg = get_confidence_config(config)
    if not cfg["enabled"]:
        return None
    feats = cfg["features"]
    run_dir = runs_root / train_id
    parts = [p for d in _prior_run_dirs(runs_root, train_id)
             if (p := _load_oos(d, feats)) is not None]
    if (is_df := _load_is(run_dir, feats)) is not None:
        parts.append(is_df)
    if not parts:
        return None
    tr = pd.concat(parts, ignore_index=True).dropna(subset=["win"])
    if len(tr) < _MIN_TRAIN or tr["win"].nunique() < 2:
        return None
    model = train_confidence_gbm(tr[feats].to_numpy(), tr["win"].to_numpy(), cfg)
    path = run_dir / "model" / "gbm_confidence.pkl"
    save_model(model, path)
    return path


def run_confidence_stage(train_id: str, runs_root: Path, config: dict[str, Any] | None,
                         thresholds_out: Path | None = None) -> dict[str, Any]:
    """Single GBM-confidence STAGE entry-point — runs AFTER the OOS simulator.

    Self-contained: (1) train the per-run GBM on [prior OOS] ∪ [this IS], (2) score
    this run's OOS trades → gbm_prob, (3) recompute pooled tier thresholds. This is
    the separate stage that owns the whole GBM logic; gold_train (LSTM) and gold_live
    (simulator) stay untouched. Idempotent and gated by models.gbm_confidence.enabled.
    """
    cfg = get_confidence_config(config)
    if not cfg["enabled"]:
        return {"enabled": False}
    model_path = train_run_confidence(train_id, runs_root, config)
    scored = score_run_confidence(train_id, runs_root, config)
    sweep = sweep_confidence_thresholds(runs_root, config, thresholds_out)
    return {"enabled": True, "train_id": train_id,
            "model": str(model_path) if model_path else None,
            "scored": scored, "thresholds": sweep.get("thresholds") if sweep else None}


def sweep_confidence_thresholds(runs_root: Path, config: dict[str, Any] | None,
                                out_path: Path | None = None) -> dict[str, Any]:
    """POST-SWEEP: pool all scored OOS gbm_prob, set tier thresholds (terciles) and
    per-tier quality stats. This is the 'optimal thresholds' the UI/live use; recomputed
    each month as new data integrates. Returns {thresholds, tiers}; writes out_path if given.
    """
    cfg = get_confidence_config(config)
    if not cfg["enabled"]:
        return {}
    field = cfg["prob_field"]
    probs, pnls = [], []
    for d in _canonical_run_dirs(runs_root):
        tp = d / "oos" / "trades.json"
        if not tp.exists():
            continue
        raw = json.loads(tp.read_text())
        for t in (raw if isinstance(raw, list) else raw.get("trades", [])):
            if t.get(field) is not None and t.get(field) == t.get(field):  # not NaN
                probs.append(float(t[field])); pnls.append(float(t.get("pnl_pct", 0) or 0))
    if len(probs) < 100:
        return {}
    p = np.asarray(probs); pnl = np.asarray(pnls)
    hi, md = float(np.quantile(p, 0.67)), float(np.quantile(p, 0.33))

    def _tier(mask: np.ndarray) -> dict[str, float]:
        x = pnl[mask]
        gp, gl = x[x > 0].sum(), -x[x < 0].sum()
        return {"n": int(mask.sum()), "net_pct": round(float(x.sum()), 2),
                "win_rate": round(float((x > 0).mean() * 100), 1) if len(x) else 0.0,
                "pf": round(float(gp / gl), 2) if gl > 0 else float("inf"),
                "net_per_signal": round(float(x.mean()), 4) if len(x) else 0.0}

    result = {
        "thresholds": {"high": round(hi, 4), "medium": round(md, 4)},
        "tiers": {"high": _tier(p >= hi), "medium": _tier((p >= md) & (p < hi)),
                  "low": _tier(p < md)},
        "n_total": len(p),
    }
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2))
    return result


def score_run_confidence(train_id: str, runs_root: Path,
                         config: dict[str, Any] | None) -> int:
    """POST-REPLAY: score this run's OOS trades, write gbm_prob into oos/trades.json.

    Returns the number of trades scored (0 if not enabled / no model / no trades).
    """
    cfg = get_confidence_config(config)
    if not cfg["enabled"]:
        return 0
    run_dir = runs_root / train_id
    model_path = run_dir / "model" / "gbm_confidence.pkl"
    if not model_path.exists():
        train_run_confidence(train_id, runs_root, config)
    if not model_path.exists():
        return 0
    feats, field = cfg["features"], cfg["prob_field"]
    cur = _load_oos(run_dir, feats)
    if cur is None:
        return 0
    model = load_model(model_path)
    probs = win_prob(model, cur[feats].to_numpy())
    idx_to_prob = dict(zip(cur["_idx"].astype(int), probs))

    trades_path = run_dir / "oos" / "trades.json"
    raw = json.loads(trades_path.read_text())
    is_list = isinstance(raw, list)
    trades = raw if is_list else raw.get("trades", [])
    for i, t in enumerate(trades):
        t.pop("gbm_size_factor", None)
        t[field] = round(float(idx_to_prob.get(i, float("nan"))), 6)
    payload = trades if is_list else {**raw, "trades": trades}
    fd, tmp = tempfile.mkstemp(dir=str(trades_path.parent), suffix=".tmp")
    with os.fdopen(fd, "w") as fh:
        json.dump(payload, fh); fh.flush(); os.fsync(fh.fileno())
    os.replace(tmp, trades_path)
    return len(trades)
