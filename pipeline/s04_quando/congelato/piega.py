"""Una piega del modello del quando: guardia delle righe ammesse alla selezione, modello finale, previsioni fuori piega e
calibrazione di un candidato GBM, SHAP di controllo: funzioni pure di ``research/s04_quando/b_piega.py`` (estratte senza
modifiche, emendamento di percorso dello Stadio 4, classe E/F)."""
from __future__ import annotations

import time

import numpy as np

from pipeline.s01_dati.prep.controlli import auc_w
from pipeline.s03_etichette.congelato import gbm as G
from pipeline.s04_quando.congelato import candidati as CA
from pipeline.s04_quando.congelato.guardia import TestNellaSelezione


COLONNE_COT = ("e_cot_net", "e_cot_dnet")

COLONNE_VOLUME = ("volume_rel_log", "l1_volrel_mod")

FAMIGLIE = ("volatilita", "partner", "orologio_calendario", "prezzo_verso", "volume", "cot")


def famiglia_colonne(colonne: list[str]) -> list[str]:
    """Famiglia di ogni colonna (sezione 4.6) dalla posizione: partner 13-18 e 51-52; orologio e calendario 19-25, 47, 56-58;
    volatilita' propria 0-12, 26-50 (47 esclusa), 53-55; fra le 42 (59-100): volume, COT, prezzo/verso (``adx`` per convenzione)."""
    out = []
    for j, c in enumerate(colonne):
        if j in range(13, 19) or j in (51, 52):
            out.append("partner")
        elif j in range(19, 26) or j in (47, 56, 57, 58):
            out.append("orologio_calendario")
        elif j <= 12 or 26 <= j <= 50 or 53 <= j <= 55:
            out.append("volatilita")
        elif c in COLONNE_COT:
            out.append("cot")
        elif c in COLONNE_VOLUME:
            out.append("volume")
        else:
            out.append("prezzo_verso")
    return out


def controlla_ammesse(rp: CA.RighePiega) -> np.ndarray:
    """Le righe che una selezione puo' vedere: adattamento e validazione interni. Una riga di prova (o dopo l'allenamento intero) li'
    dentro solleva ``TestNellaSelezione``."""
    ammesse = np.union1d(rp.fit, rp.val)
    dentro = np.intersect1d(ammesse, rp.test_tutte)
    if dentro.size:
        raise TestNellaSelezione(f"piega {rp.f}: {dentro.size} righe di prova dentro adattamento o validazione")
    fuori = np.setdiff1d(ammesse, rp.train)
    if fuori.size:
        raise TestNellaSelezione(f"piega {rp.f}: {fuori.size} righe di selezione fuori dall'allenamento intero")
    return ammesse


def descrivi(sc: CA.Scelta) -> dict:
    return {"par": {k: (float(v) if isinstance(v, float) else v) for k, v in sc.par.items()}, "indice": int(sc.indice),
            "rango": int(sc.rango), "auc_val": sc.valori, "n_celle": len(sc.celle)}


def cols_di(nome: str, sel: dict, mondo: CA.Mondo) -> np.ndarray:
    return {"C1": mondo.cols_c1, "C2": np.arange(mondo.X.shape[1]), "C3": sel.get("top15"), "C1_15": sel.get("top15_c1")}[nome]


def modello_finale_clf(mondo: CA.Mondo, y: np.ndarray, rp: CA.RighePiega, cols: np.ndarray, par: dict, tempi: dict | None = None):
    """Riallena sull'allenamento intero con la cella scelta; punteggi sulle righe di prova (tutte). None se manca una classe."""
    t0 = time.perf_counter()
    m = CA.adatta_clf(par, np.ascontiguousarray(mondo.X[np.ix_(rp.train, cols)]), y[rp.train])
    if tempi is not None:
        tempi.setdefault("finale", []).append(time.perf_counter() - t0)
    if m is None:
        return None, np.full(rp.test_tutte.size, np.nan)
    return m, CA.punteggio_clf(m, np.ascontiguousarray(mondo.X[np.ix_(rp.test_tutte, cols)]))


def oof_gbm(mondo: CA.Mondo, y: np.ndarray, rp: CA.RighePiega, cols: np.ndarray, par: dict, tempi: dict | None = None) -> np.ndarray:
    """Previsioni sui 5 blocchi interni con la cella scelta."""
    def fp(tr, idx):
        t0 = time.perf_counter()
        m = CA.adatta_clf(par, np.ascontiguousarray(mondo.X[np.ix_(tr, cols)]), y[tr])
        if tempi is not None:
            tempi.setdefault("oof", []).append(time.perf_counter() - t0)
        return None if m is None else CA.punteggio_clf(m, np.ascontiguousarray(mondo.X[np.ix_(idx, cols)]))
    return CA.fuori_piega(mondo, rp, y, fp)


def candidato_clf(mondo: CA.Mondo, y: np.ndarray, rp: CA.RighePiega, nome: str, sel: dict, tempi: dict | None = None) -> dict:
    """Modello finale, punteggi di prova, previsioni fuori piega e calibrazione di un candidato GBM."""
    cols = cols_di(nome, sel, mondo)
    par = sel[nome].par
    m, s_test = modello_finale_clf(mondo, y, rp, cols, par, tempi)
    oof = oof_gbm(mondo, y, rp, cols, par, tempi)
    return _chiude(mondo, y, rp, m, s_test, oof, cols)


def _chiude(mondo: CA.Mondo, y: np.ndarray, rp: CA.RighePiega, modello, s_test: np.ndarray, oof: np.ndarray, cols: np.ndarray,
            forzata: str | None = None) -> dict:
    cal = CA.calibra(oof[rp.train], y[rp.train], s_test, forzata)
    score = np.full(mondo.n, np.nan)
    score[rp.test_tutte] = s_test
    score[rp.tutte_train] = oof[rp.tutte_train]
    p_cal = np.full(mondo.n, np.nan)
    p_altra = np.full(mondo.n, np.nan)
    if cal["tipo"] is not None:
        p_cal[rp.test_tutte] = cal["p_test"]
        p_cal[rp.tutte_train] = CA.p_calibrata_train(oof[rp.tutte_train], cal["calibratore"])
        if cal["p_altra"] is not None:
            p_altra[rp.test_tutte] = cal["p_altra"]
    return {"modello": modello, "cols": cols, "score": score, "p_cal": p_cal, "p_altra": p_altra, "calibrazione":
            {k: cal[k] for k in ("righe", "positivi", "negativi", "tipo", "altra")}, "calibratore": cal.get("calibratore")}


def auc_prova(y: np.ndarray, rp: CA.RighePiega, score_full: np.ndarray) -> float:
    """AUC sulle righe di prova con etichetta (punteggi non calibrati)."""
    return auc_w(y[rp.test], score_full[rp.test]) if np.isfinite(score_full[rp.test]).all() and rp.test.size else float("nan")


# ------------------------------------------------------------------------------------------------ SHAP di controllo (4.6)
def shap_controllo(mondo: CA.Mondo, rp: CA.RighePiega, modelli: dict, tempi: dict | None = None) -> dict:
    """TreeSHAP esatto dei modelli finali ``{nome: (modello, cols)}`` sulle righe della validazione interna (al piu' 20 000 equispaziate,
    mai righe di prova). Quota = media |SHAP| / somma; prime 10 colonne e quota per famiglia."""
    sub = rp.val[CA.sottocampione(rp.val.size)]
    if np.intersect1d(sub, rp.test_tutte).size:
        raise TestNellaSelezione("SHAP di controllo su righe di prova")
    fam = np.array(famiglia_colonne(mondo.colonne))
    out = {"righe_shap": int(sub.size)}
    for nome, (m, cols) in modelli.items():
        t0 = time.perf_counter()
        imp = G.importanze_shap(m, np.ascontiguousarray(mondo.X[np.ix_(sub, cols)]))
        if tempi is not None:
            tempi.setdefault("shap_controllo", []).append(time.perf_counter() - t0)
        quote = imp / imp.sum()
        ordine = np.argsort(-quote, kind="mergesort")[:10]
        out[nome] = {"prime10": [{"colonna": mondo.colonne[cols[i]], "posizione": int(cols[i]), "quota": float(quote[i])} for i in ordine],
                     "famiglie": {f: float(quote[fam[cols] == f].sum()) for f in FAMIGLIE}}
    return out
