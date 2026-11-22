#!/usr/bin/env python3
"""Asset screening — decide in minutes whether an asset can work, before spending
hours on training.

Born from the SP500 campaign (2026-07-22..25): three days of pipeline work produced
PF 1.37 / walk-forward 4-8 = no usable edge, and the post-mortem showed the reasons
were visible in the RAW BARS from the start. This computes those same quantities so
a new asset can be triaged up front.

PRIMARY CRITERION — ac1 (lag-1 autocorrelation of 1-min returns) = predictability at
the timescale the model actually operates on (1-min bars, 60-step windows).

  gold  (works: PF 2.1, 12/12 months)     ac1 = +0.201
  sp500 (fails: PF 1.37, walk-forward 4/8) ac1 = +0.003   <- 70x less

Verified NOT an artifact: identical excluding weekends (+0.219), excluding zero-return
bars (+0.201; gold has 0.0% of them), and the gap CLOSES at 5-min aggregation (both
~+0.027) — the difference is specific to the 1-minute scale, i.e. exactly where the
model looks. An asset whose 1-min returns are a random walk has nothing for a pivot
model to learn, however healthy the in-sample metrics look.

Counter-example that killed the obvious hypothesis: "volatility vs cost" is ANTI-
correlated with success here — SP500 has the BETTER edge/cost ratio (20.7 vs gold's
9.0) and still fails. Signal size is not the binding constraint; predictability is.
edge_to_cost is kept as a secondary sanity check (an asset needs both), not as the call.

Secondary dimensions: bars_per_day (learning material), has_volume (1 of 34 features),
frac_bars_above_cost (tradeable moves at all).

Usage:
    venv/bin/python scripts/asset_screening.py                  # all assets with data
    venv/bin/python scripts/asset_screening.py btc              # one asset
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

# Data sources per asset: gold's master lives at the repo root, others under storage/data/.
SOURCES = {
    "gold": ROOT / "storage/runs/train_20260601_000000/1_raw.csv",
    "sp500": ROOT / "storage/data/sp500/sp500_1min.csv",
    "btc": ROOT / "storage/data/btc/btc_1min.csv",
}

# Round-trip cost % per asset (from config/assets/<asset>.json cost_model.default_pct;
# gold uses the liquid-hours MGC figure the certified runs were measured with).
COST_PCT = {"gold": 0.0075, "sp500": 0.005, "btc": None}  # btc: derived below if config has it

TP_MULT_REFERENCE = 2.5  # a mid-grid take-profit in ATR multiples, same for all assets


def _load(path: Path, max_rows: int = 200_000) -> pd.DataFrame | None:
    if not path.exists():
        return None
    df = pd.read_csv(path, usecols=lambda c: c in
                     ("timestamp", "open", "high", "low", "close", "volume"))
    if len(df) > max_rows:
        df = df.tail(max_rows).reset_index(drop=True)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    return df.dropna(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)


def _cost_for(asset: str) -> float | None:
    if COST_PCT.get(asset) is not None:
        return COST_PCT[asset]
    cfg_path = ROOT / "config/assets" / f"{asset}.json"
    if cfg_path.exists():
        cm = json.loads(cfg_path.read_text()).get("cost_model") or {}
        if cm.get("default_pct") is not None:
            return float(cm["default_pct"])
    return None


def screen(asset: str, df: pd.DataFrame) -> dict:
    ts = df["timestamp"]
    n_days = max(ts.dt.normalize().nunique(), 1)
    bars_per_day = len(df) / n_days

    # True Range, session-aware: never measure across a >60min gap (same rule the
    # feature layer uses) so the overnight jump is not counted as intrabar range.
    gap = (ts.diff().dt.total_seconds() > 3600).fillna(False)
    prev_close = df["close"].shift()
    tr = pd.concat([
        df["high"] - df["low"],
        (df["high"] - prev_close).abs().mask(gap),
        (df["low"] - prev_close).abs().mask(gap),
    ], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()
    atr_pct = (atr / df["close"] * 100).dropna()
    atr_pct_median = float(atr_pct.median())

    ret = df["close"].pct_change().mask(gap).dropna() * 100  # in %
    cost = _cost_for(asset)
    edge_to_cost = (TP_MULT_REFERENCE * atr_pct_median / cost) if cost else float("nan")
    frac_above_cost = float((ret.abs() > cost).mean()) if cost else float("nan")
    autocorr = float(ret.autocorr(lag=1)) if len(ret) > 10 else float("nan")
    # Robustness controls (gold's ac1 survived all three; see module docstring).
    ret_nz = ret[ret != 0]
    autocorr_nz = float(ret_nz.autocorr(lag=1)) if len(ret_nz) > 10 else float("nan")
    ret_5m = df["close"].iloc[::5].pct_change().dropna()
    autocorr_5m = float(ret_5m.autocorr(lag=1)) if len(ret_5m) > 10 else float("nan")

    # Variance ratio across horizons — the robust version of ac1. VR(q) = Var(q-bar
    # return) / (q * Var(1-bar return)): 1.0 = random walk, >1 = moves persist (what a
    # directional model can exploit), <1 = mean reverting. Aggregates structure over
    # many horizons instead of trusting a single lag. Empirically: gold peaks at 1.38
    # (real momentum spanning 2-30min), SP500 stays 0.95-1.04 at EVERY horizon = random
    # walk everywhere -> no timescale change or filtering can rescue it.
    c = df["close"].astype(float)
    v1 = c.pct_change().dropna().var()
    vr = {}
    for q in (2, 3, 5, 10, 15, 30, 60):
        rq = c.iloc[::q].pct_change().dropna()
        vr[q] = float(rq.var() / (q * v1)) if v1 > 0 and len(rq) > 10 else float("nan")
    vr_max = max((v for v in vr.values() if np.isfinite(v)), default=float("nan"))

    # Interpolation/smoothing signature: a synthetic feed would show flat bars and
    # repeated closes (and would inflate ac1 artificially). Gold: 0.00%/0.01% -> clean.
    o, h, l = (df[x].astype(float) for x in ("open", "high", "low"))
    flat_frac = float(((h == l) & (o == c)).mean())
    repeated_close_frac = float((c.diff() == 0).mean())

    return {
        "asset": asset,
        "bars": len(df),
        "days": n_days,
        "span": f"{ts.min():%Y-%m-%d}→{ts.max():%Y-%m-%d}",
        "bars_per_day": bars_per_day,
        "atr_pct_median": atr_pct_median,
        "cost_pct": cost,
        "edge_to_cost": edge_to_cost,
        "frac_bars_above_cost": frac_above_cost,
        "autocorr_lag1": autocorr,
        "autocorr_nonzero": autocorr_nz,
        "autocorr_5min": autocorr_5m,
        "vr_by_horizon": vr,
        "vr_max": vr_max,
        "flat_bar_frac": flat_frac,
        "repeated_close_frac": repeated_close_frac,
        "has_volume": bool("volume" in df.columns and pd.to_numeric(
            df["volume"], errors="coerce").fillna(0).abs().sum() > 0),
    }


def verdict(r: dict, ref: dict | None) -> str:
    """Screening call. PRIMARY = ac1 (predictability at the model's timescale),
    calibrated on the only two known outcomes: gold ac1=+0.201 works, sp500 ac1=+0.003
    does not. Thresholds are deliberately coarse — with n=2 references this is a triage
    signal, not a calibrated probability."""
    ac, vrm = r["autocorr_lag1"], r["vr_max"]
    if not np.isfinite(ac) or not np.isfinite(vrm):
        return "N/A"
    # Call on the PAIR (ac1 at the operating scale, VR peak across horizons).
    # gold: ac1 +0.201 / VR 1.38 -> works. sp500: +0.003 / 1.04 -> random walk everywhere.
    if ac >= 0.10 and vrm >= 1.20:
        base = "PROMETTENTE (struttura reale)"
    elif ac >= 0.04 or vrm >= 1.12:
        base = "INCERTO (serve test)"
    else:
        base = "SCARTARE (random walk a ogni scala)"
    notes = []
    if np.isfinite(r["edge_to_cost"]) and r["edge_to_cost"] < 5:
        notes.append("movimenti troppo piccoli vs costo")
    if r["bars_per_day"] < 500:
        notes.append("poche barre/giorno")
    if not r["has_volume"]:
        notes.append("no volume (1 feature morta)")
    return base + (f" — {', '.join(notes)}" if notes else "")


def main() -> int:
    wanted = sys.argv[1:] or list(SOURCES)
    rows = []
    for a in wanted:
        path = SOURCES.get(a)
        if path is None:
            print(f"{a}: sorgente sconosciuta"); continue
        df = _load(path)
        if df is None:
            print(f"{a}: dati assenti ({path})"); continue
        rows.append(screen(a, df))

    ref = next((r for r in rows if r["asset"] == "gold"), None)
    print(f"\n{'='*94}")
    print("ASSET SCREENING — metriche calcolate dalle barre grezze (nessun training)")
    print(f"{'='*94}")
    _ac_hdr, _vr_hdr = "ac(1)", "VRmax"
    print(f"{'asset':7} {'bars/day':>9} {'ATR%med':>9} {'cost%':>7} {'edge/cost':>10} "
          f"{_ac_hdr:>7} {_vr_hdr:>6} {'vol':>4}  verdetto")
    print("-" * 94)
    for r in rows:
        print(f"{r['asset']:7} {r['bars_per_day']:9.0f} {r['atr_pct_median']:9.4f} "
              f"{(r['cost_pct'] if r['cost_pct'] else float('nan')):7.4f} "
              f"{r['edge_to_cost']:10.1f} "
              f"{r['autocorr_lag1']:+7.3f} {r['vr_max']:6.2f} "
              f"{'sì' if r['has_volume'] else 'no':>4}  {verdict(r, ref)}")
    print("-" * 94)
    for r in rows:
        vrs = " ".join(f"{q}m:{v:.2f}" for q, v in r["vr_by_horizon"].items() if np.isfinite(v))
        print(f"  {r['asset']:6} VR per orizzonte: {vrs}")
        print(f"  {'':6} firme interpolazione: barre piatte {r['flat_bar_frac']*100:.2f}%, "
              f"close ripetuti {r['repeated_close_frac']*100:.2f}%")
    print("-" * 94)
    print("ac(1) = autocorrelazione lag-1 dei rendimenti a 1min = PREVEDIBILITÀ alla scala")
    print("        su cui lavora il modello. DISCRIMINANTE PRINCIPALE (gold +0.201 funziona,")
    print("        sp500 +0.003 no; verificato non-artefatto: regge a feriali/no-zero, e la")
    print("        differenza sparisce a 5min → è specifica del minuto).")
    print("edge/cost = (2.5 x ATR%mediana) / costo — check secondario: SP500 ce l'ha MIGLIORE")
    print("        di gold e fallisce comunque. La dimensione del segnale non è il vincolo.")
    print(f"{'='*94}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
