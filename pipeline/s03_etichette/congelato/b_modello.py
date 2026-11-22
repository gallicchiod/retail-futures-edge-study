"""Proiezioni binarie dichiarate per le 25 etichette nuove (B_PIANO §3.3, colonna «proiezione per l'AUC») e GBM di
riferimento fisso (cella A = ``gbm.BASE``) sulle 5 pieghe F2019-F2023."""
from __future__ import annotations

import numpy as np

from pipeline.s03_etichette.congelato import catalogo_b2 as BC
from pipeline.s03_etichette.congelato import modello as MO
from pipeline.s03_etichette.congelato.famiglie import Cfg
from pipeline.s01_dati.prep.controlli import auc_w


def proiezione2(cfg: Cfg, y: np.ndarray, p, med: float):
    """(righe incluse, etichetta 0/1, punteggio) allineati a ``y``; il punteggio e' definito su tutte le righe con
    previsione (anche dove l'etichetta non e' valida), la selezione dipende dall'etichetta."""
    n = y.size
    if p is None:
        return np.zeros(n, bool), np.zeros(n), np.full(n, np.nan)
    f = cfg.fam
    fin = np.isfinite(y)
    yy = np.where(fin, y, 0.0)
    if f in ("Q", "ZW", "OB"):
        return fin, yy, p
    if f in ("V", "TS"):
        return fin & (yy != 0), (yy == 1).astype(float), 2.0 * p - 1.0
    if f in ("M", "OC"):
        return fin, (yy > med).astype(float), p
    if f == "ZD":
        return fin & (yy != 0), (yy == 1).astype(float), MO.punteggio_o(cfg, p)
    if f == "ZH":
        return fin, (yy > 0).astype(float), p
    raise ValueError(cfg.nome)


def auc_proiezione2(cfg: Cfg, y: np.ndarray, p, med: float) -> float:
    sel, lab, sc = proiezione2(cfg, y, p, med)
    ok = sel & np.isfinite(sc)
    if ok.sum() < 2 or lab[ok].min() == lab[ok].max():
        return float("nan")
    return auc_w(lab[ok], sc[ok])


def piega_misurabile(sel: np.ndarray, lab: np.ndarray, sc: np.ndarray, addestrata: bool) -> bool:
    """Una piega e' misurabile se addestrata e con almeno 30 righe per classe nella proiezione (B_PIANO §3.2)."""
    ok = sel & np.isfinite(sc)
    return bool(addestrata and (lab[ok] == 1).sum() >= BC.MIN_PER_CLASSE and (lab[ok] == 0).sum() >= BC.MIN_PER_CLASSE)


def esegui_config_a(M, cfg: Cfg, E, X_pos: np.ndarray) -> list[MO.Piega]:
    """Cella A su F2019-F2023 (nessuna scelta di cella, A2018 non usata): allena sull'anno prima dell'embargo e prevede
    l'anno di prova."""
    ts = M.ts[E.riga]
    out = []
    for f in BC.FOLD:
        t0, t1, s0, s1 = MO.limiti(f)
        y = E.y_di(f)
        itr = np.flatnonzero((ts >= t0) & (ts < t1) & np.isfinite(y))
        ite = np.flatnonzero((ts >= s0) & (ts < s1))
        ytr = y[itr]
        med = float(np.median(ytr)) if itr.size else float("nan")
        freq = {}
        if cfg.tipo != "C" and itr.size:
            cl, c = np.unique(ytr, return_counts=True)
            freq = {int(a): float(b) / itr.size for a, b in zip(cl, c)}
        if itr.size < 10:
            out.append(MO.Piega(f, ite, None, "A", int(itr.size), med, float(np.mean(ytr)) if itr.size else np.nan, freq))
            continue
        p = MO.addestra_prevedi(cfg, MO.CELLE["A"], M.X[X_pos[itr]], ytr, M.X[X_pos[ite]])
        out.append(MO.Piega(f, ite, p, "A", int(itr.size), med, float(np.mean(ytr)), freq))
    return out
