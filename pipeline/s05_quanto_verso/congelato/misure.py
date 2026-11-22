"""Misure di prova del verso e del quanto usate dallo Stadio 5 integrato: calibrazione, ECE per classe, pendenza di Mincer-Zarnowitz con IC a blocchi di un giorno,
pinball, misure del quanto. Nodi copiati byte per byte da ``research/s05_quanto_verso/b_misure.py`` (SWEEP_PIANO_v2.md 6.2, classe F: nessun file congelato toccato; un
test confronta i nodi AST con gli originali)."""
from __future__ import annotations

import numpy as np
from scipy.stats import spearmanr

from pipeline.s01_dati.prep.controlli import pesi_blocchi
from pipeline.s03_etichette.congelato import gbm as G
from pipeline.s04_quando.congelato import misure as MS
from pipeline.s05_quanto_verso.congelato import costanti_misure as BC


def giorni_di(ts: np.ndarray) -> np.ndarray:
    return ts // BC.NS_GIORNO


def ci(v: np.ndarray) -> list[float]:
    """IC95 percentile (2,5 e 97,5) di un vettore di ricampionamenti."""
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]


def calibrazione(p: np.ndarray, y: np.ndarray) -> dict:
    """Brier + Murphy, ECE a 15 bin a massa uguale, MCE, pendenza e intercetta (``congelato/misure.py``)."""
    ok = np.isfinite(p) & np.isfinite(y)
    if ok.sum() < 30 or np.unique(y[ok]).size < 2:
        return {"n": int(ok.sum()), "ece": float("nan"), "pendenza": float("nan")}
    out = MS.misure_calibrazione(p[ok], y[ok])
    out["n"] = int(ok.sum())
    return out


def ece_classi(p3: np.ndarray, y3: np.ndarray) -> dict:
    """ECE per classe (uno contro tutti, 15 bin) e sulla classe piu' probabile (confidenza contro correttezza)."""
    ok = np.isfinite(p3).all(axis=1) & np.isfinite(y3)
    P, y = p3[ok], y3[ok].astype(int)
    out = {"per_classe": {}}
    for k, nome in enumerate(("scende", "niente", "sale")):
        out["per_classe"][nome] = float(MS.ece_mce(P[:, k], (y == k).astype(float))[0]) if (y == k).any() else float("nan")
    top = P.argmax(axis=1)
    out["classe_piu_probabile"] = float(MS.ece_mce(P.max(axis=1), (top == y).astype(float))[0])
    out["log_loss"] = float(-np.mean(np.log(np.clip(P[np.arange(y.size), y], 1e-12, 1.0))))
    out["n"] = int(y.size)
    return out


def mz(y: np.ndarray, yhat: np.ndarray, w: np.ndarray | None = None) -> tuple[float, float]:
    """Mincer-Zarnowitz: regressione di y su yhat, (pendenza, intercetta); pesata se ``w``."""
    w = np.ones(y.size) if w is None else w
    sw = w.sum()
    mx, my = np.sum(w * yhat) / sw, np.sum(w * y) / sw
    vx = np.sum(w * (yhat - mx) ** 2)
    if vx <= 0:
        return float("nan"), float("nan")
    b = np.sum(w * (yhat - mx) * (y - my)) / vx
    return float(b), float(my - b * mx)


def boot_mz(y: np.ndarray, yhat: np.ndarray, giorni: np.ndarray, n: int = BC.N_BOOT, seme: int = BC.SEME_BOOT) -> dict:
    v = np.array([mz(y, yhat, w) for w in pesi_blocchi(giorni, n, seme)])
    return {"pendenza_ic95": ci(v[:, 0]), "intercetta_ic95": ci(v[:, 1])}


def pinball(y: np.ndarray, qhat: np.ndarray, q: float) -> float:
    d = y - qhat
    return float(np.mean(np.maximum(q * d, (q - 1) * d)))


def misure_quanto(y: np.ndarray, yhat: np.ndarray, ybar: float, giorni: np.ndarray, soglia_alta: dict | None = None) -> dict:
    """R2 fuori campione (rispetto alla media dell'allenamento), Spearman, Mincer-Zarnowitz con IC a blocchi; su ``soglia_alta`` ({'10': soglia, '20': soglia}
    di yhat dalla validazione interna) pendenza e media di y nei piu' alti."""
    ok = np.isfinite(y) & np.isfinite(yhat)
    y, yhat, giorni = y[ok], yhat[ok], giorni[ok]
    out = {"n": int(y.size), "r2": G.r2(y, yhat, ybar), "spearman": float(spearmanr(yhat, y).statistic) if y.size > 2 else float("nan")}
    out["mz_pendenza"], out["mz_intercetta"] = mz(y, yhat)
    out.update(boot_mz(y, yhat, giorni))
    out["media_y"] = float(y.mean())
    for k, s in (soglia_alta or {}).items():
        sel = yhat >= s
        out[f"alti_{k}"] = {"quota": float(sel.mean()), "media_y": float(y[sel].mean()) if sel.any() else float("nan"),
                            "mz_pendenza": mz(y[sel], yhat[sel])[0] if sel.sum() > 2 else float("nan")}
    return out
