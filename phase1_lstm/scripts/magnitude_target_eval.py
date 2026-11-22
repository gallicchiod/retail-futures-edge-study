#!/usr/bin/env python
"""M4-bis — un target AGGIUNTIVO: l'ampiezza del movimento, non la sua direzione.

La direzione e' stata falsificata; il timing regge. Resta una terza domanda, mai testata,
che e' proprio quella dove i dati IBKR dovrebbero pagare: *quanto* si muovera' il prezzo,
indipendentemente da dove va.

Perche' ha senso ingegneristicamente:
  * il volume e' legato alla volatilita' in modo robusto e noto, molto piu' che alla
    direzione — se `bar_count` e `wap` servono a qualcosa, servono QUI;
  * un target di ampiezza e' monetizzabile senza sapere la direzione: filtra i momenti
    piatti (dove il costo mangia tutto) e dimensiona la posizione.

Target: |ritorno forward a h| sopra la mediana calcolata SUL TRAIN (mai sul test: la
soglia e' un parametro appreso, non una statistica del futuro).

Confronto appaiato: 34 feature contro 34 + flusso ordini, stesse finestre, stesso null.

Uso: venv/bin/python scripts/magnitude_target_eval.py
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from target_extractability_mgc import (  # noqa: E402
    ORDERFLOW, RUN_SEQUENCE, SEED, load_whitelist,
)
from target_sweep_mgc import _load  # noqa: E402

LOG = logging.getLogger("magnitude")
ROOT = Path(__file__).resolve().parents[1]
HORIZONS = (10, 35, 60)


def _xy(df: pd.DataFrame, feats: list[str], h: int, thr: float | None):
    close = pd.to_numeric(df["close"], errors="coerce")
    fwd_abs = ((close.shift(-h) / close - 1.0).abs()).to_numpy()
    x = df[feats].to_numpy(dtype=np.float32)
    good = np.isfinite(x).all(axis=1) & np.isfinite(fwd_abs)
    idx = np.where(good)[0][::h]
    v = fwd_abs[idx]
    if thr is None:
        thr = float(np.median(v))
    return x[idx], (v > thr).astype(int), thr


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    base = load_whitelist()
    full = base + ORDERFLOW
    res: dict[str, list[dict]] = {}

    for run_tr, run_te in zip(RUN_SEQUENCE, RUN_SEQUENCE[1:]):
        try:
            tr = _load(run_tr, full, True)
            te_all = _load(run_te, full, True)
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

        line = [str(o0.date())[:7]]
        for h in HORIZONS:
            for tag, feats in (("base", base), ("of", full)):
                key = f"h{h}_{tag}"
                x_tr, y_tr, thr = _xy(tr, feats, h, None)
                x_te, y_te, _ = _xy(te, feats, h, thr)
                if len(y_tr) < 500 or len(y_te) < 100 or len(np.unique(y_te)) < 2:
                    continue
                pipe = make_pipeline(
                    StandardScaler(),
                    LogisticRegression(max_iter=3000, class_weight="balanced",
                                       random_state=SEED))
                pipe.fit(x_tr, y_tr)
                auc = float(roc_auc_score(y_te, pipe.predict_proba(x_te)[:, 1]))
                rng = np.random.default_rng(SEED)
                pn = make_pipeline(
                    StandardScaler(),
                    LogisticRegression(max_iter=3000, class_weight="balanced",
                                       random_state=SEED))
                pn.fit(x_tr, rng.permutation(y_tr))
                auc0 = float(roc_auc_score(y_te, pn.predict_proba(x_te)[:, 1]))
                res.setdefault(key, []).append(
                    {"oos_month": str(o0.date())[:7], "auc": round(auc, 4),
                     "auc_null": round(auc0, 4), "n": int(len(y_te))})
                if tag == "of":
                    b = res[f"h{h}_base"][-1]["auc"]
                    line.append(f"h{h}: {b:.3f}->{auc:.3f}")
        LOG.info("  ".join(line))

    print()
    print("=" * 78)
    print("TARGET DI AMPIEZZA — |ritorno| sopra la mediana del train")
    print("=" * 78)
    print(f"{'orizzonte':>11}{'AUC 34 feat':>14}{'AUC +flusso':>14}{'delta':>10}"
          f"{'null':>9}{'mesi>null':>12}")
    print("-" * 78)
    for h in HORIZONS:
        b = res.get(f"h{h}_base", [])
        o = res.get(f"h{h}_of", [])
        if not b or not o:
            continue
        ab = float(np.median([x["auc"] for x in b]))
        ao = float(np.median([x["auc"] for x in o]))
        up = sum(1 for x, y in zip(b, o) if y["auc"] > x["auc"])
        print(f"{h:>10}b{ab:>14.4f}{ao:>14.4f}{ao - ab:>+10.4f}"
              f"{float(np.median([x['auc_null'] for x in b])):>9.4f}"
              f"{sum(1 for x in b if x['auc'] > x['auc_null']):>8}/{len(b):<3}")
        print(f"{'':>11}{'':>14}{'(migliora in ' + str(up) + '/' + str(len(o)) + ' mesi)':>28}")
    print("-" * 78)

    out = ROOT / "storage/research/m4bis/magnitude_target.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2))
    print(f"scritto: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
