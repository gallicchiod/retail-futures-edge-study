#!/usr/bin/env python
"""M4-bis Passo 1/2 — i target sono estraibili dalle feature, su barre MGC reali?

Ripete la disciplina di `direction_extractability.py` sui dati IBKR/MGC, con due
differenze necessarie:

  * i run MGC non hanno ancora un modello allenato, quindi non esiste un frame OOS
    con `lstm_direction_pred`: si misura l'ESTRAIBILITA' dalle feature, non la
    chiamata di una testa;
  * ogni run copre una finestra mobile che termina al proprio taglio, quindi il mese
    OOS di un run sta nel file del run successivo. Le finestre sono costruite a
    coppie consecutive e il non-sovrapporsi e' asserito, non sperato.

Disciplina invariata rispetto allo script spot:
  * train rigorosamente prima dell'OOS (errore duro se le finestre si toccano);
  * campionamento indipendente: 1 barra ogni h, perche' le finestre forward
    sovrapposte gonfiano la significativita';
  * null a target permutato in ogni cella — mai il confronto con zero;
  * baseline di maggioranza accanto all'accuratezza.

Riferimento onesto da battere (M1BIS_CORRECTION_20260726): AUC ~ 0,545 a h=10.
Il "63,3%" e' RITIRATO: era l'artefatto delle barre fabbricate del frame spot.

Uso::

    venv/bin/python scripts/target_extractability_mgc.py --h 10
    venv/bin/python scripts/target_extractability_mgc.py --h 10 --orderflow
    venv/bin/python scripts/target_extractability_mgc.py --target timing --h 10
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

LOG = logging.getLogger("dir_extract_mgc")
ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "storage/runs_gold_mgc"
WHITELIST = ROOT / "config/lstm_feature_whitelist.json"
SEED = 20260727

# 13 run, in ordine: la coppia (i, i+1) misura il mese OOS che si apre al taglio di i.
RUN_SEQUENCE = [
    "train_20250701_000000", "train_20250801_000000", "train_20250901_000000",
    "train_20251001_000000", "train_20251101_000000", "train_20251201_000000",
    "train_20260101_000000", "train_20260201_000000", "train_20260301_000000",
    "train_20260401_000000", "train_20260501_000000", "train_20260601_000000",
    "train_20260701_000000",
]

# Feature di flusso ordini rese possibili dai dati IBKR (Passo 2 del mandato).
# Costruite in modo causale e scale-free: nessuna usa informazione futura.
ORDERFLOW = ["bar_count_rel_log", "avg_trade_size_rel_log", "close_wap_dist_pct"]


def load_whitelist() -> list[str]:
    """Le 34 feature curate. File assente = errore duro (drift 34->86)."""
    if not WHITELIST.exists():
        raise FileNotFoundError(f"manca {WHITELIST} — rifiuto di girare con feature implicite")
    raw = json.loads(WHITELIST.read_text())
    feats = raw if isinstance(raw, list) else raw.get("features") or raw.get("whitelist")
    if not feats:
        raise ValueError(f"nessuna lista di feature in {WHITELIST}")
    return list(feats)


def add_orderflow(df: pd.DataFrame, window: int = 240) -> pd.DataFrame:
    """Aggiunge le feature di flusso ordini, causali e scale-free.

    Args:
        df:     frame con volume, bar_count, wap, close.
        window: finestra della mediana mobile (240 barre = 4 ore), solo passato.

    Returns:
        Il frame con le colonne di ORDERFLOW aggiunte.
    """
    out = df.copy()
    bc = pd.to_numeric(out.get("bar_count"), errors="coerce")
    vol = pd.to_numeric(out.get("volume"), errors="coerce")
    wap = pd.to_numeric(out.get("wap"), errors="coerce")
    close = pd.to_numeric(out.get("close"), errors="coerce")

    # shift(1): la mediana di riferimento non include la barra corrente.
    bc_ref = bc.rolling(window, min_periods=30).median().shift(1)
    out["bar_count_rel_log"] = np.log1p(bc / bc_ref.replace(0, np.nan))

    ats = vol / bc.replace(0, np.nan)
    ats_ref = ats.rolling(window, min_periods=30).median().shift(1)
    out["avg_trade_size_rel_log"] = np.log1p(ats / ats_ref.replace(0, np.nan))

    # Pressione compratori/venditori: dove chiude la barra rispetto al prezzo medio
    # ponderato per volume dentro la barra stessa.
    out["close_wap_dist_pct"] = (close - wap) / close.replace(0, np.nan) * 100.0
    return out


TIMING_COL = "pivot_within_N_binary"
SIDE_COLS = ("direction_mask", "direction_buy", "direction_sell")


def _prep(df: pd.DataFrame, feats: list[str], h: int,
          target: str = "direction") -> tuple[np.ndarray, np.ndarray, pd.Series]:
    """Campioni indipendenti: X, y, e i loro timestamp.

    target='direction':  y = segno del ritorno forward a h (la testa cieca).
    target='timing':     y = pivot_within_N_binary (la testa che il sistema monetizza).
    target='pivot_side': y = buy(1) vs sell(0) SOLO sulle righe di direction_mask.
                         E' la domanda che la testa di produzione risponde davvero:
                         non "dove va il prezzo" ma "questo pivot e' un minimo o un
                         massimo". Niente sottocampionamento a passo h: i pivot sono
                         gia' radi e mutuamente esclusivi dentro la maschera.
    """
    df = df.sort_values("timestamp").reset_index(drop=True)
    x = df[feats].to_numpy(dtype=np.float32)
    finite = np.isfinite(x).all(axis=1)

    if target == "pivot_side":
        m = pd.to_numeric(df["direction_mask"], errors="coerce").fillna(0).to_numpy() > 0.5
        buy = pd.to_numeric(df["direction_buy"], errors="coerce").fillna(0).to_numpy() > 0.5
        sell = pd.to_numeric(df["direction_sell"], errors="coerce").fillna(0).to_numpy() > 0.5
        good = finite & m & (buy ^ sell)
        idx = np.where(good)[0]
        return x[idx], buy[idx].astype(int), df["timestamp"].iloc[idx]

    if target == "timing":
        y_raw = pd.to_numeric(df[TIMING_COL], errors="coerce")
        good = finite & y_raw.notna().to_numpy()
        idx = np.where(good)[0][::h]
        return x[idx], (y_raw.to_numpy()[idx] > 0.5).astype(int), df["timestamp"].iloc[idx]

    close = pd.to_numeric(df["close"], errors="coerce")
    fwd = close.shift(-h) / close - 1.0
    good = finite & fwd.notna().to_numpy() & (fwd != 0).to_numpy()
    idx = np.where(good)[0][::h]                      # 1 campione ogni h barre
    return x[idx], (fwd.to_numpy()[idx] > 0).astype(int), df["timestamp"].iloc[idx]


def _fit_eval(x_tr: np.ndarray, y_tr: np.ndarray, x_te: np.ndarray, y_te: np.ndarray,
              shuffle: bool = False) -> dict[str, Any]:
    """Logistica standardizzata; con shuffle=True fornisce il null a target permutato."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    y = y_tr.copy()
    if shuffle:
        y = np.random.default_rng(SEED).permutation(y)
    pipe = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=3000, class_weight="balanced", random_state=SEED),
    )
    pipe.fit(x_tr, y)
    p = pipe.predict_proba(x_te)[:, 1]
    acc = float(((p >= 0.5).astype(int) == y_te).mean())
    maj = float(max(y_te.mean(), 1 - y_te.mean()))
    auc = float(roc_auc_score(y_te, p)) if len(np.unique(y_te)) > 1 else float("nan")
    return {"n": int(len(y_te)), "accuracy": round(acc, 4), "majority": round(maj, 4),
            "lift": round(acc - maj, 4), "auc": round(auc, 4)}


def _read(run: str, cols: set[str], with_timing: bool = False,
          with_side: bool = False) -> pd.DataFrame:
    """Legge le feature del run; se richiesto unisce i target dalle label."""
    path = RUNS / run / "2_features.csv"
    if not path.exists():
        raise FileNotFoundError(f"manca {path}")
    df = pd.read_csv(path, usecols=lambda c: c in cols, low_memory=False)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    df = df.dropna(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)

    if with_timing or with_side:
        lab_path = RUNS / run / "3_labels.csv"
        if not lab_path.exists():
            raise FileNotFoundError(f"manca {lab_path} — i target vivono nelle label")
        want_lab = {"timestamp"}
        if with_timing:
            want_lab.add(TIMING_COL)
        if with_side:
            want_lab.update(SIDE_COLS)
        lab = pd.read_csv(lab_path, usecols=lambda c: c in want_lab, low_memory=False)
        lab["timestamp"] = pd.to_datetime(lab["timestamp"], utc=True, errors="coerce")
        lab = lab.dropna(subset=["timestamp"])
        before = len(df)
        df = df.merge(lab, on="timestamp", how="inner")
        if len(df) < before * 0.95:
            raise RuntimeError(
                f"{run}: join feature/label ha perso {before - len(df)} righe su {before} — "
                "frame disallineati, mi rifiuto di misurare")
    return df


def measure_pair(run_tr: str, run_te: str, feats: list[str], h: int,
                 orderflow: bool, target: str = "direction") -> Optional[dict[str, Any]]:
    """Allena sul run `run_tr` e misura sul mese OOS che si apre al suo taglio."""
    need = set(feats) | {"timestamp", "close"}
    if orderflow:
        need |= {"volume", "bar_count", "wap"}
    with_timing = (target == "timing")
    with_side = (target == "pivot_side")

    tr = _read(run_tr, need, with_timing, with_side)
    te_full = _read(run_te, need, with_timing, with_side)

    if orderflow:
        tr = add_orderflow(tr)
        te_full = add_orderflow(te_full)

    # Il mese OOS e' quello nominato dal train_id (train_YYYYMM..): deterministico.
    # Derivarlo dall'ultima barra sbaglia quando il mese chiude in anticipo (DST,
    # chiusure anticipate): il taglio puo' cadere alle 20:59 del giorno prima.
    stamp = run_tr.split("_")[1]
    oos_start = pd.Timestamp(f"{stamp[:4]}-{stamp[4:6]}-01", tz="UTC")
    oos_end = oos_start + pd.offsets.MonthBegin(1)
    te = te_full[(te_full["timestamp"] >= oos_start) & (te_full["timestamp"] < oos_end)]
    if te.empty:
        LOG.warning("SCARTO %s — nessuna barra OOS in [%s, %s)", run_tr, oos_start, oos_end)
        return None

    # Guard anti-leakage: il train deve chiudersi prima che l'OOS si apra.
    if tr["timestamp"].max() >= te["timestamp"].min():
        raise RuntimeError(
            f"{run_tr}: il train finisce {tr['timestamp'].max()} ma l'OOS inizia "
            f"{te['timestamp'].min()} — finestre sovrapposte, mi rifiuto di misurare")

    missing = [c for c in feats if c not in tr.columns or c not in te.columns]
    if missing:
        LOG.warning("SCARTO %s — feature mancanti %s", run_tr, missing[:5])
        return None

    x_tr, y_tr, _ = _prep(tr, feats, h, target)
    x_te, y_te, ts_te = _prep(te, feats, h, target)
    min_tr, min_te = (200, 40) if target == "pivot_side" else (500, 100)
    if len(y_tr) < min_tr or len(y_te) < min_te:
        LOG.warning("SCARTO %s — troppi pochi campioni indipendenti (train=%d test=%d)",
                    run_tr, len(y_tr), len(y_te))
        return None

    return {
        "train_run": run_tr,
        "oos_month": str(oos_start.date())[:7],
        "target": target,
        "h": h,
        "n_features": len(feats),
        "train_samples": int(len(y_tr)),
        "oos_window": [str(ts_te.iloc[0]), str(ts_te.iloc[-1])],
        "logistic": _fit_eval(x_tr, y_tr, x_te, y_te),
        "shuffled": _fit_eval(x_tr, y_tr, x_te, y_te, shuffle=True),
    }


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser(
        description="La direzione e' estraibile dalle feature su barre MGC reali? (M4-bis)")
    ap.add_argument("--h", type=int, default=10, help="orizzonte in barre")
    ap.add_argument("--orderflow", action="store_true",
                    help="aggiunge le feature di flusso ordini IBKR (Passo 2)")
    ap.add_argument("--target", choices=("direction", "timing", "pivot_side"),
                    default="direction",
                    help="direction=segno forward; timing=pivot_within_N; "
                         "pivot_side=buy vs sell sui soli pivot")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    feats = load_whitelist()
    if args.orderflow:
        feats = feats + ORDERFLOW

    rows: list[dict[str, Any]] = []
    for run_tr, run_te in zip(RUN_SEQUENCE, RUN_SEQUENCE[1:]):
        try:
            r = measure_pair(run_tr, run_te, feats, args.h, args.orderflow, args.target)
        except FileNotFoundError as e:
            LOG.warning("SCARTO %s — %s", run_tr, e)
            continue
        if r:
            rows.append(r)
            lg, sh = r["logistic"], r["shuffled"]
            LOG.info("%s  OOS %s  n=%-5d  AUC=%.4f (null %.4f)  acc=%.4f  maj=%.4f  lift=%+.4f",
                     run_tr[:14], r["oos_month"], lg["n"], lg["auc"], sh["auc"],
                     lg["accuracy"], lg["majority"], lg["lift"])

    if not rows:
        LOG.error("nessuna finestra misurabile")
        return 1

    aucs = [r["logistic"]["auc"] for r in rows if np.isfinite(r["logistic"]["auc"])]
    nulls = [r["shuffled"]["auc"] for r in rows if np.isfinite(r["shuffled"]["auc"])]
    lifts = [r["logistic"]["lift"] for r in rows]
    beat = sum(1 for r in rows if r["logistic"]["auc"] > r["shuffled"]["auc"])

    summary = {
        "target": args.target,
        "h": args.h,
        "orderflow": bool(args.orderflow),
        "n_features": len(feats),
        "windows": len(rows),
        "auc_median": round(float(np.median(aucs)), 4),
        "auc_null_median": round(float(np.median(nulls)), 4),
        "lift_median": round(float(np.median(lifts)), 4),
        "windows_above_null": f"{beat}/{len(rows)}",
        "windows_auc_above_0.545": f"{sum(1 for a in aucs if a > 0.545)}/{len(aucs)}",
        "reference_honest_auc": 0.545,
    }
    print()
    print("=" * 72)
    print(f"RIEPILOGO  target={args.target}  h={args.h}  feature={len(feats)}  "
          f"orderflow={args.orderflow}")
    print("=" * 72)
    for k, v in summary.items():
        print(f"  {k:<26} {v}")

    out = args.out or (f"storage/research/m4bis/extractability_mgc_{args.target}"
                       f"_h{args.h}{'_orderflow' if args.orderflow else ''}.json")
    outp = ROOT / out
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps({"summary": summary, "windows": rows}, indent=2))
    print(f"\nscritto: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
