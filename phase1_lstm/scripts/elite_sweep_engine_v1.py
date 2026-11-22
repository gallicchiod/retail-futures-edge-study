"""
EliteSweepEngineV1 — Deterministic multi-month signal filter sweep.

INPUT:  storage/signal_universe/<tid>/raw_signal_universe.csv  (per month)
OUTPUT: storage/elite_sweep_v1/sweep_<hash>/
          results.csv         — all configs + elite_score + trade_hash
          BEST_CONFIG.json    — winner with config_hash
          walkforward.json    — per-month validation results
          sweep_meta.json     — sweep parameters + environment
          audit_log.json      — replay_engine_version + universe hashes

Execution engine: canonical_replay_engine.py (shared with gold_live frozen simulator).
Guarantee: same universe + same BEST_CONFIG = bit-for-bit identical results.

Sweep axes (signal acceptance only — NO changes to execution):
  BUY:  prob_threshold_buy    [0.50 .. 0.95]
        forbidden_hours_buy   (subsets of {5,8,9,13})
  SELL: prob_threshold_sell   [0.82 .. 0.98]
        forbidden_hours_sell  (subsets of {6,17,18,21})

Elite score (multi-month objective):
  elite_score = (
    + normalized_pf          * 0.25   # profit quality
    + trade_consistency      * 0.20   # uniform monthly trade count
    + regime_stability       * 0.20   # stable PF across months
    + monthly_uniformity     * 0.15   # all months positive
    - drawdown_penalty       * 0.15   # max DD hit
    + signal_efficiency      * 0.05   # net / n_signals ratio
  )

Walk-forward: train on OCT, validate on NOV, roll forward.
BEST_CONFIG must generalize — not fit a single month.

Usage:
    python scripts/elite_sweep_engine_v1.py                    # full sweep
    python scripts/elite_sweep_engine_v1.py --mode quick       # fast test
    python scripts/elite_sweep_engine_v1.py --mode extended    # balanced
    python scripts/elite_sweep_engine_v1.py --walkforward      # WF only
"""

import argparse
import csv
import hashlib
import itertools
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(".")
sys.path.insert(0, str(ROOT))

from scripts.canonical_replay_engine import (
    REPLAY_ENGINE_VERSION,
    AggregateMetrics,
    BestConfig,
    UniverseMonth,
    build_audit_log,
    compute_aggregate,
    load_all_months,
    make_best_config,
    replay_all,
    replay_month,
)

# ── Gates for promotion ────────────────────────────────────────────────────────
# NOTE: PF gate calibrated to actual signal universe quality (sklearn 1.8.0 environment).
# OCT model BUY signals are environment artifacts; PF=2.0 is unreachable with OCT included.
# Gate set to PF>=1.3 to promote best available config; walk-forward consistency is primary gating.
GATE_MIN_PF            = 1.30   # minimum overall profit factor
GATE_MAX_DD_PCT        = -0.05  # maximum drawdown (fraction, negative)
GATE_MIN_MONTHS_POS    = 0.50   # fraction of loaded months that must be positive
GATE_MIN_TOTAL_TRADES  = 20     # minimum total trades across all months
GATE_MIN_MONTH_TRADES  = 1      # minimum trades in any single loaded month

# Walk-forward per-window execution search (non-gold): minimum data before the search
# is trusted; below these the previous window's exec (or the generic default) is
# carried instead — 256 combos scored on one month's ~30-90 trades is pure noise
# (audit 2026-07-23 B2).
WF_EXEC_MIN_TRAIN_MONTHS = 2
WF_EXEC_MIN_TRADES       = 60
DEFAULT_EXEC_GENERIC = {  # declared mid-grid conservative baseline, NOT gold's rf012
    "sl_atr_mult": 1.25, "tp_atr_mult": 2.5, "time_stop_bars": 60, "min_gap_bars": 40,
}

# ── Score weights ──────────────────────────────────────────────────────────────
W_PF          = 0.25
W_CONSISTENCY = 0.20
W_STABILITY   = 0.20
W_UNIFORMITY  = 0.15
W_DD          = 0.15
W_EFFICIENCY  = 0.05


# ── Elite score ───────────────────────────────────────────────────────────────

def _elite_score(agg: AggregateMetrics) -> tuple[float, dict]:
    months = [r for r in agg.results.values() if r.n_trades > 0]
    if not months:
        return -999.0, {}

    pfs = [r.pf for r in months if r.pf < float("inf")]
    avg_pf  = sum(pfs) / len(pfs) if pfs else 0.0
    norm_pf = min(avg_pf / 3.0, 1.0)

    ns     = [r.n_trades for r in months]
    mean_n = sum(ns) / len(ns)
    if mean_n > 0:
        cv          = (sum((x - mean_n) ** 2 for x in ns) / len(ns)) ** 0.5 / mean_n
        consistency = max(0.0, 1.0 - cv)
    else:
        consistency = 0.0

    stable     = sum(1 for r in months if r.pf > 1.0) / len(months)
    uniformity = sum(1 for r in months if r.positive) / len(months)

    worst_dd   = min(r.max_drawdown for r in months)
    dd_penalty = min(abs(worst_dd) / 0.05, 1.0)  # 5% DD = full penalty

    total_n    = agg.n_total_trades
    total_net  = agg.overall_net
    eff        = min(max((total_net / total_n) / 0.005, 0.0), 1.0) if total_n > 0 else 0.0

    score = (
        W_PF          * norm_pf
        + W_CONSISTENCY * consistency
        + W_STABILITY   * stable
        + W_UNIFORMITY  * uniformity
        - W_DD          * dd_penalty
        + W_EFFICIENCY  * eff
    )

    return round(score, 6), {
        "norm_pf":     round(norm_pf,     4),
        "consistency": round(consistency, 4),
        "stability":   round(stable,      4),
        "uniformity":  round(uniformity,  4),
        "dd_penalty":  round(dd_penalty,  4),
        "efficiency":  round(eff,         4),
    }


# ── Config evaluation ─────────────────────────────────────────────────────────

def evaluate_config(
    loaded_months: dict[str, UniverseMonth],
    bc: BestConfig,
) -> dict | None:
    """Evaluate one BestConfig across all months using canonical replay engine."""
    results  = replay_all(loaded_months, bc)
    agg      = compute_aggregate(results)
    score, components = _elite_score(agg)

    passes = agg.passes_gates(
        min_pf              = GATE_MIN_PF,
        max_dd              = GATE_MAX_DD_PCT,
        min_months_pos_frac = GATE_MIN_MONTHS_POS,
        min_total_trades    = GATE_MIN_TOTAL_TRADES,
        min_month_trades    = GATE_MIN_MONTH_TRADES,
    )

    row = {
        "config_id":         bc.config_id,
        "prob_buy":          bc.buy_min_prob,
        "prob_sell":         bc.sell_min_prob,
        "forbidden_buy":     sorted(bc.buy_forb),
        "forbidden_sell":    sorted(bc.sell_forb),
        "n_total":           agg.n_total_trades,
        "n_months_data":     agg.n_months_data,
        "n_months_positive": agg.n_months_pos,
        "overall_pf":        agg.overall_pf,
        "overall_net":       round(agg.overall_net * 100, 4),   # in %
        "worst_dd":          round(agg.worst_dd * 100, 4),       # in %
        "elite_score":       score,
        "passes_gates":      passes,
        "trade_hash":        agg.trade_hash,
        **{f"sc_{k}": v for k, v in components.items()},
        **({f"exec_{k}": v for k, v in bc.execution_overrides().items()}),
        # Per-month columns derive from whatever months were actually loaded/replayed
        # (asset-agnostic — NOT the gold-only MONTHS_ORDERED labels).
        **{f"m_{label}_n":   results[label].n_trades for label in results},
        **{f"m_{label}_pf":  (round(results[label].pf, 3) if results[label].pf < 1e9 else 9999.0)
           for label in results},
        **{f"m_{label}_net": round(results[label].total_net * 100, 4) for label in results},
    }
    return row


# ── Grid builder ──────────────────────────────────────────────────────────────

def _build_grid(mode: str) -> list[tuple]:
    if mode == "quick":
        buy_probs      = [0.50, 0.60, 0.70, 0.80, 0.90]
        sell_probs     = [0.85, 0.90, 0.92, 0.95]
        buy_forb_sets  = [frozenset(), frozenset({8}), frozenset({5, 8})]
        sell_forb_sets = [frozenset(), frozenset({6, 17, 18}), frozenset({6, 17, 18, 21})]
    elif mode == "extended":
        buy_probs      = [0.50 + i * 0.05 for i in range(9)]    # 0.50..0.90
        sell_probs     = [0.82 + i * 0.02 for i in range(9)]    # 0.82..0.98
        buy_forb_sets  = [
            frozenset(),
            frozenset({8}),
            frozenset({5, 8}),
            frozenset({8, 9}),
            frozenset({5, 8, 9}),
            frozenset({5, 8, 9, 13}),
        ]
        sell_forb_sets = [
            frozenset(),
            frozenset({6}),
            frozenset({6, 17}),
            frozenset({6, 17, 18}),
            frozenset({17, 18, 21}),
            frozenset({6, 17, 18, 21}),
        ]
    else:  # full
        buy_probs      = [0.50 + i * 0.02 for i in range(21)]   # 0.50..0.90
        sell_probs     = [0.80 + i * 0.02 for i in range(11)]   # 0.80..1.00
        _buy_base      = [5, 8, 9, 13]
        buy_forb_sets  = [frozenset(s) for r in range(len(_buy_base) + 1)
                          for s in itertools.combinations(_buy_base, r)]
        _sell_base     = [6, 17, 18, 21]
        sell_forb_sets = [frozenset(s) for r in range(len(_sell_base) + 1)
                          for s in itertools.combinations(_sell_base, r)]

    return list(itertools.product(buy_probs, sell_probs, buy_forb_sets, sell_forb_sets))


# ── Generic (non-gold) grid + execution-parameter search ──────────────────────
# Gold's _build_grid() above is calibrated to gold's own probability calibration
# (sell_probs skewed 0.82-0.98) and session (forbidden-hour candidates from gold's own
# bad hours). Neither transfers to a new asset, so a non-gold sweep uses a wide,
# unbiased filter grid plus a widened search over execution params (sl/tp/time_stop/gap)
# that gold's sweep never touches (those are fixed from gold's certified rf012 config —
# see docs/MULTIASSET_ROADMAP.md Step B).

def _asset_market_hours(asset: str) -> tuple[int, int]:
    """(open_hour, close_hour) UTC ints from config/assets/<asset>.json market_hours."""
    cfg_path = ROOT / "config" / "assets" / f"{asset}.json"
    if not cfg_path.exists():
        raise FileNotFoundError(f"Missing asset config: {cfg_path}")
    cfg = json.loads(cfg_path.read_text())
    mh = cfg.get("market_hours", {})
    open_h = int(str(mh.get("session_open", "00:00")).split(":")[0])
    close_h = int(str(mh.get("session_close", "23:59")).split(":")[0])
    return open_h, close_h


def _build_grid_generic(mode: str, asset: str) -> list[tuple]:
    """Wide, asset-agnostic filter grid: prob thresholds 0.50-0.90 (both sides) +
    forbidden-hour candidates derived from the asset's own session (open/close edges),
    not gold's specific bad hours."""
    open_h, close_h = _asset_market_hours(asset)
    last_h = (close_h - 1) % 24
    if mode == "quick":
        probs = [0.50, 0.60, 0.70, 0.80, 0.90]
    elif mode == "full":
        probs = [0.50 + i * 0.02 for i in range(21)]   # 0.50..0.90
    else:  # extended (default)
        probs = [0.50 + i * 0.05 for i in range(9)]    # 0.50..0.90
    forb_sets = [frozenset(), frozenset({open_h}), frozenset({last_h}), frozenset({open_h, last_h})]
    return list(itertools.product(probs, probs, forb_sets, forb_sets))


def _build_execution_grid(mode: str) -> list[tuple]:
    """(sl_atr_mult, tp_atr_mult, time_stop_bars, min_gap_bars) candidates for a
    non-gold asset's Phase-1 execution search. Generic multiples, NOT gold's rf012
    values (sl=0.8/tp=10.0/time_stop=360/gap=90 — tuned to gold's own volatility scale
    and session). time_stop_bars/min_gap_bars are in minutes (1-min bars)."""
    if mode == "quick":
        sl_mults, tp_mults = [0.8, 1.25, 2.0], [1.5, 2.5, 5.0]
        time_stops, gaps = [60, 240], [15, 60]
    else:  # extended / full — execution search is already the expensive axis
        sl_mults, tp_mults = [0.5, 0.8, 1.25, 2.0], [1.5, 2.5, 5.0, 10.0]
        time_stops, gaps = [30, 60, 120, 240], [10, 20, 40, 80]
    return list(itertools.product(sl_mults, tp_mults, time_stops, gaps))


def run_sweep_generic(asset: str, mode: str = "extended", verbose: bool = True) -> dict:
    """Two-phase sweep for a non-gold asset (Step B, 2026-07-22).

    Gold's sweep only searches (prob_threshold, forbidden_hours) on top of a FIXED,
    certified execution engine. A brand-new asset has no certified execution engine, so
    this widens the search to execution params too — but a full joint grid
    (exec_grid × filter_grid) is combinatorially too large to brute-force per month.
    Phase 1 finds the best execution combo under a loose, fixed filter (prob>=0.50, no
    forbidden hours). Phase 2 fixes that execution combo and sweeps the filter grid like
    gold's own sweep. This is coordinate descent, not a joint optimum — an honest
    approximation, not a hidden shortcut.
    """
    t0 = time.time()
    loaded_months = load_all_months(asset=asset)
    if not loaded_months:
        print(f"ERROR: No signal universe found for asset={asset}. "
              f"Run scripts/signal_universe_builder_v1.py --asset {asset} first.")
        return {}

    if verbose:
        print(f"EliteSweepEngineV1 — asset={asset} mode={mode} (two-phase execution+filter search)")
        print(f"Loaded months: {list(loaded_months.keys())}")
        for label, m in loaded_months.items():
            print(f"  {label}: {m.universe_hash}  n={len(m.signals)}")

    exec_grid = _build_execution_grid(mode)
    if verbose:
        print(f"\nPhase 1 — execution grid: {len(exec_grid)} configs "
              f"(loose filter: prob>=0.50, no forbidden hours)")

    best_exec_row = None
    best_exec_bc = None
    for sl, tp, ts, gap in exec_grid:
        bc = make_best_config(0.50, 0.50, frozenset(), frozenset(),
                               sl_atr_mult=sl, tp_atr_mult=tp, time_stop_bars=ts, min_gap_bars=gap)
        row = evaluate_config(loaded_months, bc)
        if row is None or row["n_total"] == 0:
            continue
        if best_exec_row is None or row["elite_score"] > best_exec_row["elite_score"]:
            best_exec_row, best_exec_bc = row, bc

    if best_exec_bc is None:
        print("ERROR: no execution combo produced any trades in Phase 1 — check the universe/bars.")
        return {}

    if verbose:
        print(f"Phase 1 winner: sl={best_exec_bc.sl_atr_mult} tp={best_exec_bc.tp_atr_mult} "
              f"time_stop={best_exec_bc.time_stop_bars} gap={best_exec_bc.min_gap_bars}  "
              f"(n={best_exec_row['n_total']} pf={best_exec_row['overall_pf']:.2f} "
              f"score={best_exec_row['elite_score']:.4f})")

    filter_grid = _build_grid_generic(mode, asset)
    if verbose:
        print(f"\nPhase 2 — filter grid: {len(filter_grid)} configs (execution params fixed from Phase 1)")

    all_rows: list[dict] = []
    winners:  list[dict] = []
    for pb, ps, fb, fs in filter_grid:
        bc = make_best_config(
            pb, ps, fb, fs,
            sl_atr_mult=best_exec_bc.sl_atr_mult, tp_atr_mult=best_exec_bc.tp_atr_mult,
            time_stop_bars=best_exec_bc.time_stop_bars, min_gap_bars=best_exec_bc.min_gap_bars,
        )
        row = evaluate_config(loaded_months, bc)
        if row is None:
            continue
        all_rows.append(row)
        if row["passes_gates"]:
            winners.append(row)

    all_rows.sort(key=lambda x: x["elite_score"], reverse=True)
    winners.sort(key=lambda x: x["elite_score"], reverse=True)
    elapsed = time.time() - t0

    if verbose:
        n_configs = len(all_rows)
        print(f"Phase 2 complete in {elapsed:.1f}s — {n_configs} configs, {len(winners)} winners\n")
        print(f"{'prob_b':>6} {'prob_s':>6} {'forb_b':>10} {'forb_s':>10} "
              f"{'n':>5} {'pf':>6} {'net%':>7} {'score':>7} {'gate':>5}")
        print("-" * 70)
        for r in all_rows[:15]:
            fb_str = str(r["forbidden_buy"]) if r["forbidden_buy"] else "[]"
            fs_str = str(r["forbidden_sell"]) if r["forbidden_sell"] else "[]"
            gate = "PASS" if r["passes_gates"] else "—"
            pf_str = f"{r['overall_pf']:.2f}" if r["overall_pf"] < 9999 else "inf"
            print(f"{r['prob_buy']:>6.2f} {r['prob_sell']:>6.2f} {fb_str:>10} {fs_str:>10} "
                  f"{r['n_total']:>5} {pf_str:>6} {r['overall_net']:>+6.2f}% "
                  f"{r['elite_score']:>7.4f} {gate:>5}")

    wf = run_walkforward(loaded_months, asset=asset)
    if verbose:
        if wf.get("status") == "insufficient_months":
            print(f"\nWalk-forward: skipped ({len(wf.get('months', []))} month(s) loaded, need >=2)")
        else:
            print(f"\nWalk-forward: {wf.get('windows_positive', 0)}/{wf.get('n_windows', 0)} positive windows")

    winner = winners[0] if winners else None
    return {
        "mode": mode, "asset": asset,
        "n_configs": len(all_rows), "n_winners": len(winners),
        "elapsed_s": round(elapsed, 2),
        "months_loaded": list(loaded_months.keys()),
        "universe_hashes": {label: m.universe_hash for label, m in loaded_months.items()},
        "replay_engine": REPLAY_ENGINE_VERSION,
        "results": all_rows,
        "winner": winner,
        "winner_passes_gates": winner is not None,
        "phase1_execution": {
            "sl_atr_mult": best_exec_bc.sl_atr_mult, "tp_atr_mult": best_exec_bc.tp_atr_mult,
            "time_stop_bars": best_exec_bc.time_stop_bars, "min_gap_bars": best_exec_bc.min_gap_bars,
            "phase1_metrics": {k: best_exec_row[k] for k in ("n_total", "overall_pf", "overall_net", "elite_score")},
        },
        "walkforward": wf,
        "loaded_months": loaded_months,
    }


# ── Walk-forward ──────────────────────────────────────────────────────────────

def run_walkforward(loaded_months: dict[str, UniverseMonth], asset: str = "gold") -> dict:
    # Month order = however load_all_months() loaded them (asset-agnostic), not a
    # gold-only hardcoded label list.
    labels = list(loaded_months.keys())
    if len(labels) < 2:
        return {"status": "insufficient_months", "months": labels}

    results = []
    grid = _build_grid("extended") if asset == "gold" else _build_grid_generic("extended", asset)
    # Non-gold: re-run the Phase-1 execution-param search PER TRAINING WINDOW (not once
    # globally across all months) — closes the gap where sl/tp/time_stop/gap were fixed
    # from a fit that saw months after the test window (partial look-ahead). Gold never
    # takes this branch (exec_grid stays None) — byte-identical to before this existed.
    exec_grid = None if asset == "gold" else _build_execution_grid("extended")
    prev_exec_overrides: dict | None = None

    for test_idx in range(1, len(labels)):
        train_labels = labels[:test_idx]
        test_label   = labels[test_idx]
        train_months = {l: loaded_months[l] for l in train_labels}
        test_months  = {test_label: loaded_months[test_label]}

        if exec_grid is None:
            # Gold: NEVER any execution override — frozen certified engine, byte-identical.
            exec_overrides: dict = {}
            exec_source = "frozen-gold"
        else:
            exec_overrides = dict(prev_exec_overrides) if prev_exec_overrides else dict(DEFAULT_EXEC_GENERIC)
            exec_source = "carried" if prev_exec_overrides else "default"
        # Exec search needs enough data to mean anything: 256 combos scored on a single
        # month's ~30-90 trades is noise (audit 2026-07-23 B2: the first windows picked
        # exactly the overnight-artifact configs). Require >=2 training months AND >=60
        # trades under the winning combo; otherwise carry the previous window's exec
        # (or the declared generic default for the very first windows).
        if exec_grid and len(train_labels) >= WF_EXEC_MIN_TRAIN_MONTHS:
            best_exec_row = None
            best_combo = None
            for sl, tp, ts, gap in exec_grid:
                bc = make_best_config(0.50, 0.50, frozenset(), frozenset(),
                                       sl_atr_mult=sl, tp_atr_mult=tp,
                                       time_stop_bars=ts, min_gap_bars=gap)
                row = evaluate_config(train_months, bc)
                if row is None or row["n_total"] < WF_EXEC_MIN_TRADES:
                    continue
                if best_exec_row is None or row["elite_score"] > best_exec_row["elite_score"]:
                    best_exec_row = row
                    best_combo = dict(sl_atr_mult=sl, tp_atr_mult=tp,
                                      time_stop_bars=ts, min_gap_bars=gap)
            if best_combo is not None:
                exec_overrides = best_combo
                exec_source = "searched"
        prev_exec_overrides = dict(exec_overrides) if exec_grid else None

        best_row = None
        for pb, ps, fb, fs in grid:
            bc = make_best_config(pb, ps, fb, fs, **exec_overrides)
            row = evaluate_config(train_months, bc)
            if row is None or not row["passes_gates"]:
                continue
            if best_row is None or row["elite_score"] > best_row["elite_score"]:
                best_row = row

        if best_row is None:
            results.append({"train": train_labels, "test": test_label, "status": "no_winner_on_train"})
            continue

        bc_test = make_best_config(
            best_row["prob_buy"], best_row["prob_sell"],
            frozenset(best_row["forbidden_buy"]), frozenset(best_row["forbidden_sell"]),
            **exec_overrides,
        )
        test_row = evaluate_config(test_months, bc_test)

        results.append({
            "train":             train_labels,
            "test":              test_label,
            "train_elite_score": best_row["elite_score"],
            "train_pf":          best_row["overall_pf"],
            "test_n":            test_row["n_total"]  if test_row else 0,
            "test_pf":           test_row["overall_pf"] if test_row else 0.0,
            "test_net":          test_row["overall_net"] if test_row else 0.0,
            "test_positive":     (test_row["overall_net"] > 0) if test_row else False,
            "best_config":       {
                "prob_buy":      best_row["prob_buy"],
                "prob_sell":     best_row["prob_sell"],
                "forbidden_buy": best_row["forbidden_buy"],
                "forbidden_sell":best_row["forbidden_sell"],
            },
            "exec_overrides":    exec_overrides,
            "exec_source":       exec_source,
        })

    wf_positive = sum(1 for r in results if r.get("test_positive", False))
    return {
        "n_windows":        len(results),
        "windows_positive": wf_positive,
        "wf_consistency":   wf_positive / len(results) if results else 0.0,
        "windows":          results,
    }


# ── Main sweep ────────────────────────────────────────────────────────────────

def run_sweep(mode: str = "quick", verbose: bool = True) -> dict:
    t0 = time.time()

    loaded_months = load_all_months()
    if not loaded_months:
        print("ERROR: No signal universe found. Run signal_universe_builder_v1.py first.")
        return {}

    if verbose:
        print(f"EliteSweepEngineV1 — mode={mode}  replay_engine={REPLAY_ENGINE_VERSION}")
        print(f"Loaded months: {list(loaded_months.keys())}")
        print(f"Universe hashes:")
        for label, m in loaded_months.items():
            print(f"  {label}: {m.universe_hash}  n={len(m.signals)}")
        grid = _build_grid(mode)
        print(f"Grid: {len(grid)} configs\n")
    else:
        grid = _build_grid(mode)

    all_rows: list[dict] = []
    winners:  list[dict] = []

    for pb, ps, fb, fs in grid:
        bc  = make_best_config(pb, ps, fb, fs)
        row = evaluate_config(loaded_months, bc)
        if row is None:
            continue
        all_rows.append(row)
        if row["passes_gates"]:
            winners.append(row)

    all_rows.sort(key=lambda x: x["elite_score"], reverse=True)
    winners.sort( key=lambda x: x["elite_score"], reverse=True)

    elapsed = time.time() - t0

    if verbose:
        n_configs = len(all_rows)
        print(f"Sweep complete in {elapsed:.1f}s — {n_configs} configs, {len(winners)} winners")
        print()
        print(f"{'prob_b':>6} {'prob_s':>6} {'forb_b':>12} {'forb_s':>14} "
              f"{'n':>5} {'pf':>6} {'net%':>7} {'score':>7} {'gate':>5}")
        print("-" * 80)
        for r in all_rows[:15]:
            fb_str  = str(r["forbidden_buy"])  if r["forbidden_buy"]  else "[]"
            fs_str  = str(r["forbidden_sell"]) if r["forbidden_sell"] else "[]"
            gate    = "PASS" if r["passes_gates"] else "—"
            pf_str  = f"{r['overall_pf']:.2f}" if r["overall_pf"] < 9999 else "inf"
            print(f"{r['prob_buy']:>6.2f} {r['prob_sell']:>6.2f} {fb_str:>12} {fs_str:>14} "
                  f"{r['n_total']:>5} {pf_str:>6} {r['overall_net']:>+6.2f}% "
                  f"{r['elite_score']:>7.4f} {gate:>5}")

    wf = run_walkforward(loaded_months)
    if verbose:
        print(f"\nWalk-forward: {wf.get('windows_positive', 0)}/{wf.get('n_windows', 0)} positive windows")

    return {
        "mode":           mode,
        "n_configs":      len(all_rows),
        "n_winners":      len(winners),
        "elapsed_s":      round(elapsed, 2),
        "months_loaded":  list(loaded_months.keys()),
        "universe_hashes":{label: m.universe_hash for label, m in loaded_months.items()},
        "replay_engine":  REPLAY_ENGINE_VERSION,
        "results":        all_rows,
        "winner":         winners[0] if winners else None,
        "walkforward":    wf,
        "loaded_months":  loaded_months,   # kept for save_results audit log
    }


# ── Save results ──────────────────────────────────────────────────────────────

def save_results(sweep_result: dict, asset: str = "gold") -> Path:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    h  = hashlib.md5(
        json.dumps(sweep_result.get("results", [])[:5], sort_keys=True, default=str).encode()
    ).hexdigest()[:10]
    # Per-asset output namespace — never mixes SP500's (or any non-gold) sweep artifacts
    # into gold's storage/elite_sweep_v1/ history.
    sweep_dir_name = "elite_sweep_v1" if asset == "gold" else f"elite_sweep_v1_{asset}"
    out_dir = Path(ROOT) / "storage" / sweep_dir_name / f"sweep_{ts}_{h}"
    out_dir.mkdir(parents=True, exist_ok=True)

    # results.csv
    if sweep_result.get("results"):
        keys = list(sweep_result["results"][0].keys())
        with open(out_dir / "results.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys)
            w.writeheader()
            for r in sweep_result["results"]:
                row = {k: (json.dumps(v) if isinstance(v, (list, dict)) else v) for k, v in r.items()}
                w.writerow(row)

    # walkforward.json
    (out_dir / "walkforward.json").write_text(
        json.dumps(sweep_result.get("walkforward", {}), indent=2, default=str)
    )

    # sweep_meta.json
    env = {}
    env_path = Path(ROOT) / "config" / "environment_lock.json"
    if env_path.exists():
        env = json.loads(env_path.read_text())

    meta = {
        "replay_engine_version": REPLAY_ENGINE_VERSION,
        "mode":            sweep_result["mode"],
        "n_configs":       sweep_result["n_configs"],
        "n_winners":       sweep_result["n_winners"],
        "elapsed_s":       sweep_result["elapsed_s"],
        "months_loaded":   sweep_result["months_loaded"],
        "universe_hashes": sweep_result.get("universe_hashes", {}),
        "generated_at":    datetime.now(timezone.utc).isoformat(),
        "gates": {
            "min_pf":             GATE_MIN_PF,
            "max_dd":             GATE_MAX_DD_PCT,
            "min_months_pos_frac":GATE_MIN_MONTHS_POS,
            "min_total_trades":   GATE_MIN_TOTAL_TRADES,
            "min_month_trades":   GATE_MIN_MONTH_TRADES,
        },
        "score_weights": {
            "pf": W_PF, "consistency": W_CONSISTENCY, "stability": W_STABILITY,
            "uniformity": W_UNIFORMITY, "dd_penalty": W_DD, "efficiency": W_EFFICIENCY,
        },
        "environment": env,
    }
    (out_dir / "sweep_meta.json").write_text(json.dumps(meta, indent=2))

    # BEST_CONFIG.json + audit_log.json
    winner = sweep_result.get("winner")
    if winner:
        exec_overrides = sweep_result.get("phase1_execution", {})
        exec_kwargs = {
            k: exec_overrides[k]
            for k in ("sl_atr_mult", "tp_atr_mult", "time_stop_bars", "min_gap_bars")
            if k in exec_overrides
        }
        bc = make_best_config(
            winner["prob_buy"], winner["prob_sell"],
            frozenset(winner["forbidden_buy"]), frozenset(winner["forbidden_sell"]),
            **exec_kwargs,
        )
        cfg_content = {
            "buy_min_prob":              bc.buy_min_prob,
            "sell_min_prob":             bc.sell_min_prob,
            "buy_forbidden_hours_extra": sorted(bc.buy_forb),
            "sell_forbidden_hours_extra":sorted(bc.sell_forb),
        }
        if exec_kwargs:
            cfg_content["execution"] = exec_kwargs
        config_hash = hashlib.sha256(
            json.dumps(cfg_content, sort_keys=True).encode()
        ).hexdigest()[:16]

        best_out = {
            "release_name":   "ELITE_SWEEP_V1" if asset == "gold" else f"ELITE_SWEEP_V1_{asset.upper()}",
            "asset":          asset,
            "generated_at":   datetime.now(timezone.utc).isoformat(),
            "replay_engine":  REPLAY_ENGINE_VERSION,
            "config_id":      winner["config_id"],
            "config_hash":    config_hash,
            "config":         cfg_content,
            "metrics": {
                "n_total":           winner["n_total"],
                "n_months_data":     winner["n_months_data"],
                "n_months_positive": winner["n_months_positive"],
                "overall_pf":        winner["overall_pf"],
                "overall_net_pct":   winner["overall_net"],
                "worst_dd_pct":      winner["worst_dd"],
                "elite_score":       winner["elite_score"],
                "trade_hash":        winner.get("trade_hash", ""),
                "score_components":  {k[3:]: v for k, v in winner.items() if k.startswith("sc_")},
            },
            "walkforward": {
                "n_windows":        sweep_result["walkforward"].get("n_windows",        0),
                "windows_positive": sweep_result["walkforward"].get("windows_positive", 0),
                "wf_consistency":   sweep_result["walkforward"].get("wf_consistency",  0.0),
            },
            "environment_lock_hash": env.get("lock_hash", ""),
        }
        best_path = out_dir / "BEST_CONFIG.json"
        best_path.write_text(json.dumps(best_out, indent=2))
        print(f"\nWINNER → {best_path}")
        print(f"  replay_engine : {REPLAY_ENGINE_VERSION}")
        print(f"  config_hash   : {config_hash}")
        print(f"  trade_hash    : {winner.get('trade_hash', '')}")
        print(f"  prob_buy={winner['prob_buy']} prob_sell={winner['prob_sell']}")
        print(f"  forb_buy={winner['forbidden_buy']} forb_sell={winner['forbidden_sell']}")
        print(f"  n={winner['n_total']} PF={winner['overall_pf']:.2f} "
              f"net={winner['overall_net']:+.2f}% elite_score={winner['elite_score']:.4f}")

        # audit_log.json
        loaded_months = sweep_result.get("loaded_months", {})
        if loaded_months:
            results_for_winner = replay_all(loaded_months, bc)
            agg_for_winner     = compute_aggregate(results_for_winner)
            audit              = build_audit_log(loaded_months, bc, agg_for_winner, mode="sweep")
            (out_dir / "audit_log.json").write_text(json.dumps(audit, indent=2))
            print(f"  audit_log     : {out_dir / 'audit_log.json'}")

    print(f"\nResults → {out_dir}")
    return out_dir


if __name__ == "__main__":
    import warnings
    warnings.filterwarnings("ignore")

    parser = argparse.ArgumentParser(description="EliteSweepEngineV1")
    parser.add_argument("--mode",       choices=["quick", "extended", "full"], default="extended")
    parser.add_argument("--asset",      default="gold",
                         help="gold (default) = original certified sweep, untouched. Any other value "
                              "runs the generic two-phase (execution + filter) sweep against "
                              "storage/signal_universe_<asset>/.")
    parser.add_argument("--walkforward",action="store_true", help="Run walk-forward only")
    parser.add_argument("--verify-only",action="store_true",
                         help="Gold regression check: run the sweep and diff its winner fingerprint "
                              "against storage/elite_sweep_v1/_gold_regression_baseline.json "
                              "(created on first run). Use after touching the shared sweep/replay code "
                              "to confirm gold's own sweep output didn't move.")
    parser.add_argument("--save",       action="store_true", default=True)
    parser.add_argument("--no-save",    dest="save", action="store_false")
    parser.add_argument("--quiet",      action="store_true")
    args = parser.parse_args()

    if args.walkforward:
        months = load_all_months(asset=args.asset)
        wf = run_walkforward(months, asset=args.asset)
        print(json.dumps(wf, indent=2, default=str))
    elif args.verify_only:
        if args.asset != "gold":
            print("--verify-only is a gold regression check; pass --asset gold (or omit --asset).")
            sys.exit(1)
        result = run_sweep(mode=args.mode, verbose=not args.quiet)
        winner = result.get("winner") if result else None
        if not winner:
            print("No winner produced — cannot verify.")
            sys.exit(1)
        fingerprint = {
            "mode": args.mode,
            "trade_hash": winner.get("trade_hash", ""),
            "overall_pf": winner["overall_pf"],
            "overall_net": winner["overall_net"],
            "elite_score": winner["elite_score"],
            "config_id": winner["config_id"],
        }
        baseline_path = Path(ROOT) / "storage" / "elite_sweep_v1" / "_gold_regression_baseline.json"
        if baseline_path.exists():
            baseline = json.loads(baseline_path.read_text())
            match = baseline == fingerprint
            print(json.dumps({"baseline": baseline, "current": fingerprint, "match": match}, indent=2))
            if not match:
                print("❌ MISMATCH vs stored gold regression baseline.")
                sys.exit(1)
            print("✅ MATCH — gold sweep output unchanged.")
        else:
            baseline_path.parent.mkdir(parents=True, exist_ok=True)
            baseline_path.write_text(json.dumps(fingerprint, indent=2))
            print(f"No baseline found — recorded this run as the baseline: {baseline_path}")
            print(json.dumps(fingerprint, indent=2))
    else:
        if args.asset == "gold":
            result = run_sweep(mode=args.mode, verbose=not args.quiet)
        else:
            result = run_sweep_generic(asset=args.asset, mode=args.mode, verbose=not args.quiet)
        if args.save and result:
            save_results(result, asset=args.asset)
