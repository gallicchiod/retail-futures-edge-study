#!/usr/bin/env python3
"""LSTM EDGE, POLICY-FREE, OUT-OF-SAMPLE — does the model itself predict, per asset?

Why this exists (2026-07-25): every SP500/BTC verdict so far was produced by running
the FULL stack (LSTM -> gold-tuned policy -> sweep -> walk-forward). That conflates two
very different failures: "the model has no signal" vs "the model has signal but a
gold-specific policy destroys it". The second is fixable, the first is not — and they
must not be judged with the same number.

This measures ONLY the model layer, on OOS months (data the model never saw):
    for every emitted signal, the forward return in the DIRECTION THE MODEL CALLED,
    at several horizons. No thresholds, no SL/TP, no time-stop, no cost tuning.

Baselines (both essential — a raw positive number means nothing without them):
  - drift    : mean forward return of ALL bars in the same window, same direction mix.
               In a rising market a long-biased model looks good for free.
  - shuffled : same signals moved to random timestamps (seeded). This is the
               "no-information" reference for THIS asset and window.

Reading: edge_vs_shuffled is the honest quantity. If it is ~0 the model layer has no
predictive content and no policy can rescue it. If it is clearly positive, the model
works and any failure downstream belongs to the policy layer.

Usage: venv/bin/python scripts/lstm_edge_oos.py [gold] [sp500] ...
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

HORIZONS = (10, 30, 60, 120, 240)   # in bars (1-min)
N_SHUFFLES = 20

RUNS = {
    "gold": (ROOT / "storage/runs", ["train_20251001_000000", "train_20251101_000000",
                                     "train_20251201_000000", "train_20260101_000000",
                                     "train_20260201_000000", "train_20260301_000000",
                                     "train_20260401_000000", "train_20260501_000000",
                                     "train_20260601_000000"]),
    "sp500": (ROOT / "storage/runs_sp500", ["train_20251001_000000", "train_20251101_000000",
                                            "train_20251201_000000", "train_20260101_000000",
                                            "train_20260201_000000", "train_20260301_000000",
                                            "train_20260401_000000", "train_20260501_000000",
                                            "train_20260601_000000"]),
    "btc": (ROOT / "storage/runs_btc", ["train_20251001_000000", "train_20251101_000000",
                                     "train_20251201_000000", "train_20260101_000000",
                                     "train_20260201_000000", "train_20260301_000000",
                                     "train_20260401_000000", "train_20260501_000000",
                                     "train_20260601_000000"]),
}


def _read_any(base: Path, stem: str) -> pd.DataFrame | None:
    for ext in (".csv", ".zip"):
        p = base / f"{stem}{ext}"
        if p.exists():
            try:
                return pd.read_csv(p, low_memory=False)
            except Exception:
                continue
    return None


def load_month(run_dir: Path):
    """Return (signals, bars) for one OOS month, or None."""
    oos = run_dir / "oos"
    if not oos.is_dir():
        return None
    sig = _read_any(oos, "4_lstm_events_oos_candidates")
    if sig is None:
        sig = _read_any(oos, "4_lstm_events_oos")
    bars = _read_any(oos, "gold_data_oos_upto_now")
    if sig is None or bars is None or "timestamp" not in sig.columns:
        return None
    for df in (sig, bars):
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    bars = bars.dropna(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
    sig = sig.dropna(subset=["timestamp"])
    if "lstm_buy_prob" not in sig.columns or "lstm_sell_prob" not in sig.columns:
        return None
    return sig, bars


def directional_edge(sig: pd.DataFrame, bars: pd.DataFrame, h: int,
                     ts_override: np.ndarray | None = None) -> tuple[float, float, int]:
    """Mean forward return (%) in the model's called direction, and hit rate."""
    close = bars["close"].astype(float).to_numpy()
    idx = {t: i for i, t in enumerate(bars["timestamp"].to_numpy())}
    ts = ts_override if ts_override is not None else sig["timestamp"].to_numpy()
    bp = pd.to_numeric(sig["lstm_buy_prob"], errors="coerce").to_numpy()
    sp = pd.to_numeric(sig["lstm_sell_prob"], errors="coerce").to_numpy()
    side = np.where(bp > sp, 1.0, -1.0)          # the model's directional call
    rets = []
    for t, s in zip(ts, side):
        i = idx.get(t)
        if i is None or i + h >= len(close) or close[i] <= 0:
            continue
        rets.append(s * (close[i + h] - close[i]) / close[i] * 100.0)
    if not rets:
        return float("nan"), float("nan"), 0
    r = np.array(rets)
    return float(r.mean()), float((r > 0).mean()), len(r)


def drift_baseline(sig: pd.DataFrame, bars: pd.DataFrame, h: int) -> float:
    """Mean forward return of ALL bars, weighted by the model's own long/short mix —
    i.e. what the same directional bias would earn by firing at random times."""
    close = bars["close"].astype(float).to_numpy()
    if len(close) <= h:
        return float("nan")
    fwd = (close[h:] - close[:-h]) / close[:-h] * 100.0
    bp = pd.to_numeric(sig["lstm_buy_prob"], errors="coerce").to_numpy()
    sp = pd.to_numeric(sig["lstm_sell_prob"], errors="coerce").to_numpy()
    long_frac = float((bp > sp).mean()) if len(bp) else 0.5
    return float(fwd.mean() * (2 * long_frac - 1))


def main() -> int:
    assets = sys.argv[1:] or ["gold", "sp500"]
    print(f"\n{'='*104}")
    print("EDGE DELL'LSTM — SOLO MODELLO, FUORI CAMPIONE (nessuna policy, nessun costo, nessuna soglia)")
    print(f"{'='*104}")
    for asset in assets:
        base, tids = RUNS.get(asset, (None, []))
        if base is None or not base.is_dir():
            print(f"\n{asset}: nessun run\n"); continue
        months = []
        for tid in tids:
            m = load_month(base / tid)
            if m:
                months.append((tid, *m))
        if not months:
            print(f"\n{asset}: nessun mese OOS utilizzabile\n"); continue

        print(f"\n### {asset.upper()} — {len(months)} mesi OOS")
        print(f"{'h(bar)':>7} {'n':>6} {'edge%':>9} {'hit%':>7} {'drift%':>9} "
              f"{'shuffled%':>10} {'EDGE NETTO':>11} {'z':>6}")
        print("-" * 76)
        for h in HORIZONS:
            tot_r, tot_hit, tot_n, drifts = [], [], 0, []
            sh_all = []
            for tid, sig, bars in months:
                e, hit, n = directional_edge(sig, bars, h)
                if n == 0 or not np.isfinite(e):
                    continue
                tot_r.append(e * n); tot_hit.append(hit * n); tot_n += n
                drifts.append(drift_baseline(sig, bars, h) * n)
                pool = bars["timestamp"].to_numpy()[: max(len(bars) - h - 1, 1)]
                for k in range(N_SHUFFLES):
                    rng = np.random.default_rng(7000 + k)
                    fake = rng.choice(pool, size=min(len(sig), len(pool)), replace=False)
                    se, _, sn = directional_edge(sig.iloc[:len(fake)], bars, h, ts_override=fake)
                    if sn and np.isfinite(se):
                        sh_all.append(se)
            if tot_n == 0:
                continue
            edge = sum(tot_r) / tot_n
            hit = sum(tot_hit) / tot_n * 100
            drift = sum(drifts) / tot_n
            sh = np.array(sh_all)
            sh_mean = float(sh.mean()) if len(sh) else float("nan")
            sh_std = float(sh.std()) if len(sh) else float("nan")
            net = edge - sh_mean
            z = net / sh_std if sh_std and np.isfinite(sh_std) and sh_std > 0 else float("nan")
            print(f"{h:>7} {tot_n:>6} {edge:>+9.4f} {hit:>6.1f}% {drift:>+9.4f} "
                  f"{sh_mean:>+10.4f} {net:>+11.4f} {z:>+6.1f}")
        print("-" * 76)
    print("\nEDGE NETTO = edge reale - edge su segnali collocati a caso (stesso asset, stessa finestra).")
    print("z = quante deviazioni standard sopra il caso. |z|<2 = indistinguibile dal rumore.")
    print(f"{'='*104}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
