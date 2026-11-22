#!/usr/bin/env python
"""M4-bis — ottimizzare l'UNICA testa verificata: il timing.

La direzione e' stata falsificata sei volte (docs/M4BIS_TARGET_VERDICT_20260727.md):
non e' utilizzabile al momento della decisione. Il timing invece regge (AUC 0,777, 9/9
finestre) ed e' cio' su cui il certificato 12/12 e' costruito. Quindi il "top" si cerca
qui.

Oggi il target e' `pivot_within_N` con `pivot_lookahead_bars = 35`, un valore che non
risulta mai messo alla prova. Questo script lo ricostruisce per N variabile a partire dai
pivot VERI (`label_numeric != 0`) e confronta tutte le scelte con lo stesso metro.

Due metriche, perche' una sola ingannerebbe:

  * AUC walk-forward per mese, contro null a target permutato — dice se il target e'
    imparabile;
  * ampiezza del movimento successivo sulle barre selezionate contro tutte le barre —
    dice se e' MONETIZZABILE. Un target facilissimo da predire ma che seleziona momenti
    piatti non serve a niente: e' la trappola del "numero giusto, paragone sbagliato".

Uso: venv/bin/python scripts/timing_target_sweep.py
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from target_extractability_mgc import RUNS, RUN_SEQUENCE, SEED, load_whitelist  # noqa: E402

LOG = logging.getLogger("timing_sweep")
ROOT = Path(__file__).resolve().parents[1]

N_GRID = (5, 10, 20, 35, 60, 90, 120)      # 35 = valore in produzione oggi
TOP_K = 10                                  # % di barre selezionate per la metrica utile
LAB_COLS = {"timestamp", "label_numeric", "pivot_within_N_binary"}


def _load(run: str, feats: list[str]) -> pd.DataFrame:
    want = set(feats) | {"timestamp", "close"}
    f = pd.read_csv(RUNS / run / "2_features.csv", usecols=lambda c: c in want,
                    low_memory=False)
    lab_path = RUNS / run / "3_labels.csv"
    if not lab_path.exists():
        raise FileNotFoundError(f"manca {lab_path}")
    lab = pd.read_csv(lab_path, usecols=lambda c: c in LAB_COLS, low_memory=False)
    for d in (f, lab):
        d["timestamp"] = pd.to_datetime(d["timestamp"], utc=True, errors="coerce")
    out = f.dropna(subset=["timestamp"]).merge(
        lab.dropna(subset=["timestamp"]), on="timestamp", how="inner")
    return out.sort_values("timestamp").reset_index(drop=True)


def _dist_to_next_pivot(df: pd.DataFrame) -> np.ndarray:
    """Barre mancanti al prossimo pivot vero. inf se non ne arrivano piu'."""
    is_piv = pd.to_numeric(df["label_numeric"], errors="coerce").fillna(0).to_numpy() != 0
    n = len(df)
    dist = np.full(n, np.inf)
    nxt = np.inf
    for i in range(n - 1, -1, -1):
        if is_piv[i]:
            nxt = 0.0
        elif np.isfinite(nxt):
            nxt += 1.0
        dist[i] = nxt
    return dist


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    feats = load_whitelist()
    acc: dict[int, list[dict]] = {n: [] for n in N_GRID}

    for run_tr, run_te in zip(RUN_SEQUENCE, RUN_SEQUENCE[1:]):
        try:
            tr = _load(run_tr, feats)
            te_all = _load(run_te, feats)
        except FileNotFoundError as e:
            LOG.warning("SCARTO %s — %s", run_tr, e)
            continue
        stamp = run_tr.split("_")[1]
        o0 = pd.Timestamp(f"{stamp[:4]}-{stamp[4:6]}-01", tz="UTC")
        te = te_all[(te_all["timestamp"] >= o0)
                    & (te_all["timestamp"] < o0 + pd.offsets.MonthBegin(1))]
        if te.empty:
            continue
        if tr["timestamp"].max() >= te["timestamp"].min():
            raise RuntimeError(f"{run_tr}: finestre sovrapposte")
        te = te.reset_index(drop=True)

        d_tr = _dist_to_next_pivot(tr)
        d_te = _dist_to_next_pivot(te)
        x_tr = tr[feats].to_numpy(dtype=np.float32)
        x_te = te[feats].to_numpy(dtype=np.float32)
        ok_tr = np.isfinite(x_tr).all(axis=1) & np.isfinite(d_tr)
        ok_te = np.isfinite(x_te).all(axis=1) & np.isfinite(d_te)
        close_te = pd.to_numeric(te["close"], errors="coerce")

        line = [str(o0.date())[:7]]
        for N in N_GRID:
            y_tr = (d_tr <= N).astype(int)
            y_te = (d_te <= N).astype(int)
            sel_tr = ok_tr & (np.arange(len(tr)) % 3 == 0)
            if sel_tr.sum() < 500 or len(np.unique(y_tr[sel_tr])) < 2:
                continue
            if ok_te.sum() < 200 or len(np.unique(y_te[ok_te])) < 2:
                continue

            pipe = make_pipeline(
                StandardScaler(),
                LogisticRegression(max_iter=3000, class_weight="balanced",
                                   random_state=SEED))
            pipe.fit(x_tr[sel_tr], y_tr[sel_tr])
            p = pipe.predict_proba(x_te[ok_te])[:, 1]
            auc = float(roc_auc_score(y_te[ok_te], p))

            rng = np.random.default_rng(SEED)
            pipe_n = make_pipeline(
                StandardScaler(),
                LogisticRegression(max_iter=3000, class_weight="balanced",
                                   random_state=SEED))
            pipe_n.fit(x_tr[sel_tr], rng.permutation(y_tr[sel_tr]))
            auc_null = float(roc_auc_score(y_te[ok_te], pipe_n.predict_proba(x_te[ok_te])[:, 1]))

            # Metrica utile: il movimento successivo sulle barre selezionate, contro
            # tutte le barre. Orizzonte = N, cioe' la finestra che il target promette.
            fwd_abs = ((close_te.shift(-N) / close_te - 1.0).abs() * 100.0).to_numpy()
            idx = np.where(ok_te)[0]
            valid = np.isfinite(fwd_abs[idx])
            if valid.sum() < 100:
                continue
            pv, fv = p[valid], fwd_abs[idx][valid]
            thr = np.percentile(pv, 100 - TOP_K)
            sel = pv >= thr
            move_sel = float(np.mean(fv[sel]))
            move_all = float(np.mean(fv))
            acc[N].append({
                "oos_month": str(o0.date())[:7], "auc": round(auc, 4),
                "auc_null": round(auc_null, 4),
                "positives_pct": round(float(100.0 * y_te[ok_te].mean()), 2),
                "move_sel_pct": round(move_sel, 5), "move_all_pct": round(move_all, 5),
                "move_ratio": round(move_sel / move_all if move_all else float("nan"), 4),
            })
            line.append(f"N{N}:AUC={auc:.3f}")
        LOG.info("  ".join(line))

    print()
    print("=" * 92)
    print("SWEEP DEL TARGET DI TIMING — quale orizzonte N e' il migliore?")
    print("=" * 92)
    print(f"{'N barre':>8}{'AUC med':>10}{'null':>8}{'mesi>null':>11}"
          f"{'% positivi':>12}{'movimento sel/tutti':>21}{'mesi>1':>9}")
    print("-" * 92)
    best = None
    for N in N_GRID:
        c = acc[N]
        if not c:
            continue
        aucs = [x["auc"] for x in c]
        ratios = [x["move_ratio"] for x in c]
        above = sum(1 for x in c if x["auc"] > x["auc_null"])
        r_above = sum(1 for r in ratios if r > 1.0)
        tag = "   <- produzione" if N == 35 else ""
        print(f"{N:>8}{float(np.median(aucs)):>10.4f}"
              f"{float(np.median([x['auc_null'] for x in c])):>8.4f}"
              f"{above:>8}/{len(c):<3}"
              f"{float(np.median([x['positives_pct'] for x in c])):>11.1f}%"
              f"{float(np.median(ratios)):>20.4f}x{r_above:>6}/{len(c):<3}{tag}")
        score = (float(np.median(ratios)), float(np.median(aucs)))
        if best is None or score > best[1]:
            best = (N, score)
    print("-" * 92)
    print("movimento sel/tutti = |ritorno| medio a N barre sulle barre selezionate (top")
    print(f"  {TOP_K}% per probabilita') diviso quello su tutte. >1 = il target seleziona")
    print("  momenti piu' mossi, cioe' monetizzabili. =1 = imparabile ma inutile.")
    if best:
        print(f"\nmigliore per movimento selezionato: N={best[0]}")

    out = ROOT / "storage/research/m4bis/timing_target_sweep.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({str(k): v for k, v in acc.items()}, indent=2))
    print(f"scritto: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
