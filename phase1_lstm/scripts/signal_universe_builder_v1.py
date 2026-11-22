"""
SignalUniverseBuilderV1 — SSOT canonical signal universe per month.

Produces raw_signal_universe.csv for each train_id using:
  - frozen DualEngine orchestrator (rf009_final configs)
  - frozen LSTM events from candidates CSV / zip
  - is_event=True filter (pivot events only)
  - deterministic hash for parity validation

Output per month: storage/signal_universe/<train_id>/raw_signal_universe.csv
Global index:     storage/signal_universe/universe_index.json

Usage:
    python scripts/signal_universe_builder_v1.py            # all months
    python scripts/signal_universe_builder_v1.py --month OCT
    python scripts/signal_universe_builder_v1.py --verify   # hash check only
"""

import argparse
import hashlib
import io
import json
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(".")
sys.path.insert(0, str(ROOT))

from scripts.canonical_replay_engine import _asset_months, _runs_root, _universe_root  # noqa: E402

# Source priority: prefer zip archives (original, unmodified) over live CSVs
# (live CSVs may be overwritten by re-runs with different model versions)
SOURCE_PRIORITY = [
    "4_lstm_events_oos_candidates.zip",
    "4_lstm_events_oos.zip",
    "4_lstm_events_oos_candidates.csv",
    "4_lstm_events_oos.csv",
]

OUTPUT_COLS = [
    "timestamp", "side", "signal",
    "lstm_buy_prob", "lstm_sell_prob",
    "lstm_score", "signal_score",
    "is_event", "lstm_is_event",
    "orchestrator_reason",
]


def _load_candidates(oos_dir: Path) -> pd.DataFrame | None:
    """Load best available candidates CSV for this month."""
    for name in SOURCE_PRIORITY:
        p = oos_dir / name
        if not p.exists():
            continue
        try:
            if name.endswith(".zip"):
                with zipfile.ZipFile(p) as zf:
                    inner = [n for n in zf.namelist() if n.endswith(".csv")]
                    if not inner:
                        continue
                    with zf.open(inner[0]) as f:
                        df = pd.read_csv(io.BytesIO(f.read()), low_memory=False)
            else:
                df = pd.read_csv(p, low_memory=False)
            if "timestamp" in df.columns:
                return df, name
        except Exception:
            continue
    return None, None


def _filter_to_events(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only rows that are genuine pivot events (is_event=True or lstm_is_event=True)."""
    for col in ("is_event", "lstm_is_event"):
        if col in df.columns:
            mask = df[col].astype(str).str.lower().isin({"true", "1"})
            if mask.any():
                return df[mask].copy()
    # If no is_event column: filter by non-zero signal if present
    if "signal" in df.columns:
        mask = df["signal"].astype(str).isin(["1", "-1", "1.0", "-1.0"])
        if mask.any():
            return df[mask].copy()
    return df.copy()


def _check_dual_head(df: pd.DataFrame) -> bool:
    """True if both buy and sell probs are present and non-trivial."""
    if "lstm_buy_prob" not in df.columns or "lstm_sell_prob" not in df.columns:
        return False
    buy_max = pd.to_numeric(df["lstm_buy_prob"], errors="coerce").max()
    sell_max = pd.to_numeric(df["lstm_sell_prob"], errors="coerce").max()
    return float(buy_max) > 0.3 and float(sell_max) > 0.3


def _apply_orchestrator(df: pd.DataFrame, asset: str = "gold") -> pd.DataFrame:
    """Apply the asset's base dual-engine orchestrator to get canonical signals.

    Gold: the certified frozen rf009_final config (identity, unchanged). Non-gold:
    the asset's PROVISIONAL base config (see dual_engine_config.load_base_dual_engine_configs)
    — conf_buy/conf_sell are kept loose so this doesn't pre-filter candidates the elite
    sweep's own prob-threshold search is supposed to explore.
    """
    from algorithm.engine.dual_engine_orchestrator import DualEngineOrchestrator
    from algorithm.engine.dual_engine_config import load_base_dual_engine_configs

    buy_cfg, sell_cfg = load_base_dual_engine_configs(asset)
    orch = DualEngineOrchestrator(buy_cfg, sell_cfg)
    return orch.apply_to_dataframe(df)


def _run_canonical_replay_pnl(signals_df: pd.DataFrame, tid: str, asset: str = "gold") -> pd.DataFrame:
    """Run the asset's base dual-engine replay and attach net_pnl to each signal row.

    This net_pnl is informational metadata on the universe CSV, not a trading result —
    for non-gold assets it reflects the PROVISIONAL base execution config, not a swept one.
    """
    from algorithm.engine.canonical_replay import run_canonical_replay
    from algorithm.engine.dual_engine_config import load_base_dual_engine_configs

    ohlcv_path = _runs_root(asset) / tid / "oos" / "gold_data_oos_upto_now.csv"
    if not ohlcv_path.exists():
        return signals_df  # no bars → no PnL

    bars = pd.read_csv(ohlcv_path, low_memory=False)
    bars["timestamp"] = pd.to_datetime(bars["timestamp"], utc=True, errors="coerce")
    bars = bars.dropna(subset=["timestamp"])

    sig = signals_df.copy()
    sig["timestamp"] = pd.to_datetime(sig["timestamp"], utc=True, errors="coerce")

    buy_cfg, sell_cfg = load_base_dual_engine_configs(asset)

    try:
        buy_trades, sell_trades = run_canonical_replay(bars, buy_cfg, sell_cfg, signals_df=sig)
    except Exception:
        return signals_df

    # Trade dict has 'signal_bar' (int index into bars) and 'net_pnl'.
    # Signal rows have timestamp matching bars['timestamp'][signal_bar].
    # Build signal_bar_index → net_pnl map, then map each signal row by its bar index.
    pnl_by_bar: dict[int, float] = {}
    for t in buy_trades + sell_trades:
        sb = t.get("signal_bar")
        if sb is not None:
            pnl_by_bar[int(sb)] = float(t.get("net_pnl", 0.0))

    # Build timestamp → bar index from bars (UTC-aware)
    ts_series = bars["timestamp"].reset_index(drop=True)
    ts_to_bar: dict = {}
    for idx, ts_val in ts_series.items():
        ts_to_bar[ts_val] = int(idx)
        ts_to_bar[str(ts_val)] = int(idx)

    nets = []
    for _, row in sig.iterrows():
        ts_val = row["timestamp"]
        bar_idx = ts_to_bar.get(ts_val) or ts_to_bar.get(str(ts_val))
        nets.append(pnl_by_bar.get(bar_idx, 0.0) if bar_idx is not None else 0.0)

    sig["net_pnl"] = nets
    sig["executed"] = [1 if p != 0.0 else 0 for p in nets]
    return sig


def _compute_universe_hash(df: pd.DataFrame) -> str:
    """Deterministic hash of timestamp+signal pairs."""
    sig_rows = df[df["signal"].astype(str).isin(["1", "-1"])].copy()
    sig_rows = sig_rows.sort_values("timestamp")
    key = "|".join(f"{r['timestamp']}:{r['signal']}" for _, r in sig_rows.iterrows())
    return hashlib.sha256(key.encode()).hexdigest()[:24]


def build_month(label: str, tid: str, verbose: bool = True, asset: str = "gold") -> dict:
    """Build signal universe for one month. Returns metadata dict."""
    oos_dir = _runs_root(asset) / tid / "oos"
    out_dir = _universe_root(asset) / tid
    out_dir.mkdir(parents=True, exist_ok=True)
    out_csv = out_dir / "raw_signal_universe.csv"
    out_meta = out_dir / "universe_meta.json"

    if verbose:
        print(f"\n[{label}] Building signal universe from {tid}...")

    raw_df, source_name = _load_candidates(oos_dir)
    if raw_df is None:
        print(f"[{label}] ERROR: no candidates CSV found in {oos_dir}")
        return {"month": label, "train_id": tid, "status": "missing_source"}

    if verbose:
        print(f"[{label}]   Source: {source_name} ({len(raw_df)} rows)")

    # Filter to pivot events
    events_df = _filter_to_events(raw_df)
    if verbose:
        print(f"[{label}]   After event filter: {len(events_df)} rows")

    # Validate dual-head
    dual = _check_dual_head(events_df)
    if not dual:
        # Fallback: try unfiltered raw
        dual_raw = _check_dual_head(raw_df)
        if dual_raw:
            events_df = raw_df[raw_df["signal"].astype(str).isin(["1", "-1", "1.0", "-1.0"])].copy() if "signal" in raw_df.columns else raw_df.copy()
            dual = True
            if verbose:
                print(f"[{label}]   ⚠️  is_event filter removed dual-head; using raw signal rows ({len(events_df)})")
        else:
            print(f"[{label}]   ⚠️  SINGLE-HEAD model (buy or sell probs near zero) — signals will be one-sided")

    # Apply orchestrator
    try:
        orch_df = _apply_orchestrator(events_df, asset=asset)
    except Exception as e:
        print(f"[{label}]   ERROR applying orchestrator: {e}")
        return {"month": label, "train_id": tid, "status": "orchestrator_error", "error": str(e)}

    # Keep only rows with a non-zero signal
    universe = orch_df[orch_df["signal"].astype(str).isin(["1", "-1"])].copy()

    # Add side column
    universe["side"] = universe["signal"].map({1: "BUY", -1: "SELL"})

    # Normalize timestamp to UTC string
    universe["timestamp"] = pd.to_datetime(universe["timestamp"], utc=True, errors="coerce").dt.strftime("%Y-%m-%dT%H:%M:%S+00:00")

    # Run canonical replay to attach real net_pnl per signal
    if not universe.empty:
        universe = _run_canonical_replay_pnl(universe, tid, asset=asset)
        if verbose:
            executed = int(universe.get("executed", pd.Series([])).sum()) if "executed" in universe.columns else 0
            print(f"[{label}]   Canonical replay: {executed} trades executed, net_pnl attached")

    # Select and order output columns (keep only what exists)
    out_cols = [c for c in OUTPUT_COLS + ["net_pnl", "executed"] if c in universe.columns]
    # Always include timestamp, side, signal
    for c in ("timestamp", "side", "signal"):
        if c not in out_cols:
            out_cols.insert(0, c)
    universe = universe[out_cols].reset_index(drop=True)

    # Compute hash
    universe_hash = _compute_universe_hash(universe)

    n = len(universe)
    buys = int((universe["signal"] == 1).sum())
    sells = int((universe["signal"] == -1).sum())

    # Save CSV
    universe.to_csv(out_csv, index=False)

    # Save metadata
    meta = {
        "month": label,
        "train_id": tid,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_file": source_name,
        "n_signals": n,
        "n_buy": buys,
        "n_sell": sells,
        "dual_head": dual,
        "universe_hash": universe_hash,
        "status": "ok",
        "environment_lock": str(ROOT / "config" / "environment_lock.json"),
    }
    out_meta.write_text(json.dumps(meta, indent=2))

    if verbose:
        print(f"[{label}]   ✅ n={n} BUY={buys} SELL={sells} hash={universe_hash}")
        print(f"[{label}]   → {out_csv}")

    return meta


def verify_hashes(verbose: bool = True, asset: str = "gold") -> bool:
    """Verify all existing universe hashes match stored metadata."""
    index_path = _universe_root(asset) / "universe_index.json"
    if not index_path.exists():
        print("No universe_index.json found — run builder first.")
        return False

    index = json.loads(index_path.read_text())
    all_ok = True
    for entry in index.get("months", []):
        tid = entry["train_id"]
        stored_hash = entry.get("universe_hash", "")
        csv_path = _universe_root(asset) / tid / "raw_signal_universe.csv"
        if not csv_path.exists():
            print(f"[{entry['month']}] MISSING: {csv_path}")
            all_ok = False
            continue
        df = pd.read_csv(csv_path, low_memory=False)
        computed = _compute_universe_hash(df)
        ok = computed == stored_hash
        if verbose:
            status = "✅ OK" if ok else f"❌ MISMATCH (stored={stored_hash} computed={computed})"
            print(f"[{entry['month']}] {status}  n={entry['n_signals']}")
        if not ok:
            all_ok = False
    return all_ok


def build_all(month_filter: str | None = None, verbose: bool = True, asset: str = "gold") -> dict:
    """Build signal universe for all (or one) months."""
    asset_months = _asset_months(asset)
    months = asset_months if month_filter is None else [(l, t) for l, t in asset_months if l == month_filter.upper()]
    if not months:
        print(f"Month '{month_filter}' not found. Valid: {[l for l,_ in asset_months]}")
        return {}

    results = []
    for label, tid in months:
        meta = build_month(label, tid, verbose=verbose, asset=asset)
        results.append(meta)

    # Write universe index
    index = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "n_months": len([r for r in results if r.get("status") == "ok"]),
        "total_signals": sum(r.get("n_signals", 0) for r in results),
        "months": results,
    }
    index_path = _universe_root(asset) / "universe_index.json"
    index_path.parent.mkdir(parents=True, exist_ok=True)
    index_path.write_text(json.dumps(index, indent=2))

    if verbose:
        print(f"\n{'='*60}")
        print(f"UNIVERSE BUILD COMPLETE")
        print(f"{'='*60}")
        ok = [r for r in results if r.get("status") == "ok"]
        print(f"  Months OK: {len(ok)}/{len(results)}")
        print(f"  Total signals: {sum(r.get('n_signals',0) for r in ok)}")
        for r in ok:
            print(f"  {r['month']:>4}: n={r['n_signals']:>4} BUY={r['n_buy']:>4} SELL={r['n_sell']:>3} hash={r['universe_hash']} dual={r['dual_head']}")
        print(f"  Index: {index_path}")

    return index


if __name__ == "__main__":
    import warnings
    warnings.filterwarnings("ignore")

    parser = argparse.ArgumentParser(description="SignalUniverseBuilderV1")
    parser.add_argument("--month", default=None, help="Build single month (e.g. OCT, or JUN for sp500)")
    parser.add_argument("--asset", default="gold",
                         help="gold (default) = identity, unchanged 7-month certified list. "
                              "Any other value reads its months from config/assets/<asset>.json 'sweep.months'.")
    parser.add_argument("--verify", action="store_true", help="Verify hashes only")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    if args.verify:
        ok = verify_hashes(verbose=not args.quiet, asset=args.asset)
        sys.exit(0 if ok else 1)
    else:
        build_all(month_filter=args.month, verbose=not args.quiet, asset=args.asset)
