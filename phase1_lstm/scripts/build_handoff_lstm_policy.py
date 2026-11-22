#!/usr/bin/env python
"""Build ONE consolidated CSV per asset for an external analysis agent.

  oro/oro_oos_2025-07_2026-08.csv      14 OOS months of gold_mgc, in sequence: market + 34 features
                                       + LSTM outputs (ensemble mean) + chain signals + month labels
  btc/btc_oos_2025-07_2026-08.csv      same for btc
  argento/argento_features_labels_2025-01_2026-08.csv
                                       silver has NO model: features + labels only, one row per bar,
                                       assembled from the 17 rolling 4-month label windows

Plus, per chain asset, the raw in-sample `4_lstm_predictions.csv` of every month (copied as-is
into finestre_training/: the training window of that month's model). INFO.md is hand-written.

Sources are read from storage/ and never modified.
Run: venv/bin/python scripts/build_handoff_lstm_policy.py   (INFO.md is hand-written and kept)
"""
from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]  # repo root (script lives in scripts/)
OUT = ROOT / "legacy_lstm" / "handoff_lstm_policy"
FLOAT_FMT = "%.8g"

# raw-scale columns whose normalised twin is in the LSTM whitelist — recomputable from OHLCV, dropped for size
RAW_TWINS = [
    "ma_5", "ma_10", "ma_20", "ma_50", "ma_200", "bb_upper", "bb_middle", "bb_lower", "bb_width",
    "macd", "macd_signal", "macd_histogram", "macd_hist", "momentum", "price_change", "daily_range",
    "vwap", "obv", "volume_ma", "rsi_ma", "price_norm", "macd_hist_atr", "wap", "bar_count",
]
# columns that are NOT what their name says (verified 2026-09-13) — never exported
MISLEADING = ["next_pivot_pct_move", "next_pivot_price_delta",   # in OOS frames == 2*atr_pct, not a model head
              "meta_prob_buy", "meta_prob_sell", "meta_prob_hold"]  # present before the model stage, provenance unknown



def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 24), b""):
            h.update(b)
    return h.hexdigest()


def norm_ts(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, utc=True).dt.strftime("%Y-%m-%d %H:%M:%S")


def prune(df: pd.DataFrame, keep_always: List[str]) -> tuple[pd.DataFrame, Dict[str, List[str]]]:
    """Drop all-NaN, constant, raw-twin and misleading columns; report what went."""
    dropped: Dict[str, List[str]] = {"all_nan": [], "constant": [], "raw_twin": [], "misleading": []}
    for c in list(df.columns):
        if c in keep_always:
            continue
        if c in MISLEADING:
            dropped["misleading"].append(c)
        elif c in RAW_TWINS:
            dropped["raw_twin"].append(c)
        elif df[c].isna().all():
            dropped["all_nan"].append(c)
        elif df[c].nunique(dropna=True) <= 1:
            dropped["constant"].append(f"{c}={df[c].dropna().iloc[0]!r}" if df[c].notna().any() else c)
    names = [x.split("=")[0] for v in dropped.values() for x in v]
    return df.drop(columns=names), dropped


def build_chain(asset: str, sub: str) -> Dict:
    ns = ROOT / "storage" / f"runs_{asset}"
    frames = []
    for run in sorted(ns.glob("train_*")):
        z = run / "oos/gold_data_oos_upto_now.zip"
        if not z.exists():
            raise SystemExit(f"missing {z}")
        with zipfile.ZipFile(z) as zf:
            name = [n for n in zf.namelist() if n.endswith(".csv")][0]
            df = pd.read_csv(zf.open(name), low_memory=False)
        df.insert(1, "train_id", run.name)
        frames.append(df)
        print(f"  {run.name}: {len(df):,} barre", flush=True)
    df = pd.concat(frames, ignore_index=True)
    df["timestamp"] = norm_ts(df["timestamp"])
    if df["timestamp"].duplicated().any():
        raise SystemExit(f"{asset}: duplicate timestamps across OOS months")
    if not df["timestamp"].is_monotonic_increasing:
        raise SystemExit(f"{asset}: timestamps not monotonic")
    df, dropped = prune(df, keep_always=["timestamp", "train_id", "contract", "expiry"])
    first, last = df["timestamp"].iloc[0][:7], df["timestamp"].iloc[-1][:7]
    dst = OUT / sub / f"{sub}_oos_{first}_{last}.csv"
    dst.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dst, index=False, float_format=FLOAT_FMT)
    return {"file": str(dst.relative_to(OUT)), "rows": len(df), "cols": len(df.columns),
            "first_ts": df["timestamp"].iloc[0], "last_ts": df["timestamp"].iloc[-1],
            "months": int(df["train_id"].nunique()), "bytes": dst.stat().st_size, "sha256": sha256(dst),
            "dropped_columns": dropped, "columns": list(df.columns)}


def copy_insample(asset: str, sub: str) -> List[Dict]:
    """Raw copy of every month's 4_lstm_predictions.csv (training window + labels + single-model outputs)."""
    out = []
    for run in sorted((ROOT / "storage" / f"runs_{asset}").glob("train_*")):
        src = run / "4_lstm_predictions.csv"
        if not src.exists():
            raise SystemExit(f"missing {src}")
        dst = OUT / sub / "finestre_training" / f"{run.name}.csv"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        out.append({"file": str(dst.relative_to(OUT)), "bytes": dst.stat().st_size, "sha256": sha256(dst)})
        print(f"  copiato {run.name}/4_lstm_predictions.csv ({dst.stat().st_size/1e6:,.0f} MB)", flush=True)
    return out



def build_silver() -> Dict:
    """One row per bar from 17 overlapping 4-month windows. For month M prefer the window where M is
    the 2nd month (1 month of indicator warm-up behind, 2 months of pivot confirmation ahead),
    then 3rd, then 1st, then 4th (last: labels truncated at the window end)."""
    ns = ROOT / "storage/runs_sil"
    runs = sorted(ns.glob("train_*"))
    ranges = {}
    for run in runs:
        head = pd.read_csv(run / "3_labels.csv", usecols=["timestamp"])
        ts = pd.to_datetime(head["timestamp"], utc=True)
        ranges[run.name] = sorted(ts.dt.strftime("%Y-%m").unique())
    months = sorted({m for v in ranges.values() for m in v})
    pref = {2: 0, 3: 1, 1: 2, 4: 3}
    choice = {}
    for m in months:
        cands = [(pref[v.index(m) + 1], k) for k, v in ranges.items() if m in v]
        choice[m] = min(cands)[1]
    frames = []
    for run in runs:
        mine = [m for m, k in choice.items() if k == run.name]
        if not mine:
            continue
        df = pd.read_csv(run / "3_labels.csv", low_memory=False)
        ym = pd.to_datetime(df["timestamp"], utc=True).dt.strftime("%Y-%m")
        df = df[ym.isin(mine)].copy()
        df.insert(1, "source_train_id", run.name)
        frames.append(df)
        print(f"  {run.name} -> mesi {mine}: {len(df):,} barre", flush=True)
    df = pd.concat(frames, ignore_index=True)
    df["timestamp"] = norm_ts(df["timestamp"])
    df = df.sort_values("timestamp", kind="stable").reset_index(drop=True)
    if df["timestamp"].duplicated().any():
        raise SystemExit("silver: duplicate timestamps")
    df, dropped = prune(df, keep_always=["timestamp", "source_train_id", "contract", "expiry"])
    first, last = df["timestamp"].iloc[0][:7], df["timestamp"].iloc[-1][:7]
    dst = OUT / "argento" / f"argento_features_labels_{first}_{last}.csv"
    dst.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dst, index=False, float_format=FLOAT_FMT)
    return {"file": str(dst.relative_to(OUT)), "rows": len(df), "cols": len(df.columns),
            "first_ts": df["timestamp"].iloc[0], "last_ts": df["timestamp"].iloc[-1],
            "months": len(months), "month_source": choice, "bytes": dst.stat().st_size, "sha256": sha256(dst),
            "dropped_columns": dropped, "columns": list(df.columns)}


def main() -> None:
    for p in OUT.iterdir():                      # wipe everything except this script and the README
        if p.name in {"INFO.md"}:
            continue
        shutil.rmtree(p) if p.is_dir() else p.unlink()
    manifest = {"generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "assets": {}}
    for asset, sub in (("gold_mgc", "oro"), ("btc", "bitcoin")):
        print(f"== {sub}")
        m = build_chain(asset, sub)
        m["insample_4_lstm_predictions"] = copy_insample(asset, sub)
        manifest["assets"][sub] = m
    print("== argento"); manifest["assets"]["argento"] = build_silver()
    (OUT / ".manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    for k, v in manifest["assets"].items():
        print(f"{k}: {v['file']}  {v['rows']:,} righe × {v['cols']} col  {v['bytes']/1e6:,.0f} MB")


if __name__ == "__main__":
    main()
