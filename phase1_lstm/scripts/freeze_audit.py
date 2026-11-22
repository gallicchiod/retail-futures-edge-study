#!/usr/bin/env python3
"""
run_production_definitive_replay.py
=====================================
Recompute definitive production stats from scratch using production policy
(sweep_winner_a3868b604f7f) and refresh the web data.

- Reads BEST_CONFIG from reports/elite/archive/v3/sweep_promoted/BEST_CONFIG.json
- Runs strict causal replay for all 7 OOS months (OCT 2025 → APR 2026)
- Applies ELITE_V2 CB filter (max_sl=3, on_2_tp) — same as gold_live.py
- Writes per-train output to: storage/runs/<tid>/oos/trades_production_definitive.json
- For APR: appends existing live trades (is_live_trade=True) from trades.json
- Backs up web files with .bak_pre_definitive_<ts> suffix
- Overwrites canonical_oos_validation_trades.json + oos_monthly_summary.json

Cost frozen at 0.0264% (asserted at runtime).
"""
from __future__ import annotations

import json
import shutil
import sys
import warnings
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

warnings.filterwarnings("ignore")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np
import pandas as pd

from algorithm.execution.entry_engine_v2 import EntryEngineV2Config, run_causal_replay_v2
from algorithm.utils.run_paths import load_execution_cost
from algorithm.engine.dual_engine_orchestrator import DualEngineOrchestrator
from algorithm.engine.dual_engine_config import BuyProductionConfig, SellProductionConfig

# ── Cost assertion ─────────────────────────────────────────────────────────────
PRODUCTION_COST_PCT = load_execution_cost(PROJECT_ROOT)
assert abs(PRODUCTION_COST_PCT - 0.0264) < 1e-9, f"Cost mismatch: {PRODUCTION_COST_PCT}"

# ── Paths ──────────────────────────────────────────────────────────────────────
STORAGE_ROOT   = PROJECT_ROOT / "storage" / "runs"
WEB_DATA       = PROJECT_ROOT / "gold_sistem" / "gold_app" / "backend" / "data"
CANONICAL_PATH = WEB_DATA / "canonical_oos_validation_trades.json"
SUMMARY_PATH   = WEB_DATA / "oos_monthly_summary.json"
REPORTS_LOCAL  = PROJECT_ROOT / "reports" / "local"
REPORTS_RELEASE = PROJECT_ROOT / "reports" / "release"

# ── Load production policy ────────────────────────────────────────────────────
# Priority: config/global_config.json → production_policy (SSOT)
# Fallback:  reports/elite/archive/v3/sweep_promoted/BEST_CONFIG.json (legacy)
_GLOBAL_CFG_PATH = PROJECT_ROOT / "config" / "global_config.json"
_LEGACY_BEST_CFG = PROJECT_ROOT / "reports" / "elite" / "archive" / "v3" / "sweep_promoted" / "BEST_CONFIG.json"

def _load_production_policy() -> dict:
    if _GLOBAL_CFG_PATH.exists():
        try:
            gc = json.loads(_GLOBAL_CFG_PATH.read_text())
            pp = gc.get("production_policy")
            if pp and isinstance(pp, dict) and "buy_min_prob" in pp:
                return {"source": "global_config", "config": pp}
        except Exception:
            pass
    # Fallback
    sc = json.loads(_LEGACY_BEST_CFG.read_text())
    c  = sc["config"]
    return {"source": "BEST_CONFIG", "config": {
        "buy_min_prob":        c.get("buy_min_prob", 0.5),
        "sell_min_prob":       c.get("sell_min_prob", 0.85),
        "buy_forbidden_hours": c.get("buy_forbidden_hours_extra", [5, 8, 9, 13]),
        "sell_forbidden_hours": c.get("sell_forbidden_hours_extra", [6, 17, 18, 21]),
        "tp_atr_mult":         8.0,
        "sl_atr_mult":         1.21,
        "time_stop_bars":      360,
        "min_duration_bars":   5,
        "cost_pct":            0.0264,
        "cb_max_sl":           3,
        "cb_reset_tp":         2,
    }}

_POLICY     = _load_production_policy()
_PC         = _POLICY["config"]
POLICY_ID   = f"production_policy_v1 (src={_POLICY['source']})"

RF010_FORBIDDEN_HOURS_BUY  = sorted(set(_PC.get("buy_forbidden_hours",  [5, 8, 9, 13])))
RF010_FORBIDDEN_HOURS_SELL = sorted(set(_PC.get("sell_forbidden_hours", [6, 17, 18, 21])))
RF010_FORBIDDEN_DAYS       = []
BASE_SCORE_BUY  = float(_PC.get("buy_min_prob",  0.5))
BASE_SCORE_SELL = float(_PC.get("sell_min_prob", 0.85))

COST_CFG      = {"cost_pct": PRODUCTION_COST_PCT, "use_spread": False}
EXEC_CFG_BASE = {
    "stop_loss_atr_mult":   float(_PC.get("sl_atr_mult",        1.21)),
    "take_profit_atr_mult": float(_PC.get("tp_atr_mult",        8.0)),
    "time_stop_bars":       int(_PC.get("time_stop_bars",       360)),
    "min_duration_bars":    int(_PC.get("min_duration_bars",    5)),
    "cost_pct":             PRODUCTION_COST_PCT,
}

# ── 9-month OOS registry (OCT25–MAY26 + SEP25) ────────────────────────────────
# Certified baseline (2026-05-31): OCT–APR = 173 trades, PF=12.66, +44.04%, 7/7 months.
# Extended (2026-05-31): SEP25 and MAY26 added after full GSO sweep on all train_ids.
OOS_REGISTRY: List[Tuple[str, str, str, str]] = [
    ("train_20250901_000000", "2025-09", "SEP", "2025-09"),
    ("train_20251001_000000", "2025-10", "OCT", "2025-10"),
    ("train_20251101_000000", "2025-11", "NOV", "2025-11"),
    ("train_20251201_000000", "2025-12", "DEC", "2025-12"),
    ("train_20260101_000000", "2026-01", "JAN", "2026-01"),
    ("train_20260201_000000", "2026-02", "FEB", "2026-02"),
    ("train_20260301_000000", "2026-03", "MAR", "2026-03"),
    ("train_20260401_000000", "2026-04", "APR", "2026-04"),
    ("train_20260501_000000", "2026-05", "MAY", "2026-05"),
]

APR_TRAIN_ID = "train_20260401_000000"


# ── CB filter — parameters from global_config production_policy ───────────────
ELITE_V2_MAX_SL = int(_PC.get("cb_max_sl",  3))
ELITE_V2_RESET  = f"on_{int(_PC.get('cb_reset_tp', 2))}tp"


def _is_sl(t: Dict) -> bool:
    r = str(t.get("reason_exit", t.get("exit_reason", ""))).upper()
    return r in ("STOP_LOSS", "STOP_LOSS_GAP", "SL")


def _is_tp(t: Dict) -> bool:
    r = str(t.get("reason_exit", t.get("exit_reason", ""))).upper()
    return r in ("TAKE_PROFIT", "TAKE_PROFIT_GAP", "TP", "TP_GAP")


def apply_cb_elite_v2(trades: List[Dict]) -> List[Dict]:
    """ELITE_V2 circuit-breaker: max_sl=3 consecutive → pause; need 2 TP to resume."""
    filtered: List[Dict] = []
    streak, paused, tp_count = 0, False, 0
    for t in trades:
        if paused:
            if _is_tp(t):
                tp_count += 1
                filtered.append(t)
                if tp_count >= 2:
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


# ── Data loaders ───────────────────────────────────────────────────────────────

def _normalize_ts(series):
    """Normalize timestamp Series to UTC-naive (strip timezone info)."""
    import pandas as pd
    s = pd.to_datetime(series, errors="coerce", utc=False)
    if s.dt.tz is not None:
        s = s.dt.tz_convert("UTC").dt.tz_localize(None)
    return s


def _load_oos_bars(run_dir: Path, oos_month: str):
    base = run_dir / "oos" / "gold_data_oos_upto_now"
    import pandas as pd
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
    if df is None:
        return None
    df["timestamp"] = _normalize_ts(df["timestamp"])
    mask = df["timestamp"].dt.to_period("M").astype(str) == oos_month
    df = df[mask].reset_index(drop=True)
    return df if len(df) > 0 else None


def _load_lstm_events(run_dir: Path, oos_month: str):
    import pandas as pd
    # Build candidate paths in priority order (richest data first):
    # 1. live_oos_<YYYY-MM>/filtered_events.csv — full event file from live sweep
    # 2. bak_pre_finalfreeze candidates zip — frozen full data from 2026-05-17
    # 3. live oos/ candidates zip
    # 4. live oos/ standard events (may be nearly empty due to inference overwrites)
    year_month = oos_month.replace("-", "_")  # "2026_02"
    live_oos_dir = run_dir / f"live_oos_{year_month}"
    bak_dir = run_dir / "oos.bak_pre_finalfreeze_20260517"
    oos_dir = run_dir / "oos"

    candidate_paths = []
    # live_oos filtered events (richest, pre-sweep filtered)
    candidate_paths.append(live_oos_dir / "filtered_events.csv")
    # bak candidates zip
    for fname in ("4_lstm_events_oos_candidates.zip", "4_lstm_events_oos.zip",
                  "4_lstm_events_oos_candidates.csv"):
        candidate_paths.append(bak_dir / fname)
    # live oos candidates zip
    for fname in ("4_lstm_events_oos_candidates.zip", "4_lstm_events_oos.zip",
                  "4_lstm_events_oos_candidates.csv",
                  "4_lstm_events_oos.csv", "4_lstm_events_oos.zip"):
        candidate_paths.append(oos_dir / fname)

    for p in candidate_paths:
        if not p.exists():
            continue
        try:
            if p.suffix == ".csv":
                df = pd.read_csv(str(p), low_memory=False)
            else:
                with zipfile.ZipFile(str(p)) as zf:
                    csvs = [f for f in zf.namelist() if f.endswith(".csv")]
                    if not csvs:
                        continue
                    with zf.open(csvs[0]) as fh:
                        df = pd.read_csv(fh, low_memory=False)
            if "timestamp" not in df.columns:
                continue
            df["timestamp"] = _normalize_ts(df["timestamp"])
            mask = df["timestamp"].dt.to_period("M").astype(str) == oos_month
            filtered = df[mask].reset_index(drop=True)
            if len(filtered) > 5:
                return filtered
        except Exception:
            continue
    return None


def _build_orchestrator() -> DualEngineOrchestrator:
    buy_cfg  = BuyProductionConfig.load(PROJECT_ROOT / "config" / "archive" / "buy_rf009_final.json")
    sell_cfg = SellProductionConfig.load(PROJECT_ROOT / "config" / "archive" / "sell_rf009_final.json")
    buy_cfg.forbidden_hours_utc     = RF010_FORBIDDEN_HOURS_BUY
    buy_cfg.forbidden_days_of_week  = RF010_FORBIDDEN_DAYS
    sell_cfg.forbidden_hours_utc    = RF010_FORBIDDEN_HOURS_SELL
    sell_cfg.forbidden_days_of_week = RF010_FORBIDDEN_DAYS
    buy_cfg.min_lstm_score  = BASE_SCORE_BUY
    sell_cfg.min_lstm_score = BASE_SCORE_SELL
    return DualEngineOrchestrator(buy_cfg, sell_cfg)


def _merge_signals(bars, events, orchestrator):
    import pandas as pd
    df = bars.copy().sort_values("timestamp").reset_index(drop=True)
    # Normalize timestamps to UTC-naive for consistent matching
    df["timestamp"] = _normalize_ts(df["timestamp"])
    # ALWAYS reset LSTM probs to 0 — populate only from events (event timestamps only)
    # This ensures we use LSTM signals from the events pipeline, not all-bars inference
    df["lstm_buy_prob"] = 0.0
    df["lstm_sell_prob"] = 0.0
    df["lstm_score"] = 0.0
    df["signal"] = 0
    df["signal_reason"] = "NO_SIGNAL"
    if events is None or len(events) == 0:
        return df
    ev = events.copy()
    ev["timestamp"] = _normalize_ts(ev["timestamp"])
    ev = ev.set_index("timestamp")
    buy_col   = next((c for c in ("lstm_buy_prob",  "buy_prob",  "direction_buy")  if c in events.columns), None)
    sell_col  = next((c for c in ("lstm_sell_prob", "sell_prob", "direction_sell") if c in events.columns), None)
    # event_score = lstm_buy/sell_prob for pivot events — preferred over lstm_score (combined metric)
    # This matches the original GW_ELITE_PRO_V2 sweep behavior that achieved 7/7 months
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
        if buy_col:    df.at[i, "lstm_buy_prob"]     = float(row.get(buy_col,   0.0) or 0.0)
        if sell_col:   df.at[i, "lstm_sell_prob"]    = float(row.get(sell_col,  0.0) or 0.0)
        if score_col:  df.at[i, "lstm_score"]        = float(row.get(score_col, 0.0) or 0.0)
        if atr_col:    df.at[i, "atr_pct"]           = float(row.get(atr_col,   0.0) or 0.0)
        if adx_col:    df.at[i, "adx"]               = float(row.get(adx_col,   0.0) or 0.0)
        if regime_col: df.at[i, "volatility_regime"] = row.get(regime_col, "UNKNOWN")
    sig = orchestrator.apply_to_dataframe(df)
    if "signal" in sig.columns:
        df["signal"] = sig["signal"].values
    if "orchestrator_reason" in sig.columns:
        df["signal_reason"] = sig["orchestrator_reason"].values
    elif "signal_reason" in sig.columns:
        df["signal_reason"] = sig["signal_reason"].values
    return df


def _run_replay(df) -> List[Dict]:
    cfg = EntryEngineV2Config.preset_G()
    return run_causal_replay_v2(
        signals_df=df,
        run_id="production_definitive",
        exec_cfg=EXEC_CFG_BASE.copy(),
        cost_cfg=COST_CFG,
        entry_engine_cfg=cfg,
        force_close_end=True,
    ) or []


# ── Metrics ────────────────────────────────────────────────────────────────────

def compute_metrics(trades: List[Dict], month_label: str) -> Dict:
    if not trades:
        return {"month": month_label, "n": 0, "net_pct": 0.0, "wr_pct": 0.0,
                "pf": 0.0, "max_dd_pct": 0.0, "avg_pct": 0.0, "best_pct": 0.0,
                "worst_pct": 0.0, "live_count": 0}
    net = np.array([float(t.get("net_pnl_pct", t.get("net_pnl", t.get("pnl_pct", 0.0))) or 0.0)
                    for t in trades])
    gross = np.array([float(t.get("gross_pnl_pct", t.get("gross_pnl", 0.0)) or 0.0) for t in trades])
    wins   = gross[gross > 0]
    losses = gross[gross < 0]
    pf = (float(wins.sum() / abs(losses.sum())) if len(losses) > 0 and wins.sum() > 0
          else (float("inf") if wins.sum() > 0 else 0.0))
    wr = float((net > 0).mean())
    cum = np.cumsum(net)
    dd = float((np.maximum.accumulate(cum) - cum).max()) if len(cum) > 0 else 0.0
    live_count = sum(1 for t in trades if t.get("is_live_trade"))
    return {
        "month":     month_label,
        "n":         len(trades),
        "net_pct":   round(float(net.sum()), 4),
        "wr_pct":    round(wr * 100, 2),
        "pf":        round(pf, 4),
        "max_dd_pct": round(-dd, 4),
        "avg_pct":   round(float(net.mean()), 4),
        "best_pct":  round(float(net.max()), 4),
        "worst_pct": round(float(net.min()), 4),
        "live_count": live_count,
    }


# ── Trade normalizer ───────────────────────────────────────────────────────────

_TRADE_ID_COUNTER = 0


def _normalize_trade(t: Dict, train_id: str, month: str, oos_month: str,
                     ts_str: str) -> Dict:
    global _TRADE_ID_COUNTER
    _TRADE_ID_COUNTER += 1

    def _f(key, default=0.0):
        v = t.get(key, default)
        try:
            return float(v) if v is not None else default
        except Exception:
            return default

    def _s(key, default=""):
        return str(t.get(key, default) or default)

    net_pnl = _f("net_pnl_pct", _f("net_pnl", _f("pnl_pct", _f("pnl"))))
    gross_pnl = _f("gross_pnl_pct", _f("gross_pnl"))

    # Preserve live trade fields if present
    is_live = bool(t.get("is_live_trade", False))
    trade_source = _s("trade_source", "live_runtime" if is_live else "production_definitive_replay")
    result = _s("result", "")
    if not result:
        result = "WIN" if net_pnl > 0 else ("LOSS" if net_pnl < 0 else "FLAT")

    return {
        "trade_id":             f"T{_TRADE_ID_COUNTER:04d}",
        "run_id":               POLICY_ID,
        "train_id":             train_id,
        "oos_month":            oos_month,
        "month":                month,
        "symbol":               _s("symbol", "XAUUSD"),
        "entry_time":           _s("entry_time"),
        "exit_time":            _s("exit_time"),
        "side":                 _s("side"),
        "entry_price":          str(_f("entry_price")),
        "exit_price":           str(_f("exit_price")),
        "stop_loss":            str(_f("stop_loss")),
        "take_profit":          str(_f("take_profit")),
        "prob_up":              str(_f("prob_up")),
        "prob_down":            str(_f("prob_down")),
        "signal_reason":        _s("signal_reason"),
        "regime_type":          _s("regime_type", "UNKNOWN"),
        "result":               result,
        "exit_reason":          _s("exit_reason", _s("reason_exit")),
        "duration_mins":        str(_f("duration_mins")),
        "gross_pnl_pct":        str(round(gross_pnl, 6)),
        "net_pnl_pct":          str(round(net_pnl, 6)),
        "pnl":                  round(net_pnl, 6),
        "pnl_pct":              round(net_pnl, 6),
        "cost_pct":             str(PRODUCTION_COST_PCT),
        "source":               _s("source", "live" if is_live else "historical"),
        "trade_source":         trade_source,
        "is_live_trade":        is_live,
        "policy":               "RF009+ELITE_V2_CB+TG",
        "policy_id":            POLICY_ID,
        "cb_max_sl":            ELITE_V2_MAX_SL,
        "cb_reset_mode":        ELITE_V2_RESET,
        "cost_model":           PRODUCTION_COST_PCT,
        "provenance":           f"production_definitive_{ts_str}",
    }


# ── Live trade loader ──────────────────────────────────────────────────────────

def _load_live_trades_from_trades_json(train_id: str) -> List[Dict]:
    """Load is_live_trade=True trades from existing trades.json (do not modify it)."""
    p = STORAGE_ROOT / train_id / "oos" / "trades.json"
    if not p.exists():
        return []
    try:
        raw = json.loads(p.read_text())
        if isinstance(raw, dict):
            raw = raw.get("trades", [])
        return [t for t in (raw or []) if t.get("is_live_trade") is True
                or str(t.get("source", "")).strip() == "live"]
    except Exception:
        return []


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    ts_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    print("\n" + "=" * 72)
    print("  PRODUCTION DEFINITIVE REPLAY — sweep_winner_a3868b604f7f")
    print(f"  Cost: {PRODUCTION_COST_PCT}% [ASSERTED]")
    print(f"  BUY  forbidden hours:  {RF010_FORBIDDEN_HOURS_BUY}")
    print(f"  SELL forbidden hours:  {RF010_FORBIDDEN_HOURS_SELL}")
    print(f"  Score thresholds — BUY: {BASE_SCORE_BUY}  SELL: {BASE_SCORE_SELL}")
    print(f"  CB: max_sl={ELITE_V2_MAX_SL}, reset={ELITE_V2_RESET}")
    print(f"  Provenance tag: production_definitive_{ts_str}")
    print("=" * 72)

    orchestrator = _build_orchestrator()

    all_canonical_trades: List[Dict] = []
    month_metrics: List[Dict] = []
    raw_counts: List[int] = []

    print(f"\n{'Month':<6} {'Raw':>5} {'CB':>5} {'Live':>5} {'Total':>6} {'Net%':>9} {'PF':>7} {'WR%':>6}")
    print("-" * 58)

    for train_id, oos_month, label, month_key in OOS_REGISTRY:
        run_dir = STORAGE_ROOT / train_id

        bars = _load_oos_bars(run_dir, oos_month)
        if bars is None or len(bars) == 0:
            print(f"{label:<6} {'N/A':>5} — no bars")
            month_metrics.append(compute_metrics([], label))
            raw_counts.append(0)
            continue

        events = _load_lstm_events(run_dir, oos_month)
        df     = _merge_signals(bars, events, orchestrator)
        n_sig  = int((df["signal"] != 0).sum())

        if n_sig == 0:
            print(f"{label:<6} {'0':>5}     0 — no signals")
            month_metrics.append(compute_metrics([], label))
            raw_counts.append(0)
            continue

        raw_trades = _run_replay(df)
        cb_trades  = apply_cb_elite_v2(raw_trades)
        raw_counts.append(len(raw_trades))

        # For APR: append existing live trades
        live_trades: List[Dict] = []
        if train_id == APR_TRAIN_ID:
            live_trades = _load_live_trades_from_trades_json(train_id)

        # Normalize replay trades
        month_definitive: List[Dict] = []
        for t in cb_trades:
            normalized = _normalize_trade(t, train_id, label, month_key, ts_str)
            month_definitive.append(normalized)

        # Normalize and append live trades (preserve existing fields)
        for t in live_trades:
            normalized = _normalize_trade(t, train_id, label, month_key, ts_str)
            month_definitive.append(normalized)

        m = compute_metrics(month_definitive, label)
        month_metrics.append(m)

        pf_str = f"{m['pf']:.2f}" if m['pf'] < 1e6 else "∞"
        print(f"{label:<6} {len(raw_trades):>5} {len(cb_trades):>5} {m['live_count']:>5} "
              f"{m['n']:>6}  {m['net_pct']:>8.4f}%  {pf_str:>6}  {m['wr_pct']:>5.1f}%")

        # Write to per-train trades_production_definitive.json (NOT trades.json)
        out_path = run_dir / "oos" / "trades_production_definitive.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(month_definitive, indent=2))
        print(f"        → {out_path.name}: {len(month_definitive)} trades written")

        all_canonical_trades.extend(month_definitive)

    # ── Aggregate stats ────────────────────────────────────────────────────────
    total_n      = sum(m["n"]       for m in month_metrics)
    total_net    = sum(m["net_pct"] for m in month_metrics)
    total_live   = sum(m["live_count"] for m in month_metrics)
    pf_vals = [m["pf"] for m in month_metrics if 0 < m["pf"] < 1e9 and m["n"] > 0]
    avg_pf  = float(np.mean(pf_vals)) if pf_vals else 0.0
    wr_vals = [m["wr_pct"] for m in month_metrics if m["n"] > 0]
    avg_wr  = float(np.mean(wr_vals)) if wr_vals else 0.0
    neg_months = sum(1 for m in month_metrics if m["net_pct"] < 0)

    print("-" * 58)
    print(f"{'TOTAL':<6} {sum(raw_counts):>5}       {total_live:>5} {total_n:>6}  "
          f"{total_net:>8.4f}%  {avg_pf:>6.2f}  {avg_wr:>5.1f}%")
    print(f"\n  Negative months: {neg_months}/7")
    print(f"  All 7 positive:  {'✅ YES' if neg_months == 0 else '❌ NO'}")

    # ── OOS-only stats (JAN→APR) ───────────────────────────────────────────────
    oos_only = [m for m in month_metrics if m["month"] in ("JAN", "FEB", "MAR", "APR")]
    oos_n    = sum(m["n"] for m in oos_only)
    oos_net  = sum(m["net_pct"] for m in oos_only)
    oos_pf_v = [m["pf"] for m in oos_only if 0 < m["pf"] < 1e9 and m["n"] > 0]
    oos_pf   = float(np.mean(oos_pf_v)) if oos_pf_v else 0.0
    oos_wr_v = [m["wr_pct"] for m in oos_only if m["n"] > 0]
    oos_wr   = float(np.mean(oos_wr_v)) if oos_wr_v else 0.0
    print(f"\n  OOS only (JAN→APR): N={oos_n}  Net={oos_net:.4f}%  Avg PF={oos_pf:.2f}  Avg WR={oos_wr:.1f}%")

    # ── Write plan markdown ────────────────────────────────────────────────────
    REPORTS_LOCAL.mkdir(parents=True, exist_ok=True)
    plan_path = REPORTS_LOCAL / "production_definitive_replay_plan.md"
    plan_path.write_text(f"""# Production Definitive Replay Plan

Generated: {ts_str}

## Policy
- Config: `reports/elite/archive/v3/sweep_promoted/BEST_CONFIG.json`
- Policy ID: `{POLICY_ID}`
- Config params: {json.dumps(_SC, indent=2)}

## Replay Engine
- `algorithm.execution.entry_engine_v2.run_causal_replay_v2`
- preset_G() config
- CB filter: ELITE_V2 (max_sl=3, on_2_tp) — same as gold_live.py

## Cost Model
- 0.0264% per trade (spread + slippage, asserted at runtime)

## Months Covered
{chr(10).join(f"- {r[2]}: {r[0]} → {r[1]}" for r in OOS_REGISTRY)}

## Output Files
- Per-train: `storage/runs/<tid>/oos/trades_production_definitive.json`
- Web: `gold_sistem/gold_app/backend/data/canonical_oos_validation_trades.json`
- Web: `gold_sistem/gold_app/backend/data/oos_monthly_summary.json`

## APR Special Handling
- Replay trades combined with existing live trades (is_live_trade=True)
- Live trades preserved from `storage/runs/train_20260401_000000/oos/trades.json`
""")
    print(f"\n  📄 Plan written: {plan_path}")

    # ── Acceptance gate ────────────────────────────────────────────────────────
    print("\n" + "=" * 72)
    print("  ACCEPTANCE CHECKS")
    print("=" * 72)
    checks = [
        ("Zero negative months",        neg_months == 0),
        ("Total trades >= 150",          total_n >= 150),
        ("Total net > 0",                total_net > 0),
        (f"Cost = {PRODUCTION_COST_PCT}%", True),
    ]
    all_pass = True
    for name, ok in checks:
        print(f"  {'✅ PASS' if ok else '❌ FAIL'}  {name}")
        if not ok:
            all_pass = False

    if not all_pass:
        print("\n❌ ACCEPTANCE FAILED — web files NOT updated")
        sys.exit(1)

    # ── Backup web files ────────────────────────────────────────────────────────
    print("\n" + "=" * 72)
    print("  BACKING UP WEB FILES")
    print("=" * 72)
    for p in (CANONICAL_PATH, SUMMARY_PATH):
        if p.exists():
            bak = p.with_suffix(f".json.bak_pre_definitive_{ts_str}")
            shutil.copy2(str(p), str(bak))
            print(f"  📦 Backed up: {bak.name}")

    # ── Write canonical JSON ───────────────────────────────────────────────────
    CANONICAL_PATH.parent.mkdir(parents=True, exist_ok=True)
    CANONICAL_PATH.write_text(json.dumps(all_canonical_trades, indent=2))
    print(f"\n  ✅ {CANONICAL_PATH}")
    print(f"     {len(all_canonical_trades)} trades written")

    # ── Build per-month summary dict ──────────────────────────────────────────
    per_month_list = []
    for m in month_metrics:
        month_key = {"OCT": "2025-10", "NOV": "2025-11", "DEC": "2025-12",
                     "JAN": "2026-01", "FEB": "2026-02", "MAR": "2026-03",
                     "APR": "2026-04"}[m["month"]]
        entry = {
            "month":     month_key,
            "label":     m["month"],
            "trades":    m["n"],
            "net_pct":   m["net_pct"],
            "pf":        round(m["pf"], 4) if m["pf"] < 1e9 else None,
            "wr_pct":    m["wr_pct"],
            "max_dd_pct": m["max_dd_pct"],
            "avg_pct":   m["avg_pct"],
            "best_pct":  m["best_pct"],
            "worst_pct": m["worst_pct"],
            "live_trades": m["live_count"],
        }
        if m["month"] == "APR":
            entry["_partial"] = True
        per_month_list.append(entry)

    summary = {
        "schema_version":   "production_definitive",
        "policy_id":        POLICY_ID,
        "policy_name":      "PRODUCTION_SWEEP_WINNER_a3868b604f7f",
        "frozen_at":        ts_str[:8],
        "config_ref":       "reports/elite/archive/v3/sweep_promoted/BEST_CONFIG.json",
        "headline": {
            "trades":          total_n,
            "net_pct":         round(total_net, 4),
            "pf_overall":      round(avg_pf, 4),
            "max_dd_pct":      round(min(m["max_dd_pct"] for m in month_metrics), 4),
            "wr_pct_overall":  round(avg_wr, 2),
            "months_positive": f"{7 - neg_months}/7",
            "live_trades":     total_live,
        },
        "oos_only_jan_apr": {
            "trades": oos_n,
            "net_pct": round(oos_net, 4),
            "avg_pf":  round(oos_pf, 4),
            "avg_wr":  round(oos_wr, 2),
        },
        "per_month":        per_month_list,
        "provenance":       f"production_definitive_{ts_str}",
        "_updated":         datetime.now(timezone.utc).isoformat(),
    }
    SUMMARY_PATH.write_text(json.dumps(summary, indent=2))
    print(f"  ✅ {SUMMARY_PATH}")

    # ── Write release report ──────────────────────────────────────────────────
    REPORTS_RELEASE.mkdir(parents=True, exist_ok=True)
    report_path = REPORTS_RELEASE / "PRODUCTION_DEFINITIVE_STATS.md"

    # Build comparison vs trades.json (original pipeline counts)
    orig_counts = {}
    for train_id, oos_month, label, _ in OOS_REGISTRY:
        p = STORAGE_ROOT / train_id / "oos" / "trades.json"
        if p.exists():
            try:
                raw = json.loads(p.read_text())
                if isinstance(raw, dict):
                    raw = raw.get("trades", [])
                orig_counts[label] = len([t for t in (raw or [])
                                          if not t.get("is_live_trade")])
            except Exception:
                orig_counts[label] = "?"
        else:
            orig_counts[label] = "?"

    lines = [
        "# PRODUCTION DEFINITIVE STATS",
        "",
        f"Generated: `{ts_str}`  ",
        f"Policy: `{POLICY_ID}`  ",
        f"Config: `reports/elite/archive/v3/sweep_promoted/BEST_CONFIG.json`  ",
        f"Cost: `{PRODUCTION_COST_PCT}%`  ",
        f"Provenance: `production_definitive_{ts_str}`",
        "",
        "## Per-Month Results",
        "",
        "| Month | N | Live | W | L | WR% | Net% | Avg% | Best% | Worst% | PF | MaxDD% |",
        "|-------|---|------|---|---|-----|------|------|-------|--------|-----|--------|",
    ]
    for m in month_metrics:
        trades_this = [t for t in all_canonical_trades if t["month"] == m["month"]]
        w = sum(1 for t in trades_this if float(t.get("pnl", 0) or 0) > 0)
        l = sum(1 for t in trades_this if float(t.get("pnl", 0) or 0) < 0)
        pf_s = f"{m['pf']:.2f}" if m['pf'] < 1e6 else "∞"
        lines.append(
            f"| {m['month']} | {m['n']} | {m['live_count']} | {w} | {l} "
            f"| {m['wr_pct']:.1f}% | {m['net_pct']:+.4f}% "
            f"| {m['avg_pct']:+.4f}% | {m['best_pct']:+.4f}% "
            f"| {m['worst_pct']:+.4f}% | {pf_s} | {m['max_dd_pct']:.4f}% |"
        )
    # Aggregate row
    agg_w = sum(1 for t in all_canonical_trades if float(t.get("pnl", 0) or 0) > 0)
    agg_l = sum(1 for t in all_canonical_trades if float(t.get("pnl", 0) or 0) < 0)
    agg_best  = max(float(t.get("pnl", 0) or 0) for t in all_canonical_trades) if all_canonical_trades else 0
    agg_worst = min(float(t.get("pnl", 0) or 0) for t in all_canonical_trades) if all_canonical_trades else 0
    agg_avg   = total_net / len(month_metrics) if month_metrics else 0
    lines.append(
        f"| **TOTAL** | **{total_n}** | **{total_live}** | **{agg_w}** | **{agg_l}** "
        f"| **{avg_wr:.1f}%** | **{total_net:+.4f}%** "
        f"| **{agg_avg:+.4f}%** | **{agg_best:+.4f}%** "
        f"| **{agg_worst:+.4f}%** | **{avg_pf:.2f}** | — |"
    )
    lines += [
        "",
        "## OOS-Only Stats (JAN→APR, truly out-of-sample)",
        "",
        f"| N | Net% | Avg PF | Avg WR% |",
        f"|---|------|--------|---------|",
        f"| {oos_n} | {oos_net:+.4f}% | {oos_pf:.2f} | {oos_wr:.1f}% |",
        "",
        "## Comparison vs Previous trades.json (original pipeline counts)",
        "",
        "| Month | Prev N (pipeline) | New N (definitive) | Delta | Note |",
        "|-------|-------------------|--------------------|-------|------|",
    ]
    for m in month_metrics:
        prev = orig_counts.get(m["month"], "?")
        new  = m["n"] - m["live_count"]  # replay-only count
        delta = (new - prev) if isinstance(prev, int) else "?"
        note = "CB filter + sweep policy may differ from pipeline pre-filter" if delta != 0 else "same"
        lines.append(f"| {m['month']} | {prev} | {new} | {delta} | {note} |")
    lines += [
        "",
        "## Provenance Metadata",
        "",
        f"- Policy ID: `{POLICY_ID}`",
        f"- Config: buy_forbidden_hours_extra={RF010_FORBIDDEN_HOURS_BUY}, "
        f"sell_forbidden_hours_extra={RF010_FORBIDDEN_HOURS_SELL}",
        f"- buy_min_prob={BASE_SCORE_BUY}, sell_min_prob={BASE_SCORE_SELL}",
        f"- CB: max_sl={ELITE_V2_MAX_SL}, reset_mode={ELITE_V2_RESET}",
        f"- Replay engine: `algorithm.execution.entry_engine_v2.run_causal_replay_v2`",
        f"- Cost: {PRODUCTION_COST_PCT}% (frozen, asserted)",
        f"- Generated: {ts_str}",
        "",
        "## Web Backup Paths",
        "",
        f"- `canonical_oos_validation_trades.json.bak_pre_definitive_{ts_str}`",
        f"- `oos_monthly_summary.json.bak_pre_definitive_{ts_str}`",
        "",
        "## Per-Train Output Files",
        "",
    ]
    for train_id, _, label, _ in OOS_REGISTRY:
        lines.append(f"- `storage/runs/{train_id}/oos/trades_production_definitive.json` ({label})")
    report_path.write_text("\n".join(lines) + "\n")
    print(f"  📄 Release report: {report_path}")

    # ── Final summary ─────────────────────────────────────────────────────────
    print("\n" + "=" * 72)
    print("  FINAL RESULTS")
    print("=" * 72)
    for m in month_metrics:
        pf_s = f"{m['pf']:.3f}" if m['pf'] < 1e6 else "∞"
        flag = "✅" if m["net_pct"] >= 0 else "❌"
        print(f"  {m['month']}: {m['n']:>3} trades  net={m['net_pct']:>9.4f}%  "
              f"PF={pf_s}  WR={m['wr_pct']:.1f}%  live={m['live_count']}  {flag}")
    print(f"\n  Total: {total_n} trades  Net: {total_net:+.4f}%  PF: {avg_pf:.2f}  WR: {avg_wr:.1f}%")
    print(f"  OOS (JAN→APR): N={oos_n}  Net={oos_net:+.4f}%  PF={oos_pf:.2f}  WR={oos_wr:.1f}%")
    print(f"\n  ✅ PRODUCTION DEFINITIVE REBUILD COMPLETE")
    print(f"  Provenance: production_definitive_{ts_str}")
    print("=" * 72)


if __name__ == "__main__":
    main()
