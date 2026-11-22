#!/usr/bin/env python
"""Congruenza dei periodi fra gli asset in catena — il cancello che mancava.

Chiesto dal committente prima del run unico (DELEGA_RUN_UNICO_20260809.md §3.1):
i due asset devono aver visto le STESSE finestre temporali, mese per mese. Il
numero di barre invece puo' e deve divergere: dipende dal calendario del mercato,
non dalla finestra (btc scambia il weekend dal 2026-06-06, MGC no).

Cosa verifica, per ogni run di ogni asset — ognuno VINCOLANTE:

  * config↔cartella — `training.end_date` coincide col mese del train_id e
                      `use_end_date` e' attivo (senza, il taglio verrebbe dal
                      wall-clock e la finestra non sarebbe dichiarata);
  * fetch_days      — identico su tutti i run di tutti gli asset;
  * fedelta'        — `1_raw.csv` contiene ESATTAMENTE le barre che la serie
                      cucita ha nella finestra nominale [end−fetch_days, end],
                      bordi inclusi, end = ultimo minuto del mese precedente.
                      Barre mancanti = un filtro a monte ha buttato dati
                      (vietato dal principio architetturale: si prende tutto);
                      barre in piu' = dati oltre il taglio, cioe' look-ahead.

E poi fra gli asset:

  * stesso insieme di train_id;
  * stessa finestra nominale per ogni train_id.

Prima/ultima barra REALE possono differire fra gli asset: se la fedelta' passa
su entrambi, la differenza e' calendario di mercato per costruzione, e viene
dichiarata in tabella invece che giudicata.

La semantica dei bordi (inclusivi, end = mese−1min) e' stata verificata
empiricamente contro `GoldDataManager.get_raw_data_range` (modulo solo
bytecode) su train_20260101 di entrambi gli asset: raw ≡ sorgente∩finestra,
116.701 e 116.731 barre esatte.

Uso:
    venv/bin/python scripts/verify_period_congruence.py
    venv/bin/python scripts/verify_period_congruence.py --assets gold_mgc btc
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

FAIL: list[str] = []


def _asset_paths(asset: str) -> tuple[Path, Path]:
    """(radice run, csv sorgente) dichiarati nell'overlay dell'asset."""
    cfg = ROOT / "config/assets" / f"{asset}.json"
    if not cfg.exists():
        raise SystemExit(f"❌ overlay asset inesistente: {cfg}")
    paths = json.loads(cfg.read_text()).get("paths") or {}
    rr, dc = paths.get("runs_root"), paths.get("data_csv")
    if not rr or not dc:
        raise SystemExit(f"❌ {cfg.name} non dichiara paths.runs_root / paths.data_csv")
    return ROOT / rr, ROOT / dc


def _load_ts(path: Path, usecols: list[str] | None = None) -> pd.Series:
    df = pd.read_csv(path, usecols=usecols or ["timestamp"])
    ts = pd.to_datetime(df["timestamp"], utc=True, errors="coerce").dropna()
    return ts.sort_values().reset_index(drop=True)


def _nominal_window(tid: str, fetch_days: int) -> tuple[pd.Timestamp, pd.Timestamp]:
    """[end−fetch_days, end], end = ultimo minuto del mese precedente al train_id."""
    stamp = tid.split("_")[1]
    month_start = pd.Timestamp(f"{stamp[:4]}-{stamp[4:6]}-01", tz="UTC")
    end = month_start - pd.Timedelta(minutes=1)
    return end - pd.Timedelta(days=fetch_days), end


def check_asset(asset: str) -> dict[str, dict]:
    runs_root, src_path = _asset_paths(asset)
    if not src_path.exists():
        FAIL.append(f"{asset}: sorgente cucita assente: {src_path}")
        return {}
    src = _load_ts(src_path)
    src_i64 = src.astype("int64").to_numpy()
    print(f"{asset}: sorgente cucita {len(src):,} barre "
          f"({src.iloc[0]} → {src.iloc[-1]})")

    out: dict[str, dict] = {}
    for run in sorted(runs_root.glob("train_*")):
        tid = run.name
        cfg_p = run / "config/global_config.json"
        raw_p = run / "1_raw.csv"
        if not cfg_p.exists() or not raw_p.exists():
            FAIL.append(f"{asset}/{tid}: manca "
                        f"{'config' if not cfg_p.exists() else '1_raw.csv'}")
            continue
        tr = (json.loads(cfg_p.read_text()).get("training") or {})
        end_date, fetch_days = tr.get("end_date"), tr.get("fetch_days")
        if not tr.get("use_end_date"):
            FAIL.append(f"{asset}/{tid}: use_end_date non attivo — il taglio "
                        f"non e' dichiarato nel config")
        stamp = tid.split("_")[1]
        if str(end_date) != f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}":
            FAIL.append(f"{asset}/{tid}: training.end_date={end_date} non "
                        f"coincide col train_id")
        if not isinstance(fetch_days, int):
            FAIL.append(f"{asset}/{tid}: training.fetch_days={fetch_days!r} non intero")
            continue

        w_start, w_end = _nominal_window(tid, fetch_days)
        raw = _load_ts(raw_p)
        raw_i64 = raw.astype("int64").to_numpy()
        exp = src_i64[(src_i64 >= w_start.value) & (src_i64 <= w_end.value)]

        missing = np.setdiff1d(exp, raw_i64).size
        extra = np.setdiff1d(raw_i64, exp).size
        if missing:
            FAIL.append(f"{asset}/{tid}: {missing} barre della sorgente dentro la "
                        f"finestra ASSENTI dal raw — qualcosa ha filtrato a monte")
        if extra:
            beyond = int((raw_i64 > w_end.value).sum())
            FAIL.append(f"{asset}/{tid}: {extra} barre nel raw fuori dalla finestra "
                        f"nominale (di cui {beyond} OLTRE il taglio: look-ahead)")

        out[tid] = {
            "fetch_days": fetch_days,
            "w_start": w_start, "w_end": w_end,
            "da": raw.iloc[0], "a": raw.iloc[-1], "barre": len(raw),
            "gg_cal": int((raw.iloc[-1] - raw.iloc[0]).days),
            "gg_mercato": int(raw.dt.normalize().nunique()),
        }
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--assets", nargs="+", default=["gold_mgc", "btc"])
    args = ap.parse_args()

    per_asset = {a: check_asset(a) for a in args.assets}
    print()

    # fetch_days identico ovunque
    fds = {(a, t): r["fetch_days"] for a, runs in per_asset.items()
           for t, r in runs.items()}
    if len(set(fds.values())) > 1:
        FAIL.append(f"fetch_days non uniforme: {sorted(set(fds.values()))}")

    # stesso insieme di train_id
    sets = {a: set(runs) for a, runs in per_asset.items()}
    all_tids = sorted(set().union(*sets.values())) if sets else []
    for a, s in sets.items():
        mancanti = sorted(set(all_tids) - s)
        if mancanti:
            FAIL.append(f"{a}: train_id assenti rispetto agli altri asset: "
                        f"{[t[6:12] for t in mancanti]}")

    # tabella train_id × asset + finestra nominale identica
    hdr = f"{'train_id':14}"
    for a in args.assets:
        hdr += f" | {a:^44}"
    print(hdr)
    sub = f"{'':14}"
    for _ in args.assets:
        sub += f" | {'inizio':>10} {'fine':>10} {'gg':>4} {'ggm':>4} {'barre':>9}"
    print(sub)
    print("-" * len(sub))
    for tid in all_tids:
        row = f"{tid[:14]:14}"
        windows = []
        for a in args.assets:
            r = per_asset[a].get(tid)
            if not r:
                row += f" | {'ASSENTE':^44}"
                continue
            windows.append((r["w_start"], r["w_end"]))
            row += (f" | {str(r['da'].date()):>10} {str(r['a'].date()):>10}"
                    f" {r['gg_cal']:>4} {r['gg_mercato']:>4} {r['barre']:>9,}")
        if len(set(windows)) > 1:
            FAIL.append(f"{tid}: finestra nominale diversa fra gli asset: "
                        f"{[(str(s.date()), str(e.date())) for s, e in windows]}")
        print(row)
    print("-" * len(sub))

    if FAIL:
        for f in FAIL:
            print(f"  ❌ {f}")
        print(f"\n  {len(FAIL)} problemi — i periodi NON sono congruenti: "
              f"fermarsi qui, non ricostruire sopra.")
        return 1
    print("  ✅ finestre nominali identiche fra gli asset su ogni train_id; ogni raw")
    print("     contiene esattamente le barre che la sua sorgente ha nella finestra.")
    print("     Le differenze di prima/ultima barra e di conteggio sono calendario")
    print("     di mercato, dichiarate in tabella.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
