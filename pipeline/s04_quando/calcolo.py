"""4.3 Calcolo del modello del quando (C1) su un mondo: una piega alla volta, con le stesse funzioni congelate della ricerca.

Per ogni piega: righe (allenamento, prova, adattamento e validazione interne, 5 blocchi di sessioni), cella scelta sulla validazione interna
con la griglia del livello (regola di parità: la più semplice entro 0,002 dalla migliore), modello finale sull'allenamento intero,
previsioni fuori piega sui 5 blocchi, un solo calibratore (isotonica/Platt), soglie q80 e q90 dalla validazione interna, SHAP di controllo
e misure di prova (AUC, calibrazione, quota nel 10 % e 20 % più sicuro). Funzioni su array: nessuna lettura né scrittura di file qui
(la scrittura sta in ``uscite.py``). L'ordine delle chiamate è quello di ``research/s04_quando/b_piega.esegui_piega`` per C1.
"""
from __future__ import annotations

import time

import numpy as np

from pipeline.comune.config import ConfigError
from pipeline.s01_dati.prep.controlli import auc_w
from pipeline.s04_quando.congelato import candidati as CA
from pipeline.s04_quando.congelato import costanti as BC
from pipeline.s04_quando.congelato import misure as MS
from pipeline.s04_quando.congelato import piega as PG

CANDIDATO = "C1"


class PiegaNonMisurabile(ConfigError):
    """K5: meno di 30 righe per classe nell'allenamento o nella prova, o una sola classe."""


class CalibrazioneNonMisurabile(ConfigError):
    """K6: righe o classi insufficienti per la regola isotonica/Platt."""


def soglie_validazione(p_cal: np.ndarray, val: np.ndarray) -> dict:
    """q80 e q90 delle probabilità calibrate fuori piega sulla validazione interna (causali: nessuna riga di prova)."""
    p = p_cal[val]
    if not (np.isfinite(p).all() and p.size):
        raise CalibrazioneNonMisurabile("probabilità calibrate mancanti sulla validazione interna")
    return {"q80": float(np.quantile(p, 0.8)), "q90": float(np.quantile(p, 0.9))}


def misure_piega(mondo: CA.Mondo, ris: dict) -> dict:
    """AUC di prova (punteggi non calibrati), calibrazione sulle p_cal della prova (Brier, Murphy, ECE a 15 bin, pendenza), variante
    «altra» (isotonica ↔ Platt) e quota nel 10 % e 20 % più sicuro con le soglie della validazione interna."""
    rp: CA.RighePiega = ris["rp"]
    c = ris["cand"]
    y = mondo.yq[rp.test]
    s = c["score"][rp.test]
    p = c["p_cal"][rp.test]
    out = {"f": ris["f"], "anno": ris["anno"], "n_prova": int(y.size), "tasso_prova": float(y.mean()), "auc": float(auc_w(y, s))}
    cal = MS.misure_calibrazione(p, y)
    pa = c["p_altra"][rp.test]
    if np.isfinite(pa).all():
        cal["altra_variante"] = {"tipo": c["calibrazione"]["altra"], "brier": MS.brier(pa, y), "ece": MS.ece_mce(pa, y)[0]}
    cal["calibratore"] = c["calibrazione"]
    out["calibrazione"] = cal
    q = ris["soglie"]
    out["quota"] = {}
    for lab, soglia in (("10", q["q90"]), ("20", q["q80"])):
        d = MS.quota_selezionata(p, y, soglia)
        d["soglia"] = soglia
        d["avviso_quota_fuori_7_13"] = bool(lab == "10" and not (MS.QUOTA_AVVISO[0] <= d["quota_righe"] <= MS.QUOTA_AVVISO[1]))
        out["quota"][lab] = d
    return out


def calcola_piega(mondo: CA.Mondo, f: int, livello: str, con_shap: bool = True) -> dict:
    """Tutto ciò che la piega ``f`` chiede per C1 (B3_PIANO.md 3.1-3.3, 3.8, 4.6). ``mondo`` ha 59 colonne. Errore duro se la piega non è
    misurabile (K5) o se la calibrazione non lo è (K6)."""
    if mondo.X.shape[1] != BC.N_BASE_RICCA:
        raise ConfigError(f"{mondo.nome}: il mondo dello Stadio 4 ha {mondo.X.shape[1]} colonne, attese {BC.N_BASE_RICCA}")
    t_inizio = time.perf_counter()
    tempi: dict = {}
    y = mondo.yq
    rp = CA.righe_piega(mondo, f, y)
    mis = CA.misurabilita(y, rp)
    if not mis["misurabile"]:
        raise PiegaNonMisurabile(f"{mondo.nome} piega {BC.ANNO_FOLD[f]}: {mis}")
    PG.controlla_ammesse(rp)
    cols = mondo.cols_c1
    sc = CA.cerca_cella(CA.valuta_clf(mondo.X, y, rp.fit, rp.val, cols, tempi, "fit_C1"), livello)
    cand = PG.candidato_clf(mondo, y, rp, CANDIDATO, {CANDIDATO: sc}, tempi)
    if cand["calibrazione"]["tipo"] is None:
        raise CalibrazioneNonMisurabile(f"{mondo.nome} piega {BC.ANNO_FOLD[f]}: {cand['calibrazione']}")
    ris = {"f": f, "anno": BC.ANNO_FOLD[f], "livello": livello, "misurabilita": mis, "blocchi": CA.date_blocchi(mondo, rp),
           "righe": {k: int(getattr(rp, k).size) for k in ("tutte_train", "train", "test_tutte", "test", "fit", "val")}, "rp": rp,
           "selezione": PG.descrivi(sc), "cand": cand, "sc": sc}
    ris["auc_test"] = float(PG.auc_prova(y, rp, cand["score"]))
    ris["auc_val_interna"] = float(max(sc.valori))
    ris["soglie"] = soglie_validazione(cand["p_cal"], rp.val)
    if con_shap:
        ris["shap"] = PG.shap_controllo(mondo, rp, {CANDIDATO: (cand["modello"], cand["cols"])}, tempi)
    ris["misure"] = misure_piega(mondo, ris)
    ris["tempi"] = {k: {"n": len(v), "somma_s": float(np.sum(v))} for k, v in tempi.items()}
    ris["tempi"]["totale_s"] = time.perf_counter() - t_inizio
    return ris


def calcola_mercato(mondo: CA.Mondo, livello: str, con_shap: bool = True) -> dict[int, dict]:
    """Le 5 pieghe di un mercato: {indice di piega: risultato}."""
    return {f: calcola_piega(mondo, f, livello, con_shap) for f in BC.FOLD}
