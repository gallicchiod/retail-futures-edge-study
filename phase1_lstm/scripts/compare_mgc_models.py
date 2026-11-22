#!/usr/bin/env python
"""M4-bis — confronto fra modelli MGC con una metrica comparabile fra target diversi.

L'accuratezza di validazione NON serve a confrontare N=35 con N=60: sono target diversi,
e un target piu' facile alza l'accuratezza senza valere di piu'. Serve una metrica che
misuri la stessa cosa per entrambi, e che sia quella che il sistema monetizza:

  quanto si muove il prezzo sulle barre che il modello seleziona, contro tutte le barre.

Probabilita' di pivot = 1 - P(tier=0) dalla testa qualita': tier 0 e' la classe esplicita
"nessun pivot nella finestra", quindi il suo complemento e' la presenza di pivot. E' la
derivazione documentata nel modulo di masking del progetto.

Uso:
    venv/bin/python scripts/compare_mgc_models.py \\
        --models model_A_baseline model_C_N60 --train-id train_20250801_000000
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "storage/runs_gold_mgc"
SEQ_LEN = 60
HORIZONS = (35, 60)
TOP_K = (2, 5, 10, 20)


def load_whitelist() -> list[str]:
    w = json.loads((ROOT / "config/lstm_feature_whitelist.json").read_text())
    return w if isinstance(w, list) else w.get("features", w.get("whitelist", []))


def fit_scaler(train_run: str, feats: list[str]):
    """Rifitta lo scaler come fa il generatore: MinMaxScaler sui dati del run.

    Lo scaler non e' persistito nel model dir (i .pkl contengono solo i nomi delle
    feature), quindi va ricostruito. Essendo lo STESSO per tutti i modelli confrontati,
    il confronto resta equo anche se non e' bit-identico a quello del training.
    """
    from sklearn.preprocessing import MinMaxScaler
    want = set(feats) | {"timestamp"}
    tr = pd.read_csv(RUNS / train_run / "2_features.csv",
                     usecols=lambda c: c in want, low_memory=False)
    x = tr[feats].to_numpy(dtype=np.float32)
    x = x[np.isfinite(x).all(axis=1)]
    sc = MinMaxScaler()
    sc.fit(x)
    return sc


def build_sequences(df: pd.DataFrame, feats: list[str], scaler) -> tuple[np.ndarray, np.ndarray]:
    """Finestre di 60 barre, allineate all'ULTIMA barra di ciascuna (causale)."""
    x = df[feats].to_numpy(dtype=np.float32)
    ok = np.isfinite(x).all(axis=1)
    x = np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0)
    if scaler is not None:
        x = np.clip(scaler.transform(x), 0.0, 1.0).astype(np.float32)
    n = len(df)
    idx = np.arange(SEQ_LEN - 1, n)
    idx = idx[ok[idx]]
    seq = np.lib.stride_tricks.sliding_window_view(x, (SEQ_LEN, x.shape[1]))[:, 0]
    seq = seq[idx - (SEQ_LEN - 1)]
    return seq.astype(np.float32), idx


def main() -> int:
    import os
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
    import tensorflow as tf

    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--train-id", default="train_20250801_000000")
    ap.add_argument("--oos-run", default="train_20250901_000000")
    ap.add_argument("--oos-month", default="2025-08")
    args = ap.parse_args()

    feats = load_whitelist()
    scaler = fit_scaler(args.train_id, feats)
    want = set(feats) | {"timestamp", "close"}
    df = pd.read_csv(RUNS / args.oos_run / "2_features.csv",
                     usecols=lambda c: c in want, low_memory=False)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    df = df.dropna(subset=["timestamp"]).sort_values("timestamp").reset_index(drop=True)
    o0 = pd.Timestamp(f"{args.oos_month}-01", tz="UTC")
    o1 = o0 + pd.offsets.MonthBegin(1)
    # si tiene un margine di 60 barre prima del mese, per poter formare le finestre
    m = (df["timestamp"] >= o0 - pd.Timedelta(minutes=SEQ_LEN * 2)) & (df["timestamp"] < o1)
    df = df[m].reset_index(drop=True)
    in_month = (df["timestamp"] >= o0).to_numpy()
    close = pd.to_numeric(df["close"], errors="coerce")

    print(f"mese OOS {args.oos_month}: {int(in_month.sum()):,} barre\n")
    print(f"{'modello':22}{'orizzonte':>11}{'top-K':>8}{'|mossa| sel':>14}"
          f"{'|mossa| tutte':>15}{'rapporto':>11}")
    print("-" * 82)

    results = {}
    for name in args.models:
        mdir = RUNS / args.train_id / name
        kpath = mdir / "lstm_model.keras"
        if not kpath.exists():
            print(f"{name}: modello assente")
            continue
        model = tf.keras.models.load_model(kpath, compile=False)

        seq, idx = build_sequences(df, feats, scaler)
        preds = model.predict(seq, batch_size=1024, verbose=0)
        out_names = list(getattr(model, "output_names", []))
        qi = out_names.index("pivot_quality_tier") if "pivot_quality_tier" in out_names else 0
        tier = np.asarray(preds[qi] if isinstance(preds, list) else preds)
        p_piv = 1.0 - tier[:, 0]

        keep = in_month[idx]
        p_piv, idx_m = p_piv[keep], idx[keep]
        results[name] = {}
        for h in HORIZONS:
            fwd = ((close.shift(-h) / close - 1.0).abs() * 100.0).to_numpy()[idx_m]
            good = np.isfinite(fwd)
            pv, fv = p_piv[good], fwd[good]
            if len(fv) < 200:
                continue
            move_all = float(np.mean(fv))
            for k in TOP_K:
                thr = np.percentile(pv, 100 - k)
                sel = pv >= thr
                move_sel = float(np.mean(fv[sel]))
                ratio = move_sel / move_all if move_all else float("nan")
                results[name][f"h{h}_k{k}"] = round(ratio, 4)
                print(f"{name:22}{h:>11}{k:>7}%{move_sel:>13.4f}%"
                      f"{move_all:>14.4f}%{ratio:>10.4f}x")
        print("-" * 82)

    if len(results) >= 2:
        a, b = args.models[0], args.models[1]
        if a in results and b in results:
            print(f"\nCONFRONTO {b} contro {a} (rapporto piu' alto = meglio)")
            wins = 0
            keys = sorted(set(results[a]) & set(results[b]))
            for k in keys:
                d = results[b][k] - results[a][k]
                wins += d > 0
                print(f"   {k:12} {results[a][k]:.4f}x -> {results[b][k]:.4f}x   {d:+.4f}")
            print(f"\n   {b} vince in {wins}/{len(keys)} celle")

    out = ROOT / "storage/research/m4bis/model_comparison.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2))
    print(f"\nscritto: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
