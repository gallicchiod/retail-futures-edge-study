"""Step 1 — dati: un file a 1 minuto per asset, con prezzi non corretti, calendario, buchi, roll e quote negoziate.

Regole (delega, Fase 1; piano §3 e allegato §5):

* righe = minuti di sessione con dati: barre vere del contratto di ricerca più i minuti riempiti;
* si riempie un buco solo se tutti i minuti mancanti sono di sessione aperta, sono 1-29 e la sessione è regolare:
  barre piatte all'ultimo close, volume 0, stesso contratto, ``riempito`` vero. Un buco che tocca una chiusura
  dichiarata (pausa giornaliera, fine settimana, festivo, pausa programmata come ES 15:15-15:30 CT fino al 2021) non si
  riempie mai: resta un buco dichiarato (condizione 4 di Dennis). Nelle sessioni speciali del calendario (festivi e
  chiusure anticipate) non si riempie niente (decisione 2 di Dennis, 11/10): i loro buchi hanno classe
  ``giorno_speciale``;
* roll = prima barra di un contratto nuovo; il salto close precedente → open del roll si toglie (D4) con una
  correzione cumulata ancorata alla PRIMA barra: un roll dopo t non cambia nulla prima di t;
* ``agg_pausa`` toglie anche il salto di riapertura dopo ogni buco non riempito (regola unica delle pause, D3);
* quote del contratto negoziato: per la riga t l'ultima quota con ts_recv ≤ chiusura di t (t + 1 minuto); si
  registrano età e controlli, senza scartare né calcolare costi (D7: i costi si decidono allo step 3). Un mercato
  usato solo come incrociato può non avere un contratto negoziato (``negoziato: null``): colonne delle quote vuote;
* seconda fonte di quote ai roll (decisione di Dennis del 12/10/2026 sera; ``negoziato.quote_roll`` della config):
  nei giorni UTC in cui il continuo v.0 delle quote sta su un contratto diverso dal contratto negoziato della riga, le
  quote vengono dai file comprati per quel contratto, con la stessa regola (ultima quota entro t + 1 minuto), e il
  contratto è noto dal simbolo (colonna ``q_contratto``, vuota per le quote del continuo v.0). Ogni riga di quei giorni
  deve stare in una finestra comprata del suo contratto negoziato, altrimenti lo step si ferma; una riga della
  finestra senza quota resta senza quota, mai con quella del continuo (che è di un altro contratto);
* una barra fuori dai minuti aperti ferma lo step, salvo che stia su un minuto di bordo (il minuto della chiusura o
  quello prima della riapertura) e sia nell'elenco sigillato delle eccezioni, una per una: allora si esclude dalle
  righe e si elenca nel manifesto;
* ogni controllo che fallisce ferma lo step senza scrivere uscite.

Oscuramento dei prezzi (nota di chiarimento del 18/10/2026, B2-B3; NOTA2 D3 punto 2): ``comune.json →
conferma.oscura_prezzi_dal`` è un istante ISO con fuso, chiave obbligatoria senza default (``oscura_prezzi_dal_ns``;
``Parametri.oscura_dal_ns`` la porta fin dentro ``calcola``). Dalle righe con istante ≥ di quello il manifesto e i
messaggi d'errore non stampano prezzi né rendimenti: dei salti oltre soglia, nelle misure in memoria, restano il tempo e
i booleani (rendimento, ampiezza, scala, OHLC e volume sono ``None``, ``prezzi_oscurati`` vero), e il tempo serve solo
alla proposta delle eccezioni (D3.1); nel manifesto scritto su disco di quei salti restano solo i conteggi
(``misure_per_il_disco``: il tempo di un salto è un'informazione di prezzo, D3.2), dei roll i tempi e i contratti ma non il salto,
delle barre fuori sessione il tempo, la posizione e la sigillatura. Nei controlli costruiti sui prezzi (finiti, positivi,
OHLC, banda, griglia del tick, salti) gli istanti delle righe che falliscono non si elencano, se ne dice il numero; nei
controlli di calendario si elencano come sempre (sono tempi). I controlli girano e fermano lo step come prima; le uscite
(minuto, buchi, sessioni) non cambiano; per le righe prima dell'istante ogni voce è identica a prima. ``misure.oscuramento``
dice l'istante e quante voci si sono oscurate. Per chi costruisce i ``Parametri`` a mano (test sintetici) l'istante può
essere ``None``: niente da oscurare; la config lo esige sempre.

Quote assenti (``fonti.Quote.assenti``, segmenti ``assente`` di ``negoziato.quote``): una riga che comincia dentro un
intervallo dichiarato senza quote non ha quota, e nemmeno quella che dopo l'intervallo non ha ancora visto una quota
nuova: l'ultima quota di prima dell'assenza non le si lascia (con un file che finisce prima le resterebbe, sempre più
vecchia). Le righe prima dell'intervallo non cambiano. Un intervallo deve cominciare in un minuto chiuso del calendario
(``verifica_inizio_delle_assenze``), e un'assenza in mezzo ai segmenti non convive con la seconda fonte ai roll
(``verifica_assenze_e_quote_roll``): errori duri.

Minuto di sessione: sotto un regime continuo del calendario (``Calendario.regimi``) una sessione dura più di un giorno (il
lunedì ~4 300 minuti, dopo un festivo di più): il controllo non guarda più 0-1439 ma 0 - durata della sessione (dall'inizio
vero, ``apertura_regolare_ns``, al cambio di data del giorno). Fuori dal regime il controllo è quello di sempre, con lo
stesso nome; ``min_sessione`` resta int16 e un valore che non ci sta ferma lo step.
"""
from __future__ import annotations

import datetime as dt
import logging
import resource
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.comune import fonti as F
from pipeline.comune import taglio as T
from pipeline.comune.calendario import NS_MIN, Calendario
from pipeline.comune.config import RADICE_REPO, Config, ConfigError, Nodo, carica
from pipeline.comune.costi import Specifiche, specifiche
from pipeline.comune.manifesto import ambiente, scrivi_bytes, scrivi_json, sha256_bytes, versione_codice
from pipeline.s01_dati.prep import negoziato as N

LOG = logging.getLogger("pipeline.step1")
NOME_STEP = "1_dati"
GIORNI_LETTURA = 1  # si legge un giorno prima e uno dopo la finestra: le barre ai bordi si controllano con la loro etichetta


class ControlloFallito(RuntimeError):
    """Un controllo dello step 1 non è passato: lo step si ferma senza scrivere uscite."""


def oscura_prezzi_dal_ns(cfg: Config) -> int:
    """Istante (ns UTC) da cui i manifest e i messaggi d'errore degli step 1 e 3 non stampano prezzi né rendimenti.

    Viene da ``comune.json → conferma.oscura_prezzi_dal``: istante ISO con fuso, chiave obbligatoria (una chiave assente
    ferma lo step, nessun default: un oscuramento dimenticato stamperebbe i prezzi del periodo chiuso). Per la config della
    scoperta vale il taglio stesso: nessuna riga sta da lì in poi e non si oscura niente. Non può stare dopo il taglio
    (non oscurerebbe niente: è quasi certo un refuso)."""
    nodo = cfg.comune["conferma"]
    if not isinstance(nodo, Nodo):
        raise ConfigError(f"comune.json: «conferma» deve essere un oggetto, non {nodo!r}")
    testo = nodo["oscura_prezzi_dal"]
    if not isinstance(testo, str):
        raise ConfigError(f"{nodo.percorso}.oscura_prezzi_dal deve essere un istante ISO con fuso, non {testo!r}")
    try:
        ns = T.taglio_ns(testo)
    except (ValueError, OverflowError, T.TaglioViolato) as e:      # OverflowError: oltre l'anno 2262, fuori dai ns
        raise ConfigError(f"{nodo.percorso}.oscura_prezzi_dal «{testo}» non è un istante ISO con fuso ({e})") from e
    taglio = T.taglio_ns(cfg.comune["taglio_utc"])
    if ns > taglio:
        raise ConfigError(f"{nodo.percorso}.oscura_prezzi_dal ({testo}) sta dopo il taglio ({cfg.comune['taglio_utc']}): "
                          "non oscurerebbe nessuna riga")
    return ns


@dataclass(frozen=True)
class Parametri:
    """Parametri dello step 1, tutti da comune.json (nessun default).

    ``oscura_dal_ns`` (``comune.json → conferma.oscura_prezzi_dal``) è l'istante da cui manifesto e messaggi non stampano
    prezzi: ``da_config`` lo esige sempre; il valore ``None`` serve solo a chi costruisce i parametri a mano, per i test
    sintetici dello step, e vuol dire niente da oscurare."""

    buco_max_min: int
    quote_eta_max_min: int
    spread_max_tick: float
    salto_k_atr: float
    salto_barre_atr: int
    vuoto_estremo_min: int
    tolleranza_griglia: float
    oscura_dal_ns: int | None = None

    @classmethod
    def da_config(cls, cfg: Config) -> "Parametri":
        """Legge i parametri dalla config comune."""
        d = cfg.comune["dati"]
        return cls(buco_max_min=int(d["buco_max_riempito_min"]), quote_eta_max_min=int(d["quote_eta_max_min"]),
                   spread_max_tick=float(d["spread_max_tick"]), salto_k_atr=float(d["salto_k_atr"]),
                   salto_barre_atr=int(d["salto_barre_atr"]), vuoto_estremo_min=int(d["sessione_vuoto_estremo_min"]),
                   tolleranza_griglia=float(d["tolleranza_griglia_tick"]),
                   oscura_dal_ns=oscura_prezzi_dal_ns(cfg))


POSIZIONI_DI_BORDO = ("al_minuto_di_chiusura", "al_minuto_prima_della_riapertura")


@dataclass(frozen=True)
class Eccezioni:
    """Salti, sessioni fuori norma e barre di bordo fuori sessione già spiegati e sigillati.

    ``salti``: istanti UTC in ns; ``sessioni``: date di sessione; ``fuori_sessione``: istante UTC in ns → posizione
    dichiarata (una di ``POSIZIONI_DI_BORDO``).
    """

    salti: frozenset[int]
    sessioni: frozenset[dt.date]
    fuori_sessione: dict[int, str]

    @classmethod
    def da_config(cls, ecc: Nodo) -> "Eccezioni":
        """Ogni voce deve avere spiegazione e data d'aggiunta."""
        salti, sessioni, fuori = set(), set(), {}
        for v in ecc["salti_spiegati"]:
            if not v.get("spiegazione") or not v.get("aggiunto"):
                raise ConfigError(f"eccezione di salto senza spiegazione o data: {v}")
            salti.add(int(pd.Timestamp(v["ts_utc"]).tz_convert("UTC").value))
        for v in ecc["sessioni_spiegate"]:
            if not v.get("spiegazione") or not v.get("aggiunto"):
                raise ConfigError(f"eccezione di sessione senza spiegazione o data: {v}")
            sessioni.add(dt.date.fromisoformat(v["sessione"]))
        for v in ecc["barre_fuori_sessione_spiegate"]:
            if not v.get("spiegazione") or not v.get("aggiunto"):
                raise ConfigError(f"barra fuori sessione senza spiegazione o data: {v}")
            if v.get("posizione") not in POSIZIONI_DI_BORDO:
                raise ConfigError(f"barra fuori sessione non su un minuto di bordo: {v} (una barra dentro una "
                                  "chiusura è un errore del calendario, non un'eccezione)")
            fuori[int(pd.Timestamp(v["ts_utc"]).tz_convert("UTC").value)] = v["posizione"]
        return cls(salti=frozenset(salti), sessioni=frozenset(sessioni), fuori_sessione=fuori)


@dataclass
class Risultato:
    """Uscite dello step 1 in memoria, più misure e controlli per il manifesto."""

    minuto: pa.Table
    buchi: pa.Table
    sessioni: pa.Table
    misure: dict
    controlli: list[dict]


def _sulla_griglia(prezzi: np.ndarray, tick: float, tolleranza: float) -> np.ndarray:
    """Vero dove il prezzo è un multiplo del tick (entro la tolleranza relativa al tick)."""
    x = prezzi / tick
    return np.abs(x - np.round(x)) <= tolleranza


def _ts_iso(ns) -> str:
    return str(pd.Timestamp(int(ns), tz="UTC"))


def _controllo(controlli: list[dict], nome: str, ok: bool, dettaglio: str) -> None:
    """Registra un controllo; se fallisce lo step si ferma subito, con tutti i controlli fatti fin lì."""
    controlli.append({"controllo": nome, "esito": "passa" if ok else "fallisce", "dettaglio": dettaglio})
    if not ok:
        raise ControlloFallito(f"{nome}: {dettaglio}")


def _esempi(ts: np.ndarray, quanti: int = 10, oscura_dal_ns: int | None = None) -> str:
    """I primi ``quanti`` istanti di un elenco, per i messaggi dei controlli.

    Con ``oscura_dal_ns`` (controlli costruiti sui prezzi: l'istante di una riga che li fallisce dice già qualcosa del suo
    prezzo) gli istanti da lì in poi non si elencano, se ne dice il numero. Senza righe da oscurare il testo è quello di
    sempre."""
    if oscura_dal_ns is not None:
        nascosti = int(np.count_nonzero(ts >= oscura_dal_ns))
        if nascosti:
            visibili = _esempi(ts[ts < oscura_dal_ns], quanti)
            return (visibili + " " if visibili else "") + (f"[{nascosti} dal {_ts_iso(oscura_dal_ns)}: istanti non "
                                                            "elencati, periodo di conferma]")
    return ", ".join(_ts_iso(x) for x in ts[:quanti]) + (" …" if ts.size > quanti else "")


CAMPI_PREZZO_SALTO = ("rendimento_su_scala", "range_su_scala", "open", "high", "low", "close", "volume",
                      "close_precedente", "scala_bp")
CAMPI_PREZZO_ROLL = ("salto_log",)
CAMPI_PREZZO_FUORI_SESSIONE = ("volume", "open", "close")


def _oscura(voce: dict, campi: tuple[str, ...]) -> dict:
    """La voce del manifesto con i campi di prezzo a ``None`` e il segno ``prezzi_oscurati``: restano i tempi, i contratti
    e i booleani, nello stesso ordine di chiavi."""
    return {**{k: (None if k in campi else v) for k, v in voce.items()}, "prezzi_oscurati": True}


def misure_per_il_disco(misure: dict) -> dict:
    """Le misure dello step 1 come si scrivono nel manifesto: dei salti oltre soglia con istante dall'oscuramento in poi
    (le voci con ``prezzi_oscurati``) restano solo i conteggi, in ``salti.oltre_soglia_dal_istante``; le voci di prima
    sono quelle di sempre, nello stesso ordine.

    Decisione della sessione del 20/10/2026 sulla revisione R3 (NOTA2 D3.1-D3.2): il tempo di un salto oltre soglia è
    un'informazione di prezzo (dice quando il prezzo si è mosso di più di 20 volte la scala). Resta, con i booleani della
    voce, SOLO nelle misure in memoria (``Risultato.misure``), che la proposta delle eccezioni (``pipeline/s01_dati/eccezioni.py``,
    modo «raccogli») legge per classificare i salti del periodo di conferma sui soli tempi (D3.1); su disco, nei log e nei
    messaggi, per le righe dall'istante, ci sono solo conteggi e booleani (D3.2). Senza oscuramento (``oscuramento``
    nullo, solo nei test sintetici) le misure sono quelle di sempre, intere."""
    if misure.get("oscuramento") is None:
        return misure
    salti = misure["salti"]
    nascosti = [v for v in salti["oltre_soglia"] if v.get("prezzi_oscurati")]
    conteggi = {"numero": len(nascosti), "spiegati": sum(1 for v in nascosti if v["spiegato"]),
                "non_spiegati": sum(1 for v in nascosti if not v["spiegato"]),
                "contigui": sum(1 for v in nascosti if v["contiguo"]),
                "dopo_una_chiusura": sum(1 for v in nascosti if v["dopo_una_chiusura"])}
    visibili = [v for v in salti["oltre_soglia"] if not v.get("prezzi_oscurati")]
    return {**misure, "salti": {**salti, "oltre_soglia": visibili, "oltre_soglia_dal_istante": conteggi}}


def _senza_quota_per_assenza(righe_ts: np.ndarray, ultima_quota: np.ndarray,
                             assenti: tuple[tuple[int, int], ...]) -> np.ndarray:
    """Righe a cui l'ultima quota uscita entro la loro chiusura non si può dare, perché la riga comincia dentro un
    intervallo [da, a) dichiarato senza quote e quella quota è di prima della fine dell'intervallo (``ultima_quota``,
    una per riga). Una quota uscita dalla fine dell'intervallo in poi è una quota vera e resta. Una riga che comincia
    prima dell'intervallo non cambia, nemmeno se la sua chiusura lo sfiora."""
    senza = np.zeros(righe_ts.shape, bool)
    for da, a in assenti:
        senza |= (righe_ts >= da) & (ultima_quota < a)
    return senza


def verifica_inizio_delle_assenze(cal: Calendario, assenti: tuple[tuple[int, int], ...]) -> None:
    """Ogni intervallo dichiarato senza quote (segmento ``assente`` di ``negoziato.quote``) deve cominciare in un minuto
    CHIUSO del calendario (fine settimana, pausa, festivo): un'assenza che comincia a sessione aperta taglierebbe una
    sessione in due, con le righe di prima che hanno la quota e quelle dopo no, e la riga del confine che si tiene la
    quota uscita sul confine stesso. Errore duro (revisione R3, punto basso «quota assente»). Si guarda la sessione del
    ``da`` e quelle accanto, dentro la copertura del calendario (fuori è un errore del calendario stesso)."""
    for da, _a in assenti:
        giorno = pd.Timestamp(cal.etichette(np.array([da], np.int64))[0]).date()
        aperti, _lab, _att = cal.griglia(giorno - dt.timedelta(days=1), giorno + dt.timedelta(days=1))
        i = int(np.searchsorted(aperti, da))
        if i < aperti.size and int(aperti[i]) == da:
            raise ConfigError(f"quote assenti dal {_ts_iso(da)}: l'intervallo comincia in un minuto di sessione aperta del "
                              "calendario; un segmento «assente» deve cominciare a mercato chiuso (fine settimana, pausa "
                              "o festivo)")


def verifica_assenze_e_quote_roll(nodo_neg: Nodo | None) -> None:
    """Un segmento ``assente`` di ``negoziato.quote`` seguito da un altro segmento (un'assenza «in mezzo») non può
    convivere con la seconda fonte di quote ai roll (``negoziato.quote_roll``): nei giorni dei roll la seconda fonte dà
    quote dai file comprati, e dentro un'assenza in mezzo non si saprebbe se valgono le une o le altre. Un'assenza in
    coda (il periodo di conferma senza quote comprate) è ammessa. Errore duro, prima di leggere un dato (revisione R3,
    punto basso «quota assente»). Per la forma a file unico, o senza ``quote_roll``, non fa niente."""
    if nodo_neg is None or nodo_neg["quote_roll"] is None:
        return
    quote = nodo_neg["quote"]
    if not F.a_segmenti(quote, F.CHIAVI_FILE_UNICO_FONTE):
        return
    elenco = F.segmenti(quote, ammetti_assente=True)
    in_mezzo = [s.etichetta for s in elenco[:-1] if s.assente]
    if in_mezzo:
        raise ConfigError(f"{quote.percorso}: segmenti assenti in mezzo ({', '.join(in_mezzo)}) insieme alla seconda fonte "
                          "di quote ai roll (negoziato.quote_roll): un'assenza si dichiara solo in coda")


def _limite_minuto_sessione(cal: Calendario, etichette: np.ndarray) -> tuple[np.ndarray, np.ndarray] | None:
    """Per le righe sotto un regime continuo del calendario: (limite, sotto_regime), il minuto di sessione di ogni riga
    sta in [0, limite). ``None`` se il calendario non ha regimi o nessuna riga ci sta sotto: vale il controllo di sempre,
    0-1439.

    Sotto il regime (etichetta dopo il primo giorno del primo regime, la stessa regola di ``apertura_regolare_ns``) la
    sessione va dall'inizio vero, ``apertura_regolare_ns``, al cambio di data del giorno stesso, in orologio da parete:
    il lunedì 4 320 minuti, dopo un festivo di più. Le altre righe hanno il limite di sempre, 1440. Il cambio di data è
    lo stesso in ogni regime del calendario."""
    if not cal.regimi:
        return None
    giorni = etichette.astype("datetime64[D]")
    sotto = giorni > np.datetime64(cal.regimi[0].primo_giorno, "D")
    if not sotto.any():
        return None
    cambio = cal.regimi[0].cambio_data
    fine = giorni[sotto].astype("datetime64[ns]") + np.timedelta64(cambio.hour * 60 + cambio.minute, "m")
    limite = np.full(etichette.shape, 1440, np.int64)
    limite[sotto] = (fine - cal.apertura_regolare_ns(giorni[sotto])) // np.timedelta64(1, "m")
    return limite, sotto


def _griglia_di_bordo(cal: Calendario, E: np.ndarray, d1: dt.date) -> np.ndarray:
    """Minuti aperti della finestra più quelli dei 7 giorni dopo d1 dentro la copertura del calendario.

    Servono a riconoscere una barra sul minuto prima della riapertura quando la sessione che riapre è dopo la finestra
    (la barra delle 16:59 porta l'etichetta della sessione appena chiusa).
    """
    inizio = d1 + dt.timedelta(days=1)
    coperte = [b for a, b in cal.copertura if a <= inizio <= b]
    if not coperte:
        return E
    E_dopo, _lab, _att = cal.griglia(inizio, min(d1 + dt.timedelta(days=7), max(coperte)))
    return np.concatenate([E, E_dopo])


def _posizione_fuori(E: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Per barre fuori dai minuti aperti: sul minuto della chiusura (il minuto prima è aperto), sul minuto prima della
    riapertura (il minuto dopo è aperto) o altrove (dentro una chiusura)."""
    def aperto(x: np.ndarray) -> np.ndarray:
        p = np.searchsorted(E, x)
        return (p < E.size) & (E[np.clip(p, 0, E.size - 1)] == x)
    return np.where(aperto(t - NS_MIN), POSIZIONI_DI_BORDO[0],
                    np.where(aperto(t + NS_MIN), POSIZIONI_DI_BORDO[1], "altrove"))


@dataclass(frozen=True)
class SecondaFonte:
    """Quote comprate ai roll (``fonti.leggi_quote_roll``), codici del continuo v.0 delle quote e calendario del
    contratto negoziato (``prep/negoziato.py``): quanto serve a sapere in quali righe la seconda fonte deve esserci."""

    finestre: tuple[F.FinestraRoll, ...]
    codici_v0: dict[int, str]
    contratti: list[dict]


def scala_salti(tr: np.ndarray, n: int) -> np.ndarray:
    """Scala dei salti alla riga t: media dei true range delle ``n`` righe prima di t (NaN per le prime ``n``).

    Ogni media è la somma delle sue ``n`` righe, finestra per finestra, e non la differenza di una somma cumulata
    dall'inizio: così l'arrotondamento non dipende da dove comincia la finestra, e un salto che tocca esattamente la
    soglia ha lo stesso esito nelle proposte di un anno e nella storia intera (voce 17 di ERRATA)."""
    scala = np.full(tr.size, np.nan)
    if tr.size > n:
        scala[n:] = np.lib.stride_tricks.sliding_window_view(tr[:-1], n).sum(axis=1) / n
    return scala


def _seconda_fonte(controlli: list[dict], sf: SecondaFonte, negoziato: F.Continuo, righe_ts: np.ndarray,
                   fino_ns: int | None, Q_bid: np.ndarray, Q_ask: np.ndarray, Q_inst: np.ndarray, Q_eta: np.ndarray,
                   ha_q: np.ndarray) -> tuple:
    """Quote della seconda fonte nelle righe delle finestre comprate; le altre righe restano col continuo v.0.

    Le righe in cui la seconda fonte deve esserci sono quelle il cui giorno UTC ha il continuo v.0 delle quote su un
    contratto diverso dal contratto negoziato della riga: ognuna deve stare in una finestra del suo contratto
    negoziato, e una finestra copre solo righe così. Nella finestra, per la riga t, l'ultima quota del file entro
    t + 1 minuto (con ``fino_ns``, solo quelle uscite fino a lì); senza quota la riga resta senza quota."""
    n = righe_ts.size
    fin = np.full(n, -1, np.int64)
    for w, f in enumerate(sf.finestre):
        fin[(righe_ts >= f.inizio_ns) & (righe_ts < f.fine_ns)] = w
    neg_riga = N.contratto_negoziato(righe_ts, sf.contratti).astype(str)
    v0 = negoziato.contratto_del_giorno(F.giorni_utc(righe_ts))
    uniche, inv = np.unique(v0, return_inverse=True)
    ignoti = sorted(int(x) for x in uniche if x >= 0 and int(x) not in sf.codici_v0)
    _controllo(controlli, "codice noto per ogni contratto del continuo delle quote", not ignoti,
               f"instrument_id senza codice: {ignoti}")
    v0_cod = np.array([sf.codici_v0[int(x)] if x >= 0 else "" for x in uniche], dtype=object)[inv].astype(str)
    attesa = (v0 >= 0) & (v0_cod != neg_riga)
    _controllo(controlli, "seconda fonte in ogni riga in cui il continuo delle quote sta su un altro contratto",
               bool(np.all(fin[attesa] >= 0)), _esempi(righe_ts[attesa & (fin < 0)]))
    dentro = fin >= 0
    simbolo = np.array([f.simbolo for f in sf.finestre] + [""], dtype=object)[fin].astype(str)
    _controllo(controlli, "contratto della seconda fonte uguale al contratto negoziato della riga",
               bool(np.all(simbolo[dentro] == neg_riga[dentro])), _esempi(righe_ts[dentro & (simbolo != neg_riga)]))
    _controllo(controlli, "seconda fonte solo dove il continuo delle quote sta su un altro contratto",
               bool(np.all(attesa[dentro])), _esempi(righe_ts[dentro & ~attesa]))
    Q_bid, Q_ask, Q_inst, Q_eta, ha_q = (x.copy() for x in (Q_bid, Q_ask, Q_inst, Q_eta, ha_q))
    voci = []
    for w, f in enumerate(sf.finestre):
        r = np.flatnonzero(fin == w)
        if r.size == 0:
            continue
        m = f.ts.size if fino_ns is None else int(np.searchsorted(f.ts, fino_ns, side="right"))
        j = np.searchsorted(f.ts[:m], righe_ts[r] + NS_MIN, side="right") - 1
        h = j >= 0
        jj = np.clip(j, 0, None)
        Q_bid[r] = np.where(h, f.bid[jj], np.nan) if m else np.nan
        Q_ask[r] = np.where(h, f.ask[jj], np.nan) if m else np.nan
        Q_inst[r] = np.where(h, f.inst, -1)
        Q_eta[r] = np.where(h, (righe_ts[r] + NS_MIN - f.ts[jj]) // 1_000_000_000, -1) if m else -1
        ha_q[r] = h
        voci.append({"file": f.nome, "contratto": f.simbolo, "instrument_id": f.inst, "righe": int(r.size),
                     "righe_con_quota": int(h.sum())})
    misura = {"righe": int(dentro.sum()), "righe_con_quota": int(ha_q[dentro].sum()),
              "righe_senza_quota": int((~ha_q[dentro]).sum()), "finestre": voci}
    return Q_bid, Q_ask, Q_inst, Q_eta, ha_q, simbolo, misura


def calcola(barre: F.Barre, quote: F.Quote | None, cal: Calendario, d0: dt.date, d1: dt.date,
            ricerca: F.Continuo, negoziato: F.Continuo | None, codici: dict[int, str], spec_ricerca: Specifiche,
            spec_negoziato: Specifiche | None, eccezioni: Eccezioni, par: Parametri,
            anticipi_righe: dict[str, int] | None, fino_ns: int | None = None, raccogli: bool = False,
            seconda: SecondaFonte | None = None) -> Risultato:
    """Costruisce il minuto unico delle sessioni d0…d1.

    ``fino_ns`` simula i dati disponibili fino a un istante (test dello spostamento): si usano solo le barre chiuse
    entro quell'istante e le quote campionate fino a lì, e l'ultima sessione è parziale. ``negoziato`` (con
    ``quote`` e ``spec_negoziato``) è None per un mercato senza contratto negoziato: niente quote.

    ``raccogli`` serve SOLO a preparare le proposte di eccezione (``pipeline/s01_dati/eccezioni.py``): i tre controlli che si
    chiudono con un elenco sigillato (salti, barre di bordo, sessioni fuori norma) elencano invece di fermarsi. Le
    uscite di una corsa così non si scrivono mai: ``esegui`` non lo usa.
    """
    if (negoziato is None) != (quote is None) or (negoziato is None) != (spec_negoziato is None):
        raise ConfigError("contratto negoziato, quote e specifiche: o tutti o nessuno")
    if seconda is not None and negoziato is None:
        raise ConfigError("seconda fonte di quote senza contratto negoziato")
    controlli: list[dict] = []
    oscura = par.oscura_dal_ns       # da questo istante manifesto e messaggi non stampano prezzi né rendimenti
    E, E_lab, attesi = cal.griglia(d0, d1)
    _controllo(controlli, "griglia del calendario", E.size > 0, f"{E.size} minuti aperti, {len(attesi)} sessioni")
    if quote is not None and quote.assenti:
        verifica_inizio_delle_assenze(cal, quote.assenti)

    ts_all = barre.ts
    _controllo(controlli, "barre ordinate e senza duplicati", bool(np.all(np.diff(ts_all) > 0)),
               f"{ts_all.size} barre lette")
    _controllo(controlli, "barre sul minuto", bool(np.all(ts_all % NS_MIN == 0)), "inizio di ogni barra al minuto")
    lab_all = cal.etichette(ts_all)
    nella = (lab_all >= np.datetime64(d0, "D")) & (lab_all <= np.datetime64(d1, "D"))
    if fino_ns is not None:
        nella &= (ts_all + NS_MIN) <= fino_ns
    w = np.flatnonzero(nella)
    _controllo(controlli, "barre nella finestra", w.size > 0, f"{w.size} barre vere fra {d0} e {d1}")

    ts = ts_all[w]
    o, h, lo_, c = barre.open[w], barre.high[w], barre.low[w], barre.close[w]
    vol, inst, lab = barre.volume[w], barre.inst[w], lab_all[w]
    finiti = np.isfinite(o) & np.isfinite(h) & np.isfinite(lo_) & np.isfinite(c)
    _controllo(controlli, "prezzi finiti", bool(finiti.all()), f"{int((~finiti).sum())} barre con prezzi non finiti")
    positivi = (o > 0) & (h > 0) & (lo_ > 0) & (c > 0)
    _controllo(controlli, "prezzi positivi", bool(positivi.all()), _esempi(ts[~positivi], oscura_dal_ns=oscura))
    coerenti = (lo_ <= np.minimum(o, c)) & (h >= np.maximum(o, c))
    _controllo(controlli, "OHLC coerenti", bool(coerenti.all()), _esempi(ts[~coerenti], oscura_dal_ns=oscura))
    _controllo(controlli, "volume delle barre vere ≥ 1", bool(np.all(vol >= 1)), _esempi(ts[vol < 1]))
    a, b = spec_ricerca.banda
    in_banda = (lo_ >= a) & (h <= b)
    _controllo(controlli, f"prezzi nella banda di {spec_ricerca.voce}", bool(in_banda.all()),
               f"banda [{a}, {b}]; fuori: {_esempi(ts[~in_banda], oscura_dal_ns=oscura)}")
    griglia = np.all([_sulla_griglia(x, spec_ricerca.tick, par.tolleranza_griglia) for x in (o, h, lo_, c)], axis=0)
    _controllo(controlli, f"prezzi sulla griglia del tick {spec_ricerca.tick} (non corretti)", bool(griglia.all()),
               _esempi(ts[~griglia], oscura_dal_ns=oscura))
    pos = np.searchsorted(E, ts)
    dentro = (pos < E.size) & (E[np.clip(pos, 0, E.size - 1)] == ts)
    i_fuori = np.flatnonzero(~dentro)
    posizione = _posizione_fuori(_griglia_di_bordo(cal, E, d1) if i_fuori.size else E, ts[i_fuori])
    dichiarata = [eccezioni.fuori_sessione.get(int(t)) for t in ts[i_fuori]]
    non_spiegate = np.array([ts[i] for i, d in zip(i_fuori, dichiarata) if d is None], dtype=np.int64)
    altrove = np.array([ts[i] for i, p_ in zip(i_fuori, posizione) if p_ == "altrove"], dtype=np.int64)
    _controllo(controlli, "nessuna barra dentro una chiusura (né sul suo bordo senza sigillo)",
               altrove.size == 0 and (raccogli or non_spiegate.size == 0),
               f"{i_fuori.size} barre fuori dai minuti aperti, {non_spiegate.size} non sigillate, {altrove.size} dentro "
               f"una chiusura: {_esempi(non_spiegate if non_spiegate.size else altrove)}")
    discordi = [_ts_iso(ts[i]) for i, d, p_ in zip(i_fuori, dichiarata, posizione) if d is not None and d != p_]
    _controllo(controlli, "posizione delle barre fuori sessione uguale a quella sigillata", not discordi,
               f"discordi: {discordi[:10]}")
    escluse = []
    for i, p_, d in zip(i_fuori, posizione, dichiarata):
        voce = {"ts_utc": _ts_iso(ts[i]), "posizione": str(p_), "volume": int(vol[i]), "open": float(o[i]),
                "close": float(c[i]), "sigillata": d is not None}
        escluse.append(_oscura(voce, CAMPI_PREZZO_FUORI_SESSIONE) if oscura is not None and int(ts[i]) >= oscura else voce)
    if i_fuori.size:
        ts, o, h, lo_, c, vol, inst, lab, pos = (x[dentro] for x in (ts, o, h, lo_, c, vol, inst, lab, pos))
    _controllo(controlli, "etichetta dell'orologio uguale a quella del calendario", bool(np.all(E_lab[pos] == lab)),
               _esempi(ts[E_lab[pos] != lab]))
    atteso_inst = ricerca.contratto_del_giorno(F.giorni_utc(ts))
    _controllo(controlli, f"contratto uguale al continuo {ricerca.simbolo} del giorno UTC", bool(np.all(inst == atteso_inst)),
               _esempi(ts[inst != atteso_inst]))
    senza_codice = sorted({int(x) for x in np.unique(inst)} - set(codici))
    _controllo(controlli, "codice leggibile per ogni contratto", not senza_codice, f"senza codice: {senza_codice}")

    # buchi fra barre vere consecutive, contati sulla griglia dei minuti aperti
    tot = np.diff(ts) // NS_MIN - 1
    aperti = np.diff(pos) - 1
    chiusi = tot - aperti
    giorni_speciali = np.array(sorted(np.datetime64(d, "D") for d in cal.speciali), dtype="datetime64[D]")
    in_speciale = np.isin(lab[:-1], giorni_speciali)   # chiusi == 0 implica stessa sessione: basta l'etichetta della prima
    riempi = (chiusi == 0) & (aperti >= 1) & (aperti < par.buco_max_min) & ~in_speciale
    classe = np.where(riempi, "riempito", np.where(
        aperti == 0, "pausa_dichiarata", np.where(
            chiusi > 0, "misto", np.where(aperti < par.buco_max_min, "giorno_speciale", "buco_lungo"))))
    i_r = np.flatnonzero(riempi)
    n_r = aperti[i_r]
    tot_r = int(n_r.sum())
    off = np.arange(tot_r) - np.repeat(np.cumsum(n_r) - n_r, n_r)
    pos_r = np.repeat(pos[i_r] + 1, n_r) + off
    ts_r = E[pos_r]
    src_r = np.repeat(i_r, n_r)

    righe_ts = np.concatenate([ts, ts_r])
    riempito = np.concatenate([np.zeros(ts.size, bool), np.ones(tot_r, bool)])
    src = np.concatenate([np.arange(ts.size), src_r])
    ordine = np.argsort(righe_ts, kind="stable")
    righe_ts, riempito, src = righe_ts[ordine], riempito[ordine], src[ordine]
    R_o = np.where(riempito, c[src], o[src])
    R_h = np.where(riempito, c[src], h[src])
    R_l = np.where(riempito, c[src], lo_[src])
    R_c = c[src]
    R_v = np.where(riempito, 0, vol[src]).astype(np.int64)
    R_inst = inst[src]
    R_lab = E_lab[np.searchsorted(E, righe_ts)]
    n = righe_ts.size

    # roll, pause e correzioni cumulate ancorate alla prima riga
    roll = np.zeros(n, bool)
    roll[1:] = R_inst[1:] != R_inst[:-1]
    dopo_pausa = np.ones(n, bool)
    dopo_pausa[1:] = np.diff(righe_ts) > NS_MIN
    salto = np.zeros(n)
    salto[1:] = np.log(R_c[:-1]) - np.log(R_o[1:])
    agg_roll = np.cumsum(np.where(roll, salto, 0.0))
    agg_pausa = np.cumsum(np.where(roll | dopo_pausa, salto, 0.0))
    agg_roll[0] = 0.0
    agg_pausa[0] = 0.0
    locali = cal.locali(righe_ts)
    min_sessione = ((locali - cal.apertura_regolare_ns(R_lab)) // np.timedelta64(1, "m")).astype(np.int64)
    sessioni_lunghe = _limite_minuto_sessione(cal, R_lab)
    if sessioni_lunghe is not None:   # sessioni di più giorni (regime continuo): 0 - durata della sessione; la colonna è int16
        limite_min, sotto_regime = sessioni_lunghe
        _controllo(controlli, "minuto di sessione nell'intervallo 0-1439 (sotto un regime continuo: 0 - durata della "
                              "sessione) e in un int16",
                   bool(np.all((min_sessione >= 0) & (min_sessione < limite_min))
                        and int(min_sessione.max()) <= np.iinfo(np.int16).max),
                   f"min {int(min_sessione.min())}, max {int(min_sessione.max())}; {int(sotto_regime.sum())} righe sotto "
                   f"il regime continuo, durata massima di una sessione {int(limite_min[sotto_regime].max())} minuti")
    else:
        _controllo(controlli, "minuto di sessione nell'intervallo 0-1439",
                   bool(np.all((min_sessione >= 0) & (min_sessione < 1440))),
                   f"min {int(min_sessione.min())}, max {int(min_sessione.max())}")

    # salti assurdi: solo barre vere, scala = media dei true range delle N barre vere precedenti nella finestra
    lcv, lhv, llv = np.log(c), np.log(h), np.log(lo_)
    contiguo = np.zeros(ts.size, bool)
    contiguo[1:] = ((tot == 0) | riempi) & (inst[1:] == inst[:-1])
    prec = np.r_[np.nan, lcv[:-1]]
    tr = np.where(contiguo, np.maximum(lhv, prec) - np.minimum(llv, prec), lhv - llv)
    N = par.salto_barre_atr
    scala = scala_salti(tr, N)
    q1 = np.where(contiguo, np.abs(lcv - prec), 0.0)
    q2 = lhv - llv
    controllabile = np.isfinite(scala) & (scala > 0)
    salti = controllabile & ((q1 > par.salto_k_atr * scala) | (q2 > par.salto_k_atr * scala))
    non_spiegati = np.array([t for t in ts[salti] if int(t) not in eccezioni.salti], dtype=np.int64)
    dopo_chiusura = np.zeros(ts.size, bool)
    dopo_chiusura[1:] = chiusi > 0          # il buco prima della barra tocca una chiusura dichiarata: riapertura
    dopo_chiusura[0] = True
    elenco_salti = []
    for j in np.flatnonzero(salti):
        voce = {"ts_utc": _ts_iso(ts[j]), "rendimento_su_scala": round(float(q1[j] / scala[j]), 2),
                "range_su_scala": round(float(q2[j] / scala[j]), 2), "open": float(o[j]), "high": float(h[j]),
                "low": float(lo_[j]), "close": float(c[j]), "volume": int(vol[j]),
                "close_precedente": float(c[j - 1]) if j > 0 else None,
                "scala_bp": round(float(scala[j] * 1e4), 3), "contiguo": bool(contiguo[j]),
                "dopo_una_chiusura": bool(dopo_chiusura[j]), "spiegato": int(ts[j]) in eccezioni.salti}
        elenco_salti.append(_oscura(voce, CAMPI_PREZZO_SALTO) if oscura is not None and int(ts[j]) >= oscura else voce)
    _controllo(controlli, f"nessun salto oltre {par.salto_k_atr:g}×ATR({N}) non spiegato",
               raccogli or non_spiegati.size == 0,
               f"{int(salti.sum())} salti oltre soglia, {non_spiegati.size} non spiegati: "
               f"{_esempi(non_spiegati, oscura_dal_ns=oscura)}")

    # quote del contratto negoziato: l'ultima campionata entro la chiusura della barra (t + 1 minuto)
    if negoziato is not None:
        _controllo(controlli, "quote ordinate e senza duplicati", bool(np.all(np.diff(quote.ts) > 0)),
                   f"{quote.ts.size} quote")
        qts, qbid, qask, qinst = quote.ts, quote.bid, quote.ask, quote.inst
        if fino_ns is not None:
            keep = qts <= fino_ns
            qts, qbid, qask, qinst = qts[keep], qbid[keep], qask[keep], qinst[keep]
        atteso_q = negoziato.contratto_del_giorno(F.giorni_utc(qts))
        _controllo(controlli, f"quote sul continuo {negoziato.simbolo} del giorno UTC",
                   bool(np.all(qinst == atteso_q)), _esempi(qts[qinst != atteso_q]))
    else:  # mercato senza contratto negoziato (solo incrociato): nessuna quota
        qts = np.zeros(0, np.int64)
    if qts.size:
        j = np.searchsorted(qts, righe_ts + NS_MIN, side="right") - 1
        ha_q = j >= 0
        jj = np.clip(j, 0, None)
        if quote.assenti:      # periodi dichiarati senza quote (segmenti «assente»): l'ultima quota di prima non si presta
            ha_q = ha_q & ~_senza_quota_per_assenza(righe_ts, qts[jj], quote.assenti)
        Q_bid = np.where(ha_q, qbid[jj], np.nan)
        Q_ask = np.where(ha_q, qask[jj], np.nan)
        Q_inst = np.where(ha_q, qinst[jj], -1).astype(np.int64)
        Q_eta = np.where(ha_q, (righe_ts + NS_MIN - qts[jj]) // 1_000_000_000, -1).astype(np.int64)
    else:  # nessun contratto negoziato, o non esisteva ancora (es. MES prima del 05/05/2019): niente quote (D7)
        ha_q = np.zeros(n, bool)
        Q_bid, Q_ask = np.full(n, np.nan), np.full(n, np.nan)
        Q_inst, Q_eta = np.full(n, -1, np.int64), np.full(n, -1, np.int64)
    Q_cod, misura_roll = np.full(n, "", dtype=object), None
    if seconda is not None:
        Q_bid, Q_ask, Q_inst, Q_eta, ha_q, Q_cod, misura_roll = _seconda_fonte(
            controlli, seconda, negoziato, righe_ts, fino_ns, Q_bid, Q_ask, Q_inst, Q_eta, ha_q)
    if spec_negoziato is None:  # nessun contratto negoziato: nessuna quota, ogni controllo è falso
        ok_ordine = ok_griglia = ok_banda = ok_spread = ok_eta = np.zeros(n, bool)
    else:
        tick_n = spec_negoziato.tick
        with np.errstate(invalid="ignore"):
            ok_ordine = ha_q & (Q_bid > 0) & (Q_ask > Q_bid)
            ok_griglia = ha_q & _sulla_griglia(np.nan_to_num(Q_bid), tick_n, par.tolleranza_griglia) & \
                _sulla_griglia(np.nan_to_num(Q_ask), tick_n, par.tolleranza_griglia)
            mid = (Q_bid + Q_ask) / 2
            ok_banda = ha_q & (mid >= spec_negoziato.banda[0]) & (mid <= spec_negoziato.banda[1])
            ok_spread = ha_q & ((Q_ask - Q_bid) <= par.spread_max_tick * tick_n * (1 + par.tolleranza_griglia))
            ok_eta = ha_q & (Q_eta <= par.quote_eta_max_min * 60)

    # sessioni: minuti attesi, veri, riempiti, mancanti, vuoti iniziali e finali
    sess = sorted(attesi)
    sess_d = np.array([np.datetime64(s, "D") for s in sess])
    E_first = {s: int(np.searchsorted(E_lab, np.datetime64(s, "D"), side="left")) for s in sess}
    E_last = {s: int(np.searchsorted(E_lab, np.datetime64(s, "D"), side="right")) - 1 for s in sess}
    righe_sess = []
    vuote, estreme = [], []
    ultima_parziale = None
    if fino_ns is not None and ts.size:
        ultima_parziale = pd.Timestamp(lab[-1]).date()
    for s, sd in zip(sess, sess_d):
        m = lab == sd
        vere = int(m.sum())
        riemp = int(((R_lab == sd) & riempito).sum())
        if fino_ns is not None and ultima_parziale is not None and s > ultima_parziale:
            continue
        if vere == 0:
            vuote.append(s)
            righe_sess.append((s, attesi[s], 0, 0, attesi[s], None, None, None, None, s in cal.speciali))
            continue
        pv = pos[m]
        v_ini = int(pv[0] - E_first[s])
        v_fin = int(E_last[s] - pv[-1])
        if s != ultima_parziale and (v_ini > par.vuoto_estremo_min or v_fin > par.vuoto_estremo_min):
            estreme.append((s, v_ini, v_fin))
        righe_sess.append((s, attesi[s], vere, riemp, attesi[s] - vere - riemp, int(ts[m][0]), int(ts[m][-1]),
                           v_ini, v_fin, s in cal.speciali))
    vuote_ns = [s for s in vuote if s not in eccezioni.sessioni]
    estreme_ns = [x for x in estreme if x[0] not in eccezioni.sessioni]
    _controllo(controlli, "nessuna sessione aperta senza dati (salvo eccezioni sigillate)", raccogli or not vuote_ns,
               f"sessioni vuote: {vuote_ns}")
    _controllo(controlli, f"nessun vuoto iniziale o finale oltre {par.vuoto_estremo_min} minuti (salvo eccezioni)",
               raccogli or not estreme_ns, f"(sessione, vuoto iniziale, vuoto finale): {estreme_ns}")
    righe_tot = int(sum(r[2] + r[3] for r in righe_sess))
    _controllo(controlli, "conti per sessione = righe", righe_tot == n, f"{righe_tot} contro {n}")

    # tabelle d'uscita
    codice = np.array([codici[int(x)] for x in R_inst], dtype=object)
    minuto = pa.table({
        "ts": pa.array(righe_ts.astype("datetime64[ns]"), pa.timestamp("ns", tz="UTC")),
        "open": pa.array(R_o, pa.float64()), "high": pa.array(R_h, pa.float64()),
        "low": pa.array(R_l, pa.float64()), "close": pa.array(R_c, pa.float64()),
        "volume": pa.array(R_v, pa.int64()), "instrument_id": pa.array(R_inst, pa.int64()),
        "contratto": pa.array(codice, pa.string()).dictionary_encode(),
        "riempito": pa.array(riempito), "roll": pa.array(roll), "dopo_pausa": pa.array(dopo_pausa),
        "agg_roll": pa.array(agg_roll, pa.float64()), "agg_pausa": pa.array(agg_pausa, pa.float64()),
        "sessione": pa.array(R_lab.astype("datetime64[D]"), pa.date32()),
        "min_sessione": pa.array(min_sessione.astype(np.int16), pa.int16()),
        "q_bid": pa.array(Q_bid, pa.float64()), "q_ask": pa.array(Q_ask, pa.float64()),
        "q_instrument_id": pa.array(Q_inst, pa.int64()), "q_eta_s": pa.array(Q_eta, pa.int64()),
        "q_ok_ordine": pa.array(ok_ordine), "q_ok_griglia": pa.array(ok_griglia), "q_ok_banda": pa.array(ok_banda),
        "q_ok_spread": pa.array(ok_spread), "q_ok_eta": pa.array(ok_eta),
        "q_contratto": pa.array(Q_cod, pa.string()).dictionary_encode()})
    k = np.flatnonzero(tot > 0)
    buchi = pa.table({
        "dopo_barra": pa.array(ts[:-1][k].astype("datetime64[ns]"), pa.timestamp("ns", tz="UTC")),
        "prima_della_barra": pa.array(ts[1:][k].astype("datetime64[ns]"), pa.timestamp("ns", tz="UTC")),
        "minuti_mancanti": pa.array(tot[k], pa.int64()), "minuti_aperti": pa.array(aperti[k], pa.int64()),
        "minuti_chiusi": pa.array(chiusi[k], pa.int64()), "classe": pa.array(classe[k].astype(object), pa.string()),
        "sessione_prima": pa.array(lab[:-1][k], pa.date32()), "sessione_dopo": pa.array(lab[1:][k], pa.date32())})
    sessioni = pa.table({
        "sessione": pa.array([r[0] for r in righe_sess], pa.date32()),
        "minuti_attesi": pa.array([r[1] for r in righe_sess], pa.int64()),
        "barre_vere": pa.array([r[2] for r in righe_sess], pa.int64()),
        "minuti_riempiti": pa.array([r[3] for r in righe_sess], pa.int64()),
        "minuti_mancanti": pa.array([r[4] for r in righe_sess], pa.int64()),
        "prima_barra": pa.array([r[5] for r in righe_sess], pa.int64()).cast(pa.timestamp("ns", tz="UTC")),
        "ultima_barra": pa.array([r[6] for r in righe_sess], pa.int64()).cast(pa.timestamp("ns", tz="UTC")),
        "vuoto_iniziale_min": pa.array([r[7] for r in righe_sess], pa.int64()),
        "vuoto_finale_min": pa.array([r[8] for r in righe_sess], pa.int64()),
        "giorno_speciale": pa.array([r[9] for r in righe_sess], pa.bool_())})

    # misure per il manifesto
    rolls = []
    for i in np.flatnonzero(roll):
        voce = {"ts_utc": _ts_iso(righe_ts[i]), "da": codici[int(R_inst[i - 1])], "a": codici[int(R_inst[i])],
                "salto_log": float(salto[i]), "dopo_pausa": bool(dopo_pausa[i])}
        rolls.append(_oscura(voce, CAMPI_PREZZO_ROLL) if oscura is not None and int(righe_ts[i]) >= oscura else voce)
    cambi_neg = [{"data_utc": str(x)} for x in (negoziato.inizio if negoziato is not None else [])
                 if np.datetime64(d0 - dt.timedelta(days=1), "D") <= x <= np.datetime64(d1, "D")]
    cambi_ric = [{"data_utc": str(x)} for x in ricerca.inizio
                 if np.datetime64(d0 - dt.timedelta(days=1), "D") <= x <= np.datetime64(d1, "D")]
    classi = {cl: {"buchi": int((classe[k] == cl).sum()), "minuti": int(tot[k][classe[k] == cl].sum())}
              for cl in ("riempito", "pausa_dichiarata", "giorno_speciale", "buco_lungo", "misto")}
    anni = pd.DatetimeIndex(righe_ts.astype("datetime64[ns]")).year
    quota_anno = {int(y): {"righe": int((anni == y).sum()), "riempite": int(((anni == y) & riempito).sum()),
                           "quota_riempita": round(float(((anni == y) & riempito).sum() / max(1, (anni == y).sum())), 6)}
                  for y in np.unique(anni)}
    anticipo = {}
    if anticipi_righe:
        for nome, L in anticipi_righe.items():
            L = int(L)
            if n > L:
                span = (righe_ts[L:] - righe_ts[:-L]) // NS_MIN
                anticipo[nome] = {"righe": L, "minuti_massimi": int(span.max()),
                                  "minuti_p99": int(np.percentile(span, 99)), "minuti_mediana": int(np.median(span))}
    misure = {
        "righe": int(n), "barre_vere": int(ts.size), "minuti_riempiti": int(tot_r),
        "quota_riempita": round(tot_r / n, 6) if n else None, "per_anno": quota_anno,
        "buchi_per_classe": classi, "roll": rolls, "righe_dopo_pausa": int(dopo_pausa.sum()),
        "cambi_continuo_ricerca_utc": cambi_ric, "cambi_continuo_negoziato_utc": cambi_neg,
        "salti": {"controllati": int(controllabile.sum()), "non_controllati_inizio_finestra": int((~controllabile).sum()),
                  "oltre_soglia": elenco_salti},
        "barre_fuori_sessione_escluse": escluse,
        "quote": {"contratto_negoziato": negoziato.simbolo if negoziato is not None else None,
                  "righe_con_quota": int(ha_q.sum()), "ok_ordine": int(ok_ordine.sum()), "ok_griglia": int(ok_griglia.sum()),
                  "ok_banda": int(ok_banda.sum()), "ok_spread": int(ok_spread.sum()), "ok_eta": int(ok_eta.sum()),
                  "tutti_ok": int((ok_ordine & ok_griglia & ok_banda & ok_spread & ok_eta).sum()),
                  "eta_s_mediana": int(np.median(Q_eta[ha_q])) if ha_q.any() else None,
                  "eta_s_massima": int(Q_eta[ha_q].max()) if ha_q.any() else None,
                  "contratti": {str(int(x)): int((Q_inst == x).sum()) for x in np.unique(Q_inst)},
                  "seconda_fonte_ai_roll": misura_roll},
        "sessioni": {"numero": len(righe_sess), "vuote_spiegate": [str(s) for s in vuote if s in eccezioni.sessioni],
                     "estreme_spiegate": [str(x[0]) for x in estreme if x[0] in eccezioni.sessioni],
                     "fuori_norma": [{"sessione": str(x[0]), "vuoto_iniziale_min": x[1], "vuoto_finale_min": x[2],
                                      "spiegata": x[0] in eccezioni.sessioni} for x in estreme]
                     + [{"sessione": str(x), "vuota": True, "spiegata": x in eccezioni.sessioni} for x in vuote]},
        "anticipo_dei_bersagli_in_minuti": anticipo,
        "oscuramento": None if oscura is None else {
            "dal_utc": _ts_iso(oscura), "dal_ns": int(oscura), "righe_dal_istante": int(np.count_nonzero(righe_ts >= oscura)),
            "salti_oscurati": sum(1 for v in elenco_salti if v.get("prezzi_oscurati")),
            "roll_oscurati": sum(1 for v in rolls if v.get("prezzi_oscurati")),
            "barre_fuori_sessione_oscurate": sum(1 for v in escluse if v.get("prezzi_oscurati"))},
    }
    return Risultato(minuto=minuto, buchi=buchi, sessioni=sessioni, misure=misure, controlli=controlli)


def a_parquet(tab: pa.Table) -> bytes:
    """Serializza in parquet in memoria con impostazioni fisse (stesso input → stessi byte).

    Un row group per mese di sessione quando la tabella ha la colonna ``sessione``, così le letture per periodo non
    devono caricare tutto; altrimenti un row group solo.
    """
    buf = pa.BufferOutputStream()
    with pq.ParquetWriter(buf, tab.schema, compression="snappy", use_dictionary=True, write_statistics=True) as w:
        if "sessione" in tab.column_names and tab.num_rows:
            giorni = tab.column("sessione").cast(pa.int32()).to_numpy().astype("datetime64[D]")
            mesi = giorni.astype("datetime64[M]").astype(np.int64)
            tagli = np.flatnonzero(np.diff(mesi)) + 1
            for a, b in zip(np.r_[0, tagli], np.r_[tagli, tab.num_rows]):
                w.write_table(tab.slice(int(a), int(b - a)), row_group_size=int(b - a))
        else:
            w.write_table(tab, row_group_size=max(1, tab.num_rows))
    return buf.getvalue().to_pybytes()


@dataclass
class Ingressi:
    """Tutto ciò che lo step legge, già controllato, per un asset e una finestra."""

    cfg: Config
    par: Parametri
    cal: Calendario
    d0: dt.date
    d1: dt.date
    barre: F.Barre
    quote: F.Quote | None
    ricerca: F.Continuo
    negoziato: F.Continuo | None
    codici: dict[int, str]
    spec_ricerca: Specifiche
    spec_negoziato: Specifiche | None
    eccezioni: Eccezioni
    anticipi: dict[str, int] | None
    fonti: list[dict]
    taglio: int
    seconda: SecondaFonte | None


def prepara(asset: str, d0: dt.date, d1: dt.date) -> Ingressi:
    """Carica config sigillate, calendario, specifiche e fonti della finestra d0…d1.

    Ogni sorgente è un file unico o una lista di segmenti (``fonti.py``): lo step non lo distingue, e il manifesto
    elenca ogni file letto con il suo sha (uno per segmento, per le sorgenti a segmenti)."""
    cfg = carica(asset)
    verifica_assenze_e_quote_roll(cfg.attivo["negoziato"])
    par = Parametri.da_config(cfg)
    cal = Calendario.da_config(cfg.calendario, cfg.attivo["calendario"]["gruppo"])
    taglio = T.taglio_ns(cfg.comune["taglio_utc"])
    E, _lab, _att = cal.griglia(d0, d1)
    if E.size == 0:
        raise ConfigError(f"nessun minuto aperto fra {d0} e {d1}")
    giorno_ns = 86_400 * 1_000_000_000
    if int(E[-1]) + NS_MIN > taglio:
        raise T.TaglioViolato(f"la finestra {d0} → {d1} arriva oltre il taglio")
    da = int(E[0]) - GIORNI_LETTURA * giorno_ns
    a = min(int(E[-1]) + NS_MIN + GIORNI_LETTURA * giorno_ns, taglio)
    da_quote, a_quote = int(E[0]) - 10 * NS_MIN, a + NS_MIN
    barre, f_barre = F.leggi_barre(cfg, da, a, taglio)
    ricerca, f_ricerca = F.continuo_ricerca(cfg, da, a)
    fonti = [*f_barre, *f_ricerca]
    nodo_neg = cfg.attivo["negoziato"]
    if nodo_neg is None:  # mercato usato solo come incrociato: dichiarato nella sua config
        quote, negoziato, spec_negoziato = None, None, None
    else:
        quote, f_quote = F.leggi_quote(cfg, da_quote, a_quote, taglio)
        negoziato, f_negoziato = F.continuo_negoziato(cfg, da_quote, a_quote)
        spec_negoziato = specifiche(cfg, nodo_neg["voce_costi"])
        fonti += [*f_quote, *f_negoziato]
    seconda = None
    if nodo_neg is not None and nodo_neg["quote_roll"] is not None:   # seconda fonte ai roll, dichiarata in config
        nodo_roll = nodo_neg["quote_roll"]
        finestre, f_roll = F.leggi_quote_roll(nodo_roll, da_quote, a_quote, taglio)
        codici_v0, f_simb = F.codici_continuo(nodo_roll["simbologia_v0"], negoziato, da_quote, a_quote)
        contratti = N.calendario_negoziato(nodo_neg["contratto_negoziato"], nodo_neg["radice"], cal, d0, d1)
        seconda = SecondaFonte(finestre=finestre, codici_v0=codici_v0, contratti=contratti)
        fonti += f_roll + f_simb
    nodo_simboli = cfg.attivo["ricerca"]["simboli"]
    if nodo_simboli is None:  # nessuna mappa dei codici per questo mercato (allegato §5.3): codice = instrument_id
        codici = {int(i): f"id{int(i)}" for i in ricerca.inst}
        fonti.append({"ruolo": "codici_contratti", "percorso": None, "sha256": None,
                      "nota": "nessuna mappa dei codici: il codice è l'instrument_id del continuo"})
    else:
        codici, f_codici = F.codici_ricerca(cfg, da, a)
        fonti += f_codici
    anticipi_nodo = cfg.attivo["bersagli_anticipo"]["pivot_righe"]
    anticipi = dict(anticipi_nodo.dati) if isinstance(anticipi_nodo, Nodo) else None
    return Ingressi(cfg=cfg, par=par, cal=cal, d0=d0, d1=d1, barre=barre, quote=quote, ricerca=ricerca,
                    negoziato=negoziato, codici=codici,
                    spec_ricerca=specifiche(cfg, cfg.attivo["ricerca"]["voce_costi"]),
                    spec_negoziato=spec_negoziato,
                    eccezioni=Eccezioni.da_config(cfg.eccezioni), anticipi=anticipi, fonti=fonti, taglio=taglio,
                    seconda=seconda)


def calcola_da(ing: Ingressi, fino_ns: int | None = None, raccogli: bool = False) -> Risultato:
    """``calcola`` sugli ingressi preparati."""
    return calcola(ing.barre, ing.quote, ing.cal, ing.d0, ing.d1, ing.ricerca, ing.negoziato, ing.codici,
                   ing.spec_ricerca, ing.spec_negoziato, ing.eccezioni, ing.par, ing.anticipi, fino_ns, raccogli,
                   ing.seconda)


def nome_finestra(d0: dt.date, d1: dt.date) -> str:
    """«AAAA-MM» per un mese intero di etichette, altrimenti «inizio_fine»."""
    if d0.day == 1 and (d1 + dt.timedelta(days=1)).day == 1 and d0.month == d1.month and d0.year == d1.year:
        return f"{d0:%Y-%m}"
    return f"{d0}_{d1}"


def cartella_uscite(cfg: Config, asset: str, d0: dt.date, d1: dt.date, commit: str, prova: bool) -> Path:
    """storage/pipeline_pulita/<asset>/1_dati/<finestra>/<commit7 | prova>."""
    return (RADICE_REPO / cfg.comune["radice_uscite"] / asset / NOME_STEP / nome_finestra(d0, d1)
            / ("prova" if prova else commit[:7]))


def esegui(asset: str, d0: dt.date, d1: dt.date, prova: bool) -> Path:
    """Esegue lo step 1 e scrive uscite e manifesto. Uscite ufficiali solo con l'albero pulito e in una cartella nuova."""
    t0 = time.time()
    avvio = dt.datetime.now(dt.timezone.utc).isoformat()
    codice = versione_codice()
    if not prova and not codice["albero_pulito"]:
        raise ConfigError("albero non pulito: committare codice e config prima delle uscite ufficiali "
                          f"(modifiche: {codice['modifiche']}); per una prova usare --prova")
    ing = prepara(asset, d0, d1)
    cartella = cartella_uscite(ing.cfg, asset, d0, d1, codice["commit"], prova)
    if cartella.exists() and not prova:
        raise ConfigError(f"{cartella} esiste già: le uscite ufficiali non si sovrascrivono")
    try:
        ris = calcola_da(ing)
    except ControlloFallito as e:
        cartella.mkdir(parents=True, exist_ok=True)
        scrivi_json({"step": NOME_STEP, "asset": asset, "finestra": [str(d0), str(d1)], "esito": "fallito",
                     "errore": str(e), "codice": codice, "avviato_utc": avvio}, cartella / "FALLITO.json")
        raise
    uscite = {}
    T.verifica(ris.minuto.column("ts").cast(pa.int64()).to_numpy(), ing.taglio, "uscita minuto.parquet")
    for nome, tab in (("minuto.parquet", ris.minuto), ("buchi.parquet", ris.buchi), ("sessioni.parquet", ris.sessioni)):
        dati = a_parquet(tab)
        scrivi_bytes(dati, cartella / nome)
        uscite[nome] = {"sha256": sha256_bytes(dati), "righe": tab.num_rows, "byte": len(dati),
                        "colonne": {f.name: str(f.type) for f in tab.schema}}
    manifesto = {
        "step": NOME_STEP, "asset": asset, "finestra": {"da": str(d0), "a": str(d1), "nome": nome_finestra(d0, d1)},
        "esito": "passa", "avviato_utc": avvio, "durata_s": round(time.time() - t0, 2),
        "picco_memoria_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "prova": prova, "codice": codice, "ambiente": ambiente(),
        "config": {k: str(p) for k, p in ing.cfg.file_letti.items()},
        "parametri": vars(ing.par), "taglio_utc": ing.cfg.comune["taglio_utc"],
        "contratti": {"ricerca": ing.cfg.attivo["ricerca"]["voce_costi"],
                      "negoziato": ing.spec_negoziato.voce if ing.spec_negoziato is not None else None,
                      "specifiche_lette": {"ricerca": vars(ing.spec_ricerca),
                                           "negoziato": vars(ing.spec_negoziato) if ing.spec_negoziato else None},
                      "nota": "da COSTI_IBKR.json solo tick e prezzo_plausibile; nessuna tariffa, nessun costo (D7)"},
        "fonti": ing.fonti, "uscite": uscite, "misure": misure_per_il_disco(ris.misure), "controlli": ris.controlli,
    }
    scrivi_json(manifesto, cartella / "manifest.json")
    LOG.info("step 1 %s %s → %s: %d righe, %.1f s", asset, nome_finestra(d0, d1), cartella, ris.minuto.num_rows,
             time.time() - t0)
    return cartella
