"""Stadio 3 di goal_train, pronto e NON collegato: etichette (3.2), controllo e post-filtro (3.3), misura Δ in r = 0 e regola del
plateau (livello esteso).

    esegui(asset, d0, d1, etichetta_input, etichetta_prep, livello, prova) -> cartella di uscita

Ingressi: ``prep.parquet`` dello stadio 1.4 e ``input.parquet`` dello stadio 2 (le 93 colonne), tutto fino a ``esame_dal`` escluso.
Uscita (``<radice_uscite>/<asset>/s03_etichette/<finestra>/<commit7|prova>/``):

    etichette/<cella>.parquet   ``Esiti.salva`` della ricerca, una per cella del livello
    controlli.json              3.3, una voce per cella
    misura.json                 Δ per cella e piega (r = 0)
    plateau.json                la regola del plateau (esteso e completo)
    finali.json                 le etichette finali (valore scelto in config) e il loro sha256
    shap.json                   solo esteso: SHAP del GBM pieno sulle celle finali (controllo, SWEEP_PIANO 3.4, informazione)
    manifest.json               impronta degli ingressi, codice (pipeline e ricerca), parametri, sha256 delle uscite

Il collegamento a goal_train si fa dopo il revisore-critico (regola di Dennis): serve una riga in ``goal_train.STADI`` e un ramo in
``OperatoriPipeline.esegui``, e ``codice_stadio()`` (non la sola chiusura degli import ``pipeline.*``) per l'impronta del codice.
"""
from __future__ import annotations

import ast
import datetime as dt
import json
import resource
import time
from pathlib import Path

import numpy as np

from pipeline.comune.config import RADICE_REPO, ConfigError, controlla_costi, carica, sha256_file
from pipeline.comune.manifesto import _git, ambiente, scrivi_json, versione_codice
from pipeline.s01_dati.s1_2_continui import nome_finestra
from pipeline.s03_etichette import controlli as CT
from pipeline.s03_etichette import dati as DA
from pipeline.s03_etichette import etichette as ET
from pipeline.s03_etichette import ingressi as IN
from pipeline.s03_etichette import misura as MI
from pipeline.s03_etichette import plateau as PL
from pipeline.s03_etichette import riferimento as RF
from pipeline.s03_etichette.parametri import LIVELLI, Parametri, parametri

NOME_STEP = "s03_etichette"
SCHEMA = "s03_etichette_v1"
MODULO = "pipeline.s03_etichette.stadio"


class ParametriDaAggiornare(ConfigError):
    """La regola del plateau sull'esteso adotterebbe un vicino del valore in config: la config va cambiata e risigillata."""


# ------------------------------------------------------------------------------------------------ codice
def _file_modulo(nome: str, radice: Path) -> Path | None:
    p = radice.joinpath(*nome.split("."))
    if p.with_suffix(".py").is_file():
        return p.with_suffix(".py")
    if (p / "__init__.py").is_file():
        return p / "__init__.py"
    return None


def _importati(sorgente: str, radice: Path) -> set[str]:
    trovati: set[str] = set()
    for nodo in ast.walk(ast.parse(sorgente)):
        if isinstance(nodo, ast.Import):
            trovati.update(a.name for a in nodo.names if a.name.split(".")[0] in ("pipeline", "research"))
        elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module and nodo.module.split(".")[0] in ("pipeline", "research"):
            trovati.add(nodo.module)
            for a in nodo.names:
                if _file_modulo(f"{nodo.module}.{a.name}", radice) is not None:
                    trovati.add(f"{nodo.module}.{a.name}")
    return trovati


def codice_stadio(modulo: str = MODULO, radice: Path | None = None) -> dict[str, str]:
    """{percorso relativo: sha256} dei file Python raggiungibili dagli import di ``pipeline.s03_etichette.stadio``, sia di
    ``pipeline.*`` sia di ``research.*`` (le funzioni congelate delle etichette stanno nella ricerca): è l'impronta del codice
    dello stadio. ``goal_train`` e ``__main__`` non ne fanno parte."""
    base = radice if radice is not None else RADICE_REPO
    visti: dict[str, Path] = {}
    coda = [modulo]
    while coda:
        m = coda.pop()
        if m in visti or m in ("pipeline.goal_train", "pipeline.__main__"):
            continue
        f = _file_modulo(m, base)
        if f is None:
            raise ConfigError(f"modulo {m} non trovato sotto {base}")
        visti[m] = f
        parti = m.split(".")
        for i in range(1, len(parti)):
            pad = _file_modulo(".".join(parti[:i]), base)
            if pad is not None and pad.name == "__init__.py":
                visti.setdefault(".".join(parti[:i]), pad)
        coda.extend(_importati(f.read_text(encoding="utf-8"), base))
    return {str(f.relative_to(base)): sha256_file(f) for f in sorted(visti.values())}


def impronte_fonti(livello: str) -> dict[str, str | None]:
    """Impronte delle fonti della ricerca che entrano nello stadio e non stanno nei file di config degli asset: cluster delle
    rappresentanti, file congelato di σ (null se non serve al livello), sha della config dello stadio e uscita dello sweep."""
    p = parametri()
    pl = p.sezione("plateau")
    sigma = None
    if livello != "rapido":
        sigma = sha256_file(PL.percorso_sigma(p)) if PL.percorso_sigma(p).is_file() else None
    return {"config_s03": p.sha256, "cluster": p.sezione("ingressi")["cluster"]["sha256"], "sigma_null": sigma,
            "sigma_null_dichiarato": pl["file_sigma_sha256"], "livello": livello}


def modifiche_ricerca(chiusura: dict[str, str]) -> list[str]:
    """File di ``research/`` della chiusura del codice con modifiche non committate (o non tracciati): per le uscite ufficiali
    l'albero pulito deve coprire anche loro, non solo ``pipeline/`` e ``tests/``."""
    files = [f for f in chiusura if f.startswith("research/")]
    if not files:
        return []
    return [r for r in _git("status", "--porcelain", "--", *files).splitlines() if r.strip()]


# ------------------------------------------------------------------------------------------------ ingressi e uscite
def cartella_uscite(asset: str, d0: dt.date, d1: dt.date, etichetta: str) -> Path:
    cfg = carica(asset)
    return RADICE_REPO / cfg.comune["radice_uscite"] / asset / NOME_STEP / nome_finestra(d0, d1) / etichetta


def _cartella_ingresso(asset: str, cartella: str, d0: dt.date, d1: dt.date, etichetta: str) -> Path:
    cfg = carica(asset)
    return RADICE_REPO / cfg.comune["radice_uscite"] / asset / cartella / nome_finestra(d0, d1) / etichetta


def controlla_ingresso(c: Path, file: str, ufficiale: bool) -> dict:
    """Uscita di uno stadio a monte: esito passa, sha256 del file uguale al manifest e, se ufficiale, verifica passata."""
    try:
        man = json.loads((c / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError(f"ingresso assente o illeggibile: {c} ({e})") from e
    if man.get("esito") != "passa":
        raise ConfigError(f"{c}: lo stadio a monte non è passato")
    sha = sha256_file(c / file)
    if sha != man["uscite"][file]["sha256"]:
        raise ConfigError(f"{c / file}: sha256 diverso dal manifest")
    if ufficiale:
        try:
            ok = bool(json.loads((c / "verifica.json").read_text(encoding="utf-8")).get("passa"))
        except (OSError, json.JSONDecodeError):
            ok = False
        if not ok:
            raise ConfigError(f"{c}: verifica.json assente o non passata (uscita ufficiale)")
    return {"percorso": str(c / file), "sha256": sha}


def uscite_attese(p: Parametri, mercato: str, livello: str) -> list[str]:
    """Nomi (relativi alla cartella di uscita) dei file che lo stadio scrive, per mercato e livello."""
    return ([f"etichette/{c.nome}.parquet" for c in p.celle(livello, mercato)]
            + ["controlli.json", "misura.json", "plateau.json", "finali.json"] + (["shap.json"] if livello == "esteso" else []))


def _nativo(o):
    """Python puro (numpy -> int/float/list, tuple -> stringhe) per i JSON di uscita."""
    if isinstance(o, dict):
        return {("-".join(map(str, k)) if isinstance(k, tuple) else str(k)): _nativo(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_nativo(v) for v in o]
    if isinstance(o, np.ndarray):
        return [_nativo(v) for v in o.tolist()]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    return o


def voce_goal_train(asset: str, livello: str | None = None, p: Parametri | None = None) -> dict:
    """La riga di ``goal_train.STADI`` per questo stadio e questo asset (forma delle altre: cartella di uscita, file d'uscita, modulo,
    se è una verifica). I file d'uscita dipendono da mercato e livello, quindi la riga si costruisce per asset."""
    p = p if p is not None else parametri()
    liv = livello if livello is not None else p.livello_predefinito
    return {"cartella": NOME_STEP, "uscite": uscite_attese(p, p.mercato_di(asset), liv), "modulo": MODULO, "verifica": False}


# ------------------------------------------------------------------------------------------------ esecuzione
def esegui(asset: str, d0: dt.date, d1: dt.date, etichetta_input: str, etichetta_prep: str, livello: str | None,
           prova: bool, p: Parametri | None = None, percorso_prep: Path | None = None, percorso_input: Path | None = None,
           uscita: Path | None = None) -> Path:
    """Esegue lo stadio per un asset. ``livello`` None = il predefinito della config (esteso). Esteso e completo esigono il file
    congelato della scala del null (errore duro se manca); il rapido serve alle prove e non applica la regola.

    ``percorso_prep``, ``percorso_input`` e ``uscita`` sostituiscono i percorsi derivati dalla config (solo per prove su fixture)."""
    t0 = time.time()
    p = p if p is not None else parametri()
    liv = livello if livello is not None else p.livello_predefinito
    if liv not in LIVELLI:
        raise ConfigError(f"livello «{liv}» sconosciuto")
    if liv != p.livello_predefinito and not prova:
        raise ConfigError(f"livello {liv}: in goal_train va sempre il livello più alto ({p.livello_predefinito}); gli altri "
                          "servono solo alle prove (--prova)")
    mercato = p.mercato_di(asset)
    PL.controlla_costanti_della_regola(p)
    codice = versione_codice()
    chiusura = codice_stadio()
    sporchi_ricerca = modifiche_ricerca(chiusura)
    if not prova and (not codice["albero_pulito"] or sporchi_ricerca):
        raise ConfigError(f"le uscite ufficiali vogliono l'albero pulito, anche per i file di research/ della chiusura del codice "
                          f"(modifiche: {codice['modifiche'] + sporchi_ricerca}); per una prova usare --prova")
    sigma = PL.carica_sigma(p) if liv != "rapido" else None          # esteso e completo: errore duro se manca, PRIMA di calcolare
    controllo_costi = controlla_costi()
    c_prep = _cartella_ingresso(asset, "3_prep", d0, d1, etichetta_prep)
    c_in = _cartella_ingresso(asset, "2_input", d0, d1, etichetta_input)
    in_prep = controlla_ingresso(c_prep, "prep.parquet", not prova) if percorso_prep is None else \
        {"percorso": str(percorso_prep), "sha256": sha256_file(percorso_prep)}
    in_input = controlla_ingresso(c_in, "input.parquet", not prova) if percorso_input is None else \
        {"percorso": str(percorso_input), "sha256": sha256_file(percorso_input)}
    out = uscita if uscita is not None else cartella_uscite(asset, d0, d1, "prova" if prova else codice["commit"][:7])
    if out.exists() and not prova:
        raise ConfigError(f"{out} esiste già: le uscite ufficiali non si sovrascrivono")
    dec = p.sezione("decisione")
    ctx = DA.carica_contesto(mercato, Path(in_prep["percorso"]), p.esame_dal, int(dec["passo_tavola_minuti"]))
    cart_e = out / "etichette"
    cart_e.mkdir(parents=True, exist_ok=True)
    finali = {f: p.scelta(f).nome for f in p.famiglie_mercato(mercato)}
    nomi_livello = {c.nome for c in p.celle(liv, mercato)}
    fuori = sorted(n for n in finali.values() if n not in nomi_livello)
    if fuori:
        raise ConfigError(f"livello {liv}: le etichette finali {fuori} (valore scelto) non stanno nella griglia del livello")
    # 3.2 + 3.3: calcolo e controllo di ogni cella, poi scrittura
    rapporto_controlli, voci = {}, {}
    for cella in p.celle(liv, mercato):
        t1 = time.time()
        cfg = ET.cfg_cella(p, cella)
        E, _extra = ET.calcola_cella(ctx, cfg)
        rapporto_controlli[cella.nome] = CT.controlla_cella(p, ctx, cella, cfg, E, finale=cella.nome in finali.values())
        E.salva(cart_e / f"{cella.nome}.parquet")
        voci[cella.nome] = {"righe": E.n, "righe_valide": int(np.isfinite(E.y).sum()), "durata_s": round(time.time() - t1, 2)}
        del E
    scrivi_json(_nativo({"mercato": mercato, "livello": liv, "celle": rapporto_controlli, "passa": True}), out / "controlli.json")
    # misura Δ (r = 0) e regola del plateau
    IN.carica_X(p, ctx, Path(in_input["percorso"]))
    shap_su = {n: f for f, n in finali.items()} if liv == "esteso" else None       # SHAP: controllo del solo esteso (SWEEP_PIANO 3.4)
    gruppi = IN.gruppi_per_shap(asset, ctx.colonne) if shap_su else None
    misure, shap = MI.misura_livello(p, ctx, liv, cart_e, shap_su, gruppi)
    if shap_su:
        scrivi_json(_nativo({"mercato": mercato, "livello": liv, "informazione": "controllo, non un criterio (SWEEP_PIANO 3.4)",
                             "celle": shap}), out / "shap.json")
    scrivi_json(_nativo({"mercato": mercato, "livello": liv, "repliche": 0, "colonne": ctx.colonne, "celle": misure}), out / "misura.json")
    plateau_json: dict = {"mercato": mercato, "livello": liv, "applicata": False,
                          "nota": "solo esteso e completo applicano la regola; il rapido serve alle prove"}
    if sigma is not None:
        plateau_json.update({"applicata": True, "profili": PL.profili_mercato(p, misure, sigma[mercato], mercato, liv),
                             "sha256_sigma": sha256_file(PL.percorso_sigma(p)),
                             "nota": "profili del centro in questo mercato; la decisione (adottare un vicino o mantenere il "
                                     "centro) si prende fra i mercati con plateau.decisione_da_uscite dopo l'ultimo asset"})
    scrivi_json(_nativo(plateau_json), out / "plateau.json")
    finali_json = {"mercato": mercato, "livello": liv, "etichette": {
        f: {"cella": n, "file": f"etichette/{n}.parquet", "sha256": sha256_file(cart_e / f"{n}.parquet")}
        for f, n in finali.items()}}
    scrivi_json(finali_json, out / "finali.json")
    uscite = {n: sha256_file(out / n) for n in uscite_attese(p, mercato, liv)}
    manifesto = {
        "schema": SCHEMA, "step": NOME_STEP, "asset": asset, "mercato": mercato,
        "finestra": {"da": str(d0), "a": str(d1), "nome": nome_finestra(d0, d1)}, "livello": liv, "prova": prova,
        "esito": "passa", "durata_s": round(time.time() - t0, 2),
        "picco_memoria_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "ingressi": {"prep": in_prep, "input": in_input, "etichetta_prep": etichetta_prep, "etichetta_input": etichetta_input,
                     "config": {"percorso": str(p.percorso), "sha256": p.sha256},
                     "cluster": p.sezione("ingressi")["cluster"].dati,
                     "sigma_null": None if sigma is None else {"percorso": str(PL.percorso_sigma(p)),
                                                                 "sha256": sha256_file(PL.percorso_sigma(p))},
                     "esame_dal": p.esame_dal, "righe_massime_lette_ts": int(ctx.ts.max())},
        "codice": {"commit": codice["commit"], "albero_pulito": codice["albero_pulito"] and not sporchi_ricerca,
                   "modifiche": codice["modifiche"] + sporchi_ricerca, "chiusura": chiusura},
        "ambiente": ambiente(), "controllo_costi": controllo_costi, "parametri": p.dati,
        "etichette": voci, "finali": finali, "colonne_ingresso": ctx.colonne,
        "uscite": {n: {"sha256": s} for n, s in uscite.items()},
    }
    scrivi_json(_nativo(manifesto), out / "manifest.json")
    return out


def controlla_decisione(p: Parametri, cartelle: dict[str, Path], livello: str = "esteso", prova: bool = False) -> dict:
    """Dopo l'ultimo asset: la regola fra i mercati (tutti quelli dichiarati, salvo ``prova``; stesso livello, config e commit).
    Errore duro (``ParametriDaAggiornare``) se l'esito (vicino adottato, o centro della griglia) non è il 'valore_scelto' di
    config: la config va cambiata, risigillata e lo stadio rifatto. Altrimenti restituisce le decisioni."""
    dec = PL.decisione_da_uscite(p, cartelle, livello, prova)
    sweep = RF.uscita_sweep(p, obbligatoria=(livello == "esteso" and not prova))
    if sweep is not None:
        confronto = RF.confronta_decisioni(dec, sweep, livello)
        if not confronto["passa"]:
            raise ConfigError(f"le decisioni fra i mercati non coincidono con quelle della corsa SWEEP: {confronto['diverse']}")
    da_aggiornare = PL.coerenza_con_la_config(p, dec)
    if da_aggiornare:
        raise ParametriDaAggiornare("la regola del plateau dà un esito diverso dal valore scelto in config: "
                                    + "; ".join(da_aggiornare) + " — aggiornare 'valore_scelto' in pipeline/config/s03_etichette.json, "
                                    "risigillare e rifare")
    return dec
