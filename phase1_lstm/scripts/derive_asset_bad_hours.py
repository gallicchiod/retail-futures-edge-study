#!/usr/bin/env python
"""Deriva `bad_hours_utc` per un asset dai SUOI risultati OOS. Generico, non manuale.

Perche' esiste: la policy ABC prende il gating orario SOLO da `bad_hours_utc`
(SSOT nell'overlay `config/assets/<asset>.json`). Gold ha le sue
([4,8,9,10,11,18,19,20,21], scelte sullo spot OTC); gold_mgc, sp500 e btc non ne
hanno, quindi ereditano quelle di gold — ore selezionate su un ALTRO strumento.
Questo passo le ricalcola sull'asset, automaticamente.

Criterio: NON il massimo rendimento su un mese, che sarebbe sovradattamento.
Un'ora e' "cattiva" quando soddisfa TUTTE queste condizioni:

  * contributo netto negativo aggregato su tutti i mesi OOS disponibili;
  * negativa nella MAGGIORANZA dei mesi (default: >= 60%), non per colpa di un mese;
  * almeno `--min-trades` trade complessivi, altrimenti e' rumore campionario.

Il confronto e' DE-TRENDIZZATO: il contributo di ogni ora e' misurato contro il pnl
medio per trade del sistema, non contro lo zero. Senza questo, in un mese positivo
quasi ogni ora sembra buona e in uno negativo quasi ogni ora sembra cattiva.

Uso:
    venv/bin/python scripts/derive_asset_bad_hours.py --asset gold_mgc
    venv/bin/python scripts/derive_asset_bad_hours.py --asset gold_mgc --write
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
    if not root.is_dir():
        raise FileNotFoundError(f"radice run inesistente: {root}")
    for run in sorted(root.glob("train_*")):
        f = run / "oos" / "trades.json"
        if not f.exists():
            continue
        try:
            d = json.loads(f.read_text())
        except Exception:
            continue
        t = d if isinstance(d, list) else d.get("trades", [])
        for x in t:
            if not isinstance(x, dict):
                continue
            ts = x.get("entry_time") or x.get("open_time") or x.get("timestamp")
            # Ordine canonico del progetto (lo stesso di preflight_live.py):
            # pnl_pct_sized → pnl_pct_net → pnl_pct. Prima del 2026-08-13 qui
            # mancavano i primi due, che sono gli UNICI presenti nei certificati
            # della catena: ogni trade veniva scartato e lo script moriva con
            # «nessun trade OOS trovato». Le ore non erano ereditate per scelta,
            # ma perché lo strumento per rimisurarle non leggeva i dati.
            pnl = x.get("pnl_pct_sized")
            if pnl is None:
                pnl = x.get("pnl_pct_net")
            if pnl is None:
                pnl = x.get("pnl_pct", x.get("profit_percentage", x.get("pnl")))
            if ts is None or pnl is None:
                continue
            rows.append({"run": run.name, "ts": ts, "pnl": pnl})
    if not rows:
        raise RuntimeError(f"nessun trade OOS trovato per '{asset}' in {root}")
    df = pd.DataFrame(rows)
    df["ts"] = pd.to_datetime(df["ts"], utc=True, errors="coerce")
    df["pnl"] = pd.to_numeric(df["pnl"], errors="coerce")
    df = df.dropna(subset=["ts", "pnl"])
    df["hour"] = df["ts"].dt.hour
    return df


def _select_bad_hours(df: "pd.DataFrame", min_trades: int,
                      min_neg_share: float) -> list[int]:
    """La selezione pre-registrata, applicata IDENTICA sull'osservato e sotto il null."""
    bad: list[int] = []
    for h in range(24):
        sub = df[df["hour"] == h]
        if len(sub) < min_trades:
            continue
        if float(sub["pnl"].sum()) >= 0:
            continue
        per_month = sub.groupby("run")["pnl"].sum()
        if len(per_month) and (per_month < 0).sum() / len(per_month) >= min_neg_share:
            bad.append(h)
    return bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--min-trades", type=int, default=30,
                    help="trade minimi per ora, sotto i quali non si decide")
    ap.add_argument("--min-neg-share", type=float, default=0.60,
                    help="quota minima di mesi in perdita perche' l'ora sia 'cattiva'")
    ap.add_argument("--write", action="store_true",
                    help="scrive bad_hours_utc nell'overlay dell'asset")
    ap.add_argument("--null-rounds", type=int, default=200)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    df = load_trades(args.asset)
    months = sorted(df["run"].unique())
    mean_pnl = float(df["pnl"].mean())

    print(f"asset      : {args.asset}")
    print(f"mesi OOS   : {len(months)}  ({months[0][:14]} … {months[-1][:14]})")
    print(f"trade      : {len(df):,}   pnl medio per trade: {mean_pnl:+.5f}%")
    print(f"criterio   : netto<0 E negativa in >={args.min_neg_share:.0%} dei mesi "
          f"E >={args.min_trades} trade\n")

    print(f"{'ora':>4}{'trade':>8}{'netto %':>11}{'medio %':>11}{'de-trend':>11}"
          f"{'mesi neg':>11}   esito")
    print("-" * 72)

    bad: list[int] = []
    for h in range(24):
        sub = df[df["hour"] == h]
        n = len(sub)
        if n == 0:
            continue
        net = float(sub["pnl"].sum())
        avg = float(sub["pnl"].mean())
        det = avg - mean_pnl
        per_month = sub.groupby("run")["pnl"].sum()
        neg = int((per_month < 0).sum())
        share = neg / len(per_month) if len(per_month) else 0.0

        if n < args.min_trades:
            verdict = f"pochi dati ({n})"
        elif net < 0 and share >= args.min_neg_share:
            verdict = "CATTIVA"
            bad.append(h)
        elif net < 0:
            verdict = f"negativa ma non stabile ({neg}/{len(per_month)})"
        else:
            verdict = "buona"
        print(f"{h:>4}{n:>8}{net:>11.3f}{avg:>11.5f}{det:>+11.5f}"
              f"{neg:>6}/{len(per_month):<4}   {verdict}")

    print("-" * 72)
    print(f"\nbad_hours_utc candidate: {bad}")

    # ── CANCELLO NULL DI ASSEGNAZIONE (2026-08-13) ───────────────────────────
    # Prima di oggi questo script si fermava alla riga sopra: proponeva le ore
    # per sola selezione in-sample, senza null. È il difetto che il progetto ha
    # già misurato una volta (l'ottimizzatore orario in-sample cadeva al p33 del
    # proprio rumore) e che ha portato a CONGELARE le ore. Il gemello sui giorni
    # (`derive_asset_bad_days.py`) il null ce l'ha: qui è portato identico —
    # stessa selezione riapplicata su ledger con l'ora rimescolata fra i trade.
    # Su un ledger a code pesanti «togliere le ore dove si perdeva» produce
    # guadagni simili anche a caso: il null distingue l'ora cattiva dalla sfortuna.
    rng = np.random.default_rng(args.seed)
    hours_arr = df["hour"].to_numpy()
    gain_obs = -float(df[df["hour"].isin(bad)]["pnl"].sum()) if bad else 0.0
    gains_null = np.empty(args.null_rounds)
    df_null = df.copy()
    for i in range(args.null_rounds):
        df_null["hour"] = rng.permutation(hours_arr)
        sel = _select_bad_hours(df_null, args.min_trades, args.min_neg_share)
        gains_null[i] = (-float(df_null[df_null["hour"].isin(sel)]["pnl"].sum())
                         if sel else 0.0)
    p95 = float(np.quantile(gains_null, 0.95))
    mediana = float(np.quantile(gains_null, 0.50))
    adottate = bad if (bad and gain_obs > p95) else []
    print(f"guadagno dal blocco   : {gain_obs:+.4f}")
    print(f"null ({args.null_rounds} giri, seed {args.seed}): mediana {mediana:+.4f} · p95 {p95:+.4f}")
    if bad:
        print(f"cancello              : "
              f"{'BATTUTO — si adotta' if adottate else 'NON battuto — non si adotta'}")
    bad = adottate
    print(f"\nbad_hours_utc adottate: {bad}")

    overlay = ROOT / f"config/assets/{args.asset}.json"
    if overlay.exists():
        cur = json.loads(overlay.read_text()).get("bad_hours_utc")
        print(f"attuali nell'overlay  : {cur if cur is not None else 'ASSENTI (eredita gold)'}")

    if args.write:
        if not overlay.exists():
            print(f"\nERRORE: overlay assente: {overlay}")
            return 1
        d = json.loads(overlay.read_text())
        d["bad_hours_utc"] = bad
        d["_bad_hours_provenance"] = {
            "derived_from": f"{len(months)} mesi OOS di {args.asset}",
            "months": months,
            "n_trades": int(len(df)),
            "min_trades": args.min_trades,
            "min_neg_share": args.min_neg_share,
            "note": ("Derivate dai risultati OOS dell'asset, non ereditate da gold. "
                     "Criterio: netto negativo E instabilita' assente E campione "
                     "sufficiente — non il massimo rendimento su un singolo mese."),
        }
        tmp = overlay.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=2))
        tmp.replace(overlay)
        print(f"\nscritto in {overlay.relative_to(ROOT)}")
        print("Ora va rifatto l'OOS dei mesi per applicarle.")
    else:
        print("\n(nessuna scrittura: aggiungi --write)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
