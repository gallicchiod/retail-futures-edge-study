"""Il quanto M_h30 in regressione (quadratico con griglia, gamma, quantili, condizionato): funzioni pure di ``research/s05_quanto_verso/b_quanto.py``
(estratte senza modifiche, SWEEP_PIANO.md 11.5, classe E/F)."""
from __future__ import annotations

import time

import numpy as np

from pipeline.s03_etichette.congelato import gbm as G
from pipeline.s04_quando.congelato import candidati as CA
from pipeline.s05_quanto_verso.congelato import verso as BV


QUANTILI = (0.10, 0.50, 0.90)


def valuta_reg(X: np.ndarray, y: np.ndarray, fit: np.ndarray, val: np.ndarray, cols: np.ndarray, tempi: dict | None = None, chiave: str = "fit_m"):
    """Come ``valuta_clf`` per il regressore: R2 di validazione rispetto alla media dell'adattamento."""
    Xf, Xv = np.ascontiguousarray(X[np.ix_(fit, cols)]), np.ascontiguousarray(X[np.ix_(val, cols)])
    ybar = float(np.mean(y[fit]))

    def f(par: dict):
        t0 = time.perf_counter()
        m = G.addestra("regressione", par, Xf, y[fit])
        r = G.r2(y[val], m.predict(Xv), ybar)
        if tempi is not None:
            tempi.setdefault(chiave, []).append(time.perf_counter() - t0)
        return r, m
    return f


def _fit_reg(mondo: "CA.Mondo", y: np.ndarray, righe: np.ndarray, cols: np.ndarray, par: dict, tempi: dict | None, chiave: str):
    t0 = time.perf_counter()
    m = G.addestra("regressione", par, np.ascontiguousarray(mondo.X[np.ix_(righe, cols)]), y[righe])
    if tempi is not None:
        tempi.setdefault(chiave, []).append(time.perf_counter() - t0)
    return m


def quadratico(mondo: "CA.Mondo", y: np.ndarray, rp: "CA.RighePiega", cols: np.ndarray, livello: str, par: dict | None = None,
               tempi: dict | None = None, con_oof: bool = True) -> dict:
    """Quadratico: griglia per R2 di validazione (salvo ``par``), modello finale sull'allenamento, previsioni sulla prova (tutte le righe) e fuori piega a 5
    blocchi. ``yhat`` (n,): OOF sull'allenamento intero, finale sulla prova."""
    sc = None
    if par is None:
        sc = CA.cerca_cella(valuta_reg(mondo.X, y, rp.fit, rp.val, cols, tempi), livello)
        par = sc.par
    m = _fit_reg(mondo, y, rp.train, cols, par, tempi, "finale_m")
    yhat = np.full(mondo.n, np.nan)
    yhat[rp.test_tutte] = m.predict(np.ascontiguousarray(mondo.X[np.ix_(rp.test_tutte, cols)]))
    if con_oof:
        def fp(tr, idx):
            mm = _fit_reg(mondo, y, tr, cols, par, tempi, "oof_m")
            return mm.predict(np.ascontiguousarray(mondo.X[np.ix_(idx, cols)]))
        oof = BV.oof_generico(mondo, rp, fp)
        yhat[rp.tutte_train] = oof[rp.tutte_train]
    return {"modello": m, "cols": cols, "par": par, "sc": sc, "indice": None if sc is None else int(sc.indice), "rango": None if sc is None else int(sc.rango),
            "valori": None if sc is None else sc.valori, "yhat": yhat, "ybar_train": float(np.mean(y[rp.train]))}


def alternativa(mondo: "CA.Mondo", y: np.ndarray, rp: "CA.RighePiega", cols: np.ndarray, par: dict, perdita: str, q: float | None = None,
                tempi: dict | None = None) -> dict:
    """Gamma (``y > 0`` nell'allenamento, contate) o quantile ``q`` alla cella ``par`` del quadratico; previsioni sulla prova (tutte le righe)."""
    train = rp.train
    esclusi = 0
    p = dict(par, loss=perdita)
    if perdita == "gamma":
        train = rp.train[y[rp.train] > 0]
        esclusi = int(rp.train.size - train.size)
    if perdita == "quantile":
        p["quantile"] = float(q)
    m = _fit_reg(mondo, y, train, cols, p, tempi, f"fit_{perdita}")
    pred = m.predict(np.ascontiguousarray(mondo.X[np.ix_(rp.test_tutte, cols)]))
    return {"modello": m, "pred": pred, "esclusi_y_zero": esclusi, "loss": perdita, "quantile": q}


def quantili(mondo: "CA.Mondo", y: np.ndarray, rp: "CA.RighePiega", cols: np.ndarray, par: dict, tempi: dict | None = None) -> dict:
    """I tre quantili alla cella del quadratico; riordinati riga per riga se incrociati (dichiarato). ``q`` (righe prova, 3)."""
    ms = [alternativa(mondo, y, rp, cols, par, "quantile", q, tempi) for q in QUANTILI]
    q = np.stack([x["pred"] for x in ms], axis=1)
    incrociati = int((np.diff(q, axis=1) < 0).any(axis=1).sum())
    return {"q": np.sort(q, axis=1), "righe_incrociate": incrociati, "modelli": [x["modello"] for x in ms]}


def condizionato(mondo: "CA.Mondo", y: np.ndarray, yq: np.ndarray, rp: "CA.RighePiega", cols: np.ndarray, par: dict, tempi: dict | None = None) -> dict:
    """M | Q = 1: quadratico alla cella ``par`` sulle righe d'allenamento con Q = 1; previsione su tutte le righe di prova (si legge su S20/S10)."""
    train = rp.train[yq[rp.train] == 1]
    m = _fit_reg(mondo, y, train, cols, par, tempi, "fit_cond")
    pred = m.predict(np.ascontiguousarray(mondo.X[np.ix_(rp.test_tutte, cols)]))
    return {"modello": m, "pred": pred, "righe_allenamento": int(train.size)}
