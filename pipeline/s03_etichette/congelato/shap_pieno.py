"""Sweep fine, sezione 3.4: SHAP del GBM pieno (68 colonne) sulle celle centrali, solo sulle righe d'allenamento di ogni piega.
Il modello si riaddestra identico (``gbm.addestra``, cella A, random_state 42, deterministico) per averne l'oggetto; si verifica che le
previsioni di prova coincidano con quelle della misura (1e-9). Informazione, non criterio."""
from __future__ import annotations

import numpy as np

from pipeline.s03_etichette.congelato import ingressi_misura as RC
from pipeline.s03_etichette.congelato import costanti as SC
from pipeline.s03_etichette.congelato import gbm as G
from pipeline.s03_etichette.congelato import modello as MO
from pipeline.s03_etichette.congelato.esiti import Esiti
from pipeline.s03_etichette.congelato.famiglie import Cfg

MAX_RIGHE = 2000
GRUPPI_BASE = ("VOL", "RV60", "OROLOGIO", "CALENDARIO")


def gruppo_colonna(nome: str, gruppi_tavola: dict[str, list[str]]) -> str:
    """Gruppo di una colonna di X: le 26 della base (VOL 13, RV60 6, OROLOGIO 4, CALENDARIO 3) e le 42 rappresentanti nei gruppi
    del manifest della tavola (``RAPP_<gruppo>``; ``RAPP_ALTRE`` se in nessuno)."""
    if nome in RC.BASE_COMUNE:
        return "VOL"
    if nome.startswith("x_rv60_"):
        return "RV60"
    if nome in RC.BASE_OROLOGIO:
        return "OROLOGIO"
    if nome in RC.BASE_CALENDARIO:
        return "CALENDARIO"
    for g in ("VOL", "OROLOGIO"):
        if nome in gruppi_tavola.get(g, []):
            return f"RAPP_{g}"
    return "RAPP_ALTRE"


def _prevedi(cfg: Cfg, m, Xte: np.ndarray) -> np.ndarray:
    """Stessa uscita di ``modello.addestra_prevedi`` a partire dal modello gia' addestrato."""
    if cfg.tipo == "C":
        return m.predict(Xte)
    pr = m.predict_proba(Xte)
    cl = [int(c) for c in m.classes_]
    if cfg.tipo == "B":
        return pr[:, cl.index(1)]
    base = [-1, 0, 1] if cfg.tipo == "O" else [0, 1, 2]
    out = np.zeros((Xte.shape[0], 3))
    for j, c in enumerate(cl):
        out[:, base.index(c)] = pr[:, j]
    return out


def importanze_piega(X: np.ndarray, X_pos: np.ndarray, ts_righe: np.ndarray, E: Esiti, cfg: Cfg, f: int,
                     p_pieno: np.ndarray | None, ite: np.ndarray) -> dict | None:
    """Importanze SHAP (media di |SHAP| per colonna) di una piega, sul sottocampione d'allenamento. None se la piega non e'
    addestrata. Solleva se le previsioni riaddestrate non coincidono con quelle della misura (1e-9)."""
    t0, t1, _s0, _s1 = MO.limiti(f)
    y = E.y_di(f)
    itr = np.flatnonzero((ts_righe >= t0) & (ts_righe < t1) & np.isfinite(y))
    if itr.size < 10 or p_pieno is None:
        return None
    ytr = y[itr]
    Xtr = X[X_pos[itr]]
    tipo = "regressione" if cfg.tipo == "C" else "classi"
    m = G.addestra(tipo, MO.CELLE["A"], Xtr, ytr)
    p = _prevedi(cfg, m, X[X_pos[ite]])
    if p.shape != np.asarray(p_pieno).shape or not np.allclose(p, p_pieno, rtol=0, atol=1e-9, equal_nan=True):
        raise RuntimeError(f"{cfg.nome} piega {f}: il modello riaddestrato non riproduce le previsioni della misura")
    n = min(MAX_RIGHE, itr.size)
    rng = np.random.default_rng(SC.SEME_SHAP + f)
    sub = np.sort(rng.choice(itr.size, n, replace=False))
    Xs = Xtr[sub]
    imp = G.importanze_shap(m, Xs)
    return {"f": f, "n_righe_shap": int(n), "n_train": int(itr.size), "importanza": imp, "righe_train_ts_max": int(ts_righe[itr].max())}


def riassumi(colonne: list[str], per_piega: list[dict], gruppi_tavola: dict[str, list[str]], verso: bool) -> dict:
    """Quote per colonna e per gruppo (per piega e media sulle pieghe), prime 10 colonne, campanello (informazione)."""
    voci = [p for p in per_piega if p is not None]
    if not voci:
        return {"pieghe": 0}
    grp = [gruppo_colonna(c, gruppi_tavola) for c in colonne]
    nomi_g = list(dict.fromkeys(grp))
    per = []
    for p in voci:
        q = p["importanza"] / p["importanza"].sum()
        per.append({"f": p["f"], "anno": RC.ANNO_FOLD[p["f"]], "n_righe_shap": p["n_righe_shap"],
                    "quote_gruppo": {g: float(sum(q[i] for i, x in enumerate(grp) if x == g)) for g in nomi_g},
                    "top10": [[colonne[i], float(q[i])] for i in np.argsort(-q, kind="mergesort")[:10]]})
    Q = np.mean([p["importanza"] / p["importanza"].sum() for p in voci], axis=0)
    quota_g = {g: float(sum(Q[i] for i, x in enumerate(grp) if x == g)) for g in nomi_g}
    base = float(sum(Q[:RC.N_BASE]))
    return {"pieghe": len(voci), "per_piega": per, "media": {"quota_gruppo": quota_g,
            "top10": [[colonne[i], float(Q[i])] for i in np.argsort(-Q, kind="mergesort")[:10]],
            "quota_base26": base, "quota_rappresentanti42": 1.0 - base},
            "campanello": {"etichetta_di_verso": bool(verso), "quota_base26": base,
                           "scattato": bool(verso and base >= SC.CAMPANELLO_SHAP)}}
