#!/usr/bin/env python
"""Deriva `bad_days_utc` per un asset dal SUO ledger certificato, con cancello null.

Perche' esiste (2026-08-09, DELEGA_RUN_UNICO §3.2): su btc `bad_days_utc` e'
vuoto **per omissione**, non per scelta — nessuno l'ha mai misurato. Dal
2026-06-06 MBT scambia anche il weekend, quindi il sistema prenderebbe trade
il sabato senza che nessun cancello abbia mai giudicato quei giorni. Su
gold_mgc `[5, 6]` e' ereditato da gold spot e dichiarato tale. Questo script
chiude il buco nel solo modo ammesso: una misura per asset, con un null.

Procedura, pre-registrata qui e non adattabile al risultato:

  1. candidato "cattivo" = giorno della settimana con contributo netto
     negativo aggregato E negativo in >= `--min-neg-share` dei mesi E almeno
     `--min-trades` trade (identico al criterio di `derive_asset_bad_days`'s
     gemello orario, `derive_asset_bad_hours.py`);
  2. **cancello null di assegnazione** (lo stesso tipo usato per bocciare la
     ri-derivazione delle ore, EVIDENZE §10.2): si rimescola la colonna del
     giorno fra i trade (`--null-rounds` giri, seed fisso), si riapplica la
     STESSA selezione, e il guadagno osservato dal blocco dei candidati deve
     battere il **p95** dei guadagni sotto il null. Su un ledger a code
     pesanti "togliere trade dove si perdeva" produce guadagni simili anche a
     caso: il null e' cio' che distingue un giorno cattivo dalla sfortuna.

Esito: se nessun candidato esiste o il p95 non e' battuto, si scrive `[]` —
ma CON la provenienza della misura. Vuoto perche' misurato non e' vuoto per
omissione: e' esattamente la differenza che questo script esiste per creare.

Un giorno senza trade nel ledger (es. il sabato di btc: il weekend pieno
esiste solo dal 2026-06-06) NON e' giudicabile: resta fuori dai candidati e
la provenienza lo dichiara. Si rimisura quando i dati ci saranno.

Uso:
    venv/bin/python scripts/derive_asset_bad_days.py --asset btc \
        --runs-root storage/backup_prerebuild_20260803/runs_btc
    venv/bin/python scripts/derive_asset_bad_days.py --asset btc ... --write
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GIORNI = ("lun", "mar", "mer", "gio", "ven", "sab", "dom")


def load_trades(runs_root: Path) -> pd.DataFrame:
    """Ledger certificato: pnl_pct_sized, ripiego pnl_pct_net (come preflight_live)."""
    rows: list[dict] = []
    if not runs_root.is_dir():
        raise FileNotFoundError(f"radice run inesistente: {runs_root}")
    for f in sorted(runs_root.glob("train_*/oos/trades.json")):
        d = json.loads(f.read_text())
        trades = d if isinstance(d, list) else d.get("trades", [])
        for x in trades:
            if not isinstance(x, dict):
                continue
            ts = x.get("entry_time")
            pnl = x.get("pnl_pct_sized", x.get("pnl_pct_net"))
            if ts is None or pnl is None:
                raise RuntimeError(
                    f"{f}: trade senza entry_time/pnl_pct_net — schema inatteso, "
                    f"niente ripieghi silenziosi")
            rows.append({"run": f.parts[-3], "ts": ts, "pnl": float(pnl)})
    if not rows:
        raise RuntimeError(f"nessun trade OOS in {runs_root}")
    df = pd.DataFrame(rows)
    df["ts"] = pd.to_datetime(df["ts"], utc=True, errors="coerce")
    df = df.dropna(subset=["ts"])
    df["dow"] = df["ts"].dt.dayofweek
    return df


def select_bad_days(df: pd.DataFrame, min_trades: int, min_neg_share: float) -> list[int]:
    """La selezione pre-registrata. Usata identica sull'osservato e sotto il null."""
    bad: list[int] = []
    for g in range(7):
        sub = df[df["dow"] == g]
        if len(sub) < min_trades:
            continue
        if float(sub["pnl"].sum()) >= 0:
            continue
        per_month = sub.groupby("run")["pnl"].sum()
        if len(per_month) and (per_month < 0).sum() / len(per_month) >= min_neg_share:
            bad.append(g)
    return bad


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--asset", required=True)
    ap.add_argument("--runs-root", default=None,
                    help="ledger di INPUT (default storage/runs_<asset>); "
                         "l'output resta l'overlay dell'asset")
    ap.add_argument("--min-trades", type=int, default=30)
    ap.add_argument("--min-neg-share", type=float, default=0.60)
    ap.add_argument("--null-rounds", type=int, default=200)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()

    runs_root = Path(args.runs_root) if args.runs_root else ROOT / f"storage/runs_{args.asset}"
    df = load_trades(runs_root)
    months = sorted(df["run"].unique())
    mean_pnl = float(df["pnl"].mean())

    print(f"asset      : {args.asset}")
    print(f"ledger     : {runs_root}")
    print(f"mesi OOS   : {len(months)}  ({months[0][:14]} … {months[-1][:14]})")
    print(f"trade      : {len(df):,}   pnl medio per trade: {mean_pnl:+.5f}%\n")

    print(f"{'giorno':>7}{'trade':>8}{'netto %':>11}{'medio %':>11}{'de-trend':>11}"
          f"{'mesi neg':>11}   esito")
    print("-" * 74)
    misurabili: list[int] = []
    for g in range(7):
        sub = df[df["dow"] == g]
        n = len(sub)
        if n == 0:
            print(f"{GIORNI[g]:>7}{0:>8}{'—':>11}{'—':>11}{'—':>11}{'—':>11}   "
                  f"nessun trade: NON giudicabile")
            continue
        misurabili.append(g)
        net = float(sub["pnl"].sum())
        avg = float(sub["pnl"].mean())
        per_month = sub.groupby("run")["pnl"].sum()
        neg = int((per_month < 0).sum())
        if n < args.min_trades:
            verdict = f"pochi dati ({n})"
        elif net < 0 and neg / len(per_month) >= args.min_neg_share:
            verdict = "CANDIDATO"
        elif net < 0:
            verdict = f"negativo ma non stabile ({neg}/{len(per_month)})"
        else:
            verdict = "buono"
        print(f"{GIORNI[g]:>7}{n:>8}{net:>11.3f}{avg:>11.5f}{avg - mean_pnl:>+11.5f}"
              f"{neg:>6}/{len(per_month):<4}   {verdict}")
    print("-" * 74)

    candidati = select_bad_days(df, args.min_trades, args.min_neg_share)
    gain_obs = -float(df[df["dow"].isin(candidati)]["pnl"].sum()) if candidati else 0.0

    # ── CANCELLO NULL DI ASSEGNAZIONE ────────────────────────────────────────
    # Stessa selezione su `--null-rounds` ledger coi giorni rimescolati fra i
    # trade: la distribuzione dei guadagni "da blocco" che il caso produce.
    rng = np.random.default_rng(args.seed)
    dows = df["dow"].to_numpy()
    gains_null = np.empty(args.null_rounds)
    df_null = df.copy()
    for i in range(args.null_rounds):
        df_null["dow"] = rng.permutation(dows)
        sel = select_bad_days(df_null, args.min_trades, args.min_neg_share)
        gains_null[i] = -float(df_null[df_null["dow"].isin(sel)]["pnl"].sum()) if sel else 0.0
    p95 = float(np.quantile(gains_null, 0.95))
    mediana = float(np.quantile(gains_null, 0.50))

    adopted = candidati if (candidati and gain_obs > p95) else []
    print(f"\ncandidati            : {[GIORNI[g] for g in candidati] or 'nessuno'}")
    print(f"guadagno dal blocco  : {gain_obs:+.4f}")
    print(f"null ({args.null_rounds} giri, seed {args.seed}): mediana {mediana:+.4f} · "
          f"p95 {p95:+.4f}")
    if candidati:
        print(f"cancello             : {'BATTUTO — si adotta' if adopted else 'NON battuto — non si adotta'}")
    print(f"\nbad_days_utc adottato: {adopted}")

    overlay = ROOT / f"config/assets/{args.asset}.json"
    cur = json.loads(overlay.read_text()).get("bad_days_utc") if overlay.exists() else None
    print(f"attuale nell'overlay : {cur}")

    if args.write:
        if not overlay.exists():
            print(f"\nERRORE: overlay assente: {overlay}")
            return 1
        d = json.loads(overlay.read_text())
        d["bad_days_utc"] = adopted
        d["_bad_days_provenance"] = {
            "derived_at": pd.Timestamp.utcnow().isoformat(timespec="seconds"),
            "ledger": str(runs_root.relative_to(ROOT) if runs_root.is_relative_to(ROOT)
                          else runs_root),
            "months": months,
            "n_trades": int(len(df)),
            "criteria": {"min_trades": args.min_trades,
                         "min_neg_share": args.min_neg_share,
                         "null_rounds": args.null_rounds, "seed": args.seed},
            "candidates": [GIORNI[g] for g in candidati],
            "gain_observed": round(gain_obs, 4),
            "null_p95": round(p95, 4),
            "days_not_judgeable": [GIORNI[g] for g in range(7) if g not in misurabili],
            "note": ("Derivato dal ledger dell'asset col cancello null di assegnazione "
                     "(EVIDENZE §10.2, stesso tipo che ha bocciato la ri-derivazione "
                     "delle ore). Un esito [] e' una MISURA, non un'omissione. I giorni "
                     "senza trade nel ledger non sono giudicabili e vanno rimisurati "
                     "quando i dati ci saranno."),
        }
        tmp = overlay.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=2))
        tmp.replace(overlay)
        print(f"\nscritto in {overlay.relative_to(ROOT)}")

        # L'OVERLAY DA SOLO NON CAMBIA UN TRADE (2026-08-13). `asset_config.apply`
        # travasa bad_days_utc in edge_filters solo quando un config viene CREATO;
        # il replay che produce i certificati (`regenerate_chain_certificates`)
        # legge invece `edge_filters.bad_days_utc` dal config di ciascun run, che
        # resta com'era. Scrivere solo l'overlay e poi misurare «nessun effetto»
        # sarebbe una falsa conferma del nulla: il valore va anche nei run.
        patched = 0
        for cp in sorted(runs_root.glob("train_*/config/global_config.json")):
            c = json.loads(cp.read_text())
            ef = c.get("edge_filters")
            if not isinstance(ef, dict):
                continue
            if ef.get("bad_days_utc") == adopted:
                continue
            ef["bad_days_utc"] = list(adopted)
            t2 = cp.with_suffix(".json.tmp")
            t2.write_text(json.dumps(c, indent=2))
            t2.replace(cp)
            patched += 1
        print(f"edge_filters.bad_days_utc = {adopted} scritto in {patched} config "
              f"dei run (l'overlay vale per le generazioni future, i run per il "
              f"replay di adesso)")
        if patched:
            print("→ i certificati NON sono ancora aggiornati: rigenerarli con "
                  "run_full_pipeline (o regenerate_chain_certificates) e "
                  "riverificare punto fisso + preflight.")
    else:
        print("\n(nessuna scrittura: aggiungi --write)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
