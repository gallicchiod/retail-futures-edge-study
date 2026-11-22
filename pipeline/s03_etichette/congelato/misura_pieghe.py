"""Stadio 3 rimisura R1: GBM di riferimento (cella A) addestrato DUE volte sulle stesse righe, con le 65 colonne (pieno) e con
le prime 23 (base), sulle 5 pieghe F2019-F2023; AUC della proiezione dichiarata per entrambi e incremento (sezioni 2.3, 3)."""
from __future__ import annotations

import numpy as np

from pipeline.s03_etichette.congelato import b_modello as BM
from pipeline.s03_etichette.congelato import ingressi_misura as RC
from pipeline.s03_etichette.congelato import modello as MO
from pipeline.s03_etichette.congelato.esiti import Esiti
from pipeline.s03_etichette.congelato.famiglie import Cfg


def proiezione(blocco: str, cfg: Cfg, y: np.ndarray, p, med: float):
    """Proiezione congelata: B1 ``modello.proiezione``, B2 ``b_modello.proiezione2``."""
    return MO.proiezione(cfg, y, p, med) if blocco == "B1" else BM.proiezione2(cfg, y, p, med)


def auc_proiezione(blocco: str, cfg: Cfg, y: np.ndarray, p, med: float) -> float:
    """AUC della proiezione congelata (NaN se manca una classe)."""
    return (MO.auc_proiezione(cfg, y, p, med) if blocco == "B1" else BM.auc_proiezione2(cfg, y, p, med))


def piega_misurabile(blocco: str, cfg: Cfg, y: np.ndarray, p, med: float, addestrata: bool) -> tuple[bool, int, int]:
    """(misurabile, righe classe 1, righe classe 0): addestrata e almeno 30 righe per classe nella proiezione (sezione 3.4)."""
    sel, lab, sc = proiezione(blocco, cfg, y, p, med)
    ok = sel & np.isfinite(sc)
    n1, n0 = int((lab[ok] == 1).sum()), int((lab[ok] == 0).sum())
    return bool(addestrata and n1 >= RC.MIN_PER_CLASSE and n0 >= RC.MIN_PER_CLASSE), n1, n0


def _con_extra(X: np.ndarray, z: np.ndarray | None) -> np.ndarray:
    return X if z is None else np.c_[X, z]


def esegui_pieghe(X: np.ndarray, X_pos: np.ndarray, ts_righe: np.ndarray, E: Esiti, cfg: Cfg, blocco: str,
                  z_pieno: np.ndarray | None = None, z_base: np.ndarray | None = None,
                  n_base: int = RC.N_BASE) -> list[dict]:
    """Cella A (``MO.CELLE['A']``) su F2019-F2023, allenamento dal 2017-01-01 al 25/12 dell'anno prima (embargo 7 giorni),
    prova = anno Y. Pieno: tutte le colonne di ``X`` (piu' ``z_pieno`` se dato); base: le prime ``n_base`` (piu' ``z_base``).
    ``z_*`` sono colonne piantate dei canarini, indicizzate come le righe di ``X``. Un record per piega con previsioni dei
    due modelli (None se non addestrabile: meno di 10 righe o una sola classe)."""
    out = []
    for f in RC.FOLD:
        t0, t1, s0, s1 = MO.limiti(f)
        y = E.y_di(f)
        itr = np.flatnonzero((ts_righe >= t0) & (ts_righe < t1) & np.isfinite(y))
        ite = np.flatnonzero((ts_righe >= s0) & (ts_righe < s1))
        ytr = y[itr]
        med = float(np.median(ytr)) if itr.size else float("nan")
        freq = {}
        if cfg.tipo != "C" and itr.size:
            cl, c = np.unique(ytr, return_counts=True)
            freq = {int(a): float(b) / itr.size for a, b in zip(cl, c)}
        rec = {"f": f, "ite": ite, "n_train": int(itr.size), "mediana_train": med,
               "media_train": float(np.mean(ytr)) if itr.size else float("nan"), "freq_train": freq,
               "p_pieno": None, "p_base": None}
        if itr.size >= 10:
            Xtr, Xte = X[X_pos[itr]], X[X_pos[ite]]
            ztr = None if z_pieno is None else z_pieno[X_pos[itr]]
            zte = None if z_pieno is None else z_pieno[X_pos[ite]]
            rec["p_pieno"] = MO.addestra_prevedi(cfg, MO.CELLE["A"], _con_extra(Xtr, ztr), ytr, _con_extra(Xte, zte))
            ztr = None if z_base is None else z_base[X_pos[itr]]
            zte = None if z_base is None else z_base[X_pos[ite]]
            rec["p_base"] = MO.addestra_prevedi(cfg, MO.CELLE["A"], _con_extra(np.ascontiguousarray(Xtr[:, :n_base]), ztr),
                                                ytr, _con_extra(np.ascontiguousarray(Xte[:, :n_base]), zte))
            del Xtr, Xte
        out.append(rec)
    return out


def valuta(blocco: str, cfg: Cfg, E: Esiti, rec: dict) -> dict:
    """AUC dei due modelli, misurabilita' (sul pieno, sulle stesse righe del base) e incremento per una piega."""
    y = E.y_di(rec["f"])[rec["ite"]]
    ok_modelli = rec["p_pieno"] is not None and rec["p_base"] is not None
    a_p = auc_proiezione(blocco, cfg, y, rec["p_pieno"], rec["mediana_train"]) if rec["p_pieno"] is not None else float("nan")
    a_b = auc_proiezione(blocco, cfg, y, rec["p_base"], rec["mediana_train"]) if rec["p_base"] is not None else float("nan")
    mis, n1, n0 = piega_misurabile(blocco, cfg, y, rec["p_pieno"], rec["mediana_train"], ok_modelli)
    return {"f": rec["f"], "auc_pieno": a_p, "auc_base": a_b, "delta": a_p - a_b if ok_modelli else float("nan"),
            "addestrata": bool(ok_modelli), "misurabile": mis, "n_proj_pos": n1, "n_proj_neg": n0,
            "n_train": rec["n_train"], "n_test": int(rec["ite"].size)}


def matrice_delta(auc_pieno: np.ndarray, auc_base: np.ndarray) -> np.ndarray:
    """Delta per piega: AUC pieno - AUC base (NaN se uno dei due manca)."""
    return auc_pieno - auc_base


def delta_cella(delta_pieghe: np.ndarray, pieghe_ok: np.ndarray) -> np.ndarray:
    """Media semplice di ``delta_pieghe`` (..., 5) sulle pieghe in ``pieghe_ok`` (5,), ignorando i NaN; NaN se nessuna."""
    a = np.where(pieghe_ok, delta_pieghe, np.nan)
    with np.errstate(all="ignore"):
        return np.nanmean(a, axis=-1)
