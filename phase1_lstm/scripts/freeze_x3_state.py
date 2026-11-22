#!/usr/bin/env python
"""Freeze dello stato X3 per ogni run (artefatto per-run, pattern FIX F).

La regola X3 (exit_rules.x3_enabled, replay-equivalente validata su gold_mgc
2026-07-30: +12,65 → +21,08 · 9/12, null battuto) ha bisogno, per ogni run:
  * `threshold_q30`  — quantile 0,30 dei p_bigwin dei TRADE del mese precedente
                       nell'universo della catena (selezione P-ROLL attiva);
                       null nei mesi di warmup walk-forward (regola inattiva);
  * `p_by_signal`    — p_bigwin per OGNI segnale del mese (chiave: minuto UTC
                       "YYYY-MM-DD HH:MM"), dal regime-GBM market-only 5-seed.

RUN STORICI (questo script, oggi): i valori vengono ingeriti dalla SSOT di
ricerca (`storage/research/signal_complete/gold_mgc/r3_signal_preds.parquet` +
`x23_trades_sel_star.parquet`) e cross-verificati con le soglie registrate in
`x23_exit_rules.json` — bit-parity preservata per costruzione, come i run
storici di freeze_orchestrator_thresholds.py.

RUN FUTURI / ASSET NUOVI (`--mode train`): il freeze ALLENA i 5 modelli sul
ledger certificato dei mesi precedenti (oos/trades.json dei run precedenti,
feature al signal_bar dal frame di ciascun mese) e scora i segnali del frame del
run — tutto per-asset, nessun numero a mano. Ricetta FISSA (SSOT qui sotto):
LightGBM n_estimators=250 lr=0.05 leaves=15 depth=4 min_child=60 subsample=0.8
colsample=0.7 lambda=5, seed {3,7,11,23,42} mediati, 41 feature market-only
(ordine FISSO in MKT_ORDER), target top-decile pnl del mese, soglia = q30 dei
p dei trade del mese precedente (dal loro x3_state, causale). Evoluzione
dichiarata: in produzione il ledger di training è quello della CATENA (P-ROLL
+X3), non più il ledger nudo della ricerca — il target q90 per-mese si adatta.

Uso:
    venv/bin/python scripts/freeze_x3_state.py --asset gold_mgc                # storici (ingest)
    venv/bin/python scripts/freeze_x3_state.py --asset <a> --mode train \
        --train-id train_YYYYMM01_000000                                       # promozione
Scrive <runs_root>/<train_id>/calibration/x3_state.json (+ x3_models/ in train)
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

RESEARCH = ROOT / "storage/research/signal_complete/gold_mgc"
Q, K_BARS, SEEDS = 0.30, 5, (3, 7, 11, 23, 42)

# SSOT dell'input del regime-GBM (validato: AUC 0,615, X3 replay-validata).
# L'ordine è VINCOLANTE (colsample dipende dall'ordine delle colonne).
MKT_FEATURES = ["rsi", "macd_norm", "macd_signal_norm", "macd_hist_norm",
                "macd_hist_atr", "bb_percent", "bb_width_pct", "atr_pct", "adx",
                "plus_di", "minus_di", "price_change_pct", "daily_range_pct",
                "volatility", "stoch_k", "stoch_d", "cci", "williams_r", "roc",
                "momentum_atr", "price_change_atr", "range_ratio",
                "volatility_shift", "volume_change_ratio", "ma_5_dist_pct",
                "ma_10_dist_pct", "ma_20_dist_pct", "ma_50_dist_pct",
                "ma_200_dist_pct", "vwap_dist_pct", "high_dist_pct",
                "low_dist_pct", "atr_percentile_52w", "volume_rel_log",
                "bar_count", "volatility_regime", "trend_strength",
                "trend_direction"]
MKT_ORDER = ["hour", "dow"] + MKT_FEATURES + ["side_num"]
# DETERMINISMO (2026-08-17): senza `deterministic` + `force_row_wise` +
# `n_jobs=1` LightGBM accumula gli istogrammi in ordine dipendente dai thread
# (14 core di default, e questo processo NON eredita OMP_NUM_THREADS=1) ->
# split diversi -> p_bigwin diversi a parita' di seme. `deterministic` da solo
# viene IGNORATO senza force_row_wise. I tre seed espliciti chiudono bagging,
# feature-fraction e ordinamento dati.
LGB_PARAMS = dict(n_estimators=250, learning_rate=0.05, num_leaves=15,
                  max_depth=4, min_child_samples=60, subsample=0.8,
                  colsample_bytree=0.7, reg_lambda=5.0, verbosity=-1,
                  deterministic=True, force_row_wise=True, n_jobs=1,
                  bagging_seed=42, feature_fraction_seed=42,
                  data_random_seed=42)


def build_signal_matrix(sig: pd.DataFrame, order: list[str]) -> np.ndarray:
    """Matrice di scoring X3 per le righe-segnale di un frame (SSOT del contratto).

    Contratto identico al percorso live (`gold_live._apply_x3_exit_rule`):
    entry_time = timestamp del segnale + 1 minuto → hour/dow; side_num da
    `signal`==1; feature di mercato lette alla barra del segnale; colonne
    nell'ordine ESATTO di `order` (l'ordine è vincolante per LightGBM).
    Usata sia dal training/scoring batch qui sotto sia dal verificatore di
    parità `scripts/verify_x3_scoring_parity.py`.
    """
    ts = pd.to_datetime(sig["timestamp"])
    et = ts + pd.Timedelta(minutes=1)
    sig_num = pd.to_numeric(sig["signal"], errors="coerce").fillna(0).astype(int)
    Xs = pd.DataFrame(index=sig.index)
    for c in order:
        if c == "hour":
            Xs[c] = et.dt.hour
        elif c == "dow":
            Xs[c] = et.dt.dayofweek
        elif c == "side_num":
            Xs[c] = (sig_num == 1).astype(int)
        else:
            Xs[c] = pd.to_numeric(sig[c], errors="coerce") \
                if c in sig.columns else np.nan
    return Xs[order].astype(float).to_numpy()


def _load_month(run: Path):
    """(frame affettato/ordinato, trades del ledger certificato) di un run."""
    from sweep_atr_params_mgc import month_window, load_oos_frame
    start, end = month_window(run.name)
    df, _src = load_oos_frame(run)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True).dt.tz_localize(None)
    df = df.sort_values("timestamp").reset_index(drop=True)
    df = df[(df["timestamp"] >= pd.Timestamp(start))
            & (df["timestamp"] < pd.Timestamp(end))].reset_index(drop=True)
    tr = json.loads((run / "oos" / "trades.json").read_text())
    tr = tr if isinstance(tr, list) else tr.get("trades", tr)
    return df, list(tr)


def _trade_features(df: pd.DataFrame, trades: list[dict],
                    features: list[str] | None = None) -> pd.DataFrame:
    """Feature market-only al signal_bar per ogni trade (default MKT_FEATURES).

    `features` permette a esperimenti pre-registrati (es. M.4 DXY) di estendere
    il set: le colonne devono già stare nel frame. Default = comportamento
    invariato.
    """
    feats = features if features is not None else MKT_FEATURES
    rows = []
    for t in trades:
        sb = int(t["signal_bar"])
        et = pd.Timestamp(t["entry_time"])
        row = {"hour": et.hour, "dow": et.dayofweek,
               "side_num": 1 if str(t["side"]).upper() in ("BUY", "LONG") else 0,
               "pnl": float(t.get("pnl_pct_net", 0.0))}
        for c in feats:
            row[c] = float(df.at[sb, c]) if c in df.columns else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def run_train_mode(asset: str, train_id: str, dry: bool) -> int:
    """Promozione: allena i 5 modelli sui mesi < M, scora i segnali del run M."""
    import lightgbm as lgb
    from sweep_atr_params_mgc import runs_root
    root = runs_root(asset)
    target_run = root / train_id
    if not target_run.is_dir():
        raise SystemExit(f"run assente: {target_run}")
    prior = sorted(d for d in root.glob("train_*")
                   if d.name < train_id and (d / "oos" / "trades.json").exists())
    if len(prior) < 3:
        # warmup WF (stessa semantica dell'ingest MGC sui primi mesi): stato
        # con soglia NULL = regola dichiaratamente inattiva, nessun modello.
        state = {
            "asset": asset, "train_id": train_id,
            "rule": "p_bigwin <= threshold_q30 -> time_stop_override = k_bars",
            "quantile": Q, "k_bars": K_BARS, "seeds": list(SEEDS),
            "threshold_q30": None,
            "threshold_universe": "warmup WF (<3 mesi di ledger)",
            "p_by_signal": {}, "n_signals": 0,
            "p_pending_regeneration": False,
            "source": f"train mode warmup ({len(prior)} mesi prior)",
            "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        out = target_run / "calibration" / "x3_state.json"
        if not dry:
            out.parent.mkdir(parents=True, exist_ok=True)
            tmp = out.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(state, indent=1))
            tmp.replace(out)
        print(f"{train_id}: warmup WF ({len(prior)} mesi) → soglia null, "
              f"regola inattiva → {out.relative_to(ROOT)}"
              f"{' [dry-run]' if dry else ''}")
        return 0

    parts = []
    for run in prior:
        df, trades = _load_month(run)
        f = _trade_features(df, trades)
        f["month"] = run.name[6:12]
        parts.append(f)
        print(f"  train ← {run.name[6:12]}: {len(f)} trade", flush=True)
    tr = pd.concat(parts, ignore_index=True)
    q90 = tr.groupby("month").pnl.transform(lambda s: s.quantile(0.9))
    y = (tr.pnl >= q90).astype(int).to_numpy()
    X = tr[MKT_ORDER].astype(float)

    models = []
    for seed in SEEDS:
        m = lgb.LGBMClassifier(random_state=seed, **LGB_PARAMS)
        m.fit(X, y)
        models.append(m)

    # soglie = quantili dei p dei TRADE del mese precedente, dal SUO x3_state
    # (causale). I quantili vengono dal CONFIG del run (exit_rules.x3_tiers,
    # mandato 2026-07-31: escalation = logica unica); senza tiers → [Q] legacy.
    run_cfg = json.loads((target_run / "config" / "global_config.json").read_text())
    tiers_cfg = ((run_cfg.get("exit_rules") or {}).get("x3_tiers")) or [[Q, K_BARS]]
    quantiles = sorted(float(q) for q, _k in tiers_cfg)
    prev_run = prior[-1]
    prev_state_p = json.loads(
        (prev_run / "calibration" / "x3_state.json").read_text())["p_by_signal"]
    prev_df, prev_trades = _load_month(prev_run)
    keys = [pd.Timestamp(prev_df.at[int(t["signal_bar"]), "timestamp"])
            .strftime("%Y-%m-%d %H:%M") for t in prev_trades]
    prev_p = [prev_state_p[k] for k in keys if k in prev_state_p]
    if len(prev_p) < 30:
        # confine del warmup: il mese precedente non ha p (o troppo pochi) →
        # soglie NULL per QUESTO run (regola inattiva), ma modelli e p dei
        # segnali si salvano comunque: servono al run successivo.
        print(f"{train_id}: solo {len(prev_p)} p dal mese precedente (<30) → "
              f"soglie null (warmup boundary), modelli e p salvati")
        tier_thr = {f"{q:.2f}": None for q in quantiles}
        thr = None
    else:
        arr = np.asarray(prev_p, dtype=float)
        tier_thr = {f"{q:.2f}": float(np.quantile(arr, q)) for q in quantiles}
        thr = tier_thr.get(f"{Q:.2f}", float(np.quantile(arr, Q)))

    # scoring dei segnali del run M (se il frame esiste già)
    pmap, n_sig = {}, 0
    has_frame = ((target_run / "oos" / "gold_data_oos_upto_now.csv").exists()
                 or (target_run / "oos" / "gold_data_oos_upto_now.zip").exists())
    if has_frame:
        df_m, _ = _load_month(target_run)
        sig = df_m[pd.to_numeric(df_m.get("signal"), errors="coerce")
                   .fillna(0) != 0]
        n_sig = len(sig)
        if n_sig:
            Xs = build_signal_matrix(sig, MKT_ORDER)
            p = np.mean([m.predict_proba(Xs)[:, 1] for m in models], axis=0)
            pmap = dict(zip(sig["timestamp"].dt.strftime("%Y-%m-%d %H:%M"),
                            [float(x) for x in p]))

    state = {
        "asset": asset, "train_id": train_id,
        "rule": "p_bigwin <= soglia del PRIMO tier (q crescente) -> "
                "time_stop_override = K del tier",
        "quantile": Q, "k_bars": K_BARS, "seeds": list(SEEDS),
        "threshold_q30": thr,
        "tier_thresholds": tier_thr,
        "tiers_config": tiers_cfg,
        "threshold_universe": "ledger certificato della catena (causale, mese prec.)",
        "p_by_signal": pmap, "n_signals": n_sig,
        "feature_order": MKT_ORDER, "lgb_params": LGB_PARAMS,
        "trained_on_months": [r.name[6:12] for r in prior],
        "p_pending_regeneration": not has_frame,
        "source": "train mode (promozione, per-asset)",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    out = target_run / "calibration" / "x3_state.json"
    if not dry:
        out.parent.mkdir(parents=True, exist_ok=True)
        mdir = target_run / "calibration" / "x3_models"
        mdir.mkdir(exist_ok=True)
        for seed, m in zip(SEEDS, models):
            (mdir / f"seed_{seed}.txt").write_text(m.booster_.model_to_string())
        tmp = out.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(state, indent=1))
        tmp.replace(out)
    print(f"{train_id}: thr={'—' if thr is None else format(thr, '.6f')} · "
          f"p per {len(pmap)}/{n_sig} segnali · "
          f"modelli {len(models)} → {out.relative_to(ROOT)}"
          f"{' [dry-run]' if dry else ''}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--mode", choices=("train", "ingest"), default="train",
                    help="train (UNICA modalità): allena i modelli dal ledger "
                         "certificato della catena, per-asset. 'ingest' è "
                         "DEPRECATO (2026-07-31): la SSOT sono i certificati.")
    ap.add_argument("--train-id", default=None,
                    help="il run da congelare (richiesto)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.mode == "ingest":
        raise SystemExit(
            "DEPRECATO (2026-07-31, mandato escalation): la modalità ingest "
            "ancorava gli stati alla SSOT di ricerca pre-catena. La strada "
            "unica è --mode train (interlacciata: scripts/"
            "rebuild_chain_interleaved.py per lo storico). Rollback = git.")

    from algorithm.assets.asset_config import load_asset_config
    from algorithm.storage.artifact_resolver import set_active_runs_root
    if args.asset != "gold":
        acfg = load_asset_config(args.asset)
        set_active_runs_root((acfg.get("paths") or {}).get("runs_root"))

    if not args.train_id:
        raise SystemExit("--train-id richiesto")
    return run_train_mode(args.asset, args.train_id, args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
