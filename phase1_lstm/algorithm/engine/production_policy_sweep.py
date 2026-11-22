"""
production_policy_sweep.py
==========================
Single source of truth for the production replay + sweep logic.

Used by:
  - gold_train  (IS sweep: find best buy/sell thresholds on IS events)
  - oos_live_simulator (OOS replay: apply best config to OOS month)

Architecture (identical to freeze_audit.py):
  - DualEngineOrchestrator(buy_rf009_final, sell_rf009_final)
  - run_causal_replay_v2(preset_G)
  - CB ELITE_V2: pause after 3 consecutive SL, resume after 2 consecutive TP
  - event_score gate (prefers lstm_buy/sell_prob over lstm_score)
  - Cost: 0.0264% per trade

Sweep space:
  - buy_min_prob:  [0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70]
  - sell_min_prob: [0.75, 0.80, 0.85, 0.88, 0.90, 0.92, 0.95]
  - buy_forbidden_hours:  subsets of {5, 8, 9, 13}
  - sell_forbidden_hours: subsets of {6, 17, 18, 21}

Winner: config with max net% across all months, requiring all months positive.
Fallback: config with most months positive, then max net.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import warnings
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]

# ── Constants ─────────────────────────────────────────────────────────────────

# Il costo NON si dichiara qui (2026-07-29). Era `0.0264`, cioe' 3 volte quello che il
# motore addebita davvero: uno sweep che crede i trade piu' cari del vero sceglie una
# policy troppo selettiva. Ora si legge dal libro dei costi dell'asset — la stessa
# sorgente che poi lo addebitera' — e se manca e' errore duro, mai un numero inventato.
def _production_cost_pct(asset: str = "gold_mgc") -> float:
    """Costo round-trip tipico dal libro dell'asset, per gli sweep offline."""
    from algorithm.costs import load_cost_book
    b = load_cost_book(asset)
    mediano = sorted(b.half_spread_pct_by_hour)[12]
    return 2 * mediano + 2 * 100.0 * b.commission_per_side_usd / (3300.0 * b.multiplier)


PRODUCTION_COST_PCT = _production_cost_pct()
ELITE_V2_MAX_SL = 3
ELITE_V2_RESET_TP = 2

EXEC_CFG = {
    "stop_loss_atr_mult":   1.21,
    "take_profit_atr_mult": 8.0,
    "time_stop_bars":       360,
    "min_duration_bars":    5,
    "cost_pct":             PRODUCTION_COST_PCT,
}
COST_CFG = {"cost_pct": PRODUCTION_COST_PCT, "use_spread": False}

BUY_CONFIG_PATH  = PROJECT_ROOT / "config" / "archive" / "buy_rf009_final.json"
SELL_CONFIG_PATH = PROJECT_ROOT / "config" / "archive" / "sell_rf009_final.json"

# Quick sweep grid — covers the known good region around BEST_CONFIG 865352969dd2
SWEEP_BUY_PROBS   = [0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70]
SWEEP_SELL_PROBS  = [0.75, 0.80, 0.85, 0.88, 0.90, 0.92, 0.95]
SWEEP_BUY_FORB_SETS  = [
    [],
    [8],
    [5, 8],
    [8, 9],
    [5, 8, 9],
    [5, 8, 9, 13],
]
SWEEP_SELL_FORB_SETS = [
    [],
    [6],
    [6, 17],
    [6, 17, 18],
    [17, 18, 21],
    [6, 17, 18, 21],
]


# ── Timestamp normalization ───────────────────────────────────────────────────

def _norm_ts(series: pd.Series) -> pd.Series:
    s = pd.to_datetime(series, errors="coerce", utc=False)
    if hasattr(s.dt, "tz") and s.dt.tz is not None:
        s = s.dt.tz_convert("UTC").dt.tz_localize(None)
    return s


# ── CB ELITE_V2 filter ────────────────────────────────────────────────────────

def apply_cb_elite_v2(trades: List[Dict]) -> List[Dict]:
    """Pause after 3 consecutive SL; resume after 2 consecutive TP."""
    def _is_sl(t): return str(t.get("reason_exit", t.get("exit_reason", ""))).upper() in ("STOP_LOSS", "STOP_LOSS_GAP", "SL")
    def _is_tp(t): return str(t.get("reason_exit", t.get("exit_reason", ""))).upper() in ("TAKE_PROFIT", "TAKE_PROFIT_GAP", "TP", "TP_GAP")

    filtered, streak, paused, tp_count = [], 0, False, 0
    for t in trades:
        if paused:
            if _is_tp(t):
                tp_count += 1
                filtered.append(t)
                if tp_count >= ELITE_V2_RESET_TP:
                    streak, paused, tp_count = 0, False, 0
            elif _is_sl(t):
                tp_count = 0
        else:
            filtered.append(t)
            if _is_sl(t):
                streak += 1
                if streak >= ELITE_V2_MAX_SL:
                    paused, tp_count = True, 0
            elif _is_tp(t):
                streak = 0
    return filtered


# ── Orchestrator builder ──────────────────────────────────────────────────────

def build_orchestrator(buy_min_prob: float, sell_min_prob: float,
                       buy_forb: List[int], sell_forb: List[int]):
    from algorithm.engine.dual_engine_config import BuyProductionConfig, SellProductionConfig
    from algorithm.engine.dual_engine_orchestrator import DualEngineOrchestrator

    buy_cfg  = BuyProductionConfig.load(BUY_CONFIG_PATH)
    sell_cfg = SellProductionConfig.load(SELL_CONFIG_PATH)
    buy_cfg.min_lstm_score      = buy_min_prob
    sell_cfg.min_lstm_score     = sell_min_prob
    buy_cfg.forbidden_hours_utc  = sorted(buy_forb)
    sell_cfg.forbidden_hours_utc = sorted(sell_forb)
    buy_cfg.forbidden_days_of_week  = []
    sell_cfg.forbidden_days_of_week = []
    return DualEngineOrchestrator(buy_cfg, sell_cfg)


# ── Bar/event merger ──────────────────────────────────────────────────────────

def merge_events_into_bars(bars: pd.DataFrame, events: pd.DataFrame,
                            orchestrator) -> pd.DataFrame:
    df = bars.copy().sort_values("timestamp").reset_index(drop=True)
    df["timestamp"] = _norm_ts(df["timestamp"])
    df["lstm_buy_prob"]  = 0.0
    df["lstm_sell_prob"] = 0.0
    df["lstm_score"]     = 0.0
    df["signal"]         = 0
    df["signal_reason"]  = "NO_SIGNAL"

    if events is None or len(events) == 0:
        return df

    ev = events.copy()
    ev["timestamp"] = _norm_ts(ev["timestamp"])
    ev = ev.set_index("timestamp")

    buy_col   = next((c for c in ("lstm_buy_prob", "buy_prob", "direction_buy") if c in events.columns), None)
    sell_col  = next((c for c in ("lstm_sell_prob", "sell_prob", "direction_sell") if c in events.columns), None)
    score_col = next((c for c in ("event_score", "lstm_event_score", "lstm_score", "score") if c in events.columns), None)
    atr_col   = next((c for c in ("atr_pct", "atr") if c in events.columns), None)
    adx_col   = "adx" if "adx" in events.columns else None
    regime_col = next((c for c in ("volatility_regime", "regime_type") if c in events.columns), None)

    for i, ts in enumerate(df["timestamp"]):
        if ts not in ev.index:
            continue
        row = ev.loc[ts]
        if isinstance(row, pd.DataFrame):
            row = row.iloc[0]
        if buy_col:    df.at[i, "lstm_buy_prob"]  = float(row.get(buy_col,   0.0) or 0.0)
        if sell_col:   df.at[i, "lstm_sell_prob"] = float(row.get(sell_col,  0.0) or 0.0)
        if score_col:  df.at[i, "lstm_score"]     = float(row.get(score_col, 0.0) or 0.0)
        if atr_col:    df.at[i, "atr_pct"]        = float(row.get(atr_col,   0.0) or 0.0)
        if adx_col:    df.at[i, "adx"]            = float(row.get(adx_col,   0.0) or 0.0)
        if regime_col: df.at[i, "volatility_regime"] = row.get(regime_col, "UNKNOWN")

    sig = orchestrator.apply_to_dataframe(df)
    if "signal" in sig.columns:
        df["signal"] = sig["signal"].values
    if "orchestrator_reason" in sig.columns:
        df["signal_reason"] = sig["orchestrator_reason"].values
    elif "signal_reason" in sig.columns:
        df["signal_reason"] = sig["signal_reason"].values
    return df


# ── Single-month replay ───────────────────────────────────────────────────────

def replay_month(df_merged: pd.DataFrame) -> List[Dict]:
    """Run causal replay v2 (preset_G) on a merged bars+signals dataframe."""
    from algorithm.execution.entry_engine_v2 import EntryEngineV2Config, run_causal_replay_v2
    cfg = EntryEngineV2Config.preset_G()
    return run_causal_replay_v2(
        signals_df=df_merged,
        run_id="production_policy_sweep",
        exec_cfg=EXEC_CFG.copy(),
        cost_cfg=COST_CFG,
        entry_engine_cfg=cfg,
        force_close_end=True,
    ) or []


# ── Metrics ───────────────────────────────────────────────────────────────────

def compute_month_metrics(trades: List[Dict]) -> Dict:
    if not trades:
        return {"n": 0, "net_pct": 0.0, "pf": 0.0, "positive": False}
    net = [float(t.get("net_pnl_pct", t.get("net_pnl", t.get("pnl_pct", 0.0))) or 0.0) for t in trades]
    gross = [float(t.get("gross_pnl_pct", t.get("gross_pnl", 0.0)) or 0.0) for t in trades]
    gw = sum(x for x in gross if x > 0)
    gl = abs(sum(x for x in gross if x < 0))
    pf = gw / gl if gl > 0 else (9999.0 if gw > 0 else 0.0)
    total_net = sum(net)
    return {"n": len(trades), "net_pct": round(total_net, 4), "pf": round(pf, 4), "positive": total_net > 0}


def score_config(month_metrics: List[Dict]) -> Tuple[int, float]:
    """Return (n_positive_months, total_net_pct) — higher is better."""
    n_pos = sum(1 for m in month_metrics if m["positive"])
    total_net = sum(m["net_pct"] for m in month_metrics)
    return n_pos, total_net


# ── Bars loader (IS events CSV — no bak dir needed) ──────────────────────────

def load_is_bars_for_month(run_dir: Path, month_str: str) -> Optional[pd.DataFrame]:
    """Load IS bars from gold_data or 1_raw for a given YYYY-MM month string."""
    candidates = [
        run_dir / "gold_data_is.csv",
        run_dir / "gold_data_is.zip",
        run_dir / "1_raw.csv",
        run_dir / "1_raw.zip",
    ]
    df = None
    for p in candidates:
        if not p.exists():
            continue
        try:
            if p.suffix == ".zip":
                with zipfile.ZipFile(str(p)) as zf:
                    csvs = [f for f in zf.namelist() if f.endswith(".csv")]
                    if not csvs:
                        continue
                    with zf.open(csvs[0]) as fh:
                        df = pd.read_csv(fh, low_memory=False)
            else:
                df = pd.read_csv(str(p), low_memory=False)
            if df is not None and "timestamp" in df.columns:
                break
        except Exception:
            df = None
    if df is None or "timestamp" not in df.columns:
        return None
    df["timestamp"] = _norm_ts(df["timestamp"])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        mask = df["timestamp"].dt.to_period("M").astype(str) == month_str
    df = df[mask].reset_index(drop=True)
    return df if len(df) > 0 else None


def load_oos_bars_for_month(run_dir: Path, month_str: str) -> Optional[pd.DataFrame]:
    """Load OOS bars from gold_data_oos_upto_now for a given YYYY-MM month string."""
    base = run_dir / "oos" / "gold_data_oos_upto_now"
    df = None
    for p in (base.with_suffix(".zip"), base.with_suffix(".csv")):
        if not p.exists():
            continue
        try:
            if str(p).endswith(".zip"):
                with zipfile.ZipFile(str(p)) as zf:
                    csvs = [f for f in zf.namelist() if f.endswith(".csv")]
                    if csvs:
                        with zf.open(csvs[0]) as fh:
                            df = pd.read_csv(fh, low_memory=False)
            else:
                df = pd.read_csv(str(p), low_memory=False)
        except Exception:
            continue
        if df is not None:
            break
    if df is None or "timestamp" not in df.columns:
        return None
    df["timestamp"] = _norm_ts(df["timestamp"])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        mask = df["timestamp"].dt.to_period("M").astype(str) == month_str
    df = df[mask].reset_index(drop=True)
    return df if len(df) > 0 else None


def load_oos_events_for_month(run_dir: Path, month_str: str) -> Optional[pd.DataFrame]:
    """
    Load OOS events using freeze_audit priority: bak > oos/ candidates > live_oos.

    Priority order matches freeze_audit.py exactly:
    1. oos.bak_pre_finalfreeze_20260517/4_lstm_events_oos_candidates.zip  (frozen gold standard)
    2. oos/4_lstm_events_oos_candidates.zip  (live, may be overwritten by inference)
    3. oos/4_lstm_events_oos.csv
    4. live_oos_<YYYY_MM>/filtered_events.csv  (only if it has lstm_buy_prob, not OHLCV-only)

    A valid events file must have lstm_buy_prob (or buy_prob/direction_buy) with at
    least some non-zero values — otherwise it's a bars file misnamed as events.
    """
    year_month = month_str.replace("-", "_")
    live_oos_dir = run_dir / f"live_oos_{year_month}"
    bak_dir      = run_dir / "oos.bak_pre_finalfreeze_20260517"
    oos_dir      = run_dir / "oos"

    # bak first (frozen, authoritative), then live oos, then live_oos dir
    candidates = [
        bak_dir / "4_lstm_events_oos_candidates.zip",
        bak_dir / "4_lstm_events_oos.zip",
        bak_dir / "4_lstm_events_oos_candidates.csv",
        oos_dir / "4_lstm_events_oos_candidates.zip",
        oos_dir / "4_lstm_events_oos.zip",
        oos_dir / "4_lstm_events_oos_candidates.csv",
        oos_dir / "4_lstm_events_oos.csv",
        live_oos_dir / "filtered_events.csv",
    ]

    PROB_COLS = ("lstm_buy_prob", "buy_prob", "direction_buy")

    for p in candidates:
        if not p.exists():
            continue
        try:
            if p.suffix == ".zip":
                with zipfile.ZipFile(str(p)) as zf:
                    csvs = [f for f in zf.namelist() if f.endswith(".csv")]
                    if not csvs:
                        continue
                    with zf.open(csvs[0]) as fh:
                        df = pd.read_csv(fh, low_memory=False)
            else:
                df = pd.read_csv(str(p), low_memory=False)
            if "timestamp" not in df.columns:
                continue
            # Must have at least one probability column with real values
            prob_col = next((c for c in PROB_COLS if c in df.columns), None)
            if prob_col is None:
                continue
            if pd.to_numeric(df[prob_col], errors="coerce").fillna(0).max() < 0.01:
                continue
            df["timestamp"] = _norm_ts(df["timestamp"])
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                mask = df["timestamp"].dt.to_period("M").astype(str) == month_str
            filtered = df[mask].reset_index(drop=True)
            if len(filtered) > 5:
                return filtered
        except Exception:
            continue
    return None


# ── IS sweep (called from gold_train after LSTM) ──────────────────────────────

def sweep_is_policy(
    events_csv: Path,
    run_dir: Path,
    verbose: bool = True,
) -> Dict[str, Any]:
    """
    Sweep buy/sell thresholds + forbidden hours on IS events.
    Returns best config dict and writes BEST_CONFIG.json to run_dir.

    Args:
        events_csv: Path to 4_lstm_events.csv (contains all IS months)
        run_dir:    Train run directory (for writing BEST_CONFIG.json)
        verbose:    Print progress
    """
    import warnings
    events_all = pd.read_csv(str(events_csv), low_memory=False)
    events_all["timestamp"] = _norm_ts(events_all["timestamp"])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        events_all["_month"] = events_all["timestamp"].dt.to_period("M").astype(str)
    months_present = sorted(events_all["_month"].unique())

    if verbose:
        print(f"\n[ProductionPolicySweep] IS sweep on {len(months_present)} months: {months_present}")

    # Build month bars from gold_data files in run_dir
    month_data: List[Tuple[str, pd.DataFrame, pd.DataFrame]] = []
    for m in months_present:
        bars = _load_is_bars_from_events(events_all, m)
        if bars is None or len(bars) == 0:
            continue
        evs = events_all[events_all["_month"] == m].drop(columns=["_month"]).reset_index(drop=True)
        if len(evs) < 5:
            continue
        month_data.append((m, bars, evs))

    if not month_data:
        if verbose:
            print("[ProductionPolicySweep] No valid months — cannot sweep")
        return {}

    if verbose:
        print(f"[ProductionPolicySweep] Valid months for sweep: {[m for m, _, _ in month_data]}")

    best_result = _run_sweep(month_data, verbose=verbose)

    if best_result:
        _write_best_config(best_result, run_dir / "sweep_production" / "BEST_CONFIG.json")
        if verbose:
            cfg = best_result["config"]
            print(f"[ProductionPolicySweep] Winner: buy_min={cfg['buy_min_prob']} "
                  f"sell_min={cfg['sell_min_prob']} "
                  f"buy_forb={cfg['buy_forbidden_hours']} "
                  f"sell_forb={cfg['sell_forbidden_hours']} "
                  f"→ {best_result['n_pos_months']}/{len(month_data)} months positive, "
                  f"net={best_result['total_net_pct']:+.2f}%")

    return best_result or {}


def _load_is_bars_from_events(events_all: pd.DataFrame, month_str: str) -> Optional[pd.DataFrame]:
    """
    For IS sweep: bars are synthesized from event timestamps only.
    We use the events themselves as proxy bar data (OHLCV approximated from close/atr).
    The real bars come from gold_data — if unavailable we use events as skeleton.
    """
    ev = events_all[events_all["_month"] == month_str].copy()
    if "close" not in ev.columns and "price" not in ev.columns:
        return None
    price_col = "close" if "close" in ev.columns else "price"
    ev = ev.rename(columns={price_col: "close"}) if price_col != "close" else ev
    for col in ("open", "high", "low"):
        if col not in ev.columns:
            ev[col] = ev["close"]
    if "atr" not in ev.columns:
        ev["atr"] = ev.get("atr_pct", pd.Series(0.5, index=ev.index))
    ev["use_atr"] = ev["atr"].replace(0, 0.5).fillna(0.5)
    return ev.reset_index(drop=True)


def _run_sweep(month_data: List[Tuple[str, pd.DataFrame, pd.DataFrame]],
               verbose: bool = True) -> Optional[Dict]:
    best = None
    n_configs = len(SWEEP_BUY_PROBS) * len(SWEEP_SELL_PROBS) * len(SWEEP_BUY_FORB_SETS) * len(SWEEP_SELL_FORB_SETS)
    if verbose:
        print(f"[ProductionPolicySweep] Evaluating {n_configs} configs...")

    done = 0
    for buy_prob in SWEEP_BUY_PROBS:
        for sell_prob in SWEEP_SELL_PROBS:
            for buy_forb in SWEEP_BUY_FORB_SETS:
                for sell_forb in SWEEP_SELL_FORB_SETS:
                    result = _eval_config(month_data, buy_prob, sell_prob, buy_forb, sell_forb)
                    done += 1
                    if best is None or _better_than(result, best):
                        best = result
    return best


def _eval_config(month_data, buy_prob, sell_prob, buy_forb, sell_forb) -> Dict:
    orch = build_orchestrator(buy_prob, sell_prob, buy_forb, sell_forb)
    month_metrics = []
    for month_str, bars, events in month_data:
        df_merged = merge_events_into_bars(bars, events, orch)
        raw = replay_month(df_merged)
        cb  = apply_cb_elite_v2(raw)
        month_metrics.append(compute_month_metrics(cb))

    n_pos, total_net = score_config(month_metrics)
    cfg_str = json.dumps({"bp": buy_prob, "sp": sell_prob, "bf": sorted(buy_forb), "sf": sorted(sell_forb)}, sort_keys=True)
    config_id = hashlib.md5(cfg_str.encode()).hexdigest()[:12]
    return {
        "config_id": config_id,
        "config": {
            "buy_min_prob":          buy_prob,
            "sell_min_prob":         sell_prob,
            "buy_forbidden_hours":   sorted(buy_forb),
            "sell_forbidden_hours":  sorted(sell_forb),
        },
        "n_pos_months":  n_pos,
        "total_net_pct": round(total_net, 4),
        "per_month":     month_metrics,
        "n_months":      len(month_data),
    }


def _better_than(candidate: Dict, current: Dict) -> bool:
    """Prefer more positive months; break ties by total net."""
    if candidate["n_pos_months"] > current["n_pos_months"]:
        return True
    if candidate["n_pos_months"] == current["n_pos_months"]:
        return candidate["total_net_pct"] > current["total_net_pct"]
    return False


def _write_best_config(result: Dict, path: Path) -> None:
    from datetime import datetime, timezone
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "config_id":    result["config_id"],
        "config":       result["config"],
        "metrics": {
            "n_months":      result["n_months"],
            "n_pos_months":  result["n_pos_months"],
            "total_net_pct": result["total_net_pct"],
        },
        "per_month": result["per_month"],
    }
    path.write_text(json.dumps(payload, indent=2))


# ── OOS replay (called from oos_live_simulator) ───────────────────────────────

def replay_oos_month(
    run_dir: Path,
    oos_month: str,
    best_config: Dict[str, Any],
) -> List[Dict]:
    """
    Replay one OOS month using the given best_config.
    Identical logic to freeze_audit.py.

    Args:
        run_dir:     Path to storage/runs/<train_id>
        oos_month:   YYYY-MM string
        best_config: dict with keys buy_min_prob, sell_min_prob,
                     buy_forbidden_hours, sell_forbidden_hours

    Returns:
        List of trade dicts (after CB ELITE_V2 filter).
    """
    bars   = load_oos_bars_for_month(run_dir, oos_month)
    events = load_oos_events_for_month(run_dir, oos_month)

    if bars is None or len(bars) == 0:
        return []

    cfg = best_config
    orch = build_orchestrator(
        buy_min_prob  = float(cfg["buy_min_prob"]),
        sell_min_prob = float(cfg["sell_min_prob"]),
        buy_forb      = list(cfg.get("buy_forbidden_hours", [])),
        sell_forb     = list(cfg.get("sell_forbidden_hours", [])),
    )

    df_merged = merge_events_into_bars(bars, events, orch)
    raw    = replay_month(df_merged)
    cb     = apply_cb_elite_v2(raw)
    return cb


def load_best_config(run_dir: Path) -> Optional[Dict[str, Any]]:
    """
    Load BEST_CONFIG for a run. Priority:
    1. run_dir/sweep_production/BEST_CONFIG.json  (written by sweep_is_policy)
    2. reports/elite/archive/v3/sweep_promoted/BEST_CONFIG.json  (global certified)
    """
    candidates = [
        run_dir / "sweep_production" / "BEST_CONFIG.json",
        PROJECT_ROOT / "reports" / "elite" / "archive" / "v3" / "sweep_promoted" / "BEST_CONFIG.json",
    ]
    for p in candidates:
        if p.exists():
            try:
                data = json.loads(p.read_text())
                cfg = data.get("config", data)
                if "buy_min_prob" in cfg:
                    return cfg
            except Exception:
                continue
    return None
