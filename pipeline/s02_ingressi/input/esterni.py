"""Fonti esterne dello step 2: COT e calendari degli eventi di quadro_ricerca, letti in sola lettura.

Ogni file si legge solo se lo sha256 coincide con ``MANIFEST_COT_CALENDARI.json``; un istante ≥ taglio nel file è un
errore (allegato §5.7: nessun filtro silenzioso).

Fonti e copertura (correzione A3 del 20/10/2026, revisione R2). La strada della config è ``leggi_calendario`` e
``leggi_cot_config``: ogni voce (file di un calendario, nodo ``cot`` dell'asset) ha la chiave obbligatoria ``fonte``,
un nome di ``input.fonti``; ogni fonte ha esattamente ``cartella``, ``manifest`` e ``sha256_manifest`` (il manifesto si
legge solo se lo sha coincide). Prima di leggere, i file devono coprire l'ultima sessione richiesta (``copertura``:
``copre_fino`` della voce del manifesto, altrimenti il suo ``limite_dati``): un calendario o un COT che finisce prima è
un errore duro, mai un ``o_to_next`` al tappo o un COT fermo in silenzio. ``leggi_eventi`` e ``leggi_cot`` con un
``Nodo`` restano la lettura a mano (test, script) e rifiutano le voci con la chiave ``fonte``.

Calendario causale (nota del 18/10/2026, D5). Un file di eventi può avere due colonne facoltative di istanti UTC:
``noto_dal`` (da quando il calendario conosce la riga, cioè l'annuncio; vuoto = da sempre) e ``valido_fino`` (da quando
la riga è ritirata da un rinvio o da un annullamento annunciato; vuoto = mai). Una riga PROGRAMMATA è nel calendario
noto all'istante x se ``noto_dal ≤ x < valido_fino``: è il calendario che dà ``o_to_next_*``. Una riga con
``valido_fino`` non è mai un'uscita effettiva e non conta per ``o_since_last_*``: un evento rinviato o annullato non è
uscito alla data originaria, e la data nuova è una riga propria con ``noto_dal`` = annuncio. Colonne assenti o celle
vuote = comportamento di prima, al bit (i file vecchi non le hanno). Il taglio vale su tutti gli istanti del file,
anche su questi due, e anche sulle righe senza ora (che con un campo pieno sono un errore, mai una riga tolta in
silenzio). I due campi hanno il fuso esplicito (Z o ±hh:mm). Un'intestazione che somiglia a ``noto_dal`` o a
``valido_fino`` senza esserlo (``noto_da``, ``Noto_dal``, ``valido_fin``, ``data_noto_dal``, la stessa scritta a
larghezza piena…) è un errore duro: letta come colonna assente sposterebbe in silenzio il calendario al comportamento di
prima. Le colonne extra di un calendario non possono quindi cominciare con ``noto`` o ``valido``, né contenere i due nomi
(``validato``, ``validazione_fonte`` e simili vanno bene).

Righe perse. Una cella dell'ora piena che non si legge, un file con più campi per riga che nell'intestazione (pandas userebbe
la prima colonna come indice e sposterebbe tutte le altre), un file con righe e nessuna ora, un conteggio di righe senza ora
diverso da quello dichiarato (chiave facoltativa ``righe_senza_ora_attese`` della voce di config) sono errori duri: nessuna
riga sparisce dal calendario senza che qualcuno lo sappia. Nei file con le colonne causali anche l'ora ha il fuso
esplicito. I messaggi non riportano il contenuto delle celle, solo righe, conteggi e lunghezze.

Portatore dei campi. ``leggi_eventi`` dà un ``TempiCausali`` quando ci sono campi; un ``np.asarray``, un
``np.concatenate`` o un ``np.where`` a valle li perdono senza errore. Contro questo, ``distanze_eventi`` rifiuta un array
semplice con gli stessi istanti di un calendario causale letto in questo processo (registro delle impronte): la versione
a date effettive si ottiene con ``date_effettive``, che dà un ``TempiEffettivi`` (array di int64 marcato come tale).
"""
from __future__ import annotations

import datetime as dt
import difflib
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline.comune import taglio as T
from pipeline.comune.config import ConfigError, Nodo, sha256_file

COLONNA_NOTO_DAL = "noto_dal"
COLONNA_VALIDO_FINO = "valido_fino"
SENZA_NOTO = int(np.iinfo(np.int64).min)   # noto_dal assente: la riga è nel calendario da sempre
SENZA_FINE = int(np.iinfo(np.int64).max)   # valido_fino assente: la riga non è mai ritirata
# Un istante dei due campi ha il fuso esplicito (Z o ±hh[:mm]): un orario senza fuso sarebbe letto come UTC, e un
# «mezzanotte di New York» scritto senza fuso diventerebbe 4-5 ore troppo presto (il calendario saprebbe in anticipo).
_ISTANTE_CON_FUSO = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2}(\.\d{1,9})?)?(Z|[+-]\d{2}(:?\d{2})?)")
_NOMI_CAMPI = (COLONNA_NOTO_DAL, COLONNA_VALIDO_FINO)


@dataclass(frozen=True)
class FileLetto:
    """Un file esterno letto, per il manifesto."""

    percorso: str
    sha256: str
    righe: int
    escluse: int
    nota: str


def _sola_lettura(a: np.ndarray) -> np.ndarray:
    a.setflags(write=False)
    return a


class TempiCausali(np.ndarray):
    """Istanti (ns UTC, ordinati) di un calendario con righe che hanno ``noto_dal`` o ``valido_fino``.

    È un array di int64 a tutti gli effetti, così chi lo riceve da ``leggi_eventi`` (step 2, verifica 2, eccezioni)
    lavora come prima; in più porta per riga ``noto_dal`` e ``valido_fino`` (``SENZA_NOTO`` / ``SENZA_FINE`` dove
    assenti), che ``distanze_eventi`` legge. I campi seguono l'indicizzazione (maschere, indici, fette) e ``copy``; ogni
    confronto o operazione aritmetica dà un array semplice. Sola lettura: un ordinamento sul posto li scollegherebbe.
    Un'istanza che ha perso i campi (per esempio una vista rifatta a mano) fa errore al calcolo delle distanze: mai un
    calcolo senza i campi.
    """

    _noto_dal: np.ndarray | None
    _valido_fino: np.ndarray | None

    def __new__(cls, tempi: np.ndarray, noto_dal: np.ndarray, valido_fino: np.ndarray) -> "TempiCausali":
        t, n, f = (np.array(x, dtype=np.int64) for x in (tempi, noto_dal, valido_fino))
        if t.ndim != 1 or n.shape != t.shape or f.shape != t.shape:
            raise ConfigError("calendario causale: tempi, noto_dal e valido_fino devono essere vettori della stessa "
                              "lunghezza")
        if t.size > 1 and bool(np.any(t[1:] < t[:-1])):
            raise ConfigError("calendario causale: gli istanti devono essere ordinati")
        r = _sola_lettura(t).view(cls)
        r._noto_dal, r._valido_fino = _sola_lettura(n), _sola_lettura(f)
        return r

    def __array_finalize__(self, obj: object) -> None:
        self._noto_dal = None
        self._valido_fino = None

    @property
    def noto_dal(self) -> np.ndarray:
        """Per riga, da quando la riga è nel calendario noto (``SENZA_NOTO`` = da sempre)."""
        if self._noto_dal is None:
            raise ConfigError("calendario causale: noto_dal perso da un'operazione che non lo propaga")
        return self._noto_dal

    @property
    def valido_fino(self) -> np.ndarray:
        """Per riga, da quando la riga è ritirata (``SENZA_FINE`` = mai)."""
        if self._valido_fino is None:
            raise ConfigError("calendario causale: valido_fino perso da un'operazione che non lo propaga")
        return self._valido_fino

    def __getitem__(self, indice: object) -> object:
        r = super().__getitem__(indice)
        if isinstance(r, TempiCausali) and self._noto_dal is not None:
            r._noto_dal = _sola_lettura(self._noto_dal[indice])
            r._valido_fino = _sola_lettura(self._valido_fino[indice])
            r.setflags(write=False)
        return r

    def __array_ufunc__(self, ufunc: np.ufunc, method: str, *inputs: object, **kwargs: object) -> object:
        semplici = tuple(x.view(np.ndarray) if isinstance(x, TempiCausali) else x for x in inputs)
        if "out" in kwargs:
            kwargs["out"] = tuple(x.view(np.ndarray) if isinstance(x, TempiCausali) else x for x in kwargs["out"])
        return getattr(ufunc, method)(*semplici, **kwargs)

    def copy(self, order: str = "C") -> "TempiCausali":
        """Copia di sola lettura che porta i campi."""
        r = super().copy(order)
        if self._noto_dal is not None:
            r._noto_dal = _sola_lettura(self._noto_dal.copy())
            r._valido_fino = _sola_lettura(self._valido_fino.copy())
        r.setflags(write=False)
        return r

    def __copy__(self) -> "TempiCausali":
        return self.copy()

    def __deepcopy__(self, memo: dict) -> "TempiCausali":
        return self.copy()

    def __reduce__(self) -> tuple:
        costruttore, argomenti, stato = super().__reduce__()
        return costruttore, argomenti, (*stato, self._noto_dal, self._valido_fino)

    def __setstate__(self, stato: tuple) -> None:
        super().__setstate__(stato[:-2])
        noto, fino = stato[-2:]
        self._noto_dal = None if noto is None else _sola_lettura(noto)
        self._valido_fino = None if fino is None else _sola_lettura(fino)
        self.setflags(write=False)


class TempiEffettivi(np.ndarray):
    """Istanti (ns UTC) di un calendario a date effettive, cioè senza le righe ritirate: un array di int64 a tutti gli
    effetti, marcato come scelta esplicita (``date_effettive``) così che ``distanze_eventi`` non lo scambi per un
    calendario causale che ha perso i campi."""


_IMPRONTE_CAUSALI: set[bytes] = set()   # impronte degli istanti dei calendari causali letti da leggi_eventi


def _impronta(tempi: np.ndarray) -> bytes | None:
    """sha256 degli istanti, o None se non sono un vettore di int64 (non può essere un calendario causale)."""
    a = np.asarray(tempi)
    if a.dtype != np.int64 or a.ndim != 1:
        return None
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).digest()


def azzera_registro_causali() -> None:
    """Svuota il registro delle impronte dei calendari causali: solo per i test, che leggono calendari sintetici."""
    _IMPRONTE_CAUSALI.clear()


def _rifiuta_causale_senza_campi(eventi: np.ndarray) -> None:
    """Errore duro se ``eventi`` è un array semplice con gli istanti di un calendario causale letto in questo processo:
    i campi sono andati persi a monte, e il calcolo darebbe il calendario di prima senza avvisare."""
    if not _IMPRONTE_CAUSALI or isinstance(eventi, (TempiCausali, TempiEffettivi)):
        return
    if _impronta(eventi) in _IMPRONTE_CAUSALI:
        raise ConfigError("calendario causale: un array semplice con gli stessi istanti di un calendario con noto_dal / "
                          f"valido_fino ({np.asarray(eventi).size} righe): i campi sono andati persi a monte (np.asarray, "
                          "np.concatenate, np.where…); passare il TempiCausali di leggi_eventi, oppure "
                          "date_effettive per la versione a date effettive")


def _controlla_intestazioni(d: pd.DataFrame, file: str, esenti: tuple) -> None:
    """Errore duro per una colonna che somiglia a ``noto_dal`` o a ``valido_fino`` senza esserlo. Il nome si normalizza
    (NFKC, quindi anche la larghezza piena; minuscole; senza spazi né BOM): è sospetto se comincia con «noto» o «valido»,
    se contiene uno dei due nomi (``data_noto_dal``) o se è molto vicino a uno dei due. I nomi esatti e le colonne
    dichiarate in config (ora, non programmata) sono esenti; ``validato`` e ``validazione_fonte`` non sono sospette."""
    for c in d.columns:
        nome = str(c)
        if nome in _NOMI_CAMPI or nome in esenti:
            continue
        k = re.sub(r"[\s﻿​]", "", unicodedata.normalize("NFKC", nome).lower())
        if (k.startswith(("noto", "valido")) or any(n in k for n in _NOMI_CAMPI)
                or max(difflib.SequenceMatcher(None, k, n).ratio() for n in _NOMI_CAMPI) >= 0.8):
            raise ConfigError(f"{file}: la colonna {nome!r} somiglia a {COLONNA_NOTO_DAL} o {COLONNA_VALIDO_FINO} "
                              "senza essere uno dei due nomi esatti (minuscole, underscore): letta come assente "
                              "sposterebbe il calendario al comportamento di prima")


CHIAVI_FONTE = ("cartella", "manifest", "sha256_manifest")
_SHA256 = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class FonteEsterna:
    """Una fonte di ``comune.json → input.fonti`` controllata (correzione A3 del 20/10/2026, revisione R2).

    Chiavi della config, tutte obbligatorie e nessun'altra: ``cartella``, ``manifest`` (nome del file nella cartella),
    ``sha256_manifest`` (sha256 del manifesto, come ``quote_roll`` in ``comune/fonti.py``). Il manifesto si legge solo se
    lo sha coincide; ``limite_dati`` (data ISO) e le voci ``file`` vengono da quel contenuto, letto una volta sola."""

    nome: str
    cartella: Path
    manifest: Path
    sha256_manifest: str
    limite_dati: dt.date
    voci: tuple[dict, ...]


def _data_iso(testo: object, dove: str) -> dt.date:
    """Una data ISO AAAA-MM-GG, altrimenti errore duro."""
    if not isinstance(testo, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", testo):
        raise ConfigError(f"{dove}: non è una data AAAA-MM-GG")
    try:
        return dt.date.fromisoformat(testo)
    except ValueError as e:
        raise ConfigError(f"{dove}: data non valida ({e})") from e


def fonte_esterna(fonti: Nodo, nome: object) -> FonteEsterna:
    """La fonte ``nome`` di ``input.fonti``, col manifesto controllato dallo sha256 della config. Errori duri: nome che
    non è una stringa o assente in ``fonti``; chiavi diverse da ``CHIAVI_FONTE``; sha non di 64 cifre esadecimali o
    diverso; manifesto senza ``limite_dati`` (data) o senza la lista ``file``."""
    if not isinstance(nome, str) or not nome:
        raise ConfigError(f"{fonti.percorso}: il nome di una fonte deve essere una stringa non vuota")
    nodo = fonti[nome]
    if not isinstance(nodo, Nodo) or set(nodo.chiavi()) != set(CHIAVI_FONTE):
        trovate = sorted(nodo.chiavi()) if isinstance(nodo, Nodo) else type(nodo).__name__
        raise ConfigError(f"{fonti.percorso}.{nome}: servono esattamente le chiavi {list(CHIAVI_FONTE)}, trovate {trovate}")
    atteso = nodo["sha256_manifest"]
    if not isinstance(atteso, str) or not _SHA256.fullmatch(atteso):
        raise ConfigError(f"{nodo.percorso}.sha256_manifest: servono 64 cifre esadecimali minuscole")
    cartella = Path(nodo["cartella"])
    p_man = cartella / nodo["manifest"]
    trovato = sha256_file(p_man)
    if trovato != atteso:
        raise ConfigError(f"{nodo.percorso}: manifesto {p_man.name} con sha256 {trovato[:12]}… diverso da "
                          f"sha256_manifest {atteso[:12]}…")
    try:
        man = json.loads(p_man.read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ConfigError(f"manifesto non leggibile: {p_man} ({e})") from e
    if not isinstance(man, dict) or not isinstance(man.get("file"), list):
        raise ConfigError(f"{p_man.name}: manca la lista «file»")
    if "limite_dati" not in man:
        raise ConfigError(f"{p_man.name}: manca «limite_dati» (fino a quando arrivano i dati della fonte)")
    limite = _data_iso(man["limite_dati"], f"{p_man.name}: limite_dati")
    return FonteEsterna(nome=nome, cartella=cartella, manifest=p_man, sha256_manifest=atteso, limite_dati=limite,
                        voci=tuple(man["file"]))


def _voce_manifesto(fonte: Nodo | FonteEsterna, relativo: str) -> tuple[Path, dict]:
    """(cartella, voce unica del manifesto con lo sha) di un file. Con una ``FonteEsterna`` il manifesto è quello già
    controllato; con un ``Nodo`` (lettura a mano, solo voci senza la chiave ``fonte``) si rilegge senza sha."""
    if isinstance(fonte, FonteEsterna):
        cartella, nome_man, voci = fonte.cartella, fonte.manifest.name, list(fonte.voci)
    else:
        cartella = Path(fonte["cartella"])
        p_man = cartella / fonte["manifest"]
        nome_man = p_man.name
        try:
            voci = json.loads(p_man.read_text(encoding="utf-8"))["file"]
        except (OSError, json.JSONDecodeError, KeyError) as e:
            raise ConfigError(f"manifesto non leggibile: {p_man} ({e})") from e
    trovate = [v for v in voci if isinstance(v, dict) and v.get("file") == relativo]
    if len(trovate) != 1 or not trovate[0].get("sha256"):
        raise ConfigError(f"{nome_man}: nessuna voce con sha per {relativo}")
    return cartella, trovate[0]


def _voce(fonte: Nodo | FonteEsterna, relativo: str) -> tuple[Path, str]:
    cartella, voce = _voce_manifesto(fonte, relativo)
    p = cartella / relativo
    sha = sha256_file(p)
    if sha != voce["sha256"]:
        raise ConfigError(f"{relativo}: sha256 {sha[:12]}… diverso dal manifesto {voce['sha256'][:12]}…")
    return p, sha


def copertura(fonte: FonteEsterna, relativo: str) -> dt.date:
    """Fino a che giorno (compreso) il file ``relativo`` ha tutti i dati della sua fonte: ``copre_fino`` della sua voce
    nel manifesto se c'è (una copia al byte di un file vecchio dentro una cartella nuova copre solo fin dove copriva),
    altrimenti ``limite_dati`` del manifesto, che per regola vale per ogni file che non dichiara il suo (i manifesti
    vecchi non hanno ``copre_fino``). Un ``copre_fino`` dopo ``limite_dati`` è un errore."""
    _cartella, voce = _voce_manifesto(fonte, relativo)
    if "copre_fino" not in voce:
        return fonte.limite_dati
    fino = _data_iso(voce["copre_fino"], f"{fonte.manifest.name}: copre_fino di {relativo}")
    if fino > fonte.limite_dati:
        raise ConfigError(f"{fonte.manifest.name}: copre_fino {fino} di {relativo} dopo limite_dati {fonte.limite_dati}")
    return fino


def _controlla_copertura(fino: dt.date, ultima_sessione: dt.date, cosa: str) -> None:
    """Errore duro se i dati di ``cosa`` finiscono prima dell'ultima sessione richiesta: senza, ``o_to_next_*`` andrebbe
    al tappo e il COT resterebbe fermo all'ultimo rapporto, in silenzio, fino alla fine della finestra."""
    if not isinstance(ultima_sessione, dt.date):
        raise ConfigError(f"{cosa}: l'ultima sessione richiesta deve essere una data")
    if fino < ultima_sessione:
        raise ConfigError(f"{cosa}: i file coprono fino al {fino}, l'ultima sessione richiesta è il {ultima_sessione}: "
                          "servono i file del periodo (una fonte con limite_dati o copre_fino non prima di quella data)")


def _fonte_della_voce(fonti: Nodo, voce: object, dove: str) -> FonteEsterna:
    """La fonte di una voce (calendario o COT): chiave ``fonte`` obbligatoria, risolta in ``input.fonti``."""
    if not (isinstance(voce, (dict, Nodo)) and "fonte" in voce):
        raise ConfigError(f"{dove}: chiave «fonte» assente (nessun default): ogni voce dichiara la sua fonte di "
                          "input.fonti")
    return fonte_esterna(fonti, voce["fonte"])


def _rifiuta_fonte_senza_controllo(fonte: Nodo | FonteEsterna, voce: object, dove: str) -> None:
    """Una voce con la chiave ``fonte`` si legge solo dalla ``FonteEsterna`` controllata con quel nome
    (``leggi_calendario``, ``leggi_cot_config``): un ``Nodo`` passato a mano salterebbe sha del manifesto e copertura."""
    if isinstance(voce, (dict, Nodo)) and "fonte" in voce:
        if not isinstance(fonte, FonteEsterna) or fonte.nome != voce["fonte"]:
            raise ConfigError(f"{dove}: la voce dichiara la fonte {voce['fonte']!r} e va letta con leggi_calendario / "
                              "leggi_cot_config (sha del manifesto e copertura controllati), non con un nodo a mano")


def _cella_sbagliata(file: str, colonna: str, riga: int, lunghezza: int, quante: int) -> ConfigError:
    """Errore per una cella che non è un istante UTC con fuso esplicito: riga, lunghezza e conteggio, mai il contenuto."""
    return ConfigError(f"{file}: «{colonna}» alla riga {riga} non è un istante UTC con fuso esplicito (cella di "
                       f"{lunghezza} caratteri); {quante} celle in tutto")


def _istanti_facoltativi(d: pd.DataFrame, colonna: str, assente: int, file: str) -> np.ndarray:
    """Istanti (ns UTC) di una colonna facoltativa su TUTTE le righe del file: ``assente`` dove la cella è vuota; una
    cella piena che non è un istante ISO con fuso esplicito (anche un numero, che pandas leggerebbe come ns dal 1970, o
    un orario senza fuso, che sarebbe letto come UTC) è un errore, mai un'assenza silenziosa."""
    s = d[colonna]
    testo = s.astype(str).str.strip()
    piena = ~(s.isna() | (testo == "")).to_numpy()
    ns = np.full(len(s), assente, dtype=np.int64)
    if piena.any():
        celle = testo[piena]
        valida = celle.str.fullmatch(_ISTANTE_CON_FUSO.pattern).to_numpy(dtype=bool)
        buona = np.zeros(celle.size, dtype=np.int64)
        riuscita = valida.copy()
        if valida.any():
            t = pd.to_datetime(celle[valida], utc=True, errors="coerce", format="ISO8601")
            riuscita[valida] = t.notna().to_numpy()
            buona[valida] = t.fillna(pd.Timestamp(0, tz="UTC")).astype("int64").to_numpy()
        sbagliata = ~riuscita
        if sbagliata.any():
            k = int(np.flatnonzero(sbagliata)[0])
            raise _cella_sbagliata(file, colonna, int(np.flatnonzero(piena)[k]) + 2, len(celle.iloc[k]),
                                   int(sbagliata.sum()))
        ns[piena] = buona
    return ns


def _celle_ora_piene(d: pd.DataFrame, colonna: str) -> tuple[pd.Series, np.ndarray]:
    """(testo della colonna dell'ora, maschera delle celle piene). Una cella di soli spazi è vuota, come per i campi."""
    testo = d[colonna].astype(str).str.strip()
    return testo, ~(d[colonna].isna() | (testo == "")).to_numpy()


def _controlla_fuso_ora(d: pd.DataFrame, colonna: str, file: str) -> None:
    """Nei file con le colonne causali (tutti nuovi) anche l'ora ha il fuso esplicito, come i due campi: un orario senza
    fuso o in un altro formato non si sposta in silenzio né diventa «riga senza ora»."""
    testo, piena = _celle_ora_piene(d, colonna)
    sbagliata = piena & ~testo.str.fullmatch(_ISTANTE_CON_FUSO.pattern).to_numpy(dtype=bool)
    if sbagliata.any():
        k = int(np.flatnonzero(sbagliata)[0])
        raise _cella_sbagliata(file, colonna, k + 2, len(testo.iloc[k]), int(sbagliata.sum()))


def _controlla_ore_leggibili(d: pd.DataFrame, t: pd.Series, colonna: str, file: str) -> None:
    """Errore duro se una cella piena dell'ora non si legge (pandas mette NaT): senza, la riga uscirebbe dal calendario
    come «riga senza ora» e sposterebbe in silenzio ``o_to_next`` e ``o_since_last``. Le celle vuote restano righe senza ora."""
    _, piena = _celle_ora_piene(d, colonna)
    illeggibile = piena & t.isna().to_numpy()
    if illeggibile.any():
        raise ConfigError(f"{file}: {int(illeggibile.sum())} celle piene di «{colonna}» non leggibili come istante "
                          f"(prima: riga {int(np.flatnonzero(illeggibile)[0]) + 2})")


def _campi_causali(d: pd.DataFrame, ok: np.ndarray, ora: np.ndarray, taglio: int, file: str
                   ) -> tuple[np.ndarray, np.ndarray, str]:
    """``noto_dal`` e ``valido_fino`` delle righe ``ok`` e la nota per il manifesto (vuota senza le colonne).

    Controlli, tutti errori duri: celle ben formate e taglio su entrambi gli istanti di TUTTE le righe, anche quelle
    senza ora; una riga senza ora con un campo pieno; ``noto_dal`` non dopo l'ora dell'evento (un evento non può essere
    noto dopo che è avvenuto); ``valido_fino`` dopo ``noto_dal`` (altrimenti la riga non sarebbe mai nel calendario
    noto)."""
    noto = np.full(len(d), SENZA_NOTO, dtype=np.int64)
    fine = np.full(len(d), SENZA_FINE, dtype=np.int64)
    if COLONNA_NOTO_DAL not in d.columns and COLONNA_VALIDO_FINO not in d.columns:
        return noto[ok], fine[ok], ""
    if COLONNA_NOTO_DAL in d.columns:
        noto = _istanti_facoltativi(d, COLONNA_NOTO_DAL, SENZA_NOTO, file)
        T.verifica(noto[noto != SENZA_NOTO], taglio, f"calendario {file} ({COLONNA_NOTO_DAL})")
    if COLONNA_VALIDO_FINO in d.columns:
        fine = _istanti_facoltativi(d, COLONNA_VALIDO_FINO, SENZA_FINE, file)
        T.verifica(fine[fine != SENZA_FINE], taglio, f"calendario {file} ({COLONNA_VALIDO_FINO})")
    orfana = ~ok & ((noto != SENZA_NOTO) | (fine != SENZA_FINE))
    if orfana.any():
        raise ConfigError(f"{file}: {int(orfana.sum())} righe senza ora con {COLONNA_NOTO_DAL} o {COLONNA_VALIDO_FINO} "
                          f"(prima: riga {int(np.flatnonzero(orfana)[0]) + 2})")
    righe = np.flatnonzero(ok) + 2
    noto, fine = noto[ok], fine[ok]
    con_noto, con_fine = noto != SENZA_NOTO, fine != SENZA_FINE
    dopo = con_noto & (noto > ora)
    if dopo.any():
        raise ConfigError(f"{file}: {int(dopo.sum())} righe con {COLONNA_NOTO_DAL} dopo l'ora dell'evento "
                          f"(prima: riga {int(righe[np.flatnonzero(dopo)[0]])})")
    vuota = con_noto & con_fine & (fine <= noto)
    if vuota.any():
        raise ConfigError(f"{file}: {int(vuota.sum())} righe con {COLONNA_VALIDO_FINO} non dopo {COLONNA_NOTO_DAL} "
                          f"(prima: riga {int(righe[np.flatnonzero(vuota)[0]])})")
    return noto, fine, (f"; campi causali: {int(con_noto.sum())} righe con {COLONNA_NOTO_DAL}, "
                        f"{int(con_fine.sum())} con {COLONNA_VALIDO_FINO}")


def leggi_eventi(fonte: Nodo | FonteEsterna, voci: list, taglio: int
                 ) -> tuple[np.ndarray, np.ndarray, list[FileLetto]]:
    """(istanti ns UTC ordinati, maschera «programmato», file letti). Le righe senza ora si tolgono e si contano.

    Se almeno una riga ha ``noto_dal`` o ``valido_fino`` (colonne facoltative, vedi la docstring del modulo) gli
    istanti sono un ``TempiCausali``, che per tutto il resto è un array di int64; altrimenti sono un array semplice,
    identico al bit a quello di prima.

    Lettura a mano con una sola fonte per tutte le voci: non controlla lo sha del manifesto né la copertura se ``fonte``
    è un ``Nodo``. La strada della config è ``leggi_calendario``; una voce con la chiave ``fonte`` letta da qui con un
    ``Nodo`` (o con una fonte di altro nome) è un errore duro."""
    for i, v in enumerate(voci):
        _rifiuta_fonte_senza_controllo(fonte, v, f"voce {i} ({v.get('file') if isinstance(v, dict) else v!r})")
    return _leggi_voci([(fonte, v) for v in voci], taglio)


def leggi_calendario(par_input: Nodo, nome: str, taglio: int, ultima_sessione: dt.date
                     ) -> tuple[np.ndarray, np.ndarray, list[FileLetto]]:
    """Il calendario ``nome`` di ``input.eventi`` come lo legge lo step 2 (correzione A3 del 20/10/2026, revisione R2).

    Ogni voce ha la chiave obbligatoria ``fonte`` (un nome di ``input.fonti``, nessun default), risolta con
    ``fonte_esterna`` (sha del manifesto controllato). Prima di leggere un file: la copertura del calendario, cioè la più
    tarda ``copertura`` delle sue voci, non è prima di ``ultima_sessione`` (errore duro: altrimenti ``o_to_next_<nome>``
    andrebbe al tappo in silenzio sulle sessioni oltre i file). Il resto è ``leggi_eventi``, al bit."""
    voci = list(par_input["eventi"][nome])
    if not voci:
        raise ConfigError(f"input.eventi.{nome}: nessun file")
    coppie, fino = [], None
    for i, v in enumerate(voci):
        f = _fonte_della_voce(par_input["fonti"], v, f"input.eventi.{nome}[{i}]")
        c = copertura(f, v["file"])
        fino = c if fino is None else max(fino, c)
        coppie.append((f, v))
    _controlla_copertura(fino, ultima_sessione, f"calendario {nome}")
    return _leggi_voci(coppie, taglio)


def _leggi_voci(coppie: list, taglio: int) -> tuple[np.ndarray, np.ndarray, list[FileLetto]]:
    """Corpo comune di ``leggi_eventi`` e ``leggi_calendario``: (fonte, voce) per file, nell'ordine dato."""
    if not coppie:
        raise ConfigError("calendario senza file")
    tempi, programmati, noti, fini, letti = [], [], [], [], []
    for fonte, v in coppie:
        p, sha = _voce(fonte, v["file"])
        try:
            d = pd.read_csv(p)
        except (OSError, pd.errors.ParserError) as e:
            raise ConfigError(f"{p}: non leggibile ({e})") from e
        col_np = v["colonna_non_programmata"]
        _controlla_intestazioni(d, v["file"], (v["colonna_ora"], col_np))
        if not isinstance(d.index, pd.RangeIndex):
            raise ConfigError(f"{v['file']}: righe con più campi dell'intestazione (pandas ha usato la prima colonna come "
                              "indice e ha spostato le altre): una virgola finale su ogni riga?")
        causale = COLONNA_NOTO_DAL in d.columns or COLONNA_VALIDO_FINO in d.columns
        if causale:
            _controlla_fuso_ora(d, v["colonna_ora"], v["file"])
        t = pd.to_datetime(d[v["colonna_ora"]], utc=True, errors="coerce")
        _controlla_ore_leggibili(d, t, v["colonna_ora"], v["file"])
        senza = int(t.isna().sum())
        if "righe_senza_ora_attese" in v and v["righe_senza_ora_attese"] != senza:
            raise ConfigError(f"{v['file']}: {senza} righe senza ora, attese {v['righe_senza_ora_attese']} "
                              "(righe_senza_ora_attese in config)")
        prog = np.ones(len(d), bool) if col_np is None else ~d[col_np].astype(bool).to_numpy()
        ok = t.notna().to_numpy()
        if len(d) and not ok.any():
            raise ConfigError(f"{v['file']}: {len(d)} righe e nessuna con l'ora in «{v['colonna_ora']}» (colonne spostate?)")
        ns = t[ok].astype("int64").to_numpy()
        T.verifica(ns, taglio, f"calendario {v['file']}")
        noto, fine, nota_campi = _campi_causali(d, ok, ns, taglio, v["file"])
        tempi.append(ns)
        programmati.append(prog[ok])
        noti.append(noto)
        fini.append(fine)
        letti.append(FileLetto(percorso=str(p), sha256=sha, righe=len(d), escluse=senza,
                               nota=f"{senza} righe senza ora tolte (in DEF finivano in coda all'ordinamento)"
                                    + nota_campi))
    ts = np.concatenate(tempi)
    pg = np.concatenate(programmati)
    o = np.argsort(ts, kind="mergesort")
    noto, fine = np.concatenate(noti)[o], np.concatenate(fini)[o]
    if bool(np.any(noto != SENZA_NOTO) or np.any(fine != SENZA_FINE)):
        causali = TempiCausali(ts[o], noto, fine)
        _IMPRONTE_CAUSALI.add(_impronta(causali))
        return causali, pg[o], letti
    return ts[o], pg[o], letti


def distanze_eventi(chiusura_ns: np.ndarray, eventi: np.ndarray, programmati: np.ndarray, tappo_min: float
                    ) -> tuple[np.ndarray, np.ndarray]:
    """Minuti dalla chiusura della barra al prossimo evento PROGRAMMATO (> chiusura) e dall'ultimo evento avvenuto
    (≤ chiusura, programmato o no), con tappo. DEF/common.py:237-247: gli orari programmati sono noti in anticipo.

    Con ``eventi`` di tipo ``TempiCausali`` il prossimo evento è quello del calendario noto alla chiusura e l'ultimo
    è l'ultima uscita effettiva (``distanze_causali``); con un array semplice il calcolo è quello di sempre."""
    if isinstance(eventi, TempiCausali):
        return distanze_causali(chiusura_ns, eventi, programmati, eventi.noto_dal, eventi.valido_fino, tappo_min)
    _rifiuta_causale_senza_campi(eventi)
    evp = eventi[programmati]
    if evp.size:
        i = np.searchsorted(evp, chiusura_ns, side="right")
        prossimo = np.where(i < evp.size, (evp[np.minimum(i, evp.size - 1)] - chiusura_ns) / 60e9, tappo_min)
    else:   # nessun evento programmato: sempre il tappo (prima: IndexError sull'indice -1 di un vettore vuoto)
        prossimo = np.full(np.shape(chiusura_ns), tappo_min, dtype=np.float64)
    if eventi.size:
        j = np.searchsorted(eventi, chiusura_ns, side="right") - 1
        ultimo = np.where(j >= 0, (chiusura_ns - eventi[np.maximum(j, 0)]) / 60e9, tappo_min)
    else:   # nessun evento: sempre il tappo
        ultimo = np.full(np.shape(chiusura_ns), tappo_min, dtype=np.float64)
    return np.minimum(prossimo, tappo_min), np.minimum(ultimo, tappo_min)


def distanze_causali(chiusura_ns: np.ndarray, tempi: np.ndarray, programmati: np.ndarray, noto_dal: np.ndarray,
                     valido_fino: np.ndarray, tappo_min: float) -> tuple[np.ndarray, np.ndarray]:
    """Come ``distanze_eventi`` ma col calendario noto a ogni chiusura x (nota del 18/10/2026, D5).

    Prossimo: il più vicino fra le righe programmate con ``noto_dal ≤ x < valido_fino`` e ora > x; ultimo: la più
    recente fra le righe SENZA ``valido_fino`` con ora ≤ x (una riga ritirata non è mai uscita). ``noto_dal`` e
    ``valido_fino`` valgono ``SENZA_NOTO`` / ``SENZA_FINE`` dove assenti; ``tempi`` è ordinato. Le chiusure possono
    stare in qualunque ordine. Con tutti i campi assenti dà gli stessi numeri di ``distanze_eventi``, al bit."""
    t = np.asarray(tempi, dtype=np.int64)
    n = np.asarray(noto_dal, dtype=np.int64)
    f = np.asarray(valido_fino, dtype=np.int64)
    p = np.asarray(programmati, dtype=bool)
    if t.ndim != 1 or not (t.shape == n.shape == f.shape == p.shape):
        raise ConfigError("calendario causale: tempi, programmati, noto_dal e valido_fino devono avere la stessa "
                          f"lunghezza (trovate {t.shape}, {p.shape}, {n.shape}, {f.shape})")
    if t.size > 1 and bool(np.any(t[1:] < t[:-1])):   # una fetta rovesciata o un indice sparso: la ricerca ordinata mentirebbe
        raise ConfigError("calendario causale: gli istanti devono essere ordinati")
    x = np.asarray(chiusura_ns)
    ordine = None
    if x.size > 1 and bool(np.any(x[1:] < x[:-1])):
        ordine = np.argsort(x, kind="stable")
        x = x[ordine]
    prossimo = np.full(x.shape, tappo_min, dtype=np.float64)
    tp, np_, fp = t[p], n[p], f[p]
    if tp.size:
        # L'insieme delle righe attive cambia solo ai bordi (annunci e ritiri): dentro ogni tratto fra due bordi
        # vale quello del bordo di sinistra, e il più vicino evento dopo x è una ricerca ordinata come prima.
        bordi = np.unique(np.concatenate((np_[np_ != SENZA_NOTO], fp[fp != SENZA_FINE])))
        estremi = np.concatenate(([0], np.searchsorted(x, bordi, side="left"), [x.size]))
        sinistri = np.concatenate(([SENZA_NOTO], bordi))
        for k in range(bordi.size + 1):
            a, b = int(estremi[k]), int(estremi[k + 1])
            if a == b:
                continue
            tk = tp[(np_ <= sinistri[k]) & (sinistri[k] < fp)]
            if not tk.size:
                continue
            xs = x[a:b]
            i = np.searchsorted(tk, xs, side="right")
            prossimo[a:b] = np.where(i < tk.size, (tk[np.minimum(i, tk.size - 1)] - xs) / 60e9, tappo_min)
    ultimo = np.full(x.shape, tappo_min, dtype=np.float64)
    eff = t[f == SENZA_FINE]
    if eff.size:
        j = np.searchsorted(eff, x, side="right") - 1
        ultimo = np.where(j >= 0, (x - eff[np.maximum(j, 0)]) / 60e9, tappo_min)
    if ordine is not None:
        inverso = np.empty_like(ordine)
        inverso[ordine] = np.arange(ordine.size)
        prossimo, ultimo = prossimo[inverso], ultimo[inverso]
    return np.minimum(prossimo, tappo_min), np.minimum(ultimo, tappo_min)


def date_effettive(tempi: np.ndarray, programmati: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Il calendario a date effettive, senza le righe ritirate (``valido_fino``): istanti come ``TempiEffettivi`` (array
    di int64 senza campi, marcato come scelta esplicita) e programmati come array semplice. Con questi
    ``distanze_eventi`` dà la versione non causale (D5, punto 5, conteggio delle righe che differiscono). Per le
    classi «finestra di un evento» sono le uniche uscite avvenute. Un array semplice resta com'è."""
    if not isinstance(tempi, TempiCausali):
        return tempi, programmati
    tieni = tempi.valido_fino == SENZA_FINE
    return tempi.view(np.ndarray)[tieni].view(TempiEffettivi), np.asarray(programmati)[tieni]


@dataclass(frozen=True)
class Cot:
    """Rapporti COT di una categoria: istante di disponibilità (ns UTC, già con la latenza), netto/OI e variazione."""

    disponibile: np.ndarray
    netto: np.ndarray
    variazione: np.ndarray
    file: FileLetto


def leggi_cot_config(par_input: Nodo, desc: Nodo, taglio: int, ultima_sessione: dt.date) -> Cot:
    """Il COT dell'asset come lo legge lo step 2 (correzione A3 del 20/10/2026, revisione R2): ``desc`` (nodo ``cot``
    dell'asset) ha la chiave obbligatoria ``fonte``, risolta con ``fonte_esterna``; prima di leggere, la ``copertura``
    del file non è prima di ``ultima_sessione`` (errore duro: altrimenti il COT resterebbe fermo all'ultimo rapporto
    del file, in silenzio). Colonna del rilascio e latenza da ``input.cot``. Il resto è ``leggi_cot``, al bit."""
    f = _fonte_della_voce(par_input["fonti"], desc, desc.percorso)
    _controlla_copertura(copertura(f, desc["file"]), ultima_sessione, f"COT {desc['file']}")
    par_cot = par_input["cot"]
    return leggi_cot(f, desc, par_cot["colonna_rilascio"], int(par_cot["latenza_min"]), taglio)


def _istanti_cot(d: pd.DataFrame, colonna: str, file: str) -> pd.Series:
    """Istanti UTC di una colonna del COT: ogni cella vuota o non leggibile è un errore duro (mai un NaT che il massimo
    con l'altra colonna salterebbe in silenzio). Il messaggio ha solo conteggi e righe."""
    t = pd.to_datetime(d[colonna], utc=True, errors="coerce")
    if t.isna().any():
        raise ConfigError(f"{file}: {int(t.isna().sum())} celle di «{colonna}» vuote o non leggibili come istante "
                          f"(prima: riga {int(np.flatnonzero(t.isna().to_numpy())[0]) + 2})")
    return t


def leggi_cot(fonte: Nodo | FonteEsterna, desc: Nodo, colonna_rilascio: str, latenza_min: int, taglio: int) -> Cot:
    """COT dell'asset: disponibile da max(rilascio, disponibile_dal) + latenza (D3, punto 5; DEF/common.py:256-272).

    Entrambe le colonne di istanti: ogni cella leggibile (errore duro) e nessun istante ≥ taglio. Con un ``Nodo`` è la
    lettura a mano (nessuno sha del manifesto, nessuna copertura); la strada della config è ``leggi_cot_config``."""
    _rifiuta_fonte_senza_controllo(fonte, desc, f"COT {desc['file']}")
    p, sha = _voce(fonte, desc["file"])
    try:
        d = pd.read_csv(p, dtype={"codice_cftc": str})
    except (OSError, pd.errors.ParserError) as e:
        raise ConfigError(f"{p}: non leggibile ({e})") from e
    rilascio = pd.to_datetime(d[colonna_rilascio], utc=True, errors="coerce")
    if rilascio.isna().any():
        raise ConfigError(f"{p.name}: {int(rilascio.isna().sum())} rilasci senza ora")
    T.verifica(rilascio.astype("int64").to_numpy(), taglio, f"COT {desc['file']} (rilascio)")
    da = _istanti_cot(d, desc["colonna_disponibile"], p.name)
    T.verifica(da.astype("int64").to_numpy(), taglio, f"COT {desc['file']} ({desc['colonna_disponibile']})")
    disp = pd.concat([rilascio, da], axis=1).max(axis=1)
    cat = desc["categoria"]
    netto = ((d[f"{cat}_long"] - d[f"{cat}_short"]) / d["oi"]).to_numpy(dtype=np.float64)
    tab = pd.DataFrame({"t": disp.astype("int64").to_numpy() + int(latenza_min) * 60_000_000_000,
                        "data": d["report_date"].astype(str).to_numpy(), "netto": netto})
    senza = int(tab["netto"].isna().sum())
    tab = tab.dropna(subset=["netto"]).sort_values(["t", "data"], kind="mergesort")
    var = tab["netto"].diff().to_numpy()
    return Cot(disponibile=tab["t"].to_numpy(np.int64), netto=tab["netto"].to_numpy(), variazione=var,
               file=FileLetto(percorso=str(p), sha256=sha, righe=len(d), escluse=senza,
                              nota=f"{senza} rapporti senza la categoria {cat} (prima del 2010 per i disaggregati) tolti"))


def allinea_cot(cot: Cot, chiusura_ns: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Ultimo rapporto disponibile entro la chiusura della barra (uguaglianza inclusa); NaN prima del primo."""
    j = np.searchsorted(cot.disponibile, chiusura_ns, side="right") - 1
    ok = j >= 0
    jj = np.maximum(j, 0)
    return np.where(ok, cot.netto[jj], np.nan), np.where(ok, cot.variazione[jj], np.nan)
