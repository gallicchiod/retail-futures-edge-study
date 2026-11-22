#!/usr/bin/env python
"""M4-bis Passo 1 — la direzione regge fuori dai pivot?

Ipotesi sotto esame: la testa direzione e' supervisionata SOLO sulle righe di
`direction_mask` (13,20% delle barre) ma in produzione viene letta su OGNI barra.
Fuori dai pivot il suo output non e' mai stato vincolato da nessuna loss.

Il test replica quell'uso con un modello trasparente al posto della testa:

  1. si allena una logistica sulle SOLE righe di pivot del run di training
     (stesso mascheramento del generatore di produzione);
  2. la si legge su TUTTE le barre del mese OOS, come fa il live;
  3. si misura la separazione con il metro di `direction_head_diagnosis.py`:
     ritorno forward medio quando chiama BUY meno quello quando chiama SELL.
     Se la testa dice qualcosa, la differenza e' positiva.

Il confronto decisivo e' fra le stesse chiamate valutate DENTRO e FUORI dai pivot.
Se dentro separa e fuori no, la causa e' la supervisione, non le feature — e il rimedio
e' una classe NONE esplicita (`direction_class` a 3 classi, gia' presente nelle label).

Uso: venv/bin/python scripts/direction_offpivot_diagnosis.py
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from target_extractability_mgc import (  # noqa: E402
    RUNS, RUN_SEQUENCE, SEED, SIDE_COLS, load_whitelist,
)

LOG = logging.getLogger("dir_offpivot")
ROOT = Path(__file__).resolve().parents[1]
HORIZONS = (10, 30, 60)


def _load(run: str, feats: list[str]) -> pd.DataFrame:
    """Feature + colonne di direzione, unite per timestamp."""
    want_f = set(feats) | {"timestamp", "close"}
    f = pd.read_csv(RUNS / run / "2_features.csv", usecols=lambda c: c in want_f,
                    low_memory=False)
    lab_path = RUNS / run / "3_labels.csv"
    if not lab_path.exists():
        raise FileNotFoundError(f"manca {lab_path}")
    lab = pd.read_csv(lab_path, usecols=lambda c: c in ({"timestamp"} | set(SIDE_COLS)),
                      low_memory=False)
    for d in (f, lab):
        d["timestamp"] = pd.to_datetime(d["timestamp"], utc=True, errors="coerce")
    f = f.dropna(subset=["timestamp"])
    lab = lab.dropna(subset=["timestamp"])
    out = f.merge(lab, on="timestamp", how="inner").sort_values("timestamp")
    return out.reset_index(drop=True)


def _pivot_xy(df: pd.DataFrame, feats: list[str]) -> tuple[np.ndarray, np.ndarray]:
    """X, y=buy(1)/sell(0) sulle sole righe supervisionate."""
    x = df[feats].to_numpy(dtype=np.float32)
    m = pd.to_numeric(df["direction_mask"], errors="coerce").fillna(0).to_numpy() > 0.5
    buy = pd.to_numeric(df["direction_buy"], errors="coerce").fillna(0).to_numpy() > 0.5
    sell = pd.to_numeric(df["direction_sell"], errors="coerce").fillna(0).to_numpy() > 0.5
    good = np.isfinite(x).all(axis=1) & m & (buy ^ sell)
    return x[good], buy[good].astype(int)


def measure(run_tr: str, run_te: str, feats: list[str]) -> Optional[dict[str, Any]]:
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    tr = _load(run_tr, feats)
    te_all = _load(run_te, feats)

    stamp = run_tr.split("_")[1]
    oos_start = pd.Timestamp(f"{stamp[:4]}-{stamp[4:6]}-01", tz="UTC")
    oos_end = oos_start + pd.offsets.MonthBegin(1)
    te = te_all[(te_all["timestamp"] >= oos_start) & (te_all["timestamp"] < oos_end)]
    te = te.reset_index(drop=True)
    if te.empty:
        return None
    if tr["timestamp"].max() >= te["timestamp"].min():
        raise RuntimeError(f"{run_tr}: finestre sovrapposte, mi rifiuto di misurare")

    x_tr, y_tr = _pivot_xy(tr, feats)
    if len(y_tr) < 200 or len(np.unique(y_tr)) < 2:
        return None

    pipe = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=3000, class_weight="balanced", random_state=SEED),
    )
    pipe.fit(x_tr, y_tr)

    # Lettura su TUTTE le barre OOS, come fa il live.
    x_te = te[feats].to_numpy(dtype=np.float32)
    finite = np.isfinite(x_te).all(axis=1)
    calls = np.full(len(te), np.nan)
    calls[finite] = (pipe.predict_proba(x_te[finite])[:, 1] >= 0.5).astype(float)

    close = pd.to_numeric(te["close"], errors="coerce")
    on_pivot = pd.to_numeric(te["direction_mask"], errors="coerce").fillna(0).to_numpy() > 0.5

    cell: dict[str, Any] = {"train_run": run_tr, "oos_month": str(oos_start.date())[:7],
                            "bars": int(len(te)), "pivot_bars": int(on_pivot.sum()),
                            "horizons": {}}
    for h in HORIZONS:
        fwd = ((close.shift(-h) / close - 1.0) * 100.0).to_numpy()
        valid = np.isfinite(fwd) & np.isfinite(calls)
        res = {}
        for scope, m in (("on_pivot", valid & on_pivot), ("off_pivot", valid & ~on_pivot)):
            b = m & (calls == 1)
            s = m & (calls == 0)
            if b.sum() < 20 or s.sum() < 20:
                res[scope] = None
                continue
            res[scope] = {
                "n_buy": int(b.sum()), "n_sell": int(s.sum()),
                "fwd_buy_pct": round(float(np.mean(fwd[b])), 6),
                "fwd_sell_pct": round(float(np.mean(fwd[s])), 6),
                "separation_pct": round(float(np.mean(fwd[b]) - np.mean(fwd[s])), 6),
            }
        cell["horizons"][str(h)] = res
    return cell


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    feats = load_whitelist()
    rows: list[dict[str, Any]] = []
    for run_tr, run_te in zip(RUN_SEQUENCE, RUN_SEQUENCE[1:]):
        try:
            r = measure(run_tr, run_te, feats)
        except FileNotFoundError as e:
            LOG.warning("SCARTO %s — %s", run_tr, e)
            continue
        if r:
            rows.append(r)

    if not rows:
        LOG.error("nessuna finestra misurabile")
        return 1

    print()
    print("=" * 78)
    print("SEPARAZIONE DIREZIONALE  (ritorno forward medio: chiamata BUY meno SELL, %)")
    print("Positiva = la chiamata dice qualcosa.  Stesso modello, stesse chiamate.")
    print("=" * 78)
    for h in HORIZONS:
        on = [r["horizons"][str(h)]["on_pivot"]["separation_pct"]
              for r in rows if r["horizons"][str(h)].get("on_pivot")]
        off = [r["horizons"][str(h)]["off_pivot"]["separation_pct"]
               for r in rows if r["horizons"][str(h)].get("off_pivot")]
        print(f"\n  h={h} barre")
        print(f"    DENTRO i pivot (supervisionato)  mediana {np.median(on):+.5f}%   "
              f"positiva in {sum(1 for v in on if v > 0)}/{len(on)} mesi")
        print(f"    FUORI  dai pivot (mai visto)     mediana {np.median(off):+.5f}%   "
              f"positiva in {sum(1 for v in off if v > 0)}/{len(off)} mesi")

    out = ROOT / "storage/research/m4bis/direction_offpivot.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, indent=2))
    print(f"\nscritto: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
