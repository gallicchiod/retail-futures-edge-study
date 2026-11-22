"""I modelli del verso: binario (griglia, previsioni fuori piega, calibrazione), tre classi (log-loss, OvR-isotonica o temperatura), righe filtrate, SHAP di
controllo: funzioni pure di ``research/s05_quanto_verso/b_verso.py`` (estratte senza modifiche, SWEEP_PIANO.md 11.5, classe E/F). Restano nella ricerca le
colonne di livello 1 (stacking)."""
from __future__ import annotations

import dataclasses
import time

import numpy as np

from pipeline.s01_dati.prep.controlli import auc_w
from pipeline.s03_etichette.congelato import gbm as G
from pipeline.s04_quando.congelato import candidati as CA
from pipeline.s04_quando.congelato import piega as PG
from pipeline.s05_quanto_verso.congelato import costanti as BC


# ------------------------------------------------------------------------------------------------ righe, mondi, livello 1
def rp_filtrato(rp: "CA.RighePiega", ammesse: np.ndarray) -> "CA.RighePiega":
    """La piega con allenamento, adattamento e validazione ristretti alle righe con ``ammesse`` vero (cascata: gli insiemi di prova non cambiano; i blocchi
    restano quelli dello Stadio 4)."""
    return dataclasses.replace(rp, train=rp.train[ammesse[rp.train]], fit=rp.fit[ammesse[rp.fit]], val=rp.val[ammesse[rp.val]])


def misurabile(y: np.ndarray, rp: "CA.RighePiega") -> dict:
    """K5: almeno 30 righe per classe nell'allenamento e nella prova, due classi (y binaria 1/0)."""
    return CA.misurabilita(y, rp)


def mondo_con_x(mondo: "CA.Mondo", X: np.ndarray, colonne: list[str]) -> "CA.Mondo":
    return dataclasses.replace(mondo, X=X, colonne=colonne)


# ------------------------------------------------------------------------------------------------ binario
def binario(mondo: "CA.Mondo", y: np.ndarray, rp: "CA.RighePiega", cols: np.ndarray, livello: str, par: dict | None = None,
            tempi: dict | None = None, chiave: str = "fit", forzata: str | None = None) -> dict:
    """GBM binario: griglia sul livello (salvo ``par`` fissa: null e riferimenti), modello finale sull'allenamento, previsioni fuori piega, calibrazione
    3.3. ``score`` grezzo (fuori piega sull'allenamento, finale sulla prova), ``p_cal`` calibrata. ``None`` nella cella se manca una classe."""
    sc = None
    if par is None:
        if rp.val.size < 2 or not CA.due_classi(y[rp.val]) or not CA.due_classi(y[rp.fit]):
            raise BC.Bloccata("K5: validazione o adattamento interno senza due classi")
        sc = CA.cerca_cella(CA.valuta_clf(mondo.X, y, rp.fit, rp.val, cols, tempi, chiave), livello)
        par = sc.par
    m, s_test = PG.modello_finale_clf(mondo, y, rp, cols, par, tempi)
    if m is None:
        raise BC.Bloccata("K5: una sola classe nell'allenamento")
    oof = PG.oof_gbm(mondo, y, rp, cols, par, tempi)
    cand = PG._chiude(mondo, y, rp, m, s_test, oof, cols, forzata)
    cand.update(par=par, sc=sc, indice=None if sc is None else int(sc.indice), rango=None if sc is None else int(sc.rango),
                valori=None if sc is None else sc.valori)
    return cand


def auc_prova(y: np.ndarray, rp: "CA.RighePiega", score: np.ndarray) -> float:
    """AUC sulle righe di prova con etichetta (punteggi non calibrati)."""
    return float(auc_w(y[rp.test], score[rp.test])) if rp.test.size and np.isfinite(score[rp.test]).all() else float("nan")


def fit_auc(mondo: "CA.Mondo", y: np.ndarray, rp: "CA.RighePiega", cols: np.ndarray, par: dict, tempi: dict | None = None, chiave: str = "fit") -> float:
    """Cella congelata: un solo modello sull'allenamento, AUC di prova (null e riferimenti a cella A)."""
    t0 = time.perf_counter()
    m = CA.adatta_clf(par, np.ascontiguousarray(mondo.X[np.ix_(rp.train, cols)]), y[rp.train])
    if tempi is not None:
        tempi.setdefault(chiave, []).append(time.perf_counter() - t0)
    if m is None or rp.test.size == 0 or not CA.due_classi(y[rp.test]):
        return float("nan")
    return float(auc_w(y[rp.test], CA.punteggio_clf(m, np.ascontiguousarray(mondo.X[np.ix_(rp.test, cols)]))))


# ------------------------------------------------------------------------------------------------ tre classi
def codifica3(y3: np.ndarray) -> np.ndarray:
    """-1 / 0 / +1 -> 0 / 1 / 2 (NaN resta NaN)."""
    return np.where(np.isfinite(y3), y3 + 1.0, np.nan)


def valuta_classi(X: np.ndarray, y: np.ndarray, fit: np.ndarray, val: np.ndarray, cols: np.ndarray, tempi: dict | None = None, chiave: str = "fit_d"):
    """Come ``valuta_clf`` per le tre classi: metrica = -log-loss di validazione (cosi' la piu' alta e' la migliore)."""
    from sklearn.metrics import log_loss
    Xf, Xv = np.ascontiguousarray(X[np.ix_(fit, cols)]), np.ascontiguousarray(X[np.ix_(val, cols)])

    def f(par: dict):
        t0 = time.perf_counter()
        m = G.addestra("classi", par, Xf, y[fit])
        v = -float(log_loss(y[val].astype(int), m.predict_proba(Xv), labels=list(m.classes_))) if np.unique(y[val]).size >= 1 else float("nan")
        if tempi is not None:
            tempi.setdefault(chiave, []).append(time.perf_counter() - t0)
        return v, m
    return f


def _proba3(m, X: np.ndarray) -> np.ndarray:
    """Probabilita' nell'ordine (scende, niente, sale) = classi 0, 1, 2; una classe assente nell'allenamento ha probabilita' 0."""
    p = m.predict_proba(X)
    out = np.zeros((X.shape[0], 3))
    for j, c in enumerate(m.classes_):
        out[:, int(c)] = p[:, j]
    return out


def oof_generico(mondo: "CA.Mondo", rp: "CA.RighePiega", fit_predict, dim: int | None = None) -> np.ndarray:
    """Previsioni sui 5 blocchi interni (stesso schema di ``candidati.fuori_piega``: addestra su ``rp.train`` meno il blocco meno 7 giorni da ciascun lato,
    prevede tutte le righe del blocco) per un'uscita di dimensione ``dim`` (None: scalare)."""
    out = np.full(mondo.n if dim is None else (mondo.n, dim), np.nan)
    e = BC.EMBARGO_GIORNI * BC.NS_GIORNO
    t = mondo.ts[rp.train]
    for idx in rp.blocchi:
        lo, hi = mondo.ts[idx].min(), mondo.ts[idx].max()
        tr = rp.train[(t < lo - e) | (t > hi + e)]
        s = fit_predict(tr, idx)
        if s is not None:
            out[idx] = s
    return out


def calibra3(p_oof: np.ndarray, y3: np.ndarray, p_test: np.ndarray, forzata: str | None = None) -> dict:
    """Calibrazione a tre classi sulle righe con etichetta: OvR-isotonica + normalizzazione se ogni classe ha >= 200 righe di calibrazione, altrimenti
    temperature scaling; ``forzata`` in {'ovr_isotonica', 'temperatura', 'dirichlet'} per il canarino 6. Restituisce ``p_test`` calibrata e una funzione
    ``applica`` per qualunque matrice di probabilita'."""
    from scipy.optimize import minimize_scalar
    from sklearn.isotonic import IsotonicRegression
    from sklearn.linear_model import LogisticRegression
    ok = np.isfinite(p_oof).all(axis=1) & np.isfinite(y3)
    P, y = p_oof[ok], y3[ok].astype(int)
    conteggi = [int((y == k).sum()) for k in range(3)]
    tipo = forzata or ("ovr_isotonica" if min(conteggi) >= 200 else "temperatura")
    if min(conteggi) < 50 and tipo != "ovr_isotonica":
        raise BC.Bloccata(f"K6: calibrazione a tre classi non misurabile (conteggi {conteggi})")
    eps = 1e-12
    if tipo == "ovr_isotonica":
        iso = [IsotonicRegression(out_of_bounds="clip").fit(P[:, k], (y == k).astype(float)) for k in range(3)]

        def applica(Q: np.ndarray) -> np.ndarray:
            R = np.stack([iso[k].predict(Q[:, k]) for k in range(3)], axis=1)
            s = R.sum(axis=1, keepdims=True)
            return np.where(s > 0, R / np.where(s > 0, s, 1.0), 1.0 / 3.0)
        par = {"tipo": tipo}
    elif tipo == "temperatura":
        L = np.log(np.clip(P, eps, 1.0))

        def nll(T: float) -> float:
            z = L / T
            z = z - z.max(axis=1, keepdims=True)
            lp = z - np.log(np.exp(z).sum(axis=1, keepdims=True))
            return float(-lp[np.arange(y.size), y].mean())
        T = float(minimize_scalar(nll, bounds=(0.05, 20.0), method="bounded").x)

        def applica(Q: np.ndarray) -> np.ndarray:
            z = np.log(np.clip(Q, eps, 1.0)) / T
            z = z - z.max(axis=1, keepdims=True)
            e = np.exp(z)
            return e / e.sum(axis=1, keepdims=True)
        par = {"tipo": tipo, "T": T}
    elif tipo == "dirichlet":
        lr = LogisticRegression(penalty=None, solver="lbfgs", max_iter=1000).fit(np.log(np.clip(P, eps, 1.0)), y)

        def applica(Q: np.ndarray) -> np.ndarray:
            p = lr.predict_proba(np.log(np.clip(Q, eps, 1.0)))
            out = np.zeros((Q.shape[0], 3))
            for j, c in enumerate(lr.classes_):
                out[:, int(c)] = p[:, j]
            return out
        par = {"tipo": tipo}
    else:
        raise ValueError(tipo)
    return {"tipo": tipo, "conteggi": conteggi, "applica": applica, "p_test": applica(p_test), "parametri": par}


def classi(mondo: "CA.Mondo", y3: np.ndarray, rp: "CA.RighePiega", cols: np.ndarray, livello: str, par: dict | None = None, tempi: dict | None = None,
           forzata: str | None = None) -> dict:
    """GBM a tre classi (``y3`` in {0, 1, 2} = scende, niente, sale; NaN fuori dall'allenamento): griglia per log-loss, modello finale, OOF, calibrazione.
    ``rp`` costruita su ``y3`` (le righe con NaN non stanno in ``train``)."""
    sc = None
    if par is None:
        sc = CA.cerca_cella(valuta_classi(mondo.X, y3, rp.fit, rp.val, cols, tempi), livello)
        par = sc.par
    Xt = np.ascontiguousarray(mondo.X[np.ix_(rp.train, cols)])
    t0 = time.perf_counter()
    m = G.addestra("classi", par, Xt, y3[rp.train])
    if tempi is not None:
        tempi.setdefault("finale", []).append(time.perf_counter() - t0)
    p_test = _proba3(m, np.ascontiguousarray(mondo.X[np.ix_(rp.test_tutte, cols)]))

    def fp(tr, idx):
        t1 = time.perf_counter()
        mm = G.addestra("classi", par, np.ascontiguousarray(mondo.X[np.ix_(tr, cols)]), y3[tr])
        if tempi is not None:
            tempi.setdefault("oof", []).append(time.perf_counter() - t1)
        return _proba3(mm, np.ascontiguousarray(mondo.X[np.ix_(idx, cols)]))
    oof = oof_generico(mondo, rp, fp, 3)
    cal = calibra3(oof[rp.train], y3[rp.train], p_test, forzata)
    p_cal = np.full((mondo.n, 3), np.nan)
    p_cal[rp.test_tutte] = cal["p_test"]
    ok = np.isfinite(oof[rp.tutte_train]).all(axis=1)
    tt = rp.tutte_train[ok]
    p_cal[tt] = cal["applica"](oof[tt])
    raw = np.full((mondo.n, 3), np.nan)
    raw[rp.test_tutte] = p_test
    raw[rp.tutte_train] = oof[rp.tutte_train]
    return {"modello": m, "cols": cols, "par": par, "sc": sc, "indice": None if sc is None else int(sc.indice), "rango": None if sc is None else int(sc.rango),
            "valori": None if sc is None else sc.valori, "p_raw": raw, "p_cal": p_cal,
            "calibrazione": {"tipo": cal["tipo"], "conteggi": cal["conteggi"], "parametri": cal["parametri"]}}


def p_sale_condizionata(p3: np.ndarray) -> np.ndarray:
    """P(sale | non niente) = p_sale / (p_sale + p_scende) dalle tre classi (scende, niente, sale)."""
    den = p3[:, 0] + p3[:, 2]
    return np.where(den > 0, p3[:, 2] / np.where(den > 0, den, 1.0), np.nan)


# ------------------------------------------------------------------------------------------------ SHAP di controllo (11.4)
def importanze_per_classe(m, X: np.ndarray) -> np.ndarray:
    """Media del valore assoluto SHAP per input e per classe: (classi, colonne). Per i modelli a due classi o di regressione una sola riga."""
    import shap
    sv = shap.TreeExplainer(m).shap_values(X)
    if isinstance(sv, list):
        arr = np.stack([np.abs(np.asarray(s)).mean(axis=0) for s in sv])
    else:
        sv = np.asarray(sv)
        if sv.ndim == 3:
            arr = np.abs(sv).mean(axis=0).T if sv.shape[1] == X.shape[1] else np.abs(sv).mean(axis=1)
        else:
            arr = np.abs(sv).mean(axis=0)[None, :]
    return arr


def _quote_famiglie(quote: np.ndarray, nomi: list[str], fam: np.ndarray) -> dict:
    from pipeline.s05_quanto_verso.congelato import ingressi as BI
    out = {f: float(quote[fam == f].sum()) for f in BI.FAMIGLIE_SHAP}
    out["partner_rv"] = float(sum(q for q, n in zip(quote, nomi) if n.startswith("x_rv")))
    return out


def shap_controllo(mondo: "CA.Mondo", rp: "CA.RighePiega", modello, cols: np.ndarray, tempi: dict | None = None, chiave: str = "shap_controllo") -> dict:
    """TreeSHAP esatto del modello finale sulle righe della validazione interna (al piu' 20 000 equispaziate; mai righe di prova). Quota = media |SHAP| / somma
    (tre classi: somma di |SHAP| sulle classi, e la quota anche per classe); prime 10 colonne e quota per famiglia (volatilita' propria, partner, orologio e
    calendario, prezzo/verso, volume, COT, livello 1; ``partner_rv`` = la parte dei partner che e' volatilita' x_rv*). Il campanello e' un'informazione, mai un
    criterio."""
    from pipeline.s05_quanto_verso.congelato import ingressi as BI
    sub = rp.val[CA.sottocampione(rp.val.size)]
    if np.intersect1d(sub, rp.test_tutte).size:
        raise BC.Bloccata("SHAP di controllo su righe di prova")
    nomi = [mondo.colonne[j] for j in cols]
    fam = np.array(BI.famiglia_colonne(nomi))
    t0 = time.perf_counter()
    per_classe = importanze_per_classe(modello, np.ascontiguousarray(mondo.X[np.ix_(sub, cols)]))
    imp = per_classe.sum(axis=0)
    if tempi is not None:
        tempi.setdefault(chiave, []).append(time.perf_counter() - t0)
    tot = float(imp.sum())
    quote = imp / tot if tot > 0 else np.zeros_like(imp)
    ordine = np.argsort(-quote, kind="mergesort")[:10]
    out = {"righe_shap": int(sub.size), "prime10": [{"colonna": nomi[i], "posizione": int(cols[i]), "quota": float(quote[i])} for i in ordine],
           "famiglie": _quote_famiglie(quote, nomi, fam)}
    if per_classe.shape[0] > 1:
        out["per_classe"] = {}
        for k, nome in enumerate(("scende", "niente", "sale")[:per_classe.shape[0]]):
            qk = per_classe[k] / per_classe[k].sum() if per_classe[k].sum() > 0 else per_classe[k]
            o5 = np.argsort(-qk, kind="mergesort")[:10]
            out["per_classe"][nome] = {"prime10": [{"colonna": nomi[i], "quota": float(qk[i])} for i in o5], "famiglie": _quote_famiglie(qk, nomi, fam)}
    return out
