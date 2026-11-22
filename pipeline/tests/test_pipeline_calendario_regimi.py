"""Test del regime di negoziazione continua (7 giorni su 7) del calendario, su calendari sintetici.

Nessun dato di mercato (nemmeno una barra) e nessuna scrittura fuori da tmp_path; il solo file vero letto, in sola
lettura, è il ``cme.json`` (guardia di compatibilità al bit fino al 26/09/2025 e generatore). Gli orari di pausa e di
manutenzione dei regimi qui sotto sono INVENTATI per i test (non sono quelli CME, che arrivano dalle fonti): contano le
regole, non le ore. Ogni numero atteso è ricavato a mano dalla regola scritta in ``pipeline/comune/calendario.py`` o da
un oracolo minuto per minuto (classe ``Oracolo``), mai dal codice sotto prova.
"""
from __future__ import annotations

import copy
import dataclasses
import datetime as dt
import hashlib
import importlib.util
import json
import os
import re
import stat
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from pipeline.comune.calendario import NS_MIN, UTC, Calendario, Regime
from pipeline.comune.config import CARTELLA_CONFIG, ConfigError, Nodo, carica_json

RADICE = Path(__file__).resolve().parents[2]
CME_JSON = CARTELLA_CONFIG / "calendario" / "cme.json"
GENERATORE = RADICE / "pipeline" / "tools" / "calendario" / "genera_cme.py"
GRUPPI = ("metalli", "energia", "equity", "tassi", "valute", "cripto")
FINO_SIGILLO = dt.date(2025, 9, 26)          # ultima sessione del vecchio periodo: la «a» di ogni gruppo del cme.json sigillato
TAGLIO_SIGILLO_NS = int(pd.Timestamp("2025-09-28T00:00:00", tz="UTC").value)      # le prime righe chiuse della campagna
COPERTURA_PROVA = (("2026-01-01", "2027-12-31"),)


# ------------------------------------------------------------------------------------------------ costruzione dei calendari
def regime(**modifiche) -> dict:
    """Regime sintetico: cambio di data alle 16:00, pausa 16:00-17:00 da lunedì a venerdì, manutenzione sabato 12:00-14:00."""
    base = {"dal": "2026-05-29 16:00", "tipo": "continuo", "cambio_data": "16:00",
            "pause_giornaliere": [{"giorni": [0, 1, 2, 3, 4], "inizio": "16:00", "fine": "17:00"}],
            "manutenzioni": [{"giorno_settimana": 5, "inizio": "12:00", "fine": "14:00"}],
            "fonte": "sintetica: orari inventati per i test, non CME"}
    base.update(modifiche)
    return base


def regime_16_30(**modifiche) -> dict:
    """Regime con il cambio di data alle 16:30, mezz'ora dopo la chiusura regolare delle 16:00: pausa 16:30-17:15 nei giorni
    feriali, manutenzione del sabato 12:15-14:45. Orari inventati, come quelli di ``regime``."""
    base = regime(dal="2026-05-29 16:30", cambio_data="16:30",
                  pause_giornaliere=[{"giorni": [0, 1, 2, 3, 4], "inizio": "16:30", "fine": "17:15"}],
                  manutenzioni=[{"giorno_settimana": 5, "inizio": "12:15", "fine": "14:45"}])
    base.update(modifiche)
    return base


def voce(intervalli: list[list[str]], festivo: bool = False) -> dict:
    """Voce speciale sintetica."""
    return {"intervalli": intervalli, "festivo": festivo, "fonte": "sintetica", "nota": "prova"}


def festivo(*giorni: str) -> dict:
    """Voci di chiusura (festivo senza intervalli) per i giorni indicati."""
    return {g: voce([], festivo=True) for g in giorni}


def nodo(regimi: list | None = None, speciali: dict | None = None, copertura=COPERTURA_PROVA, chiusura: str = "16:00",
         festivi_completi: bool = False, pause_programmate: list | None = None) -> Nodo:
    """Config sintetica di un solo gruppo («g»), in stile cme.json; senza ``regimi`` la chiave non c'è."""
    gruppo = {"copertura": [{"da": a, "a": b, "nota": "prova"} for a, b in copertura], "speciali": speciali or {},
              "pause_programmate": pause_programmate or [], "festivi_completi": festivi_completi}
    if regimi is not None:
        gruppo["regimi"] = regimi
    return Nodo({"fuso": "America/Chicago", "apertura": "17:00", "chiusura": chiusura,
                 "giorni_di_negoziazione": [0, 1, 2, 3, 4], "gruppi": {"g": gruppo}}, "sintetico.json")


def calendario(regimi: list | None = ..., **kw) -> Calendario:
    """Calendario sintetico; senza argomenti ha il regime standard, con ``regimi=None`` non ne ha."""
    return Calendario.da_config(nodo([regime()] if regimi is ... else regimi, **kw), "g")


def utc_ns(locale: str) -> int:
    """«AAAA-MM-GG HH:MM» ora di Chicago (mai un'ora ambigua) → ns UTC."""
    return int(pd.Timestamp(locale).tz_localize("America/Chicago").tz_convert("UTC").value)


def etichetta(c: Calendario, locale: str) -> str:
    """Etichetta di un istante locale, dal vettoriale; controlla che il percorso scalare dica lo stesso."""
    vettoriale = str(c.etichette(np.array([utc_ns(locale)]))[0])
    assert str(c._etichetta_locale(pd.Timestamp(locale).to_pydatetime())) == vettoriale, locale
    return vettoriale


def minuti(c: Calendario, giorno: dt.date) -> np.ndarray:
    """Minuti aperti (ns UTC) della sessione di un giorno."""
    return c.griglia(giorno, giorno)[0]


def oracolo_etichetta(locale: dt.datetime, dal: dt.datetime, festivi: set[dt.date]) -> dt.date:
    """La regola scritta per esteso, indipendente dal codice: prima del «dal» (locale + 7 h).data(); dopo, il primo
    giorno lavorativo (lunedì-venerdì, non festivo) ≥ (locale + 8 h).data()."""
    if locale < dal:
        return (locale + dt.timedelta(hours=7)).date()
    giorno = (locale + dt.timedelta(hours=8)).date()
    while giorno.weekday() >= 5 or giorno in festivi:
        giorno += dt.timedelta(days=1)
    return giorno


# ------------------------------------------------------------------------------------------------ etichette di sessione
@pytest.mark.parametrize("locale, atteso", [
    ("2026-05-28 17:00", "2026-05-29"),   # calendario vecchio: apertura del venerdì
    ("2026-05-29 15:59", "2026-05-29"),   # ultimo minuto del calendario vecchio
    ("2026-05-29 16:00", "2026-06-01"),   # primo istante del regime: è già del lunedì
    ("2026-05-29 17:00", "2026-06-01"),
    ("2026-05-30 10:00", "2026-06-01"),   # sabato
    ("2026-05-30 23:59", "2026-06-01"),
    ("2026-05-31 00:00", "2026-06-01"),   # domenica
    ("2026-05-31 15:59", "2026-06-01"),
    ("2026-05-31 16:00", "2026-06-01"),
    ("2026-06-01 15:59", "2026-06-01"),   # ultimo minuto della sessione del lunedì
    ("2026-06-01 16:00", "2026-06-02"),   # cambio di data
    ("2026-06-02 15:59", "2026-06-02"),
    ("2026-06-05 15:59", "2026-06-05"),
    ("2026-06-05 16:00", "2026-06-08"),   # venerdì alle 16:00 → lunedì
    ("2026-05-23 10:00", "2026-05-23"),   # prima del «dal»: la regola vecchia dà al sabato la sua stessa data
    ("2026-05-24 17:00", "2026-05-25"),   # prima del «dal»: la domenica sera apre il lunedì
])
def test_etichette_prima_e_dopo_il_cambio(locale: str, atteso: str):
    assert etichetta(calendario(), locale) == atteso


def test_prima_del_dal_il_calendario_e_quello_senza_regime():
    """Con o senza regime, fino al «dal» (escluso) etichette, intervalli, griglia e apertura sono identici."""
    con, senza = calendario(), calendario(regimi=None)
    assert senza.regimi == () and len(con.regimi) == 1
    t0, t1 = utc_ns("2026-01-01 00:00"), utc_ns("2026-05-29 16:00")
    ts = np.arange(t0, t1, 11 * NS_MIN, dtype=np.int64)
    assert np.array_equal(con.etichette(ts), senza.etichette(ts))
    for k in range(0, 150):
        g = dt.date(2026, 1, 1) + dt.timedelta(days=k)
        assert con.intervalli_locali(g) == senza.intervalli_locali(g), g
    a, b = con.griglia(dt.date(2026, 1, 2), dt.date(2026, 5, 29)), senza.griglia(dt.date(2026, 1, 2), dt.date(2026, 5, 29))
    assert all(np.array_equal(x, y) for x, y in zip(a[:2], b[:2])) and a[2] == b[2]
    etichette = np.unique(a[1])
    assert np.array_equal(con.apertura_regolare_ns(etichette), senza.apertura_regolare_ns(etichette))
    assert con.spostamento == senza.spostamento


def test_etichetta_vettoriale_scalare_e_regola_scritta_per_esteso_coincidono():
    """Su un campione fitto (cambi d'ora e festivi dichiarati compresi) le tre strade danno la stessa etichetta."""
    chiusi = ("2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25", "2027-01-01")
    c = calendario(speciali=festivo(*chiusi))
    festivi = {dt.date.fromisoformat(x) for x in chiusi}
    ts = np.arange(utc_ns("2026-05-20 00:00"), utc_ns("2027-01-05 00:00"), 17 * NS_MIN, dtype=np.int64)
    vettoriale = c.etichette(ts)
    dal = dt.datetime(2026, 5, 29, 16, 0)
    for t, v in zip(ts.tolist(), vettoriale.tolist()):
        locale = dt.datetime.fromtimestamp(t / 1e9, tz=UTC).astimezone(c.fuso).replace(tzinfo=None)
        atteso = oracolo_etichetta(locale, dal, festivi)
        assert v == atteso, (locale, v, atteso)
        assert c._etichetta_locale(locale) == atteso, locale


# ------------------------------------------------------------------------------------------------ minuti del fine settimana
def test_minuti_del_sabato_e_della_domenica_stanno_col_lunedi():
    c = calendario()
    m, e, att = c.griglia(dt.date(2026, 6, 1), dt.date(2026, 6, 1))
    # da venerdì 17:00 (la pausa 16:00-17:00 del venerdì è chiusa) a lunedì 16:00, meno la manutenzione di sabato
    # 12:00-14:00; in giugno CT = UTC − 5 h, nessun cambio d'ora nella settimana
    inizio, fine = utc_ns("2026-05-29 17:00"), utc_ns("2026-06-01 16:00")
    manutenzione = range(utc_ns("2026-05-30 12:00"), utc_ns("2026-05-30 14:00"), NS_MIN)
    atteso = np.array([t for t in range(inizio, fine, NS_MIN) if t not in manutenzione], dtype=np.int64)
    assert np.array_equal(m, atteso)
    assert att == {dt.date(2026, 6, 1): 4140}                                      # 71 h = 4260 minuti, meno 120
    assert np.unique(e).tolist() == [np.datetime64("2026-06-01")]
    aperti = set(m.tolist())
    for locale in ("2026-05-30 11:59", "2026-05-30 14:00", "2026-05-31 03:00", "2026-05-31 16:30", "2026-06-01 15:59"):
        assert utc_ns(locale) in aperti, locale
    for giorno in (dt.date(2026, 5, 30), dt.date(2026, 5, 31)):                    # sabato e domenica: nessuna sessione
        assert c.intervalli_locali(giorno) == [] and minuti(c, giorno).size == 0
    # ogni minuto della griglia ha, per la regola d'etichetta, la data della sessione che lo contiene
    assert np.array_equal(c.etichette(m), e)


def test_venerdi_di_transizione_ultima_sessione_vecchia_e_sessione_del_lunedi_continua():
    c = calendario()
    m, e, att = c.griglia(dt.date(2026, 5, 29), dt.date(2026, 5, 29))
    assert att == {dt.date(2026, 5, 29): 1380}                                    # sessione regolare 17:00 → 16:00
    assert m[0] == utc_ns("2026-05-28 17:00") and m[-1] == utc_ns("2026-05-29 15:59")
    assert utc_ns("2026-05-29 16:00") not in set(m.tolist())                      # il minuto 16:00 non è del venerdì
    # senza pausa alle 16:00 la sessione del lunedì parte esattamente dove finisce quella del venerdì
    c2 = calendario([regime(pause_giornaliere=[{"giorni": [0, 1, 2, 3, 4], "inizio": "18:00", "fine": "19:00"}])])
    lunedi = minuti(c2, dt.date(2026, 6, 1))
    assert lunedi[0] == utc_ns("2026-05-29 16:00") == m[-1] + NS_MIN
    # nessuna sovrapposizione né buco di etichette lungo tutta la settimana di transizione
    mm, ee, _ = c2.griglia(dt.date(2026, 5, 25), dt.date(2026, 6, 9))
    assert np.all(np.diff(mm) > 0) and np.all(np.diff(ee.astype(np.int64)) >= 0)


def test_un_giorno_dopo_il_dal_ha_la_sessione_del_regime_e_il_giorno_del_dal_la_vecchia():
    c = calendario()
    assert c.intervalli_locali(dt.date(2026, 5, 29)) == [(dt.datetime(2026, 5, 28, 17), dt.datetime(2026, 5, 29, 16))]
    assert c.intervalli_locali(dt.date(2026, 6, 2)) == [(dt.datetime(2026, 6, 1, 17), dt.datetime(2026, 6, 2, 16))]
    assert c.intervalli_locali(dt.date(2026, 6, 1)) == [(dt.datetime(2026, 5, 29, 17), dt.datetime(2026, 5, 30, 12)),
                                                        (dt.datetime(2026, 5, 30, 14), dt.datetime(2026, 6, 1, 16))]


# ------------------------------------------------------------------------------------------------ manutenzione e pause
def test_manutenzione_chiusa_ma_con_l_etichetta_del_lunedi():
    c = calendario()
    aperti = set(minuti(c, dt.date(2026, 6, 1)).tolist())
    dentro = [utc_ns(f"2026-05-30 {h:02d}:{m:02d}") for h in (12, 13) for m in range(0, 60, 15)] + [utc_ns("2026-05-30 13:59")]
    assert not any(t in aperti for t in dentro)                                    # chiusa: nessun minuto
    assert all(str(x) == "2026-06-01" for x in c.etichette(np.array(dentro)))      # ma sono ancora del lunedì
    assert utc_ns("2026-05-30 11:59") in aperti and utc_ns("2026-05-30 14:00") in aperti


def test_manutenzione_che_passa_la_mezzanotte_finisce_il_giorno_dopo():
    c = calendario([regime(manutenzioni=[{"giorno_settimana": 5, "inizio": "22:00", "fine": "03:00"}])])
    m = minuti(c, dt.date(2026, 6, 1))
    aperti = set(m.tolist())
    assert utc_ns("2026-05-30 21:59") in aperti and utc_ns("2026-05-31 03:00") in aperti
    assert not any(utc_ns(x) in aperti for x in ("2026-05-30 22:00", "2026-05-30 23:59", "2026-05-31 00:00",
                                                 "2026-05-31 02:59"))
    assert m.size == 4320 - 60 - 300          # 72 h (da venerdì 16:00 a lunedì 16:00) meno la pausa del venerdì e 5 h di manutenzione
    assert m[0] == utc_ns("2026-05-29 17:00")


def test_pausa_giornaliera_solo_nei_giorni_indicati():
    c = calendario()
    mar = minuti(c, dt.date(2026, 6, 3))                                           # mercoledì: [mar 16:00, mer 16:00)
    assert mar.size == 1380 and mar[0] == utc_ns("2026-06-02 17:00")
    assert utc_ns("2026-06-02 16:30") not in set(mar.tolist())                     # la pausa del martedì è chiusa
    assert utc_ns("2026-05-31 16:30") in set(minuti(c, dt.date(2026, 6, 1)).tolist())   # la domenica non ha pausa
    # pausa solo il lunedì e il mercoledì: il martedì dopo la pausa del lunedì è aperto fin dalle 16:00 del lunedì
    solo = calendario([regime(pause_giornaliere=[{"giorni": [0, 2], "inizio": "16:00", "fine": "17:00"}])])
    assert minuti(solo, dt.date(2026, 6, 3))[0] == utc_ns("2026-06-02 16:00")      # il martedì non ha pausa
    assert minuti(solo, dt.date(2026, 6, 2))[0] == utc_ns("2026-06-01 17:00")      # il lunedì sì
    assert minuti(solo, dt.date(2026, 6, 4))[0] == utc_ns("2026-06-03 17:00")      # il mercoledì sì


def test_piu_pause_e_piu_manutenzioni_si_sommano():
    c = calendario([regime(pause_giornaliere=[{"giorni": [0, 1, 2, 3, 4], "inizio": "16:00", "fine": "17:00"},
                                               {"giorni": [1, 3], "inizio": "03:00", "fine": "03:30"}],
                           manutenzioni=[{"giorno_settimana": 5, "inizio": "12:00", "fine": "14:00"},
                                         {"giorno_settimana": 6, "inizio": "01:00", "fine": "02:00"}])])
    # martedì 2 giugno: pausa delle 16:00 del lunedì e pausa delle 03:00 di martedì (martedì = giorno 1)
    assert minuti(c, dt.date(2026, 6, 2)).size == 1380 - 30
    # lunedì 1 giugno: 4140 meno la manutenzione di domenica 01:00-02:00
    assert minuti(c, dt.date(2026, 6, 1)).size == 4140 - 60


def test_una_pausa_che_finisce_alla_fine_della_sessione_taglia_la_coda_e_non_tocca_la_sessione_dopo():
    """Pausa 15:00-16:00 con il cambio di data alle 16:00: la sessione del giorno finisce alle 15:00; la pausa del giorno
    prima, che finisce alle 16:00 (l'inizio della sessione), non ne toglie niente."""
    c = calendario([regime(pause_giornaliere=[{"giorni": [0, 1, 2, 3, 4], "inizio": "15:00", "fine": "16:00"}],
                           manutenzioni=[])])
    m = minuti(c, dt.date(2026, 6, 2))                                             # [lun 16:00, mar 16:00) meno mar 15:00-16:00
    assert m.size == 23 * 60 and m[0] == utc_ns("2026-06-01 16:00") and m[-1] == utc_ns("2026-06-02 14:59")
    assert c.intervalli_locali(dt.date(2026, 6, 2)) == [(dt.datetime(2026, 6, 1, 16), dt.datetime(2026, 6, 2, 15))]
    # i minuti chiusi hanno ancora l'etichetta del giorno; il minuto 16:00 è già della sessione dopo, che parte intera
    assert [etichetta(c, f"2026-06-02 15:{k:02d}") for k in (0, 30, 59)] == ["2026-06-02"] * 3
    assert etichetta(c, "2026-06-02 16:00") == "2026-06-03"
    mercoledi = minuti(c, dt.date(2026, 6, 3))
    assert mercoledi.size == 23 * 60 and mercoledi[0] == utc_ns("2026-06-02 16:00")
    # lunedì: da venerdì 16:00 a lunedì 15:00 = 71 h; la pausa del venerdì finisce alle 16:00 e non tocca il suo inizio
    assert c.intervalli_locali(dt.date(2026, 6, 1)) == [(dt.datetime(2026, 5, 29, 16), dt.datetime(2026, 6, 1, 15))]
    assert c.griglia(dt.date(2026, 6, 1), dt.date(2026, 6, 1))[2] == {dt.date(2026, 6, 1): 71 * 60}
    mm, ee, att = c.griglia(dt.date(2026, 6, 1), dt.date(2026, 6, 12))
    assert np.all(np.diff(mm) > 0) and np.array_equal(c.etichette(mm), ee)
    assert sorted(att.values()) == [23 * 60] * 8 + [71 * 60] * 2           # otto sessioni da 23 ore e i due lunedì da 71


def test_una_manutenzione_che_passa_la_mezzanotte_e_finisce_alla_fine_della_sessione():
    """Domenica 22:00 → lunedì 16:00 finisce esattamente al cambio di data: la sessione del lunedì si ferma alla domenica
    alle 22:00, quella del martedì parte intera."""
    c = calendario([regime(pause_giornaliere=[],
                           manutenzioni=[{"giorno_settimana": 6, "inizio": "22:00", "fine": "16:00"}])])
    lunedi = minuti(c, dt.date(2026, 6, 1))                                      # [ven 16:00, lun 16:00) meno dom 22:00 → lun 16:00
    assert lunedi.size == 54 * 60 and lunedi[0] == utc_ns("2026-05-29 16:00") and lunedi[-1] == utc_ns("2026-05-31 21:59")
    assert c.intervalli_locali(dt.date(2026, 6, 1)) == [(dt.datetime(2026, 5, 29, 16), dt.datetime(2026, 5, 31, 22))]
    assert etichetta(c, "2026-06-01 10:00") == "2026-06-01"                      # chiusa, ma del lunedì
    martedi = minuti(c, dt.date(2026, 6, 2))
    assert martedi.size == 24 * 60 and martedi[0] == utc_ns("2026-06-01 16:00")
    assert c.intervalli_locali(dt.date(2026, 6, 8)) == [(dt.datetime(2026, 6, 5, 16), dt.datetime(2026, 6, 7, 22))]
    mm, ee, _ = c.griglia(dt.date(2026, 6, 1), dt.date(2026, 6, 12))
    assert np.all(np.diff(mm) > 0) and np.array_equal(c.etichette(mm), ee)


# ------------------------------------------------------------------------------------------------ ora legale
@pytest.mark.parametrize("lunedi, primo, ultimo, attesi", [
    # 01/11/2026: alle 02:00 CDT le lancette tornano a 01:00 CST. Da venerdì 30/10 16:00 CDT (21:00 UTC) a lunedì 02/11
    # 16:00 CST (22:00 UTC) passano 73 h = 4380 minuti; meno la pausa del venerdì (60) e la manutenzione (120): 4200
    (dt.date(2026, 11, 2), "2026-10-30 17:00", "2026-11-02 15:59", 4200),
    # 14/03/2027: alle 02:00 CST le lancette vanno a 03:00 CDT. Da venerdì 12/03 16:00 CST (22:00 UTC) a lunedì 15/03
    # 16:00 CDT (21:00 UTC) passano 71 h = 4260 minuti; meno 60 e 120: 4080
    (dt.date(2027, 3, 15), "2027-03-12 17:00", "2027-03-15 15:59", 4080),
])
def test_ora_legale_sotto_il_regime_una_sola_sessione_senza_buchi(lunedi, primo, ultimo, attesi):
    c = calendario()
    m, e, att = c.griglia(lunedi, lunedi)
    assert att == {lunedi: attesi} and m.size == attesi
    assert m[0] == utc_ns(primo) and m[-1] == utc_ns(ultimo)
    assert np.unique(e).tolist() == [np.datetime64(lunedi)]
    assert np.array_equal(c.etichette(m), e)                      # ogni minuto, anche quelli attorno al cambio d'ora
    # a meno della manutenzione e della pausa, i minuti sono consecutivi in UTC: la sessione non si spezza al cambio d'ora
    salti = np.flatnonzero(np.diff(m) != NS_MIN)
    assert salti.size == 1 and m[salti[0] + 1] - m[salti[0]] == 121 * NS_MIN        # solo la manutenzione di sabato (+1 minuto)
    # la domenica del cambio d'ora e il lunedì dopo hanno la stessa etichetta (errore di DEF/common.py:212, che le spezzava)
    domenica = lunedi - dt.timedelta(days=1)
    ts = [utc_ns(f"{domenica} 00:30"), utc_ns(f"{domenica} 12:00"), utc_ns(f"{domenica} 23:59"), utc_ns(f"{lunedi} 00:00"),
          utc_ns(f"{lunedi} 15:59")]
    assert {str(x) for x in c.etichette(np.array(ts))} == {str(lunedi)}


def test_cambio_d_ora_a_novembre_le_due_ore_uguali_hanno_la_stessa_etichetta():
    """Domenica 01/11/2026 la fascia 01:00-01:59 locale capita due volte: stessa etichetta, entrambe nella griglia."""
    c = calendario()
    prima_ora = np.arange(pd.Timestamp("2026-11-01 06:00", tz="UTC").value, pd.Timestamp("2026-11-01 08:00", tz="UTC").value,
                          NS_MIN, dtype=np.int64)                              # 01:00-01:59 CDT, poi 01:00-01:59 CST
    assert {str(x) for x in c.etichette(prima_ora)} == {"2026-11-02"}
    aperti = set(minuti(c, dt.date(2026, 11, 2)).tolist())
    assert all(t in aperti for t in prima_ora.tolist())


def test_un_confine_di_finestra_nell_ora_che_non_esiste_o_e_ambigua_ferma_la_griglia():
    """Una manutenzione che finisce alle 02:30 (o alle 01:30) della domenica del cambio d'ora non si converte in UTC."""
    c = calendario([regime(manutenzioni=[{"giorno_settimana": 5, "inizio": "22:00", "fine": "02:30"}])])
    assert minuti(c, dt.date(2026, 6, 1)).size > 0                                 # giugno: l'ora esiste
    with pytest.raises(ConfigError, match="inesistente|ambigua"):
        minuti(c, dt.date(2027, 3, 15))                                            # 14/03/2027 02:30 non esiste
    ambigua = calendario([regime(manutenzioni=[{"giorno_settimana": 5, "inizio": "22:00", "fine": "01:30"}])])
    assert minuti(ambigua, dt.date(2026, 6, 1)).size > 0
    with pytest.raises(ConfigError, match="ambigua"):
        minuti(ambigua, dt.date(2026, 11, 2))                                      # 01/11/2026 01:30 capita due volte


def test_una_finestra_che_comincia_il_giorno_prima_taglia_l_inizio_della_sessione():
    """Pausa del martedì 23:00 → mercoledì 17:30: la sessione di giovedì (da mercoledì 16:00) parte alle 17:30."""
    c = calendario([regime(pause_giornaliere=[{"giorni": [1], "inizio": "23:00", "fine": "17:30"}], manutenzioni=[])])
    m = minuti(c, dt.date(2026, 6, 4))
    assert m[0] == utc_ns("2026-06-03 17:30") and m[-1] == utc_ns("2026-06-04 15:59") and m.size == 1440 - 90
    mercoledi = minuti(c, dt.date(2026, 6, 3))                                      # [mar 16:00, mer 16:00): la pausa se ne
    assert mercoledi[-1] == utc_ns("2026-06-02 22:59") and mercoledi.size == 7 * 60  # prende tutto dalle 23:00 in poi


# ------------------------------------------------------------------------------------------------ festivi
def test_festivo_di_lunedi_sotto_il_regime():
    """Lunedì 07/09/2026 (Labor Day): il fine settimana e il lunedì sono del martedì 08/09."""
    c = calendario(speciali=festivo("2026-09-07"))
    for locale, atteso in (("2026-09-04 15:59", "2026-09-04"), ("2026-09-04 16:00", "2026-09-08"),
                           ("2026-09-05 10:00", "2026-09-08"), ("2026-09-06 23:59", "2026-09-08"),
                           ("2026-09-07 10:00", "2026-09-08"), ("2026-09-07 15:59", "2026-09-08"),
                           ("2026-09-07 16:00", "2026-09-08"), ("2026-09-08 15:59", "2026-09-08"),
                           ("2026-09-08 16:00", "2026-09-09")):
        assert etichetta(c, locale) == atteso, locale
    m, e, att = c.griglia(dt.date(2026, 9, 4), dt.date(2026, 9, 9))
    # martedì: da venerdì 16:00 a martedì 16:00 = 96 h = 5760 minuti, meno le pause di venerdì e di lunedì (120) e la
    # manutenzione di sabato (120)
    assert att == {dt.date(2026, 9, 4): 1380, dt.date(2026, 9, 8): 5520, dt.date(2026, 9, 9): 1380}
    assert c.intervalli_locali(dt.date(2026, 9, 7)) == []
    assert np.array_equal(c.etichette(m), e)
    assert c.lavorativo(dt.date(2026, 9, 7)) is False and c.lavorativo(dt.date(2026, 9, 8)) is True
    assert c.lavorativo(dt.date(2026, 9, 6)) is False


def test_festivo_di_giovedi_la_sessione_del_venerdi_dura_due_giorni():
    """Giovedì 26/11/2026 (Ringraziamento): le contrattazioni di mercoledì 16:00 → giovedì 16:00 sono del venerdì."""
    c = calendario(speciali=festivo("2026-11-26"))
    assert etichetta(c, "2026-11-25 15:59") == "2026-11-25"
    assert etichetta(c, "2026-11-25 16:00") == "2026-11-27"
    assert etichetta(c, "2026-11-26 12:00") == "2026-11-27"
    assert etichetta(c, "2026-11-26 16:00") == "2026-11-27"
    assert etichetta(c, "2026-11-27 15:59") == "2026-11-27"
    assert etichetta(c, "2026-11-27 16:00") == "2026-11-30"
    # [mer 16:00, ven 16:00) = 48 h = 2880 minuti, meno le pause di mercoledì e di giovedì (120)
    assert c.griglia(dt.date(2026, 11, 27), dt.date(2026, 11, 27))[2] == {dt.date(2026, 11, 27): 2760}
    assert c.griglia(dt.date(2026, 11, 26), dt.date(2026, 11, 26))[2] == {}


def test_festivo_di_venerdi_la_sessione_del_lunedi_parte_dal_giovedi():
    """Venerdì 03/07/2026 festivo: giovedì 16:00 → lunedì 16:00 è del lunedì 06/07 (96 h)."""
    c = calendario(speciali=festivo("2026-07-03"))
    assert etichetta(c, "2026-07-02 16:00") == "2026-07-06"
    assert etichetta(c, "2026-07-03 16:00") == "2026-07-06"
    assert etichetta(c, "2026-07-06 16:00") == "2026-07-07"
    # 5760 minuti meno le pause di giovedì e venerdì (120) e la manutenzione di sabato (120)
    assert c.griglia(dt.date(2026, 7, 6), dt.date(2026, 7, 6))[2] == {dt.date(2026, 7, 6): 5520}
    assert c.griglia(dt.date(2026, 7, 3), dt.date(2026, 7, 3))[2] == {}


def test_due_festivi_di_seguito_e_l_apertura_regolare_della_sessione():
    """Giovedì e venerdì festivi: il lunedì è la prima etichetta lavorativa, la sessione parte da mercoledì 16:00."""
    c = calendario(speciali=festivo("2026-11-26", "2026-11-27"))
    assert etichetta(c, "2026-11-26 10:00") == "2026-11-30" and etichetta(c, "2026-11-27 20:00") == "2026-11-30"
    assert c.intervalli_locali(dt.date(2026, 11, 30))[0][0] == dt.datetime(2026, 11, 25, 17, 0)
    ap = c.apertura_regolare_ns(np.array(["2026-11-30"], dtype="datetime64[D]"))
    assert ap.tolist() == [np.datetime64("2026-11-25T16:00:00.000000000").tolist()]


# ------------------------------------------------------------------------------------------------ voci speciali sotto il regime
def test_interruzione_della_borsa_dentro_la_sessione_vale_ancora():
    """Martedì 14/07/2026, interruzione 10:00-11:00: la voce dice per intero quali minuti sono aperti."""
    intervalli = [["2026-07-13 17:00", "2026-07-14 10:00"], ["2026-07-14 11:00", "2026-07-14 16:00"]]
    c = calendario(speciali={"2026-07-14": voce(intervalli)})
    m, e, att = c.griglia(dt.date(2026, 7, 14), dt.date(2026, 7, 14))
    assert att == {dt.date(2026, 7, 14): 1380 - 60}
    aperti = set(m.tolist())
    assert utc_ns("2026-07-14 09:59") in aperti and utc_ns("2026-07-14 10:00") not in aperti
    assert utc_ns("2026-07-14 10:59") not in aperti and utc_ns("2026-07-14 11:00") in aperti
    assert np.array_equal(c.etichette(m), e)
    # il giorno dopo è una sessione regolare del regime
    assert c.griglia(dt.date(2026, 7, 15), dt.date(2026, 7, 15))[2] == {dt.date(2026, 7, 15): 1380}


def test_la_voce_sostituisce_la_sessione_e_non_riceve_le_finestre_del_regime():
    """Una voce che copre anche l'ora della pausa la lascia aperta: la voce è l'elenco completo dei minuti del giorno."""
    c = calendario(speciali={"2026-07-14": voce([["2026-07-13 16:00", "2026-07-14 16:00"]])})
    assert c.griglia(dt.date(2026, 7, 14), dt.date(2026, 7, 14))[2] == {dt.date(2026, 7, 14): 1440}


@pytest.mark.parametrize("giorno, intervalli, festivo_, frammento", [
    # forma vecchia dopo il «dal» (17:00 del giorno prima → 16:00): il primo minuto è dentro la pausa, ma ha etichetta giusta;
    # qui l'ultimo minuto 16:00 del giorno stesso porta l'etichetta del giorno dopo
    ("2026-07-14", [["2026-07-13 17:00", "2026-07-14 16:30"]], False, "ha etichetta 2026-07-15"),
    # un intervallo che comincia prima del cambio di data del giorno prima appartiene alla sessione precedente
    ("2026-07-14", [["2026-07-13 15:00", "2026-07-14 16:00"]], False, "ha etichetta 2026-07-13"),
    # un festivo con una sosta (forma di prima del regime): sotto il regime un festivo non ha una sessione propria
    ("2026-07-03", [["2026-07-02 17:00", "2026-07-03 12:00"]], True, "ha etichetta 2026-07-06"),
    # nel fine settimana nessun minuto può avere l'etichetta del sabato
    ("2026-07-04", [["2026-07-03 17:00", "2026-07-04 12:00"]], False, "ha etichetta 2026-07-06"),
])
def test_voce_che_non_torna_con_la_regola_d_etichetta_del_regime_e_errore(giorno, intervalli, festivo_, frammento):
    with pytest.raises(ConfigError, match=re.escape(frammento)) as e:
        calendario(speciali={giorno: voce(intervalli, festivo_)})
    assert "regola d'etichetta del regime continuo dal 2026-05-29 16:00" in str(e.value)     # l'errore dice quale regola


def test_voce_nel_calendario_vecchio_si_valida_ancora_con_la_regola_vecchia():
    """Prima del «dal» una sosta festiva a mezzogiorno resta valida come sempre."""
    c = calendario(speciali={"2026-05-25": voce([["2026-05-24 17:00", "2026-05-25 12:00"]], festivo=True)})
    assert c.griglia(dt.date(2026, 5, 25), dt.date(2026, 5, 25))[2] == {dt.date(2026, 5, 25): 19 * 60}
    assert c.lavorativo(dt.date(2026, 5, 29)) is True            # dal «dal» in poi i festivi si presuppongono completi


# ------------------------------------------------------------------------------------------------ copertura e lavorativo
def test_verifica_copertura_guarda_anche_i_giorni_fra_la_sessione_e_il_giorno_lavorativo_prima():
    """La sessione del 02/07 parte dal giorno lavorativo prima, il 01/07: se quel giorno non è coperto, non si sa se è festivo."""
    buco = (("2026-01-01", "2026-06-30"), ("2026-07-02", "2027-12-31"))
    c = calendario(copertura=buco)
    with pytest.raises(ConfigError, match="non copre il 2026-07-01"):
        c.griglia(dt.date(2026, 7, 2), dt.date(2026, 7, 2))
    assert c.griglia(dt.date(2026, 7, 3), dt.date(2026, 7, 3))[2] == {dt.date(2026, 7, 3): 1380}
    senza = calendario(regimi=None, copertura=buco)                      # senza regime la sessione non guarda indietro
    assert senza.griglia(dt.date(2026, 7, 2), dt.date(2026, 7, 2))[2] == {dt.date(2026, 7, 2): 1380}
    with pytest.raises(ConfigError, match="non copre il 2028-01-01"):             # il primo giorno fuori copertura, in ordine
        c.verifica_copertura(dt.date(2027, 12, 31), dt.date(2028, 1, 3))


def test_lavorativo_sotto_il_regime_vale_dal_primo_giorno_anche_senza_festivi_completi():
    c = calendario(speciali=festivo("2026-09-07"))                      # festivi_completi falso, come il gruppo cripto
    assert c.lavorativo(dt.date(2026, 6, 2)) is True and c.lavorativo(dt.date(2026, 6, 6)) is False
    assert c.lavorativo(dt.date(2026, 5, 29)) is True                   # il primo giorno del regime
    with pytest.raises(ConfigError, match="elenco completo"):
        c.lavorativo(dt.date(2026, 5, 28))                              # prima: l'elenco non è completo
    senza = calendario(regimi=None)
    with pytest.raises(ConfigError, match="elenco completo"):
        senza.lavorativo(dt.date(2026, 6, 2))
    completo = calendario(regimi=None, festivi_completi=True, speciali=festivo("2026-09-07"))
    assert completo.lavorativo(dt.date(2026, 6, 2)) is True and completo.lavorativo(dt.date(2026, 9, 7)) is False
    with pytest.raises(ConfigError, match="non copre"):
        c.lavorativo(dt.date(2028, 1, 3))


def test_apertura_regolare_e_l_inizio_vero_della_sessione():
    c = calendario(speciali=festivo("2026-09-07"))
    lab = np.array(["2026-05-21", "2026-05-29", "2026-06-01", "2026-06-02", "2026-09-08", "2026-09-09"], dtype="datetime64[D]")
    atteso = ["2026-05-20T17:00", "2026-05-28T17:00",      # vecchie: giorno prima alle 17:00
              "2026-05-29T16:00", "2026-06-01T16:00",      # lunedì: da venerdì 16:00; martedì: da lunedì 16:00
              "2026-09-04T16:00", "2026-09-08T16:00"]      # dopo il lunedì festivo: da venerdì 16:00
    assert c.apertura_regolare_ns(lab).tolist() == [np.datetime64(x, "ns").tolist() for x in atteso]
    assert c.apertura_regolare_ns(lab[::-1]).tolist() == [np.datetime64(x, "ns").tolist() for x in atteso[::-1]]
    assert c.apertura_regolare_ns(lab).dtype == np.dtype("datetime64[ns]")
    with pytest.raises(ConfigError, match="non sono giorni lavorativi"):
        c.apertura_regolare_ns(np.array(["2026-06-06"], dtype="datetime64[D]"))       # un sabato dopo il «dal»
    with pytest.raises(ConfigError, match="non sono giorni lavorativi"):
        c.apertura_regolare_ns(np.array(["2026-09-07"], dtype="datetime64[D]"))       # il festivo dichiarato
    # prima del «dal» un'etichetta di sabato resta come prima (nessun controllo)
    assert c.apertura_regolare_ns(np.array(["2026-05-23"], dtype="datetime64[D]")).tolist() == \
        [np.datetime64("2026-05-22T17:00", "ns").tolist()]


# ------------------------------------------------------------------------------------------------ più regimi
def test_due_regimi_ognuno_con_le_sue_finestre():
    secondo = regime(dal="2026-08-28 16:00", pause_giornaliere=[{"giorni": [0, 1, 2, 3, 4], "inizio": "17:00", "fine": "18:00"}],
                     manutenzioni=[{"giorno_settimana": 6, "inizio": "01:00", "fine": "03:00"}])
    c = calendario([regime(), secondo])
    # primo regime (fino al 28/08): pausa 16-17, manutenzione sabato 12-14
    assert c.griglia(dt.date(2026, 8, 25), dt.date(2026, 8, 25))[0][0] == utc_ns("2026-08-24 17:00")
    assert c.griglia(dt.date(2026, 8, 24), dt.date(2026, 8, 24))[2] == {dt.date(2026, 8, 24): 4140}
    # il 28/08 è l'ultima sessione del primo regime, e il lunedì 31/08 è la prima del secondo: pausa 17-18, manutenzione
    # di domenica 01:00-03:00 (l'ora è giusta in agosto): 72 h = 4320 minuti meno 60 e 120
    assert c.intervalli_locali(dt.date(2026, 8, 28)) == [(dt.datetime(2026, 8, 27, 17), dt.datetime(2026, 8, 28, 16))]
    assert c.griglia(dt.date(2026, 8, 31), dt.date(2026, 8, 31))[2] == {dt.date(2026, 8, 31): 4320 - 60 - 120}
    assert minuti(c, dt.date(2026, 8, 31))[0] == utc_ns("2026-08-28 16:00")        # niente pausa alle 16:00: ora è 17-18
    assert utc_ns("2026-08-28 17:30") not in set(minuti(c, dt.date(2026, 8, 31)).tolist())
    assert utc_ns("2026-08-30 02:00") not in set(minuti(c, dt.date(2026, 8, 31)).tolist())
    mm, ee, _ = c.griglia(dt.date(2026, 8, 17), dt.date(2026, 9, 11))
    assert np.array_equal(c.etichette(mm), ee)


@pytest.mark.parametrize("secondo, frammento", [
    (regime(dal="2026-05-22 16:00"), "crescente"),                       # prima del primo
    (regime(dal="2026-05-29 16:00"), "crescente"),                       # uguale al primo
    (regime(dal="2026-08-28 17:00", cambio_data="17:00"), "differisce"), # cambio di data diverso
])
def test_regimi_in_ordine_e_con_lo_stesso_cambio_di_data(secondo, frammento):
    primo = regime(dal="2026-05-29 16:00")
    with pytest.raises(ConfigError, match=frammento):
        calendario([primo, secondo])


# ------------------------------------------------------------------------------------------------ config: errori duri
@pytest.mark.parametrize("chiave", ["dal", "tipo", "cambio_data", "pause_giornaliere", "manutenzioni", "fonte"])
def test_una_chiave_assente_e_un_errore_duro(chiave):
    r = regime()
    del r[chiave]
    with pytest.raises(ConfigError, match=f"«{chiave}» assente"):
        calendario([r])


@pytest.mark.parametrize("modifiche, frammento", [
    ({"extra": 1}, "chiavi sconosciute"),
    ({"tipo": "discontinuo"}, "non gestito"),
    ({"dal": "2026-05-29"}, "istante non valido"),
    ({"dal": 20260529}, "atteso un testo"),
    ({"cambio_data": "25:00"}, "orario non valido"),
    ({"cambio_data": 16}, "atteso un testo"),
    ({"fonte": ""}, "atteso un testo non vuoto"),
    ({"fonte": None}, "atteso un testo non vuoto"),
    ({"nota": 3}, "atteso un testo non vuoto"),
    ({"pause_giornaliere": "16:00"}, "atteso un elenco"),
    ({"manutenzioni": {"giorno_settimana": 5}}, "atteso un elenco"),
    ({"pause_giornaliere": [3]}, "atteso un oggetto"),
    ({"pause_giornaliere": [{"giorni": [0], "inizio": "16:00"}]}, "«fine» assente"),
    ({"pause_giornaliere": [{"giorni": [0], "inizio": "16:00", "fine": "17:00", "x": 1}]}, "chiavi sconosciute"),
    ({"pause_giornaliere": [{"giorni": [], "inizio": "16:00", "fine": "17:00"}]}, "vuoto"),
    ({"pause_giornaliere": [{"giorni": [0, 0], "inizio": "16:00", "fine": "17:00"}]}, "ripetuti"),
    ({"pause_giornaliere": [{"giorni": [7], "inizio": "16:00", "fine": "17:00"}]}, "fra 0 e 6"),
    ({"pause_giornaliere": [{"giorni": [True], "inizio": "16:00", "fine": "17:00"}]}, "atteso un intero"),
    ({"pause_giornaliere": [{"giorni": ["1"], "inizio": "16:00", "fine": "17:00"}]}, "atteso un intero"),
    ({"pause_giornaliere": [{"giorni": 1, "inizio": "16:00", "fine": "17:00"}]}, "atteso un elenco"),
    ({"pause_giornaliere": [{"giorni": [0], "inizio": "16:00", "fine": "16:00"}]}, "sono uguali"),
    ({"pause_giornaliere": [{"giorni": [0], "inizio": "16:60", "fine": "17:00"}]}, "orario non valido"),
    ({"manutenzioni": [{"giorno_settimana": 9, "inizio": "12:00", "fine": "14:00"}]}, "fra 0 e 6"),
    ({"manutenzioni": [{"giorno_settimana": 5.0, "inizio": "12:00", "fine": "14:00"}]}, "atteso un intero"),
    ({"manutenzioni": [{"giorno_settimana": 5, "inizio": "12:00", "fine": "12:00"}]}, "sono uguali"),
    ({"manutenzioni": [{"giorni": [5], "inizio": "12:00", "fine": "14:00"}]}, "chiavi sconosciute"),
])
def test_regime_malformato_e_un_errore_duro(modifiche, frammento):
    with pytest.raises(ConfigError, match=frammento):
        calendario([regime(**modifiche)])


FORME_ORA_NON_AMMESSE = ["6:5", "6:05", "16:5", "16:00:00", "1600", "16.00", "16-00", " 16:00", "16:00 ", "16:00\n", "\n16:00",
                         "24:00", "16:60", "-1:00", "+6:00",
                         "١٦:٠٠", "1٦:00", "16:3٠"]       # cifre arabo-indiane (int() le leggerebbe), anche mescolate a quelle ASCII


def regime_con_orario(campo: str, valore: str) -> dict:
    """Il regime standard con un solo orario riscritto: «cambio_data», «pausa.inizio», «pausa.fine», «manutenzione.inizio»
    o «manutenzione.fine»."""
    r = regime()
    if campo == "cambio_data":
        r["cambio_data"] = valore
    else:
        blocco, chiave = campo.split(".")
        r["pause_giornaliere" if blocco == "pausa" else "manutenzioni"][0][chiave] = valore
    return r


@pytest.mark.parametrize("valore", FORME_ORA_NON_AMMESSE)
@pytest.mark.parametrize("campo, percorso", [
    ("cambio_data", r"regimi\[0\]\.cambio_data"), ("pausa.inizio", r"pause_giornaliere\[0\]\.inizio"),
    ("pausa.fine", r"pause_giornaliere\[0\]\.fine"), ("manutenzione.inizio", r"manutenzioni\[0\]\.inizio"),
    ("manutenzione.fine", r"manutenzioni\[0\]\.fine")])
def test_gli_orari_dei_regimi_sono_a_larghezza_fissa(campo, percorso, valore):
    """«cambio_data», «inizio» e «fine» vogliono HH:MM a due cifre: «6:5» (che strptime accetta) è un errore, e il
    messaggio dice quale chiave."""
    with pytest.raises(ConfigError, match=rf"{percorso}: orario non valido: «") as e:
        calendario([regime_con_orario(campo, valore)])
    assert "HH:MM" in str(e.value)


@pytest.mark.parametrize("valore", [
    "2026-5-29 16:00", "2026-05-9 16:00", "2026-05-29 6:00", "2026-05-29 16:5", "26-05-29 16:00", "2026-05-29T16:00",
    "2026-05-29 16:00:00", "2026-05-29  16:00", " 2026-05-29 16:00", "2026-05-29 16:00 ", "2026-05-29 16:00\n",
    "2026-05-29", "2026/05/29 16:00", "2026-05-29 24:00", "2026-05-29 16:60", "2026-02-30 16:00", "2026-13-01 16:00",
    "2026-00-10 16:00", "0000-01-01 16:00", "٢٠٢٦-٠٥-٢٩ ١٦:٠٠", "٢٠٢٦-05-29 16:00", "2026-٠٥-29 16:00", "2026-05-٢٩ 16:00"])
def test_il_dal_dei_regimi_e_a_larghezza_fissa(valore):
    with pytest.raises(ConfigError, match=r"regimi\[0\]\.dal: istante non valido: «") as e:
        calendario([regime(dal=valore)])
    assert "AAAA-MM-GG HH:MM" in str(e.value)


@pytest.mark.parametrize("ora", ["00:00", "05:30", "09:05", "16:30", "23:59"])
def test_gli_orari_a_due_cifre_si_leggono_come_prima(ora):
    """La forma a larghezza fissa non toglie niente a quella giusta: gli stessi orari di prima si leggono uguali."""
    h, m = int(ora[:2]), int(ora[3:])
    c = calendario([regime(pause_giornaliere=[{"giorni": [1], "inizio": ora, "fine": "23:59" if ora != "23:59" else "00:00"}],
                           manutenzioni=[{"giorno_settimana": 5, "inizio": ora, "fine": "23:58" if ora != "23:58" else "00:00"}])])
    assert c.regimi[0].pause_giornaliere[0].inizio == dt.time(h, m) == c.regimi[0].manutenzioni[0].inizio
    ok = calendario([regime_16_30()]).regimi[0]
    assert ok.dal == dt.datetime(2026, 5, 29, 16, 30) and ok.cambio_data == dt.time(16, 30)


def test_le_chiavi_di_prima_si_leggono_come_sempre_solo_quelle_dei_regimi_sono_a_larghezza_fissa():
    """Nei file vecchi nulla cambia di un bit: pause con le date e intervalli speciali restano nel formato di strptime."""
    pausa = [{"dal": "2026-06-01", "al": "2026-06-01", "inizio": "9:5", "fine": "9:35", "fonte": "sintetica"}]
    senza = Calendario.da_config(nodo(None, pause_programmate=pausa), "g")
    uguale = Calendario.da_config(nodo(None, pause_programmate=[dict(pausa[0], inizio="09:05", fine="09:35")]), "g")
    assert senza.pause == uguale.pause == ((dt.date(2026, 6, 1), dt.date(2026, 6, 1), dt.time(9, 5), dt.time(9, 35)),)
    corta = Calendario.da_config(nodo(None, speciali={"2026-07-14": voce([["2026-7-13 17:00", "2026-7-14 10:5"]])}), "g")
    lunga = Calendario.da_config(nodo(None, speciali={"2026-07-14": voce([["2026-07-13 17:00", "2026-07-14 10:05"]])}), "g")
    assert corta.speciali == lunga.speciali
    with pytest.raises(ConfigError, match="orario non valido"):          # il formato dei regimi non è un'altra scusa per errori
        Calendario.da_config(nodo([regime(cambio_data="6:5")]), "g")


def test_elenchi_vuoti_di_pause_e_manutenzioni_sono_ammessi_ma_regimi_non_elenco_no():
    c = calendario([regime(pause_giornaliere=[], manutenzioni=[])])
    assert c.griglia(dt.date(2026, 6, 1), dt.date(2026, 6, 1))[2] == {dt.date(2026, 6, 1): 4320}   # 72 h piene
    assert calendario([]).regimi == ()                                  # «regimi»: [] vuol dire nessun regime
    with pytest.raises(ConfigError, match="atteso un elenco"):
        calendario({"dal": "2026-05-29 16:00"})


@pytest.mark.parametrize("kw, frammento", [
    ({"regimi": [regime(dal="2026-05-29 17:00")]}, "cambio di data"),                 # non al cambio di data
    ({"regimi": [regime(dal="2026-05-30 16:00")]}, "non è un giorno lavorativo"),      # sabato
    ({"regimi": [regime(dal="2026-06-19 16:00")], "speciali": festivo("2026-06-19")}, "non è un giorno lavorativo"),
    ({"regimi": [regime(dal="2028-01-07 16:00")]}, "fuori dalla copertura"),
    ({"regimi": [regime(dal="2025-12-26 16:00")]}, "fuori dalla copertura"),          # prima della copertura
    ({"regimi": [regime()], "chiusura": "17:00"}, "chiusura regolare"),
])
def test_regime_incoerente_con_il_calendario_e_un_errore_duro(kw, frammento):
    kw = dict(kw)
    with pytest.raises(ConfigError, match=frammento) as e:
        calendario(kw.pop("regimi"), **kw)
    assert "calendario g:" in str(e.value)                              # l'errore dice di quale gruppo si parla


# ------------------------------------------------------------------------------------------------ oracolo minuto per minuto
class Oracolo:
    """La regola del regime scritta minuto per minuto da una config grezza, senza nessuna riga del codice sotto prova.

    Dato l'orologio locale L di un minuto: etichetta = (L + 7 h).data() prima del «dal»; dopo, il primo giorno lavorativo
    (lunedì-venerdì non festivo) ≥ (L + 24 h − cambio_data).data(). Il minuto è aperto se: il giorno ha una voce speciale e
    L sta in un suo intervallo; oppure nessun regime governa ancora la sessione (il giorno del «dal» e prima) e L sta in
    [17:00 del giorno prima, 16:00); oppure L sta in [cambio_data del giorno lavorativo prima, cambio_data del giorno) e
    fuori da ogni pausa e manutenzione (finestre di calendario: cominciano nel giorno della settimana indicato).
    """

    def __init__(self, regimi: list[dict], speciali: dict[str, dict]):
        self.regimi = regimi
        self.dal = dt.datetime.strptime(regimi[0]["dal"], "%Y-%m-%d %H:%M")
        self.cambio = dt.datetime.strptime(regimi[0]["cambio_data"], "%H:%M").time()
        self.festivi = {dt.date.fromisoformat(g) for g, v in speciali.items() if v["festivo"]}
        self.speciali = {dt.date.fromisoformat(g): [tuple(dt.datetime.strptime(x, "%Y-%m-%d %H:%M") for x in iv)
                                                    for iv in v["intervalli"]] for g, v in speciali.items()}

    def lavorativo(self, giorno: dt.date) -> bool:
        return giorno.weekday() < 5 and giorno not in self.festivi

    def etichetta(self, L: dt.datetime) -> dt.date:
        if L < self.dal:
            return (L + dt.timedelta(hours=7)).date()
        giorno = (L + dt.timedelta(hours=24) - dt.timedelta(hours=self.cambio.hour, minutes=self.cambio.minute)).date()
        while not self.lavorativo(giorno):
            giorno += dt.timedelta(days=1)
        return giorno

    def regime(self, giorno: dt.date) -> dict | None:
        governa = [r for r in self.regimi if dt.datetime.strptime(r["dal"], "%Y-%m-%d %H:%M").date() < giorno]
        return governa[-1] if governa else None

    def in_finestra(self, L: dt.datetime, r: dict) -> bool:
        finestre = [(set(p["giorni"]), p["inizio"], p["fine"]) for p in r["pause_giornaliere"]]
        finestre += [({m["giorno_settimana"]}, m["inizio"], m["fine"]) for m in r["manutenzioni"]]
        for giorni, inizio, fine in finestre:
            for partenza in (L.date(), L.date() - dt.timedelta(days=1)):
                if partenza.weekday() in giorni:
                    a = dt.datetime.combine(partenza, dt.datetime.strptime(inizio, "%H:%M").time())
                    b = dt.datetime.combine(partenza, dt.datetime.strptime(fine, "%H:%M").time())
                    if a <= L < (b if b > a else b + dt.timedelta(days=1)):
                        return True
        return False

    def aperto(self, L: dt.datetime, giorno: dt.date) -> bool:
        if giorno in self.speciali:
            return any(a <= L < b for a, b in self.speciali[giorno])
        r = self.regime(giorno)
        if r is None:
            return giorno.weekday() < 5 and (dt.datetime.combine(giorno - dt.timedelta(days=1), dt.time(17, 0)) <= L
                                              < dt.datetime.combine(giorno, dt.time(16, 0)))
        prima = giorno - dt.timedelta(days=1)
        while not self.lavorativo(prima):
            prima -= dt.timedelta(days=1)
        return (self.lavorativo(giorno) and dt.datetime.combine(prima, self.cambio) <= L < dt.datetime.combine(giorno, self.cambio)
                and not self.in_finestra(L, r))


SCENARI = {
    # giugno-luglio senza cambio d'ora: due venerdì festivi (la sessione del lunedì parte dal giovedì) e una chiusura anticipata
    "estate": dict(
        regimi=[regime()], festivi=("2026-06-19", "2026-07-03"), dal=(2026, 5, 18), al=(2026, 7, 15),
        anticipate={"2026-06-10": [["2026-06-09 16:00", "2026-06-10 13:00"]]}),
    # autunno con il cambio d'ora del 01/11 dentro la sessione del 02/11; due regimi (finestre diverse dal 13/11), un
    # giovedì festivo e il venerdì dopo chiuso in anticipo
    "autunno": dict(
        regimi=[regime(dal="2026-10-16 16:00"),
                regime(dal="2026-11-13 16:00", pause_giornaliere=[{"giorni": [0, 1, 2, 3, 4], "inizio": "17:00", "fine": "18:00"}],
                       manutenzioni=[{"giorno_settimana": 6, "inizio": "04:00", "fine": "06:00"}])],
        festivi=("2026-11-11", "2026-11-26"), dal=(2026, 10, 5), al=(2026, 12, 5),
        anticipate={"2026-11-27": [["2026-11-25 16:00", "2026-11-27 12:00"]]}),
    # estate con il cambio di data alle 16:30 (mezz'ora dopo la chiusura regolare), pause e manutenzioni che non cominciano
    # né finiscono a un'ora piena e una chiusura anticipata che comincia al cambio di data
    "mezz_ora": dict(
        regimi=[regime_16_30()], festivi=("2026-06-19", "2026-07-03"), dal=(2026, 5, 18), al=(2026, 7, 15),
        anticipate={"2026-06-10": [["2026-06-09 16:30", "2026-06-10 13:00"]]}),
    # primavera con il cambio d'ora del 14/03/2027 dentro la sessione del 15/03, cambio di data alle 17:00 e una manutenzione
    # che finisce dopo la mezzanotte (04:00: l'ora esiste anche domenica 14/03)
    "primavera": dict(
        regimi=[regime(dal="2027-02-26 17:00", cambio_data="17:00",
                       pause_giornaliere=[{"giorni": [0, 1, 2, 3, 4], "inizio": "17:00", "fine": "18:00"}],
                       manutenzioni=[{"giorno_settimana": 5, "inizio": "22:00", "fine": "04:00"}])],
        festivi=("2027-03-12",), dal=(2027, 2, 15), al=(2027, 4, 5), anticipate={}),
}


@pytest.mark.parametrize("scenario", sorted(SCENARI))
def test_etichette_griglia_e_sessioni_coincidono_con_l_oracolo_minuto_per_minuto(scenario):
    """Su ogni minuto UTC di settimane intere: etichetta e stato aperto/chiuso dell'oracolo = quelli del calendario."""
    s = SCENARI[scenario]
    speciali = {g: voce([], festivo=True) for g in s["festivi"]} | {g: voce(iv) for g, iv in s["anticipate"].items()}
    c = calendario(s["regimi"], speciali=speciali)
    o = Oracolo(s["regimi"], speciali)
    d0, d1 = dt.date(*s["dal"]), dt.date(*s["al"])
    ts = np.arange(int(np.datetime64(d0 - dt.timedelta(days=6), "ns").astype(np.int64)),
                   int(np.datetime64(d1 + dt.timedelta(days=2), "ns").astype(np.int64)), NS_MIN, dtype=np.int64)
    locali = [dt.datetime.fromtimestamp(t // 10**9, tz=UTC).astimezone(ZoneInfo("America/Chicago")).replace(tzinfo=None)
              for t in ts.tolist()]
    attese = [o.etichetta(L) for L in locali]
    lab = np.array(attese, dtype="datetime64[D]")
    assert np.array_equal(c.etichette(ts), lab), np.flatnonzero(c.etichette(ts) != lab)[:3]
    aperto = np.array([o.aperto(L, g) for L, g in zip(locali, attese)])
    g0, g1 = d0 + dt.timedelta(days=3), d1 - dt.timedelta(days=2)
    dentro = aperto & (lab >= np.datetime64(g0, "D")) & (lab <= np.datetime64(g1, "D"))
    m, e, att = c.griglia(g0, g1)
    assert m.size == int(dentro.sum()) and np.array_equal(m, ts[dentro]) and np.array_equal(e, lab[dentro])
    assert att == {g: int((lab[dentro] == np.datetime64(g, "D")).sum()) for g in att} and sum(att.values()) == m.size
    assert m.size > 0 and len(att) > 10 and np.all(np.diff(m) > 0)
    # le sessioni lunghe (lunedì e dopo un festivo) ci sono davvero: l'oracolo non ha confrontato solo giorni da 23 ore
    assert max(att.values()) > 3 * 1380 - 400


# ------------------------------------------------------------------------------------------------ altri casi
def test_il_cambio_di_data_e_un_parametro_e_non_un_valore_fisso():
    """Con cambio di data alle 17:00 (≥ chiusura regolare) l'etichetta cambia alle 17:00 e la sessione parte alle 17:00."""
    c = calendario([regime(dal="2026-05-29 17:00", cambio_data="17:00", pause_giornaliere=[])])
    for locale, atteso in (("2026-05-29 16:59", "2026-05-29"), ("2026-05-29 17:00", "2026-06-01"),
                           ("2026-06-01 16:59", "2026-06-01"), ("2026-06-01 17:00", "2026-06-02"),
                           ("2026-06-05 17:00", "2026-06-08"), ("2026-05-30 03:00", "2026-06-01")):
        assert etichetta(c, locale) == atteso, locale
    m = minuti(c, dt.date(2026, 6, 1))
    assert m[0] == utc_ns("2026-05-29 17:00") and m[-1] == utc_ns("2026-06-01 16:59") and m.size == 4320 - 120
    assert c.apertura_regolare_ns(np.array(["2026-06-01"], dtype="datetime64[D]")).tolist() == \
        [np.datetime64("2026-05-29T17:00", "ns").tolist()]


def test_cambio_di_data_alle_16_30_etichette_sessioni_e_apertura():
    """Il cambio di data non è un'ora piena: l'etichetta passa al giorno dopo alle 16:30, e la mezz'ora fra la chiusura
    regolare (16:00) e il «dal» del venerdì 29/05 non sta in nessuna sessione aperta."""
    c = calendario([regime_16_30()])
    for locale, atteso in (("2026-05-29 16:00", "2026-05-29"),   # prima del «dal»: regola vecchia, 16:00 + 7 h è ancora venerdì
                           ("2026-05-29 16:29", "2026-05-29"),
                           ("2026-05-29 16:30", "2026-06-01"),   # il «dal»: da qui l'etichetta è quella del regime
                           ("2026-05-30 12:00", "2026-06-01"), ("2026-05-31 23:59", "2026-06-01"),
                           ("2026-06-01 16:29", "2026-06-01"),   # ultimo minuto del lunedì
                           ("2026-06-01 16:30", "2026-06-02"), ("2026-06-02 16:29", "2026-06-02"),
                           ("2026-06-05 16:29", "2026-06-05"), ("2026-06-05 16:30", "2026-06-08")):
        assert etichetta(c, locale) == atteso, locale
    vecchia = minuti(c, dt.date(2026, 5, 29))                    # l'ultima sessione vecchia: 17:00 → 16:00, 23 h
    assert vecchia.size == 1380 and vecchia[-1] == utc_ns("2026-05-29 15:59")
    lunedi, e, att = c.griglia(dt.date(2026, 6, 1), dt.date(2026, 6, 1))
    # [ven 16:30, lun 16:30) = 72 h = 4320 minuti, meno la pausa del venerdì (45) e la manutenzione di sabato (150)
    assert att == {dt.date(2026, 6, 1): 4320 - 45 - 150}
    assert lunedi[0] == utc_ns("2026-05-29 17:15") and lunedi[-1] == utc_ns("2026-06-01 16:29")
    assert not {utc_ns(x) for x in ("2026-05-29 16:00", "2026-05-29 16:29", "2026-05-29 16:30")} & set(lunedi.tolist())
    assert np.array_equal(c.etichette(lunedi), e)
    assert minuti(c, dt.date(2026, 6, 2)).size == 1440 - 45     # [lun 16:30, mar 16:30) meno la pausa del lunedì
    ap = c.apertura_regolare_ns(np.array(["2026-06-01", "2026-06-02"], dtype="datetime64[D]"))
    assert ap.tolist() == [np.datetime64("2026-05-29T16:30", "ns").tolist(), np.datetime64("2026-06-01T16:30", "ns").tolist()]
    assert c.regimi[0].dal == dt.datetime(2026, 5, 29, 16, 30) and c.regimi[0].cambio_data == dt.time(16, 30)


def test_le_pause_programmate_di_prima_valgono_ancora_e_tagliano_il_giorno_dell_etichetta():
    """Una pausa programmata (forma con le date) taglia il giorno di calendario della sessione, non i giorni del fine settimana."""
    pausa = [{"dal": "2026-06-01", "al": "2026-06-01", "inizio": "15:15", "fine": "15:30", "fonte": "sintetica"}]
    c = Calendario.da_config(nodo([regime()], pause_programmate=pausa), "g")
    aperti = set(minuti(c, dt.date(2026, 6, 1)).tolist())
    assert all(utc_ns(f"2026-06-01 15:{m:02d}") not in aperti for m in range(15, 30))
    assert utc_ns("2026-06-01 15:14") in aperti and utc_ns("2026-06-01 15:30") in aperti
    assert utc_ns("2026-05-31 15:20") in aperti and utc_ns("2026-05-30 15:20") in aperti        # sabato e domenica: nessuna pausa
    assert len(aperti) == 4140 - 15
    assert minuti(c, dt.date(2026, 6, 2)).size == 1380                                           # fuori dalle date della pausa


def test_etichette_non_dipende_dall_ordine_ne_dai_duplicati_ne_dal_vuoto():
    c = calendario(speciali=festivo("2026-09-07"))
    ts = np.arange(utc_ns("2026-08-28 00:00"), utc_ns("2026-09-12 00:00"), 23 * NS_MIN, dtype=np.int64)
    ordine = np.random.default_rng(0).permutation(ts.size)
    assert np.array_equal(c.etichette(ts[ordine]), c.etichette(ts)[ordine])
    assert np.array_equal(c.etichette(np.concatenate([ts, ts])), np.concatenate([c.etichette(ts)] * 2))
    vuoto = c.etichette(ts[:0])
    assert vuoto.shape == (0,) and vuoto.dtype == np.dtype("datetime64[D]")
    assert c.etichette(ts).dtype == np.dtype("datetime64[D]")


def test_sul_gruppo_cripto_vero_il_regime_non_cambia_niente_prima_del_dal():
    """Il gruppo cripto del cme.json vero (regime dal 29/05/2026) a confronto con lo stesso gruppo senza il regime e senza le
    voci che lo presuppongono (dal 29/05/2026 in poi): fino al «dal» le uscite sono le stesse, al bit."""
    dati = copy.deepcopy(carica_json(CME_JSON).dati)
    con = Calendario.da_config(Nodo(copy.deepcopy(dati), "cme_vero.json"), "cripto")
    gruppo = dati["gruppi"]["cripto"]
    del gruppo["regimi"]
    gruppo["speciali"] = {g: v for g, v in gruppo["speciali"].items() if g <= "2026-05-29"}
    senza = Calendario.da_config(Nodo(dati, "cme_senza_regime.json"), "cripto")
    assert senza.regimi == () and len(con.regimi) == 1
    d0, ultimo = senza.copertura[0][0], dt.date(2026, 5, 29)
    a, b = senza.griglia(d0, ultimo), con.griglia(d0, ultimo)
    assert np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1]) and a[2] == b[2] and a[0].size > 2_700_000
    ts = np.arange(utc_ns("2017-12-17 00:00"), utc_ns("2026-05-29 16:00"), 29 * NS_MIN, dtype=np.int64)
    assert np.array_equal(senza.etichette(ts), con.etichette(ts))
    assert all(senza.intervalli_locali(ultimo - dt.timedelta(days=k)) == con.intervalli_locali(ultimo - dt.timedelta(days=k))
               for k in range(0, 3000, 7))
    # dopo il «dal» le due strade divergono come devono: il sabato 30/05/2026 non ha sessione, il lunedì le contiene
    assert con.intervalli_locali(dt.date(2026, 5, 30)) == [] and len(con.intervalli_locali(dt.date(2026, 6, 1))) == 2


# ------------------------------------------------------------------------------------------------ compatibilità
def test_senza_la_chiave_regimi_il_gruppo_non_ha_regimi_e_lavora_come_sempre():
    c = calendario(regimi=None)
    assert c.regimi == ()
    # sessione regolare: dalle 17:00 del giorno prima alle 16:00 (la domenica per il lunedì), 1380 minuti
    m, e, att = c.griglia(dt.date(2026, 6, 1), dt.date(2026, 6, 5))
    assert att == {dt.date(2026, 6, d): 1380 for d in range(1, 6)}
    assert m[0] == utc_ns("2026-05-31 17:00") and np.unique(e[:1380]).tolist() == [np.datetime64("2026-06-01")]
    assert etichetta(c, "2026-05-29 16:00") == "2026-05-29"             # la regola vecchia: 16:00 + 7 h è ancora venerdì
    assert etichetta(c, "2026-05-29 17:00") == "2026-05-30"             # venerdì sera: etichetta di sabato, nessuna sessione
    assert c.intervalli_locali(dt.date(2026, 5, 30)) == []
    assert c.apertura_regolare_ns(np.array(["2026-06-01"], dtype="datetime64[D]")).tolist() == \
        [np.datetime64("2026-05-31T17:00", "ns").tolist()]


def test_il_regime_e_un_dato_immutabile_e_non_cambia_il_calendario_che_lo_porta():
    c = calendario()
    assert isinstance(c.regimi[0], Regime) and c.regimi[0].fonte.startswith("sintetica")
    assert c.regimi[0].cambio_data == dt.time(16, 0) and c.regimi[0].primo_giorno == dt.date(2026, 5, 29)
    with pytest.raises(dataclasses.FrozenInstanceError):                # dataclass congelata
        c.regimi[0].fonte = "altra"
    with pytest.raises(dataclasses.FrozenInstanceError):
        c.regimi[0].pause_giornaliere[0].inizio = dt.time(0, 0)
    with pytest.raises(dataclasses.FrozenInstanceError):
        c.regimi = ()


def impronte(cal: Calendario, fino: dt.date = FINO_SIGILLO) -> dict:
    """Impronte (20 caratteri dello sha256) delle uscite del calendario dall'inizio della copertura alla sessione ``fino``
    e, per gli istanti, fino al taglio (2025-09-28 00:00 UTC): griglia, intervalli locali, etichette, orologio locale,
    apertura regolare, giorno lavorativo. Non guardano nessun giorno dopo ``fino`` né istante dal taglio in poi, così un
    cme.json esteso oltre il taglio (copertura più lunga, festivi nuovi, regimi) le lascia uguali finché le righe vecchie
    non cambiano."""
    def sha(*parti: bytes) -> str:
        h = hashlib.sha256()
        for p in parti:
            h.update(p)
        return h.hexdigest()[:20]

    d0 = cal.copertura[0][0]
    m, e, attesi = cal.griglia(d0, fino)
    giorni = [d0 - dt.timedelta(days=10) + dt.timedelta(days=k) for k in range((fino - d0).days + 11)]
    t0 = int(np.datetime64(d0 - dt.timedelta(days=3), "ns").astype(np.int64))
    ogni_7_minuti = np.arange(t0, TAGLIO_SIGILLO_NS, 7 * NS_MIN, dtype=np.int64)
    fuori_minuto = np.arange(t0 + 30_000_000_000, TAGLIO_SIGILLO_NS, 11 * NS_MIN + 7_000_000_000, dtype=np.int64)
    if cal.festivi_completi:
        lavorativo = sha(bytes(int(cal.lavorativo(x)) for x in giorni if d0 <= x <= fino))
    else:
        with pytest.raises(ConfigError, match="elenco completo"):
            cal.lavorativo(d0)
        lavorativo = "ConfigError"
    return {
        "griglia": sha(m.tobytes(), e.astype("datetime64[D]").astype(np.int64).tobytes(),
                       json.dumps(sorted((str(k), v) for k, v in attesi.items())).encode()),
        "minuti": int(m.size), "sessioni": len(attesi),
        "intervalli_locali": sha("|".join(f"{x}:{cal.intervalli_locali(x)!r}" for x in giorni).encode()),
        "etichette_ogni_7_minuti": sha(cal.etichette(ogni_7_minuti).astype(np.int64).tobytes()),
        "etichette_fuori_minuto": sha(cal.etichette(fuori_minuto).astype(np.int64).tobytes()),
        "locali": sha(cal.locali(ogni_7_minuti[::13]).astype("datetime64[ns]").astype(np.int64).tobytes()),
        "apertura_regolare": sha(cal.apertura_regolare_ns(np.unique(e)).astype("datetime64[ns]").astype(np.int64).tobytes()),
        "lavorativo": lavorativo}


# Impronte calcolate col calendario.py di PRIMA del regime (commit db5698d9, senza ``Regime``) sul cme.json sigillato
# (sha256 17406380…), uscita per uscita, FINO ALLA SESSIONE DEL 26/09/2025 e agli istanti prima del taglio (B9 della nota
# di chiarimento del 18/10/2026: le uscite estese coincidono al bit con le ufficiali sulle righe fino al 26/09/2025).
# Il confronto vecchio-nuovo è stato rifatto una tantum con questa stessa funzione: il calendario.py di git HEAD
# (db5698d9) e quello con il regime danno le stesse impronte nei sei gruppi; griglia, minuti, sessioni, apertura regolare
# e giorno lavorativo coincidono anche con le impronte sull'intera copertura sigillata (che finiva proprio al 26/09).
# Qui resta la guardia che lo ripete a ogni corsa dei test, sul cme.json che c'è.
IMPRONTE_SIGILLATE: dict[str, dict] = {
    "metalli": {
        "griglia": "72edd0f512c63bb9c560",
        "minuti": 3098280,
        "sessioni": 2255,
        "intervalli_locali": "79aa61fd2f9a0f6b0b95",
        "etichette_ogni_7_minuti": "534a85e13c8aef590b37",
        "etichette_fuori_minuto": "fe4b1f127a8025ab5c87",
        "locali": "6e884fbccf49aed9383f",
        "apertura_regolare": "deeba0c4ebd086f851b2",
        "lavorativo": "bd71119580e0520339b7",
    },
    "energia": {
        "griglia": "72edd0f512c63bb9c560",
        "minuti": 3098280,
        "sessioni": 2255,
        "intervalli_locali": "79aa61fd2f9a0f6b0b95",
        "etichette_ogni_7_minuti": "534a85e13c8aef590b37",
        "etichette_fuori_minuto": "fe4b1f127a8025ab5c87",
        "locali": "6e884fbccf49aed9383f",
        "apertura_regolare": "deeba0c4ebd086f851b2",
        "lavorativo": "bd71119580e0520339b7",
    },
    "equity": {
        "griglia": "0110aec1977cf75a0e61",
        "minuti": 3078330,
        "sessioni": 2257,
        "intervalli_locali": "d7f09586114d4475f278",
        "etichette_ogni_7_minuti": "534a85e13c8aef590b37",
        "etichette_fuori_minuto": "fe4b1f127a8025ab5c87",
        "locali": "6e884fbccf49aed9383f",
        "apertura_regolare": "5d78c6799a09ad1e79c7",
        "lavorativo": "cd3fc2ae6001b0dc1348",
    },
    "tassi": {
        "griglia": "397364f85d0b63fa456e",
        "minuti": 3095985,
        "sessioni": 2256,
        "intervalli_locali": "41cecd4c542a2a46c676",
        "etichette_ogni_7_minuti": "534a85e13c8aef590b37",
        "etichette_fuori_minuto": "fe4b1f127a8025ab5c87",
        "locali": "6e884fbccf49aed9383f",
        "apertura_regolare": "4d168ee55a0d42c6b232",
        "lavorativo": "cd3fc2ae6001b0dc1348",
    },
    "valute": {
        "griglia": "4ba895983a8f33a32258",
        "minuti": 3103950,
        "sessioni": 2257,
        "intervalli_locali": "2b42eaaae39a6efa50dd",
        "etichette_ogni_7_minuti": "534a85e13c8aef590b37",
        "etichette_fuori_minuto": "fe4b1f127a8025ab5c87",
        "locali": "6e884fbccf49aed9383f",
        "apertura_regolare": "5d78c6799a09ad1e79c7",
        "lavorativo": "ConfigError",
    },
    "cripto": {
        "griglia": "d0f8d8dc3cc8892e6fe0",
        "minuti": 2762865,
        "sessioni": 2009,
        "intervalli_locali": "f518612e620bceec2a8f",
        "etichette_ogni_7_minuti": "e9676c13f50667152f88",
        "etichette_fuori_minuto": "8c9fecca2116a008f505",
        "locali": "a58f7d5c82089d76b0de",
        "apertura_regolare": "0eb09f5022d15c3a4e67",
        "lavorativo": "ConfigError",
    },
}


@pytest.mark.parametrize("gruppo", GRUPPI)
def test_le_uscite_del_calendario_fino_al_26_settembre_2025_sono_quelle_di_prima_del_regime(gruppo):
    """Compatibilità al bit sul cme.json che c'è: fino alla sessione del 26/09/2025 ogni uscita è quella di prima, sia che
    il file sia ancora il sigillato (nessun regime) sia che sia stato esteso oltre il taglio. Mai un salto: un file cambiato
    si confronta, non si ignora."""
    c = Calendario.da_config(carica_json(CME_JSON), gruppo)
    assert all(r.primo_giorno > FINO_SIGILLO for r in c.regimi)       # un regime prima del taglio cambierebbe le righe vecchie
    assert impronte(c) == IMPRONTE_SIGILLATE[gruppo]


def cme_esteso_in_memoria() -> dict:
    """Il cme.json vero con la parte dopo il taglio riscritta in memoria: copertura fino al 31/12/2026, festivi sintetici dopo
    il 26/09/2025 e, per il gruppo cripto, un regime sintetico dal 29/05/2026. Il file su disco non si tocca: la guardia deve
    reggere a QUALUNQUE estensione, non solo a quella che c'è oggi."""
    dati = copy.deepcopy(carica_json(CME_JSON).dati)
    for g in dati["gruppi"].values():
        g["copertura"][0]["a"] = "2026-12-31"
        g["speciali"].update(festivo("2025-11-27", "2025-12-25", "2026-01-01", "2026-09-07"))
    dati["gruppi"]["cripto"]["regimi"] = [regime()]
    return dati


@pytest.mark.parametrize("gruppo", GRUPPI)
def test_l_estensione_di_cme_json_oltre_il_taglio_non_cambia_le_uscite_fino_al_26_settembre_2025(gruppo):
    """La guardia regge a un cme.json diverso dal sigillato (è il caso della preparazione): l'estensione cambia il dopo,
    non le impronte fino al 26/09/2025."""
    c = Calendario.da_config(Nodo(cme_esteso_in_memoria(), "cme_esteso.json"), gruppo)
    assert c.copertura[0][1] == dt.date(2026, 12, 31) and len(c.regimi) == (1 if gruppo == "cripto" else 0)
    assert c.intervalli_locali(dt.date(2025, 11, 27)) == []          # il dopo è cambiato davvero: un festivo senza sessione
    assert impronte(c) == IMPRONTE_SIGILLATE[gruppo]


# ------------------------------------------------------------------------------------------------ generatore di cme.json
@pytest.fixture(scope="module")
def generatore():
    """Il generatore importato per percorso, senza lasciare un ``__pycache__`` dentro docs/."""
    spec = importlib.util.spec_from_file_location("genera_cme_in_prova", GENERATORE)
    modulo = importlib.util.module_from_spec(spec)
    prima, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(modulo)
    finally:
        sys.dont_write_bytecode = prima
    return modulo


def test_il_generatore_riproduce_cme_json_al_byte(generatore, capsys):
    assert generatore.main([]) == 0
    prodotto = capsys.readouterr().out.encode("utf-8")
    assert prodotto == CME_JSON.read_bytes()
    assert hashlib.sha256(prodotto).hexdigest() == hashlib.sha256(CME_JSON.read_bytes()).hexdigest()


def test_il_regime_cripto_e_incorporato_nel_generatore_e_solo_nel_gruppo_cripto(generatore, capsys):
    """Una sola strada: gli orari del regime stanno nel generatore (``REGIMI_CRIPTO``), con la fonte; l'uscita li porta nel
    gruppo cripto subito dopo le pause programmate, e gli altri gruppi non hanno la chiave."""
    assert generatore.main([]) == 0
    cal = json.loads(capsys.readouterr().out)
    assert [g for g, v in cal["gruppi"].items() if "regimi" in v] == ["cripto"]
    cripto = cal["gruppi"]["cripto"]
    assert cripto["regimi"] == generatore.REGIMI_CRIPTO and len(cripto["regimi"]) == 1
    assert list(cripto).index("regimi") == list(cripto).index("pause_programmate") + 1
    assert "Regime continuo" in cal["descrizione"]
    c = Calendario.da_config(Nodo(cal, "cme.json"), "cripto")
    assert c.regimi[0].dal == dt.datetime(2026, 5, 29, 16, 0) and etichetta(c, "2026-05-30 10:00") == "2026-06-01"


def test_il_generatore_non_ha_piu_l_opzione_dei_regimi_da_file(generatore, capsys):
    """La strada dei regimi da un file passato da fuori è chiusa: gli orari vengono dalle fonti scritte nel generatore."""
    with pytest.raises(SystemExit) as uscita:
        generatore.main(["--regimi-cripto", "x.json"])
    assert uscita.value.code == 2 and "unrecognized arguments" in capsys.readouterr().err
    assert not hasattr(generatore, "leggi_regimi")


@pytest.mark.parametrize("regimi, frammento", [
    # un «dal» lontano (venerdì 31/05/2030, giorno lavorativo): fuori da qualunque copertura del generatore
    ([regime(dal="2030-05-31 16:00")], "fuori dalla copertura"),
    ([regime(dal="2026-05-29 17:00")], "cambio di data"),
    ([regime(cambio_data="6:5")], "orario non valido"),                # il generatore rilegge col caricatore: larghezza fissa
    ([regime(dal="2026-5-29 16:00")], "istante non valido"),
    ([regime(tipo="altro")], "non gestito"),
    ([regime(fonte="")], "testo non vuoto"),
    ([], "elenco non vuoto"),
    ({"dal": "2026-05-29 16:00"}, "elenco non vuoto"),
])
def test_il_generatore_non_scrive_un_regime_che_il_caricatore_non_leggerebbe(generatore, capsys, monkeypatch, regimi,
                                                                              frammento):
    monkeypatch.setattr(generatore, "REGIMI_CRIPTO", regimi)
    with pytest.raises(SystemExit) as uscita:
        generatore.main([])
    assert uscita.value.code == 2
    catturato = capsys.readouterr()
    assert catturato.out == "" and frammento in catturato.err          # niente a stdout: nessun cme.json a metà


def test_regime_continuo_del_generatore_ha_la_forma_che_legge_il_caricatore(generatore):
    r = generatore.regime_continuo("2026-05-29 16:00", "16:00", [{"giorni": [0, 1, 2, 3, 4], "inizio": "16:00", "fine": "17:00"}],
                                   [{"giorno_settimana": 5, "inizio": "12:00", "fine": "14:00"}], "sintetica")
    assert list(r) == ["dal", "tipo", "cambio_data", "pause_giornaliere", "manutenzioni", "fonte"] and r["tipo"] == "continuo"
    assert generatore.controlla_regimi([r]) == [r]
    assert "nota" in generatore.regime_continuo("2026-05-29 16:00", "16:00", [], [], "s", nota="n")
    ordinato = generatore.controlla_regimi([dict(reversed(list(r.items())))])      # ordine canonico delle chiavi
    assert list(ordinato[0]) == list(r)


def test_con_regimi_inserisce_il_blocco_dopo_le_pause_programmate_e_non_sparisce_in_silenzio(generatore):
    gruppo = {"copertura": [], "speciali": {}, "pause_programmate": [], "festivi_completi": False, "nota_festivi": "x"}
    con = generatore.con_regimi(gruppo, [regime()])
    assert list(con) == ["copertura", "speciali", "pause_programmate", "regimi", "festivi_completi", "nota_festivi"]
    assert con["regimi"] == [regime()] and "regimi" not in gruppo                  # una copia: il gruppo non cambia
    senza_ancora = {k: v for k, v in gruppo.items() if k != "pause_programmate"}
    with pytest.raises(ValueError, match="chiave d'ancoraggio «pause_programmate»"):
        generatore.con_regimi(senza_ancora, [regime()])                           # prima il blocco spariva e basta
    with pytest.raises(ValueError, match="ha già una chiave «regimi»"):
        generatore.con_regimi(con, [regime()])


def test_il_generatore_si_ferma_se_il_gruppo_non_ha_la_chiave_d_ancoraggio(generatore, capsys, monkeypatch):
    """Se il gruppo cripto non avesse ``pause_programmate`` il blocco dei regimi non avrebbe dove entrare: il generatore esce
    con 2 invece di scrivere, senza dirlo, un calendario senza regimi."""
    vera = generatore.con_regimi
    monkeypatch.setattr(generatore, "con_regimi",
                        lambda gruppo, regimi: vera({k: v for k, v in gruppo.items() if k != "pause_programmate"}, regimi))
    with pytest.raises(SystemExit) as uscita:
        generatore.main([])
    catturato = capsys.readouterr()
    assert uscita.value.code == 2 and catturato.out == "" and "pause_programmate" in catturato.err


# ------------------------------------------------------------------------------------------------ --out e scrittura atomica
def senza_temporanei(cartella: Path, *attesi: str) -> bool:
    """Nella cartella ci sono solo i file attesi (nessun file temporaneo rimasto)."""
    return sorted(p.name for p in cartella.iterdir()) == sorted(attesi)


def test_out_scrive_gli_stessi_byte_dello_stdout_senza_stampare_e_senza_temporanei(generatore, capsys, tmp_path):
    generatore.main([])
    su_stdout = capsys.readouterr().out.encode("utf-8")
    destinazione = tmp_path / "cme.json"
    assert generatore.main(["--out", str(destinazione)]) == 0
    assert capsys.readouterr().out == ""                                           # con --out lo stdout resta vuoto
    assert destinazione.read_bytes() == su_stdout == CME_JSON.read_bytes()
    assert stat.S_IMODE(destinazione.stat().st_mode) == 0o644 and senza_temporanei(tmp_path, "cme.json")


def test_out_sostituisce_un_file_esistente_e_ne_tiene_i_permessi(generatore, tmp_path):
    destinazione = tmp_path / "cme.json"
    destinazione.write_text("vecchio contenuto", encoding="utf-8")
    os.chmod(destinazione, 0o640)
    assert generatore.main(["--out", str(destinazione)]) == 0
    assert destinazione.read_bytes() == CME_JSON.read_bytes()
    assert stat.S_IMODE(destinazione.stat().st_mode) == 0o640 and senza_temporanei(tmp_path, "cme.json")


@pytest.mark.parametrize("regimi, argomenti, frammento", [
    ([], [], "elenco non vuoto"),                                                     # regimi malformati
    ([regime(dal="2030-05-31 16:00")], [], "fuori dalla copertura"),                  # «dal» che il calendario non riconosce
    ([regime(cambio_data="6:5")], [], "orario non valido"),                           # «6:5» dopo la rilettura
    (None, ["--opzione-che-non-esiste"], "unrecognized arguments"),                   # errore di argparse stesso
])
def test_con_out_un_errore_esce_con_2_e_lascia_il_file_di_destinazione_com_era(generatore, capsys, tmp_path, monkeypatch,
                                                                              regimi, argomenti, frammento):
    """Il difetto del redirect: ``> cme.json`` azzera il file prima che il generatore giri, e un errore lo lascia vuoto.
    Con ``--out`` un file di destinazione già buono resta com'era, byte per byte, e non resta nessun temporaneo."""
    if regimi is not None:
        monkeypatch.setattr(generatore, "REGIMI_CRIPTO", regimi)
    uscite = tmp_path / "out"
    uscite.mkdir()
    destinazione = uscite / "cme.json"
    destinazione.write_bytes(b'{"gruppi": "il cme.json buono"}\n')
    prima = destinazione.read_bytes()
    with pytest.raises(SystemExit) as uscita:
        generatore.main(argomenti + ["--out", str(destinazione)])
    catturato = capsys.readouterr()
    assert uscita.value.code == 2 and catturato.out == "" and frammento in catturato.err
    assert destinazione.read_bytes() == prima and senza_temporanei(uscite, "cme.json")


def test_con_out_una_cartella_che_non_c_e_non_si_crea_in_silenzio(generatore, capsys, tmp_path):
    with pytest.raises(SystemExit) as uscita:
        generatore.main(["--out", str(tmp_path / "manca" / "cme.json")])
    assert uscita.value.code == 2 and "scrittura non riuscita" in capsys.readouterr().err
    assert senza_temporanei(tmp_path)                                              # né la cartella né il file


def test_con_out_un_guasto_nel_rename_lascia_il_file_com_era_e_toglie_il_temporaneo(generatore, capsys, tmp_path,
                                                                                    monkeypatch):
    """Il rename è l'ultimo passo: se fallisce dopo la scrittura del temporaneo, il file di destinazione è ancora il
    vecchio e il temporaneo sparisce."""
    destinazione = tmp_path / "cme.json"
    destinazione.write_bytes(b"il cme.json buono\n")
    chiamate = []

    def rename_guasto(origine, dest):
        chiamate.append((Path(origine).name, Path(dest).name))
        assert Path(origine).read_bytes().startswith(b"{")                          # il temporaneo era già scritto per intero
        raise OSError(28, "No space left on device")

    with monkeypatch.context() as mp:
        mp.setattr(os, "replace", rename_guasto)
        with pytest.raises(SystemExit) as uscita:
            generatore.main(["--out", str(destinazione)])
    assert uscita.value.code == 2 and "No space left on device" in capsys.readouterr().err
    assert len(chiamate) == 1 and chiamate[0][1] == "cme.json"
    assert destinazione.read_bytes() == b"il cme.json buono\n" and senza_temporanei(tmp_path, "cme.json")


def test_scrivi_atomico_scrive_in_utf8_qualunque_sia_la_locale(generatore, tmp_path):
    destinazione = tmp_path / "x.json"
    generatore.scrivi_atomico(destinazione, '{"nota": "«festivo» è un giorno — non lavorativo"}\n')
    assert destinazione.read_bytes() == '{"nota": "«festivo» è un giorno — non lavorativo"}\n'.encode("utf-8")
    assert senza_temporanei(tmp_path, "x.json")
