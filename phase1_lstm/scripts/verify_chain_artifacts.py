#!/usr/bin/env python
"""Verifica di coerenza degli artefatti della catena (P-ROLL + X3) — FASE V.3.

Per ogni run dell'asset, fail-loud su OGNI incoerenza:

  P-ROLL (`calibration/proll_state.json`):
    * presente se il config ha `edge_filters.score_roll_keep_frac` attivo;
    * `w` == `edge_filters.score_roll_w`;
    * `scores` (seed) == coda degli ultimi W dello stream dei segnali persistiti
      nei frame dei run PRECEDENTI (stessa definizione di freeze_proll_state);
    * `n_prior_signals` == lunghezza cumulata dello stream.

  X3 (`calibration/x3_state.json`):
    * presente se il config ha `exit_rules.x3_enabled`;
    * `quantile` == 0,30, `k_bars` == `exit_rules.x3_timestop_bars`;
    * `threshold_q30` == quantile 0,30 dei p dei TRADE del mese precedente
      (p letti dallo x3_state del run precedente — verifica causale);
    * ogni segnale persistito nel frame del run ha il suo p in `p_by_signal`
      (copertura piena), salvo `p_pending_regeneration`;
    * se `p_pending_regeneration`: `feature_order` presente e 5 modelli in
      `calibration/x3_models/seed_*.txt` (scoring live obbligatorio).

Uso:
    venv/bin/python scripts/verify_chain_artifacts.py --asset gold_mgc
Exit code 0 = tutto coerente; 2 = almeno una incoerenza (elencate tutte).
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

Q = 0.30


def _num(s) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--thr-tol", type=float, default=1e-9,
                    help="tolleranza sul confronto soglia q30 (default bit-level)")
    args = ap.parse_args()

    if args.asset != "gold":
        from algorithm.assets.asset_config import load_asset_config
        from algorithm.storage.artifact_resolver import set_active_runs_root
        acfg = load_asset_config(args.asset)
        set_active_runs_root((acfg.get("paths") or {}).get("runs_root"))
    from sweep_atr_params_mgc import runs_root, month_window, load_oos_frame

    root = runs_root(args.asset)
    runs = sorted(d for d in root.glob("train_*") if (d / "config").is_dir())
    if not runs:
        print(f"nessun run sotto {root}")
        return 2

    errors: list[str] = []

    def err(msg: str) -> None:
        errors.append(msg)
        print(f"  ❌ {msg}")

    stream: list[float] = []          # segnali persistiti, run dopo run
    frames: dict[str, pd.DataFrame] = {}
    prev_run: Path | None = None

    for run in runs:
        tid = run.name
        cfg = json.loads((run / "config" / "global_config.json").read_text())
        ef = cfg.get("edge_filters") or {}
        xr = cfg.get("exit_rules") or {}
        keep = float(ef.get("score_roll_keep_frac", 0.0) or 0.0)
        proll_on = 0.0 < keep < 1.0
        x3_on = bool(xr.get("x3_enabled", False))
        print(f"{tid}: P-ROLL={'on' if proll_on else 'off'} · "
              f"X3={'on' if x3_on else 'off'}", flush=True)

        # ---- P-ROLL ----------------------------------------------------
        pst_path = run / "calibration" / "proll_state.json"
        if proll_on:
            if not pst_path.exists():
                err(f"{tid}: proll_state.json ASSENTE col gate attivo")
            else:
                pst = json.loads(pst_path.read_text())
                w = int(ef.get("score_roll_w", 200) or 200)
                if int(pst.get("w", -1)) != w:
                    err(f"{tid}: proll w={pst.get('w')} ≠ config {w}")
                exp_seed = [float(x) for x in stream[-w:]]
                got_seed = [float(x) for x in pst.get("scores", [])]
                if got_seed != exp_seed:
                    err(f"{tid}: seed P-ROLL ≠ coda dello stream dei run "
                        f"precedenti ({len(got_seed)} vs {len(exp_seed)} score, "
                        f"primo diff idx "
                        f"{next((i for i, (a, b) in enumerate(zip(got_seed, exp_seed)) if a != b), 'len')})")
                if int(pst.get("n_prior_signals", -1)) != len(stream):
                    err(f"{tid}: n_prior_signals={pst.get('n_prior_signals')} ≠ "
                        f"stream cumulato {len(stream)}")

        # ---- frame del run (serve per stream e copertura p) ------------
        has_frame = ((run / "oos" / "gold_data_oos_upto_now.csv").exists()
                     or (run / "oos" / "gold_data_oos_upto_now.zip").exists())
        sig_keys: list[str] = []
        if has_frame:
            start, end = month_window(tid)
            df, _src = load_oos_frame(run)
            df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True).dt.tz_localize(None)
            df = df.sort_values("timestamp").reset_index(drop=True)
            df = df[(df["timestamp"] >= pd.Timestamp(start))
                    & (df["timestamp"] < pd.Timestamp(end))]
            from algorithm.policy.unified_edge_policy import proll_stream_mask
            stream_rows = df[proll_stream_mask(df)]
            sc = _num(stream_rows["lstm_score"])
            if sc.isna().any():
                err(f"{tid}: lstm_score NaN su {int(sc.isna().sum())} segnali")
            stream.extend(float(x) for x in sc.to_numpy())
            # copertura X3: servono i p dei segnali TENUTI (post-roll) — quelli
            # che il motore processa in _apply_x3_exit_rule
            kept = df[_num(df.get("signal")).fillna(0) != 0]
            sig_keys = list(kept["timestamp"].dt.strftime("%Y-%m-%d %H:%M"))
            frames[tid] = df

        # ---- X3 --------------------------------------------------------
        xst_path = run / "calibration" / "x3_state.json"
        if x3_on:
            if not xst_path.exists():
                err(f"{tid}: x3_state.json ASSENTE col blocco attivo")
                prev_run = run
                continue
            xst = json.loads(xst_path.read_text())
            if float(xst.get("quantile", -1)) != Q:
                err(f"{tid}: x3 quantile={xst.get('quantile')} ≠ {Q}")
            # Il motore usa `exit_rules.x3_tiers` (gold_live.py `_apply_x3_exit_rule`)
            # e cade sul livello singolo legacy solo senza quella chiave. Il gate
            # deve verificare il ramo che gira davvero: confrontare x3_timestop_bars
            # con k_bars quando i tier sono attivi passava sul default 5 mentre i K
            # reali erano 3 e 4, cioè non verificava nulla.
            tiers_cfg = xr.get("x3_tiers")
            if tiers_cfg:
                want = [[float(q), int(k)] for q, k in tiers_cfg]
                got = xst.get("tiers_config")
                if got is None and not (xst.get("trained_on_months") or []):
                    # warmup walk-forward: nessun mese precedente su cui allenare,
                    # lo stato è dichiaratamente vuoto e la regola è inattiva —
                    # stessa esenzione già concessa a p_by_signal più sotto.
                    pass
                elif [[float(q), int(k)] for q, k in (got or [])] != want:
                    err(f"{tid}: x3 tiers_config={got} ≠ config {want}")
                thr_map = xst.get("tier_thresholds") or {}
                if not bool(xst.get("p_pending_regeneration", False)) \
                        and xst.get("threshold_q30") is not None:
                    for q, _k in want:
                        if thr_map.get(f"{q:.2f}", thr_map.get(str(q))) is None:
                            err(f"{tid}: x3 soglia del tier q={q} assente in "
                                f"tier_thresholds {sorted(thr_map)}")
            else:
                k_cfg = int(xr.get("x3_timestop_bars", 5) or 5)
                if int(xst.get("k_bars", -1)) != k_cfg:
                    err(f"{tid}: x3 k_bars={xst.get('k_bars')} ≠ config {k_cfg}")
            pending = bool(xst.get("p_pending_regeneration", False))
            pmap = xst.get("p_by_signal") or {}
            thr = xst.get("threshold_q30")

            # copertura: ogni segnale del frame ha un p — richiesta SOLO quando
            # la regola è attiva (soglia non-null); nei mesi di warmup WF la
            # regola è dichiaratamente inattiva e la mappa p può essere vuota.
            if has_frame and not pending and thr is not None:
                missing = [k for k in sig_keys if k not in pmap]
                if missing:
                    err(f"{tid}: {len(missing)} segnali del frame senza p in "
                        f"x3_state (primo: {missing[0]})")

            # modelli per lo scoring live quando i p non coprono il mese
            if pending:
                order = xst.get("feature_order")
                mdir = run / "calibration" / "x3_models"
                mfiles = sorted(mdir.glob("seed_*.txt")) if mdir.is_dir() else []
                if not order:
                    err(f"{tid}: p_pending ma feature_order assente")
                if len(mfiles) != len(xst.get("seeds", [])):
                    err(f"{tid}: p_pending ma {len(mfiles)} modelli in x3_models/ "
                        f"(attesi {len(xst.get('seeds', []))})")

            # soglia causale: q30 dei p dei TRADE del mese precedente
            if prev_run is None:
                if thr is not None:
                    err(f"{tid}: primo run con soglia non-null ({thr})")
            else:
                prev_xst_p = json.loads(
                    (prev_run / "calibration" / "x3_state.json").read_text()
                ).get("p_by_signal") or {}
                prev_tr_path = prev_run / "oos" / "trades.json"
                if prev_tr_path.exists() and prev_run.name in frames:
                    d = json.loads(prev_tr_path.read_text())
                    trades = d if isinstance(d, list) else d.get("trades", d)
                    pf = frames[prev_run.name].reset_index(drop=True)
                    keys = []
                    for t in trades:
                        sb = int(t["signal_bar"])
                        keys.append(pd.Timestamp(pf.at[sb, "timestamp"])
                                    .strftime("%Y-%m-%d %H:%M"))
                    prev_p = [prev_xst_p[k] for k in keys if k in prev_xst_p]
                    n_join_miss = len(keys) - len(prev_p)
                    # join mancanti = errore SOLO se la regola qui è attiva:
                    # se il mese precedente è warmup (mappa p vuota) la soglia
                    # DEVE essere null, e lo verifica il ramo qui sotto.
                    if n_join_miss and thr is not None:
                        err(f"{tid}: {n_join_miss} trade del mese precedente "
                            f"senza p nello x3_state di {prev_run.name}")
                    if len(prev_p) >= 30:
                        exp_thr = float(np.quantile(np.asarray(prev_p), Q))
                        if thr is None:
                            err(f"{tid}: soglia null ma il mese precedente ha "
                                f"{len(prev_p)} p (attesa {exp_thr:.6f})")
                        elif abs(float(thr) - exp_thr) > args.thr_tol:
                            err(f"{tid}: threshold_q30={float(thr)!r} ≠ "
                                f"ricalcolata {exp_thr!r} (Δ "
                                f"{abs(float(thr)-exp_thr):.2e})")
                    elif thr is not None:
                        err(f"{tid}: soglia {thr} con solo {len(prev_p)} p "
                            f"del mese precedente (<30)")
        prev_run = run

    print(f"\nstream totale: {len(stream)} segnali su {len(runs)} run")
    if errors:
        print(f"\n❌ {len(errors)} incoerenze")
        return 2
    print("✅ artefatti catena coerenti su tutti i run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
