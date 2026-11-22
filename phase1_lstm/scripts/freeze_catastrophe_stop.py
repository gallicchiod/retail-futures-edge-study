#!/usr/bin/env python
"""Stadio CATASTROPHE-STOP — deriva, salva e verifica lo stop di protezione.

Richiesta utente 2026-07-31: uno stop hard PIÙ LARGO di ogni logica di
sistema, garantito dallo storico («mai un valore oltre quello») con margine
sensato (scelto: 40%), salvato dalla pipeline e applicabile dal live.

DERIVAZIONE (per-asset, su TUTTO lo storico certificato):
    per ogni trade: MAE_atr = massima escursione avversa fra entry ed exit,
    normalizzata sull'ATR del bar del segnale (la stessa unità del motore);
    level_atr = max(MAE_atr storico) × (1 + margin).

INVARIANTE (il senso dello stadio): NESSUN trade dello storico ha mai
superato level_atr — per costruzione alla derivazione, e RIVERIFICATO a
ogni promozione contro i certificati correnti (preflight): se un mese
nuovo produce una MAE oltre il livello congelato → FAIL rumoroso, il
livello va ri-derivato (la storia è cambiata).

Artefatto: <runs_root>/catastrophe_stop.json
Applicazione live: prezzo = entry ∓ level_atr × ATR(segnale) — annotato
per ogni posizione; l'ordine broker è opzionale (gap/disconnect protection).

Uso:
    venv/bin/python scripts/freeze_catastrophe_stop.py --asset gold_mgc
    venv/bin/python scripts/freeze_catastrophe_stop.py --asset btc --verify-only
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

DEFAULT_MARGIN = 0.40


def trade_mae_atr(df: pd.DataFrame, trades: list[dict]) -> list[float]:
    """MAE in unità ATR per ogni trade (stessa normalizzazione del motore)."""
    lo = pd.to_numeric(df["low"], errors="coerce").to_numpy()
    hi = pd.to_numeric(df["high"], errors="coerce").to_numpy()
    # use_atr con la STESSA derivazione del motore (canonical_replay:411):
    # atr_pct/100 × close se presente, altrimenti atr.
    if "use_atr" in df.columns:
        atr = pd.to_numeric(df["use_atr"], errors="coerce").to_numpy()
    elif "atr_pct" in df.columns and "close" in df.columns:
        atr = (pd.to_numeric(df["atr_pct"], errors="coerce").fillna(0.0) / 100.0
               * pd.to_numeric(df["close"], errors="coerce").fillna(0.0)).to_numpy()
    elif "atr" in df.columns:
        atr = pd.to_numeric(df["atr"], errors="coerce").to_numpy()
    else:
        raise SystemExit("frame senza use_atr/atr_pct/atr — stop.")
    out = []
    for t in trades:
        eb, xb = int(t["entry_bar"]), int(t.get("exit_bar", t["entry_bar"]))
        sb = int(t.get("signal_bar", eb))
        entry = float(t["entry_price"])
        a = float(atr[sb])
        if not np.isfinite(a) or a <= 0:
            raise SystemExit(f"ATR non valido al signal_bar {sb} — stop.")
        seg_lo = float(np.nanmin(lo[eb:xb + 1]))
        seg_hi = float(np.nanmax(hi[eb:xb + 1]))
        side = str(t.get("side", "")).upper()
        adverse = (entry - seg_lo) if side in ("BUY", "LONG") else (seg_hi - entry)
        out.append(max(0.0, adverse) / a)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asset", required=True)
    ap.add_argument("--margin", type=float, default=DEFAULT_MARGIN)
    ap.add_argument("--verify-only", action="store_true",
                    help="non riscrive: verifica l'invariante del livello "
                         "congelato contro i certificati correnti")
    args = ap.parse_args()

    if args.asset != "gold":
        from algorithm.assets.asset_config import load_asset_config
        from algorithm.storage.artifact_resolver import set_active_runs_root
        acfg = load_asset_config(args.asset)
        set_active_runs_root((acfg.get("paths") or {}).get("runs_root"))
    from sweep_atr_params_mgc import runs_root, month_window, load_oos_frame

    root = runs_root(args.asset)
    all_mae, per_run_max = [], {}
    run_payloads = []   # (path, payload_dict, atr_sb per trade) per annotare dopo
    for run in sorted(root.glob("train_*")):
        tr_p = run / "oos" / "trades.json"
        has_frame = ((run / "oos" / "gold_data_oos_upto_now.csv").exists()
                     or (run / "oos" / "gold_data_oos_upto_now.zip").exists())
        if not tr_p.exists() or not has_frame:
            continue
        d = json.loads(tr_p.read_text())
        trades = d.get("trades", d) if isinstance(d, dict) else d
        start, end = month_window(run.name)
        df, _src = load_oos_frame(run)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True).dt.tz_localize(None)
        df = df.sort_values("timestamp").reset_index(drop=True)
        df = df[(df["timestamp"] >= pd.Timestamp(start))
                & (df["timestamp"] < pd.Timestamp(end))].reset_index(drop=True)
        m = trade_mae_atr(df, trades)
        all_mae += m
        per_run_max[run.name[6:12]] = round(float(max(m)), 3) if m else 0.0
        # ATR del signal_bar per l'annotazione del prezzo-stop (post-livello)
        atr_col = ("use_atr" if "use_atr" in df.columns else None)
        if atr_col is None and "atr_pct" in df.columns and "close" in df.columns:
            df["_cs_atr"] = (pd.to_numeric(df["atr_pct"], errors="coerce")
                             .fillna(0.0) / 100.0
                             * pd.to_numeric(df["close"], errors="coerce")
                             .fillna(0.0))
            atr_col = "_cs_atr"
        elif atr_col is None:
            atr_col = "atr"
        atr_sb = [float(pd.to_numeric(df.at[int(t.get("signal_bar",
                        t["entry_bar"])), atr_col]))
                  for t in trades]
        run_payloads.append((tr_p, d, trades, atr_sb))
        print(f"{run.name[6:12]}: {len(m)} trade · MAE max {max(m):.2f} ATR",
              flush=True)

    if not all_mae:
        raise SystemExit("nessun trade certificato con frame — stop.")
    arr = np.asarray(all_mae)
    hist_max = float(arr.max())
    level = hist_max * (1.0 + args.margin)
    out = root / "catastrophe_stop.json"

    print(f"\nMAE storico ({len(arr)} trade): p99 {np.quantile(arr, .99):.2f} · "
          f"p99,9 {np.quantile(arr, .999):.2f} · MAX {hist_max:.2f} ATR")
    if args.verify_only:
        if not out.exists():
            raise SystemExit("artefatto assente — derivare prima (senza "
                             "--verify-only). Niente stop non derivato.")
        st = json.loads(out.read_text())
        frozen = float(st["level_atr"])
        breach = hist_max >= frozen
        print(f"INVARIANTE: MAE max storico {hist_max:.2f} "
              f"{'≥' if breach else '<'} livello congelato {frozen:.2f} ATR → "
              f"{'❌ VIOLATO — ri-derivare il livello' if breach else '✅ OK'}")
        return 2 if breach else 0

    state = {
        "asset": args.asset, "level_atr": round(level, 3),
        "hist_max_mae_atr": round(hist_max, 3), "margin": args.margin,
        "n_trades": int(len(arr)),
        "p99_atr": round(float(np.quantile(arr, .99)), 3),
        "p999_atr": round(float(np.quantile(arr, .999)), 3),
        "per_run_max": per_run_max,
        "application": "stop price = entry -/+ level_atr * use_atr(signal_bar) "
                       "(BUY/SELL); protezione gap/disconnect, MAI logica",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, indent=1))
    tmp.replace(out)
    print(f"LIVELLO CATASTROFICO: {level:.2f} ATR (max {hist_max:.2f} × "
          f"{1+args.margin:.1f}) → {out.relative_to(ROOT)}")

    # ── ANNOTAZIONE dei certificati (la UI legge da qui, mai deriva) ─────
    # Additiva e idempotente: aggiunge catastrophe_stop_price per trade
    # (entry ∓ level × ATR del signal_bar) senza toccare pnl/chiavi.
    n_ann = 0
    for tr_p, d, trades, atr_sb in run_payloads:
        for t, a in zip(trades, atr_sb):
            entry = float(t["entry_price"])
            side = str(t.get("side", "")).upper()
            px = entry - level * a if side in ("BUY", "LONG") else entry + level * a
            t["catastrophe_stop_price"] = round(px, 6)
            t["catastrophe_stop_level_atr"] = round(level, 3)
            n_ann += 1
        if isinstance(d, dict):
            d["catastrophe_stop_level_atr"] = round(level, 3)
        tmp2 = tr_p.with_suffix(".json.tmp")
        tmp2.write_text(json.dumps(d, indent=1))
        tmp2.replace(tr_p)
    print(f"annotati {n_ann} trade nei certificati (catastrophe_stop_price)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
