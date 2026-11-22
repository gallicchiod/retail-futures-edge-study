"""3.2 Calcolo delle etichette: le STESSE funzioni congelate della ricerca, nessuna reimplementazione.

* B2 (Q, M, V): ``research.s03_etichette.b_etichette.calcola_b2`` (sha in ``CODE_FROZEN_R1`` della ricerca);
* B1 (RVF, TB): ``research.target_sistema.famiglie.calcola``.

La ``Cfg`` di ogni cella viene da ``sw_griglia.cfg`` della ricerca (oggetto congelato dove il nome esiste nei cataloghi, altrimenti
costruita con gli stessi campi; il campo ``c`` non è letto da nessuna funzione congelata). Il calcolo avviene sulle righe di
decisione a griglia di ``famiglie.righe_griglia``.
"""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from pipeline.s03_etichette.dati import Contesto
from pipeline.s03_etichette.parametri import BLOCCO, Cella, Parametri
from pipeline.s03_etichette.congelato import b_etichette as BE
from pipeline.s03_etichette.congelato import griglia as SG
from pipeline.s03_etichette.congelato import famiglie as FA
from pipeline.s03_etichette.congelato.esiti import Esiti
from pipeline.s03_etichette.congelato.famiglie import Cfg


def cfg_cella(p: Parametri, cella: Cella) -> Cfg:
    """La ``Cfg`` della cella: ``sw_griglia.cfg`` della ricerca (oggetto congelato dove il nome esiste nei cataloghi, altrimenti
    ``Cfg`` costruita con gli stessi campi). Nessuna copia della regola."""
    return SG.cfg(cella.nome)


def calcola_cella(ctx: Contesto, cfg: Cfg) -> tuple[Esiti, dict]:
    """Etichetta e uscite gemelle di una cella (``Esiti``) e, per B2, le colonne di coerenza ``extra``."""
    if BLOCCO[cfg.fam] == "B1":
        return FA.calcola(ctx, cfg), {}
    E, extra, _stat = BE.calcola_b2(ctx, cfg)
    return E, extra


def calcola_livello(p: Parametri, ctx: Contesto, livello: str, cartella: Path | None = None) -> dict[str, dict]:
    """Le etichette di tutte le celle di un livello per il mercato del contesto. Se ``cartella`` è data, ogni cella si scrive
    in ``<cartella>/<nome>.parquet`` (``Esiti.salva``). Restituisce {nome: {righe, righe_valide, durata_s}}; gli ``Esiti``
    non si tengono in memoria (si rileggono)."""
    voci: dict[str, dict] = {}
    if cartella is not None:
        cartella.mkdir(parents=True, exist_ok=True)
    for cella in p.celle(livello, ctx.nome):
        t0 = time.time()
        E, _extra = calcola_cella(ctx, cfg_cella(p, cella))
        if cartella is not None:
            E.salva(cartella / f"{cella.nome}.parquet")
        voci[cella.nome] = {"righe": E.n, "righe_valide": int(np.isfinite(E.y).sum()), "durata_s": round(time.time() - t0, 2)}
        del E
    return voci
