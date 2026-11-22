#!/usr/bin/env python
"""M4-bis — sweep sistematico sulle DEFINIZIONI di target, non sugli iperparametri.

La domanda: qual e' la formulazione del target che regge meglio nell'uso di PRODUZIONE,
cioe' letta su OGNI barra e non solo dove e' stata supervisionata?

Varianti pre-registrate (nessuna scelta a posteriori):

  A  side2_masked      buy/sell allenato SOLO sui pivot (forma attuale di produzione).
                       Fuori dai pivot l'output non e' mai stato vincolato.
  B  side3_none        3 classi: none / pivot-buy / pivot-sell, allenato su TUTTE le
                       barre. E' `direction_class`, gia' presente nelle label. Unisce
                       timing e direzione in un solo target: il modello deve dire
                       ANCHE "qui non succede niente", quindi l'output fuori dai pivot
                       e' definito invece che libero.
  C  side3_none_of     come B, piu' le feature di flusso ordini IBKR.
  D  side2_masked_of   come A, piu' le feature di flusso ordini IBKR.

Metro unico per tutte, quello che conta in produzione:
  * si legge il modello su OGNI barra del mese OOS;
  * si prende la chiamata (argmax; per le 2-classi la soglia 0,5);
  * separazione = ritorno forward medio sulle chiamate BUY meno quello sulle SELL;
  * copertura = quante barre ricevono una chiamata (le 3-classi si astengono).

La separazione e' il numero che la policy monetizza. La copertura dice quanto spesso il
sistema parla: una separazione grande su 20 barre al mese non e' utilizzabile.

Disciplina invariata: train pre-OOS con guard anti-leakage, per-mese, mai un solo split.

Uso: venv/bin/python scripts/target_sweep_mgc.py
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
    ORDERFLOW, RUNS, RUN_SEQUENCE, SEED, add_orderflow, load_whitelist,
)

LOG = logging.getLogger("target_sweep")
ROOT = Path(__file__).resolve().parents[1]
H_EVAL = 10
LAB_COLS = {"timestamp", "direction_mask", "direction_buy", "direction_sell",
            "direction_class", "pivot_within_N_binary"}

VARIANTS = [
    ("A_side2_masked", "2class", False),
    ("B_side3_none", "3class", False),
    ("C_side3_none_of", "3class", True),
    ("D_side2_masked_of", "2class", True),
]


def _load(run: str, feats: list[str], orderflow: bool) -> pd.DataFrame:
    want = set(feats) | {"timestamp", "close"}
    if orderflow:
        want |= {"volume", "bar_count", "wap"}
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
    out = out.sort_values("timestamp").reset_index(drop=True)
    if orderflow:
        out = add_orderflow(out)
    return out


def _fit(df: pd.DataFrame, feats: list[str], mode: str):
    """Allena la variante. 2class: solo pivot. 3class: tutte le barre, con NONE."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    x = df[feats].to_numpy(dtype=np.float32)
    finite = np.isfinite(x).all(axis=1)
    buy = pd.to_numeric(df["direction_buy"], errors="coerce").fillna(0).to_numpy() > 0.5
    sell = pd.to_numeric(df["direction_sell"], errors="coerce").fillna(0).to_numpy() > 0.5
    m = pd.to_numeric(df["direction_mask"], errors="coerce").fillna(0).to_numpy() > 0.5

    if mode == "2class":
        good = finite & m & (buy ^ sell)
        y = buy[good].astype(int)                      # 1=buy, 0=sell
    else:
        # 0=none, 1=buy, 2=sell — costruito dalle stesse colonne, cosi' le due varianti
        # differiscono SOLO per la presenza della classe NONE.
        y_all = np.zeros(len(df), dtype=int)
        y_all[m & buy] = 1
        y_all[m & sell] = 2
        # sottocampiona le barre NONE a 1 ogni 5: restano ~4x i pivot, l'ordine di
        # grandezza dello sbilanciamento reale, senza 100k righe inutili.
        keep = finite & ((y_all > 0) | (np.arange(len(df)) % 5 == 0))
        good = keep
        y = y_all[good]

    if len(y) < 200 or len(np.unique(y)) < 2:
        return None
    pipe = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=3000, class_weight="balanced", random_state=SEED),
    )
    pipe.fit(x[good], y)
    return pipe


def _evaluate(pipe, df: pd.DataFrame, feats: list[str], mode: str) -> Optional[dict]:
    """Legge il modello su OGNI barra, come il live, e misura la separazione."""
    x = df[feats].to_numpy(dtype=np.float32)
    finite = np.isfinite(x).all(axis=1)
    if finite.sum() < 100:
        return None
    close = pd.to_numeric(df["close"], errors="coerce")
    fwd = ((close.shift(-H_EVAL) / close - 1.0) * 100.0).to_numpy()

    call = np.full(len(df), -1)          # -1 = nessuna chiamata, 1=buy, 2=sell
    if mode == "2class":
        p = pipe.predict_proba(x[finite])[:, 1]
        call[np.where(finite)[0]] = np.where(p >= 0.5, 1, 2)
    else:
        pred = pipe.predict(x[finite])
        call[np.where(finite)[0]] = np.where(pred == 0, -1, pred)

    valid = np.isfinite(fwd)
    b = valid & (call == 1)
    s = valid & (call == 2)
    if b.sum() < 20 or s.sum() < 20:
        return None
    on_pivot = pd.to_numeric(df["direction_mask"], errors="coerce").fillna(0).to_numpy() > 0.5
    called = b | s
    return {
        "separation_pct": round(float(np.mean(fwd[b]) - np.mean(fwd[s])), 6),
        "n_buy": int(b.sum()), "n_sell": int(s.sum()),
        "coverage_pct": round(float(100.0 * called.sum() / valid.sum()), 2),
        "precision_on_pivot_pct": round(float(100.0 * (called & on_pivot).sum()
                                              / max(called.sum(), 1)), 2),
    }


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    base = load_whitelist()
    results: dict[str, list[dict[str, Any]]] = {name: [] for name, _, _ in VARIANTS}

    # Finestra esterna, varianti interne: i frame si leggono UNA volta per finestra e
    # servono tutte e 4 le varianti. Il contrario significherebbe rileggere ~20 GB.
    full = base + ORDERFLOW
    for run_tr, run_te in zip(RUN_SEQUENCE, RUN_SEQUENCE[1:]):
        try:
            tr = _load(run_tr, full, True)
            te_all = _load(run_te, full, True)
        except FileNotFoundError as e:
            LOG.warning("SCARTO %s — %s", run_tr, e)
            continue
        stamp = run_tr.split("_")[1]
        o0 = pd.Timestamp(f"{stamp[:4]}-{stamp[4:6]}-01", tz="UTC")
        o1 = o0 + pd.offsets.MonthBegin(1)
        te = te_all[(te_all["timestamp"] >= o0) & (te_all["timestamp"] < o1)]
        if te.empty:
            continue
        if tr["timestamp"].max() >= te["timestamp"].min():
            raise RuntimeError(f"{run_tr}: finestre sovrapposte")
        te = te.reset_index(drop=True)

        line = [f"{str(o0.date())[:7]}"]
        for name, mode, of in VARIANTS:
            feats = full if of else base
            pipe = _fit(tr, feats, mode)
            if pipe is None:
                line.append(f"{name}=—")
                continue
            cell = _evaluate(pipe, te, feats, mode)
            if cell:
                cell["oos_month"] = str(o0.date())[:7]
                results[name].append(cell)
                line.append(f"{name}={cell['separation_pct']:+.4f}")
        LOG.info("  ".join(line))

    for name, _, _ in VARIANTS:
        done = results[name]
        if done:
            seps = [c["separation_pct"] for c in done]
            LOG.info("%-18s mesi=%-3d sep_mediana=%+.5f%%  positivi=%d/%d  "
                     "copertura=%.1f%%  su_pivot=%.1f%%",
                     name, len(done), float(np.median(seps)),
                     sum(1 for v in seps if v > 0), len(seps),
                     float(np.median([c["coverage_pct"] for c in done])),
                     float(np.median([c["precision_on_pivot_pct"] for c in done])))

    print()
    print("=" * 86)
    print(f"SWEEP DEI TARGET — lettura su OGNI barra, separazione a h={H_EVAL} (%)")
    print("=" * 86)
    print(f"{'variante':20}{'sep mediana':>14}{'mesi +':>9}{'copertura':>12}"
          f"{'su pivot':>11}")
    print("-" * 86)
    for name, _, _ in VARIANTS:
        c = results[name]
        if not c:
            print(f"{name:20}{'—':>14}")
            continue
        seps = [x["separation_pct"] for x in c]
        print(f"{name:20}{float(np.median(seps)):>+13.5f}%"
              f"{sum(1 for v in seps if v > 0):>6}/{len(seps):<3}"
              f"{float(np.median([x['coverage_pct'] for x in c])):>11.1f}%"
              f"{float(np.median([x['precision_on_pivot_pct'] for x in c])):>10.1f}%")
    print("-" * 86)
    print("sep mediana = ritorno forward medio BUY meno SELL. Positiva = utilizzabile.")
    print("copertura   = % di barre su cui il modello si esprime (le 3-classi si astengono).")
    print("su pivot    = % delle chiamate che cadono su un pivot vero.")

    out = ROOT / "storage/research/m4bis/target_sweep.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2))
    print(f"\nscritto: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
