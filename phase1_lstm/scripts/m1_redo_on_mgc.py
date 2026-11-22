#!/usr/bin/env python
"""M1-redo — le misure strutturali rifatte sul FUTURE, non sullo spot.

Perché esiste questo script. M1 aveva spiegato "perché l'oro funziona e SP500 no"
con un rapporto direzione/volatilità (DIR/VOL 2,56 contro 0,18). Quel numero è però
stato calcolato su **XAU/USD spot TwelveData**, che ha ac(1) = +0,21: un'autocorrelazione
enorme per una serie 1-min, tipica di un feed OTC aggregato con quote ferme, non di un
mercato. Il sistema **esegue** su MGC, dove la stessa misura dà ac(1) ~ -0,01.

Se la predicibilità misurata su spot è in buona parte proprietà del feed, allora M1
spiegava una cosa che il conto in banca non vede. Va rifatto sul future — ed è quello
che fa questo script, sulla serie cucita 28 mesi.

Tre misure, tutte calcolate **per giorno** e poi aggregate: concatenare i giorni
introdurrebbe salti overnight che falsificano ogni statistica di serie (è lo stesso
errore che ha invalidato i primi risultati SP500).

1. ac(1)          — autocorrelazione dei rendimenti 1-min
2. variance ratio — VR(k) < 1 = mean reversion, > 1 = trend, = 1 = random walk
3. TREND/RUMORE   — |somma dei rendimenti| / somma dei |rendimenti| su finestre,
                    cioè quanta parte del movimento è direzione netta e non rumore.
                    ATTENZIONE: NON è il "DIR/VOL" di M1. M1 misura l'informazione
                    portata dalle FEATURE direzionali contro quelle di volatilità
                    (|Spearman| medio per gruppo); questa misura riguarda il PERCORSO
                    di prezzo. Nomi simili, quantità diverse: non sono confrontabili.
                    Il DIR/VOL di M1 è rifatto su MGC da scripts/m1_dirvol_redo.py.

Uso::

    venv/bin/python scripts/m1_redo_on_mgc.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "storage/data/gold_ibkr/m1_redo_report.json"

SOURCES = {
    "gold_spot_TD": ROOT / "storage/runs/train_20260601_000000/1_raw.csv",
    "gold_mgc_IBKR": ROOT / "storage/data/gold_ibkr/mgc_1min_stitched.csv",
    "sp500": ROOT / "storage/data/sp500/sp500_1min.csv",
    "btc": ROOT / "storage/data/btc/btc_1min.csv",
}
VR_LAGS = (5, 15, 60)
TRENDNOISE_WINDOWS = (30, 120)


def load(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    df = pd.read_csv(path, usecols=lambda c: c in ("timestamp", "close"))
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    df = df.dropna(subset=["timestamp", "close"]).sort_values("timestamp")
    df["day"] = df["timestamp"].dt.date
    return df.reset_index(drop=True)


def per_day_ac1(df: pd.DataFrame) -> tuple[float, float, int]:
    """ac(1) mediana sui giorni. Mai sulla serie concatenata."""
    vals = []
    for _, g in df.groupby("day"):
        if len(g) < 120:
            continue
        r = g["close"].pct_change().dropna()
        if len(r) < 100 or r.std() == 0:
            continue
        a = r.autocorr(1)
        if np.isfinite(a):
            vals.append(a)
    if not vals:
        return float("nan"), float("nan"), 0
    return float(np.median(vals)), float(np.std(vals)), len(vals)


def per_day_vr(df: pd.DataFrame, k: int) -> float:
    """Variance ratio VR(k) mediano sui giorni.

    VR = Var(r_k) / (k * Var(r_1)). Random walk -> 1.
    """
    vals = []
    for _, g in df.groupby("day"):
        if len(g) < 20 * k:
            continue
        c = g["close"].astype(float)
        r1 = c.pct_change().dropna()
        rk = (c.shift(-k) - c).div(c).dropna()
        if len(r1) < 100 or r1.var() == 0 or len(rk) < 50:
            continue
        vr = rk.var() / (k * r1.var())
        if np.isfinite(vr):
            vals.append(vr)
    return float(np.median(vals)) if vals else float("nan")


def per_day_trendnoise(df: pd.DataFrame, w: int) -> float:
    """|somma r| / somma |r| su finestre di w barre, mediana sui giorni.

    0 = puro rumore (i movimenti si annullano), 1 = moto tutto in una direzione.
    """
    vals = []
    for _, g in df.groupby("day"):
        if len(g) < 3 * w:
            continue
        r = g["close"].pct_change().dropna().to_numpy()
        n = (len(r) // w) * w
        if n < w:
            continue
        blocks = r[:n].reshape(-1, w)
        num = np.abs(blocks.sum(axis=1))
        den = np.abs(blocks).sum(axis=1)
        ok = den > 0
        if ok.sum():
            vals.append(float(np.median(num[ok] / den[ok])))
    return float(np.median(vals)) if vals else float("nan")


def main() -> int:
    report: dict[str, dict] = {}
    for name, path in SOURCES.items():
        df = load(path)
        if df is None:
            print(f"{name:16} dati assenti ({path})")
            continue
        ac, ac_sd, ndays = per_day_ac1(df)
        rec = {
            "bars": int(len(df)), "days": ndays,
            "window": [str(df["timestamp"].iloc[0]), str(df["timestamp"].iloc[-1])],
            "ac1_median": round(ac, 4), "ac1_std_across_days": round(ac_sd, 4),
            "vr": {str(k): round(per_day_vr(df, k), 4) for k in VR_LAGS},
            "trend_noise": {str(w): round(per_day_trendnoise(df, w), 4) for w in TRENDNOISE_WINDOWS},
        }
        report[name] = rec
        print(f"{name:16} {rec['bars']:>8} barre  {ndays:>4} giorni  ac(1)={ac:+.4f}", flush=True)

    if not report:
        return 1
    names = list(report)
    print(f"\n{'='*86}")
    print("M1-REDO — misure strutturali per giorno (mai su serie concatenata)")
    print(f"{'='*86}")
    print(f"{'misura':<22}" + "".join(f"{n:>16}" for n in names))
    print("-" * 86)
    print(f"{'ac(1)':<22}" + "".join(f"{report[n]['ac1_median']:>+16.4f}" for n in names))
    for k in VR_LAGS:
        print(f"{'VR(' + str(k) + ')':<22}" + "".join(f"{report[n]['vr'][str(k)]:>16.4f}" for n in names))
    for w in TRENDNOISE_WINDOWS:
        print(f"{'TREND/RUMORE ' + str(w):<22}" + "".join(f"{report[n]['trend_noise'][str(w)]:>16.4f}" for n in names))
    print("-" * 86)
    print("  VR<1 mean reversion, VR>1 trend, VR=1 random walk")
    print("  TREND/RUMORE: 0 = rumore puro, 1 = movimento tutto in una direzione")

    spot, mgc = report.get("gold_spot_TD"), report.get("gold_mgc_IBKR")
    if spot and mgc:
        print(f"\n{'='*86}\nCONFRONTO SPOT vs FUTURE — la domanda aperta di M2\n{'='*86}")
        print(f"  ac(1)      spot {spot['ac1_median']:+.4f}   future {mgc['ac1_median']:+.4f}")
        for w in TRENDNOISE_WINDOWS:
            s, m = spot["trend_noise"][str(w)], mgc["trend_noise"][str(w)]
            delta = 100 * (m / s - 1) if s else float("nan")
            print(f"  TREND/RUM {w:<4} spot {s:.4f}   future {m:.4f}   ({delta:+.1f}%)")
        if abs(mgc["ac1_median"]) < 0.05 <= abs(spot["ac1_median"]):
            print("\n  -> Lo spot ha una struttura che il future NON ha: l'ac(1) dello spot è")
            print("     proprietà del FEED, non del mercato. Ogni conclusione di M1 basata")
            print("     sulla predicibilità dello spot va considerata NON dimostrata finché")
            print("     non è riprodotta qui sopra, sulla colonna 'future'.")
    OUT.write_text(json.dumps(report, indent=2))
    print(f"\nscritto {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
