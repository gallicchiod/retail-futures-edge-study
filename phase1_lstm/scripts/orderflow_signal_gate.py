#!/usr/bin/env python3
"""M4-bis Passo 2 — le feature di flusso ordini superano la soglia di rumore?

Applica lo STESSO metro di `feature_signal_per_asset.py` (|Spearman| massimo fra la
feature e il ritorno forward su 10/60/240 barre, contro una soglia di rumore ottenuta
per permutazione) alle colonne che solo IBKR rende disponibili: `bar_count` e `wap`.
Lo script originale legge solo OHLCV e quindi non puo' vederle.

Regola del mandato: una feature entra nella whitelist SOLO se supera 3x la soglia di
rumore su dati OOS. Mai «sembra sensata».

Uso: venv/bin/python scripts/orderflow_signal_gate.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "storage/data/gold_ibkr/mgc_1min_stitched.csv"
HORIZONS = (10, 60, 240)
MAX_ROWS = 120_000
WINDOW = 240          # 4 ore di riferimento mobile, solo passato


def build(df: pd.DataFrame) -> pd.DataFrame:
    """Costruisce le feature di flusso ordini, causali e scale-free."""
    out = df.copy()
    bc = pd.to_numeric(out["bar_count"], errors="coerce")
    vol = pd.to_numeric(out["volume"], errors="coerce")
    wap = pd.to_numeric(out["wap"], errors="coerce")
    close = pd.to_numeric(out["close"], errors="coerce")

    bc_ref = bc.rolling(WINDOW, min_periods=30).median().shift(1)
    out["bar_count_rel_log"] = np.log1p(bc / bc_ref.replace(0, np.nan))

    ats = vol / bc.replace(0, np.nan)
    ats_ref = ats.rolling(WINDOW, min_periods=30).median().shift(1)
    out["avg_trade_size_rel_log"] = np.log1p(ats / ats_ref.replace(0, np.nan))

    out["close_wap_dist_pct"] = (close - wap) / close.replace(0, np.nan) * 100.0

    # Riferimento di controllo: il volume relativo, gia' nella whitelist e gia'
    # misurato a 0,0220 dallo script originale. Se qui non ritorna lo stesso ordine
    # di grandezza, e' il metodo a essere sbagliato, non la feature nuova.
    vol_ref = vol.rolling(WINDOW, min_periods=30).median().shift(1)
    out["volume_rel_log_check"] = np.log1p(vol / vol_ref.replace(0, np.nan))
    return out


def main() -> int:
    if not SOURCE.exists():
        print(f"dati assenti: {SOURCE}")
        return 1

    need = ("timestamp", "open", "high", "low", "close", "volume", "bar_count", "wap")
    df = pd.read_csv(SOURCE, usecols=lambda c: c in need, low_memory=False)
    missing = [c for c in ("bar_count", "wap") if c not in df.columns]
    if missing:
        print(f"colonne IBKR assenti nella sorgente: {missing}")
        return 1

    df = df.tail(MAX_ROWS).reset_index(drop=True)
    f = build(df)
    c = f["close"].astype(float)
    ts = pd.to_datetime(f["timestamp"], utc=True, errors="coerce")
    gap = (ts.diff().dt.total_seconds() > 3600).fillna(False)

    rng = np.random.default_rng(11)
    fwd_ref = (c.shift(-60) - c) / c
    base = pd.Series(rng.normal(size=len(c)))
    m = fwd_ref.notna() & (~gap)
    floor = abs(spearmanr(base[m], fwd_ref[m]).statistic)
    gate = 3 * floor

    candidates = ["bar_count_rel_log", "avg_trade_size_rel_log", "close_wap_dist_pct",
                  "volume_rel_log_check"]

    print(f"sorgente : {SOURCE.name}  ({len(f):,} barre)")
    print(f"rumore   : |rho| ~ {floor:.4f}   gate = 3x = {gate:.4f}")
    print()
    print(f"{'feature':28}{'|rho| max':>11}{'h':>6}   esito")
    print("-" * 62)

    results = {}
    for name in candidates:
        v = pd.to_numeric(f[name], errors="coerce")
        best, best_h = 0.0, None
        for h in HORIZONS:
            fwd = (c.shift(-h) - c) / c
            mask = v.notna() & fwd.notna() & (~gap)
            if mask.sum() < 5000 or v[mask].std() == 0:
                continue
            r = spearmanr(v[mask], fwd[mask]).statistic
            if np.isfinite(r) and abs(r) > best:
                best, best_h = abs(r), h
        passed = best > gate
        results[name] = (best, best_h, passed)
        tag = "PASSA" if passed else "sotto soglia"
        star = " *" if passed else "  "
        print(f"{name:28}{best:>10.4f}{star}{str(best_h):>5}   {tag}")

    print("-" * 62)
    ok = [n for n, (_, _, p) in results.items() if p and n != "volume_rel_log_check"]
    print(f"\ncandidate promosse: {len(ok)}/3  ->  {ok if ok else 'NESSUNA'}")
    chk = results["volume_rel_log_check"][0]
    print(f"controllo volume_rel_log ricostruito: {chk:.4f} "
          f"(lo script originale misura 0,0220 sulla sua versione)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
