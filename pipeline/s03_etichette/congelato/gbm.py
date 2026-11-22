"""GBM della delega V2: HistGradientBoosting a un thread, seme fisso, parametri di DEF come base e una griglia piccola
dichiarata per la fase D; SHAP (TreeSHAP esatto) solo su righe di adattamento per la lista TOP-15; metriche.

Tipi di bersaglio: «binario» (probabilità della classe 1), «classi» (probabilità per classe, nell'ordine delle classi
dell'adattamento), «regressione» (valore). Le metriche: AUC (binario), AUC media uno-contro-tutti (classi), R² fuori
campione rispetto alla media dell'adattamento (regressione); intervalli al 95 % col bootstrap a blocchi di un giorno.
"""
from __future__ import annotations

import numpy as np

from pipeline.s01_dati.prep.controlli import auc_w, pesi_blocchi

BASE = dict(learning_rate=0.1, max_iter=100, max_leaf_nodes=15, min_samples_leaf=200, l2_regularization=1.0,
            max_bins=63, early_stopping=False, random_state=42)
GRIGLIA = [dict(BASE, max_leaf_nodes=f, learning_rate=lr, max_iter=it, min_samples_leaf=ms)
           for f in (15, 31) for lr in (0.05, 0.1) for it in (100, 300) for ms in (100, 400)]


def un_thread() -> None:
    """Ogni libreria nativa a un thread (ripetibilità al bit)."""
    from threadpoolctl import threadpool_limits
    threadpool_limits(1)


def addestra(tipo: str, par: dict, X: np.ndarray, y: np.ndarray):
    """Modello addestrato sulle righe date (y senza NaN)."""
    from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
    if tipo == "regressione":
        return HistGradientBoostingRegressor(**par).fit(X, y)
    return HistGradientBoostingClassifier(**par).fit(X, y.astype(np.int64))


def prevedi(tipo: str, m, X: np.ndarray) -> np.ndarray:
    """Binario: P(1); classi: matrice delle probabilità (colonne = m.classes_); regressione: valore."""
    if tipo == "regressione":
        return m.predict(X)
    p = m.predict_proba(X)
    return p[:, list(m.classes_).index(1)] if tipo == "binario" else p


def importanze_shap(m, X: np.ndarray) -> np.ndarray:
    """Media del valore assoluto SHAP per input (somma sulle classi se più di una)."""
    import shap
    sv = np.asarray(shap.TreeExplainer(m).shap_values(X))
    if sv.ndim == 3:        # (righe, input, classi) o (classi, righe, input)
        sv = np.abs(sv).sum(axis=2 if sv.shape[1] == X.shape[1] else 0)
    return np.abs(sv).mean(axis=0)


def top_k(m, X: np.ndarray, colonne: list[str], k: int) -> tuple[list[str], list[float]]:
    """Le k colonne con l'importanza SHAP più alta (ordine stabile) e le loro quote."""
    imp = importanze_shap(m, X)
    ordine = np.argsort(-imp, kind="mergesort")[:k]
    return [colonne[i] for i in ordine], [float(imp[i] / imp.sum()) for i in ordine]


def r2(y: np.ndarray, p: np.ndarray, ybar: float, w: np.ndarray | None = None) -> float:
    """R² fuori campione 1 − SSE/Σ(y − ȳ)², ȳ = media del bersaglio sull'adattamento."""
    w = np.ones(y.size) if w is None else w
    return float(1 - np.sum(w * (y - p) ** 2) / np.sum(w * (y - ybar) ** 2))


def metrica(tipo: str, y: np.ndarray, p: np.ndarray, classi: np.ndarray | None = None, ybar: float | None = None,
            w: np.ndarray | None = None) -> float:
    """AUC (binario), AUC media uno-contro-tutti (classi), R² fuori campione (regressione)."""
    if tipo == "binario":
        return auc_w(y, p, w)
    if tipo == "classi":
        return float(np.nanmean([auc_w((y == c).astype(float), p[:, j], w) for j, c in enumerate(classi)]))
    return r2(y, p, ybar, w)


def ic95_differenza(tipo: str, y: np.ndarray, pa: np.ndarray, pb: np.ndarray, giorni: np.ndarray, n: int, seme: int,
                    classi: np.ndarray | None = None, ybar: float | None = None) -> dict:
    """Metrica(a) − metrica(b) con IC95 dal bootstrap a blocchi di un giorno."""
    base = metrica(tipo, y, pa, classi, ybar) - metrica(tipo, y, pb, classi, ybar)
    d = [metrica(tipo, y, pa, classi, ybar, w) - metrica(tipo, y, pb, classi, ybar, w)
         for w in pesi_blocchi(giorni, n, seme)]
    return {"differenza": float(base), "ic95": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]}


def ic95(tipo: str, y: np.ndarray, p: np.ndarray, giorni: np.ndarray, n: int, seme: int,
         classi: np.ndarray | None = None, ybar: float | None = None) -> dict:
    """Metrica con IC95 dal bootstrap a blocchi di un giorno."""
    v = [metrica(tipo, y, p, classi, ybar, w) for w in pesi_blocchi(giorni, n, seme)]
    return {"valore": metrica(tipo, y, p, classi, ybar), "ic95": [float(np.percentile(v, 2.5)),
                                                                  float(np.percentile(v, 97.5))]}
