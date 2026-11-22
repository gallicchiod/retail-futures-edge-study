"""goal_train: il comando unico che chiama gli stadi integrati della pipeline, uno dopo l'altro.

    python -m pipeline goal-train --asset GC [ES NQ] --da 2017-01-01 --a 2025-09-26 [--fino-a 1.4v] [--livello L] [--repliche] [--prova]

Stadi, nell'ordine di dipendenza reale del codice (lo stadio 1.4 legge le uscite dello stadio 2, che legge quelle di
1.2 dell'asset e dei mercati incrociati):

    1.2   continui (griglia, buchi, roll)                    ``s01_dati/s1_2_continui.py``       → ``1_dati``
    1.3   controlli: rilancio al bit e spostamento           ``s01_dati/s1_3_controlli.py``
    2     ingressi (93 colonne causali)                      ``s02_ingressi/step2_input.py``     → ``2_input``
    2v    verifica degli ingressi                            ``s02_ingressi/verifica2.py``
    1.4   prezzi negoziabili e costi per lato                ``s01_dati/s1_4_prezzi_costi.py``   → ``3_prep``
    1.4v  verifica di prezzi e costi                         ``s01_dati/verifica3.py``
    3     etichette (+ Delta in r = 0, SHAP, plateau)         ``s03_etichette/stadio.py``         → ``s03_etichette``
    3v    verifica dell'etichettatura                         ``s03_etichette/verifica.py``
    4     modello del quando (C1, GBM sulla base ricca)      ``s04_quando/stadio.py``            → ``s04_quando``
    4v    verifica del modello del quando                    ``s04_quando/verifica.py``
    5     quanto e verso (d2 su MNQ e MGC, M59 su tutti)      ``s05_quanto_verso/stadio.py``      → ``s05_quanto_verso``
    5v    verifica del quanto e del verso                    ``s05_quanto_verso/verifica.py``

Lo stadio 3 usa le funzioni congelate della ricerca delle etichette, spostate il 02/11/2026 nel pacchetto core
``pipeline/s03_etichette/congelato`` (research/s03_etichette/EMENDAMENTO_PERCORSO_SPOSTAMENTO.md, tabella in
research/s03_etichette/spostamento/): ``pipeline/s03_etichette`` è di livello ``core`` in ``config/layers.json`` e ``goal_train``
lo importa in modo diretto, come gli altri stadi. ``STADIO_3_ATTIVO`` (qui sotto) lo accende nella catena predefinita; se è False
la catena si ferma a 1.4v. Il livello dello sweep (rapido, completo, esteso) è un parametro; in goal_train va l'esteso, gli altri
solo con ``--prova``.

**Stadio 4 (attivo dal 06/11/2026: ``STADIO_4_ATTIVO``).** Il modello del quando C1 e la sua verifica (``pipeline/s04_quando``, livello ``core``) leggono
le uscite ufficiali degli stadi 1.2 (asset e partner), 2, 1.4 e 3. Livelli: ``--livello`` assente = il predefinito di ogni stadio (stadio 3 esteso;
stadio 4 completo, deroga di Dennis del 05/11/2026, config ``s04_quando.json``); ``--livello esteso`` porta l'esteso (86 celle) anche allo stadio 4;
rapido solo con ``--prova``. ``--repliche``: lo stadio 4 aggiunge il confronto col caso (``caso.json``, da usare quando cambiano i dati); nello stadio 3
la scala del caso resta quella congelata di ``pipeline/config/s03_sigma_null.json``.

**Stadio 5 (acceso l'08/11/2026: ``STADIO_5_ATTIVO``).** Il quanto M59 (tre mercati) e il verso d2 (MNQ e MGC, nessun verso su MES) con la loro verifica 5v
(``pipeline/s05_quanto_verso``, livello ``core``) leggono le uscite ufficiali degli stadi 1.2 (asset e partner), 2, 1.4, 3 e 4. Livelli: ``--livello`` assente = il predefinito di ogni
stadio (stadio 3 esteso, stadio 4 completo, stadio 5 esteso); un ``--livello esteso`` esplicito porta l'esteso anche allo stadio 4, ma allora la guardia dello stadio 5 non lo accetta
(a valle è definitivo solo il livello predefinito di ogni stadio); ``--livello completo`` ufficiale è escluso dallo stadio 3 (vuole l'esteso): il completo dello stadio 5 si lancia
solo con ``--prova`` o chiamando direttamente ``stadio.esegui``. ``--repliche`` con lo stadio 5 è un errore duro dichiarato (nessun piano sigillato definisce un null per d2). Le 5
pieghe girano in 5 processi a un thread.

**Guardia sugli ingressi definitivi** (Dennis 02/11/2026): nelle uscite ufficiali, prima di partire gli stadi 3 e 4 controllano nel manifest dei loro
ingressi (``pipeline/comune/definitivi.py``) che vengano da goal_train ufficiale (non ``--prova``), al livello previsto, con la verifica passata, con il
codice e la config sigillati attuali e con un commit antenato di quello attuale; altrimenti errore duro.

Le cartelle di uscita non si rinominano (i manifest e i sigilli già fatti le citano): ``STADI`` tiene la tabella da
stadio a cartella. A ogni stadio si passa l'etichetta (commit a 7 cifre, oppure «prova») della cartella dell'uscita
prima.

**Manifest di stadio.** Accanto alle uscite di ogni stadio, ``stadio_<id>.json`` registra: l'impronta dei dati in
ingresso (sha256 delle uscite dello stadio prima e delle config lette, che portano gli sha256 dei grezzi), l'impronta
del codice (sha256 dei file Python di ``pipeline/`` raggiungibili dal modulo dello stadio: chiusura degli import, letta
con ``ast``; ``goal_train`` e ``__main__`` non ne fanno parte), i parametri (finestra, asset, mese dei controlli) e il
commit di goal_train, più lo sha256 di ogni file d'uscita. Prima di ricalcolare, goal_train confronta l'impronta
(ingressi + codice + parametri): se uguale **salta lo stadio** e lo dichiara nel log; se diversa lo ricalcola. Un
manifest illeggibile, di schema diverso o con uscite che non tornano è un errore duro (``ManifestoIncoerente``): mai un
ripiego silenzioso. Il commit si registra ma non entra nell'impronta: un commit che non tocca il codice dello stadio
non lo invalida.

Uscite ufficiali (senza ``--prova``): una cartella nuova per commit, come gli step; se esiste già una cartella dello
stesso stadio con la stessa impronta si riusa (nessun ricalcolo, nessuna sovrascrittura). Con ``--prova``: la cartella
«prova». Le verifiche dei mercati incrociati si fanno solo senza ``--prova`` (gli step le pretendono solo per le uscite
ufficiali); con ``--prova`` si verifica l'asset.
"""
from __future__ import annotations

import ast
import datetime as dt
import hashlib
import json
import logging
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from pipeline.comune.config import RADICE_PIPELINE, RADICE_REPO, ConfigError, sha256_file
from pipeline.comune.manifesto import scrivi_json

LOG = logging.getLogger("pipeline.goal_train")

SCHEMA = "stadio_v1"
MESE_CONTROLLI_PREDEFINITO = "2024-11"
STADIO_3_ATTIVO = True           # acceso il 02/11/2026 dopo la tabella e le prove dello spostamento (research/s03_etichette/spostamento/)
STADIO_4_ATTIVO = True           # acceso il 06/11/2026 dopo il revisore, l'emendamento di percorso sigillato (ae0bf944) e il merge
STADIO_5_ATTIVO = True           # acceso il 08/11/2026 dopo il revisore pre-integrazione (CONFORME a condizioni, D1-D9 fatte), il merge e la prova D9; rigenerazione ufficiale subito dopo (piano 11.7 (e))
LIVELLO_PREDEFINITO = "esteso"   # livello dello stadio 3 (il più alto); quello dello stadio 4 sta in pipeline/config/s04_quando.json (completo)
LIVELLI_STADIO_3 = ("rapido", "completo", "esteso")
LIVELLI = LIVELLI_STADIO_3

# stadio → (cartella di uscita sotto storage, file d'uscita, modulo del codice, è una verifica?)
STADI: dict[str, dict] = {
    "1.2": {"cartella": "1_dati", "uscite": ["minuto.parquet", "buchi.parquet", "sessioni.parquet"],
            "modulo": "pipeline.s01_dati.s1_2_continui", "verifica": False},
    "1.3": {"cartella": "1_dati", "uscite": ["verifica.json"], "modulo": "pipeline.s01_dati.s1_3_controlli",
            "verifica": True},
    "2": {"cartella": "2_input", "uscite": ["input.parquet", "catalogo.json"],
          "modulo": "pipeline.s02_ingressi.step2_input", "verifica": False},
    "2v": {"cartella": "2_input", "uscite": ["verifica.json"], "modulo": "pipeline.s02_ingressi.verifica2",
           "verifica": True},
    "1.4": {"cartella": "3_prep", "uscite": ["prep.parquet", "interfaccia.json", "controlli.json"],
            "modulo": "pipeline.s01_dati.s1_4_prezzi_costi", "verifica": False},
    "1.4v": {"cartella": "3_prep", "uscite": ["verifica.json"], "modulo": "pipeline.s01_dati.verifica3",
             "verifica": True},
    # i file d'uscita dello stadio 3 dipendono da mercato e livello: ``uscite`` è None e li dà ``Operatori.uscite``
    "3": {"cartella": "s03_etichette", "uscite": None, "modulo": "pipeline.s03_etichette.stadio", "verifica": False},
    "3v": {"cartella": "s03_etichette", "uscite": ["verifica.json"], "modulo": "pipeline.s03_etichette.verifica",
           "verifica": True},
    # stadio 4: anche qui i file d'uscita dipendono da livello e repliche, li dà ``Operatori.uscite4``
    "4": {"cartella": "s04_quando", "uscite": None, "modulo": "pipeline.s04_quando.stadio", "verifica": False},
    "4v": {"cartella": "s04_quando", "uscite": ["verifica.json"], "modulo": "pipeline.s04_quando.verifica", "verifica": True},
    # stadio 5: i file d'uscita dipendono dal mercato (MES senza verso), li dà ``Operatori.uscite5``
    "5": {"cartella": "s05_quanto_verso", "uscite": None, "modulo": "pipeline.s05_quanto_verso.stadio", "verifica": False},
    "5v": {"cartella": "s05_quanto_verso", "uscite": ["verifica.json"], "modulo": "pipeline.s05_quanto_verso.verifica", "verifica": True},
}
ORDINE = tuple(STADI)
ORDINE_BASE = ORDINE[: ORDINE.index("3")]            # la catena predefinita finché lo stadio 3 non è attivo
ORDINE_3 = ORDINE[: ORDINE.index("4")]               # ... e finché non è attivo lo stadio 4
ORDINE_4 = ORDINE[: ORDINE.index("5")]               # ... e finché non è attivo lo stadio 5
VERIFICA_DI = {"1.2": "1.3", "2": "2v", "1.4": "1.4v", "3": "3v", "4": "4v", "5": "5v"}      # stadio -> sua verifica (per la guardia degli ingressi)


class ManifestoIncoerente(ConfigError):
    """Un manifest di stadio illeggibile, di schema diverso o con uscite che non tornano."""


class StadioFallito(ConfigError):
    """Una verifica non è passata: la catena si ferma."""


# ------------------------------------------------------------------------------------------------ impronte
def _sha_json(obj: object) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def _file_del_modulo(nome: str, radice: Path) -> Path | None:
    p = radice.joinpath(*nome.split("."))
    if p.with_suffix(".py").is_file():
        return p.with_suffix(".py")
    if (p / "__init__.py").is_file():
        return p / "__init__.py"
    return None


def moduli_importati(sorgente: str, pacchetto_corrente: str, radice: Path) -> set[str]:
    """Nomi dei moduli ``pipeline.*`` importati (anche dentro le funzioni) da un sorgente."""
    trovati: set[str] = set()
    for nodo in ast.walk(ast.parse(sorgente)):
        if isinstance(nodo, ast.Import):
            trovati.update(a.name for a in nodo.names if a.name.split(".")[0] == "pipeline")
        elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module and nodo.module.split(".")[0] == "pipeline":
            trovati.add(nodo.module)
            for a in nodo.names:   # «from pipeline.x import y» con y sottomodulo
                if _file_del_modulo(f"{nodo.module}.{a.name}", radice) is not None:
                    trovati.add(f"{nodo.module}.{a.name}")
        elif isinstance(nodo, ast.ImportFrom) and nodo.level > 0:
            raise ConfigError(f"import relativo in {pacchetto_corrente}: la chiusura del codice non lo segue")
    return trovati


def chiusura_codice(modulo: str, radice: Path | None = None) -> dict[str, str]:
    """{percorso relativo alla radice del repo: sha256} dei file raggiungibili dagli import di ``modulo``.

    Esclude ``pipeline.goal_train`` e ``pipeline.__main__`` (non fanno i calcoli degli stadi). Un modulo di ``pipeline``
    che non si trova è un errore duro. Include gli ``__init__.py`` dei pacchetti attraversati."""
    base = radice if radice is not None else RADICE_REPO
    visti: dict[str, Path] = {}
    coda = [modulo]
    while coda:
        m = coda.pop()
        if m in visti or m in ("pipeline.goal_train", "pipeline.__main__"):
            continue
        p = _file_del_modulo(m, base)
        if p is None:
            raise ConfigError(f"modulo {m} non trovato sotto {base}")
        visti[m] = p
        parti = m.split(".")
        for i in range(1, len(parti)):
            pad = _file_del_modulo(".".join(parti[:i]), base)
            if pad is not None and pad.name == "__init__.py":
                visti.setdefault(".".join(parti[:i]), pad)
        coda.extend(moduli_importati(p.read_text(encoding="utf-8"), m, base))
    return {str(p.relative_to(base)): sha256_file(p) for p in sorted(visti.values())}


def _commit_corrente() -> str:
    from pipeline.comune.manifesto import versione_codice
    return versione_codice()["commit"]


# ------------------------------------------------------------------------------------------------ operatori
class Operatori(Protocol):
    """Ciò che goal_train chiede alla pipeline (sostituibile nei test con dati sintetici)."""

    def incrociati(self, asset: str) -> list[str]: ...
    def finestra(self, mercato: str, d0: dt.date, d1: dt.date) -> tuple[dt.date, dt.date]: ...
    def cartella(self, stadio: str, mercato: str, d0: dt.date, d1: dt.date, etichetta: str) -> Path: ...
    def config_sha(self, mercato: str) -> dict[str, str]: ...
    def codice(self, stadio: str) -> dict[str, str]: ...
    def commit(self) -> str: ...
    def esegui(self, stadio: str, mercato: str, d0: dt.date, d1: dt.date, prova: bool,
               etichette: dict[str, str], mese: str) -> Path: ...
    def verifica(self, stadio: str, mercato: str, d0: dt.date, d1: dt.date, cartella: Path,
                 etichette: dict[str, str]) -> dict: ...
    # -- stadio 3 (preparato): uscite per mercato e livello, impronte delle fonti della ricerca, esecuzione, verifica, decisione
    def uscite(self, stadio: str, mercato: str, livello: str) -> list[str]: ...
    def impronte3(self, livello: str) -> dict[str, str]: ...
    def esegui3(self, mercato: str, d0: dt.date, d1: dt.date, prova: bool, etichette: dict[str, str], livello: str) -> Path: ...
    def verifica3(self, stadio: str, mercato: str, d0: dt.date, d1: dt.date, cartella: Path, etichette: dict[str, str],
                  livello: str, prova: bool) -> dict: ...
    def decisione3(self, cartelle: dict[str, Path], livello: str, prova: bool) -> dict: ...
    def mercato3(self, asset: str) -> str: ...
    # -- guardia sugli ingressi definitivi (stadi 3 e 4)
    def guardia(self, stadio: str, mercato: str, cartella: Path) -> dict: ...
    # -- stadio 4 (preparato): livelli, partner, file delle etichette, impronte delle fonti, uscite, esecuzione, verifica
    def livelli4(self) -> tuple[str, tuple[str, ...]]: ...
    def partner4(self, asset: str) -> list[str]: ...
    def file_etichette4(self, asset: str) -> list[str]: ...
    def impronte4(self, livello: str, repliche: bool) -> dict[str, str]: ...
    def uscite4(self, mercato: str, livello: str, repliche: bool) -> list[str]: ...
    def esegui4(self, mercato: str, d0: dt.date, d1: dt.date, prova: bool, etichette: dict[str, str], livello: str, repliche: bool) -> Path: ...
    def verifica4(self, mercato: str, d0: dt.date, d1: dt.date, cartella: Path, etichette: dict[str, str], livello: str, prova: bool,
                  repliche: bool) -> dict: ...
    # -- stadio 5 (preparato): livelli, file delle etichette e di C1, impronte delle fonti, uscite per mercato, esecuzione, verifica
    def livelli5(self) -> tuple[str, tuple[str, ...]]: ...
    def file_etichette5(self, asset: str) -> list[str]: ...
    def file_c1_5(self) -> list[str]: ...
    def impronte5(self, livello: str) -> dict[str, str]: ...
    def uscite5(self, mercato: str, livello: str) -> list[str]: ...
    def esegui5(self, mercato: str, d0: dt.date, d1: dt.date, prova: bool, etichette: dict[str, str], livello: str) -> Path: ...
    def verifica5(self, mercato: str, d0: dt.date, d1: dt.date, cartella: Path, etichette: dict[str, str], livello: str, prova: bool) -> dict: ...


def _modulo3(stadio: str):
    """Il modulo dello stadio 3 (``stadio.py``) o 3v (``verifica.py``): import diretto, pigro come quello degli altri stadi."""
    if stadio == "3":
        from pipeline.s03_etichette import stadio as modulo
    elif stadio == "3v":
        from pipeline.s03_etichette import verifica as modulo
    else:
        raise ConfigError(f"stadio {stadio!r} non è né 3 né 3v")
    return modulo


def _modulo4(stadio: str):
    """Il modulo dello stadio 4 (``stadio.py``) o 4v (``verifica.py``): import diretto, pigro come quello degli altri stadi."""
    if stadio == "4":
        from pipeline.s04_quando import stadio as modulo
    elif stadio == "4v":
        from pipeline.s04_quando import verifica as modulo
    else:
        raise ConfigError(f"stadio {stadio!r} non è né 4 né 4v")
    return modulo


def _modulo5(stadio: str):
    """Il modulo dello stadio 5 (``stadio.py``) o 5v (``verifica.py``): import diretto, pigro come quello degli altri stadi."""
    if stadio == "5":
        from pipeline.s05_quanto_verso import stadio as modulo
    elif stadio == "5v":
        from pipeline.s05_quanto_verso import verifica as modulo
    else:
        raise ConfigError(f"stadio {stadio!r} non è né 5 né 5v")
    return modulo


class OperatoriPipeline:
    """Gli step veri della pipeline."""

    def incrociati(self, asset: str) -> list[str]:
        from pipeline.comune.config import carica
        return list(carica(asset).attivo["input"]["incrociati"])

    def finestra(self, mercato: str, d0: dt.date, d1: dt.date) -> tuple[dt.date, dt.date]:
        from pipeline.s02_ingressi import step2_input as S2
        return S2.finestra_step1(mercato, d0, d1)

    def cartella(self, stadio: str, mercato: str, d0: dt.date, d1: dt.date, etichetta: str) -> Path:
        from pipeline.comune.config import carica
        from pipeline.s01_dati.s1_2_continui import nome_finestra
        cfg = carica(mercato)
        return (RADICE_REPO / cfg.comune["radice_uscite"] / mercato / STADI[stadio]["cartella"]
                / nome_finestra(d0, d1) / etichetta)

    def config_sha(self, mercato: str) -> dict[str, str]:
        from pipeline.comune.config import carica
        cfg = carica(mercato)
        out = {k: sha256_file(p) for k, p in cfg.file_letti.items()}
        out["sigilli"] = sha256_file(RADICE_PIPELINE / "sigilli.json")
        return out

    def codice(self, stadio: str) -> dict[str, str]:
        return chiusura_codice(STADI[stadio]["modulo"])

    def commit(self) -> str:
        return _commit_corrente()

    def esegui(self, stadio: str, mercato: str, d0: dt.date, d1: dt.date, prova: bool,
               etichette: dict[str, str], mese: str) -> Path:
        if stadio == "1.2":
            from pipeline.s01_dati.s1_2_continui import esegui
            return esegui(mercato, d0, d1, prova)
        if stadio == "2":
            from pipeline.s02_ingressi.step2_input import esegui
            return esegui(mercato, d0, d1, etichette["dati"], prova)
        if stadio == "1.4":
            from pipeline.s01_dati.s1_4_prezzi_costi import esegui
            return esegui(mercato, d0, d1, etichette["dati"], etichette["input"], mese, prova)
        raise ConfigError(f"stadio {stadio} senza esecutore")

    def verifica(self, stadio: str, mercato: str, d0: dt.date, d1: dt.date, cartella: Path,
                 etichette: dict[str, str]) -> dict:
        if stadio == "1.3":
            from pipeline.s01_dati.s1_3_controlli import verifica
            return verifica(mercato, d0, d1, cartella)
        if stadio == "2v":
            from pipeline.s02_ingressi.verifica2 import verifica
            return verifica(mercato, d0, d1, etichette["dati"], cartella)
        if stadio == "1.4v":
            from pipeline.s01_dati.verifica3 import verifica
            return verifica(mercato, d0, d1, etichette["dati"], etichette["input"], cartella)
        raise ConfigError(f"stadio {stadio} senza verificatore")

    # -- stadio 3
    def uscite(self, stadio: str, mercato: str, livello: str) -> list[str]:
        if stadio != "3":
            return list(STADI[stadio]["uscite"])
        m = _modulo3("3")
        return m.uscite_attese(m.parametri(), self.mercato3(mercato), livello)

    def mercato3(self, asset: str) -> str:
        """Asset (GC) o già mercato (MGC) -> mercato della ricerca (MGC)."""
        m = _modulo3("3").parametri()
        return m.mercato_di(asset) if asset in m.dati["mercati"] else asset

    def impronte3(self, livello: str) -> dict[str, str]:
        return _modulo3("3").impronte_fonti(livello)

    def esegui3(self, mercato: str, d0: dt.date, d1: dt.date, prova: bool, etichette: dict[str, str], livello: str) -> Path:
        return _modulo3("3").esegui(mercato, d0, d1, etichette["input"], etichette["prep"], livello, prova)

    def verifica3(self, stadio: str, mercato: str, d0: dt.date, d1: dt.date, cartella: Path, etichette: dict[str, str],
                  livello: str, prova: bool) -> dict:
        return _modulo3("3v").verifica(mercato, d0, d1, etichette["input"], etichette["prep"], cartella, livello, prova)

    def decisione3(self, cartelle: dict[str, Path], livello: str, prova: bool) -> dict:
        m = _modulo3("3")
        return m.controlla_decisione(m.parametri(), cartelle, livello, prova)

    # -- guardia sugli ingressi definitivi
    def commit_ammesso(self, commit: str) -> bool:
        """Il commit del manifest è un antenato (o è) il commit attuale: il codice di quell'uscita sta nella storia di questo ramo."""
        r = subprocess.run(["git", "--no-optional-locks", "-C", str(RADICE_REPO), "merge-base", "--is-ancestor", commit, "HEAD"], capture_output=True)
        return r.returncode == 0

    def guardia(self, stadio: str, mercato: str, cartella: Path) -> dict:
        """Controlla che l'uscita di ``stadio`` in ``cartella`` sia definitiva (``comune.definitivi``): ufficiale, al livello previsto, verifica
        passata, codice e config attuali, commit antenato dell'attuale."""
        from pipeline.comune.definitivi import Atteso, controlla_definitivo
        livelli = None
        if stadio == "3":
            livelli = (_modulo3("3").parametri().livello_predefinito,)
        elif stadio == "4":
            livelli = (self.livelli4()[0],)       # a valle è definitiva solo l'uscita del livello predefinito (l'esteso non lo è)
        elif stadio == "5":
            livelli = (self.livelli5()[0],)       # idem per lo stadio 5 (predefinito esteso: il completo non è definitivo)
        return controlla_definitivo(cartella, Atteso(stadio=stadio, verifica=VERIFICA_DI[stadio], livelli=livelli, codice=self.codice(stadio),
                                                     config=self.config_sha(mercato), commit_ammesso=self.commit_ammesso))

    # -- stadio 4
    def livelli4(self) -> tuple[str, tuple[str, ...]]:
        """(livello predefinito, livelli ammessi nelle uscite ufficiali) dalla config sigillata dello stadio 4."""
        from pipeline.s04_quando.parametri import parametri as p4
        return p4().livello_predefinito, p4().livelli_ufficiali

    def partner4(self, asset: str) -> list[str]:
        from pipeline.s04_quando.congelato.costanti import PARTNER
        from pipeline.s04_quando.parametri import parametri as p4
        return list(PARTNER[p4().mercato_di(asset)])

    def file_etichette4(self, asset: str) -> list[str]:
        """File delle etichette dello stadio 3 che lo stadio 4 legge (quando e quanto del valore scelto), relativi alla cartella dello stadio 3."""
        from pipeline.s04_quando.parametri import parametri as p4
        t = p4().target()
        return [f"etichette/{t.nome}.parquet", f"etichette/{t.nome_quanto}.parquet"]

    def impronte4(self, livello: str, repliche: bool) -> dict[str, str]:
        """Impronte delle fonti che non stanno nei file di config degli asset: config dello stadio 4 e dello stadio 3 (target), calendario CME."""
        from pipeline.s04_quando.parametri import parametri as p4
        p = p4()
        return {"config_s04": p.sha256, "config_s03": p.p3.sha256, "calendario_cme": p.sezione("colonne")["calendario_cme_sha256"],
                "livello": livello, "repliche": str(repliche)}

    def uscite4(self, mercato: str, livello: str, repliche: bool) -> list[str]:
        from pipeline.s04_quando import uscite as US
        from pipeline.s04_quando.parametri import parametri as p4
        return US.uscite_attese(p4(), livello, repliche)

    def esegui4(self, mercato: str, d0: dt.date, d1: dt.date, prova: bool, etichette: dict[str, str], livello: str, repliche: bool) -> Path:
        return _modulo4("4").esegui(mercato, d0, d1, etichette, livello, prova, repliche, partner_minuto=self._partner_minuto(mercato, d0, d1, etichette))

    def verifica4(self, mercato: str, d0: dt.date, d1: dt.date, cartella: Path, etichette: dict[str, str], livello: str, prova: bool,
                  repliche: bool) -> dict:
        return _modulo4("4v").verifica(mercato, d0, d1, etichette, cartella, livello, prova, repliche,
                                      partner_minuto=self._partner_minuto(mercato, d0, d1, etichette))

    # -- stadio 5
    def livelli5(self) -> tuple[str, tuple[str, ...]]:
        """(livello predefinito, livelli ammessi nelle uscite ufficiali) dalla config sigillata dello stadio 5."""
        from pipeline.s05_quanto_verso.parametri import parametri as p5
        return p5().livello_predefinito, p5().livelli_ufficiali

    def file_etichette5(self, asset: str) -> list[str]:
        """File delle etichette dello stadio 3 che lo stadio 5 legge oltre a quelli dello stadio 4: V (solo i mercati con verso)."""
        from pipeline.s05_quanto_verso.parametri import parametri as p5
        p = p5()
        base = self.file_etichette4(asset)
        return base + ([f"etichette/{p.nome_etichetta_v()}.parquet"] if p.con_verso(p.mercato_di(asset)) else [])

    def file_c1_5(self) -> list[str]:
        """File dello stadio 4 che lo stadio 5 legge (C1, soglie e selezione delle 5 pieghe), relativi alla cartella dello stadio 4."""
        from pipeline.s05_quanto_verso.parametri import parametri as p5
        return [f"uscite/F{a}/{n}" for a in p5().anni for n in ("C1.parquet", "soglie.json", "selezione.json")]

    def impronte5(self, livello: str) -> dict[str, str]:
        """Impronte delle fonti che non stanno nei file di config degli asset: config dello stadio 5, dello stadio 4 e dello stadio 3 (target), calendario CME."""
        from pipeline.s05_quanto_verso.parametri import parametri as p5
        p = p5()
        return {"config_s05": p.sha256, "config_s04": p.p4.sha256, "config_s03": p.p3.sha256, "calendario_cme": p.p4.sezione("colonne")["calendario_cme_sha256"], "livello": livello}

    def uscite5(self, mercato: str, livello: str) -> list[str]:
        from pipeline.s05_quanto_verso import uscite as US
        from pipeline.s05_quanto_verso.parametri import parametri as p5
        p = p5()
        return US.uscite_attese(p.anni, p.con_verso(p.mercato_di(mercato)))

    def esegui5(self, mercato: str, d0: dt.date, d1: dt.date, prova: bool, etichette: dict[str, str], livello: str) -> Path:
        return _modulo5("5").esegui(mercato, d0, d1, etichette, livello, prova, partner_minuto=self._partner_minuto(mercato, d0, d1, etichette))

    def verifica5(self, mercato: str, d0: dt.date, d1: dt.date, cartella: Path, etichette: dict[str, str], livello: str, prova: bool) -> dict:
        return _modulo5("5v").verifica(mercato, d0, d1, etichette, cartella, livello, prova, partner_minuto=self._partner_minuto(mercato, d0, d1, etichette))

    def _partner_minuto(self, asset: str, d0: dt.date, d1: dt.date, etichette: dict[str, str]) -> dict[str, Path]:
        """minuto.parquet dei partner dello stadio 4 (uscite dello stadio 1.2, ciascuno con la propria finestra)."""
        out = {}
        for p in self.partner4(asset):
            dm0, dm1 = self.finestra(p, d0, d1)
            out[p] = self.cartella("1.2", p, dm0, dm1, etichette["dati"]) / "minuto.parquet"
        return out


# ------------------------------------------------------------------------------------------------ manifest
def _leggi_stadio(cartella: Path, stadio: str) -> dict | None:
    p = cartella / f"stadio_{stadio}.json"
    if not p.exists():
        return None
    try:
        m = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ManifestoIncoerente(f"{p}: illeggibile ({e})") from e
    if m.get("schema") != SCHEMA or m.get("stadio") != stadio or "impronta" not in m or "uscite" not in m:
        raise ManifestoIncoerente(f"{p}: schema diverso da {SCHEMA} o chiavi mancanti")
    return m


def _controlla_uscite(cartella: Path, m: dict, stadio: str) -> None:
    """Le uscite registrate esistono e (per i dati) hanno lo sha256 registrato."""
    for nome, sha in m["uscite"].items():
        p = cartella / nome
        if not p.exists():
            raise ManifestoIncoerente(f"{cartella}: uscita {nome} registrata in stadio_{stadio}.json ma assente")
        if sha is not None and sha256_file(p) != sha:
            raise ManifestoIncoerente(f"{p}: sha256 diverso da stadio_{stadio}.json")


@dataclass
class Rapporto:
    """Una riga per unità (stadio × mercato) eseguita o saltata."""
    righe: list[dict] = field(default_factory=list)

    def aggiungi(self, **kw: object) -> None:
        self.righe.append(kw)


@dataclass
class Unita:
    cartella: Path
    etichetta: str
    impronta: str
    manifest: dict


class GoalTrain:
    """Esegue gli stadi in ordine, salta quelli il cui manifest di stadio dice che nulla è cambiato."""

    def __init__(self, op: Operatori | None = None, stadio3: bool | None = None, livello: str | None = None, repliche: bool = False,
                 stadio4: bool | None = None, stadio5: bool | None = None) -> None:
        """``livello`` None = il predefinito di ogni stadio (stadio 3 esteso, stadio 4 completo, stadio 5 esteso); un valore esplicito vale per tutti."""
        self.op = op if op is not None else OperatoriPipeline()
        self.rapporto = Rapporto()
        self._codice: dict[str, dict[str, str]] = {}
        self.stadio3 = STADIO_3_ATTIVO if stadio3 is None else stadio3
        self.stadio4 = STADIO_4_ATTIVO if stadio4 is None else stadio4
        self.stadio5 = STADIO_5_ATTIVO if stadio5 is None else stadio5
        self.livello = livello if livello is not None else LIVELLO_PREDEFINITO         # livello dello stadio 3
        self._livello_esplicito = livello
        self.repliche = repliche
        self.unita3: dict[str, "Unita"] = {}

    @property
    def livello4(self) -> str:
        """Livello dello stadio 4: quello esplicito, altrimenti il predefinito della sua config."""
        return self._livello_esplicito if self._livello_esplicito is not None else self.op.livelli4()[0]

    @property
    def livello5(self) -> str:
        """Livello dello stadio 5: quello esplicito, altrimenti il predefinito della sua config (esteso)."""
        return self._livello_esplicito if self._livello_esplicito is not None else self.op.livelli5()[0]

    def _uscite(self, stadio: str, mercato: str) -> list[str]:
        """File d'uscita di uno stadio: la lista fissa della tabella, oppure (stadi 3, 4 e 5) quella di mercato e livello."""
        fisse = STADI[stadio]["uscite"]
        if fisse is not None:
            return list(fisse)
        if stadio == "4":
            return self.op.uscite4(mercato, self.livello4, self.repliche)
        if stadio == "5":
            return self.op.uscite5(mercato, self.livello5)
        return self.op.uscite(stadio, mercato, self.livello)

    def _guardia(self, ingressi: list[tuple[str, str, Path]], prova: bool) -> None:
        """Nelle uscite ufficiali, prima di partire: ogni ingresso (stadio, mercato, cartella) deve essere definitivo (errore duro altrimenti)."""
        if prova:
            return
        for stadio, mercato, cartella in ingressi:
            self.op.guardia(stadio, mercato, cartella)
            LOG.info("guardia: ingresso %s %s definitivo (%s)", stadio, mercato, cartella)

    def _esegui_stadio(self, stadio: str, mercato: str, d0: dt.date, d1: dt.date, prova: bool, etichette: dict[str, str],
                       mese: str) -> Path:
        if stadio == "3":
            return self.op.esegui3(mercato, d0, d1, prova, etichette, self.livello)
        if stadio == "4":
            return self.op.esegui4(mercato, d0, d1, prova, etichette, self.livello4, self.repliche)
        if stadio == "5":
            return self.op.esegui5(mercato, d0, d1, prova, etichette, self.livello5)
        return self.op.esegui(stadio, mercato, d0, d1, prova, etichette, mese)

    def _verifica_stadio(self, stadio: str, mercato: str, d0: dt.date, d1: dt.date, cartella: Path,
                         etichette: dict[str, str], prova: bool) -> dict:
        if stadio == "3v":
            return self.op.verifica3(stadio, mercato, d0, d1, cartella, etichette, self.livello, prova)
        if stadio == "4v":
            return self.op.verifica4(mercato, d0, d1, cartella, etichette, self.livello4, prova, self.repliche)
        if stadio == "5v":
            return self.op.verifica5(mercato, d0, d1, cartella, etichette, self.livello5, prova)
        return self.op.verifica(stadio, mercato, d0, d1, cartella, etichette)

    # -- impronta
    def _codice_stadio(self, stadio: str) -> dict[str, str]:
        if stadio not in self._codice:
            self._codice[stadio] = self.op.codice(stadio)
        return self._codice[stadio]

    def _impronta(self, stadio: str, ingressi: dict, parametri: dict) -> tuple[str, dict]:
        codice = self._codice_stadio(stadio)
        impronta = _sha_json({"ingressi": ingressi, "codice": codice, "parametri": parametri})
        return impronta, codice

    # -- una unità
    def _unita(self, stadio: str, mercato: str, d0: dt.date, d1: dt.date, prova: bool, ingressi: dict,
               parametri: dict, etichette: dict[str, str], mese: str, cartella_dati: Path | None = None) -> Unita:
        """Un'unità di lavoro: stadio × mercato. Per le verifiche ``cartella_dati`` è la cartella dello stadio
        controllato (il manifest di stadio della verifica sta lì)."""
        info = STADI[stadio]
        impronta, codice = self._impronta(stadio, ingressi, parametri)
        if info["verifica"]:
            etichetta = cartella_dati.name if self._manifest_uguale(cartella_dati, stadio, impronta) else None
        else:
            etichetta = self._etichetta_riusabile(stadio, mercato, d0, d1, prova, impronta)
        if etichetta is not None:
            cartella = cartella_dati if info["verifica"] else self.op.cartella(stadio, mercato, d0, d1, etichetta)
            m = _leggi_stadio(cartella, stadio)
            _controlla_uscite(cartella, m, stadio)
            if info["verifica"] and not self._verifica_passata(cartella):
                raise ManifestoIncoerente(f"{cartella}: verifica.json assente o non passata, ma stadio_{stadio}.json "
                                          "dice che nulla è cambiato")
            LOG.info("stadio %s %s %s: SALTATO, nulla è cambiato (impronta %s, cartella %s)", stadio, mercato,
                     parametri.get("finestra"), impronta[:12], cartella)
            self.rapporto.aggiungi(stadio=stadio, mercato=mercato, azione="saltato", cartella=str(cartella),
                                   etichetta=etichetta, impronta=impronta)
            return Unita(cartella, etichetta, impronta, m)
        t0 = time.time()
        LOG.info("stadio %s %s %s: RICALCOLO (impronta %s)", stadio, mercato, parametri.get("finestra"), impronta[:12])
        if info["verifica"]:
            esito = self._verifica_stadio(stadio, mercato, d0, d1, cartella_dati, etichette, prova)
            if not esito.get("passa"):
                raise StadioFallito(f"stadio {stadio} {mercato}: la verifica non è passata ({cartella_dati}/verifica.json)")
            cartella = cartella_dati
            uscite = {"verifica.json": None}
        else:
            cartella = self._esegui_stadio(stadio, mercato, d0, d1, prova, etichette, mese)
            uscite = {nome: sha256_file(cartella / nome) for nome in self._uscite(stadio, mercato)}
        m = {"schema": SCHEMA, "stadio": stadio, "asset": mercato, "finestra": [str(d0), str(d1)], "prova": prova,
             "commit_goal_train": self.op.commit(), "ingressi": ingressi, "parametri": parametri,
             "codice": codice, "impronta": impronta, "uscite": uscite,
             "avviato_utc": dt.datetime.fromtimestamp(t0, dt.timezone.utc).isoformat(),
             "durata_s": round(time.time() - t0, 2)}
        scrivi_json(m, cartella / f"stadio_{stadio}.json")
        self.rapporto.aggiungi(stadio=stadio, mercato=mercato, azione="calcolato", cartella=str(cartella),
                               etichetta=cartella.name, impronta=impronta, durata_s=m["durata_s"])
        return Unita(cartella, cartella.name, impronta, m)

    def _manifest_uguale(self, cartella: Path, stadio: str, impronta: str) -> bool:
        m = _leggi_stadio(cartella, stadio)
        return m is not None and m["impronta"] == impronta

    def _verifica_passata(self, cartella: Path) -> bool:
        p = cartella / "verifica.json"
        try:
            return bool(json.loads(p.read_text(encoding="utf-8")).get("passa"))
        except (OSError, json.JSONDecodeError):
            return False

    def _etichetta_riusabile(self, stadio: str, mercato: str, d0: dt.date, d1: dt.date, prova: bool,
                             impronta: str) -> str | None:
        """Etichetta di una cartella con la stessa impronta, o None. Con --prova solo «prova»; altrimenti qualunque
        cartella ufficiale (non «prova») dello stesso stadio."""
        madre = self.op.cartella(stadio, mercato, d0, d1, "x").parent
        candidati = ["prova"] if prova else sorted(p.name for p in madre.iterdir() if p.is_dir() and p.name != "prova") \
            if madre.is_dir() else []
        for e in candidati:
            cartella = madre / e
            m = _leggi_stadio(cartella, stadio)
            if m is not None and m["impronta"] == impronta:
                return e
        return None

    # -- la catena
    def esegui(self, asset: str, d0: dt.date, d1: dt.date, prova: bool, fino_a: str | None = None,
               mese: str = MESE_CONTROLLI_PREDEFINITO) -> dict[str, Unita]:
        """Gli stadi di un asset, in ordine, fino a ``fino_a`` compreso. Restituisce le unità dell'asset per stadio."""
        if fino_a is not None and fino_a not in STADI:
            raise ConfigError(f"stadio {fino_a!r} sconosciuto (stadi: {', '.join(ORDINE)})")
        if self.livello not in LIVELLI:
            raise ConfigError(f"livello {self.livello!r} sconosciuto (livelli: {', '.join(LIVELLI)})")
        if self.livello != LIVELLO_PREDEFINITO and not prova:
            raise ConfigError(f"livello {self.livello}: in goal_train lo stadio 3 va sempre al livello più alto ({LIVELLO_PREDEFINITO}); "
                              "gli altri servono solo alle prove (--prova). Per lo stadio 4 il predefinito è il suo (omettere --livello)")
        if fino_a in ("3", "3v") and not self.stadio3:
            raise ConfigError(f"lo stadio {fino_a} è preparato ma non ancora attivo (STADIO_3_ATTIVO): si attiva con "
                              "STADIO_3_ATTIVO = True, dopo la tabella e le prove dello spostamento delle funzioni congelate")
        if fino_a in ("4", "4v") and not self.stadio4:
            raise ConfigError(f"lo stadio {fino_a} è preparato ma non ancora attivo (STADIO_4_ATTIVO): si attiva dopo il revisore, "
                              "l'emendamento di percorso sigillato e il merge")
        if fino_a in ("5", "5v") and not self.stadio5:
            raise ConfigError(f"lo stadio {fino_a} è preparato ma non ancora attivo (STADIO_5_ATTIVO = False)")
        if not self.stadio3:
            attivi = ORDINE_BASE
        elif not self.stadio4:
            attivi = ORDINE_3
        elif not self.stadio5:
            attivi = ORDINE_4
        else:
            attivi = ORDINE
        if self.stadio4 and not self.stadio3:
            raise ConfigError("lo stadio 4 legge le uscite dello stadio 3: serve lo stadio 3 attivo")
        if self.stadio5 and not self.stadio4:
            raise ConfigError("lo stadio 5 legge le uscite dello stadio 4: serve lo stadio 4 attivo")
        ultimo = attivi.index(fino_a) if fino_a is not None else len(attivi) - 1
        stadi = attivi[: ultimo + 1]
        if "4" in stadi:
            predefinito4, ufficiali4 = self.op.livelli4()
            if self.livello4 not in LIVELLI:
                raise ConfigError(f"livello {self.livello4!r} sconosciuto (livelli: {', '.join(LIVELLI)})")
            if not prova and self.livello4 not in ufficiali4:
                raise ConfigError(f"livello {self.livello4}: nelle uscite ufficiali dello stadio 4 vanno {', '.join(ufficiali4)} (predefinito "
                                  f"{predefinito4}); gli altri servono solo alle prove (--prova)")
        if "5" in stadi:
            predefinito5, ufficiali5 = self.op.livelli5()
            if self.livello5 not in LIVELLI:
                raise ConfigError(f"livello {self.livello5!r} sconosciuto (livelli: {', '.join(LIVELLI)})")
            if not prova and self.livello5 not in ufficiali5:
                raise ConfigError(f"livello {self.livello5}: nelle uscite ufficiali dello stadio 5 vanno {', '.join(ufficiali5)} (predefinito "
                                  f"{predefinito5}); gli altri servono solo alle prove (--prova)")
            predefinito4_5 = self.op.livelli4()[0]
            if not prova and self.livello4 != predefinito4_5:
                raise ConfigError(f"lo stadio 5 nella catena ufficiale accetta dello stadio 4 solo il livello predefinito ({predefinito4_5}), non {self.livello4}: "
                                  "errore subito, non dopo ore (revisore pre-integrazione, D2). Omettere --livello")
            if self.repliche:
                raise ConfigError("--repliche non esiste per lo stadio 5: nessun piano sigillato definisce un null per d2 (SWEEP_PIANO_v2.md sezione 16, D2). "
                                  "Si usa con --fino-a 4 o 4v (confronto col caso dello stadio 4)")
        if self.repliche and "4" not in stadi:
            raise ConfigError("--repliche vale per lo stadio 4: con --fino-a prima del 4 non c'è niente da misurare "
                              "(nello stadio 3 la scala del caso resta quella congelata di s03_sigma_null.json)")
        cfg_sha = {}
        risultati: dict[str, Unita] = {}
        incr = self.op.incrociati(asset)
        mercati = [asset] + [m for m in incr if m != asset]
        # 1.2 su asset e incrociati (lo stadio 2 li legge tutti), con le loro verifiche se ufficiali
        u12: dict[str, Unita] = {}
        u13: dict[str, Unita] = {}
        for m in mercati:
            if "1.2" not in stadi:
                break
            dm0, dm1 = self.op.finestra(m, d0, d1)
            cfg_sha[m] = self.op.config_sha(m)
            par = {"mercato": m, "finestra": f"{dm0}_{dm1}", "da": str(dm0), "a": str(dm1), "prova": prova}
            u12[m] = self._unita("1.2", m, dm0, dm1, prova, {"config": cfg_sha[m]}, par, {}, mese)
            if "1.3" in stadi and (m == asset or not prova):
                ing = {"uscite_1.2": u12[m].manifest["uscite"], "impronta_1.2": u12[m].impronta}
                u13[m] = self._unita("1.3", m, dm0, dm1, prova, ing, par, {"dati": u12[m].etichetta}, mese,
                                     u12[m].cartella)
        risultati["1.2"] = u12[asset]
        if "1.3" in stadi:
            risultati["1.3"] = u13[asset]
        if "2" not in stadi:
            return risultati
        # stadio 2
        etichette_dati = {m: u12[m].etichetta for m in mercati}
        dati = etichette_dati[asset]
        for m in mercati:   # tutti i mercati letti devono avere la stessa etichetta (lo step 2 ha un solo --dati)
            if etichette_dati[m] != dati:
                raise ConfigError(f"stadio 2: i mercati hanno uscite dello stadio 1.2 con etichette diverse {etichette_dati}")
        cfg_sha.setdefault(asset, self.op.config_sha(asset))
        par2 = {"mercato": asset, "finestra": f"{d0}_{d1}", "da": str(d0), "a": str(d1), "prova": prova,
                "dati": dati}
        ing2 = {"config": cfg_sha[asset],
                "minuto_per_mercato": {m: u12[m].manifest["uscite"]["minuto.parquet"] for m in mercati}}
        u2 = self._unita("2", asset, d0, d1, prova, ing2, par2, {"dati": dati}, mese)
        risultati["2"] = u2
        if "2v" in stadi:
            ing = {"uscite_2": u2.manifest["uscite"], "impronta_2": u2.impronta,
                   "minuto_per_mercato": ing2["minuto_per_mercato"]}
            risultati["2v"] = self._unita("2v", asset, d0, d1, prova, ing, par2, {"dati": dati, "input": u2.etichetta},
                                          mese, u2.cartella)
        if "1.4" not in stadi:
            return risultati
        par4 = {**par2, "input": u2.etichetta, "mese_dei_controlli": mese}
        ing4 = {"config": cfg_sha[asset], "uscite_2": u2.manifest["uscite"],
                "minuto_asset": u12[asset].manifest["uscite"]["minuto.parquet"]}
        etich = {"dati": dati, "input": u2.etichetta}
        u4 = self._unita("1.4", asset, d0, d1, prova, ing4, par4, etich, mese)
        risultati["1.4"] = u4
        if "1.4v" in stadi:
            ing = {"uscite_1.4": u4.manifest["uscite"], "impronta_1.4": u4.impronta, **ing4}
            risultati["1.4v"] = self._unita("1.4v", asset, d0, d1, prova, ing, par4, etich, mese, u4.cartella)
        if "3" not in stadi:
            return risultati
        # stadio 3: parte solo con prep (1.4) e input (2) già verificati; ingressi = uscite di 1.4 e 2, config, fonti della ricerca
        self._guardia([("2", asset, u2.cartella), ("1.4", asset, u4.cartella)], prova)
        etich3 = {**etich, "prep": u4.etichetta}
        ing3 = {**ing4, "uscite_1.4": u4.manifest["uscite"], "impronta_1.4": u4.impronta,
                "ricerca": self.op.impronte3(self.livello)}
        par3 = {**par4, "livello": self.livello, "prep": u4.etichetta}
        u3 = self._unita("3", asset, d0, d1, prova, ing3, par3, etich3, mese)
        risultati["3"] = u3
        if "3v" in stadi:
            ing = {"uscite_3": u3.manifest["uscite"], "impronta_3": u3.impronta, **ing3}
            risultati["3v"] = self._unita("3v", asset, d0, d1, prova, ing, par3, etich3, mese, u3.cartella)
        if "4" not in stadi:
            return risultati
        # stadio 4: parte solo con 1.2 (asset e partner), 2, 1.4 e 3 definitivi; ingressi = sha delle uscite lette, config e fonti
        partner = self.op.partner4(asset)
        for q in partner:
            if q not in u12:
                raise ConfigError(f"stadio 4 {asset}: il partner {q} non è fra i mercati incrociati dello stadio 1.2 ({sorted(u12)})")
        self._guardia([("1.2", m, u12[m].cartella) for m in [asset] + partner] + [("2", asset, u2.cartella), ("1.4", asset, u4.cartella),
                                                                                   ("3", asset, u3.cartella)], prova)
        etich_q = {**etich3, "s03": u3.etichetta}
        ing_q = {"config": cfg_sha[asset], "fonti": self.op.impronte4(self.livello4, self.repliche),
                 "minuto_asset": u12[asset].manifest["uscite"]["minuto.parquet"], "sessioni_asset": u12[asset].manifest["uscite"]["sessioni.parquet"],
                 "minuto_partner": {q: u12[q].manifest["uscite"]["minuto.parquet"] for q in partner},
                 "uscite_1.4": u4.manifest["uscite"], "uscite_2": u2.manifest["uscite"],
                 "etichette_s03": {n: u3.manifest["uscite"][n] for n in self.op.file_etichette4(asset)}, "impronta_3": u3.impronta}
        par_q = {**par2, "input": u2.etichetta, "prep": u4.etichetta, "s03": u3.etichetta, "livello": self.livello4, "repliche": self.repliche}
        uq = self._unita("4", asset, d0, d1, prova, ing_q, par_q, etich_q, mese)
        risultati["4"] = uq
        if "4v" in stadi:
            ing = {"uscite_4": uq.manifest["uscite"], "impronta_4": uq.impronta, **ing_q}
            risultati["4v"] = self._unita("4v", asset, d0, d1, prova, ing, par_q, etich_q, mese, uq.cartella)
        if "5" not in stadi:
            return risultati
        # stadio 5: parte solo con 1.2 (asset e partner), 2, 1.4, 3 e 4 definitivi; ingressi = sha delle uscite lette, config e fonti
        self._guardia([("1.2", m, u12[m].cartella) for m in [asset] + partner] + [("2", asset, u2.cartella), ("1.4", asset, u4.cartella), ("3", asset, u3.cartella),
                                                                                   ("4", asset, uq.cartella)], prova)
        etich_5 = {**etich_q, "s04": uq.etichetta}
        ing_5 = {"config": cfg_sha[asset], "fonti": self.op.impronte5(self.livello5),
                 "minuto_asset": u12[asset].manifest["uscite"]["minuto.parquet"], "sessioni_asset": u12[asset].manifest["uscite"]["sessioni.parquet"],
                 "minuto_partner": {q: u12[q].manifest["uscite"]["minuto.parquet"] for q in partner},
                 "uscite_1.4": u4.manifest["uscite"], "uscite_2": u2.manifest["uscite"],
                 "etichette_s03": {n: u3.manifest["uscite"][n] for n in self.op.file_etichette5(asset)}, "impronta_3": u3.impronta,
                 "uscite_4": {n: uq.manifest["uscite"][n] for n in self.op.file_c1_5()}, "impronta_4": uq.impronta}
        par_5 = {**par_q, "s04": uq.etichetta, "livello": self.livello5}
        par_5.pop("repliche", None)
        u5 = self._unita("5", asset, d0, d1, prova, ing_5, par_5, etich_5, mese)
        risultati["5"] = u5
        if "5v" in stadi:
            ing = {"uscite_5": u5.manifest["uscite"], "impronta_5": u5.impronta, **ing_5}
            risultati["5v"] = self._unita("5v", asset, d0, d1, prova, ing, par_5, etich_5, mese, u5.cartella)
        return risultati

    def decisione_finale(self, assets: list[str], risultati: dict[str, dict[str, "Unita"]], prova: bool) -> dict | None:
        """Dopo l'ultimo asset: la regola del plateau fra i mercati (stadio 3, livello esteso o completo). Servono TUTTI i mercati
        dichiarati (salvo ``prova``); stesso livello, config e commit sono controllati da ``decisione3``. None se lo stadio 3 non
        è stato eseguito o il livello è il rapido (nessuna regola)."""
        if not self.stadio3 or self.livello == "rapido" or any("3" not in risultati[a] for a in assets):
            return None
        cartelle = {self.op.mercato3(a): risultati[a]["3"].cartella for a in assets}
        dec = self.op.decisione3(cartelle, self.livello, prova)
        self.rapporto.aggiungi(stadio="3", mercato="tutti", azione="decisione", cartelle={m: str(c) for m, c in cartelle.items()},
                               decisioni={f: d["decisione"] for f, d in dec.items()})
        return dec


def goal_train(assets: list[str], d0: dt.date, d1: dt.date, prova: bool, fino_a: str | None = None,
               mese: str = MESE_CONTROLLI_PREDEFINITO, livello: str | None = None, op: Operatori | None = None,
               stadio3: bool | None = None, repliche: bool = False, stadio4: bool | None = None, stadio5: bool | None = None) -> list[dict]:
    """Punto d'ingresso: gli stadi per ciascun asset, in ordine, poi (stadio 3) la decisione fra i mercati. Restituisce il
    rapporto (una riga per unità). ``livello`` None = il predefinito di ogni stadio; ``repliche``: confronto col caso dello stadio 4."""
    g = GoalTrain(op, stadio3, livello, repliche, stadio4, stadio5)
    risultati = {a: g.esegui(a, d0, d1, prova, fino_a, mese) for a in assets}
    g.decisione_finale(assets, risultati, prova)
    return g.rapporto.righe
