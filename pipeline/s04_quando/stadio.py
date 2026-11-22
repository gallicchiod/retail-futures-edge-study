"""Stadio 4 di goal_train: il modello del quando, C1 (decisione di Dennis del 05/11/2026).

    esegui(asset, d0, d1, etichette, livello, prova, repliche) -> cartella di uscita

C1 è il GBM sulle 59 colonne della base ricca (volatilità, orologio, calendario noto in anticipo), con la cella scelta sulla validazione
interna di ogni piega (griglia del livello: rapido 1 cella, completo 16, esteso 86), calibrazione isotonica/Platt con regola di conteggio e
uscite fuori campione per lo Stadio 5 (B3_PIANO.md 3.8). Le funzioni sono quelle della ricerca (``congelato/``: estratte senza modifiche, bit
identiche alla corsa B3). Ingressi: uscite ufficiali di goal_train degli stadi 1.2 (asset e due partner), 1.4, 2 e 3.

Uscita (``<radice_uscite>/<asset>/s04_quando/<finestra>/<commit7|prova>[_<livello>][_repliche]/``):

    uscite/F<anno>/C1.parquet, soglie.json, calibratori.json, selezione.json, shap_top.json    (una cartella per piega 2019-2023)
    misure.json                 AUC di prova, calibrazione, quota nel 10 % e 20 % più sicuro, per piega
    caso.json                   solo con ``repliche``: scala del caso per piega
    manifest.json               impronta degli ingressi, codice, parametri, blocchi interni, versioni, sha256 delle uscite
"""
from __future__ import annotations

import datetime as dt
import resource
import time
from pathlib import Path

from pipeline.comune.config import RADICE_REPO, ConfigError, controlla_costi, carica, impronta_libro, sha256_file
from pipeline.comune.definitivi import Atteso, controlla_definitivo
from pipeline.comune.manifesto import ambiente, scrivi_json, versione_codice
from pipeline.comune.taglio import taglio_ns
from pipeline.s01_dati.s1_2_continui import nome_finestra
from pipeline.comune import thread as TH
from pipeline.s04_quando import caso as CS
from pipeline.s04_quando import calcolo as CL
from pipeline.s04_quando import dati as DA
from pipeline.s04_quando import schema as SC
from pipeline.s04_quando import uscite as US
from pipeline.s04_quando.congelato import costanti as BC
from pipeline.s04_quando.parametri import CANDIDATO, Parametri4, parametri

NOME_STEP = "s04_quando"
SCHEMA = "s04_quando_v1"
MODULO = "pipeline.s04_quando.stadio"


def versioni_modelli() -> dict:
    """Versioni di scikit-learn e shap (ERRATA 52, lezione d): l'uscita dipende da entrambe."""
    from importlib import metadata
    return {n: metadata.version(n) for n in ("scikit-learn", "shap", "scipy")}


def etichetta_uscita(commit: str, livello: str, p4: Parametri4, repliche: bool, prova: bool) -> str:
    """«prova», oppure il commit a 7 cifre; se il livello non è il predefinito o ci sono le repliche, un suffisso: due lanci ufficiali dello
    stesso commit con parametri diversi non si pestano."""
    if prova:
        return "prova"
    return commit[:7] + ("" if livello == p4.livello_predefinito else f"_{livello}") + ("_repliche" if repliche else "")


def cartella_uscite(asset: str, d0: dt.date, d1: dt.date, etichetta: str) -> Path:
    cfg = carica(asset)
    return RADICE_REPO / cfg.comune["radice_uscite"] / asset / NOME_STEP / nome_finestra(d0, d1) / etichetta


def voce_goal_train(asset: str, livello: str | None = None, repliche: bool = False, p4: Parametri4 | None = None) -> dict:
    """La riga di ``goal_train.STADI`` per questo stadio (forma delle altre: cartella di uscita, file d'uscita, modulo, se è una verifica)."""
    p4 = p4 if p4 is not None else parametri()
    liv = livello if livello is not None else p4.livello_predefinito
    return {"cartella": NOME_STEP, "uscite": US.uscite_attese(p4, liv, repliche), "modulo": MODULO, "verifica": False}


def controlla_ingressi_definitivi(percorsi: DA.Percorsi4, p4: Parametri4) -> dict:
    """Controllo di contenuto (senza chiusura del codice né config attuale, che conosce goal_train) dell'uscita dello Stadio 3: ufficiale,
    al livello esteso (il più alto), verifica passata. Con percorsi di prova (cartella «prova») errore duro."""
    cartella = percorsi.etichetta_q.parent.parent
    return controlla_definitivo(cartella, Atteso(stadio="3", verifica="3v", livelli=(p4.p3.livello_predefinito,)))


def esegui(asset: str, d0: dt.date, d1: dt.date, etichette: dict[str, str], livello: str | None, prova: bool, repliche: bool = False,
           p4: Parametri4 | None = None, percorsi: DA.Percorsi4 | None = None, partner_minuto: dict[str, Path] | None = None,
           uscita: Path | None = None, costruito: DA.Costruito | None = None) -> Path:
    """Esegue lo stadio per un asset. ``etichette``: «dati» (1.2), «input» (2), «prep» (1.4), «s03» (3). ``livello`` None = il predefinito della
    config (completo). Per i test: ``percorsi`` (file di ingresso), ``uscita`` (cartella) e ``costruito`` (mondo già costruito) sostituiscono
    i percorsi derivati dalla config e la lettura dei dati."""
    TH.un_thread()                                       # ogni libreria nativa a un thread, davvero e controllato (ERRATA 60; B3 §3.1)
    t0 = time.time()
    p4 = p4 if p4 is not None else parametri()
    liv = livello if livello is not None else p4.livello_predefinito
    p4.controlla_livello(liv, prova)
    mercato = p4.mercato_di(asset)
    from pipeline.goal_train import chiusura_codice
    codice = versione_codice()
    chiusura = chiusura_codice(MODULO)
    if not prova and not codice["albero_pulito"]:
        raise ConfigError(f"le uscite ufficiali vogliono l'albero pulito (modifiche: {codice['modifiche']}); per una prova usare --prova")
    controllo_costi = controlla_costi()
    libro = impronta_libro(carica(asset))                # D3: sha del libro dei costi e del lettore nel manifest
    perc = percorsi if percorsi is not None else DA.percorsi_uscite(asset, d0, d1, etichette, p4, partner_minuto)
    guardia = None
    if not prova and percorsi is None:
        guardia = controlla_ingressi_definitivi(perc, p4)
    out = uscita if uscita is not None else cartella_uscite(asset, d0, d1, etichetta_uscita(codice["commit"], liv, p4, repliche, prova))
    if out.exists() and not prova:
        raise ConfigError(f"{out} esiste già: le uscite ufficiali non si sovrascrivono")
    out.mkdir(parents=True, exist_ok=True)
    c = costruito if costruito is not None else DA.costruisci_mondo(asset, perc, p4)
    mondo = c.mondo
    esame_ns = taglio_ns(p4.esame_dal)
    if int(mondo.ts.max()) >= esame_ns:
        raise ConfigError(f"{mercato}: riga con istante >= esame_dal in memoria")
    risultati: dict[int, dict] = {}
    misure: dict[str, dict] = {}
    for f in BC.FOLD:
        ris = CL.calcola_piega(mondo, f, liv)
        US.scrivi_piega(mondo, ris, US.cartella_piega(out, BC.ANNO_FOLD[f]))
        risultati[f] = ris
        misure[str(BC.ANNO_FOLD[f])] = ris["misure"]
    scrivi_json(US.nativo({"mercato": mercato, "livello": liv, "candidato": CANDIDATO, "pieghe": misure}), out / "misure.json")
    if repliche:
        rep = p4.sezione("repliche")
        scrivi_json(US.nativo({"mercato": mercato, "livello": liv, **CS.repliche_caso(mondo, risultati, int(rep["n"]), int(rep["seme"]))}),
                    out / "caso.json")
    for f in BC.FOLD:                                   # lo schema si controlla sui file scritti, prima di dichiarare l'esito
        SC.controlla_file_uscite(US.cartella_piega(out, BC.ANNO_FOLD[f]) / "C1.parquet", esame_ns)
    attese = US.uscite_attese(p4, liv, repliche)
    uscite = {n: sha256_file(out / n) for n in attese}
    manifesto = {
        "schema": SCHEMA, "step": NOME_STEP, "asset": asset, "mercato": mercato,
        "finestra": {"da": str(d0), "a": str(d1), "nome": nome_finestra(d0, d1)}, "livello": liv, "prova": prova, "repliche": repliche,
        "candidato": CANDIDATO, "esito": "passa", "durata_s": round(time.time() - t0, 2),
        "picco_memoria_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "ingressi": {"etichette": etichette, "dati": c.info, "config": {"percorso": str(p4.percorso), "sha256": p4.sha256},
                     "config_s03": {"sha256": p4.p3.sha256}, "esame_dal": p4.esame_dal, "righe_massime_lette_ts": int(c.info["ts_massimo"]),
                     "stadio3_definitivo": guardia},
        "target": {"h": mondo.h, "k": mondo.k, "nome": p4.target().nome, "nome_quanto": p4.target().nome_quanto},
        "colonne": mondo.colonne,
        "codice": {"commit": codice["commit"], "albero_pulito": codice["albero_pulito"], "modifiche": codice["modifiche"], "chiusura": chiusura},
        "ambiente": {**ambiente(), "modelli": versioni_modelli()}, "controllo_costi": controllo_costi, "libro_costi": libro, "parametri": p4.dati,
        "pieghe": {str(BC.ANNO_FOLD[f]): {"righe": r["righe"], "misurabilita": r["misurabilita"], "blocchi_interni": r["blocchi"],
                                          "cella": r["selezione"]["indice"], "rango": r["selezione"]["rango"], "par": r["selezione"]["par"],
                                          "auc_val": r["selezione"]["auc_val"], "calibratore": r["cand"]["calibrazione"]["tipo"],
                                          "soglie": r["soglie"], "auc_prova": r["auc_test"], "tempi": r["tempi"]}
                   for f, r in risultati.items()},
        "uscite": {n: {"sha256": s} for n, s in uscite.items()},
    }
    scrivi_json(US.nativo(manifesto), out / "manifest.json")
    return out
