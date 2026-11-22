#!/usr/bin/env python3
"""Which of the 34 inputs actually carry information, per asset?

Context (2026-07-26): the 34-feature whitelist was selected on GOLD. Gold's feed has no
volume (volume_rel_log is dead-zero there), so any volume-derived signal was invisible
during that selection — while SP500 has real volume. Before adding or removing anything,
measure what each existing feature is worth on each asset.

Metric: |Spearman| between the feature value and the FORWARD return over several
horizons, computed out-of-sample-ish on the raw master bars (no model involved).
Spearman (rank) rather than Pearson because the relationships need not be linear and
outliers at 1-min are brutal. A permutation baseline gives the noise floor: with ~100k
samples even |rho|=0.01 is "significant" by p-value, so the honest reference is how
large |rho| gets when the feature is shuffled.

Usage: venv/bin/python scripts/feature_signal_per_asset.py [gold] [sp500] [btc]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SOURCES = {
    # "gold" = XAU/USD spot OTC (TwelveData), lo strumento su cui il modello IMPARA.
    # "gold_mgc" = MGC future COMEX (IBKR), lo strumento che il sistema ESEGUE.
    # Vanno misurati entrambi: hanno microstruttura diversa (ac(1) +0,21 vs -0,03,
    # docs/M2_SPOT_VS_FUTURE_MICROSTRUCTURE_20260726.md) e il confronto con SP500,
    # che gira su book centralizzato, è onesto solo contro il future.
    "gold": ROOT / "storage/runs/train_20260601_000000/1_raw.csv",
    "gold_mgc": ROOT / "storage/data/gold_ibkr/mgc_1min_stitched.csv",
    "sp500": ROOT / "storage/data/sp500/sp500_1min.csv",
    "btc": ROOT / "storage/data/btc/btc_1min.csv",
}
HORIZONS = (10, 60, 240)
MAX_ROWS = 120_000


def whitelist() -> list[str]:
    w = json.loads((ROOT / "config/lstm_feature_whitelist.json").read_text())
    return w if isinstance(w, list) else w.get("features", w.get("whitelist", []))


def main() -> int:
    import importlib.util
    spec = importlib.util.spec_from_file_location("fe", ROOT / "algorithm/features/feature_engineering.py")
    fe_mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(fe_mod)

    feats = whitelist()
    assets = sys.argv[1:] or ["gold", "sp500", "btc"]
    table: dict[str, dict[str, float]] = {}
    floors: dict[str, float] = {}

    for asset in assets:
        p = SOURCES.get(asset)
        if p is None or not p.exists():
            print(f"{asset}: dati assenti"); continue
        df = pd.read_csv(p, usecols=lambda c: c in ("timestamp", "open", "high", "low", "close", "volume"))
        df = df.tail(MAX_ROWS).reset_index(drop=True)
        f = fe_mod.FeatureEngineer().calculate_all_features(df)
        c = f["close"].astype(float)
        ts = pd.to_datetime(f["timestamp"], utc=True, errors="coerce")
        gap = (ts.diff().dt.total_seconds() > 3600).fillna(False)

        # noise floor: |rho| obtained by a shuffled feature (same n)
        rng = np.random.default_rng(11)
        fwd_ref = (c.shift(-60) - c) / c
        base = pd.Series(rng.normal(size=len(c)))
        m = fwd_ref.notna() & (~gap)
        floors[asset] = abs(spearmanr(base[m], fwd_ref[m]).statistic)

        col: dict[str, float] = {}
        for name in feats:
            if name not in f.columns:
                col[name] = np.nan; continue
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
            col[name] = best
        table[asset] = col
        print(f"[{asset}] calcolato su {len(f)} barre (soglia rumore |rho|~{floors[asset]:.4f})", flush=True)

    if not table:
        return 1
    assets_done = list(table)
    print(f"\n{'='*82}")
    print("INFORMAZIONE PER FEATURE E PER ASSET — |Spearman| max su orizzonti 10/60/240 barre")
    print(f"{'='*82}")
    print(f"{'feature':24}" + "".join(f"{a.upper():>12}" for a in assets_done))
    print("-" * 82)
    rows = sorted(feats, key=lambda n: -max(table[a].get(n, 0) or 0 for a in assets_done))
    for name in rows:
        line = f"{name:24}"
        for a in assets_done:
            v = table[a].get(name, np.nan)
            mark = "" if not np.isfinite(v) else (" *" if v > 3 * floors[a] else "  ")
            line += f"{(f'{v:.4f}' if np.isfinite(v) else 'n/d'):>10}{mark}"
        print(line)
    print("-" * 82)
    for a in assets_done:
        strong = [n for n in feats if np.isfinite(table[a].get(n, np.nan)) and table[a][n] > 3 * floors[a]]
        print(f"  {a:6}: {len(strong)}/{len(feats)} feature sopra 3x la soglia di rumore")
    print("  (* = oltre 3x il rumore. Il rumore e' |rho| di una feature casuale sugli stessi dati.)")
    print(f"{'='*82}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
