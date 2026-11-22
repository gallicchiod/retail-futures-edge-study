"""Guardia sugli ingressi definitivi (Dennis 02/11/2026, «Rigenerazione dopo ogni integrazione»): prima di partire, uno stadio controlla nel
manifest dei suoi ingressi che vengano da goal_train in modalità ufficiale, al livello previsto, con la verifica passata e con il codice e
la config sigillati attuali. Altrimenti errore duro (``IngressoNonDefinitivo``): i dati non definitivi non si possono usare per sbaglio.

Che cosa si controlla in una cartella di uscita di uno stadio ``S`` (manifest ``stadio_S.json`` scritto da goal_train):

1. la cartella non è «prova»; il manifest esiste, è di schema ``stadio_v1`` ed è dello stadio ``S``;
2. ``prova`` è falso;
3. il livello (``parametri.livello``) è fra quelli ammessi, se lo stadio ha livelli;
4. ogni file d'uscita registrato esiste e ha lo sha256 registrato;
5. il codice dello stadio nel manifest è identico alla chiusura attuale del suo modulo (se passata);
6. la config del mercato nel manifest (sha256 dei file letti e di ``pipeline/sigilli.json``) è identica a quella attuale (se passata);
7. il commit di goal_train del manifest è un antenato del commit attuale (se passata la funzione che lo decide);
8. ``manifest.json`` esiste ed è leggibile (altrimenti errore duro: nessun ripiego silenzioso) e le versioni delle librerie che registra (numpy, pandas,
   pyarrow, scikit-learn, shap, scipy, se presenti) sono quelle correnti (ERRATA 52, lezione d: l'uscita dipende da loro; non entrano nell'impronta);
9. la verifica dello stadio (``stadio_Sv.json`` + ``verifica.json`` con ``passa`` vero) esiste, è ufficiale e porta l'impronta di ``S``.

Il «commit attuale» è quello del codice: un commit che non tocca il codice dello stadio non lo invalida (come per il salto di
goal_train), perciò si confronta la chiusura del codice, non il numero del commit.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
from typing import Callable

from pipeline.comune.config import ConfigError, sha256_file

SCHEMA_STADIO = "stadio_v1"
LIBRERIE = ("numpy", "pandas", "pyarrow", "scikit-learn", "shap", "scipy")    # le versioni che il manifest dello stadio registra e la guardia confronta


class IngressoNonDefinitivo(ConfigError):
    """Un ingresso non viene da goal_train ufficiale, o non è al livello previsto, o la sua verifica non è passata, o codice e config non
    sono quelli attuali."""


@dataclass(frozen=True)
class Atteso:
    """Ciò che lo stadio a valle pretende dall'uscita di uno stadio a monte."""

    stadio: str                                          # id dello stadio a monte, per esempio «3»
    verifica: str | None                                 # id della sua verifica, per esempio «3v» (None: nessuna)
    livelli: tuple[str, ...] | None = None               # livelli ammessi nelle uscite ufficiali; None: lo stadio non ha livelli
    codice: dict[str, str] | None = None                 # chiusura attuale del codice dello stadio; None: non confrontata
    config: dict[str, str] | None = None                 # config attuale del mercato (sha256 dei file letti); None: non confrontata
    commit_ammesso: Callable[[str], bool] | None = None  # il commit del manifest è un antenato del commit attuale?


def _manifest(cartella: Path, stadio: str) -> dict:
    p = cartella / f"stadio_{stadio}.json"
    try:
        m = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise IngressoNonDefinitivo(f"{cartella}: manifest di stadio {p.name} assente o illeggibile ({e}): l'ingresso non viene da goal_train") from e
    if m.get("schema") != SCHEMA_STADIO or m.get("stadio") != stadio or "impronta" not in m or "uscite" not in m:
        raise IngressoNonDefinitivo(f"{p}: schema diverso da {SCHEMA_STADIO} o chiavi mancanti")
    return m


def controlla_librerie(cartella: Path, stadio: str) -> None:
    """``manifest.json`` deve esistere ed essere leggibile (altrimenti errore duro, corretto l'08/11/2026: prima il confronto tornava in silenzio) e le versioni
    di ``LIBRERIE`` che registra (``ambiente.pacchetti`` e ``ambiente.modelli``) devono essere quelle correnti: se una è diversa, errore duro. Una libreria non
    registrata (o ``null``) non si confronta."""
    try:
        man = json.loads((cartella / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise IngressoNonDefinitivo(f"{cartella}: manifest.json dello stadio {stadio} assente o illeggibile ({e}): le versioni delle librerie non si possono confrontare") from e
    amb = man.get("ambiente") or {}
    registrate = {**(amb.get("pacchetti") or {}), **(amb.get("modelli") or {})}
    diverse = []
    for nome in LIBRERIE:
        v = registrate.get(nome)
        if v is None:
            continue
        try:
            attuale = metadata.version(nome)
        except metadata.PackageNotFoundError:
            attuale = None
        if attuale != v:
            diverse.append(f"{nome} {v} nel manifest, {attuale} ora")
    if diverse:
        raise IngressoNonDefinitivo(f"{cartella}: le librerie dello stadio {stadio} non sono quelle correnti ({'; '.join(diverse)}): "
                                    "l'uscita va rigenerata con le versioni attuali")


def controlla_definitivo(cartella: Path, atteso: Atteso) -> dict:
    """Errore duro (``IngressoNonDefinitivo``) se l'uscita in ``cartella`` non è definitiva. Restituisce un riassunto per il manifest."""
    s = atteso.stadio
    if cartella.name == "prova" or cartella.name.startswith("prova_"):
        raise IngressoNonDefinitivo(f"{cartella}: cartella di prova, non definitiva (stadio {s})")
    m = _manifest(cartella, s)
    if m.get("prova") is not False:
        raise IngressoNonDefinitivo(f"{cartella}: stadio {s} eseguito con --prova (prova = {m.get('prova')!r})")
    liv = (m.get("parametri") or {}).get("livello")
    if atteso.livelli is not None and liv not in atteso.livelli:
        raise IngressoNonDefinitivo(f"{cartella}: stadio {s} al livello «{liv}», previsto uno fra {', '.join(atteso.livelli)}")
    for nome, sha in m["uscite"].items():
        f = cartella / nome
        if not f.is_file():
            raise IngressoNonDefinitivo(f"{cartella}: uscita {nome} registrata in stadio_{s}.json ma assente")
        if sha is not None and sha256_file(f) != sha:
            raise IngressoNonDefinitivo(f"{f}: sha256 diverso da stadio_{s}.json")
    if atteso.codice is not None and m.get("codice") != atteso.codice:
        diverse = sorted(set(m.get("codice") or {}) ^ set(atteso.codice)
                         | {k for k in atteso.codice if k in (m.get("codice") or {}) and m["codice"][k] != atteso.codice[k]})
        raise IngressoNonDefinitivo(f"{cartella}: il codice dello stadio {s} non è quello attuale (file diversi: {diverse[:5]}…)")
    if atteso.config is not None and (m.get("ingressi") or {}).get("config") != atteso.config:
        raise IngressoNonDefinitivo(f"{cartella}: la config sigillata dello stadio {s} non è quella attuale")
    controlla_librerie(cartella, s)
    commit = m.get("commit_goal_train")
    if atteso.commit_ammesso is not None and not atteso.commit_ammesso(str(commit)):
        raise IngressoNonDefinitivo(f"{cartella}: il commit {commit} di goal_train non è un antenato del commit attuale")
    if atteso.verifica is not None:
        v = _manifest(cartella, atteso.verifica)
        if v.get("prova") is not False:
            raise IngressoNonDefinitivo(f"{cartella}: la verifica {atteso.verifica} è stata eseguita con --prova")
        if (v.get("ingressi") or {}).get(f"impronta_{s}") != m["impronta"]:
            raise IngressoNonDefinitivo(f"{cartella}: la verifica {atteso.verifica} non porta l'impronta dello stadio {s} (altro lancio)")
        try:
            passa = bool(json.loads((cartella / "verifica.json").read_text(encoding="utf-8")).get("passa"))
        except (OSError, json.JSONDecodeError):
            passa = False
        if not passa:
            raise IngressoNonDefinitivo(f"{cartella}: verifica.json assente o non passata (stadio {atteso.verifica})")
    return {"cartella": str(cartella), "stadio": s, "livello": liv, "commit_goal_train": commit, "impronta": m["impronta"],
            "verifica": atteso.verifica}
