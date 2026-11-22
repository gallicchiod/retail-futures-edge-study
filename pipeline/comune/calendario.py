"""Calendario di sessione dichiarato in config (decisione D5), senza librerie esterne.

Etichetta di sessione = data di negoziazione = (ora locale della borsa + (24 h − apertura)).data(), calcolata
sull'orologio locale «da parete». Mai sommare un intervallo assoluto a un istante con fuso: è l'errore di ora legale di
``DEF/common.py:212``, che nelle domeniche di marzo spezzava la sessione e faceva leggere il lunedì alla domenica.

Una sessione regolare va dall'apertura del giorno prima alla chiusura del giorno stesso (CME: 17:00 → 16:00 CT). I
giorni speciali (festivi, chiusure anticipate) e le pause programmate per periodo stanno in config con la loro fonte.
Fuori dalla copertura dichiarata lo step si ferma: un festivo non dichiarato non deve passare in silenzio.

Regime continuo (7 giorni su 7), facoltativo
--------------------------------------------
Dal venerdì 29/05/2026 alle 16:00 CT i future cripto CME trattano in continuo: una pausa breve nei giorni feriali, una
manutenzione settimanale il sabato, le contrattazioni del fine settimana e dei festivi con la data di negoziazione del
giorno lavorativo dopo, cambio di data alle 16:00 CT. Un gruppo lo dichiara con la chiave ``regimi`` (un elenco, ordinato
per ``dal`` crescente); senza la chiave il calendario è quello di sempre, identico al bit. Ogni chiave del regime è
obbligatoria (nessun valore di ripiego) e una chiave sconosciuta è un errore; ``nota`` è facoltativa. Gli orari dei
regimi sono a larghezza fissa: ``dal`` «AAAA-MM-GG HH:MM»; ``cambio_data``, ``inizio`` e ``fine`` «HH:MM», due cifre per
campo («6:5» e «2026-5-29 16:00» sono errori); le chiavi del calendario di prima (apertura, chiusura, pause con le date,
voci speciali) si leggono come sempre. Gli orari qui sotto sono segnaposto: quelli veri vengono dalle fonti e si
scrivono solo in config::

    "regimi": [{"dal": "2026-05-29 16:00", "tipo": "continuo", "cambio_data": "16:00",
                "pause_giornaliere": [{"giorni": [0, 1, 2, 3, 4], "inizio": "HH:MM", "fine": "HH:MM"}],
                "manutenzioni": [{"giorno_settimana": 5, "inizio": "HH:MM", "fine": "HH:MM"}],
                "fonte": "..."}]

* ``dal``: istante locale (orologio da parete) da cui vale il regime. Deve coincidere con il cambio di data, cadere in un
  giorno lavorativo dichiarato dentro la copertura, e la chiusura regolare del calendario non può essere dopo il cambio
  di data: così la sessione di quel giorno è l'ultima del calendario vecchio e la sessione dopo è la prima del regime,
  senza minuti sovrapposti né spezzati. Prima di ``dal`` tutto è come prima.
* Etichetta di un istante locale L ≥ ``dal`` = primo giorno lavorativo (giorno di negoziazione non festivo dichiarato)
  ≥ data(L + (24 h − ``cambio_data``)). Sabato, domenica e festivi non hanno una sessione: le loro contrattazioni
  portano la data del giorno lavorativo dopo.
* Sessione del giorno lavorativo D = [``cambio_data`` del giorno lavorativo prima, ``cambio_data`` di D), meno le pause
  giornaliere e le manutenzioni. Una finestra comincia nel giorno della settimana indicato (0 = lunedì) all'ora
  ``inizio``, in orologio locale, e finisce all'ora ``fine`` dello stesso giorno, o del giorno dopo se ``fine`` è
  prima di ``inizio`` (``fine`` uguale a ``inizio`` non è ammessa). Le pause valgono anche nei festivi che cadono in
  un giorno feriale: sono finestre di calendario, non di sessione.
* Le voci ``speciali`` valgono ancora e sostituiscono la sessione del loro giorno (anche dalle finestre del regime): la
  voce dice per intero quali minuti di quel giorno sono aperti (per esempio la manutenzione più lunga del primo giorno,
  o un'interruzione programmata dentro la sessione). Dopo ``dal`` ogni suo intervallo si valida con la regola d'etichetta
  del regime. Un festivo si dichiara con ``festivo: true`` e intervalli vuoti, e questo vuol dire soltanto che il giorno
  non è lavorativo e non ha una sessione sua: la borsa NON si chiude, i suoi minuti restano aperti dentro la sessione del
  giorno lavorativo dopo (una voce ``festivo: true`` con intervalli non torna con la regola d'etichetta). Una chiusura vera
  dentro un festivo si scrive come voce speciale sulla sessione del giorno lavorativo dopo, con i minuti aperti per intero.
* Più regimi: ognuno vale dal suo ``dal`` fino al successivo; devono avere lo stesso ``cambio_data`` (l'etichetta è la
  stessa), cambiano pause e manutenzioni. Il primo regime presuppone l'elenco dei festivi completo da ``dal`` in poi
  (le etichette dipendono dai festivi, che si dichiarano con una voce senza intervalli): ``lavorativo`` lo accetta
  anche se il gruppo non ha ``festivi_completi``.
* Le ``pause_programmate`` (forma con le date) valgono ancora e tagliano il giorno di calendario dell'etichetta, non i
  giorni del fine settimana che la sessione contiene.
* L'ora legale non entra nei conti: i confini sono orari locali, convertiti in UTC uno per uno (un confine in un'ora
  inesistente o ambigua è un errore). La sessione del lunedì attraversa la domenica del cambio d'ora e dura 71 o 73 ore.
* Una sessione non dura più 1 440 minuti: il lunedì 72 ore (4 320 minuti, ± 60 al cambio d'ora), dopo un festivo 96 ore
  o più. Chi la assume di un giorno solo (per esempio il «minuto di sessione 0-1439» dello step 1) va adeguato;
  ``apertura_regolare_ns`` dà il cambio di data nominale della sessione, in orologio da parete: non il primo minuto
  aperto, che sotto il regime continuo è 16:02 (16:30 il 01/06/2026, voce della manutenzione estesa).
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from pipeline.comune.config import ConfigError, Nodo

NS_MIN = 60_000_000_000
UTC = dt.timezone.utc
TIPO_CONTINUO = "continuo"
MAX_GIORNI_CHIUSI = 31  # giorni di fila senza un giorno lavorativo oltre i quali il calendario è incoerente
_RE_ORA_FISSA = re.compile(r"([01][0-9]|2[0-3]):([0-5][0-9])")
_RE_ISTANTE_FISSO = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2}) ([01][0-9]|2[0-3]):([0-5][0-9])")


def _ora(testo: str) -> dt.time:
    """«HH:MM» → time; errore duro se il formato non è quello."""
    try:
        return dt.datetime.strptime(testo, "%H:%M").time()
    except ValueError as e:
        raise ConfigError(f"orario non valido: «{testo}»") from e


def _ora_fissa(testo: str, percorso: str) -> dt.time:
    """«HH:MM» a larghezza fissa (due cifre ASCII per campo) → time: l'orario delle chiavi dei regimi.

    A differenza di ``_ora`` (che lascia a ``strptime`` il formato delle chiavi di prima: «6:5» passa) non accetta nessun
    altro modo di scrivere la stessa ora, né spazi o a capo attorno. ``percorso`` è la chiave, per il messaggio."""
    m = _RE_ORA_FISSA.fullmatch(testo)
    if m is None:
        raise ConfigError(f"{percorso}: orario non valido: «{testo}» (serve HH:MM, due cifre per campo, per esempio "
                          "06:05)")
    return dt.time(int(m.group(1)), int(m.group(2)))


def _data(testo: str) -> dt.date:
    """«AAAA-MM-GG» → date."""
    try:
        return dt.date.fromisoformat(testo)
    except ValueError as e:
        raise ConfigError(f"data non valida: «{testo}»") from e


def _istante_locale(testo: str) -> dt.datetime:
    """«AAAA-MM-GG HH:MM» → datetime locale senza fuso (orologio da parete)."""
    try:
        return dt.datetime.strptime(testo, "%Y-%m-%d %H:%M")
    except ValueError as e:
        raise ConfigError(f"istante non valido: «{testo}»") from e


def _istante_fisso(testo: str, percorso: str) -> dt.datetime:
    """«AAAA-MM-GG HH:MM» a larghezza fissa → datetime locale senza fuso: l'istante ``dal`` dei regimi.

    Come ``_ora_fissa``, solo la forma a larghezza fissa («2026-5-29 6:5» è un errore, come «2026-02-30 16:00»)."""
    m = _RE_ISTANTE_FISSO.fullmatch(testo)
    if m is None:
        raise ConfigError(f"{percorso}: istante non valido: «{testo}» (serve AAAA-MM-GG HH:MM, per esempio "
                          "2026-05-29 16:00)")
    try:
        return dt.datetime(*(int(x) for x in m.groups()))
    except ValueError as e:      # una data che non esiste (30 febbraio, mese 13, anno 0)
        raise ConfigError(f"{percorso}: istante non valido: «{testo}» (serve AAAA-MM-GG HH:MM con una data che esiste: "
                          f"{e})") from e


def _testo(valore: object, percorso: str) -> str:
    """Testo non vuoto di una config; qualunque altro valore è un errore."""
    if not isinstance(valore, str) or not valore.strip():
        raise ConfigError(f"{percorso}: atteso un testo non vuoto, trovato {valore!r}")
    return valore


def _intero(valore: object, percorso: str, minimo: int, massimo: int) -> int:
    """Intero di una config (mai un booleano) nell'intervallo [minimo, massimo]."""
    if isinstance(valore, bool) or not isinstance(valore, int) or not minimo <= valore <= massimo:
        raise ConfigError(f"{percorso}: atteso un intero fra {minimo} e {massimo}, trovato {valore!r}")
    return valore


def _elenco(valore: object, percorso: str) -> list:
    """Elenco di una config; qualunque altro valore è un errore."""
    if not isinstance(valore, list):
        raise ConfigError(f"{percorso}: atteso un elenco, trovato {type(valore).__name__}")
    return valore


def _oggetto(valore: object, percorso: str, ammesse: frozenset[str]) -> Nodo:
    """Oggetto di una config senza chiavi fuori dall'elenco: una chiave sconosciuta è un errore, mai ignorata."""
    if not isinstance(valore, dict):
        raise ConfigError(f"{percorso}: atteso un oggetto, trovato {type(valore).__name__}")
    ignote = sorted(set(valore) - ammesse)
    if ignote:
        raise ConfigError(f"{percorso}: chiavi sconosciute {ignote} (ammesse: {sorted(ammesse)})")
    return Nodo(valore, percorso)


def _taglia(base: list[tuple[dt.datetime, dt.datetime]], p0: dt.datetime,
            p1: dt.datetime) -> list[tuple[dt.datetime, dt.datetime]]:
    """Toglie la chiusura [p0, p1) da intervalli locali ordinati e semiaperti; non produce mai pezzi vuoti."""
    tagliati = []
    for a, b in base:
        if p1 <= a or p0 >= b:
            tagliati.append((a, b))
            continue
        if a < p0:
            tagliati.append((a, p0))
        if p1 < b:
            tagliati.append((p1, b))
    return tagliati


@dataclass(frozen=True)
class FinestraRicorrente:
    """Chiusura che si ripete ogni settimana sull'orologio locale da parete (pausa giornaliera o manutenzione).

    Comincia nei giorni della settimana ``giorni`` (0 = lunedì … 6 = domenica) all'ora ``inizio`` e finisce all'ora
    ``fine``: lo stesso giorno se ``fine`` > ``inizio``, il giorno dopo se ``fine`` < ``inizio``. Semiaperta [inizio, fine).
    """

    giorni: frozenset[int]
    inizio: dt.time
    fine: dt.time

    def occorrenze(self, primo: dt.date, ultimo: dt.date) -> list[tuple[dt.datetime, dt.datetime]]:
        """Occorrenze che COMINCIANO fra ``primo`` e ``ultimo`` (inclusi), in ordine di inizio."""
        out, giorno = [], primo
        while giorno <= ultimo:
            if giorno.weekday() in self.giorni:
                a = dt.datetime.combine(giorno, self.inizio)
                b = dt.datetime.combine(giorno, self.fine)
                out.append((a, b if b > a else b + dt.timedelta(days=1)))
            giorno += dt.timedelta(days=1)
        return out


def _finestra(voce: Nodo, giorni: frozenset[int]) -> FinestraRicorrente:
    """Finestra da una voce con ``inizio`` e ``fine`` («HH:MM» a larghezza fissa); la durata non può essere nulla."""
    inizio = _ora_fissa(_testo(voce["inizio"], f"{voce.percorso}.inizio"), f"{voce.percorso}.inizio")
    fine = _ora_fissa(_testo(voce["fine"], f"{voce.percorso}.fine"), f"{voce.percorso}.fine")
    if inizio == fine:
        raise ConfigError(f"{voce.percorso}: «inizio» e «fine» sono uguali ({inizio:%H:%M}): la finestra deve avere una "
                          "durata, e per finire il giorno dopo «fine» va scritta prima di «inizio»")
    return FinestraRicorrente(giorni=giorni, inizio=inizio, fine=fine)


_CHIAVI_REGIME = frozenset({"dal", "tipo", "cambio_data", "pause_giornaliere", "manutenzioni", "fonte", "nota"})


@dataclass(frozen=True)
class Regime:
    """Regime di negoziazione continua (7 giorni su 7) valido dall'istante locale ``dal`` in poi.

    ``cambio_data``: ora locale in cui cambia la data di negoziazione. ``pause_giornaliere`` e ``manutenzioni``:
    finestre chiuse ricorrenti. ``fonte``: da dove vengono gli orari.
    """

    dal: dt.datetime
    cambio_data: dt.time
    pause_giornaliere: tuple[FinestraRicorrente, ...]
    manutenzioni: tuple[FinestraRicorrente, ...]
    fonte: str

    @property
    def primo_giorno(self) -> dt.date:
        """Giorno lavorativo in cui comincia il regime: la sua sessione è l'ultima del calendario vecchio."""
        return self.dal.date()

    @property
    def spostamento(self) -> dt.timedelta:
        """24 h meno il cambio di data: sommato all'ora locale porta il cambio di data a mezzanotte."""
        return dt.timedelta(hours=24) - dt.timedelta(hours=self.cambio_data.hour, minutes=self.cambio_data.minute)

    @classmethod
    def da_config(cls, dati: object, percorso: str) -> "Regime":
        """Legge un regime: ogni chiave è obbligatoria (salvo «nota», informativa) e una chiave sconosciuta è un errore."""
        voce = _oggetto(dati, percorso, _CHIAVI_REGIME)
        if voce["tipo"] != TIPO_CONTINUO:
            raise ConfigError(f"{percorso}.tipo: «{voce['tipo']}» non gestito (solo «{TIPO_CONTINUO}»)")
        if "nota" in voce:
            _testo(voce["nota"], f"{percorso}.nota")
        dal = _istante_fisso(_testo(voce["dal"], f"{percorso}.dal"), f"{percorso}.dal")
        cambio = _ora_fissa(_testo(voce["cambio_data"], f"{percorso}.cambio_data"), f"{percorso}.cambio_data")
        pause = []
        for i, p in enumerate(_elenco(voce["pause_giornaliere"], f"{percorso}.pause_giornaliere")):
            nodo = _oggetto(p, f"{percorso}.pause_giornaliere[{i}]", frozenset({"giorni", "inizio", "fine"}))
            giorni = _elenco(nodo["giorni"], f"{nodo.percorso}.giorni")
            insieme = frozenset(_intero(x, f"{nodo.percorso}.giorni", 0, 6) for x in giorni)
            if not giorni or len(insieme) != len(giorni):
                raise ConfigError(f"{nodo.percorso}.giorni: elenco vuoto o con giorni ripetuti: {giorni}")
            pause.append(_finestra(nodo, insieme))
        manutenzioni = []
        for i, m in enumerate(_elenco(voce["manutenzioni"], f"{percorso}.manutenzioni")):
            nodo = _oggetto(m, f"{percorso}.manutenzioni[{i}]", frozenset({"giorno_settimana", "inizio", "fine"}))
            giorno = _intero(nodo["giorno_settimana"], f"{nodo.percorso}.giorno_settimana", 0, 6)
            manutenzioni.append(_finestra(nodo, frozenset({giorno})))
        return cls(dal=dal, cambio_data=cambio, pause_giornaliere=tuple(pause), manutenzioni=tuple(manutenzioni),
                   fonte=_testo(voce["fonte"], f"{percorso}.fonte"))


@dataclass(frozen=True)
class Calendario:
    """Calendario di un gruppo di prodotti. Gli intervalli sono locali, semiaperti [inizio, fine)."""

    fuso: ZoneInfo
    apertura: dt.time
    chiusura: dt.time
    giorni: frozenset[int]
    speciali: dict[dt.date, tuple[tuple[dt.datetime, dt.datetime], ...]]
    pause: tuple[tuple[dt.date, dt.date, dt.time, dt.time], ...]
    copertura: tuple[tuple[dt.date, dt.date], ...]
    festivi: frozenset[dt.date] = frozenset()
    festivi_completi: bool = False
    regimi: tuple[Regime, ...] = ()

    def __post_init__(self) -> None:
        """Coerenza dei regimi con il calendario; senza regimi non fa niente."""
        if not self.regimi:
            return
        if not self.giorni:
            raise ConfigError("regime continuo senza giorni di negoziazione: nessun giorno lavorativo")
        for i, r in enumerate(self.regimi):
            primo, dal = r.primo_giorno, f"{r.dal:%Y-%m-%d %H:%M}"
            if r.dal.time() != r.cambio_data:
                raise ConfigError(f"regime dal {dal}: «dal» deve cadere al cambio di data ({r.cambio_data:%H:%M}), "
                                  "altrimenti una sessione resterebbe spezzata fra due regole")
            if not self._e_lavorativo(primo):
                raise ConfigError(f"regime dal {dal}: il {primo} non è un giorno lavorativo dichiarato (fine settimana "
                                  "o festivo): la sessione che chiude al «dal» non esisterebbe")
            if not self._coperto(primo):
                raise ConfigError(f"regime dal {dal}: il {primo} è fuori dalla copertura del calendario")
            if i == 0:
                if self.chiusura > r.cambio_data:
                    raise ConfigError(f"regime dal {dal}: la chiusura regolare ({self.chiusura:%H:%M}) è dopo il cambio "
                                      f"di data ({r.cambio_data:%H:%M}): l'ultima sessione vecchia si sovrapporrebbe alla prima")
                continue
            prec = self.regimi[i - 1]
            if r.dal <= prec.dal:
                raise ConfigError(f"regime dal {dal}: i regimi vanno scritti per «dal» crescente (il precedente è dal "
                                  f"{prec.dal:%Y-%m-%d %H:%M})")
            if r.cambio_data != prec.cambio_data:
                raise ConfigError(f"regime dal {dal}: il cambio di data ({r.cambio_data:%H:%M}) differisce dal regime "
                                  f"precedente ({prec.cambio_data:%H:%M}): l'etichetta di sessione non sarebbe continua")

    @classmethod
    def da_config(cls, cal: Nodo, gruppo: str) -> "Calendario":
        """Costruisce il calendario del gruppo; controlla che ogni giorno speciale torni con la regola dell'etichetta."""
        g = cal["gruppi"][gruppo]
        speciali, festivi = {}, set()
        for giorno in g["speciali"].chiavi():
            voce = g["speciali"][giorno]
            if not voce["fonte"]:
                raise ConfigError(f"calendario {gruppo}, {giorno}: voce speciale senza fonte")
            speciali[_data(giorno)] = tuple((_istante_locale(a), _istante_locale(b)) for a, b in voce["intervalli"])
            if voce["festivo"] is True:
                festivi.add(_data(giorno))
            elif voce["festivo"] is not False:
                raise ConfigError(f"calendario {gruppo}, {giorno}: «festivo» deve essere true o false")
        pause = tuple((_data(p["dal"]), _data(p["al"]), _ora(p["inizio"]), _ora(p["fine"]))
                      for p in g["pause_programmate"])
        copertura = tuple((_data(c["da"]), _data(c["a"])) for c in g["copertura"])
        regimi: tuple[Regime, ...] = ()
        if "regimi" in g:
            elenco = _elenco(g["regimi"], f"calendario {gruppo}.regimi")
            regimi = tuple(Regime.da_config(r, f"calendario {gruppo}.regimi[{i}]") for i, r in enumerate(elenco))
        campi = dict(fuso=ZoneInfo(cal["fuso"]), apertura=_ora(cal["apertura"]), chiusura=_ora(cal["chiusura"]),
                     giorni=frozenset(int(x) for x in cal["giorni_di_negoziazione"]), speciali=speciali, pause=pause,
                     copertura=copertura, festivi=frozenset(festivi), festivi_completi=bool(g["festivi_completi"]))
        try:
            c = cls(**campi, regimi=regimi)
        except ConfigError as e:
            raise ConfigError(f"calendario {gruppo}: {e}") from e
        for giorno, intervalli in speciali.items():
            for a, b in intervalli:
                if not a < b:
                    raise ConfigError(f"calendario {gruppo}, {giorno}: intervallo vuoto o rovesciato {a} → {b}")
                for estremo in (a, b - dt.timedelta(minutes=1)):
                    if c._etichetta_locale(estremo) != giorno:
                        regola = (f" (regola d'etichetta del regime continuo dal {c.regimi[0].dal:%Y-%m-%d %H:%M})"
                                  if c.regimi and estremo >= c.regimi[0].dal else "")
                        raise ConfigError(f"calendario {gruppo}, {giorno}: il minuto {estremo} ha etichetta "
                                          f"{c._etichetta_locale(estremo)}, non {giorno}{regola}")
        return c

    @property
    def spostamento(self) -> dt.timedelta:
        """24 h meno l'ora d'apertura: sommato all'ora locale porta l'apertura a mezzanotte del giorno di negoziazione."""
        return dt.timedelta(hours=24) - dt.timedelta(hours=self.apertura.hour, minutes=self.apertura.minute)

    def _coperto(self, giorno: dt.date) -> bool:
        """Il giorno sta in un intervallo di copertura dichiarato."""
        return any(a <= giorno <= b for a, b in self.copertura)

    def _non_coperto(self, giorno: dt.date) -> ConfigError:
        """Errore per un giorno fuori copertura (stesso testo per tutte le strade)."""
        return ConfigError(f"il calendario non copre il {giorno}: festivi e chiusure non dichiarati "
                           "(aggiungere le voci con la fonte prima di calcolare)")

    def _e_lavorativo(self, giorno: dt.date) -> bool:
        """Giorno di negoziazione non festivo dichiarato, senza controlli di copertura né di completezza."""
        return giorno.weekday() in self.giorni and giorno not in self.festivi

    def _giorno_lavorativo(self, giorno: dt.date, passo: int, coperto: bool = False) -> dt.date:
        """Primo giorno lavorativo da ``giorno`` compreso, in avanti (``passo`` = 1) o all'indietro (−1).

        Con ``coperto`` ogni giorno guardato deve stare nella copertura: i festivi di un giorno non coperto non si
        conoscono, e la risposta non sarebbe affidabile.
        """
        partenza = giorno
        for _ in range(MAX_GIORNI_CHIUSI):
            if coperto and not self._coperto(giorno):
                raise self._non_coperto(giorno)
            if self._e_lavorativo(giorno):
                return giorno
            giorno += dt.timedelta(days=passo)
        raise ConfigError(f"nessun giorno lavorativo nei {MAX_GIORNI_CHIUSI} giorni {'dopo' if passo > 0 else 'prima'} "
                          f"del {partenza} (compreso): calendario incoerente")

    def _sposta_al_lavorativo(self, giorni: np.ndarray, passo: int) -> np.ndarray:
        """``_giorno_lavorativo`` (senza copertura) per un vettore di date (datetime64[D]); lavora sui giorni distinti."""
        uniche, inverso = np.unique(giorni.astype("datetime64[D]"), return_inverse=True)
        festivi = np.array(sorted(self.festivi), dtype="datetime64[D]")
        ammessi = sorted(self.giorni)
        for _ in range(MAX_GIORNI_CHIUSI):
            chiusi = ~np.isin((uniche.astype(np.int64) + 3) % 7, ammessi) | np.isin(uniche, festivi)
            if not chiusi.any():
                return uniche[inverso.reshape(-1)].reshape(giorni.shape)
            uniche = np.where(chiusi, uniche + np.timedelta64(passo, "D"), uniche)
        raise ConfigError(f"nessun giorno lavorativo nei {MAX_GIORNI_CHIUSI} giorni {'dopo' if passo > 0 else 'prima'} "
                          "di una data: calendario incoerente")

    def _regime_della_sessione(self, giorno: dt.date) -> Regime | None:
        """Regime che governa la sessione del giorno: l'ultimo il cui primo giorno è PRIMA del giorno (la sessione del
        primo giorno è ancora quella del calendario vecchio); None per le sessioni vecchie."""
        attivo = None
        for r in self.regimi:
            if r.primo_giorno < giorno:
                attivo = r
        return attivo

    def _etichetta_locale(self, locale: dt.datetime) -> dt.date:
        """Etichetta di un istante locale da parete."""
        if self.regimi and locale >= self.regimi[0].dal:
            return self._giorno_lavorativo((locale + self.regimi[0].spostamento).date(), 1)
        return (locale + self.spostamento).date()

    def etichette(self, ts_ns: np.ndarray) -> np.ndarray:
        """Etichette (datetime64[D]) di istanti UTC in nanosecondi, sull'orologio locale."""
        locali = pd.DatetimeIndex(ts_ns.astype("datetime64[ns]"), tz="UTC").tz_convert(self.fuso).tz_localize(None)
        et = (locali + pd.Timedelta(self.spostamento)).normalize().to_numpy().astype("datetime64[D]")
        if self.regimi:
            dopo = np.asarray(locali >= pd.Timestamp(self.regimi[0].dal))
            if dopo.any():
                candidate = (locali[dopo] + pd.Timedelta(self.regimi[0].spostamento)).normalize().to_numpy()
                et[dopo] = self._sposta_al_lavorativo(candidate.astype("datetime64[D]"), 1)
        return et

    def locali(self, ts_ns: np.ndarray) -> np.ndarray:
        """Istanti UTC → orologio locale da parete (datetime64[ns], senza fuso)."""
        return (pd.DatetimeIndex(ts_ns.astype("datetime64[ns]"), tz="UTC")
                .tz_convert(self.fuso).tz_localize(None).to_numpy())

    def _utc_ns(self, locale: dt.datetime) -> int:
        """Istante locale da parete → nanosecondi UTC; errore se l'ora non esiste o è ambigua (cambio d'ora)."""
        prima = locale.replace(tzinfo=self.fuso, fold=0)
        dopo = locale.replace(tzinfo=self.fuso, fold=1)
        if prima.utcoffset() != dopo.utcoffset():
            raise ConfigError(f"{locale}: ora ambigua o inesistente nel fuso {self.fuso.key}")
        ritorno = prima.astimezone(UTC).astimezone(self.fuso).replace(tzinfo=None)
        if ritorno != locale:
            raise ConfigError(f"{locale}: ora inesistente nel fuso {self.fuso.key}")
        return int(prima.astimezone(UTC).timestamp()) * 1_000_000_000

    def _sessione_continua(self, regime: Regime, giorno: dt.date) -> list[tuple[dt.datetime, dt.datetime]]:
        """Sessione di un giorno sotto il regime continuo: dal cambio di data del giorno lavorativo prima al cambio di
        data del giorno, meno pause giornaliere e manutenzioni. Fine settimana e festivi dichiarati: nessuna sessione
        (le loro contrattazioni stanno nella sessione del giorno lavorativo dopo)."""
        if not self._e_lavorativo(giorno):
            return []
        prima = self._giorno_lavorativo(giorno - dt.timedelta(days=1), -1)
        base = [(dt.datetime.combine(prima, regime.cambio_data), dt.datetime.combine(giorno, regime.cambio_data))]
        for finestra in regime.pause_giornaliere + regime.manutenzioni:
            # una finestra comincia al più il giorno prima di «prima» (se passa la mezzanotte) e al più nel giorno stesso
            for p0, p1 in finestra.occorrenze(prima - dt.timedelta(days=1), giorno):
                base = _taglia(base, p0, p1)
        return base

    def intervalli_locali(self, giorno: dt.date) -> list[tuple[dt.datetime, dt.datetime]]:
        """Intervalli aperti della sessione «giorno» (locali): giorni speciali, pause programmate e regimi compresi."""
        regime = self._regime_della_sessione(giorno)
        if giorno in self.speciali:
            base = list(self.speciali[giorno])
        elif regime is not None:
            base = self._sessione_continua(regime, giorno)
        elif giorno.weekday() in self.giorni:
            base = [(dt.datetime.combine(giorno - dt.timedelta(days=1), self.apertura),
                     dt.datetime.combine(giorno, self.chiusura))]
        else:
            base = []
        for dal, al, inizio, fine in self.pause:
            if dal <= giorno <= al:
                base = _taglia(base, dt.datetime.combine(giorno, inizio), dt.datetime.combine(giorno, fine))
        return base

    def verifica_copertura(self, d0: dt.date, d1: dt.date) -> None:
        """Ogni giorno di negoziazione della finestra deve stare in un intervallo coperto dal calendario.

        Sotto un regime continuo la sessione di d0 parte dal giorno lavorativo prima, e quale sia dipende dai festivi dei
        giorni in mezzo: anche quelli devono essere coperti.
        """
        giorno = d0
        while giorno <= d1:
            if not self._coperto(giorno):
                raise self._non_coperto(giorno)
            giorno += dt.timedelta(days=1)
        if self._regime_della_sessione(d0) is not None:
            self._giorno_lavorativo(d0 - dt.timedelta(days=1), -1, coperto=True)

    def griglia(self, d0: dt.date, d1: dt.date) -> tuple[np.ndarray, np.ndarray, dict[dt.date, int]]:
        """Minuti aperti (inizio del minuto, ns UTC), loro etichetta (datetime64[D]) e minuti attesi per sessione.

        Sotto un regime continuo la sessione del lunedì (o del giorno dopo un festivo) comprende i minuti del fine
        settimana e dura fino a quattro giorni: l'etichetta è sempre quella del giorno lavorativo.
        """
        self.verifica_copertura(d0, d1)
        minuti, etichette, attesi = [], [], {}
        giorno = d0
        while giorno <= d1:
            tot = 0
            for a, b in self.intervalli_locali(giorno):
                ua, ub = self._utc_ns(a) // NS_MIN, self._utc_ns(b) // NS_MIN
                if ub <= ua:
                    raise ConfigError(f"sessione {giorno}: intervallo vuoto in UTC {a} → {b}")
                minuti.append(np.arange(ua, ub, dtype=np.int64) * NS_MIN)
                etichette.append(np.full(ub - ua, np.datetime64(giorno, "D")))
                tot += int(ub - ua)
            if tot:
                attesi[giorno] = tot
            giorno += dt.timedelta(days=1)
        if not minuti:
            return np.empty(0, np.int64), np.empty(0, "datetime64[D]"), attesi
        m = np.concatenate(minuti)
        e = np.concatenate(etichette)
        if np.any(np.diff(m) <= 0):
            raise ConfigError("calendario: minuti aperti sovrapposti o non ordinati")
        return m, e, attesi

    def lavorativo(self, giorno: dt.date) -> bool:
        """Giorno lavorativo della borsa: giorno di negoziazione che non è festivo (le chiusure anticipate lo sono).

        Serve alle scadenze (first notice day, roll del contratto negoziato): vale solo se il gruppo ha l'elenco
        completo dei festivi e dentro la copertura del calendario. Il regime continuo presuppone i festivi completi
        dal suo primo giorno in poi (le etichette ne dipendono): da lì ``lavorativo`` vale anche se il gruppo, per gli
        anni prima, non ha l'elenco completo.
        """
        completi = self.festivi_completi or (bool(self.regimi) and giorno >= self.regimi[0].primo_giorno)
        if not completi:
            raise ConfigError("calendario senza l'elenco completo dei festivi: non serve per le scadenze")
        if not self._coperto(giorno):
            raise self._non_coperto(giorno)
        return self._e_lavorativo(giorno)

    def apertura_regolare_ns(self, etichette: np.ndarray) -> np.ndarray:
        """Apertura regolare (orologio locale da parete, ns) della sessione di ogni etichetta: giorno prima, ore apertura.

        Sotto il regime continuo è il cambio di data nominale del giorno lavorativo prima (il venerdì per il lunedì),
        non il primo minuto aperto (16:02 dopo la pausa giornaliera, 16:30 il 01/06/2026 per la manutenzione estesa del
        primo giorno): il minuto di sessione della prima barra vale quindi 2 o 30, non 0. Una etichetta che non è un
        giorno lavorativo è un errore.
        """
        base = (etichette.astype("datetime64[D]") - np.timedelta64(1, "D")).astype("datetime64[ns]")
        aperture = base + np.timedelta64(self.apertura.hour * 60 + self.apertura.minute, "m").astype("timedelta64[ns]")
        if not self.regimi:
            return aperture
        giorni = etichette.astype("datetime64[D]")
        nel_regime = giorni > np.datetime64(self.regimi[0].primo_giorno, "D")
        if nel_regime.any():
            e = giorni[nel_regime]
            cambio = self.regimi[0].cambio_data
            chiusa = e[self._sposta_al_lavorativo(e, 1) != e]
            if chiusa.size:
                raise ConfigError(f"etichette che non sono giorni lavorativi sotto il regime continuo: {chiusa[:5]}")
            prima = self._sposta_al_lavorativo(e - np.timedelta64(1, "D"), -1)
            aperture[nel_regime] = (prima.astype("datetime64[ns]")
                                    + np.timedelta64(cambio.hour * 60 + cambio.minute, "m").astype("timedelta64[ns]"))
        return aperture
