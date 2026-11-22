#!/usr/bin/env python3
"""
gold_sweep_optimizer.py  — GSO v1
==================================
Gold Sweep Optimizer: single definitive sweep that replaces all legacy
sweep_signals / elite_sweep_engine / canonical_replay_engine sweeps.

Design:
  - Uses IDENTICAL replay engine as freeze_audit.py (same imports)
  - Precomputes merged IS frame once (expensive), then applies each config
    as a fast vectorized numpy signal filter — O(n_configs × replay_cost)
    instead of O(n_configs × merge_cost + replay_cost)
  - IS sweep: find best (buy_min_prob, sell_min_prob, buy_forb, sell_forb)
  - OOS gate: top-K IS candidates validated on preceding OOS months
  - Output: storage/runs/<train_id>/sweep/BEST_CONFIG.json

Usage (standalone):
  python scripts/gold_sweep_optimizer.py --train-id train_20260301_000000
  python scripts/gold_sweep_optimizer.py --train-id train_20260301_000000 --mode full
  python scripts/gold_sweep_optimizer.py --all

Called from gold_train.py:
  from scripts.gold_sweep_optimizer import run_gso
  best = run_gso(train_id, run_dir, mode="quick")
"""
from __future__ import annotations

import hashlib
import json
import warnings
from datetime import datetime, timezone
from itertools import product
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.freeze_audit import (
    OOS_REGISTRY,
    _load_lstm_events,
    _load_oos_bars,
    _run_replay,
    apply_cb_elite_v2,
    _normalize_ts,
)

# ── Sweep grid ─────────────────────────────────────────────────────────────────

_BUY_PROBS_QUICK  = [0.40, 0.50, 0.60, 0.70, 0.80]
_SELL_PROBS_QUICK = [0.70, 0.80, 0.85, 0.90, 0.95]
_BUY_FORB_QUICK   = [[], [5, 8, 9, 13]]       # 2 sets keeps grid at 50
_SELL_FORB_QUICK  = [[], [6, 17, 18, 21]]

_BUY_PROBS_FULL   = [0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90]
_SELL_PROBS_FULL  = [0.65, 0.70, 0.75, 0.80, 0.85, 0.88, 0.90, 0.92, 0.95]
_BUY_FORB_SETS    = [[], [5, 8, 9, 13], [8, 9], [5, 8]]
_SELL_FORB_SETS   = [[], [6, 17, 18, 21], [17, 18, 21], [6, 17]]

_MIN_TRADES_IS  = 10
_TOP_K_OOS      = 5
_MIN_OOS_MONTHS = 2


def _grid(mode: str) -> list[tuple]:
    if mode == "full":
        bp, sp, bfs, sfs = _BUY_PROBS_FULL, _SELL_PROBS_FULL, _BUY_FORB_SETS, _SELL_FORB_SETS
    else:
        bp, sp, bfs, sfs = _BUY_PROBS_QUICK, _SELL_PROBS_QUICK, _BUY_FORB_QUICK, _SELL_FORB_QUICK
    seen: set[str] = set()
    out: list[tuple] = []
    for b, s, bf, sf in product(bp, sp, bfs, sfs):
        key = f"{b}:{s}:{sorted(bf)}:{sorted(sf)}"
        if key not in seen:
            seen.add(key)
            out.append((b, s, list(bf), list(sf)))
    return out


# ── Precomputed IS frame ───────────────────────────────────────────────────────

def _load_is_events(run_dir: Path) -> pd.DataFrame | None:
    p = run_dir / "4_lstm_events.csv"
    if not p.exists():
        return None
    df = pd.read_csv(str(p), low_memory=False)
    if "lstm_buy_prob" not in df.columns:
        return None
    df["timestamp"] = _normalize_ts(df["timestamp"])
    return df if len(df) > 10 else None


def _load_is_bars(run_dir: Path) -> pd.DataFrame | None:
    p = run_dir / "1_raw.csv"
    if not p.exists():
        return None
    df = pd.read_csv(str(p), low_memory=False)
    if "timestamp" not in df.columns:
        return None
    # utc=True handles mixed-timezone timestamps present in some raw files
    try:
        s = pd.to_datetime(df["timestamp"], errors="coerce", utc=True)
        df["timestamp"] = s.dt.tz_localize(None)
    except Exception:
        df["timestamp"] = _normalize_ts(df["timestamp"])
    return df if len(df) > 0 else None


def _precompute_is_frame(run_dir: Path) -> dict[str, Any] | None:
    """Load IS data and build a precomputed frame with all arrays needed for sweep.

    Returns a dict with:
      'bars_df'     — merged IS frame (OHLCV + probabilities + ATR etc.)
      'hours'       — np.ndarray of UTC hours for each bar
      'buy_probs'   — np.ndarray float64
      'sell_probs'  — np.ndarray float64
      'n_bars'      — total bar count
    """
    is_events = _load_is_events(run_dir)
    if is_events is None:
        return None
    is_bars = _load_is_bars(run_dir)
    if is_bars is None:
        return None

    # Filter bars to IS months covered by events
    is_months = is_events["timestamp"].dt.to_period("M").unique()
    bars = is_bars[is_bars["timestamp"].dt.to_period("M").isin(is_months)].copy()
    bars = bars.sort_values("timestamp").reset_index(drop=True)

    # Merge event probabilities onto bars (same logic as freeze_audit._merge_signals,
    # but without the orchestrator call — we vectorize that ourselves)
    bars["lstm_buy_prob"]  = 0.0
    bars["lstm_sell_prob"] = 0.0
    bars["lstm_score"]     = 0.0
    bars["signal"]         = 0
    bars["signal_reason"]  = "NO_SIGNAL"

    # Copy atr_pct, adx, volatility_regime from events onto matching bar timestamps
    ev = is_events.copy()
    ev["timestamp"] = _normalize_ts(ev["timestamp"])
    ev_indexed = ev.set_index("timestamp")

    buy_col    = next((c for c in ("lstm_buy_prob",  "buy_prob",  "direction_buy")  if c in ev.columns), None)
    sell_col   = next((c for c in ("lstm_sell_prob", "sell_prob", "direction_sell") if c in ev.columns), None)
    score_col  = next((c for c in ("event_score", "lstm_event_score", "lstm_score", "score") if c in ev.columns), None)
    atr_col    = next((c for c in ("atr_pct", "atr") if c in ev.columns), None)
    adx_col    = "adx" if "adx" in ev.columns else None
    regime_col = next((c for c in ("volatility_regime", "regime_type") if c in ev.columns), None)

    for i, ts in enumerate(bars["timestamp"]):
        if ts not in ev_indexed.index:
            continue
        row = ev_indexed.loc[ts]
        if isinstance(row, pd.DataFrame):
            row = row.iloc[0]
        if buy_col:   bars.at[i, "lstm_buy_prob"]  = float(row.get(buy_col,   0.0) or 0.0)
        if sell_col:  bars.at[i, "lstm_sell_prob"] = float(row.get(sell_col,  0.0) or 0.0)
        if score_col: bars.at[i, "lstm_score"]     = float(row.get(score_col, 0.0) or 0.0)
        if atr_col:   bars.at[i, "atr_pct"]        = float(row.get(atr_col,   0.0) or 0.0)
        if adx_col:   bars.at[i, "adx"]            = float(row.get(adx_col,   0.0) or 0.0)
        if regime_col:
            bars.at[i, "volatility_regime"] = row.get(regime_col, "UNKNOWN")

    # Extract numpy arrays for fast per-config signal application
    buy_probs  = bars["lstm_buy_prob"].to_numpy(float)
    sell_probs = bars["lstm_sell_prob"].to_numpy(float)
    ts_utc     = pd.to_datetime(bars["timestamp"], utc=True, errors="coerce")
    hours      = ts_utc.dt.hour.to_numpy(int)

    return {
        "bars_df":   bars,
        "buy_probs": buy_probs,
        "sell_probs": sell_probs,
        "hours":     hours,
        "n_bars":    len(bars),
    }


# ── Fast vectorized signal application ────────────────────────────────────────

def _apply_signals_fast(
    precomp: dict[str, Any],
    buy_min: float,
    sell_min: float,
    buy_forb: list[int],
    sell_forb: list[int],
) -> pd.DataFrame:
    """Apply threshold + hour filter on precomputed arrays. Returns df with 'signal' set.

    This is equivalent to orchestrator.apply_to_dataframe() for the buy/sell threshold
    + forbidden-hours combination, but runs in O(n) vectorized numpy instead of a Python loop.
    Conflict resolution (both BUY and SELL fire at same bar): prefer the higher probability.
    """
    bp   = precomp["buy_probs"]
    sp   = precomp["sell_probs"]
    hrs  = precomp["hours"]
    n    = precomp["n_bars"]
    df   = precomp["bars_df"].copy()

    buy_forb_set  = set(int(h) for h in buy_forb)
    sell_forb_set = set(int(h) for h in sell_forb)

    buy_ok  = (bp >= buy_min)
    sell_ok = (sp >= sell_min)

    if buy_forb_set:
        buy_ok  &= ~np.isin(hrs, np.array(sorted(buy_forb_set),  dtype=int))
    if sell_forb_set:
        sell_ok &= ~np.isin(hrs, np.array(sorted(sell_forb_set), dtype=int))

    signals = np.zeros(n, dtype=int)
    # Both fire: pick higher probability
    both = buy_ok & sell_ok
    signals[buy_ok  & ~both] = 1
    signals[sell_ok & ~both] = -1
    # conflict: prefer whichever prob is higher
    signals[both & (bp >= sp)] = 1
    signals[both & (bp < sp)]  = -1

    df["signal"] = signals
    df["signal_reason"] = np.where(signals == 1, "BUY_FAST",
                          np.where(signals == -1, "SELL_FAST", "NO_SIGNAL"))
    return df


# ── Metrics ────────────────────────────────────────────────────────────────────

def _metrics(trades: list[dict]) -> dict[str, Any]:
    if not trades:
        return {"n": 0, "net": 0.0, "pf": 0.0, "wr": 0.0, "score": -999.0}
    nets  = [float(t.get("net_pnl_pct", t.get("net_pnl", t.get("pnl_pct", 0.0))) or 0.0) for t in trades]
    gross = [float(t.get("gross_pnl_pct", t.get("gross_pnl", 0.0)) or 0.0)                for t in trades]
    wins  = sum(g for g in gross if g > 0)
    loss  = abs(sum(g for g in gross if g < 0))
    pf    = (wins / loss) if loss > 0 else (999.0 if wins > 0 else 0.0)
    net   = sum(nets)
    wr    = sum(1 for n in nets if n > 0) / len(nets)
    n     = len(trades)
    pf_cap = min(pf, 5.0)
    score  = net * np.log1p(n) * pf_cap / 5.0
    return {"n": n, "net": round(net, 4), "pf": round(pf, 4),
            "wr": round(wr, 4), "score": round(score, 6)}


def _config_id(buy: float, sell: float, bf: list, sf: list) -> str:
    s = json.dumps({"b": buy, "s": sell, "bf": sorted(bf), "sf": sorted(sf)}, sort_keys=True)
    return hashlib.md5(s.encode()).hexdigest()[:12]


# ── OOS siblings (preceding months for validation) ────────────────────────────

def _oos_siblings(train_id: str) -> list[tuple[str, str, str]]:
    all_entries = list(OOS_REGISTRY)
    idx = next((i for i, (tid, *_) in enumerate(all_entries) if tid == train_id), None)
    if idx is None:
        return []
    start = max(0, idx - 3)
    return [(tid, oos_month, label) for tid, oos_month, label, _ in all_entries[start:idx]]


def _eval_oos_candidate(
    candidate: dict,
    siblings: list[tuple[str, str, str]],
) -> tuple[list[float], int]:
    """Evaluate a candidate config on each OOS sibling. Returns (oos_nets, n_positive)."""
    buy, sell = candidate["buy"], candidate["sell"]
    bf, sf    = candidate["buy_forb"], candidate["sell_forb"]
    oos_nets: list[float] = []

    for oos_tid, oos_month, _ in siblings:
        oos_run = PROJECT_ROOT / "storage" / "runs" / oos_tid
        oos_bars   = _load_oos_bars(oos_run, oos_month)
        oos_events = _load_lstm_events(oos_run, oos_month)
        if oos_bars is None or oos_events is None or len(oos_bars) == 0:
            continue

        # Precompute OOS frame then apply config (same fast path)
        oos_precomp = _build_oos_precomp(oos_bars, oos_events)
        if oos_precomp is None:
            continue
        df  = _apply_signals_fast(oos_precomp, buy, sell, bf, sf)
        raw = _run_replay(df)
        cb  = apply_cb_elite_v2(raw)
        m   = _metrics(cb)
        oos_nets.append(m["net"])

    n_pos = sum(1 for x in oos_nets if x > 0)
    return oos_nets, n_pos


def _build_oos_precomp(bars: pd.DataFrame, events: pd.DataFrame) -> dict[str, Any] | None:
    """Build precomputed frame for OOS data (same structure as IS precomp)."""
    bars = bars.copy().sort_values("timestamp").reset_index(drop=True)
    bars["lstm_buy_prob"]  = 0.0
    bars["lstm_sell_prob"] = 0.0
    bars["lstm_score"]     = 0.0
    bars["signal"]         = 0
    bars["signal_reason"]  = "NO_SIGNAL"

    ev = events.copy()
    ev["timestamp"] = _normalize_ts(ev["timestamp"])
    ev_indexed = ev.set_index("timestamp")

    buy_col    = next((c for c in ("lstm_buy_prob",  "buy_prob",  "direction_buy")  if c in ev.columns), None)
    sell_col   = next((c for c in ("lstm_sell_prob", "sell_prob", "direction_sell") if c in ev.columns), None)
    score_col  = next((c for c in ("event_score", "lstm_event_score", "lstm_score", "score") if c in ev.columns), None)
    atr_col    = next((c for c in ("atr_pct", "atr") if c in ev.columns), None)
    adx_col    = "adx" if "adx" in ev.columns else None
    regime_col = next((c for c in ("volatility_regime", "regime_type") if c in ev.columns), None)

    for i, ts in enumerate(bars["timestamp"]):
        if ts not in ev_indexed.index:
            continue
        row = ev_indexed.loc[ts]
        if isinstance(row, pd.DataFrame):
            row = row.iloc[0]
        if buy_col:   bars.at[i, "lstm_buy_prob"]  = float(row.get(buy_col,   0.0) or 0.0)
        if sell_col:  bars.at[i, "lstm_sell_prob"] = float(row.get(sell_col,  0.0) or 0.0)
        if score_col: bars.at[i, "lstm_score"]     = float(row.get(score_col, 0.0) or 0.0)
        if atr_col:   bars.at[i, "atr_pct"]        = float(row.get(atr_col,   0.0) or 0.0)
        if adx_col:   bars.at[i, "adx"]            = float(row.get(adx_col,   0.0) or 0.0)
        if regime_col:
            bars.at[i, "volatility_regime"] = row.get(regime_col, "UNKNOWN")

    buy_probs  = bars["lstm_buy_prob"].to_numpy(float)
    sell_probs = bars["lstm_sell_prob"].to_numpy(float)
    ts_utc     = pd.to_datetime(bars["timestamp"], utc=True, errors="coerce")
    hours      = ts_utc.dt.hour.to_numpy(int)

    return {
        "bars_df":    bars,
        "buy_probs":  buy_probs,
        "sell_probs": sell_probs,
        "hours":      hours,
        "n_bars":     len(bars),
    }


# ── Main entry point ───────────────────────────────────────────────────────────

def run_gso(
    train_id: str,
    run_dir: Path | None = None,
    mode: str = "quick",
    verbose: bool = True,
) -> dict[str, Any] | None:
    """Run Gold Sweep Optimizer for a single train_id.

    Returns BEST_CONFIG dict (same schema as BEST_CONFIG.json) or None.
    Writes to storage/runs/<train_id>/sweep/BEST_CONFIG.json.
    """
    if run_dir is None:
        run_dir = PROJECT_ROOT / "storage" / "runs" / train_id

    # ── Load and precompute IS frame (once) ───────────────────────────────────
    if verbose:
        print(f"\n{'='*60}")
        print(f"[GSO] {train_id}  mode={mode}")

    precomp = _precompute_is_frame(run_dir)
    if precomp is None:
        if verbose:
            print(f"[GSO] {train_id}: missing IS data — skip")
        return None

    grid = _grid(mode)
    if verbose:
        print(f"  IS events merged: {precomp['n_bars']} bars")
        print(f"  Grid: {len(grid)} configs")
        print(f"{'='*60}")

    # ── IS sweep (fast path) ─────────────────────────────────────────────────
    results: list[dict] = []
    for i, (buy, sell, bf, sf) in enumerate(grid):
        if verbose and i > 0 and i % max(1, len(grid) // 4) == 0:
            print(f"  progress: {i}/{len(grid)}")
        df  = _apply_signals_fast(precomp, buy, sell, bf, sf)
        raw = _run_replay(df)
        cb  = apply_cb_elite_v2(raw)
        m   = _metrics(cb)
        if m["n"] < _MIN_TRADES_IS:
            continue
        results.append({
            "config_id": _config_id(buy, sell, bf, sf),
            "buy":       buy,
            "sell":      sell,
            "buy_forb":  sorted(bf),
            "sell_forb": sorted(sf),
            "is_n":      m["n"],
            "is_net":    m["net"],
            "is_pf":     m["pf"],
            "is_wr":     m["wr"],
            "is_score":  m["score"],
        })

    if not results:
        if verbose:
            print(f"[GSO] {train_id}: no valid IS configs found")
        return None

    results.sort(key=lambda r: r["is_score"], reverse=True)

    if verbose:
        print(f"\n  IS top 5 (score = net × log(1+n) × min(PF,5)/5):")
        print(f"  {'buy':>5} {'sell':>5} {'n':>5} {'net%':>8} {'PF':>6} {'score':>9}")
        for r in results[:5]:
            print(f"  {r['buy']:>5.2f} {r['sell']:>5.2f} {r['is_n']:>5} "
                  f"{r['is_net']:>+8.3f}% {r['is_pf']:>6.3f} {r['is_score']:>9.4f}")

    # ── OOS stability gate ────────────────────────────────────────────────────
    siblings = _oos_siblings(train_id)
    top_k    = results[:_TOP_K_OOS]
    best     = None

    if siblings:
        if verbose:
            print(f"\n  OOS gate ({len(siblings)} preceding months):")
        for candidate in top_k:
            oos_nets, n_pos = _eval_oos_candidate(candidate, siblings)
            n_months = len(oos_nets)
            pass_gate = (n_months >= _MIN_OOS_MONTHS and n_pos >= n_months - 1)
            if verbose:
                ok = "✅" if pass_gate else "❌"
                nets_s = " ".join(f"{x:+.2f}%" for x in oos_nets)
                print(f"  {ok} cid={candidate['config_id']} "
                      f"b={candidate['buy']} s={candidate['sell']} "
                      f"oos=[{nets_s}] pos={n_pos}/{n_months}")
            if pass_gate:
                best = candidate
                break
        if best is None:
            if verbose:
                print("  ⚠️  No OOS gate passed — using top IS result")
            best = top_k[0]
    else:
        best = top_k[0]
        if verbose:
            print("  No OOS siblings available — using top IS result")

    # ── Write output ──────────────────────────────────────────────────────────
    sweep_dir = run_dir / "sweep"
    sweep_dir.mkdir(parents=True, exist_ok=True)

    best_config = {
        "schema":         "gso_v1",
        "generated_at":   datetime.now(timezone.utc).isoformat(),
        "train_id":       train_id,
        "mode":           mode,
        "config_id":      best["config_id"],
        "config": {
            "buy_min_prob":               best["buy"],
            "sell_min_prob":              best["sell"],
            "buy_forbidden_hours_extra":  best["buy_forb"],
            "sell_forbidden_hours_extra": best["sell_forb"],
        },
        "is_metrics": {
            "n":     best["is_n"],
            "net":   best["is_net"],
            "pf":    best["is_pf"],
            "wr":    best["is_wr"],
            "score": best["is_score"],
        },
        "sweep_results_top5": [
            {k: v for k, v in r.items()} for r in results[:5]
        ],
    }

    out = sweep_dir / "BEST_CONFIG.json"
    out.write_text(json.dumps(best_config, indent=2), encoding="utf-8")

    if verbose:
        print(f"\n  ✅ {out}")
        print(f"     buy={best['buy']}  sell={best['sell']}")
        print(f"     buy_forb={best['buy_forb']}  sell_forb={best['sell_forb']}")
        print(f"     IS: n={best['is_n']}  net={best['is_net']:+.3f}%  pf={best['is_pf']:.3f}")

    return best_config


def run_gso_all(mode: str = "quick", verbose: bool = True) -> None:
    print(f"\n{'='*60}")
    print(f"GSO v1 — ALL MONTHS  mode={mode}")
    print(f"{'='*60}")
    for tid, oos_month, label, _ in OOS_REGISTRY:
        run_gso(train_id=tid, mode=mode, verbose=verbose)


# ── CLI ────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Gold Sweep Optimizer v1")
    parser.add_argument("--train-id", default=None)
    parser.add_argument("--all",      action="store_true")
    parser.add_argument("--mode",     default="quick", choices=["quick", "full"])
    parser.add_argument("--quiet",    action="store_true")
    args = parser.parse_args()

    if args.all:
        run_gso_all(mode=args.mode, verbose=not args.quiet)
    elif args.train_id:
        run_gso(train_id=args.train_id, mode=args.mode, verbose=not args.quiet)
    else:
        parser.print_help()
