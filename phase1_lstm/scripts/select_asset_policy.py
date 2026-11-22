#!/usr/bin/env python
"""Selezione GENERICA della policy oraria per asset: massimo rendimento E stabilita'.

Obiettivo: estrarre il meglio dal sistema su qualsiasi asset (gold, gold_mgc, sp500,
btc) senza tarare a mano e senza barare.

REGOLA CHE RENDE ONESTO IL NUMERO — walk-forward:
    per il mese M i parametri si derivano SOLO dai mesi < M.
Sceglierli su tutti i mesi e poi misurarli sugli stessi e' hindsight: e' l'errore che
in questo progetto ha gia' prodotto un "+88/12 mesi" rivelatosi falso. Qui il mese di
misura non partecipa mai alla propria selezione.

Criterio di selezione (applicato ai soli mesi passati):
  un'ora entra in `bad_hours_utc` se ha netto negativo E lo e' nella maggioranza dei
  mesi E ha campione sufficiente. Non "l'ora peggiore del mese scorso".

Il confronto finale e' su tre numeri, non su uno:
  * rendimento complessivo;
  * mesi positivi su totale (stabilita' di segno);
  * mese peggiore (rischio di coda).

Limite dichiarato: il filtro orario e' applicato ai trade gia' prodotti. E' esatto per
il gating (un trade in un'ora vietata non sarebbe nato) ma non ricrea le interazioni
di portafoglio. Le SOGLIE non sono selezionabili cosi': cambiano quali trade esistono
e richiedono di rigirare il simulatore.

Uso:
    venv/bin/python scripts/select_asset_policy.py --asset gold_mgc
    venv/bin/python scripts/select_asset_policy.py --asset gold --min-history 3
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def runs_root(asset: str) -> Path:
    return ROOT / "storage/runs" if asset == "gold" else ROOT / f"storage/runs_{asset}"


def load_trades(asset: str) -> pd.DataFrame:
    rows = []
    root = runs_root(asset)
    for run in sorted(root.glob("train_*")):
        f = run / "oos" / "trades.json"
        if not f.exists():
            continue
        try:
            d = json.loads(f.read_text())
        except Exception:
            continue
        for x in (d if isinstance(d, list) else d.get("trades", [])):
            if not isinstance(x, dict):
                continue
            ts = x.get("entry_time") or x.get("open_time") or x.get("timestamp")
            pnl = x.get("pnl_pct", x.get("profit_percentage", x.get("pnl")))
            if ts is None or pnl is None:
                continue
            rows.append({"run": run.name, "ts": ts, "pnl": pnl})
    if not rows:
        raise RuntimeError(f"nessun trade OOS per '{asset}' in {root}")
    df = pd.DataFrame(rows)
    df["ts"] = pd.to_datetime(df["ts"], utc=True, errors="coerce")
    df["pnl"] = pd.to_numeric(df["pnl"], errors="coerce")
    df = df.dropna(subset=["ts", "pnl"])
    df["hour"] = df["ts"].dt.hour
    return df


def pick_bad_hours(hist: pd.DataFrame, min_trades: int, min_neg_share: float) -> list[int]:
    """Ore da vietare, decise SOLO sullo storico passato."""
    bad = []
    for h, sub in hist.groupby("hour"):
        if len(sub) < min_trades:
            continue
        per_month = sub.groupby("run")["pnl"].sum()
        if float(sub["pnl"].sum()) < 0 and (per_month < 0).mean() >= min_neg_share:
            bad.append(int(h))
    return sorted(bad)


def stats(series: list[float]) -> tuple[float, int, float]:
    if not series:
        return 0.0, 0, 0.0
    return float(np.sum(series)), int(sum(1 for v in series if v > 0)), float(np.min(series))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--min-history", type=int, default=3,
                    help="mesi minimi di storico prima di iniziare a selezionare")
    ap.add_argument("--min-trades", type=int, default=30)
    ap.add_argument("--min-neg-share", type=float, default=0.60)
    args = ap.parse_args()

    df = load_trades(args.asset)
    months = sorted(df["run"].unique())
    print(f"asset {args.asset} — {len(months)} mesi OOS, {len(df):,} trade\n")
    if len(months) <= args.min_history:
        print(f"servono piu' di {args.min_history} mesi per una selezione walk-forward")
        return 1

    print(f"{'mese':16}{'base':>10}{'selez.':>10}{'delta':>10}   ore vietate (dai mesi precedenti)")
    print("-" * 86)
    base_series, sel_series = [], []
    for i, m in enumerate(months):
        cur = df[df["run"] == m]
        base = float(cur["pnl"].sum())
        if i < args.min_history:
            sel = base
            note = "(storico insufficiente: nessun filtro)"
            bad = []
        else:
            hist = df[df["run"].isin(months[:i])]
            bad = pick_bad_hours(hist, args.min_trades, args.min_neg_share)
            sel = float(cur[~cur["hour"].isin(bad)]["pnl"].sum())
            note = str(bad) if bad else "[] (nessuna ora stabilmente negativa)"
        base_series.append(base)
        sel_series.append(sel)
        print(f"{m[:14]:16}{base:>+10.3f}{sel:>+10.3f}{sel - base:>+10.3f}   {note}")

    print("-" * 86)
    tb, pb, wb = stats(base_series)
    ts_, ps, ws = stats(sel_series)
    n = len(base_series)
    print(f"{'TOTALE':16}{tb:>+10.3f}{ts_:>+10.3f}{ts_ - tb:>+10.3f}")
    print(f"{'mesi positivi':16}{pb:>9}/{n}{ps:>9}/{n}")
    print(f"{'mese peggiore':16}{wb:>+10.3f}{ws:>+10.3f}{ws - wb:>+10.3f}")
    print()
    verdict = ("la selezione MIGLIORA rendimento e stabilita'"
               if (ts_ > tb and ps >= pb and ws >= wb) else
               "la selezione migliora il rendimento ma non la stabilita'"
               if ts_ > tb else
               "la selezione NON migliora: tenere la policy invariata")
    print(f"verdetto: {verdict}")
    print("\nNota: walk-forward — ogni mese e' misurato con ore scelte solo sui mesi")
    print("precedenti. Nessun mese partecipa alla propria selezione.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
