#!/usr/bin/env python
"""M1-redo — il DIR/VOL di M1, ricalcolato sul FUTURE e senza barre fabbricate.

M1 aveva spiegato l'intera campagna multi-asset con questa misura:

    DIR/VOL = |Spearman| medio delle feature DIREZIONALI  /  quello delle feature di VOLATILITÀ

    gold 2,56   sp500 0,18   btc 1,77

e ne aveva concluso che il sistema "combacia" con l'oro e non con SP500. Due problemi,
entrambi scoperti dopo:

1. **Strumento sbagliato.** Il numero è calcolato su XAU/USD spot TwelveData, che ha
   ac(1) = +0,21 per giorno feriale. Il sistema esegue su MGC, dove la stessa misura dà
   -0,03. Un'autocorrelazione di quel livello a 1 minuto è la firma di un feed OTC
   aggregato con quote ferme, non di un mercato: gonfia ogni misura di predicibilità.

2. **Barre fabbricate.** Il frame spot contiene 24.421 barre di sabato (14,1%) con
   ac(1) = -0,95 — le stesse barre sintetiche che hanno già causato la ritrattazione di
   M1-bis (docs/M1BIS_CORRECTION_20260726.md). Qui vengono escluse.

Questo script rifà la misura con la definizione ORIGINALE di M1 su quattro sorgenti,
scartando i weekend fabbricati, così che il confronto gold-vs-resto sia onesto.
Se il divario 2,56 vs 0,18 non si riproduce sul future, la spiegazione strutturale
di M1 non regge e va ritirata — la campagna multi-asset resta valida nei suoi
*verdetti misurati* (SP500 e BTC sono stati provati e non hanno reso), ma perde la
*spiegazione* del perché.

Uso::

    venv/bin/python scripts/m1_dirvol_redo.py
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "storage/data/gold_ibkr/m1_dirvol_redo.json"

SOURCES = {
    "gold_spot_TD": ROOT / "storage/runs/train_20260601_000000/1_raw.csv",
    "gold_mgc_IBKR": ROOT / "storage/data/gold_ibkr/mgc_1min_stitched.csv",
    "sp500": ROOT / "storage/data/sp500/sp500_1min.csv",
    "btc": ROOT / "storage/data/btc/btc_1min.csv",
}

# I due gruppi ESATTAMENTE come li definisce M1 (docs/ROADMAP_IBKR_DATASCHEMA.md).
VOL_PREFIXES = ("atr_pct", "bb_width", "volatility", "daily_range", "range_ratio",
                "atr_pctile", "volatility_shift")
DIR_PREFIXES = ("bb_percent", "stoch", "williams", "rsi", "cci", "roc", "momentum_atr",
                "macd", "ma_", "di_", "plus_di", "minus_di", "returns")

HORIZONS = (10, 60, 240)
MAX_ROWS = 150_000


def whitelist() -> list[str]:
    w = json.loads((ROOT / "config/lstm_feature_whitelist.json").read_text())
    return w if isinstance(w, list) else w.get("features", w.get("whitelist", []))


def group_of(name: str) -> str | None:
    n = name.lower()
    if any(n.startswith(p) for p in VOL_PREFIXES):
        return "vol"
    if any(n.startswith(p) for p in DIR_PREFIXES):
        return "dir"
    return None


def drop_fabricated(df: pd.DataFrame, asset: str) -> tuple[pd.DataFrame, int]:
    """Via i sabati interi e le domeniche fuori dalla riapertura reale (22:00 UTC).

    BTC è 24/7 e non ha weekend fabbricati: nessun taglio. Per gli asset di sessione
    il sabato non esiste, quindi ogni barra di sabato è per definizione inventata.
    """
    if asset == "btc":
        return df, 0
    ts = df["timestamp"]
    fabricated = (ts.dt.dayofweek == 5) | ((ts.dt.dayofweek == 6) & (ts.dt.hour < 22))
    return df[~fabricated].reset_index(drop=True), int(fabricated.sum())


def main() -> int:
    spec = importlib.util.spec_from_file_location(
        "fe", ROOT / "algorithm/features/feature_engineering.py")
    fe_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fe_mod)

    feats = whitelist()
    report: dict[str, dict] = {}

    for asset, path in SOURCES.items():
        if not path.exists():
            print(f"{asset:16} dati assenti"); continue
        df = pd.read_csv(path, usecols=lambda c: c in
                         ("timestamp", "open", "high", "low", "close", "volume"))
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
        df = df.dropna(subset=["timestamp", "close"]).sort_values("timestamp")
        df, cut = drop_fabricated(df, asset)
        df = df.tail(MAX_ROWS).reset_index(drop=True)

        f = fe_mod.FeatureEngineer().calculate_all_features(df)
        c = f["close"].astype(float)
        ts = pd.to_datetime(f["timestamp"], utc=True, errors="coerce")
        gap = (ts.diff().dt.total_seconds() > 3600).fillna(False)

        rng = np.random.default_rng(11)
        fwd_ref = (c.shift(-60) - c) / c
        m = fwd_ref.notna() & (~gap)
        floor = abs(spearmanr(pd.Series(rng.normal(size=len(c)))[m], fwd_ref[m]).statistic)

        per_feat: dict[str, float] = {}
        for name in feats:
            if name not in f.columns:
                continue
            v = pd.to_numeric(f[name], errors="coerce")
            best = 0.0
            for h in HORIZONS:
                fwd = (c.shift(-h) - c) / c
                mask = v.notna() & fwd.notna() & (~gap)
                if mask.sum() < 5000 or v[mask].std() == 0:
                    continue
                r = spearmanr(v[mask], fwd[mask]).statistic
                if np.isfinite(r):
                    best = max(best, abs(r))
            per_feat[name] = best

        vol = [v for n, v in per_feat.items() if group_of(n) == "vol"]
        dr = [v for n, v in per_feat.items() if group_of(n) == "dir"]
        vm, dm = (float(np.mean(vol)) if vol else np.nan), (float(np.mean(dr)) if dr else np.nan)
        report[asset] = {
            "bars": int(len(f)), "fabricated_dropped": cut, "noise_floor": round(floor, 5),
            "n_vol": len(vol), "n_dir": len(dr),
            "vol_mean": round(vm, 4), "dir_mean": round(dm, 4),
            "dir_over_vol": round(dm / vm, 3) if vm else None,
        }
        print(f"{asset:16} {len(f):>7} barre (scartate {cut:>6} fabbricate)  "
              f"vol={vm:.4f} dir={dm:.4f} DIR/VOL={dm / vm:.2f}", flush=True)

    if not report:
        return 1
    names = list(report)
    print(f"\n{'='*78}\nM1 DIR/VOL — RICALCOLO (definizione originale, senza barre fabbricate)\n{'='*78}")
    print(f"{'':<16}{'volatilità':>13}{'direzione':>12}{'DIR/VOL':>10}{'M1 diceva':>12}")
    print("-" * 78)
    claimed = {"gold_spot_TD": "2,56", "gold_mgc_IBKR": "2,56 (gold)", "sp500": "0,18", "btc": "1,77"}
    for n in names:
        r = report[n]
        print(f"{n:<16}{r['vol_mean']:>13.4f}{r['dir_mean']:>12.4f}"
              f"{r['dir_over_vol']:>10.2f}{claimed.get(n, '-'):>12}")
    print("-" * 78)

    mgc, sp = report.get("gold_mgc_IBKR"), report.get("sp500")
    if mgc and sp:
        print("\nVERDETTO")
        gap_now = mgc["dir_over_vol"] / sp["dir_over_vol"] if sp["dir_over_vol"] else np.nan
        print(f"  M1 sosteneva un divario gold/sp500 di 2,56/0,18 = 14,2x")
        print(f"  ricalcolato sul future, senza barre fabbricate: "
              f"{mgc['dir_over_vol']:.2f}/{sp['dir_over_vol']:.2f} = {gap_now:.1f}x")
        if gap_now < 3:
            print("\n  -> Il divario NON si riproduce. La spiegazione strutturale di M1")
            print("     ('il sistema combacia con l'oro, SP500 offre volatilità non direzione')")
            print("     va RITIRATA. I verdetti misurati su SP500 e BTC restano validi: sono")
            print("     stati provati con la pipeline pulita e non hanno reso. Ciò che cade è")
            print("     il PERCHÉ, non il COSA — e quindi anche la regola di selezione degli")
            print("     asset futuri basata su DIR/VOL > 1,5.")
        else:
            print(f"\n  -> Il divario regge ({gap_now:.1f}x): M1 confermato anche sul future.")
    OUT.write_text(json.dumps(report, indent=2))
    print(f"\nscritto {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
