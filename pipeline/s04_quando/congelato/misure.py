"""Calibrazione (Brier, Murphy, ECE, pendenza) e quota di movimenti grandi nelle previsioni piu' sicure: funzioni pure di
``research/s04_quando/b_misure.py`` (estratte senza modifiche, emendamento di percorso dello Stadio 4, classe E/F)."""
from __future__ import annotations

import numpy as np
from scipy.special import logit


PENDENZA_AVVISO = (0.8, 1.2)

QUOTA_AVVISO = (0.07, 0.13)


# ------------------------------------------------------------------------------------------------ calibrazione (4.2)
def brier(p: np.ndarray, y: np.ndarray, w: np.ndarray | None = None) -> float:
    w = np.ones(p.size) if w is None else w
    return float(np.sum(w * (p - y) ** 2) / np.sum(w))


def murphy(p: np.ndarray, y: np.ndarray, n_bin: int = 10) -> dict:
    """Scomposizione del Brier in affidabilita' - risoluzione + incertezza, con ``n_bin`` bin a quantili (massa uguale)."""
    o = np.argsort(p, kind="mergesort")
    N = p.size
    ybar = y.mean()
    rel = res = 0.0
    for idx in np.array_split(o, n_bin):
        if idx.size == 0:
            continue
        rel += idx.size / N * (p[idx].mean() - y[idx].mean()) ** 2
        res += idx.size / N * (y[idx].mean() - ybar) ** 2
    return {"affidabilita": float(rel), "risoluzione": float(res), "incertezza": float(ybar * (1 - ybar))}


def ece_mce(p: np.ndarray, y: np.ndarray, n_bin: int = 15) -> tuple[float, float]:
    """ECE (media pesata) e MCE (massimo) degli scarti |frequenza - probabilita'| con ``n_bin`` bin a massa uguale."""
    o = np.argsort(p, kind="mergesort")
    N = p.size
    scarti, pesi = [], []
    for idx in np.array_split(o, n_bin):
        if idx.size:
            scarti.append(abs(y[idx].mean() - p[idx].mean()))
            pesi.append(idx.size / N)
    return float(np.dot(scarti, pesi)), float(max(scarti))


def pendenza_intercetta(p: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Logistica non penalizzata di y su logit(p) (p tagliata in [1e-6, 1-1e-6]): (pendenza, intercetta)."""
    from sklearn.linear_model import LogisticRegression
    z = logit(np.clip(p, 1e-6, 1 - 1e-6))[:, None]
    if np.unique(y).size < 2 or np.ptp(z) == 0:
        return float("nan"), float("nan")
    m = LogisticRegression(penalty=None, solver="lbfgs", max_iter=1000).fit(z, y.astype(int))
    return float(m.coef_[0, 0]), float(m.intercept_[0])


def misure_calibrazione(p: np.ndarray, y: np.ndarray) -> dict:
    """Brier + Murphy, ECE a 15 bin, MCE, pendenza e intercetta; avviso se la pendenza esce da [0,8; 1,2]."""
    e, mce = ece_mce(p, y)
    pend, inter = pendenza_intercetta(p, y)
    out = {"brier": brier(p, y), **murphy(p, y), "ece": e, "mce": mce, "pendenza": pend, "intercetta": inter}
    out["avviso_pendenza"] = bool(not (PENDENZA_AVVISO[0] <= pend <= PENDENZA_AVVISO[1])) if np.isfinite(pend) else True
    return out


# ------------------------------------------------------------------------------------------------ quota di movimenti grandi (4.3)
def quota_selezionata(p: np.ndarray, y: np.ndarray, soglia: float, w: np.ndarray | None = None) -> dict:
    """Righe con ``p >= soglia``: quota di righe selezionate, media di y (``h``) e media di p nella selezione."""
    w = np.ones(p.size) if w is None else w
    s = p >= soglia
    ws = np.sum(w * s)
    pi = np.sum(w * y) / np.sum(w)
    h = np.sum(w * s * y) / ws if ws > 0 else float("nan")
    return {"quota_righe": float(ws / np.sum(w)), "h": float(h), "pi": float(pi), "lift": float(h / pi) if ws > 0 else float("nan"),
            "h_meno_pi": float(h - pi) if ws > 0 else float("nan"),
            "p_media_selezione": float(np.sum(w * s * p) / ws) if ws > 0 else float("nan")}
