"""Misura dell'incremento Δ di ogni cella (livello esteso: tutte le celle), SOLO in r = 0 (nessuna replica del null).

Δ_cf = AUC del GBM pieno (68 colonne) − AUC del GBM di base (26 colonne), stesso GBM di riferimento (cella A, seme fisso),
stesse righe, 5 pieghe 2019-2023 (allenamento dal 2017-01-01 al 25 dicembre dell'anno prima, embargo di 7 giorni): le funzioni
congelate ``research.s03_etichette.r1_modello.esegui_pieghe`` e ``valuta``, le stesse della ricerca. ``Δ_c`` è la media di
Δ_cf sulle pieghe misurabili. La scala del null (σ per cella) non si misura qui: viene dal file congelato della ricerca
(``plateau.carica_sigma``).
"""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from pipeline.s03_etichette.dati import Contesto
from pipeline.s03_etichette.etichette import cfg_cella
from pipeline.s03_etichette.parametri import BLOCCO, Parametri
from pipeline.s03_etichette.congelato import misura_pieghe as RM
from pipeline.s03_etichette.congelato import griglia as SG
from pipeline.s03_etichette.congelato import shap_pieno as SH
from pipeline.comune import thread as TH
from pipeline.s03_etichette.congelato.esiti import Esiti

N_PIEGHE = 5


def misura_cella(p: Parametri, ctx: Contesto, E: Esiti, cella, con_recs: bool = False) -> dict:
    """Δ per piega di una cella: {auc_pieno, auc_base, delta, misurabile, addestrata, n_proj_pos, n_proj_neg, n_train, n_test}
    (array di 5), più ``delta_medio`` sulle pieghe misurabili (NaN se nessuna). Con ``con_recs`` aggiunge ``_recs`` (le previsioni
    del GBM pieno per piega, che servono allo SHAP; non finisce nei JSON)."""
    if ctx.X is None:
        raise RuntimeError("misura_cella: le colonne d'ingresso non sono state caricate (ingressi.carica_X)")
    cfg = cfg_cella(p, cella)
    blocco = BLOCCO[cella.fam]
    X_pos = np.searchsorted(ctx.riga, E.riga)
    if not np.array_equal(ctx.riga[X_pos], E.riga):
        raise RuntimeError(f"{cella.nome}: righe delle etichette non nella tavola")
    ts_righe = ctx.ts[E.riga]
    recs = RM.esegui_pieghe(ctx.X, X_pos, ts_righe, E, cfg, blocco)
    campi_f = ("auc_pieno", "auc_base", "delta")
    campi_i = {"addestrata": bool, "misurabile": bool, "n_proj_pos": np.int64, "n_proj_neg": np.int64,
               "n_train": np.int64, "n_test": np.int64}
    out = {k: np.full(N_PIEGHE, np.nan) for k in campi_f}
    out.update({k: np.zeros(N_PIEGHE, t) for k, t in campi_i.items()})
    for rec in recs:
        v = RM.valuta(blocco, cfg, E, rec)
        j = rec["f"] - 1
        for k in list(campi_f) + list(campi_i):
            out[k][j] = v[k]
    out["delta_medio"] = float(RM.delta_cella(out["delta"], out["misurabile"]))
    if con_recs:
        out["_recs"] = recs
    return out


def misura_livello(p: Parametri, ctx: Contesto, livello: str, cartella_etichette: Path, shap_su: dict[str, str] | None = None,
                   gruppi: dict[str, list[str]] | None = None) -> tuple[dict, dict]:
    """Misura tutte le celle di un livello (le etichette sono già in ``cartella_etichette/<nome>.parquet``), r = 0 soltanto.
    Con ``shap_su`` ({cella: famiglia}) calcola anche lo SHAP del GBM pieno su quelle celle (controllo, SWEEP_PIANO 3.4: righe
    d'allenamento, campanello 0,80, informazione) con le funzioni della ricerca (``sw_shap``). Restituisce
    (misure {nome: misura_cella}, shap {nome: riassunto})."""
    TH.un_thread()                                       # un thread davvero (ERRATA 60): importa sklearn, limita, controlla
    out: dict[str, dict] = {}
    shap: dict[str, dict] = {}
    for cella in p.celle(livello, ctx.nome):
        t0 = time.time()
        E = Esiti.carica(cartella_etichette / f"{cella.nome}.parquet")
        con_shap = shap_su is not None and cella.nome in shap_su
        m = misura_cella(p, ctx, E, cella, con_recs=con_shap)
        if con_shap:
            recs = m.pop("_recs")
            cfg = cfg_cella(p, cella)
            X_pos = np.searchsorted(ctx.riga, E.riga)
            ts_righe = ctx.ts[E.riga]
            per = [SH.importanze_piega(ctx.X, X_pos, ts_righe, E, cfg, rec["f"], rec["p_pieno"], rec["ite"]) for rec in recs]
            r = SH.riassumi(ctx.colonne, per, gruppi if gruppi is not None else {}, SG.RUOLO[cella.fam] == "verso")
            r["mercato"] = ctx.nome
            r["righe_train_ts_max"] = [None if x is None else x["righe_train_ts_max"] for x in per]
            shap[cella.nome] = r
        out[cella.nome] = m
        out[cella.nome]["durata_s"] = round(time.time() - t0, 1)
        del E
    return out, shap
