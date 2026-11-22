#!/usr/bin/env python
"""Perche' MGC fa piu' trade e rende meno del certificato spot?

Confronta i trade dei due sistemi sullo stesso mese, con la stessa policy, cercando
la causa nella distribuzione oraria e nella qualita' per trade invece che nel totale.

Ipotesi sotto esame:
  * ORARI — lo spot OTC quota 24/5, il future COMEX ha sessione diversa (pausa
    giornaliera, apertura domenicale). Se la policy filtra per ora ma il future ha
    barre in ore che lo spot non aveva, il numero di occasioni cambia da solo.
  * DENSITA' DI SEGNALE — a parita' di barre, il segnale scatta piu' spesso.
  * QUALITA' PER TRADE — se il pnl medio per trade crolla, non e' il conteggio il
    problema ma il fatto che i trade in piu' sono peggiori.

Uso: venv/bin/python scripts/diagnose_mgc_vs_cert.py --month 2025-10
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def load(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    d = json.loads(path.read_text())
    t = d if isinstance(d, list) else d.get("trades", [])
    if not t:
        return None
    df = pd.DataFrame(t)
    for c in ("entry_time", "open_time", "timestamp", "time"):
        if c in df.columns:
            df["ts"] = pd.to_datetime(df[c], utc=True, errors="coerce")
            break
    if "ts" not in df.columns:
        return None
    for c in ("pnl_pct", "profit_percentage", "pnl"):
        if c in df.columns:
            df["pnl"] = pd.to_numeric(df[c], errors="coerce")
            break
    if "pnl" not in df.columns:
        df["pnl"] = 0.0
    for c in ("side", "direction", "type"):
        if c in df.columns:
            df["dir"] = df[c].astype(str).str.upper()
            break
    if "dir" not in df.columns:
        df["dir"] = "?"
    return df.dropna(subset=["ts"])


def summarize(name: str, df: pd.DataFrame) -> None:
    n = len(df)
    wins = int((df["pnl"] > 0).sum())
    print(f"  {name:12} trade={n:<5} pnl={df['pnl'].sum():+8.3f}%  "
          f"medio={df['pnl'].mean():+.5f}%  WR={100*wins/n:.1f}%  "
          f"BUY={int((df['dir'].str.contains('BUY')).sum())} "
          f"SELL={int((df['dir'].str.contains('SELL')).sum())}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--month", default="2025-10")
    args = ap.parse_args()
    tid = f"train_{args.month.replace('-', '')}01_000000"

    cert = load(ROOT / "storage/runs" / tid / "oos" / "trades.json")
    mgc = load(ROOT / "storage/runs_gold_mgc" / tid / "oos" / "trades.json")
    if cert is None or mgc is None:
        print(f"dati mancanti (cert={cert is not None}, mgc={mgc is not None})")
        return 1

    print(f"=== {args.month} — stessa policy, sorgente diversa ===\n")
    summarize("certificato", cert)
    summarize("MGC", mgc)

    print("\n--- distribuzione oraria (ora UTC di ingresso) ---")
    print(f"  {'ora':>4}{'cert':>8}{'MGC':>8}{'  cert pnl':>12}{'  MGC pnl':>12}")
    hc = Counter(cert["ts"].dt.hour)
    hm = Counter(mgc["ts"].dt.hour)
    for h in range(24):
        c, m = hc.get(h, 0), hm.get(h, 0)
        if not c and not m:
            continue
        pc = cert.loc[cert["ts"].dt.hour == h, "pnl"].sum()
        pm = mgc.loc[mgc["ts"].dt.hour == h, "pnl"].sum()
        flag = "   <-- solo MGC" if (m and not c) else ("   <-- solo cert" if (c and not m) else "")
        print(f"  {h:>4}{c:>8}{m:>8}{pc:>12.3f}{pm:>12.3f}{flag}")

    print("\n--- ore liquide (13-21 UTC) contro il resto ---")
    for name, df in (("certificato", cert), ("MGC", mgc)):
        liq = df[df["ts"].dt.hour.between(13, 21)]
        oth = df[~df["ts"].dt.hour.between(13, 21)]
        print(f"  {name:12} liquide: {len(liq):>4} trade {liq['pnl'].sum():+8.3f}%   "
              f"resto: {len(oth):>4} trade {oth['pnl'].sum():+8.3f}%")

    print("\n--- barre disponibili nel mese (denominatore) ---")
    for name, sub in (("certificato", "storage/runs"), ("MGC", "storage/runs_gold_mgc")):
        f = ROOT / sub / tid / "oos" / "gold_data_oos_upto_now.csv"
        z = ROOT / sub / tid / "oos" / "gold_data_oos_upto_now.zip"
        n = None
        if f.exists():
            n = sum(1 for _ in f.open()) - 1
        elif z.exists():
            import zipfile
            with zipfile.ZipFile(z) as zf:
                with zf.open(zf.namelist()[0]) as fh:
                    n = sum(1 for _ in fh) - 1
        df = cert if name == "certificato" else mgc
        if n:
            print(f"  {name:12} barre={n:,}  trade/1000 barre = {1000*len(df)/n:.2f}")
        else:
            print(f"  {name:12} frame non disponibile")
    return 0


if __name__ == "__main__":
    sys.exit(main())
