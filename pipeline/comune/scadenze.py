"""Scadenze dei contratti e roll del contratto negoziato, dalle specifiche del contratto e non dai prezzi.

Portato da ``quadro_dati/src/common/scadenze.py`` (sha256 d'origine
``0d1ee35964d2f90e1b32f38dd1e8f0e77cb7e7723cc04c3f79cf74ab293f2c6d``, commit ``e3ce743``), con due cambi:

* i giorni lavorativi vengono dal calendario della borsa della pipeline (``cme.json``: giorni di negoziazione che non
  sono festivi), non dai festivi federali USA. Il Venerdì santo, per esempio, è chiuso per la borsa ma non è un
  festivo federale;
* il mese di consegna si legge dal codice del contratto con l'anno a due cifre (``MGCZ4`` → dicembre 2024) preso dal
  contratto di ricerca dei dati, mai dall'orologio.

Regola dei metalli a consegna fisica (decisione di Dennis del 28/09/2026, ``quadro_dati`` config → roll): il
riferimento è il **first notice day**, l'ultimo giorno lavorativo del mese che precede la consegna (specifica COMEX
per GC e MGC); si esce dal contratto in scadenza ``N`` giorni lavorativi prima, con il cambio alle 00:00 UTC del
giorno di roll.
"""
from __future__ import annotations

import datetime as dt
import re

from pipeline.comune.calendario import Calendario
from pipeline.comune.config import ConfigError

MESE_DA_CODICE = {"F": 1, "G": 2, "H": 3, "J": 4, "K": 5, "M": 6, "N": 7, "Q": 8, "U": 9, "V": 10, "X": 11, "Z": 12}


def consegna(codice: str, radice: str, anno_riferimento: int) -> tuple[int, int]:
    """(anno, mese) di consegna dal codice (``MGCZ4``); l'anno a una cifra si risolve col decennio dell'anno di
    riferimento dei dati (entro ±5 anni), mai con l'orologio."""
    m = re.fullmatch(rf"{re.escape(radice)}([FGHJKMNQUVXZ])(\d{{1,2}})", codice)
    if not m:
        raise ConfigError(f"codice di contratto non interpretabile: {codice!r} (radice {radice})")
    mese = MESE_DA_CODICE[m.group(1)]
    cifre = m.group(2)
    if len(cifre) == 2:
        return 2000 + int(cifre), mese
    decennio = anno_riferimento - anno_riferimento % 10
    anno = decennio + int(cifre)
    if anno < anno_riferimento - 5:
        anno += 10
    elif anno > anno_riferimento + 5:
        anno -= 10
    return anno, mese


def ultimo_lavorativo_del_mese(anno: int, mese: int, cal: Calendario) -> dt.date:
    """Ultimo giorno lavorativo della borsa nel mese."""
    d = (dt.date(anno + 1, 1, 1) if mese == 12 else dt.date(anno, mese + 1, 1)) - dt.timedelta(days=1)
    for _ in range(31):
        if cal.lavorativo(d):
            return d
        d -= dt.timedelta(days=1)
    raise ConfigError(f"nessun giorno lavorativo in {anno}-{mese:02d}")


def first_notice_day(anno: int, mese: int, cal: Calendario) -> dt.date:
    """Specifica COMEX: ultimo giorno lavorativo del mese PRECEDENTE quello di consegna."""
    a, m = (anno - 1, 12) if mese == 1 else (anno, mese - 1)
    return ultimo_lavorativo_del_mese(a, m, cal)


def indietro_lavorativi(d: dt.date, n: int, cal: Calendario) -> dt.date:
    """``n`` giorni lavorativi prima di ``d`` (``d`` escluso)."""
    if n < 1:
        raise ConfigError("servono almeno 1 giorno lavorativo")
    fatti, cur = 0, d
    for _ in range(60):
        cur -= dt.timedelta(days=1)
        if cal.lavorativo(cur):
            fatti += 1
            if fatti == n:
                return cur
    raise ConfigError(f"non trovo {n} giorni lavorativi prima di {d}")


def data_di_roll(codice: str, radice: str, anno_riferimento: int, riferimento: str, n: int, cal: Calendario) -> dict:
    """Giorno in cui si lascia il contratto ``codice``: ``n`` giorni lavorativi prima del riferimento."""
    anno, mese = consegna(codice, radice, anno_riferimento)
    if riferimento != "first_notice_day":
        raise ConfigError(f"riferimento di scadenza non gestito: {riferimento!r}")
    fnd = first_notice_day(anno, mese, cal)
    return {"contratto": codice, "consegna": f"{anno}-{mese:02d}", "first_notice_day": fnd.isoformat(),
            "n_giorni_lavorativi_prima": n, "data_roll": indietro_lavorativi(fnd, n, cal).isoformat()}
