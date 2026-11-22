#!/usr/bin/env python
"""Freeze dello stato della finestra P-ROLL per ogni run (artefatto per-run).

Il gate P-ROLL (edge_filters.score_roll_keep_frac, replay-validato su gold_mgc
2026-07-30: +12,65 · 6/12 · peggiore −2,36) usa una finestra causale sugli ultimi
W `lstm_score` dei SEGNALI che ATTRAVERSA i mesi. Il replay/live di un run vede
solo il proprio frame: lo stato al primo segnale del mese — gli ultimi W score dei
mesi precedenti — è quindi un artefatto FROZEN per-run, stesso pattern di
`freeze_orchestrator_thresholds.py` (FIX F). Artefatto assente col gate attivo =
errore duro nel motore (niente fallback).

Lo stream è quello su cui il gate è stato validato: i segnali sopravvissuti ai
gate STRUTTURALI nel frame convergente di ogni run, affettati alla finestra del
mese e ordinati per timestamp. Primo run → scores=[]. La selezione delle righe è
`unified_edge_policy.proll_stream_mask` (SSOT): sui frame annotati con la catena
accesa la colonna `signal` è già censurata dal roll gate e i bloccati vivono nel
marker `score_roll_blocked` — leggere solo `signal` costruirebbe uno stream
censurato (seed dei run successivi errati, FASE V.1b 2026-07-30).

Uso:
    venv/bin/python scripts/freeze_proll_state.py --asset gold_mgc
    venv/bin/python scripts/freeze_proll_state.py --asset gold_mgc --w 200 --dry-run

Scrive <runs_root>/<train_id>/calibration/proll_state.json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True,
                    help="asset esplicito (niente default: l'artefatto finisce nel "
                         "runs_root dell'asset)")
    ap.add_argument("--w", type=int, default=None,
                    help="ampiezza della finestra; default = quella dei config "
                         "dei run (edge_filters.score_roll_w). Un default fisso "
                         "era la trappola del bootstrap BTC (w=200 vs config 100).")
    ap.add_argument("--dry-run", action="store_true", help="stampa senza scrivere")
    args = ap.parse_args()

    from sweep_atr_params_mgc import runs_root, month_window, load_oos_frame

    if args.asset != "gold":
        from algorithm.assets.asset_config import load_asset_config
        from algorithm.storage.artifact_resolver import set_active_runs_root
        acfg = load_asset_config(args.asset)
        set_active_runs_root((acfg.get("paths") or {}).get("runs_root"))

    root = runs_root(args.asset)
    runs = sorted(d for d in root.glob("train_*") if (d / "config").is_dir())
    if not runs:
        print(f"nessun run sotto {root}")
        return 1
    if args.w is None:
        ws = set()
        for r in runs:
            c = json.loads((r / "config" / "global_config.json").read_text())
            v = (c.get("edge_filters") or {}).get("score_roll_w")
            if v:
                ws.add(int(v))
        if len(ws) != 1:
            raise SystemExit(
                f"score_roll_w non uniforme nei config ({sorted(ws)}) o assente: "
                f"passare --w esplicito. Niente default silenzioso.")
        args.w = ws.pop()
        print(f"w dai config dei run: {args.w}")

    stream: list[float] = []
    for run in runs:
        has_frame = ((run / "oos" / "gold_data_oos_upto_now.csv").exists()
                     or (run / "oos" / "gold_data_oos_upto_now.zip").exists())
        state = {
            "asset": args.asset, "train_id": run.name, "w": args.w,
            "score_col": "lstm_score",
            "scores": [float(x) for x in stream[-args.w:]],
            "n_prior_signals": len(stream),
            "source_runs": [r.name for r in runs if r.name < run.name],
            "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        out = run / "calibration" / "proll_state.json"
        if args.dry_run:
            print(f"{run.name}: seed {len(state['scores'])} score "
                  f"(storico {state['n_prior_signals']}) → {out} [dry-run]")
        else:
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(state, indent=1))
            tmp.replace(out)
            print(f"{run.name}: seed {len(state['scores'])} score "
                  f"(storico {state['n_prior_signals']}) → "
                  f"{out.relative_to(ROOT)}", flush=True)

        # accoda i segnali di QUESTO run allo stream per i run successivi;
        # run senza frame OOS (mese live appena creato): il seed sopra è valido,
        # lo stream non cresce.
        if not has_frame:
            print(f"{run.name}: nessun frame OOS — seed scritto, stream invariato")
            continue
        start, end = month_window(run.name)
        df, _src = load_oos_frame(run)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True).dt.tz_localize(None)
        df = df.sort_values("timestamp").reset_index(drop=True)
        df = df[(df["timestamp"] >= pd.Timestamp(start))
                & (df["timestamp"] < pd.Timestamp(end))]
        from algorithm.policy.unified_edge_policy import proll_stream_mask
        sig = df[proll_stream_mask(df)]
        sc = pd.to_numeric(sig["lstm_score"], errors="coerce")
        if sc.isna().any():
            raise SystemExit(f"{run.name}: lstm_score NaN su {int(sc.isna().sum())} "
                             f"segnali — stream non affidabile, stop.")
        stream.extend(float(x) for x in sc.to_numpy())
    print(f"\nstream totale: {len(stream)} segnali su {len(runs)} run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
