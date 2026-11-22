"""Proposte di eccezione per lo step 1 (decisione di Dennis del 12/10/2026, per la corsa completa).

Le classi con un evento di calendario preciso si sigillano con lo script più un campione di controllo letto; i salti e
le sessioni senza spiegazione restano uno per uno, a mano. Quattro comandi (più ``campione-sigilli``, il campione per
la revisione di Dennis):

* ``proponi-eccezioni`` (``proponi``): lo step 1 in modo «raccogli» elenca salti, barre di bordo e sessioni fuori norma
  non ancora sigillati, li classifica e scrive ``eccezioni_proposte/<asset>_<finestra>.json``
  con, per ogni classe di calendario, un campione estratto a caso (seme in config) da leggere prima del sigillo;
* ``accetta-eccezioni`` (``accetta``): aggiunge a ``config/eccezioni/<asset>.json`` le voci delle classi di calendario,
  solo se ogni voce del campione risulta letta, con classe, spiegazione generata, chi ha letto e sha del file delle
  proposte. Le voci «da spiegare» non si aggiungono mai da qui, e nemmeno le voci del periodo di conferma: un file con
  una voce di conferma senza il flag ``senza_prezzi`` si rifiuta (la lettura dei prezzi del periodo chiuso non si
  fa). Poi si risigilla e si committa;
* ``accetta-eccezioni-conferma`` (``accetta_conferma``): aggiunge in blocco, senza lettura, le sole voci del periodo di
  conferma (sotto);
* ``sigilla-a-mano`` (``aggiungi_a_mano``): aggiunge le voci «da spiegare» con la spiegazione scritta a mano, una per
  una.

Classi (parametri in ``comune.json → eccezioni_proposte``):

* ``evento_<calendario>``: la barra del salto parte nel minuto di un evento dei calendari di ``input.eventi`` (FOMC,
  CPI, occupazione, EIA) o nei minuti subito dopo;
* ``riapertura``: la barra viene dopo una chiusura dichiarata del calendario, entro pochi minuti dal primo minuto
  aperto;
* ``bordo_<posizione>``: barra fuori sessione sul minuto della chiusura o su quello prima della riapertura;
* ``scadenza_nel_continuo``: sessione fuori norma per il vuoto finale (non per quello iniziale) nel giorno di scadenza
  dichiarato in config (``ricerca.scadenze_nel_continuo``, solo BTC), ultima barra del contratto che scade poco prima
  della fine della sua negoziazione, sessione dopo sul contratto nuovo;
* ``da_spiegare``: tutto il resto, compreso un salto del close a un evento o a una riapertura il cui livello non tiene
  nelle barre dopo (potrebbe essere una stampa sbagliata).

Periodo di conferma (note del 18/10/2026, B6 e NOTA2 D3). Per le righe da un istante di config
(``eccezioni_proposte.solo_tempi_dal``; per le sessioni, quelle con etichetta dalla sessione di quell'istante) le
proposte e le voci accettate non contengono prezzi: solo tempi, classe e motivo. La classe si ricava dai soli tempi e
calendari: evento macro, interruzione dichiarata della borsa (voce di config con fonte), riapertura, roll del
contratto di ricerca, scadenza dichiarata in config, minuto di bordo del calendario. Le voci senza classe hanno la
classe ``non_classificata_conferma`` e il testo fisso ``TESTO_NON_CLASSIFICATA_CONFERMA``. Niente «contesto» né
«tenuta» (nessun close successivo letto), nessun campione da leggere. Le voci si accettano in blocco, senza lettura,
con ``accetta_conferma``, che scrive nel sigillo chi accetta e quando. Le righe prima dell'istante restano trattate
come prima, al bit.

Interpretazione di NOTA2 D3.1 da confermare a Dennis (ERRATA_CONFERMA): «finestra di un evento macro» vale sul
calendario a date EFFETTIVE (``esterni.date_effettive``, che toglie le righe ritirate da un rinvio o da un
annullamento), non sul calendario causale di D5 con le date programmate. Un evento rinviato non è uscito alla data
originaria: lì un salto non ha classe di evento (esempio: NFP del 03/10/2025, non uscito, un salto alle 12:30 è
``non_classificata_conferma``); alla data nuova sì.
"""
from __future__ import annotations

import calendar
import dataclasses
import datetime as dt
import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow as pa

from pipeline.s01_dati import s1_2_continui as S1
from pipeline.comune import taglio as T
from pipeline.comune.calendario import NS_MIN, Calendario
from pipeline.comune.config import (CARTELLA_CONFIG, RADICE_REPO, Config, ConfigError, Nodo, carica, carica_json,
                                    sha256_file)
from pipeline.comune.manifesto import scrivi_json, versione_codice
from pipeline.s02_ingressi.input import esterni

CARTELLA_PROPOSTE = RADICE_REPO / "eccezioni_proposte"      # public release: gitignored (proposals quote vendor data)
DA_SPIEGARE = "da_spiegare"
SCADENZA = "scadenza_nel_continuo"
NON_CLASSIFICATA_CONFERMA = "non_classificata_conferma"
INTERRUZIONE = "interruzione_dichiarata"
ROLL = "roll_contratto"
TESTO_NON_CLASSIFICATA_CONFERMA = (
    "Periodo di conferma: anomalia sigillata senza lettura di prezzi (nota del 18/10/2026, B6 e NOTA2 D3); "
    "dati non modificati.")
PREFISSO_CONFERMA = "Periodo di conferma, sigillata senza lettura di prezzi (nota del 18/10/2026, B6 e NOTA2 D3)"
MINIMO_SPIEGAZIONE_CONFERMA = 80
TIPI_VOCE = ("salto", "barra_fuori_sessione", "sessione")
CLASSI_SALTO_CONFERMA = frozenset({"riapertura", INTERRUZIONE, ROLL, NON_CLASSIFICATA_CONFERMA})
CLASSI_SESSIONE_CONFERMA = frozenset({SCADENZA, INTERRUZIONE, NON_CLASSIFICATA_CONFERMA})
GRUPPI_EVENTO_CONFERMA = frozenset({"macro"})    # NOTA3 F3.3: nel periodo di conferma esiste solo il calendario macro
_NOME_EVENTO = re.compile(r"evento_[a-z][a-z0-9_]*")
_CHIAVE_NOTA = re.compile(r"[a-z_]{1,30}")
# Ciò che un testo di una voce di conferma può contenere oltre al testo fisso e alle stringhe dichiarate in config:
# istanti e date, anno-mese, ora del giorno, impronte (sha256), il «v.0» del continuo e conteggi (minuti, contratto,
# soglia).
_AMMESSI_NEL_TESTO = re.compile(r"""
    \d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?(?:\ ?UTC|[+-]\d{2}:\d{2}|Z)?
  | \d{4}-\d{2}(?![\d-])
  | \d{1,2}:\d{2}
  | \d{2}/\d{2}/\d{4}
  | sha256\ [0-9a-f]{12,64}
  | continuo\ v\.0\b
  | \d+(?=\ minut[io]\b) | (?<=contratto\ )\d+ | (?<=soglia\ )\d+ | \d+(?=\ \(soglia)
""", re.VERBOSE)
CAMPI_VOCE_CONFERMA = frozenset({"tipo", "id", "ts_utc", "sessione", "posizione", "classe", "motivo", "spiegazione",
                                 "campione_da_leggere", "senza_prezzi"})


def _iso(ns: int) -> str:
    return str(pd.Timestamp(int(ns), tz="UTC"))


@dataclass(frozen=True)
class Regole:
    """Parametri delle classi e del campione, da ``comune.json → eccezioni_proposte``, più la soglia dei salti."""

    minuti_dopo_l_evento: int
    riapertura_entro_minuti: int
    barre_prima: int
    barre_dopo: int
    quota_campione: float
    minimo_campione: int
    seme: int
    k_salto: float

    @classmethod
    def da_config(cls, cfg: Config, k_salto: float) -> "Regole":
        """Legge i parametri delle classi e del campione dalla config comune; chiavi assenti = errore duro."""
        n = cfg.comune["eccezioni_proposte"]
        return cls(minuti_dopo_l_evento=int(n["minuti_dopo_l_evento"]),
                   riapertura_entro_minuti=int(n["riapertura_entro_minuti"]),
                   barre_prima=int(n["barre_di_contesto"]["prima"]), barre_dopo=int(n["barre_di_contesto"]["dopo"]),
                   quota_campione=float(n["campione"]["quota"]), minimo_campione=int(n["campione"]["minimo"]),
                   seme=int(n["campione"]["seme"]), k_salto=float(k_salto))


def _istante_ns(testo: object, percorso: str) -> int:
    """Istante ISO-8601 con fuso esplicito in nanosecondi UTC; errore duro se non è un istante o manca il fuso."""
    if not isinstance(testo, str):
        raise ConfigError(f"{percorso}: serve un istante ISO-8601 con fuso, trovato {testo!r}")
    try:
        ts = pd.Timestamp(testo)
    except (ValueError, TypeError) as e:
        raise ConfigError(f"{percorso}: istante non leggibile ({testo!r})") from e
    if pd.isna(ts) or ts.tzinfo is None:
        raise ConfigError(f"{percorso}: istante senza fuso o vuoto ({testo!r})")
    return int(ts.tz_convert("UTC").value)


def _testo_pieno(valore: object, percorso: str) -> str:
    """Un testo non vuoto; errore duro altrimenti."""
    if not isinstance(valore, str) or not valore.strip():
        raise ConfigError(f"{percorso}: serve un testo non vuoto")
    return valore


@dataclass(frozen=True)
class Interruzione:
    """Interruzione dichiarata della borsa: una voce di ``eccezioni_proposte.interruzioni_dichiarate`` con la fonte."""

    id: str
    da_ns: int
    a_ns: int
    fonte: str
    consultata: dt.date
    descrizione: str
    mercati: tuple[str, ...]


@dataclass(frozen=True)
class RegimeSenzaPrezzi:
    """Regime del periodo di conferma: dall'istante ``dal_ns`` le proposte non hanno prezzi (NOTA2 D3).

    Da ``comune.json → eccezioni_proposte``, due chiavi obbligatorie: ``solo_tempi_dal`` (istante ISO-8601 con fuso,
    oppure ``null`` = regime spento, tutte le righe come prima) e ``interruzioni_dichiarate`` (elenco, vuoto se non ce
    ne sono; con ``solo_tempi_dal`` nullo deve essere vuoto). Ogni interruzione dichiara in ``mercati`` (obbligatorio,
    elenco non vuoto di nomi di asset) i soli mercati che ha fermato: per gli altri asset non spiega niente
    (``per_asset``)."""

    dal_ns: int
    interruzioni: tuple[Interruzione, ...]

    @classmethod
    def da_nodo(cls, n: Nodo) -> "RegimeSenzaPrezzi | None":
        """Legge il regime dal nodo ``eccezioni_proposte``; None se ``solo_tempi_dal`` è null."""
        dal, elenco = n["solo_tempi_dal"], n["interruzioni_dichiarate"]
        if not isinstance(elenco, list):
            raise ConfigError(f"{n.percorso}.interruzioni_dichiarate: serve un elenco (vuoto se non ce ne sono)")
        if dal is None:
            if elenco:
                raise ConfigError(f"{n.percorso}: interruzioni dichiarate con «solo_tempi_dal» nullo: il regime è "
                                  "spento e non le userebbe")
            return None
        dal_ns = _istante_ns(dal, f"{n.percorso}.solo_tempi_dal")
        interruzioni, visti = [], set()
        for i, voce in enumerate(elenco):
            p = f"{n.percorso}.interruzioni_dichiarate[{i}]"
            if not isinstance(voce, dict):
                raise ConfigError(f"{p}: serve un oggetto con id, da, a, fonte, consultata, descrizione, mercati")
            v = Nodo(voce, p)
            id_ = _testo_pieno(v["id"], f"{p}.id")
            da_ns, a_ns = _istante_ns(v["da"], f"{p}.da"), _istante_ns(v["a"], f"{p}.a")
            fonte = _testo_pieno(v["fonte"], f"{p}.fonte")
            if not fonte.startswith(("https://", "http://")):
                raise ConfigError(f"{p}.fonte: serve l'indirizzo (URL) della fonte pubblicata")
            descrizione = _testo_pieno(v["descrizione"], f"{p}.descrizione")
            try:
                consultata = dt.date.fromisoformat(_testo_pieno(v["consultata"], f"{p}.consultata"))
            except ValueError as e:
                raise ConfigError(f"{p}.consultata: serve una data AAAA-MM-GG") from e
            mercati = v["mercati"]
            if (not isinstance(mercati, list) or not mercati
                    or not all(isinstance(m, str) and m.strip() == m and m for m in mercati)
                    or len(set(mercati)) != len(mercati)):
                raise ConfigError(f"{p}.mercati: serve un elenco non vuoto di nomi di asset, senza ripetizioni")
            if id_ in visti:
                raise ConfigError(f"{p}: id «{id_}» ripetuto")
            if not da_ns < a_ns:
                raise ConfigError(f"{p}: l'interruzione deve cominciare prima di finire")
            if da_ns < dal_ns:
                raise ConfigError(f"{p}: comincia prima di «solo_tempi_dal»: le righe prima si trattano come prima, "
                                  "senza interruzioni dichiarate")
            visti.add(id_)
            interruzioni.append(Interruzione(id=id_, da_ns=da_ns, a_ns=a_ns, fonte=fonte, consultata=consultata,
                                             descrizione=descrizione, mercati=tuple(mercati)))
        return cls(dal_ns=dal_ns, interruzioni=tuple(interruzioni))

    @classmethod
    def da_config(cls, cfg: Config) -> "RegimeSenzaPrezzi | None":
        """Legge il regime dalla config comune; chiavi assenti = errore duro."""
        return cls.da_nodo(cfg.comune["eccezioni_proposte"])

    def sha256_interruzioni(self) -> str:
        """Impronta dell'elenco delle interruzioni dichiarate (id, intervallo, fonte, data, descrizione): le proposte la
        portano, e ``accetta_conferma`` la rifà dalla config. Se una voce cambia dopo le proposte, le classi
        ``interruzione_dichiarata`` non valgono più."""
        voci = [{"id": i.id, "da_ns": i.da_ns, "a_ns": i.a_ns, "fonte": i.fonte, "consultata": str(i.consultata),
                 "descrizione": i.descrizione, "mercati": list(i.mercati)} for i in self.interruzioni]
        return hashlib.sha256(json.dumps(voci, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()

    def per_asset(self, asset: str) -> "RegimeSenzaPrezzi":
        """Lo stesso regime con le sole interruzioni che dichiarano ``asset`` fra i loro ``mercati``: un guasto dei
        soli metalli non spiega i salti e i vuoti degli altri mercati, che hanno lavorato normalmente."""
        return dataclasses.replace(self, interruzioni=tuple(i for i in self.interruzioni if asset in i.mercati))

    def sessione_dal(self, cal: Calendario) -> dt.date:
        """Prima etichetta di sessione del periodo di conferma: quella dell'istante di config sul calendario (una
        sessione che lo contiene ha già righe del periodo, e vale tutta come tale)."""
        return pd.Timestamp(cal.etichette(np.array([self.dal_ns], dtype=np.int64))[0]).date()


def verifica_mercati_noti(regime: RegimeSenzaPrezzi | None, cartella_config: Path) -> None:
    """Ogni nome nei ``mercati`` di un'interruzione dichiarata è un asset con la sua config in
    ``cartella_config/asset/<nome>.json``, o errore duro. Un nome sbagliato (per esempio «MGC» per GC) non corrisponde
    a nessun asset: ``per_asset`` scarterebbe la voce e l'interruzione sparirebbe in silenzio (revisione R1, 20/10).
    Regime spento: niente da controllare."""
    if regime is None:
        return
    noti = {p.stem for p in (cartella_config / "asset").glob("*.json")}
    if not noti:
        raise ConfigError(f"{cartella_config / 'asset'}: nessuna config di asset, i «mercati» delle interruzioni "
                          "dichiarate non si possono controllare")
    for it in regime.interruzioni:
        ignoti = sorted(set(it.mercati) - noti)
        if ignoti:
            raise ConfigError(f"interruzione dichiarata «{it.id}»: mercati senza config di asset {ignoti} (asset "
                              f"con config: {sorted(noti)}); un nome sbagliato farebbe sparire l'interruzione")


def verifica_oscuramento_coerente(regime: RegimeSenzaPrezzi | None, comune: Nodo) -> None:
    """Regime delle eccezioni e oscuramento dei prezzi degli step 1 e 3 sono lo stesso istante, o errore duro.

    L'oscuramento è ``comune.json → conferma.oscura_prezzi_dal`` (manifest e messaggi degli step 1 e 3). Con il regime
    acceso i due istanti coincidono; con il regime spento l'oscuramento vale il taglio (nessuna riga da lì in poi,
    niente da oscurare). Due istanti diversi lascerebbero le proposte con prezzi dove il manifest li nasconde, o
    viceversa: mostrare prezzi del periodo chiuso è un'apertura (nota del 18/10/2026, B2)."""
    nodo = comune["conferma"]
    if not isinstance(nodo, Nodo):
        raise ConfigError(f"{comune.percorso}: «conferma» deve essere un oggetto, non {nodo!r}")
    oscura = _istante_ns(nodo["oscura_prezzi_dal"], f"{nodo.percorso}.oscura_prezzi_dal")
    atteso = T.taglio_ns(comune["taglio_utc"]) if regime is None else regime.dal_ns
    if oscura != atteso:
        raise ConfigError(f"{comune.percorso}: «conferma.oscura_prezzi_dal» ({_iso(oscura)}) e il regime delle "
                          f"eccezioni ({'spento: vale il taglio' if regime is None else '«solo_tempi_dal»'} "
                          f"{_iso(atteso)}) devono essere lo stesso istante")


@dataclass(frozen=True)
class CalendarioEventi:
    """Un file di eventi letto col lettore dello step 2 (sha256 dal manifesto di quadro_ricerca)."""

    nome: str
    file: str
    sha256: str
    tempi: np.ndarray


def leggi_eventi(cfg: Config) -> list[CalendarioEventi]:
    """Tutti i calendari di ``comune.json → input.eventi``, un file per volta, a date effettive.

    Le righe ritirate da un rinvio o da un annullamento (``valido_fino``, nota del 18/10/2026, D5) non sono uscite e
    non danno una finestra di evento: ``esterni.date_effettive`` le toglie, e lascia com'è un array semplice (i file
    di prima non hanno quei campi).

    Interpretazione di NOTA2 D3.1, da confermare a Dennis: la finestra di un evento macro è quella delle date effettive,
    non quella del calendario causale con le date programmate (un evento rinviato non è uscito alla data originaria)."""
    fonte = cfg.comune["input"]["fonti"]["cot_calendari"]
    taglio = T.taglio_ns(cfg.comune["taglio_utc"])
    out = []
    for nome in cfg.comune["input"]["eventi"].chiavi():
        if nome == "tappo_min":
            continue
        for v in cfg.comune["input"]["eventi"][nome]:
            tempi, programmati, letti = esterni.leggi_eventi(fonte, [v], taglio)
            tempi, _programmati = esterni.date_effettive(tempi, programmati)
            out.append(CalendarioEventi(nome=nome, file=v["file"], sha256=letti[0].sha256, tempi=tempi))
    return out


def verifica_gruppi_evento_conferma(eventi: list[CalendarioEventi], regime: RegimeSenzaPrezzi | None) -> None:
    """Errore duro se un calendario che non sia macro ha eventi dall'istante del regime (NOTA3 F3.3).

    Nel periodo di conferma esiste solo il calendario macro: un file EIA che arrivasse fin lì darebbe a un salto la classe
    ``evento_eia``, che nessuna nota ha deciso. Con il regime spento, e per le righe di prima, non cambia niente. Il
    messaggio ha solo il nome del calendario (dalla config), un conteggio e l'istante di config."""
    if regime is None:
        return
    for ev in eventi:
        n = int(np.count_nonzero(ev.tempi >= regime.dal_ns)) if ev.nome not in GRUPPI_EVENTO_CONFERMA else 0
        if n:
            raise ConfigError(f"calendario di eventi «{ev.nome}»: {n} eventi dal {_iso(regime.dal_ns)}; nel periodo di "
                              f"conferma esiste solo il calendario {sorted(GRUPPI_EVENTO_CONFERMA)}, nessun altro "
                              "calendario esteso (NOTA3 F3.3): lì un salto non avrebbe una classe decisa")


def inizi_dopo_chiusura(E: np.ndarray) -> np.ndarray:
    """Primo minuto aperto dopo ogni chiusura della griglia (e il primo della finestra)."""
    return E[np.r_[0, np.flatnonzero(np.diff(E) > NS_MIN) + 1]] if E.size else E


def contesto(ts: np.ndarray, close: np.ndarray, vero: np.ndarray, t: int, prima: int, dopo: int) -> dict:
    """Close delle barre vere prima e dopo la barra ``t`` (righe del minuto unico, i minuti riempiti esclusi)."""
    iv = np.flatnonzero(vero)
    q = int(np.searchsorted(ts[iv], t))
    if q >= iv.size or ts[iv[q]] != t:
        raise ConfigError(f"barra {_iso(t)} assente dal minuto unico")
    p, d = iv[max(0, q - prima):q], iv[q + 1:q + 1 + dopo]
    return {"close_prima": [float(x) for x in close[p]], "close_dopo": [float(x) for x in close[d]],
            "ts_dopo": [_iso(x) for x in ts[d]]}


def tenuta(s: dict, ctx: dict, k_salto: float) -> str:
    """«non_serve» se il close non è saltato oltre la soglia (salto di sola ampiezza); altrimenti «tiene» se la mediana
    dei close dopo è più vicina al close della barra che a quello prima, «non_tiene» se no, «non_verificabile» se
    mancano le barre dopo o il close prima."""
    if s["rendimento_su_scala"] <= k_salto:
        return "non_serve"
    if not ctx["close_dopo"] or s["close_precedente"] is None:
        return "non_verificabile"
    m = float(np.median(np.log(ctx["close_dopo"])))
    return "tiene" if abs(m - np.log(s["close"])) <= abs(m - np.log(s["close_precedente"])) else "non_tiene"


def _evento_della_barra(t: int, eventi: list[CalendarioEventi], r: Regole) -> tuple[str, str] | None:
    """(classe, perché) se la barra ``t`` parte nel minuto di un evento dei calendari o nei minuti subito dopo."""
    for ev in eventi:
        j = int(np.searchsorted(ev.tempi, t, side="right")) - 1
        if j >= 0 and t - int(ev.tempi[j]) <= r.minuti_dopo_l_evento * NS_MIN:
            return (f"evento_{ev.nome}", f"evento_{ev.nome}: {pd.Timestamp(int(ev.tempi[j]), tz='UTC'):%Y-%m-%d %H:%M} "
                                         f"UTC, {ev.file} (sha256 {ev.sha256[:12]}…)")
    return None


def _riapertura_della_barra(t: int, inizi: np.ndarray, r: Regole) -> str | None:
    """Il perché, se la barra ``t`` viene entro pochi minuti dal primo minuto aperto dopo una chiusura dichiarata."""
    k = int(np.searchsorted(inizi, t, side="right")) - 1
    if k >= 0 and t - int(inizi[k]) <= r.riapertura_entro_minuti * NS_MIN:
        return (f"riapertura: primo minuto aperto {pd.Timestamp(int(inizi[k]), tz='UTC'):%Y-%m-%d %H:%M} "
                "UTC dopo una chiusura dichiarata del calendario")
    return None


def classe_salto(s: dict, t: int, eventi: list[CalendarioEventi], inizi: np.ndarray, livello: str,
                 r: Regole) -> tuple[str, str]:
    """(classe, perché) di un salto oltre soglia non sigillato."""
    if livello in ("non_tiene", "non_verificabile"):
        return DA_SPIEGARE, f"il close salta e il livello {livello.replace('_', ' ')} nelle {r.barre_dopo} barre dopo"
    evento = _evento_della_barra(t, eventi, r)
    if evento is not None:
        return evento
    if s["dopo_una_chiusura"]:
        riapertura = _riapertura_della_barra(t, inizi, r)
        if riapertura is not None:
            return "riapertura", riapertura
        return DA_SPIEGARE, "dopo una chiusura ma lontano dalla riapertura"
    return DA_SPIEGARE, ""


def ultima_sessione_entro_l_ultimo_venerdi(cal: Calendario, anno: int, mese: int) -> dt.date:
    """Ultima sessione aperta del calendario non dopo l'ultimo venerdì del mese (il giovedì, se il venerdì è chiuso)."""
    ultimo = dt.date(anno, mese, calendar.monthrange(anno, mese)[1])
    g = ultimo - dt.timedelta(days=(ultimo.weekday() - 4) % 7)
    cal.verifica_copertura(g - dt.timedelta(days=7), g)
    while not cal.intervalli_locali(g):
        g -= dt.timedelta(days=1)
        if g.month != mese:
            raise ConfigError(f"nessuna sessione aperta nell'ultima settimana di {anno}-{mese:02d}")
    return g


def classe_sessione(x: dict, regola: Nodo | None, cal: Calendario, sess: np.ndarray, ts: np.ndarray,
                    inst: np.ndarray, vuoto_estremo_min: int) -> tuple[str, str]:
    """(classe, spiegazione) di una sessione fuori norma non sigillata; ``sess``, ``ts``, ``inst``: righe del minuto.

    La scadenza spiega solo il vuoto FINALE: nel giorno di scadenza la sessione va in classe solo se è fuori norma per
    il vuoto finale (oltre ``vuoto_estremo_min``, la soglia dello step 1) e non per quello iniziale (voce 12 di
    ERRATA)."""
    if regola is None or x.get("vuota") or x["vuoto_finale_min"] <= 0:
        return DA_SPIEGARE, ""
    if regola["regola"] != "ultima_sessione_entro_l_ultimo_venerdi_del_mese":
        raise ConfigError(f"regola di scadenza sconosciuta: {regola['regola']}")
    g = dt.date.fromisoformat(x["sessione"])
    try:
        scad = ultima_sessione_entro_l_ultimo_venerdi(cal, g.year, g.month)
    except ConfigError as e:
        return DA_SPIEGARE, f"giorno di scadenza non calcolabile: {e}"
    if scad != g:
        return DA_SPIEGARE, f"non è il giorno di scadenza dichiarato ({scad})"
    if x["vuoto_finale_min"] <= vuoto_estremo_min or x["vuoto_iniziale_min"] > vuoto_estremo_min:
        return DA_SPIEGARE, (f"giorno di scadenza, ma vuoto iniziale {x['vuoto_iniziale_min']} minuti e finale "
                             f"{x['vuoto_finale_min']} (soglia {vuoto_estremo_min}): la scadenza spiega solo un vuoto "
                             "finale oltre la soglia, con quello iniziale sotto")
    dentro = np.flatnonzero(sess == np.datetime64(g, "D"))
    dopo = np.flatnonzero(sess > np.datetime64(g, "D"))
    if not dentro.size or not dopo.size:
        return DA_SPIEGARE, "manca la sessione dopo nella finestra"
    vecchio, nuovo = int(inst[dentro[-1]]), int(inst[dopo[0]])
    if vecchio == nuovo or np.any(inst[dopo] == vecchio):
        return DA_SPIEGARE, "il contratto non cambia dopo la sessione"
    f = regola["fine_negoziazione"]
    ora = dt.time.fromisoformat(f["ora"])
    fine = int(pd.Timestamp(dt.datetime.combine(g, ora, tzinfo=ZoneInfo(f["fuso"]))).tz_convert("UTC").value)
    ultima = int(ts[dentro[-1]])
    entro = int(regola["ultima_barra_entro_minuti"])
    if not fine - entro * NS_MIN <= ultima < fine:
        return DA_SPIEGARE, (f"ultima barra {_iso(ultima)} non nei {entro} minuti prima della fine della "
                             f"negoziazione ({_iso(fine)})")
    return SCADENZA, (
        f"Sessione {g}: giorno di scadenza del contratto {vecchio} per la regola dichiarata in config "
        f"(ricerca.scadenze_nel_continuo: ultima sessione entro l'ultimo venerdì del mese; fonte: {regola['fonte']}). "
        f"Il contratto smette di negoziare alle {f['ora']} {f['fuso']} ({_iso(fine)}); ultima barra "
        f"{_iso(ultima)}, poi nessuna barra fino alla chiusura (vuoto finale {x['vuoto_finale_min']} minuti); la "
        f"sessione seguente parte col contratto {nuovo}. Il continuo v.0 resta sul contratto in scadenza: i minuti "
        f"restano mancanti, buco lungo dichiarato ({regola['decisione']}).")


def _perche_interruzione(it: Interruzione) -> str:
    """Il perché di una classe ``interruzione_dichiarata``: id, intervallo e fonte della voce di config."""
    return (f"{INTERRUZIONE}: {it.id}, dal {pd.Timestamp(it.da_ns, tz='UTC'):%Y-%m-%d %H:%M} al "
            f"{pd.Timestamp(it.a_ns, tz='UTC'):%Y-%m-%d %H:%M} UTC (fonte {it.fonte}, consultata il {it.consultata})")


def classe_salto_conferma(t: int, dopo_una_chiusura: bool, eventi: list[CalendarioEventi], inizi: np.ndarray,
                          rolls: np.ndarray, regime: RegimeSenzaPrezzi, r: Regole) -> tuple[str, str]:
    """(classe, perché) di un salto oltre soglia del periodo di conferma, dai soli tempi e calendari (NOTA2 D3).

    Nessun prezzo in ingresso: ``t`` è l'istante della barra; ``dopo_una_chiusura`` dice solo che il buco prima della
    barra tocca una chiusura dichiarata; ``rolls`` sono gli istanti (ordinati) delle prime barre di un contratto di
    ricerca nuovo. Ordine: evento dei calendari, interruzione dichiarata (dall'inizio a ``riapertura_entro_minuti``
    dopo la fine), riapertura, roll; altrimenti ``non_classificata_conferma``. Il livello dopo il salto non conta."""
    evento = _evento_della_barra(t, eventi, r)
    if evento is not None:
        return evento
    for it in regime.interruzioni:
        if it.da_ns <= t <= it.a_ns + r.riapertura_entro_minuti * NS_MIN:
            return INTERRUZIONE, _perche_interruzione(it)
    if dopo_una_chiusura:
        riapertura = _riapertura_della_barra(t, inizi, r)
        if riapertura is not None:
            return "riapertura", riapertura
    k = int(np.searchsorted(rolls, t))
    if k < rolls.size and int(rolls[k]) == t:
        return ROLL, f"{ROLL}: prima barra di un contratto di ricerca nuovo ({_iso(t)})"
    if dopo_una_chiusura:
        return NON_CLASSIFICATA_CONFERMA, "dopo una chiusura ma lontano dalla riapertura"
    return NON_CLASSIFICATA_CONFERMA, "nessun evento, interruzione dichiarata, riapertura o roll nei tempi della barra"


def _vuoti_estremi(x: dict, cal: Calendario, sess: np.ndarray, ts: np.ndarray, soglia_min: int
                   ) -> list[tuple[int, int]]:
    """Intervalli [da, a) in ns UTC dei vuoti che rendono fuori norma la sessione ``x``: l'iniziale e/o il finale
    oltre la soglia dello step 1, o la sessione intera se vuota. Solo tempi: griglia del calendario e barre."""
    g = dt.date.fromisoformat(x["sessione"])
    E, _lab, _att = cal.griglia(g, g)
    if not E.size:
        raise ConfigError(f"sessione {g}: il calendario non ha minuti aperti")
    inizio, fine = int(E[0]), int(E[-1]) + NS_MIN
    if x.get("vuota"):
        return [(inizio, fine)]
    barre = ts[sess == np.datetime64(g, "D")]
    if not barre.size:
        raise ConfigError(f"sessione {g}: fuori norma ma senza barre nel minuto unico")
    vuoti = []
    if x["vuoto_iniziale_min"] > soglia_min:
        vuoti.append((inizio, int(barre.min())))
    if x["vuoto_finale_min"] > soglia_min:
        vuoti.append((int(barre.max()) + NS_MIN, fine))
    return vuoti


def classe_sessione_conferma(x: dict, regola: Nodo | None, cal: Calendario, sess: np.ndarray, ts: np.ndarray,
                             inst: np.ndarray, vuoto_estremo_min: int, regime: RegimeSenzaPrezzi, r: Regole
                             ) -> tuple[str, str]:
    """(classe, testo) di una sessione fuori norma del periodo di conferma, dai soli tempi e calendari.

    Prima la scadenza dichiarata in config (``classe_sessione``, che non legge prezzi); poi l'interruzione dichiarata:
    ogni vuoto che rende la sessione fuori norma deve cadere dentro una voce di ``interruzioni_dichiarate``, con
    ``riapertura_entro_minuti`` di tolleranza agli estremi. Altrimenti ``non_classificata_conferma``."""
    classe, testo = classe_sessione(x, regola, cal, sess, ts, inst, vuoto_estremo_min)
    if classe != DA_SPIEGARE:
        return classe, testo
    tol = r.riapertura_entro_minuti * NS_MIN
    spiegati: list[Interruzione] = []
    for a, b in _vuoti_estremi(x, cal, sess, ts, vuoto_estremo_min):
        it = next((i for i in regime.interruzioni if i.da_ns - tol <= a and b <= i.a_ns + tol), None)
        if it is None:
            spiegati = []
            break
        spiegati.append(it)
    if spiegati:
        return INTERRUZIONE, "; ".join(dict.fromkeys(_perche_interruzione(i) for i in spiegati))
    return NON_CLASSIFICATA_CONFERMA, testo


def voce_salto_conferma(ts_utc: str, classe: str, perche: str) -> dict:
    """Voce delle proposte per un salto del periodo di conferma: solo istante, classe e motivo, nessun prezzo."""
    if classe == NON_CLASSIFICATA_CONFERMA:
        spiegazione = TESTO_NON_CLASSIFICATA_CONFERMA
    else:
        spiegazione = (f"{PREFISSO_CONFERMA}: salto oltre soglia. Classe {perche}. La classe viene dai soli tempi e "
                       "calendari: nessun prezzo letto e nessun giudizio sul movimento; dati non modificati.")
    return {"tipo": "salto", "id": ts_utc, "ts_utc": ts_utc, "classe": classe, "motivo": perche,
            "spiegazione": spiegazione, "campione_da_leggere": False, "senza_prezzi": True}


def voce_barra_conferma(ts_utc: str, posizione: str) -> dict:
    """Voce delle proposte per una barra di bordo del periodo di conferma: istante e posizione, nessun prezzo."""
    classe = f"bordo_{posizione}"
    return {"tipo": "barra_fuori_sessione", "id": ts_utc, "ts_utc": ts_utc, "classe": classe,
            "motivo": "minuto di bordo del calendario", "posizione": posizione,
            "spiegazione": (f"{PREFISSO_CONFERMA}: Classe {classe}: barra fuori sessione sul minuto di bordo del "
                            "calendario. Stampa al bordo, non un minuto di negoziazione: come ogni barra di bordo "
                            "sigillata si esclude dalle righe e si elenca nel manifesto; nessun prezzo letto."),
            "campione_da_leggere": False, "senza_prezzi": True}


def voce_sessione_conferma(x: dict, classe: str, testo: str) -> dict:
    """Voce delle proposte per una sessione fuori norma del periodo di conferma: solo data, classe e motivo (i vuoti
    sono conteggi di minuti). ``testo`` è quello di ``classe_sessione_conferma``."""
    vuoti = ("sessione vuota (nessuna barra)" if x.get("vuota")
             else f"vuoto iniziale {x['vuoto_iniziale_min']} minuti, vuoto finale {x['vuoto_finale_min']} minuti")
    if classe == NON_CLASSIFICATA_CONFERMA:
        spiegazione, motivo = TESTO_NON_CLASSIFICATA_CONFERMA, (f"{vuoti}; {testo}" if testo else vuoti)
    elif classe == INTERRUZIONE:
        spiegazione = (f"{PREFISSO_CONFERMA}: sessione {x['sessione']} fuori norma ({vuoti}). Classe {INTERRUZIONE}: "
                       f"ogni vuoto cade dentro un'interruzione dichiarata della borsa ({testo}). I minuti restano "
                       "mancanti, buco lungo dichiarato; dati non modificati.")
        motivo = f"{vuoti}; {testo}"
    else:
        spiegazione, motivo = f"{PREFISSO_CONFERMA}: {testo}", f"{vuoti}; {classe}: regola dichiarata in config"
    return {"tipo": "sessione", "id": x["sessione"], "sessione": x["sessione"], "classe": classe, "motivo": motivo,
            "spiegazione": spiegazione, "campione_da_leggere": False, "senza_prezzi": True}


def _campione(voci: list[dict], r: Regole) -> None:
    """Segna, per ogni classe di calendario, il campione da leggere: max(minimo, quota) voci, estratte col seme."""
    rng = np.random.default_rng(r.seme)
    for c in sorted({v["classe"] for v in voci if v["classe"] != DA_SPIEGARE}):
        idx = [i for i, v in enumerate(voci) if v["classe"] == c]
        k = min(len(idx), max(r.minimo_campione, int(np.ceil(r.quota_campione * len(idx)))))
        for i in rng.choice(np.array(idx), k, replace=False):
            voci[int(i)]["campione_da_leggere"] = True


def nella_finestra(v: dict, cal: Calendario, d0: dt.date) -> bool:
    """La voce appartiene a una sessione da d0 in poi (etichetta del calendario per salti e barre)."""
    if v["tipo"] == "sessione":
        return dt.date.fromisoformat(v["sessione"]) >= d0
    lab = cal.etichette(np.array([pd.Timestamp(v["ts_utc"]).value], dtype=np.int64))[0]
    return bool(lab >= np.datetime64(d0, "D"))


def voci_della_finestra(ris: S1.Risultato, cal: Calendario, r: Regole, eventi: list[CalendarioEventi],
                        inizi: np.ndarray, regola_scadenza: Nodo | None, vuoto_estremo_min: int, d0: dt.date,
                        regime: RegimeSenzaPrezzi | None) -> list[dict]:
    """Le voci delle proposte per le sessioni da ``d0`` in poi, col campione da leggere già segnato.

    Con ``regime`` nullo ogni voce è del tipo di sempre (prova, contesto, tenuta del livello). Con il regime, le voci
    delle righe dall'istante di config (e delle sessioni dalla sua etichetta) sono quelle senza prezzi
    (``voce_*_conferma``): classe dai soli tempi, nessun contesto né tenuta, mai nel campione. Il campione delle voci
    di sempre si estrae sulle sole voci di sempre, perciò non dipende da quante voci di conferma ci sono. Il contesto
    delle voci di sempre si legge dalle sole righe prima dell'istante, come se il periodo di conferma non esistesse:
    un salto negli ultimi minuti prima dell'istante non porta nelle sue «barre dopo» i close del periodo chiuso."""
    m = ris.minuto
    ts = m.column("ts").cast(pa.int64()).to_numpy()
    close = m.column("close").to_numpy()
    vero = ~m.column("riempito").to_numpy()
    sess = m.column("sessione").cast(pa.int32()).to_numpy().astype("datetime64[D]")
    inst = m.column("instrument_id").to_numpy()
    rolls = ts[m.column("roll").to_numpy()] if regime is not None else None
    sessione_dal = regime.sessione_dal(cal) if regime is not None else None
    n_prima = ts.size if regime is None else int(np.searchsorted(ts, regime.dal_ns, side="left"))
    if regime is not None:
        # Difesa: oggi lo step 1 si ferma già (ControlloFallito) per ogni barra «altrove», anche con raccogli; se un
        # cambio futuro del controllo la lasciasse passare, queste proposte non la sigillano come minuto di bordo.
        dentro_chiusura = [b["ts_utc"] for b in ris.misure["barre_fuori_sessione_escluse"]
                           if not b["sigillata"] and int(pd.Timestamp(b["ts_utc"]).value) >= regime.dal_ns
                           and b["posizione"] not in S1.POSIZIONI_DI_BORDO]
        if dentro_chiusura:
            raise ConfigError(f"{len(dentro_chiusura)} barre fuori sessione dal {_iso(regime.dal_ns)} dentro una chiusura "
                              f"del calendario, non su un minuto di bordo (le prime: {dentro_chiusura[:5]}): un errore "
                              "del calendario, non un'eccezione che si possa sigillare")
    voci = []
    for s in ris.misure["salti"]["oltre_soglia"]:
        if s["spiegato"]:
            continue
        t = int(pd.Timestamp(s["ts_utc"]).value)
        if regime is not None and t >= regime.dal_ns:
            classe, perche = classe_salto_conferma(t, bool(s["dopo_una_chiusura"]), eventi, inizi, rolls, regime, r)
            voci.append(voce_salto_conferma(s["ts_utc"], classe, perche))
            continue
        ctx = contesto(ts[:n_prima], close[:n_prima], vero[:n_prima], t, r.barre_prima, r.barre_dopo)
        livello = tenuta(s, ctx, r.k_salto)
        classe, perche = classe_salto(s, t, eventi, inizi, livello, r)
        spieg = "" if classe == DA_SPIEGARE else (
            f"Classe {perche}. Barra: open {s['open']}, high {s['high']}, low {s['low']}, close {s['close']}, volume "
            f"{s['volume']}; close prima {s['close_precedente']}; rendimento sul close prima {s['rendimento_su_scala']} "
            f"volte la scala e ampiezza {s['range_su_scala']} volte (scala {s['scala_bp']} bp, media dei true range "
            f"delle barre vere prima); livello nelle {r.barre_dopo} barre dopo: {livello.replace('_', ' ')} (close "
            f"{min(ctx['close_dopo'], default=None)}-{max(ctx['close_dopo'], default=None)}). Movimento vero alla "
            "classe di calendario indicata: resta com'è.")
        voci.append({"tipo": "salto", "id": s["ts_utc"], "ts_utc": s["ts_utc"], "classe": classe, "motivo": perche,
                     "livello": livello, "prova": s, "contesto": ctx, "spiegazione": spieg})
    for b in ris.misure["barre_fuori_sessione_escluse"]:
        if b["sigillata"]:
            continue
        if regime is not None and int(pd.Timestamp(b["ts_utc"]).value) >= regime.dal_ns:
            voci.append(voce_barra_conferma(b["ts_utc"], b["posizione"]))
            continue
        voci.append({"tipo": "barra_fuori_sessione", "id": b["ts_utc"], "ts_utc": b["ts_utc"],
                     "classe": f"bordo_{b['posizione']}", "motivo": "minuto di bordo del calendario",
                     "posizione": b["posizione"], "prova": b,
                     "spiegazione": (f"Classe bordo_{b['posizione']}: barra fuori sessione sul minuto di bordo del "
                                     f"calendario; volume {b['volume']}, open {b['open']}, close {b['close']}. Stampa "
                                     "al bordo, non un minuto di negoziazione: si esclude dalle righe e si elenca nel "
                                     "manifesto.")})
    for x in ris.misure["sessioni"]["fuori_norma"]:
        if x["spiegata"]:
            continue
        if regime is not None and dt.date.fromisoformat(x["sessione"]) >= sessione_dal:
            classe, testo = classe_sessione_conferma(x, regola_scadenza, cal, sess, ts, inst, vuoto_estremo_min,
                                                     regime, r)
            voci.append(voce_sessione_conferma(x, classe, testo))
            continue
        classe, testo = classe_sessione(x, regola_scadenza, cal, sess, ts, inst, vuoto_estremo_min)
        voci.append({"tipo": "sessione", "id": x["sessione"], "sessione": x["sessione"], "classe": classe,
                     "motivo": "" if classe != DA_SPIEGARE else testo, "prova": x,
                     "spiegazione": testo if classe != DA_SPIEGARE else ""})
    voci = [v for v in voci if nella_finestra(v, cal, d0)]
    di_sempre = [v for v in voci if not v.get("senza_prezzi")]
    for v in di_sempre:
        v["campione_da_leggere"] = False
    _campione(di_sempre, r)
    return voci


def proponi(asset: str, d0: dt.date, d1: dt.date, ignora_sigillate: bool = False, riscaldamento_giorni: int = 0) -> Path:
    """Scrive le proposte di eccezione della finestra e restituisce il file.

    ``ignora_sigillate`` (solo per verificare lo strumento) tratta come assenti le eccezioni già sigillate, per
    confrontarne la classificazione con quelle scritte a mano: il file così prodotto non si può accettare.
    ``riscaldamento_giorni``: lo step 1 si calcola da quei giorni prima di d0 (mai prima dell'inizio del calendario),
    così le prime barre della finestra hanno la scala dei salti come nella corsa intera; si tengono solo le voci delle
    sessioni da d0 in poi (le altre appartengono alla finestra prima).

    Con ``eccezioni_proposte.solo_tempi_dal`` valorizzato (periodo di conferma, NOTA2 D3) le voci delle righe dall'istante
    di quella chiave in poi non contengono prezzi e il file porta il blocco ``senza_prezzi``; con il valore nullo il
    file è quello di sempre. Le chiavi nuove ``solo_tempi_dal`` e ``interruzioni_dichiarate`` sono obbligatorie, e
    ``conferma.oscura_prezzi_dal`` (step 1 e 3) deve valere lo stesso istante (``verifica_oscuramento_coerente``): se
    manca o diverge, errore prima di leggere dati."""
    cfg0 = carica(asset)
    regime = RegimeSenzaPrezzi.da_config(cfg0)
    verifica_oscuramento_coerente(regime, cfg0.comune)
    verifica_mercati_noti(regime, CARTELLA_CONFIG)
    cal0 = Calendario.da_config(cfg0.calendario, cfg0.attivo["calendario"]["gruppo"])
    da = max(d0 - dt.timedelta(days=int(riscaldamento_giorni)), min(a for a, _b in cal0.copertura))
    ing = S1.prepara(asset, da, d1)
    if ignora_sigillate:
        ing = dataclasses.replace(ing, eccezioni=S1.Eccezioni(frozenset(), frozenset(), {}))
    ris = S1.calcola_da(ing, raccogli=True)
    r = Regole.da_config(ing.cfg, ing.par.salto_k_atr)
    eventi = leggi_eventi(ing.cfg)
    verifica_gruppi_evento_conferma(eventi, regime)
    E, _lab, _att = ing.cal.griglia(da, d1)
    inizi = inizi_dopo_chiusura(E)
    voci = voci_della_finestra(ris, ing.cal, r, eventi, inizi, ing.cfg.attivo["ricerca"]["scadenze_nel_continuo"],
                               ing.par.vuoto_estremo_min, d0, None if regime is None else regime.per_asset(asset))
    out = {"asset": asset, "finestra": [str(d0), str(d1)], "calcolo_da": str(da),
           "creato_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
           "codice": versione_codice(), "ignora_sigillate": ignora_sigillate,
           "config_sha256": {k: sha256_file(p) for k, p in ing.cfg.file_letti.items()},
           "regole": dataclasses.asdict(r),
           "conteggi": {c: sum(v["classe"] == c for v in voci) for c in sorted({v["classe"] for v in voci})},
           "campione": [v["id"] for v in voci if v["campione_da_leggere"]],
           "regola": "le classi di calendario si sigillano con accetta-eccezioni dopo aver letto il campione; le voci "
                     "da_spiegare si sigillano solo a mano, una per una (decisione di Dennis del 12/10/2026)",
           "voci": voci}
    if regime is not None:
        out["senza_prezzi"] = {
            "dal_utc": _iso(regime.dal_ns), "sessione_dal": str(regime.sessione_dal(ing.cal)),
            "interruzioni_dichiarate": [i.id for i in regime.interruzioni],
            "interruzioni_sha256": regime.sha256_interruzioni(),
            "classe_non_classificata": NON_CLASSIFICATA_CONFERMA,
            "regola": "le voci con senza_prezzi vero (righe dal «dal_utc», sessioni dalla «sessione_dal») hanno "
                      "solo tempi, classe e motivo: nessun prezzo, nessun campione da leggere; si accettano in "
                      "blocco con accetta_conferma, senza lettura (nota del 18/10/2026, B6 e NOTA2 D3)"}
    f = CARTELLA_PROPOSTE / f"{asset}_{S1.nome_finestra(d0, d1)}{'_verifica' if ignora_sigillate else ''}.json"
    scrivi_json(out, f)
    return f


def _chiave(v: dict) -> object:
    """Chiave di confronto di una voce, indipendente dal formato del testo dell'istante."""
    return int(pd.Timestamp(v["ts_utc"]).value) if "ts_utc" in v else str(v["sessione"])


def _sigillate(ecc: dict) -> set:
    return {_chiave(v) for k in ("salti_spiegati", "barre_fuori_sessione_spiegate", "sessioni_spiegate")
            for v in ecc[k]}


def _aggiungi(ecc: dict, v: dict, voce: dict, aggiunte: dict) -> None:
    """Una voce nell'elenco giusto; gli istanti nel formato ISO delle voci già sigillate."""
    if v["tipo"] == "salto":
        ecc["salti_spiegati"].append({"ts_utc": pd.Timestamp(v["ts_utc"]).isoformat(), **voce})
        aggiunte["salti"] += 1
    elif v["tipo"] == "barra_fuori_sessione":
        ecc["barre_fuori_sessione_spiegate"].append({"ts_utc": pd.Timestamp(v["ts_utc"]).isoformat(),
                                                    "posizione": v["posizione"], **voce})
        aggiunte["barre"] += 1
    else:
        ecc["sessioni_spiegate"].append({"sessione": v["sessione"], **voce})
        aggiunte["sessioni"] += 1


def _scrivi(p: Path, ecc: dict) -> None:
    """Scrittura atomica dell'elenco sigillato (tmp → fsync → rename)."""
    tmp = p.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(ecc, indent=1, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(p)


def _istante_del_file(valore: object, nome: str) -> int:
    """Istante ISO-8601 con fuso, letto da un file di proposte, in nanosecondi UTC. Errore duro; il messaggio non ripete
    il valore del file (un file alterato potrebbe averci messo un prezzo) e la causa originale non si concatena."""
    if not isinstance(valore, str):
        raise ConfigError(f"{nome}: non è un istante")
    try:
        ts = pd.Timestamp(valore)
    except (ValueError, TypeError):
        raise ConfigError(f"{nome}: non è un istante") from None
    if pd.isna(ts) or ts.tzinfo is None:
        raise ConfigError(f"{nome}: istante senza fuso")
    return int(ts.tz_convert("UTC").value)


def _asset_e_calendario(asset: str, cartella_config: Path) -> tuple[Nodo, Calendario, dict[str, Path]]:
    """Config dell'asset e suo calendario letti da ``cartella_config`` (come ``carica``, senza i sigilli), più i percorsi
    dei due file. Il periodo di conferma lo decide la config, mai un file di proposte."""
    p_asset = cartella_config / "asset" / f"{asset}.json"
    attivo = carica_json(p_asset)
    if attivo["asset"] != asset:
        raise ConfigError(f"{p_asset.name}: il campo asset non è «{asset}»")
    p_cal = cartella_config / attivo["calendario"]["file"]
    cal = Calendario.da_config(carica_json(p_cal), attivo["calendario"]["gruppo"])
    return attivo, cal, {"asset": p_asset, "calendario": p_cal}


def _del_periodo_di_conferma(v: dict, regime: RegimeSenzaPrezzi, sessione_dal: dt.date) -> bool:
    """Vero se la voce è di una riga dall'istante di config (salti e barre) o di una sessione dalla sua etichetta."""
    try:
        if v["tipo"] == "sessione":
            return dt.date.fromisoformat(v["sessione"]) >= sessione_dal
        return _istante_del_file(v["ts_utc"], "una voce delle proposte: «ts_utc»") >= regime.dal_ns
    except (KeyError, TypeError, ValueError):
        raise ConfigError("una voce delle proposte non ha un tempo leggibile (tipo, sessione o ts_utc)") from None


def _rifiuta_voci_di_conferma_senza_flag(asset: str, nome_file: str, voci: list[dict], cartella_config: Path) -> None:
    """Per ``accetta`` (percorso con lettura del campione): errore duro se una voce è di una riga dall'istante di config,
    o di una sessione dalla sua etichetta, e non ha ``senza_prezzi`` vero. Un file prodotto dal codice di prima, o
    alterato, avrebbe prezzi e contesto del periodo chiuso: leggerli per il campione è un'apertura. L'istante viene
    da ``comune.json`` (e la sessione di confine dal calendario dell'asset) in ``cartella_config``, non dal file.
    Regime spento: tutte le righe sono di prima, nessun controllo. Il messaggio ha solo un conteggio e i due istanti."""
    comune = carica_json(cartella_config / "comune.json")
    regime = RegimeSenzaPrezzi.da_nodo(comune["eccezioni_proposte"])
    if regime is None:
        return
    sessione_dal = regime.sessione_dal(_asset_e_calendario(asset, cartella_config)[1])
    n = sum(1 for v in voci if not v.get("senza_prezzi") and _del_periodo_di_conferma(v, regime, sessione_dal))
    if n:
        raise ConfigError(f"{nome_file}: {n} voci di righe dal {_iso(regime.dal_ns)} (sessioni dal {sessione_dal}) senza "
                          "«senza_prezzi» vero: portano prezzi e contesto del periodo chiuso, non si accettano con "
                          "la lettura del campione; si rifanno le proposte col codice attuale")


def accetta(asset: str, file: Path, letti: list[str], lettore: str, data: dt.date,
            cartella_config: Path = CARTELLA_CONFIG) -> dict:
    """Aggiunge all'elenco sigillato dell'asset le voci delle classi di calendario, se il campione è stato letto tutto.
    Ogni voce registra se è stata letta (``letta``) e se stava nel campione. Scrittura atomica; poi si risigilla
    (``python -m pipeline sigilla``) e si committa.

    Le voci del periodo di conferma (``senza_prezzi`` vero) non passano di qui: non hanno nulla da leggere e si
    accettano in blocco con ``accetta_conferma``. Dichiararle lette è un errore. Il contrario vale come difesa: una voce
    di una riga dall'istante di ``solo_tempi_dal`` (``comune.json`` di ``cartella_config``) senza ``senza_prezzi`` vero
    fa rifiutare il file intero (``_rifiuta_voci_di_conferma_senza_flag``)."""
    prop = json.loads(file.read_text(encoding="utf-8"))
    if prop["asset"] != asset:
        raise ConfigError(f"{file.name}: proposte di un altro asset, non di {asset}")
    if prop["ignora_sigillate"]:
        raise ConfigError(f"{file.name}: proposte di una verifica dello strumento, non si sigillano")
    di_conferma = [v for v in prop["voci"] if v.get("senza_prezzi")]
    voci = [v for v in prop["voci"] if not v.get("senza_prezzi")]
    ids = {v["id"] for v in voci}
    campione = {v["id"] for v in voci if v["campione_da_leggere"]}
    lette = set(letti)
    in_conferma = sorted(lette & {v["id"] for v in di_conferma})
    if in_conferma:
        raise ConfigError(f"voci del periodo di conferma dichiarate lette: {in_conferma}; non hanno nulla da leggere, "
                          "si accettano in blocco con accetta_conferma")
    estranei = sorted(lette - ids)
    if estranei:
        raise ConfigError(f"voci lette che non stanno nelle proposte: {estranei}")
    mancanti = sorted(campione - lette)
    if mancanti:
        raise ConfigError(f"campione non letto per intero: mancano {mancanti}")
    if not lettore.strip():
        raise ConfigError("serve il nome di chi ha letto il campione")
    if di_conferma and not voci:
        raise ConfigError(f"{file.name}: proposte del solo periodo di conferma, senza lettura: si accettano con "
                          "accetta_conferma")
    _rifiuta_voci_di_conferma_senza_flag(asset, file.name, prop["voci"], cartella_config)
    p = cartella_config / "eccezioni" / f"{asset}.json"
    ecc = json.loads(p.read_text(encoding="utf-8"))
    gia = _sigillate(ecc)
    sha = hashlib.sha256(file.read_bytes()).hexdigest()
    di_calendario = [v for v in voci if v["classe"] != DA_SPIEGARE]
    nota = (f"{data} (accetta-eccezioni: proposte {file.name}, sha256 {sha}; campione di {len(campione)} voci; lette da "
            f"{lettore}: {sum(v['id'] in lette for v in di_calendario)} su {len(di_calendario)})")
    aggiunte = {"salti": 0, "barre": 0, "sessioni": 0}
    for v in di_calendario:
        if _chiave(v) in gia:
            raise ConfigError(f"{v['id']} è già nell'elenco sigillato di {asset}")
        _aggiungi(ecc, v, {"spiegazione": v["spiegazione"], "aggiunto": nota, "classe": v["classe"],
                           "letta": v["id"] in lette, "nel_campione": bool(v["campione_da_leggere"])}, aggiunte)
    _scrivi(p, ecc)
    esito = {"file": str(p), "aggiunte": aggiunte,
             "da_spiegare_lasciate": [v["id"] for v in voci if v["classe"] == DA_SPIEGARE],
             "poi": "le voci da spiegare con sigilla-a-mano; poi python -m pipeline sigilla --asset … e commit"}
    if di_conferma:
        esito["periodo_di_conferma_lasciate"] = [v["id"] for v in di_conferma]
    return esito


def _sicuro(chiave: object) -> str:
    """Un nome di campo per un messaggio d'errore: solo se è un nome (lettere minuscole e trattino basso), altrimenti
    «?»: un messaggio non ripete mai un valore del file, che in un file alterato potrebbe essere un prezzo."""
    return chiave if isinstance(chiave, str) and _CHIAVE_NOTA.fullmatch(chiave) else "?"


def _istante_voce(v: dict, id_: str) -> None:
    """L'istante di una voce di salto o di barra: testo con fuso, uguale all'id. Errore duro altrimenti."""
    if v["id"] != v["ts_utc"]:
        raise ConfigError(f"{id_}: l'id di una voce di salto o di barra è il suo istante")
    _istante_del_file(v["ts_utc"], f"{id_}: «ts_utc»")


@dataclass(frozen=True)
class Dichiarati:
    """Ciò che la config dichiara e che può comparire come testo libero in una voce di conferma.

    ``testi``: stringhe intere di config (il perché di ogni interruzione dichiarata, con la sua fonte; fonte e decisione
    della scadenza nel continuo; i nomi dei file dei calendari di eventi), che possono avere cifre e si tolgono dal
    testo prima del controllo dei numeri. ``gruppi_evento``: i nomi dei calendari di eventi (``evento_<nome>``)."""

    testi: tuple[str, ...]
    gruppi_evento: frozenset[str]


def dichiarati_della_config(comune: Nodo, regime: RegimeSenzaPrezzi, attivo: Nodo) -> Dichiarati:
    """I testi e i gruppi di evento dichiarati dalla config comune e da quella dell'asset; chiavi assenti = errore duro."""
    testi = [_perche_interruzione(i) for i in regime.interruzioni]
    regola = attivo["ricerca"]["scadenze_nel_continuo"]
    if regola is not None:
        testi += [str(regola["fonte"]), str(regola["decisione"])]
    eventi = comune["input"]["eventi"]
    gruppi = [g for g in eventi.chiavi() if g != "tappo_min"]
    testi += [str(f["file"]) for g in gruppi for f in eventi[g]]
    return Dichiarati(testi=tuple(testi), gruppi_evento=frozenset(gruppi))


def _senza_numeri_di_prezzo(testo: str, id_: str, campo: str, dichiarati: Dichiarati | None) -> None:
    """Errore duro se un testo di una voce di conferma ha un numero che non sia un istante, una data, un'impronta o un
    conteggio (minuti, contratto, soglia). Prima si tolgono il testo fisso, il prefisso e le stringhe dichiarate in
    config; poi i casi ammessi (``_AMMESSI_NEL_TESTO``); se resta una cifra, è un possibile prezzo. Un conteggio intero
    resta ammesso solo dove un conteggio è atteso: un prezzo con decimali non passa mai, in nessun testo.
    Il messaggio non ripete il testo."""
    resto = testo
    tolti = [PREFISSO_CONFERMA, TESTO_NON_CLASSIFICATA_CONFERMA, *(dichiarati.testi if dichiarati else ())]
    for t in sorted(tolti, key=len, reverse=True):
        resto = resto.replace(t, " ")
    if re.search(r"\d", _AMMESSI_NEL_TESTO.sub(" ", resto)):
        raise ConfigError(f"{id_}: «{campo}» ha un numero che non è un istante, una data, un'impronta o un conteggio: "
                          "nel periodo di conferma niente prezzi")


def verifica_voce_senza_prezzi(v: dict, dichiarati: Dichiarati | None = None) -> None:
    """Errore duro se una voce del periodo di conferma ha qualcosa che non siano tempi, classe, motivo e spiegazione.

    Lista chiusa dei campi (``CAMPI_VOCE_CONFERMA``) e valori solo testuali; ``campione_da_leggere`` falso; classe fra
    quelle che le proposte sanno produrre per quel tipo di voce (mai ``da_spiegare``, mai una classe inventata);
    spiegazione di almeno ``MINIMO_SPIEGAZIONE_CONFERMA`` caratteri, con il testo fisso per ``non_classificata_conferma``
    e il prefisso del periodo di conferma per le altre. ``motivo`` e ``spiegazione`` sono testo libero solo in
    apparenza: tolte le stringhe di config (``dichiarati``), non vi resta nessun numero fuori da istanti, date,
    impronte e conteggi (``_senza_numeri_di_prezzo``), quindi nessun prezzo, né OHLC né close di contesto. Con
    ``dichiarati`` assenti si controlla la sola forma (le stringhe di config con cifre non passano), e ``evento_<nome>``
    vale per ogni nome. I messaggi non ripetono valori del file (``_sicuro``)."""
    if not isinstance(v, dict):
        raise ConfigError("voce del periodo di conferma: serve un oggetto")
    id_ = v["id"] if isinstance(v.get("id"), str) and re.fullmatch(r"[0-9 :+\-]{1,40}", v["id"]) else "?"
    if v.get("tipo") not in TIPI_VOCE:
        raise ConfigError(f"{id_}: tipo di voce sconosciuto")
    extra = sorted(_sicuro(k) for k in set(v) - CAMPI_VOCE_CONFERMA)
    if extra:
        raise ConfigError(f"{id_}: voce del periodo di conferma con campi non ammessi {extra}: ci stanno solo tempi, "
                          "classe, motivo e spiegazione, nessun prezzo")
    tempo = "sessione" if v["tipo"] == "sessione" else "ts_utc"
    obbligatori = {"id", "classe", "motivo", "spiegazione", "campione_da_leggere", "senza_prezzi", tempo}
    if v["tipo"] == "barra_fuori_sessione":
        obbligatori.add("posizione")
    mancanti = sorted(obbligatori - set(v))
    if mancanti:
        raise ConfigError(f"{id_}: voce del periodo di conferma senza {mancanti}")
    non_testi = sorted(_sicuro(k) for k, x in v.items() if not isinstance(x, (str, bool)))
    if non_testi:
        raise ConfigError(f"{id_}: valori non testuali in {non_testi}: nel periodo di conferma niente numeri")
    if v["senza_prezzi"] is not True or v["campione_da_leggere"] is not False:
        raise ConfigError(f"{id_}: «senza_prezzi» deve essere vero e «campione_da_leggere» falso")
    if v["tipo"] == "sessione":
        if v["id"] != v["sessione"]:
            raise ConfigError(f"{id_}: l'id di una voce di sessione è la sua data")
        try:
            dt.date.fromisoformat(v["sessione"])
        except ValueError as e:
            raise ConfigError(f"{id_}: «sessione» non è una data AAAA-MM-GG") from e
    else:
        _istante_voce(v, id_)
    classe = v["classe"]
    if classe in (DA_SPIEGARE, "spiegata_a_mano"):
        raise ConfigError(f"{id_}: classe non ammessa nel periodo di conferma")
    if v["tipo"] == "barra_fuori_sessione":
        if v["posizione"] not in S1.POSIZIONI_DI_BORDO:
            raise ConfigError(f"{id_}: la posizione non è un minuto di bordo")
        ammessa = classe == f"bordo_{v['posizione']}"
    elif v["tipo"] == "salto":
        ammessa = classe in CLASSI_SALTO_CONFERMA or (
            _NOME_EVENTO.fullmatch(classe) is not None
            and (dichiarati is None or classe[len("evento_"):] in dichiarati.gruppi_evento))
    else:
        ammessa = classe in CLASSI_SESSIONE_CONFERMA
    if not ammessa:
        raise ConfigError(f"{id_}: classe che le proposte non producono per questo tipo di voce")
    if len(v["spiegazione"].strip()) < MINIMO_SPIEGAZIONE_CONFERMA:
        raise ConfigError(f"{id_}: spiegazione più corta di {MINIMO_SPIEGAZIONE_CONFERMA} caratteri")
    if classe == NON_CLASSIFICATA_CONFERMA:
        if v["spiegazione"] != TESTO_NON_CLASSIFICATA_CONFERMA:
            raise ConfigError(f"{id_}: una voce non classificata porta il testo fisso del periodo di conferma")
    elif not v["spiegazione"].startswith(PREFISSO_CONFERMA):
        raise ConfigError(f"{id_}: la spiegazione non è quella del periodo di conferma (manca il prefisso)")
    for campo in ("motivo", "spiegazione"):
        _senza_numeri_di_prezzo(v[campo], id_, campo, dichiarati)


def accetta_conferma(asset: str, file: Path, accettante: str, data: dt.date,
                     cartella_config: Path = CARTELLA_CONFIG) -> dict:
    """Accetta in blocco, SENZA lettura, le voci del periodo di conferma di un file di proposte (NOTA2 D3).

    Nessun campione: le voci non hanno prezzi (``verifica_voce_senza_prezzi``) e valgono come classe di calendario o
    come ``non_classificata_conferma`` col testo fisso. Ogni voce sigillata registra chi ha accettato
    (``accettata_da``) e quando (``accettata_il``), ``letta`` falso, e nella nota ``aggiunto`` il file delle proposte
    con il suo sha256. Il periodo di conferma lo decide la config (``solo_tempi_dal`` di ``comune.json``, letta da
    ``cartella_config``), non il file: una voce di una riga prima di quell'istante non si accetta senza lettura, e il
    blocco ``senza_prezzi`` delle proposte deve coincidere con la config; la sessione di confine si ricava dal
    calendario dell'asset e dall'istante di config (un ``sessione_dal`` diverso nel file è un errore). Le voci delle
    righe prima dell'istante non si toccano (si accettano con ``accetta`` e ``aggiungi_a_mano``). Le proposte devono
    essere state fatte con la config di adesso: comune, asset e calendario con lo stesso sha256 che portano
    (``config_sha256``). Tutti i controlli prima, poi una scrittura atomica; poi si risigilla
    (``python -m pipeline sigilla``) e si committa. I messaggi non ripetono valori letti dal file delle proposte."""
    prop = json.loads(file.read_text(encoding="utf-8"))
    if prop["asset"] != asset:
        raise ConfigError(f"{file.name}: proposte di un altro asset, non di {asset}")
    if prop["ignora_sigillate"]:
        raise ConfigError(f"{file.name}: proposte di una verifica dello strumento, non si sigillano")
    if not accettante.strip():
        raise ConfigError("serve il nome di chi accetta in blocco, senza lettura")
    comune = carica_json(cartella_config / "comune.json")
    regime = RegimeSenzaPrezzi.da_nodo(comune["eccezioni_proposte"])
    if regime is None:
        raise ConfigError("comune.json: «solo_tempi_dal» è nullo, nessuna riga è del periodo di conferma")
    verifica_oscuramento_coerente(regime, comune)
    verifica_mercati_noti(regime, cartella_config)
    if "senza_prezzi" not in prop:
        raise ConfigError(f"{file.name}: proposte senza il blocco «senza_prezzi»: non sono del periodo di conferma")
    blocco = prop["senza_prezzi"]
    if not isinstance(blocco, dict) or {"dal_utc", "sessione_dal"} - set(blocco):
        raise ConfigError(f"{file.name}: il blocco «senza_prezzi» deve avere «dal_utc» e «sessione_dal»")
    if _istante_del_file(blocco["dal_utc"], f"{file.name}.senza_prezzi.dal_utc") != regime.dal_ns:
        raise ConfigError(f"{file.name}: il «dal_utc» delle proposte è diverso da «solo_tempi_dal» della config")
    if (blocco.get("interruzioni_dichiarate") != [i.id for i in regime.interruzioni]
            or blocco.get("interruzioni_sha256") != regime.sha256_interruzioni()):
        raise ConfigError(f"{file.name}: le interruzioni dichiarate usate dalle proposte sono diverse da quelle della "
                          "config: le classi non valgono più, si rifanno le proposte")
    regole, nodo = prop.get("regole"), comune["eccezioni_proposte"]
    for chiave in ("minuti_dopo_l_evento", "riapertura_entro_minuti"):
        if not isinstance(regole, dict) or regole.get(chiave) != int(nodo[chiave]):
            raise ConfigError(f"{file.name}: «{chiave}» delle proposte è diverso da quello della config: le classi "
                              "non valgono più, si rifanno le proposte")
    attivo, cal, file_config = _asset_e_calendario(asset, cartella_config)
    sessione_dal = regime.sessione_dal(cal)
    if blocco["sessione_dal"] != str(sessione_dal):
        raise ConfigError(f"{file.name}: il «sessione_dal» delle proposte è diverso da quello ricavato dalla config e "
                          "dal calendario dell'asset: le classi non valgono più, si rifanno le proposte")
    sigilli = prop.get("config_sha256")
    if not isinstance(sigilli, dict):
        raise ConfigError(f"{file.name}: proposte senza «config_sha256»: non si sa con quale config sono state fatte")
    cambiati = [nome for nome, percorso in {"comune": cartella_config / "comune.json", **file_config}.items()
                if sigilli.get(nome) != sha256_file(percorso)]
    if cambiati:
        raise ConfigError(f"{file.name}: config cambiata dopo le proposte ({', '.join(cambiati)}): le classi non "
                          "valgono più, si rifanno le proposte")
    voci = [v for v in prop["voci"] if v.get("senza_prezzi")]
    if not voci:
        raise ConfigError(f"{file.name}: nessuna voce del periodo di conferma da accettare")
    dichiarati = dichiarati_della_config(comune, regime, attivo)
    for v in voci:
        verifica_voce_senza_prezzi(v, dichiarati)
        prima = (dt.date.fromisoformat(v["sessione"]) < sessione_dal if v["tipo"] == "sessione"
                 else int(pd.Timestamp(v["ts_utc"]).value) < regime.dal_ns)
        if prima:
            raise ConfigError(f"{v['id']}: è di una riga prima del periodo di conferma, non si accetta senza lettura")
    p = cartella_config / "eccezioni" / f"{asset}.json"
    ecc = json.loads(p.read_text(encoding="utf-8"))
    gia = _sigillate(ecc)
    sha = hashlib.sha256(file.read_bytes()).hexdigest()
    nota = (f"{data} (accetta-eccezioni-conferma, senza lettura di prezzi: proposte {file.name}, sha256 {sha}; "
            f"{len(voci)} voci accettate in blocco da {accettante}; nota del 18/10/2026, B6 e NOTA2 D3)")
    aggiunte = {"salti": 0, "barre": 0, "sessioni": 0}
    for v in voci:
        if _chiave(v) in gia:
            raise ConfigError(f"{v['id']} è già nell'elenco sigillato di {asset}")
        gia.add(_chiave(v))
        _aggiungi(ecc, v, {"spiegazione": v["spiegazione"], "aggiunto": nota, "classe": v["classe"], "letta": False,
                           "nel_campione": False, "senza_prezzi": True, "accettata_da": accettante,
                           "accettata_il": str(data)}, aggiunte)
    _scrivi(p, ecc)
    return {"file": str(p), "aggiunte": aggiunte, "accettante": accettante, "data": str(data),
            "per_classe": {c: sum(v["classe"] == c for v in voci) for c in sorted({v["classe"] for v in voci})},
            "voci_di_prima_lasciate": [v["id"] for v in prop["voci"] if not v.get("senza_prezzi")],
            "poi": "python -m pipeline sigilla --asset … e commit"}


def aggiungi_a_mano(asset: str, file: Path, data: dt.date, cartella_config: Path = CARTELLA_CONFIG,
                    cartella_proposte: Path = CARTELLA_PROPOSTE) -> dict:
    """Sigilla le voci «da spiegare» con le spiegazioni scritte a mano, una per una, in ``file``:
    {"asset", "autore", "proposte": <file delle proposte>, "voci": [{"id", "spiegazione"}]}. Ogni voce deve stare
    fra le «da spiegare» di quelle proposte e avere una spiegazione propria (almeno 80 caratteri)."""
    man = json.loads(file.read_text(encoding="utf-8"))
    if str(man.get("stato", "")).upper().startswith("BOZZA"):
        raise ConfigError(f"{file.name}: è una bozza, non si sigilla (serve il via di Dennis e una copia senza «stato»)")
    if man["asset"] != asset:
        raise ConfigError(f"{file.name}: spiegazioni di {man['asset']}, non di {asset}")
    if not str(man.get("autore", "")).strip():
        raise ConfigError(f"{file.name}: serve l'autore delle spiegazioni")
    f_prop = cartella_proposte / man["proposte"]
    prop = json.loads(f_prop.read_text(encoding="utf-8"))
    if prop["asset"] != asset or prop["ignora_sigillate"]:
        raise ConfigError(f"{f_prop.name}: proposte di un altro asset o di una verifica")
    da_spiegare = {v["id"]: v for v in prop["voci"] if v["classe"] == DA_SPIEGARE}
    p = cartella_config / "eccezioni" / f"{asset}.json"
    ecc = json.loads(p.read_text(encoding="utf-8"))
    gia = _sigillate(ecc)
    sha_m, sha_p = (hashlib.sha256(x.read_bytes()).hexdigest() for x in (file, f_prop))
    nota = (f"{data} (a mano, una per una: {file.name}, sha256 {sha_m}; proposte {f_prop.name}, sha256 {sha_p}; "
            f"autore {man['autore']})")
    aggiunte = {"salti": 0, "barre": 0, "sessioni": 0}
    for m in man["voci"]:
        v = da_spiegare.get(m["id"])
        if v is None:
            raise ConfigError(f"{m['id']} non è fra le voci da spiegare di {f_prop.name}")
        testo = str(m["spiegazione"]).strip()
        if len(testo) < 80:
            raise ConfigError(f"{m['id']}: spiegazione troppo corta per essere una spiegazione")
        if _chiave(v) in gia:
            raise ConfigError(f"{m['id']} è già nell'elenco sigillato di {asset}")
        _aggiungi(ecc, v, {"spiegazione": testo, "aggiunto": nota, "classe": "spiegata_a_mano", "letta": True}, aggiunte)
        gia.add(_chiave(v))
    _scrivi(p, ecc)
    return {"file": str(p), "aggiunte": aggiunte,
            "ancora_da_spiegare": sorted(set(da_spiegare) - {m["id"] for m in man["voci"]})}


def _evidenza(v: dict) -> list[str]:
    """Le righe di evidenza di una voce delle proposte, per chi rivede."""
    if v.get("senza_prezzi"):    # periodo di conferma: tempi, classe e motivo, nessun prezzo da mostrare
        return ["periodo di conferma: sigillata senza lettura di prezzi, nessun prezzo nelle proposte",
                f"classe proposta: {v['classe']}" + (f" ({v['motivo']})" if v.get("motivo") else "")]
    pr = v["prova"]
    if v["tipo"] == "salto":
        ctx = v.get("contesto", {})
        return [f"barra: open {pr['open']}, high {pr['high']}, low {pr['low']}, close {pr['close']}, volume {pr['volume']}; "
                f"close prima {pr['close_precedente']}",
                f"rendimento sul close prima {pr['rendimento_su_scala']}× la scala, ampiezza {pr['range_su_scala']}× "
                f"(scala {pr['scala_bp']} bp); barra contigua {pr['contiguo']}, dopo una chiusura {pr['dopo_una_chiusura']}",
                f"close delle 5 barre prima: {ctx.get('close_prima')}; delle 10 dopo: {ctx.get('close_dopo')}; "
                f"livello: {v.get('livello')}",
                f"classe proposta: {v['classe']}" + (f" ({v['motivo']})" if v.get("motivo") else "")]
    if v["tipo"] == "barra_fuori_sessione":
        return [f"posizione {pr['posizione']}: open {pr['open']}, close {pr['close']}, volume {pr['volume']}",
                f"classe proposta: {v['classe']}"]
    return [f"vuoto iniziale {pr.get('vuoto_iniziale_min')} min, vuoto finale {pr.get('vuoto_finale_min')} min, "
            f"vuota {pr.get('vuota', False)}", f"classe proposta: {v['classe']}" + (f" ({v['motivo']})" if v.get("motivo") else "")]


def campione_per_revisione(asset_list: list[str], d0: dt.date, d1: dt.date, n: int, seme: int,
                           cartella_config: Path = CARTELLA_CONFIG, cartella_proposte: Path = CARTELLA_PROPOSTE) -> str:
    """Campione casuale (seme dichiarato) di ``n`` sigilli della finestra, su tutti i mercati e tutte le classi, con
    la spiegazione sigillata e l'evidenza delle proposte: il testo per la revisione di Dennis."""
    voci = []
    for a in asset_list:
        prop = json.loads((cartella_proposte / f"{a}_{S1.nome_finestra(d0, d1)}.json").read_text(encoding="utf-8"))
        ecc = json.loads((cartella_config / "eccezioni" / f"{a}.json").read_text(encoding="utf-8"))
        sigilli = {_chiave(v): v for k in ("salti_spiegati", "barre_fuori_sessione_spiegate", "sessioni_spiegate")
                   for v in ecc[k]}
        for v in prop["voci"]:
            s = sigilli.get(_chiave(v))
            if s is None:
                raise ConfigError(f"{a} {v['id']}: proposta senza sigillo")
            voci.append((a, v, s))
    rng = np.random.default_rng(seme)
    scelti = sorted(rng.choice(len(voci), min(n, len(voci)), replace=False).tolist())
    righe = [f"# Campione di {len(scelti)} sigilli da rivedere ({d0} → {d1})", "",
             f"Estratti a caso (numpy default_rng, seme {seme}) fra i {len(voci)} sigilli della finestra su "
             f"{', '.join(asset_list)}: classi di calendario sigillate con lo script e voci spiegate a mano. Ogni voce ha "
             "la spiegazione sigillata e l'evidenza delle proposte (eccezioni_proposte/).", ""]
    for k, i in enumerate(scelti, 1):
        a, v, s = voci[i]
        righe += [f"## {k}. {a} · {v['tipo']} · {v['id']}", "", f"**Sigillo** ({s.get('classe', '—')}): {s['spiegazione']}",
                  "", *[f"* {x}" for x in _evidenza(v)], f"* aggiunto: {s['aggiunto']}", ""]
    return "\n".join(righe) + "\n"
