#!/usr/bin/env python
"""Data-schema audit — which bars are real market activity, and which are filler?

Gold's 1-minute history is a complete calendar grid: every day carries 1440 bars,
Saturdays included, when the instrument does not trade. Those bars are not gaps and
not flat — they are degenerate micro-noise, and any correlation study run over them
measures the filler instead of the market.

Measured on train_20260501's May frame:

    Saturdays  ac(1) -0.88..-0.95   sigma 0.0021%   daily range 0.15-0.18
    Sundays    ac(1) -0.07..-0.48   sigma 0.010-0.029%
    weekdays   ac(1) -0.11..+0.27   sigma 0.026-0.042%   range 80-131

Near-perfect bar-to-bar reversal at 14x lower volatility is the signature of a
non-trading period rendered as ticks, and mean-reversion oscillators predict it
trivially — which is how a logistic reached AUC 0.71 on a target it cannot really
predict (docs/M1BIS_CORRECTION_20260726.md).

This script does NOT hardcode a market calendar. Assuming "Saturday is closed" would
be exactly the hand-picked parameter the project forbids, and it would not transfer
to BTC (which really does trade weekends). Instead it measures per-day realised
volatility, looks for a natural separation in its distribution, and derives the cut
from that gap. If a distribution has no such separation, the asset is reported as
"no filler detected" rather than being cut at an invented threshold.

Usage::

    venv/bin/python scripts/data_schema_audit.py
    venv/bin/python scripts/data_schema_audit.py gold
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

LOG = logging.getLogger("schema_audit")
ROOT = Path(__file__).resolve().parents[1]

SOURCES = {
    "gold": ROOT / "storage/runs/train_20260601_000000/1_raw.csv",
    "sp500": ROOT / "storage/data/sp500/sp500_1min.csv",
    "btc": ROOT / "storage/data/btc/btc_1min.csv",
}
MIN_BARS_PER_BUCKET = 30       # below this an hour is too thin to characterise
OUT = ROOT / "storage/research/data_schema/audit.json"


def per_bucket_stats(df: pd.DataFrame) -> pd.DataFrame:
    """Realised volatility and bar-to-bar autocorrelation, per clock hour.

    Daily buckets. Hourly was tried and is WORSE: at hourly granularity the volatility
    distribution becomes continuous (separation collapses 0.59 -> 0.03 decades) and the
    gap-finder detects nothing at all.

    KNOWN LIMITATION, open: gold reopens Sunday 22:00 UTC, so a whole-Sunday bucket mixes
    ~22 filler hours with ~2 real ones, and the real ones lift the day above the cut.
    Daily granularity therefore catches every Saturday and MISSES the Sunday filler
    (~1200 bars x 17 Sundays). The Saturday detection is sound; Sunday needs a
    sub-daily method that does not dissolve the separation. Do not read the reported
    filler fraction as complete — it is a lower bound.
    """
    df = df.sort_values("timestamp").reset_index(drop=True)
    close = pd.to_numeric(df["close"], errors="coerce")
    keys = df["timestamp"].dt.date
    rows = []
    for bucket, g in df.assign(_c=close).groupby(keys):
        c = g["_c"].dropna()
        if len(c) < MIN_BARS_PER_BUCKET:
            continue
        r = c.pct_change().dropna()
        if r.empty or not np.isfinite(r.std()) or r.std() <= 0:
            sigma, ac = 0.0, np.nan
        else:
            sigma, ac = float(r.std()), float(r.autocorr(1))
        ts = pd.Timestamp(bucket)
        rows.append({
            "bucket": str(bucket),
            "dow": int(ts.dayofweek),
            "bars": int(len(c)),
            "sigma_pct": 100 * sigma,
            "ac1": ac,
            "zero_ret_frac": float((r == 0).mean()) if len(r) else 1.0,
        })
    return pd.DataFrame(rows)


def derive_cut(sigma_pct: np.ndarray) -> tuple[float, float]:
    """Find the natural separation in the per-day volatility distribution.

    Works on log10(sigma): sorts the days, takes the largest consecutive gap in the
    middle 80% of the ordering (the tails are single outliers and would dominate),
    and puts the cut at its midpoint. Returns (cut, gap_width_in_decades); a small
    gap means the distribution is unimodal and no cut is justified.
    """
    s = np.sort(sigma_pct[sigma_pct > 0])
    if len(s) < 10:
        return 0.0, 0.0
    ls = np.log10(s)
    lo, hi = int(0.10 * len(ls)), int(0.90 * len(ls))
    seg = ls[lo:hi]
    if len(seg) < 3:
        return 0.0, 0.0
    diffs = np.diff(seg)
    i = int(np.argmax(diffs))
    return float(10 ** ((seg[i] + seg[i + 1]) / 2)), float(diffs[i])


def audit(asset: str, path: Path) -> dict[str, Any] | None:
    if not path.exists():
        LOG.warning("%s: source missing (%s)", asset, path)
        return None
    df = pd.read_csv(path, usecols=lambda c: c in ("timestamp", "close"))
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    df = df.dropna(subset=["timestamp"])
    if df.empty:
        LOG.warning("%s: no usable timestamps", asset)
        return None

    st = per_bucket_stats(df)
    if st.empty:
        LOG.warning("%s: no hour had >=%d bars", asset, MIN_BARS_PER_BUCKET)
        return None

    cut, gap = derive_cut(st["sigma_pct"].to_numpy())
    # A separation under a third of a decade is not a separation, it is a slope.
    separated = gap >= 0.33 and cut > 0
    st["filler"] = (st["sigma_pct"] < cut) if separated else False

    total_bars = int(st["bars"].sum())
    fill_bars = int(st.loc[st["filler"], "bars"].sum())
    by_dow = (st[st["filler"]].groupby("dow")["bars"].sum().to_dict() if separated else {})

    res = {
        "asset": asset,
        "source": str(path.relative_to(ROOT)),
        "buckets": int(len(st)),
        "bars": total_bars,
        "window": [st["bucket"].iloc[0], st["bucket"].iloc[-1]],
        "separation_decades": round(gap, 4),
        "cut_sigma_pct": round(cut, 8),
        "separated": bool(separated),
        "filler_bars": fill_bars,
        "filler_frac": round(fill_bars / total_bars, 4) if total_bars else 0.0,
        "filler_bars_by_dow": {str(k): int(v) for k, v in by_dow.items()},
        "median_sigma_real_pct": round(float(st.loc[~st["filler"], "sigma_pct"].median()), 6),
        "median_ac1_real": round(float(st.loc[~st["filler"], "ac1"].median()), 4),
    }
    if separated:
        f = st[st["filler"]]
        res["median_sigma_filler_pct"] = round(float(f["sigma_pct"].median()), 6)
        res["median_ac1_filler"] = round(float(f["ac1"].median()), 4)
        res["sigma_ratio_real_over_filler"] = round(
            res["median_sigma_real_pct"] / max(res["median_sigma_filler_pct"], 1e-12), 1)
    return res


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    assets = sys.argv[1:] or list(SOURCES)
    out = []
    for a in assets:
        r = audit(a, SOURCES[a])
        if r:
            out.append(r)

    if not out:
        LOG.error("nothing audited")
        return 1

    dows = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    for r in out:
        print(f"\n=== {r['asset'].upper()} — {r['source']} ===")
        print(f"  {r['bars']} bars over {r['buckets']} daily buckets   {r['window'][0]} -> {r['window'][1]}")
        print(f"  natural separation in per-day volatility: {r['separation_decades']:.2f} decades "
              f"-> {'FILLER DETECTED' if r['separated'] else 'none (unimodal, no cut applied)'}")
        if r["separated"]:
            print(f"  cut at sigma < {r['cut_sigma_pct']:.6f}%")
            print(f"  filler: {r['filler_bars']} bars ({r['filler_frac']:.2%})")
            print(f"  real   sigma={r['median_sigma_real_pct']:.5f}%  ac(1)={r['median_ac1_real']:+.4f}")
            print(f"  filler sigma={r['median_sigma_filler_pct']:.5f}%  ac(1)={r['median_ac1_filler']:+.4f}"
                  f"   ({r['sigma_ratio_real_over_filler']}x quieter)")
            print("  filler bars by weekday: " + ", ".join(
                f"{dows[int(k)]}={v}" for k, v in sorted(r["filler_bars_by_dow"].items(), key=lambda x: int(x[0]))))
        else:
            print(f"  real   sigma={r['median_sigma_real_pct']:.5f}%  ac(1)={r['median_ac1_real']:+.4f}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2))
    LOG.info("written %s", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
