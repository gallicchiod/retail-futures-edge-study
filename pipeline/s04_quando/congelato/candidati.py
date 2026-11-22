"""Il mondo di un mercato, pieghe esterne e validazione interna, griglie e regola di scelta della cella, GBM di classificazione,
previsioni fuori piega e calibrazione: funzioni pure di ``research/s04_quando/b_candidati.py`` (estratte senza modifiche,
emendamento di percorso dello Stadio 4, classe E/F). Restano in ``b_candidati.py`` C3 (TOP-15), C4 (logistica) e il regressore."""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np
from scipy.special import logit

from pipeline.s01_dati.prep.controlli import auc_w
from pipeline.s03_etichette.congelato import gbm as G
from pipeline.s03_etichette.congelato import modello as MO
from pipeline.s03_etichette.congelato.catalogo_b2 import Bloccata
from pipeline.s04_quando.congelato import costanti as BC


NS_GIORNO = BC.NS_GIORNO


@dataclass
class Mondo:
    """Righe di decisione di un mercato: tempi, sessione, le colonne (59 o 101) e le due etichette (NaN dove non definite)."""

    nome: str
    id: int
    ts: np.ndarray
    riga: np.ndarray
    sessione: np.ndarray                  # datetime64[D], una per riga di decisione
    X: np.ndarray                         # float32 (n, 101) oppure (n, 59)
    colonne: list[str]
    yq: np.ndarray
    ym: np.ndarray
    h: int = 30
    k: float = 0.75
    min_sess: np.ndarray | None = None    # minuto di sessione di ogni riga (serve al null a permutazione)
    extra_c1: tuple = ()                  # colonne in piu' visibili a C1 oltre alle prime 59 (solo canarino 5: colonna piantata in entrambi)

    @property
    def cols_c1(self) -> np.ndarray:
        """Colonne di C1: le prime 59 (la base ricca) piu' le eventuali ``extra_c1``."""
        return np.r_[np.arange(BC.N_BASE_RICCA), np.array(self.extra_c1, dtype=np.int64)].astype(np.int64)

    @property
    def n(self) -> int:
        return int(self.ts.size)

    @property
    def giorno(self) -> np.ndarray:
        return self.ts // NS_GIORNO


# ------------------------------------------------------------------------------------------------ pieghe esterne e interne
def ns_data(testo: str) -> int:
    return int(np.datetime64(testo, "ns").astype(np.int64))


def limiti_esterni(f: int) -> tuple[int, int, int, int]:
    """(inizio allenamento, fine allenamento escl., inizio prova, fine prova escl.), ns: ``modello.limiti`` congelata."""
    return MO.limiti(f)


def limiti_interni(f: int) -> tuple[int, int, int, int]:
    """(inizio adattamento, fine adattamento escl., inizio validazione, fine validazione escl.): adattamento = [2017-01-01, 25 dicembre
    di Y-2), validazione = [1 gennaio di Y-1, 18 dicembre di Y-1) (embargo di 7 giorni da entrambi i lati, sezione 2.4)."""
    anno = BC.ANNO_FOLD[f]
    return ns_data("2017-01-01"), ns_data(f"{anno - 2}-12-25"), ns_data(f"{anno - 1}-01-01"), ns_data(f"{anno - 1}-12-18")


@dataclass
class RighePiega:
    """Indici (nelle righe del mondo) di una piega. ``train`` e ``test`` hanno l'etichetta definita; ``*_tutte`` anche le altre."""

    f: int
    tutte_train: np.ndarray
    train: np.ndarray
    test_tutte: np.ndarray
    test: np.ndarray
    fit: np.ndarray
    val: np.ndarray
    blocchi: list[np.ndarray] = field(default_factory=list)


def blocchi_per_sessioni(sessione: np.ndarray, righe: np.ndarray, n_blocchi: int = BC.N_BLOCCHI) -> list[np.ndarray]:
    """Le sessioni delle ``righe`` (ordinate nel tempo) divise in ``n_blocchi`` blocchi contigui con lo stesso numero di sessioni
    (il resto, una sessione in piu' ciascuno, agli ultimi blocchi). Restituisce, per blocco, gli indici (in ``righe``-spazio del
    mondo) delle righe del blocco."""
    us = np.unique(sessione[righe])
    base, resto = divmod(us.size, n_blocchi)
    taglie = [base + (1 if b >= n_blocchi - resto else 0) for b in range(n_blocchi)]
    estremi = np.r_[0, np.cumsum(taglie)]
    out = []
    for b in range(n_blocchi):
        sel = us[estremi[b]:estremi[b + 1]]
        out.append(righe[np.isin(sessione[righe], sel)])
    return out


def righe_piega(mondo: Mondo, f: int, y: np.ndarray) -> RighePiega:
    """Righe della piega ``f`` per l'etichetta ``y`` (quella vera o quella simulata del null)."""
    ts = mondo.ts
    t0, t1, s0, s1 = limiti_esterni(f)
    a0, a1, v0, v1 = limiti_interni(f)
    fin = np.isfinite(y)
    tutte_train = np.flatnonzero((ts >= t0) & (ts < t1))
    test_tutte = np.flatnonzero((ts >= s0) & (ts < s1))
    return RighePiega(f=f, tutte_train=tutte_train, train=tutte_train[fin[tutte_train]], test_tutte=test_tutte,
                      test=test_tutte[fin[test_tutte]], fit=np.flatnonzero((ts >= a0) & (ts < a1) & fin),
                      val=np.flatnonzero((ts >= v0) & (ts < v1) & fin),
                      blocchi=blocchi_per_sessioni(mondo.sessione, tutte_train))


def misurabilita(y: np.ndarray, rp: RighePiega) -> dict:
    """K5: almeno 30 righe per classe nell'allenamento e nella prova, due classi in entrambi."""
    ntr1, ntr0 = int((y[rp.train] == 1).sum()), int((y[rp.train] == 0).sum())
    nte1, nte0 = int((y[rp.test] == 1).sum()), int((y[rp.test] == 0).sum())
    ok = min(ntr1, ntr0, nte1, nte0) >= BC.MIN_PER_CLASSE
    return {"misurabile": bool(ok), "n_train_1": ntr1, "n_train_0": ntr0, "n_test_1": nte1, "n_test_0": nte0}


def date_blocchi(mondo: Mondo, rp: RighePiega) -> list[dict]:
    """Estremi (ns e date) dei 5 blocchi interni e degli embarghi, per il manifest (lo stadio 5 li riusa)."""
    out = []
    for b, idx in enumerate(rp.blocchi):
        lo, hi = int(mondo.ts[idx].min()), int(mondo.ts[idx].max())
        out.append({"blocco": b + 1, "righe": int(idx.size), "sessioni": int(np.unique(mondo.sessione[idx]).size),
                    "primo_ts": lo, "ultimo_ts": hi, "primo": str(np.datetime64(lo, "ns")), "ultimo": str(np.datetime64(hi, "ns")),
                    "embargo_da": str(np.datetime64(lo - BC.EMBARGO_GIORNI * NS_GIORNO, "ns")),
                    "embargo_a": str(np.datetime64(hi + BC.EMBARGO_GIORNI * NS_GIORNO, "ns"))})
    return out


# ------------------------------------------------------------------------------------------------ griglie e regola di scelta
def passo1_esteso() -> list[dict]:
    """81 celle del passo 1 dell'esteso: foglie {15, 31, 63} x lr {0,03; 0,05; 0,1} x alberi {100, 300, 600} x righe/foglia {100, 200, 400}."""
    return [dict(G.BASE, max_leaf_nodes=f, learning_rate=lr, max_iter=it, min_samples_leaf=ms)
            for f in (15, 31, 63) for lr in (0.03, 0.05, 0.1) for it in (100, 300, 600) for ms in (100, 200, 400)]


def passo2_esteso(par: dict) -> list[dict]:
    """5 celle del passo 2: ``l2_regularization`` in {0,1; 1; 10} x ``max_bins`` in {63; 255} meno la cella stessa."""
    out = []
    for l2 in (0.1, 1.0, 10.0):
        for mb in (63, 255):
            c = dict(par, l2_regularization=l2, max_bins=mb)
            if not (l2 == par["l2_regularization"] and mb == par["max_bins"]):
                out.append(c)
    return out


def griglia_livello(livello: str) -> list[dict]:
    """Celle del primo passo: rapido = cella A, completo = ``gbm.GRIGLIA`` (16), esteso = 81."""
    if livello == "rapido":
        return [dict(G.BASE)]
    if livello == "completo":
        return [dict(p) for p in G.GRIGLIA]
    if livello == "esteso":
        return passo1_esteso()
    raise ValueError(f"livello {livello}")


def chiave_semplicita(par: dict) -> tuple:
    """Piu' semplice = meno alberi, poi meno foglie, poi piu' righe per foglia, poi learning rate piu' basso (sezione 3.2); per le celle
    del passo 2 dell'esteso, poi l2 piu' alta e meno bin."""
    return (par["max_iter"], par["max_leaf_nodes"], -par["min_samples_leaf"], par["learning_rate"],
            -par["l2_regularization"], par["max_bins"])


def scegli_indice(valori: list[float], celle: list[dict], tol: float = BC.TOL_PARITA) -> int:
    """Indice della cella scelta: la metrica piu' alta; a parita' (entro ``tol`` dalla migliore) la piu' semplice."""
    v = np.array(valori, dtype=float)
    if not np.isfinite(v).any():
        raise Bloccata("nessuna cella ha una metrica di validazione finita")
    migliore = np.nanmax(v)
    candidate = [i for i in range(len(celle)) if np.isfinite(v[i]) and v[i] >= migliore - tol]
    return min(candidate, key=lambda i: chiave_semplicita(celle[i]))


@dataclass
class Scelta:
    """Esito della ricerca della cella: parametri, indice, metriche di validazione di tutte le celle provate e rango."""

    par: dict
    indice: int
    celle: list[dict]
    valori: list[float]
    rango: int
    modello: object = None


def cerca_cella(valuta, livello: str, tol: float = BC.TOL_PARITA) -> Scelta:
    """``valuta(par) -> (metrica, modello)``. Rapido/completo: una passata. Esteso: 81 celle poi 5 sulla cella vincente (stessa
    regola); il modello della cella scelta e' tenuto, gli altri no (memoria)."""
    celle = griglia_livello(livello)
    valori, modelli = [], []
    for p in celle:
        v, m = valuta(p)
        valori.append(v)
        modelli.append(m)
    i = scegli_indice(valori, celle, tol)
    if livello == "esteso":
        vincente = i
        sottoinsieme = [vincente]
        for p in passo2_esteso(celle[vincente]):
            v, m = valuta(p)
            sottoinsieme.append(len(celle))
            celle.append(p)
            valori.append(v)
            modelli.append(m)
        # passo 2: la scelta e' fra la cella vincente del passo 1 e le sue 5 varianti (stessa regola)
        i = sottoinsieme[scegli_indice([valori[j] for j in sottoinsieme], [celle[j] for j in sottoinsieme], tol)]
    ordine = np.argsort(-np.nan_to_num(np.array(valori), nan=-np.inf), kind="mergesort")
    rango = int(np.flatnonzero(ordine == i)[0]) + 1
    return Scelta(par=celle[i], indice=i, celle=celle, valori=[float(x) for x in valori], rango=rango, modello=modelli[i])


# ------------------------------------------------------------------------------------------------ GBM di classificazione e regressione
def due_classi(y: np.ndarray) -> bool:
    return np.unique(y).size == 2


def adatta_clf(par: dict, X: np.ndarray, y: np.ndarray):
    """HGB binario sulle righe date (y senza NaN); None se manca una delle due classi."""
    if not due_classi(y):
        return None
    return G.addestra("binario", par, X, y)


def punteggio_clf(m, X: np.ndarray) -> np.ndarray:
    return G.prevedi("binario", m, X)


def valuta_clf(X: np.ndarray, y: np.ndarray, fit: np.ndarray, val: np.ndarray, cols: np.ndarray, tempi: dict | None = None,
               chiave: str = "fit"):
    """Funzione ``valuta(par)`` per ``cerca_cella``: allena sull'adattamento e misura l'AUC sulla validazione (punteggi non
    calibrati)."""
    Xf, Xv = np.ascontiguousarray(X[np.ix_(fit, cols)]), np.ascontiguousarray(X[np.ix_(val, cols)])

    def f(par: dict):
        t0 = time.perf_counter()
        m = adatta_clf(par, Xf, y[fit])
        a = float("nan") if m is None else auc_w(y[val], punteggio_clf(m, Xv))
        if tempi is not None:
            tempi.setdefault(chiave, []).append(time.perf_counter() - t0)
        return a, m
    return f


# ------------------------------------------------------------------------------------------------ C3: TOP-15 dentro l'allenamento
def sottocampione(n: int, massimo: int = BC.MAX_SHAP_RIGHE) -> np.ndarray:
    """Al piu' ``massimo`` posizioni equispaziate (``np.linspace`` sugli indici, arrotondato)."""
    if n <= massimo:
        return np.arange(n)
    return np.unique(np.round(np.linspace(0, n - 1, massimo)).astype(np.int64))


# ------------------------------------------------------------------------------------------------ previsioni fuori piega e calibrazione
def fuori_piega(mondo: Mondo, rp: RighePiega, y: np.ndarray, fit_predict) -> np.ndarray:
    """Previsioni sui 5 blocchi interni (sezione 3.3): per il blocco b si allena su ``train`` meno il blocco meno 7 giorni di calendario
    da ciascun lato, e si prevedono tutte le righe del blocco (anche con etichetta NaN). ``fit_predict(train_idx, pred_idx)`` ->
    punteggi. Restituisce un vettore lungo quanto il mondo con NaN fuori dall'allenamento intero."""
    out = np.full(mondo.n, np.nan)
    e = BC.EMBARGO_GIORNI * NS_GIORNO
    for idx in rp.blocchi:
        lo, hi = mondo.ts[idx].min(), mondo.ts[idx].max()
        t = mondo.ts[rp.train]
        tr = rp.train[(t < lo - e) | (t > hi + e)]
        s = fit_predict(tr, idx)
        if s is not None:
            out[idx] = s
    return out


@dataclass
class Calibratore:
    """Calibratore adattato sui punteggi fuori piega: isotonica, Platt o beta."""

    tipo: str
    modello: object

    def applica(self, score: np.ndarray) -> np.ndarray:
        s = np.asarray(score, dtype=np.float64)
        if self.tipo == "isotonica":
            return self.modello.predict(s)
        z = np.clip(s, 1e-6, 1 - 1e-6)
        if self.tipo == "platt":
            return self.modello.predict_proba(logit(z)[:, None])[:, 1]
        return self.modello.predict_proba(np.c_[np.log(z), np.log1p(-z)])[:, 1]


def adatta_calibratore(tipo: str, score: np.ndarray, y: np.ndarray) -> Calibratore:
    """Isotonica (``out_of_bounds='clip'``, scritta a mano, niente ``CalibratedClassifierCV``), Platt (logistica a due parametri su
    ``logit(score)`` tagliato in [1e-6, 1-1e-6]) o beta (logistica su ``ln s`` e ``ln(1-s)``, riserva del canarino 7)."""
    from sklearn.isotonic import IsotonicRegression
    from sklearn.linear_model import LogisticRegression
    s = np.asarray(score, dtype=np.float64)
    if tipo == "isotonica":
        return Calibratore(tipo, IsotonicRegression(out_of_bounds="clip").fit(s, y))
    z = np.clip(s, 1e-6, 1 - 1e-6)
    if tipo == "platt":
        return Calibratore(tipo, LogisticRegression(penalty=None, solver="lbfgs", max_iter=1000).fit(logit(z)[:, None], y.astype(int)))
    if tipo == "beta":
        return Calibratore(tipo, LogisticRegression(penalty=None, solver="lbfgs", max_iter=1000).fit(np.c_[np.log(z), np.log1p(-z)],
                                                                                                      y.astype(int)))
    raise ValueError(tipo)


def regola_calibrazione(n: int, n_pos: int, n_neg: int) -> str | None:
    """Sezione 3.3: isotonica se le righe sono >= 1 000 e positivi e negativi entrambi >= 200; altrimenti Platt se entrambe le classi
    hanno almeno 50 righe; altrimenti None (K6: calibrazione non misurabile)."""
    if n >= 1000 and n_pos >= 200 and n_neg >= 200:
        return "isotonica"
    if n_pos >= 50 and n_neg >= 50:
        return "platt"
    return None


def calibra(score_oof: np.ndarray, y: np.ndarray, score_test: np.ndarray, forzata: str | None = None) -> dict:
    """Un solo calibratore adattato sui punteggi fuori piega delle righe con etichetta, applicato ai punteggi della prova. Regola 3.3
    (``forzata`` per il canarino 7). Calcola anche l'altra variante (isotonica <-> Platt) per l'informazione."""
    ok = np.isfinite(score_oof) & np.isfinite(y)
    s, yy = score_oof[ok], y[ok]
    n_pos, n_neg = int((yy == 1).sum()), int((yy == 0).sum())
    tipo = forzata or regola_calibrazione(int(yy.size), n_pos, n_neg)
    out = {"righe": int(yy.size), "positivi": n_pos, "negativi": n_neg, "tipo": tipo}
    if tipo is None:
        out.update(p_test=None, altra=None, p_altra=None, calibratori={})
        return out
    cal = adatta_calibratore(tipo, s, yy)
    altra = "platt" if tipo == "isotonica" else "isotonica"
    cal2 = adatta_calibratore(altra, s, yy) if min(n_pos, n_neg) >= 2 else None
    out.update(p_test=cal.applica(score_test), altra=altra, p_altra=None if cal2 is None else cal2.applica(score_test),
               calibratori={tipo: cal})
    out["calibratore"] = cal
    return out


def parametri_calibratore(cal: Calibratore | None) -> dict | None:
    """Parametri del calibratore adattato (per il manifest delle uscite dello Stadio 5): soglie dell'isotonica, coefficienti di Platt / beta."""
    if cal is None:
        return None
    if cal.tipo == "isotonica":
        return {"tipo": cal.tipo, "X_thresholds": [float(x) for x in cal.modello.X_thresholds_], "y_thresholds": [float(x) for x in cal.modello.y_thresholds_]}
    return {"tipo": cal.tipo, "coef": [float(x) for x in cal.modello.coef_[0]], "intercetta": float(cal.modello.intercept_[0])}


def p_calibrata_train(score_oof: np.ndarray, cal: Calibratore) -> np.ndarray:
    """Probabilita' calibrate dei punteggi fuori piega (NaN dove il punteggio manca)."""
    out = np.full(score_oof.shape, np.nan)
    ok = np.isfinite(score_oof)
    out[ok] = cal.applica(score_oof[ok])
    return out
