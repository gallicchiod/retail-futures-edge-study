"""4.5 Confronto col caso dello Stadio 4 (solo con ``--repliche``): la scala dell'AUC di C1 quando le etichette sono permutate a sessioni intere.

È il null secondario di B3 (B3_PIANO.md sezione 5: permutazione di sessioni dentro l'anno, ``default_rng(20261026 + r)``, funzioni congelate in
``pipeline/s04_quando/congelato/permutazione_*.py``), qui per C1 solo: l'etichetta del quando di ogni riga è quella della riga con lo stesso
minuto di sessione nella sessione permutata dello stesso anno; la permutazione conserva la struttura intra-sessione e la sovrapposizione delle
finestre. Replica r (r = 1..n): C1 si riallena alla cella scelta in r = 0 sulle righe d'allenamento di ogni piega e si misura l'AUC sulla prova.
Per piega: media, deviazione (ddof 1), q95 sotto il caso, z e p = (1 + #{AUC_caso >= AUC osservata})/(n + 1). Informazione: nessun cancello.
Differenza dichiarata da B3: il calendario delle permutazioni è quello del mercato stesso (in B3 l'unione dei tre mercati)."""
from __future__ import annotations

import numpy as np

from pipeline.s01_dati.prep.controlli import auc_w
from pipeline.comune import thread as TH
from pipeline.s04_quando.congelato import candidati as CA
from pipeline.s04_quando.congelato import costanti as BC
from pipeline.s04_quando.congelato import permutazione_replica as PR


def calendario_mercato(mondo: CA.Mondo) -> dict[int, np.ndarray]:
    """Date di sessione del mercato per anno (le righe del mondo arrivano fino all'esame, escluso)."""
    return PR.date_per_anno(mondo.ts, mondo.sessione)


def y_permutata(mondo: CA.Mondo, cal: dict[int, np.ndarray], r: int) -> np.ndarray:
    """Etichetta Q permutata a sessioni intere della replica ``r`` (``PR.permutazioni``: ``default_rng(PR.SEME + r)``); NaN dove la sessione
    d'origine non ha la riga."""
    perm = PR.permutazioni(cal, r)
    righe = np.arange(mondo.n, dtype=np.int64)
    sorg = PR.sorgenti_replica(mondo.ts, mondo.sessione, mondo.min_sess, righe, cal, perm)
    return np.where(sorg >= 0, mondo.yq[np.where(sorg >= 0, sorg, 0)], np.nan)


def auc_caso(mondo: CA.Mondo, f: int, par: dict, y: np.ndarray) -> float:
    """AUC di prova di C1 (cella ``par``) riallenato sulle etichette ``y`` della piega ``f``."""
    rp = CA.righe_piega(mondo, f, y)
    if rp.test.size == 0 or not CA.due_classi(y[rp.train]):
        return float("nan")
    cols = mondo.cols_c1
    m = CA.adatta_clf(par, np.ascontiguousarray(mondo.X[np.ix_(rp.train, cols)]), y[rp.train])
    if m is None or not CA.due_classi(y[rp.test]):
        return float("nan")
    return float(auc_w(y[rp.test], CA.punteggio_clf(m, np.ascontiguousarray(mondo.X[np.ix_(rp.test, cols)]))))


def repliche_caso(mondo: CA.Mondo, risultati: dict[int, dict], n: int, seme: int) -> dict:
    """Le ``n`` repliche per le 5 pieghe di un mercato. ``risultati``: {indice di piega: calcola_piega} (cella scelta e AUC osservata)."""
    TH.un_thread()                                       # un thread davvero (ERRATA 60)
    if int(seme) != PR.SEME:
        raise ValueError(f"seme del confronto col caso {seme} diverso da quello congelato della permutazione ({PR.SEME})")
    cal = calendario_mercato(mondo)
    matrice = np.full((n, len(BC.FOLD)), np.nan)
    for r in range(1, n + 1):
        y = y_permutata(mondo, cal, r)
        for j, f in enumerate(BC.FOLD):
            matrice[r - 1, j] = auc_caso(mondo, f, risultati[f]["sc"].par, y)
    out = {"repliche": int(n), "seme": int(seme), "tipo": "permutazione di sessioni intere dentro l'anno (null secondario di B3)", "pieghe": {}}
    for j, f in enumerate(BC.FOLD):
        v = matrice[:, j]
        v = v[np.isfinite(v)]
        oss = risultati[f]["auc_test"]
        sd = float(v.std(ddof=1)) if v.size > 1 else float("nan")
        out["pieghe"][str(BC.ANNO_FOLD[f])] = {
            "auc_osservata": float(oss), "n_valide": int(v.size), "media_caso": float(v.mean()), "sd_caso": sd,
            "q95_caso": float(np.quantile(v, 0.95)), "massimo_caso": float(v.max()),
            "z": float((oss - v.mean()) / sd) if sd > 0 else float("nan"), "p": float((1 + np.sum(v >= oss)) / (v.size + 1))}
    out["matrice_auc"] = matrice.tolist()
    return out
