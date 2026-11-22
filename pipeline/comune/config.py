"""Configurazione della pipeline: file JSON letti senza default e controllati contro i sigilli.

Regole (delega, regole 5 e 8): un solo file di config per asset, più ``comune.json``, il calendario e l'elenco delle
eccezioni; nessun valore di ripiego nel codice; ogni chiave letta deve esistere; prima di calcolare lo sha256 di ogni
file letto deve coincidere con ``pipeline/sigilli.json``. Anche i due file esterni dei costi (``COSTI_IBKR.json`` e
il suo lettore) sono sigillati.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

RADICE_PIPELINE = Path(__file__).resolve().parents[1]
RADICE_REPO = RADICE_PIPELINE.parent
CARTELLA_CONFIG = RADICE_PIPELINE / "config"
FILE_SIGILLI = RADICE_PIPELINE / "sigilli.json"

# Public release: the config files hold no machine paths. A string value may contain ``${NAME}`` for one of these
# environment variables; it is replaced when the value is read, and an unset variable is a hard error (no default,
# no fallback). See pipeline/README.md, "Paths and environment variables".
VARIABILI_AMBIENTE = {
    "RFES_DATA_ROOT": "root of the input data (vendor minute bars and quotes, COT and calendars, IBKR volume files)",
    "RFES_OUTPUT_ROOT": "root of the stage outputs (and of the reference runs the verifications compare against)",
    "RFES_COSTS_FILE": "cost file (the private original, or the public data/costs_ibkr_public.json)",
    "RFES_COSTS_READER": "Python reader of the cost file (the private original, or pipeline/comune/costs_public_reader.py)",
}
_SEGNAPOSTO = re.compile(r"\$\{([A-Z_]+)\}")


class ConfigError(RuntimeError):
    """Configurazione assente, incompleta o diversa dal suo sigillo."""


def variabile(nome: str) -> str:
    """Value of one of the declared environment variables; hard error if it is unknown, unset or empty."""
    if nome not in VARIABILI_AMBIENTE:
        raise ConfigError(f"${{{nome}}}: not a declared environment variable ({sorted(VARIABILI_AMBIENTE)})")
    valore = os.environ.get(nome, "")
    if not valore:
        raise ConfigError(f"environment variable {nome} is not set: {VARIABILI_AMBIENTE[nome]} (no default)")
    return valore


def espandi(valore: Any) -> Any:
    """Replace every ``${NAME}`` in a string config value with its environment variable; other values unchanged."""
    if isinstance(valore, str) and "${" in valore:
        return _SEGNAPOSTO.sub(lambda m: variabile(m.group(1)), valore)
    return valore


def controlla_costi() -> str:
    """Cost check at the head of stages 3-5 (cost rule): exit code 0 or nothing starts (FAIL CLOSED).

    The checker is external to this repository: ``RFES_COSTS_CHECK`` is its command line (interpreter and script,
    separated by spaces); it is called with ``--repo <repository root>``. Unset variable = hard error."""
    comando = os.environ.get("RFES_COSTS_CHECK", "").split()
    if not comando:
        raise ConfigError("environment variable RFES_COSTS_CHECK is not set: command line of the cost checker "
                          "(interpreter and script); no stage that uses costs starts without it")
    r = subprocess.run([*comando, "--repo", str(RADICE_REPO)], capture_output=True, text=True)
    if r.returncode != 0:
        raise ConfigError(f"controllo_costi.py codice {r.returncode}: {r.stdout[-500:]} {r.stderr[-500:]}")
    return "uscita 0"


def sha256_file(percorso: Path) -> str:
    """sha256 di un file letto a blocchi."""
    h = hashlib.sha256()
    try:
        with open(percorso, "rb") as f:
            for blocco in iter(lambda: f.read(1 << 20), b""):
                h.update(blocco)
    except OSError as e:
        raise ConfigError(f"file non leggibile: {percorso} ({e})") from e
    return h.hexdigest()


@dataclass(frozen=True)
class Nodo:
    """Vista in sola lettura di un dizionario di config: una chiave assente è un errore, mai un default."""

    dati: dict
    percorso: str

    def __getitem__(self, chiave: str) -> Any:
        if not isinstance(self.dati, dict) or chiave not in self.dati:
            raise ConfigError(f"{self.percorso}: chiave «{chiave}» assente (nessun default)")
        valore = self.dati[chiave]
        return Nodo(valore, f"{self.percorso}.{chiave}") if isinstance(valore, dict) else espandi(valore)

    def __contains__(self, chiave: str) -> bool:
        return isinstance(self.dati, dict) and chiave in self.dati

    def chiavi(self) -> list[str]:
        """Chiavi del nodo, nell'ordine del file."""
        return list(self.dati)


def carica_json(percorso: Path) -> Nodo:
    """Legge un file JSON di config; errore duro se manca o non è valido."""
    if not percorso.exists():
        raise ConfigError(f"config assente: {percorso}")
    try:
        return Nodo(json.loads(percorso.read_text(encoding="utf-8")), percorso.name)
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError(f"{percorso}: config non leggibile ({e})") from e


@dataclass(frozen=True)
class Config:
    """Le quattro config di un asset più i percorsi dei file sigillati letti per costruirle."""

    asset: str
    comune: Nodo
    attivo: Nodo
    calendario: Nodo
    eccezioni: Nodo
    file_letti: dict[str, Path]


RUOLI_COSTI = ("costi_file", "costi_lettore")
FILE_COSTI_PUBBLICO = RADICE_REPO / "data" / "costs_ibkr_public.json"
LETTORE_COSTI_PUBBLICO = RADICE_PIPELINE / "comune" / "costs_public_reader.py"


def coppia_pubblica() -> dict[str, str]:
    """sha256 of the public cost file and of the public reader of this repository."""
    return {"costi_file": sha256_file(FILE_COSTI_PUBBLICO), "costi_lettore": sha256_file(LETTORE_COSTI_PUBBLICO)}


def chiave_sigillo(percorso: Path) -> str:
    """Nome del file nel sigillo: relativo a pipeline/ per le config, assoluto per i file esterni (i due file esterni
    dei costi non si sigillano per percorso ma come coppia, ``costi_ammessi``: vedi ``verifica_sigilli``)."""
    try:
        return str(percorso.resolve().relative_to(RADICE_PIPELINE))
    except ValueError:
        return str(percorso.resolve())


def verifica_sigilli(file_letti: dict[str, Path]) -> dict[str, str]:
    """Ogni file letto deve avere nel sigillo lo stesso sha256; restituisce {chiave: sha}.

    Public release: the two external cost files (roles ``costi_file`` and ``costi_lettore``) are checked as a pair
    against ``costi_ammessi`` of ``sigilli.json``, which declares the private pair the study used and the public pair
    of this repository. Any other pair is an error."""
    nodo = carica_json(FILE_SIGILLI)
    sigilli = nodo["file"]
    if not isinstance(sigilli, Nodo):
        raise ConfigError("sigilli.json: il campo «file» deve essere un oggetto")
    esito = {}
    for ruolo, percorso in file_letti.items():
        if ruolo in RUOLI_COSTI:
            continue
        chiave = chiave_sigillo(percorso)
        atteso = sigilli[chiave]
        trovato = sha256_file(percorso)
        if trovato != atteso:
            raise ConfigError(f"{chiave}: sha256 {trovato[:12]}… diverso dal sigillo {atteso[:12]}… "
                              "(una config cambiata va risigillata, con una voce in ERRATA)")
        esito[chiave] = trovato
    presenti = [r for r in RUOLI_COSTI if r in file_letti]
    if presenti:
        if len(presenti) != len(RUOLI_COSTI):
            raise ConfigError(f"cost files: both {RUOLI_COSTI} are needed, got {presenti}")
        coppia = {r: sha256_file(file_letti[r]) for r in RUOLI_COSTI}
        ammessi = nodo["costi_ammessi"]
        nomi = [n for n in ammessi.chiavi() if {r: ammessi[n][r] for r in RUOLI_COSTI} == coppia]
        if not nomi:
            raise ConfigError(f"cost file {coppia['costi_file'][:12]}… with reader {coppia['costi_lettore'][:12]}…: "
                              f"not a pair declared in sigilli.json costi_ammessi ({ammessi.chiavi()})")
        esito.update({f"{r} ({nomi[0]})": coppia[r] for r in RUOLI_COSTI})
    return esito


def carica(asset: str) -> Config:
    """Carica e verifica le config dell'asset passato come parametro (nessun asset ereditato da un altro)."""
    p_comune = CARTELLA_CONFIG / "comune.json"
    p_asset = CARTELLA_CONFIG / "asset" / f"{asset}.json"
    comune = carica_json(p_comune)
    attivo = carica_json(p_asset)
    if attivo["asset"] != asset:
        raise ConfigError(f"{p_asset.name}: il campo asset vale «{attivo['asset']}», non «{asset}»")
    p_cal = CARTELLA_CONFIG / attivo["calendario"]["file"]
    p_ecc = CARTELLA_CONFIG / attivo["eccezioni"]
    costi = comune["fonti"]["costi"]
    file_letti = {"comune": p_comune, "asset": p_asset, "calendario": p_cal, "eccezioni": p_ecc,
                  "costi_file": Path(costi["file"]), "costi_lettore": Path(costi["lettore"])}
    verifica_sigilli(file_letti)
    return Config(asset=asset, comune=comune, attivo=attivo, calendario=carica_json(p_cal),
                  eccezioni=carica_json(p_ecc), file_letti=file_letti)


def impronta_libro(cfg: Config) -> dict[str, dict[str, str]]:
    """Percorso e sha256 del file dei costi e del suo lettore, come letti da questa config (REGOLA_COSTI punto 8: la versione dei costi nel rapporto)."""
    return {k: {"percorso": str(cfg.file_letti[k]), "sha256": sha256_file(cfg.file_letti[k])} for k in ("costi_file", "costi_lettore")}


def scrivi_sigilli(asset_list: list[str]) -> dict[str, str]:
    """Ricalcola i sigilli di tutte le config degli asset indicati e la coppia pubblica dei costi (file pubblico e suo
    lettore, entrambi in questo repository). La coppia privata di ``costi_ammessi`` e il blocco ``origine`` restano come
    sono: si dichiarano, non si ricalcolano.

    Si usa solo prima di un commit: lo step non lo chiama mai. Scrittura atomica. Comprende i parametri dello Stadio 3
    (``config/s03_etichette.json``), dello Stadio 4 (``config/s04_quando.json``) e dello Stadio 5 (``config/s05_quanto_verso.json``), che non dipendono dall'asset.
    """
    precedente = json.loads(FILE_SIGILLI.read_text(encoding="utf-8"))
    percorsi = {CARTELLA_CONFIG / "comune.json", CARTELLA_CONFIG / "s03_etichette.json",
                CARTELLA_CONFIG / "s04_quando.json", CARTELLA_CONFIG / "s05_quanto_verso.json"}
    for a in asset_list:
        p_asset = CARTELLA_CONFIG / "asset" / f"{a}.json"
        nodo = carica_json(p_asset)
        percorsi |= {p_asset, CARTELLA_CONFIG / nodo["calendario"]["file"], CARTELLA_CONFIG / nodo["eccezioni"]}
    voci = {chiave_sigillo(p): sha256_file(p) for p in sorted(percorsi, key=lambda x: chiave_sigillo(x))}
    contenuto = {"descrizione": "sha256 delle config della pipeline e dei file esterni dei costi; ogni step si "
                                "rifiuta di partire se un file letto non coincide. Si rigenera con "
                                "`python -m pipeline sigilla` prima del commit, mai durante un calcolo.",
                 "file": voci, "costi_ammessi": {**precedente["costi_ammessi"], "public": coppia_pubblica()},
                 "origine": precedente["origine"]}
    tmp = FILE_SIGILLI.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(contenuto, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(FILE_SIGILLI)
    return voci
