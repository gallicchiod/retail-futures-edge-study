"""Regola del plateau (SWEEP_PIANO.md sezione 7) applicata dal livello esteso con la scala del null letta da un file congelato.

La ricerca (lo sweep fine) produce, una volta sola, la deviazione standard del null σ di ogni cella (R = 99 repliche con
modelli riallenati su etichette mescolate); in goal_train non si rifà il null (costerebbe cento volte la misura): si legge
``pipeline/config/s03_sigma_null.json``, di cui la config dichiara lo sha256. **Il file oggi non esiste: il codice lo esige**
(errore duro ``SigmaMancante`` se il file, il suo sha256 in config o una cella mancano o non sono validi).

La regola è quella della ricerca (``research.s03_etichette.sw_regola``), importata e non copiata. Formato del file:

    {"schema": "s03_sigma_null_v1", "livello": "esteso", "repliche": 99, "ddof": 1,
     "mercati": {"MNQ": {"Q_h30_k075": 0.0012, ...}, "MES": {...}, "MGC": {...}},
     "origine": {"piano_sha256": "...", "commit": "...", "uscita": "..."}}

con una σ > 0 finita per ogni cella dell'esteso di quel mercato (TB solo MGC).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from pipeline.comune.config import RADICE_REPO, ConfigError, sha256_file
from pipeline.s03_etichette.parametri import Parametri
from pipeline.s03_etichette.congelato import misura_pieghe as RM
from pipeline.s03_etichette.congelato import regola_plateau as SR

SCHEMA_SIGMA = "s03_sigma_null_v1"


class SigmaMancante(ConfigError):
    """Il file congelato della scala del null manca, non torna con lo sha256 della config o non è valido."""


def percorso_sigma(p: Parametri) -> Path:
    return RADICE_REPO / p.sezione("plateau")["file_sigma"]


def carica_sigma(p: Parametri, percorso: Path | None = None, sha_atteso: str | None = None) -> dict[str, dict[str, float]]:
    """{mercato: {cella: σ}} dal file congelato. Errore duro se manca, se lo sha256 non è dichiarato o non torna, se lo schema
    è diverso o se una cella dell'esteso manca o ha σ non finita o ≤ 0."""
    pl = p.sezione("plateau")
    f = percorso if percorso is not None else percorso_sigma(p)
    atteso = sha_atteso if sha_atteso is not None else pl["file_sigma_sha256"]
    if not f.is_file():
        raise SigmaMancante(f"{f}: il file congelato della scala del null (σ per cella) non esiste: lo produce la ricerca "
                            "(sweep fine dello Stadio 3); senza di lui il livello esteso non applica la regola del plateau")
    if not isinstance(atteso, str) or not atteso:
        raise SigmaMancante("plateau.file_sigma_sha256 non è dichiarato in s03_etichette.json: va scritto (e la config "
                            "risigillata) quando la ricerca consegna il file")
    visto = sha256_file(f)
    if visto != atteso:
        raise SigmaMancante(f"{f}: sha256 {visto} diverso da quello dichiarato in config ({atteso})")
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise SigmaMancante(f"{f}: illeggibile ({e})") from e
    if d.get("schema") != SCHEMA_SIGMA or d.get("livello") != "esteso" or "mercati" not in d:
        raise SigmaMancante(f"{f}: schema diverso da {SCHEMA_SIGMA} o livello diverso da esteso")
    org = pl["sigma_origine"]
    if d.get("repliche") != int(org["repliche"]) or d.get("ddof") != int(org["ddof"]):
        raise SigmaMancante(f"{f}: repliche/ddof {d.get('repliche')}/{d.get('ddof')} diversi da quelli dichiarati "
                            f"({org['repliche']}/{org['ddof']})")
    o = d.get("origine")
    if not isinstance(o, dict) or o.get("piano_sha256") != org["piano_sha256"]:
        raise SigmaMancante(f"{f}: origine.piano_sha256 diverso dal piano SWEEP sigillato ({org['piano_sha256'][:8]}…)")
    if not isinstance(o.get("commit"), str) or o["commit"] != org["commit"]:
        raise SigmaMancante(f"{f}: origine.commit {o.get('commit')!r} diverso dal commit della corsa SWEEP ({org['commit'][:8]}…)")
    mancanti_m = sorted({m for fam in p.dati["etichette"] for m in p.sezione("etichette")[fam]["mercati"]} - set(d["mercati"]))
    if mancanti_m:
        raise SigmaMancante(f"{f}: mercati mancanti {mancanti_m}")
    out: dict[str, dict[str, float]] = {}
    for m, celle in d["mercati"].items():
        out[m] = {}
        for cella in p.celle("esteso", m):
            if cella.nome not in celle:
                raise SigmaMancante(f"{f}: σ mancante per {m}/{cella.nome}")
            s = celle[cella.nome]
            if not isinstance(s, (int, float)) or not np.isfinite(s) or s <= 0:
                raise SigmaMancante(f"{f}: σ non valida per {m}/{cella.nome}: {s!r}")
            out[m][cella.nome] = float(s)
    return out


def controlla_costanti_della_regola(p: Parametri) -> None:
    """Le costanti della config devono coincidere con quelle della regola della ricerca (3σ, 4 pieghe)."""
    pl = p.sezione("plateau")
    if float(pl["tolleranza_sigma"]) != SR.TOLL or int(pl["minimo_pieghe"]) != SR.MIN_FOLD:
        raise ConfigError(f"plateau: tolleranza/pieghe della config ({pl['tolleranza_sigma']}, {pl['minimo_pieghe']}) diverse da "
                          f"quelle della regola della ricerca ({SR.TOLL}, {SR.MIN_FOLD})")


def decisioni(p: Parametri, misure: dict[str, dict[str, dict]], sigma: dict[str, dict[str, float]], livello: str = "esteso",
              parziale: bool = False) -> dict:
    """La regola per ogni etichetta. ``misure``: {mercato: {cella: misura_cella}} (r = 0). Restituisce {famiglia: decisione}
    con le chiavi di ``sw_regola.decisione`` più ``centro``, ``adotta_nome``, ``mercati``. Con un solo mercato (TB) la regola non
    decide: il centro si tiene e si riporta il profilo (SWEEP_PIANO 7.5)."""
    controlla_costanti_della_regola(p)
    out: dict[str, dict] = {}
    for fam in p.dati["etichette"]:
        dichiarati = list(p.sezione("etichette")[fam]["mercati"])
        mancanti = [m for m in dichiarati if m not in misure]
        if mancanti and not parziale:
            raise ConfigError(f"{fam}: la decisione manca dei mercati dichiarati {mancanti} (solo con --prova si decide su una parte)")
        mercati = [m for m in dichiarati if m in misure]
        if not mercati:
            continue
        cel = p.celle_etichetta(fam, livello)
        per_idx = {c.idx: c for c in cel}
        per_m = {m: _griglia(cel, misure[m], sigma[m]) for m in mercati}
        c0 = p.centro(fam).idx
        d = SR.decisione(per_m, c0, lambda idx, fam=fam: p.vicini(fam, idx, livello), lambda idx: per_idx[idx].chiave_pareggio)
        d["famiglia"], d["livello"], d["mercati"] = fam, livello, mercati
        d["centro"] = per_idx[c0].nome
        d["adotta_nome"] = None if d["adotta"] is None else per_idx[d["adotta"]].nome
        out[fam] = d
    return out


def profili_mercato(p: Parametri, misure_m: dict[str, dict], sigma_m: dict[str, float], mercato: str, livello: str = "esteso") -> dict:
    """Profilo del centro di ogni etichetta in UN mercato (PLATEAU, PENDIO, PICCO_ISOLATO, NON_VALUTABILE; SWEEP_PIANO 7.3). La
    decisione (adottare un vicino o mantenere il centro) si prende fra i mercati: ``decisioni`` / ``decisione_da_uscite``."""
    controlla_costanti_della_regola(p)
    out = {}
    for fam in p.famiglie_mercato(mercato):
        cel = p.celle_etichetta(fam, livello)
        g = _griglia(cel, misure_m, sigma_m)
        out[fam] = SR.profilo(g, p.centro(fam).idx, lambda idx, fam=fam: p.vicini(fam, idx, livello))
    return out


def _griglia(cel, misure_m: dict[str, dict], sigma_m: dict[str, float]) -> dict:
    dpf = np.array([misure_m[c.nome]["delta"] for c in cel], float)
    mis = np.array([misure_m[c.nome]["misurabile"] for c in cel], bool)
    delta = np.array([RM.delta_cella(misure_m[c.nome]["delta"], misure_m[c.nome]["misurabile"]) for c in cel])
    sig = np.array([sigma_m[c.nome] for c in cel], float)
    return SR.griglia_da_matrici([c.idx for c in cel], dpf, mis, delta, sig, np.isfinite(sig) & (sig > 0))


def leggi_misura(percorso: Path) -> dict[str, dict]:
    """``misura.json`` di un mercato -> {cella: {campo: array}} (None -> NaN), pronto per le funzioni della regola."""
    d = json.loads(percorso.read_text(encoding="utf-8"))
    out = {}
    for nome, v in d["celle"].items():
        out[nome] = {"delta": np.array([np.nan if x is None else x for x in v["delta"]], float),
                     "misurabile": np.array(v["misurabile"], bool)}
    return out


def origine_uscita(cartella: Path) -> dict:
    """Livello, sha256 della config, commit e prova dal ``manifest.json`` di un'uscita dello stadio."""
    try:
        m = json.loads((cartella / "manifest.json").read_text(encoding="utf-8"))
        return {"livello": m["livello"], "config": m["ingressi"]["config"]["sha256"], "commit": m["codice"]["commit"],
                "prova": m["prova"], "mercato": m["mercato"]}
    except (OSError, json.JSONDecodeError, KeyError) as e:
        raise ConfigError(f"{cartella}: manifest.json dello stadio illeggibile o incompleto ({e!r})") from e


def decisione_da_uscite(p: Parametri, cartelle: dict[str, Path], livello: str = "esteso", prova: bool = False) -> dict:
    """La decisione fra i mercati: ``cartelle`` = {mercato: cartella d'uscita dello stadio} con ``misura.json`` e ``manifest.json``;
    la scala del null viene dal file congelato. Errore duro se le misure non vengono dallo stesso livello, dalla stessa config e
    dallo stesso commit, o se manca un mercato dichiarato di un'etichetta (salvo ``prova``). È il passo che goal_train fa dopo
    l'ultimo asset."""
    origini = {m: origine_uscita(c) for m, c in cartelle.items()}
    for m, o in origini.items():
        if o["mercato"] != m:
            raise ConfigError(f"{cartelle[m]}: l'uscita è del mercato {o['mercato']}, non di {m}")
        if o["livello"] != livello:
            raise ConfigError(f"{m}: la misura viene dal livello {o['livello']}, la decisione è del livello {livello}")
        if o["config"] != p.sha256:
            raise ConfigError(f"{m}: la misura è stata fatta con una config diversa da quella attuale")
    for chiave in ("commit", "prova"):
        if len({o[chiave] for o in origini.values()}) > 1:
            raise ConfigError(f"le misure dei mercati hanno {chiave} diversi: { {m: o[chiave] for m, o in origini.items()} }")
    sigma = carica_sigma(p)
    misure = {m: leggi_misura(c / "misura.json") for m, c in cartelle.items()}
    return decisioni(p, misure, {m: sigma[m] for m in misure}, livello, parziale=prova)


def coerenza_con_la_config(p: Parametri, dec: dict) -> list[str]:
    """Etichette per cui l'esito della regola (il vicino adottato, oppure il centro della griglia se MANTIENI) non è il valore
    scelto in config: il 'valore_scelto' va aggiornato e la config risigillata. Lista vuota se coincidono."""
    out = []
    for fam, d in dec.items():
        effettiva = d["adotta_nome"] if d["adotta_nome"] is not None else d["centro"]
        scelta = p.scelta(fam).nome
        if effettiva != scelta:
            out.append(f"{fam}: {scelta} -> {effettiva}")
    return out
