"""Stadio 5 di goal_train: il quanto e il verso (decisione di Dennis del 07/11/2026).

    esegui(asset, d0, d1, etichette, livello, prova, ...) -> cartella di uscita

Il verso è d2 (GBM a tre classi scende / niente / sale sulle 132 colonne, ±1 = V_h30_k100, 0 = Q = 0) per MNQ e MGC, con la base-verso a 59 colonne come riferimento della misura;
nessun verso su MES. Il quanto è M59 (regressore sulle 59 colonne della base ricca, più i quantili 0,10 / 0,50 / 0,90) per i tre mercati. La cella di ogni modello si sceglie sulla
validazione interna di ogni piega (griglia del livello: rapido 1 cella, completo 16, esteso 86; predefinito l'esteso). Le funzioni sono quelle della ricerca (``congelato/``: estratte
senza modifiche, bit identiche allo sweep). Le 5 pieghe girano in processi separati a un thread (``processi``). Ingressi: uscite ufficiali di goal_train degli stadi 1.2 (asset e due
partner), 1.4, 2, 3 e 4.

Uscita (``<radice_uscite>/<asset>/s05_quanto_verso/<finestra>/<commit7|prova>[_<livello>]/``):

    uscite/F<anno>/V_d2.parquet, V_base.parquet, soglie_s.json     (solo MNQ e MGC)
    uscite/F<anno>/quanto.parquet, calibratori.json, selezione.json, shap_top.json
    verso.json                  presente (vero per MNQ e MGC, falso per MES), candidato, architettura, motivo, decisione
    misure.json                 per piega: misure di prova di d2, del quanto, quota S20 senza V; tabella di sincronizzazione
    manifest.json               impronta degli ingressi, codice, parametri, celle e blocchi per piega, versioni, sha256 delle uscite
"""
from __future__ import annotations

import datetime as dt
import time
from pathlib import Path

from pipeline.comune.config import RADICE_REPO, ConfigError, controlla_costi, carica, impronta_libro, sha256_file
from pipeline.comune.definitivi import Atteso, controlla_definitivo
from pipeline.comune.manifesto import ambiente, scrivi_json, versione_codice
from pipeline.comune.taglio import taglio_ns
from pipeline.s01_dati.s1_2_continui import nome_finestra
from pipeline.s04_quando.congelato import costanti as C4
from pipeline.comune import thread as TH
from pipeline.s05_quanto_verso import calcolo as CL
from pipeline.s05_quanto_verso import dati as DA
from pipeline.s05_quanto_verso import schema as SC
from pipeline.s05_quanto_verso import uscite as US
from pipeline.s05_quanto_verso.parametri import CANDIDATO_BASE, CANDIDATO_QUANTO, CANDIDATO_VERSO, Parametri5, parametri

NOME_STEP = "s05_quanto_verso"
SCHEMA = "s05_quanto_verso_v1"
MODULO = "pipeline.s05_quanto_verso.stadio"


def versioni_modelli() -> dict:
    """Versioni di scikit-learn, shap e scipy (ERRATA 52, lezione d): l'uscita dipende da tutte; la guardia le confronta."""
    from importlib import metadata
    return {n: metadata.version(n) for n in ("scikit-learn", "shap", "scipy")}


def etichetta_uscita(commit: str, livello: str, p5: Parametri5, prova: bool) -> str:
    """«prova», oppure il commit a 7 cifre; se il livello non è il predefinito, un suffisso: due lanci ufficiali dello stesso commit con livelli diversi non si pestano."""
    if prova:
        return "prova"
    return commit[:7] + ("" if livello == p5.livello_predefinito else f"_{livello}")


def cartella_uscite(asset: str, d0: dt.date, d1: dt.date, etichetta: str) -> Path:
    cfg = carica(asset)
    return RADICE_REPO / cfg.comune["radice_uscite"] / asset / NOME_STEP / nome_finestra(d0, d1) / etichetta


def voce_goal_train(asset: str, p5: Parametri5 | None = None) -> dict:
    """La riga di ``goal_train.STADI`` per questo stadio (forma delle altre: cartella di uscita, file d'uscita, modulo, se è una verifica)."""
    p5 = p5 if p5 is not None else parametri()
    return {"cartella": NOME_STEP, "uscite": US.uscite_attese(p5.anni, p5.con_verso(p5.mercato_di(asset))), "modulo": MODULO, "verifica": False}


def controlla_ingressi_definitivi(percorsi: DA.Percorsi5, p5: Parametri5) -> dict:
    """Controllo di contenuto (senza chiusura del codice né config attuale, che conosce goal_train) dell'uscita dello Stadio 4: ufficiale, al livello predefinito
    (completo), verifica 4v passata. Con percorsi di prova (cartella «prova») errore duro."""
    return controlla_definitivo(percorsi.s04, Atteso(stadio="4", verifica="4v", livelli=(p5.p4.livello_predefinito,)))


def verso_json(p5: Parametri5, mercato: str) -> dict:
    """``verso.json``: se il mercato ha il verso e di che cosa si tratta; per MES ``presente`` è falso con il motivo e la decisione di Dennis."""
    v = p5.sezione("verso")
    if p5.con_verso(mercato):
        return {"presente": True, "candidato": CANDIDATO_VERSO, "riferimento": CANDIDATO_BASE, "architettura": v["architettura"], "etichetta": p5.target().nome_v,
                "mercati_con_verso": list(p5.mercati_con_verso), "motivo": None, "decisione": v["decisione"], "avvisi": list(v["avvisi_per_lo_stadio_6"])}
    s = v["senza_verso"][mercato]
    return {"presente": False, "candidato": None, "riferimento": None, "architettura": None, "etichetta": None, "mercati_con_verso": list(p5.mercati_con_verso),
            "motivo": s["motivo"], "decisione": s["decisione"], "candidati_vietati": list(s["candidati_vietati"])}


def sincronizzazione(p5: Parametri5) -> dict:
    """La tabella 2.5 del piano (dalla config sigillata) con gli orizzonti di Q, V e M letti dalla config dello Stadio 3."""
    t = p5.target()
    return {**p5.sezione("sincronizzazione").dati, "orizzonti": {"Q": t.h, "V": t.h_v, "M": t.h_quanto}, "soglie": {"Q": t.k_q, "V": t.k_v}}


def lavori_pieghe(c: DA.Costruito5, p5: Parametri5, livello: str, cartella: Path) -> list[dict]:
    """Un lavoro per piega (argomenti di ``calcolo.lavora_piega``): il mondo, le sole righe di C1 che servono, la piega, i livelli e la cartella di uscita della piega."""
    return [{"mondo5": c.mondo, "c1": c.c1[C4.ANNO_FOLD[f]], "f": f, "livello": livello, "livello_base": p5.livello_base(livello),
             "cartella": US.cartella_piega(cartella, C4.ANNO_FOLD[f])} for f in C4.FOLD]


def esegui(asset: str, d0: dt.date, d1: dt.date, etichette: dict[str, str], livello: str | None, prova: bool, p5: Parametri5 | None = None,
           percorsi: DA.Percorsi5 | None = None, partner_minuto: dict[str, Path] | None = None, uscita: Path | None = None,
           costruito: DA.Costruito5 | None = None, processi: int | None = None) -> Path:
    """Esegue lo stadio per un asset. ``etichette``: «dati» (1.2), «input» (2), «prep» (1.4), «s03» (3), «s04» (4). ``livello`` None = il predefinito della config (esteso).
    Non esistono le repliche (errore duro dichiarato in goal_train). Per i test: ``percorsi`` (file di ingresso), ``uscita`` (cartella) e ``costruito`` (mondo già costruito)
    sostituiscono i percorsi derivati dalla config e la lettura dei dati; ``processi`` (predefinito: quelli della config) è il numero di processi delle pieghe."""
    TH.un_thread()                                       # ogni libreria nativa a un thread, davvero e controllato (ERRATA 60)
    t0 = time.time()
    p5 = p5 if p5 is not None else parametri()
    liv = livello if livello is not None else p5.livello_predefinito
    p5.controlla_livello(liv, prova)
    mercato = p5.mercato_di(asset)
    n_proc = processi if processi is not None else p5.pieghe_in_parallelo
    from pipeline.goal_train import chiusura_codice
    codice = versione_codice()
    chiusura = chiusura_codice(MODULO)
    if not prova and not codice["albero_pulito"]:
        raise ConfigError(f"le uscite ufficiali vogliono l'albero pulito (modifiche: {codice['modifiche']}); per una prova usare --prova")
    controllo_costi = controlla_costi()
    libro = impronta_libro(carica(asset))                # D3: sha del libro dei costi e del lettore nel manifest
    perc = percorsi if percorsi is not None else DA.percorsi_uscite(asset, d0, d1, etichette, p5, partner_minuto)
    guardia = None
    if not prova and percorsi is None:
        guardia = controlla_ingressi_definitivi(perc, p5)
    out = uscita if uscita is not None else cartella_uscite(asset, d0, d1, etichetta_uscita(codice["commit"], liv, p5, prova))
    if out.exists() and not prova:
        raise ConfigError(f"{out} esiste già: le uscite ufficiali non si sovrascrivono")
    out.mkdir(parents=True, exist_ok=True)
    c = costruito if costruito is not None else DA.costruisci_mondo5(asset, perc, p5)
    mondo = c.mondo.m
    esame_ns = taglio_ns(p5.esame_dal)
    if int(mondo.ts.max()) >= esame_ns:
        raise ConfigError(f"{mercato}: riga con istante >= esame_dal in memoria")
    con_verso = p5.con_verso(mercato)
    risultati = CL.esegui_in_processi(CL.lavora_piega, lavori_pieghe(c, p5, liv, out), n_proc)
    per_anno = {r["anno"]: r for r in risultati}
    if sorted(per_anno) != p5.anni:
        raise ConfigError(f"{mercato}: pieghe calcolate {sorted(per_anno)} diverse da quelle dichiarate {p5.anni}")
    sinc = sincronizzazione(p5)
    scrivi_json(US.nativo({"mercato": mercato, "livello": liv, "candidato_verso": CANDIDATO_VERSO if con_verso else None, "candidato_quanto": CANDIDATO_QUANTO,
                                "pieghe": {str(a): r["misure"] for a, r in per_anno.items()}, "sincronizzazione": sinc}), out / "misure.json")
    scrivi_json(US.nativo(verso_json(p5, mercato)), out / "verso.json")
    for a in p5.anni:                                   # lo schema si controlla sui file scritti, prima di dichiarare l'esito
        SC.controlla_piega(US.cartella_piega(out, a), con_verso, esame_ns)
    attese = US.uscite_attese(p5.anni, con_verso)
    uscite = {n: sha256_file(out / n) for n in attese}
    picco_principale = CL.picco_mb()
    picco = max([picco_principale] + [r["picco_mb"] for r in risultati])
    manifesto = {
        "schema": SCHEMA, "step": NOME_STEP, "asset": asset, "mercato": mercato,
        "finestra": {"da": str(d0), "a": str(d1), "nome": nome_finestra(d0, d1)}, "livello": liv, "livello_base_verso": p5.livello_base(liv) if con_verso else None, "prova": prova,
        "candidato_verso": CANDIDATO_VERSO if con_verso else None, "candidato_quanto": CANDIDATO_QUANTO, "esito": "passa", "durata_s": round(time.time() - t0, 2),
        "picco_memoria_mb": round(picco, 1), "picco_memoria_processo_principale_mb": round(picco_principale, 1),
        "processi": {"pieghe_in_parallelo": n_proc, "metodo": "spawn" if n_proc > 1 else "in questo processo", "thread_per_processo": 1},
        "ingressi": {"etichette": etichette, "dati": c.info, "config": {"percorso": str(p5.percorso), "sha256": p5.sha256},
                     "config_s04": {"sha256": p5.p4.sha256}, "config_s03": {"sha256": p5.p3.sha256}, "esame_dal": p5.esame_dal,
                     "righe_massime_lette_ts": int(c.info["ts_massimo"]), "stadio4_definitivo": guardia},
        "target": {"h": p5.target().h, "nome_quando": p5.target().nome_q, "nome_verso": p5.target().nome_v if con_verso else None, "nome_quanto": p5.target().nome_m},
        "colonne": mondo.colonne, "sincronizzazione": sinc,
        "codice": {"commit": codice["commit"], "albero_pulito": codice["albero_pulito"], "modifiche": codice["modifiche"], "chiusura": chiusura},
        "ambiente": {**ambiente(), "modelli": versioni_modelli()}, "controllo_costi": controllo_costi, "libro_costi": libro, "parametri": p5.dati,
        "pieghe": {str(a): {k: v for k, v in r.items() if k not in ("misure", "anno", "f")} for a, r in per_anno.items()},
        "uscite": {n: {"sha256": s} for n, s in uscite.items()},
    }
    scrivi_json(US.nativo(manifesto), out / "manifest.json")
    return out
