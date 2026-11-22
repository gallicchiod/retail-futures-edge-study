#!/usr/bin/env python
"""Il dimensionamento regge quando le feature sono quelle DAVVERO note? (2026-08-02)

Il dataset del net-GBM joina i trade alla barra d'INGRESSO
(`build_sizing_dataset.build_run_rows`), ma l'ordine si piazza all'**apertura**
di quella barra: close, high, low, rsi… della barra d'ingresso si conoscono solo
alla sua chiusura. `scripts/sizing_peek_test.py` lo ha dichiarato su gold
(A entry→entry +13,188 · C lag1→lag1 +9,739) e ha lasciato scritto cosa manca:
«ricostruire il dataset joinando a entry_bar − 1, rifittare, rimisurare con lo
stimatore pubblicato + bootstrap CI90». Su gold_mgc non era mai stato fatto, e
il dimensionamento è ADOTTATO lì.

Questo script misura i due bracci con la STESSA procedura (cancello §5.1):

  A  fit entry_bar   → pred entry_bar     il braccio adottato (peek di 1 barra)
  C  fit entry_bar−1 → pred entry_bar−1   causale: tutto noto al fill

e per ciascuno riporta il cancello completo di `validate_gbm_uses.validate_sizing`
(Δ, CI90 bootstrap, null di permutazione, LOMO, separazione, mese peggiore) con
ENTRAMBI gli stimatori — grezzo (`pnl·m`, quello del verdetto adottato) e a
capitale costante (`pnl·m/m̄`, quello di `build_sizing_dataset.validate`).

Uso:
    venv/bin/python scripts/sizing_causal_gate.py --asset gold_mgc
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

MIN_POOL, WARMUP, QUANT, SCHEME = 300, 25, 0.5, "med"
N_BOOT, N_NULL = 2000, 200


def build_dataset(asset: str, lag: int) -> pd.DataFrame:
    """Dataset del net-GBM con join a `entry_bar - lag`. lag=0 = quello adottato."""
    from algorithm.sizing.gbm_net_sizing import NATIVE_FEATURES
    from sweep_atr_params_mgc import runs_root, month_window, load_oos_frame

    root = runs_root(asset)
    parts = []
    for run in sorted(root.glob("train_*")):
        tp = run / "oos" / "trades.json"
        if not tp.exists():
            continue
        d = json.loads(tp.read_text())
        trades = d.get("trades", d) if isinstance(d, dict) else d
        if not trades:
            continue
        start, end = month_window(run.name)
        df, _src = load_oos_frame(run)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True).dt.tz_localize(None)
        df = df.sort_values("timestamp").reset_index(drop=True)
        df = df[(df["timestamp"] >= pd.Timestamp(start))
                & (df["timestamp"] < pd.Timestamp(end))].reset_index(drop=True)
        pos = {ts: i for i, ts in enumerate(df["timestamp"])}

        idx, pnl, ets = [], [], []
        for t in trades:
            et = pd.Timestamp(t["entry_time"])
            if et.tz is not None:
                et = et.tz_localize(None)
            i = pos.get(et)
            if i is None:
                raise ValueError(f"{run.name}: entry_time {et} senza barra nel frame")
            j = i - lag
            if j < 0:
                raise ValueError(f"{run.name}: entry_bar-{lag} fuori dal frame")
            idx.append(j)
            pnl.append(float(t.get("pnl_pct_net", t.get("pnl_pct", 0.0))))
            ets.append(et)
        rows = df.iloc[idx].reindex(columns=NATIVE_FEATURES).reset_index(drop=True)
        rows["pnl"] = pnl
        rows["entry_time"] = ets
        rows["mo"] = pd.to_datetime(ets).strftime("%Y-%m")
        parts.append(rows)
    if not parts:
        raise SystemExit(f"{asset}: nessun certificato")
    return pd.concat(parts, ignore_index=True)


def walk_forward(ds: pd.DataFrame) -> pd.DataFrame:
    """Moltiplicatori walk-forward, identici alla regola dell'annotatore."""
    from algorithm.sizing.gbm_net_sizing import (NATIVE_FEATURES, fit_net_gbm,
                                                 selfcal_multipliers)
    out = []
    for mo in sorted(ds.mo.unique()):
        cur = ds[ds.mo == mo].sort_values("entry_time").reset_index(drop=True)
        pool = ds[ds.mo < mo]
        if len(pool) < MIN_POOL:
            cur["mult"] = 1.0
            cur["sized_month"] = False
        else:
            model = fit_net_gbm(pool, NATIVE_FEATURES)
            preds = model.predict_net(cur)
            cur["mult"] = selfcal_multipliers(preds, SCHEME, WARMUP, QUANT)
            cur["sized_month"] = True
        out.append(cur[["mo", "pnl", "mult", "sized_month"]])
    return pd.concat(out, ignore_index=True)


def gate(df: pd.DataFrame, normalize: bool) -> dict:
    """Il cancello completo del dimensionamento su un braccio."""
    def month_sum(g):
        w = g["mult"].to_numpy(dtype=float)
        p = g["pnl"].to_numpy(dtype=float)
        return float((p * w / (w.mean() if normalize else 1.0)).sum())

    eq = df.groupby("mo").pnl.sum()
    sz = df.groupby("mo").apply(month_sum)
    delta = float(sz.sum() - eq.sum())
    dm = (sz - eq).to_numpy()
    rng = np.random.default_rng(42)
    boots = [float(rng.choice(dm, size=len(dm), replace=True).sum())
             for _ in range(N_BOOT)]
    lo, hi = float(np.quantile(boots, .05)), float(np.quantile(boots, .95))
    nulls = []
    for _ in range(N_NULL):
        tot = 0.0
        for _mo, g in df.groupby("mo"):
            gg = g.copy()
            gg["mult"] = rng.permutation(gg["mult"].to_numpy())
            tot += month_sum(gg)
        nulls.append(tot - float(eq.sum()))
    p95 = float(np.quantile(np.asarray(nulls), 0.95))
    lomo = {m: float(sz.drop(m).sum() - eq.drop(m).sum()) for m in eq.index}
    sep = df.groupby("mult").pnl.mean().to_dict()
    worst_delta = float(sz.min() - eq.min())
    ok = (delta > 0 and lo > 0 and worst_delta >= -0.5 and delta > p95
          and all(v > 0 for v in lomo.values()))
    return {"adopt": bool(ok), "equal": round(float(eq.sum()), 4),
            "sized": round(float(sz.sum()), 4), "delta": round(delta, 4),
            "ci90": [round(lo, 3), round(hi, 3)],
            "null_p95": round(p95, 3), "lomo_min": round(min(lomo.values()), 3),
            "worst_delta": round(worst_delta, 3),
            "separation": {str(round(k, 2)): round(v, 5) for k, v in sep.items()},
            "monotone": _monotone(sep),
            "by_month_sized": {m: round(float(v), 4) for m, v in sz.items()}}


def _monotone(sep: dict) -> bool:
    ks = sorted(sep)
    vs = [sep[k] for k in ks]
    return all(b >= a for a, b in zip(vs, vs[1:]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    args = ap.parse_args()
    if args.asset != "gold":
        from algorithm.assets.asset_config import load_asset_config
        from algorithm.storage.artifact_resolver import set_active_runs_root
        acfg = load_asset_config(args.asset)
        set_active_runs_root((acfg.get("paths") or {}).get("runs_root"))

    res = {}
    for arm, lag in (("A entry_bar (adottato, peek 1 barra)", 0),
                     ("C entry_bar-1 (causale)", 1)):
        ds = build_dataset(args.asset, lag)
        wf = walk_forward(ds)
        print(f"\n{'='*74}\nBRACCIO {arm}  —  {len(ds)} righe, "
              f"{ds.mo.nunique()} mesi")
        print(f"  conteggi mensili: {ds.groupby('mo').size().to_dict()}")
        for norm in (False, True):
            g = gate(wf, norm)
            tag = "capitale costante" if norm else "grezzo (pnl·m)"
            print(f"  [{tag:18}] {g['equal']:+8.4f} → {g['sized']:+8.4f} "
                  f"(Δ {g['delta']:+7.4f}) · CI90 [{g['ci90'][0]:+.2f} "
                  f"{g['ci90'][1]:+.2f}] · null p95 {g['null_p95']:+.3f} · "
                  f"LOMO {g['lomo_min']:+.3f} · worstΔ {g['worst_delta']:+.3f}")
            print(f"  {'':20} separazione {g['separation']} "
                  f"{'monotona' if g['monotone'] else 'NON MONOTONA'} → "
                  f"{'ADOTTABILE' if g['adopt'] else 'RESPINTO'}")
            res[f"{arm}|{'norm' if norm else 'raw'}"] = g

    out = ROOT / f"storage/research/gbm_elite/{args.asset}/sizing_causal_gate.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1))
    print(f"\nscritto: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
