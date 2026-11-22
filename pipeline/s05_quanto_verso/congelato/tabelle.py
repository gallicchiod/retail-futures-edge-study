"""Le tabelle di uscita (binaria e a tre classi), la scrittura parquet, il riassunto di un modello binario e le soglie ``q80`` / ``q90`` di ``s``: funzioni pure di
``research/s05_quanto_verso/b_gara.py`` (estratte senza modifiche, SWEEP_PIANO.md 11.5, classe E/F)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.s04_quando.congelato import candidati as CA
from pipeline.s05_quanto_verso.congelato import verso as BV


def riassunto(cand: dict, y: np.ndarray, rp: "CA.RighePiega") -> dict:
    """Cella, rango, AUC di validazione di tutte le celle, AUC di prova (grezza) e calibrazione di un modello binario."""
    return {"indice": cand["indice"], "rango": cand["rango"], "par": {k: (float(v) if isinstance(v, float) else v) for k, v in cand["par"].items()},
            "auc_val_celle": cand["valori"], "auc_prova": BV.auc_prova(y, rp, cand["score"]), "calibrazione": cand["calibrazione"],
            "n_train": int(rp.train.size), "n_test": int(rp.test.size)}


def tabella_binaria(mondo: "CA.Mondo", rp: "CA.RighePiega", y: np.ndarray, cand: dict, blocco: np.ndarray) -> pa.Table:
    """Una riga per riga di decisione dell'allenamento intero e della prova (3.4.0): ``score_verso`` grezzo, ``p_up`` calibrata, ``y_verso`` (1 su, 0 giu')."""
    righe = np.union1d(rp.tutte_train, rp.test_tutte)
    is_test = np.zeros(mondo.n, bool)
    is_test[rp.test_tutte] = True
    return pa.table({"ts": mondo.ts[righe].astype(np.int64), "riga": mondo.riga[righe].astype(np.int64), "is_test": is_test[righe],
                     "blocco_interno": blocco[righe], "score_verso": cand["score"][righe], "p_up": cand["p_cal"][righe], "y_verso": y[righe],
                     "y_q": mondo.yq[righe]})


def tabella_classi(mondo: "CA.Mondo", rp: "CA.RighePiega", y3: np.ndarray, cl: dict, blocco: np.ndarray) -> pa.Table:
    righe = np.union1d(rp.tutte_train, rp.test_tutte)
    is_test = np.zeros(mondo.n, bool)
    is_test[rp.test_tutte] = True
    p = cl["p_cal"]
    return pa.table({"ts": mondo.ts[righe].astype(np.int64), "riga": mondo.riga[righe].astype(np.int64), "is_test": is_test[righe],
                     "blocco_interno": blocco[righe], "p_scende": p[righe, 0], "p_niente": p[righe, 1], "p_sale": p[righe, 2],
                     "p_up_cond": BV.p_sale_condizionata(p[righe]), "y_classi": np.where(np.isfinite(y3[righe]), y3[righe] - 1.0, np.nan),
                     "y_q": mondo.yq[righe]})


def scrivi(tab: pa.Table, p: Path) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(tab, p, compression="zstd")


def soglie_s(l0: "BQ.Livello0", mondo: "CA.Mondo", cand_p: np.ndarray, d2: bool = False) -> dict:
    """q80 e q90 di ``s`` sulle righe fuori piega della validazione interna (tutte le righe della finestra, con o senza etichetta). Arch. a, b2, c2:
    ``s = p_cal_lbo(Q) * max(p_up, 1 - p_up)``; d2: ``s = max(p_sale, p_scende)`` (``cand_p`` ha 3 colonne)."""
    a0, a1, v0, v1 = CA.limiti_interni(l0.f)
    rows = l0.rp.tutte_train[(mondo.ts[l0.rp.tutte_train] >= v0) & (mondo.ts[l0.rp.tutte_train] < v1)]
    if d2:
        s = np.maximum(cand_p[rows, 0], cand_p[rows, 2])
    else:
        s = l0.p_cal_lbo[rows] * np.maximum(cand_p[rows], 1.0 - cand_p[rows])
    s = s[np.isfinite(s)]
    if s.size == 0:
        return None                                          # calibrazione non misurabile (K6): nessuna soglia, la lettura del margine salta questa voce
    return {"q80": float(np.quantile(s, 0.8)), "q90": float(np.quantile(s, 0.9)), "righe": int(s.size)}
