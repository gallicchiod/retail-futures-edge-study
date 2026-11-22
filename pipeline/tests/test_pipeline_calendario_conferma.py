"""Test del calendario CME esteso al periodo di conferma (27/09/2025 - 16/10/2026) e dell'elenco delle interruzioni dichiarate.

Nessun dato di mercato: solo il ``cme.json`` e il file delle interruzioni, in sola lettura. Ogni numero atteso è scritto
qui a mano dalla ricerca del 18/10/2026 (orari pubblicati dalle fonti), mai ricavato dal generatore sotto prova; le
sessioni del regime cripto si confrontano con un oracolo minuto per minuto che applica la regola scritta, non il codice.
"""
from __future__ import annotations

import copy
import datetime as dt
import hashlib
import json
import re
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from pipeline.comune.calendario import NS_MIN, Calendario
from pipeline.comune.config import CARTELLA_CONFIG, Nodo, carica_json
from pipeline.s01_dati.eccezioni import RegimeSenzaPrezzi, verifica_mercati_noti

RADICE = Path(__file__).resolve().parents[2]
CME_JSON = CARTELLA_CONFIG / "calendario" / "cme.json"
INTERRUZIONI = RADICE / "pipeline" / "tools" / "conferma" / "interruzioni_dichiarate.json"
GRUPPI = ("metalli", "energia", "equity", "tassi", "valute", "cripto")
FINO_SIGILLO = "2025-09-26"
CT, UTC = ZoneInfo("America/Chicago"), dt.timezone.utc


@pytest.fixture(scope="module")
def dati() -> dict:
    return carica_json(CME_JSON).dati


@pytest.fixture(scope="module")
def cal(dati) -> dict[str, Calendario]:
    return {g: Calendario.da_config(Nodo(copy.deepcopy(dati), "cme.json"), g) for g in GRUPPI}


def utc_ns(locale: str) -> int:
    """Istante locale di Chicago «AAAA-MM-GG HH:MM» → ns UTC."""
    return int(pd.Timestamp(locale).tz_localize(CT).tz_convert("UTC").value)


# ------------------------------------------------------------------------------------------------ guardia d'impronta
# (numero di voci, sha256 a 20 caratteri) delle voci speciali fino al 26/09/2025 di ogni gruppo, calcolato sul cme.json
# sigillato (sha256 17406380…, commit db5698d9): il file esteso deve portare le stesse voci, byte per byte.
SPECIALI_SIGILLATE = {
    "metalli": (94, "ed8e2b55f6217cc72a21"), "energia": (94, "ed8e2b55f6217cc72a21"),
    "equity": (102, "f9b047dadb21ae858cbe"), "tassi": (96, "60e272da58cb99985d46"),
    "valute": (68, "89e0be49328babff0d96"), "cripto": (61, "1989703d93b2d8648c8a"),
}
PAUSA_EQUITY = {"dal": "2017-01-01", "al": "2021-06-25", "inizio": "15:15", "fine": "15:30"}


def impronta_speciali(speciali: dict) -> tuple[int, str]:
    vecchie = {d: v for d, v in speciali.items() if d <= FINO_SIGILLO}
    return len(vecchie), hashlib.sha256(json.dumps(vecchie, ensure_ascii=False).encode()).hexdigest()[:20]


@pytest.mark.parametrize("gruppo", GRUPPI)
def test_le_voci_speciali_fino_al_26_settembre_2025_sono_quelle_del_file_sigillato(gruppo, dati):
    """Il cme.json esteso porta, fino al 26/09/2025, le stesse voci del sigillato: stesse date, stesso ordine, stesso
    contenuto (intervalli, nota, fonte, festivo), e il resto del gruppo (inizio della copertura, pause, completezza dei
    festivi) è quello di prima. Le impronte delle USCITE del calendario (griglia, etichette, intervalli, apertura regolare,
    giorno lavorativo) stanno in ``test_pipeline_calendario_regimi.py`` (``IMPRONTE_SIGILLATE``): insieme sono la guardia
    «fino al 26/09/2025 il calendario esteso è quello sigillato»."""
    g = dati["gruppi"][gruppo]
    assert impronta_speciali(g["speciali"]) == SPECIALI_SIGILLATE[gruppo]
    assert g["copertura"][0]["da"] == ("2017-12-18" if gruppo == "cripto" else "2017-01-01")
    assert g["festivi_completi"] is (gruppo not in ("valute", "cripto"))
    pause = g["pause_programmate"]
    assert (len(pause) == 1 and {k: pause[0][k] for k in PAUSA_EQUITY} == PAUSA_EQUITY) if gruppo == "equity" else pause == []
    assert all(g["speciali"][d]["fonte"] for d in g["speciali"])


def test_i_parametri_di_testa_del_calendario_sono_quelli_di_prima(dati):
    assert (dati["fuso"], dati["apertura"], dati["chiusura"], dati["giorni_di_negoziazione"]) == \
        ("America/Chicago", "17:00", "16:00", [0, 1, 2, 3, 4])


@pytest.mark.parametrize("gruppo", GRUPPI)
def test_la_copertura_arriva_al_17_ottobre_2026(gruppo, dati):
    copertura = dati["gruppi"][gruppo]["copertura"]
    assert len(copertura) == 1 and copertura[0]["a"] == "2026-10-17"


# ------------------------------------------------------------------------------------------------ voci nuove, una per una
# Atteso scritto a mano dalla ricerca del 18/10/2026: giorno → {gruppo: chiusura «HH:MM» della sessione (che parte dalle
# 17:00 del giorno prima), oppure None = nessun minuto aperto con quell'etichetta}, e il flag «festivo». Un gruppo che non
# compare non ha la voce (chiude alla pausa regolare delle 16:00, oppure il giorno è regolare).
IDX_TAS_12 = {"equity": "12:00", "tassi": "12:00"}
MET_ENE_1330 = {"metalli": "13:30", "energia": "13:30"}
TUTTI_CHIUSI = {g: None for g in GRUPPI}
VOCI_ATTESE = {
    "2025-11-27": ({**IDX_TAS_12, **MET_ENE_1330}, True),                                   # Thanksgiving
    "2025-11-28": ({"equity": "12:15", "tassi": "12:15", "metalli": "13:45", "energia": "13:45", "valute": "13:45",
                    "cripto": "13:45"}, False),                                              # venerdì dopo
    "2025-12-24": ({"equity": "12:15", "tassi": "12:15", "metalli": "12:45", "energia": "12:45", "valute": "12:45",
                    "cripto": "12:45"}, False),                                              # vigilia di Natale
    "2025-12-25": (TUTTI_CHIUSI, True),
    "2026-01-01": (TUTTI_CHIUSI, True),
    "2026-01-19": ({**IDX_TAS_12, **MET_ENE_1330}, True),                                   # MLK
    "2026-02-16": ({**IDX_TAS_12, **MET_ENE_1330}, True),                                   # Presidents' Day
    "2026-04-03": ({"equity": "08:15", "tassi": "10:15", "valute": "10:15", "cripto": "10:15", "metalli": None,
                    "energia": None}, True),                                                 # Venerdì santo
    "2026-05-25": ({**IDX_TAS_12, **MET_ENE_1330}, True),                                   # Memorial Day
    "2026-06-19": ({**IDX_TAS_12, "metalli": "12:00", "energia": "12:00", "valute": "12:00", "cripto": None}, True),
    "2026-07-03": ({**IDX_TAS_12, "metalli": "12:00", "energia": "12:00", "valute": "12:00", "cripto": None}, True),
    "2026-09-07": ({**IDX_TAS_12, **MET_ENE_1330, "cripto": None}, True),                   # Labor Day
}
VOCE_PRIMO_GIORNO = ("2026-06-01", [["2026-05-29 16:30", "2026-05-30 02:00"], ["2026-05-30 04:00", "2026-06-01 16:00"]])


def nuove(dati: dict, gruppo: str) -> dict:
    return {d: v for d, v in dati["gruppi"][gruppo]["speciali"].items() if d > FINO_SIGILLO}


@pytest.mark.parametrize("gruppo", GRUPPI)
def test_le_voci_nuove_sono_tutte_e_sole_quelle_pubblicate(gruppo, dati):
    attese = {d: (g[gruppo], f) for d, (g, f) in VOCI_ATTESE.items() if gruppo in g}
    trovate = nuove(dati, gruppo)
    if gruppo == "cripto":
        assert trovate.pop(VOCE_PRIMO_GIORNO[0])["intervalli"] == VOCE_PRIMO_GIORNO[1]
    assert sorted(trovate) == sorted(attese)
    for giorno, (chiusura, festivo) in attese.items():
        d = dt.date.fromisoformat(giorno)
        voce = trovate[giorno]
        prima = f"{d - dt.timedelta(days=1)} 17:00"
        assert voce["intervalli"] == ([] if chiusura is None else [[prima, f"{giorno} {chiusura}"]]), (gruppo, giorno)
        assert voce["festivo"] is festivo, (gruppo, giorno)


@pytest.mark.parametrize("gruppo", GRUPPI)
def test_ogni_voce_nuova_ha_fonte_con_indirizzo_e_giorno_di_consultazione_e_nessuna_e_solo_dato(gruppo, dati):
    for giorno, v in nuove(dati, gruppo).items():
        assert re.search(r"https?://\S+", v["fonte"]), (gruppo, giorno)
        assert "consultata il 18/10/2026" in v["fonte"], (gruppo, giorno)
        assert "SOLO DATO" not in v["fonte"] and "solo dato" not in v["nota"].lower(), (gruppo, giorno)
        assert v["fonte"] in dati["fonti"].values(), (gruppo, giorno)       # la fonte è una di quelle elencate in testa


def test_il_venerdi_del_ringraziamento_2025_dichiara_la_fonte_scartata_e_tiene_gli_orari(dati):
    """Revisione R1 (20/10/2026): phidiaspropfirm.com dà Equity Index e FX alle 12:15 CT; la voce la cita come fonte
    scartata, col perché (AMP e Phillip Nova: valute e cripto alle 13:45, come nel 2024 sigillato). Solo testo: le
    chiusure restano 12:15 per indici e tassi, 13:45 per gli altri gruppi."""
    attese = {"metalli": "13:45", "energia": "13:45", "equity": "12:15", "tassi": "12:15", "valute": "13:45",
              "cripto": "13:45"}
    for g, ora in attese.items():
        v = dati["gruppi"][g]["speciali"]["2025-11-28"]
        assert v["intervalli"] == [["2025-11-27 17:00", f"2025-11-28 {ora}"]], g
        fonte = v["fonte"].lower()
        assert "fonte scartata" in fonte and "phidiaspropfirm.com" in fonte, g
        assert "2024" in fonte.split("fonte scartata", 1)[1], g
    # il 2024 sigillato: valute e cripto chiudono con energia e metalli, non con gli indici
    for g in ("valute", "cripto"):
        assert dati["gruppi"][g]["speciali"]["2024-11-29"]["intervalli"][0][1].endswith("13:45"), g


def test_columbus_day_e_veterans_day_non_hanno_voci_e_la_fonte_dice_perche(dati):
    for g in GRUPPI:
        for giorno in ("2025-10-13", "2025-11-11", "2026-10-12"):
            assert giorno not in dati["gruppi"][g]["speciali"], (g, giorno)
    assert "nessun orario speciale" in dati["fonti"]["senza_voce_columbus_veterans"]


def test_nessun_giorno_di_fine_settimana_ha_una_voce_nuova(dati):
    for g in GRUPPI:
        for giorno in nuove(dati, g):
            assert dt.date.fromisoformat(giorno).weekday() < 5


@pytest.mark.parametrize("gruppo", ("metalli", "energia", "equity", "tassi"))
def test_ogni_festivo_dei_gruppi_completi_ha_la_sua_voce(gruppo, dati, cal):
    """I gruppi con l'elenco dei festivi completo hanno una voce per ogni festivo della borsa del periodo nuovo."""
    festivi = {d for d, (g, f) in VOCI_ATTESE.items() if f and gruppo in g}
    c = cal[gruppo]
    assert festivi <= {str(x) for x in c.festivi}
    for giorno in festivi:
        assert not c.lavorativo(dt.date.fromisoformat(giorno))
    for giorno in ("2025-10-13", "2025-11-11", "2025-11-28", "2025-12-24", "2025-12-31", "2026-07-02", "2026-10-12"):
        assert c.lavorativo(dt.date.fromisoformat(giorno)), giorno              # chiusure anticipate e giorni regolari


# ------------------------------------------------------------------------------------------------ minuti per sessione
def minuti_sessione(c: Calendario, giorno: str) -> int:
    d = dt.date.fromisoformat(giorno)
    return c.griglia(d, d)[2].get(d, 0)


@pytest.mark.parametrize("gruppo, giorno, atteso", [
    ("metalli", "2025-11-27", 20 * 60 + 30 - 0),       # mer 26/11 17:00 → gio 27/11 13:30 CT = 20 h 30
    ("metalli", "2025-11-28", 20 * 60 + 45),           # gio 17:00 → ven 13:45
    ("metalli", "2025-12-24", 19 * 60 + 45),           # mar 23/12 17:00 → mer 12:45
    ("metalli", "2025-12-25", 0),                      # chiuso
    ("metalli", "2025-12-26", 23 * 60),                # gio 25/12 17:00 → ven 16:00, regolare
    ("metalli", "2026-01-02", 23 * 60),                # gio 01/01 17:00 → ven 16:00
    ("equity", "2026-01-19", 19 * 60),                 # dom 18/01 17:00 → lun 12:00
    ("equity", "2026-01-20", 23 * 60),                 # lun 17:00 → mar 16:00
    ("equity", "2026-04-03", 15 * 60 + 15),            # gio 02/04 17:00 → ven 08:15
    ("tassi", "2026-04-03", 17 * 60 + 15),             # gio 17:00 → ven 10:15
    ("valute", "2026-04-03", 17 * 60 + 15),
    ("cripto", "2026-04-03", 17 * 60 + 15),            # ancora il regime a 5 giorni (il 24/7 parte il 29/05)
    ("energia", "2026-04-03", 0),
    ("metalli", "2026-04-03", 0),
    ("metalli", "2026-04-06", 23 * 60),                # dom 05/04 17:00 → lun 16:00: la riapertura dopo il Venerdì santo
    ("valute", "2026-06-19", 19 * 60),                 # gio 18/06 17:00 → ven 12:00
    ("equity", "2026-06-19", 19 * 60),
    ("metalli", "2026-06-22", 23 * 60),                # dom 21/06 17:00 → lun 16:00
    ("equity", "2026-07-03", 19 * 60),
    ("tassi", "2026-07-06", 23 * 60),
    ("metalli", "2026-07-02", 23 * 60),                # giorno regolare
    ("metalli", "2026-09-07", 20 * 60 + 30),           # dom 06/09 17:00 → lun 13:30
    ("valute", "2026-09-07", 23 * 60),                 # chiude alle 16:00, la pausa regolare: nessuna voce
    ("equity", "2026-10-13", 23 * 60),                 # il giorno dopo il Columbus Day: regolare
])
def test_minuti_di_sessione_dei_giorni_speciali(cal, gruppo, giorno, atteso):
    assert minuti_sessione(cal[gruppo], giorno) == atteso


# ------------------------------------------------------------------------------------------------ regime cripto vero
def test_il_regime_cripto_vero_ha_gli_orari_delle_fonti(cal, dati):
    r = cal["cripto"].regimi
    assert len(r) == 1
    r = r[0]
    assert r.dal == dt.datetime(2026, 5, 29, 16, 0) and r.cambio_data == dt.time(16, 0)
    assert [(sorted(f.giorni), f.inizio, f.fine) for f in r.pause_giornaliere] == [([0, 1, 2, 3, 4], dt.time(16, 0), dt.time(16, 2))]
    assert [(sorted(f.giorni), f.inizio, f.fine) for f in r.manutenzioni] == [([5], dt.time(2, 0), dt.time(4, 0))]
    assert all("regimi" not in dati["gruppi"][g] for g in GRUPPI if g != "cripto")
    assert "https://" in r.fonte and "24-7" in r.fonte


def oracolo_cripto(d0: dt.date, d1: dt.date) -> tuple[np.ndarray, np.ndarray]:
    """Minuti aperti e etichette del gruppo cripto dal 29/05/2026 16:00 CT, uno per uno, dalla regola scritta: pausa
    16:00-16:02 lun-ven, manutenzione sabato 02:00-04:00, manutenzione del primo giorno 16:00-16:30; etichetta = primo
    giorno lavorativo ≥ data(ora locale + 8 h); festivi 19/06, 03/07, 07/09/2026."""
    festivi = {dt.date(2026, 6, 19), dt.date(2026, 7, 3), dt.date(2026, 9, 7)}

    def etichetta(loc: dt.datetime) -> dt.date:
        d = (loc + dt.timedelta(hours=8)).date()
        while d.weekday() >= 5 or d in festivi:
            d += dt.timedelta(days=1)
        return d

    def aperto(loc: dt.datetime) -> bool:
        if dt.datetime(2026, 5, 29, 16, 0) <= loc < dt.datetime(2026, 5, 29, 16, 30):
            return False
        if loc.weekday() < 5 and dt.time(16, 0) <= loc.time() < dt.time(16, 2):
            return False
        return not (loc.weekday() == 5 and dt.time(2, 0) <= loc.time() < dt.time(4, 0))

    # dal 29/05 16:00 CDT (21:00 UTC) alle 16:00 CDT dell'ultimo giorno
    k0 = int(dt.datetime(2026, 5, 29, 21, 0, tzinfo=UTC).timestamp()) // 60
    k1 = int(dt.datetime(d1.year, d1.month, d1.day, 21, 0, tzinfo=UTC).timestamp()) // 60
    minuti, etichette = [], []
    for k in range(k0, k1):
        loc = dt.datetime.fromtimestamp(k * 60, UTC).astimezone(CT).replace(tzinfo=None)
        if aperto(loc):
            minuti.append(k * 60 * 10**9)
            etichette.append(etichetta(loc))
    return np.array(minuti, dtype=np.int64), np.array(etichette, dtype="datetime64[D]")


def test_la_griglia_cripto_dal_regime_coincide_con_l_oracolo_minuto_per_minuto(cal):
    """Dal lunedì 01/06 al venerdì 16/10/2026 (estate legale tutto il periodo): stessi minuti, stesse etichette."""
    m, e, att = cal["cripto"].griglia(dt.date(2026, 6, 1), dt.date(2026, 10, 16))
    om, oe = oracolo_cripto(dt.date(2026, 6, 1), dt.date(2026, 10, 16))
    assert np.array_equal(m, om) and np.array_equal(e, oe)
    assert len(att) == 97 and sum(att.values()) == m.size


def test_le_etichette_cripto_di_ogni_minuto_chiuso_o_aperto_coincidono_con_l_oracolo(cal):
    c = cal["cripto"]
    k0 = int(dt.datetime(2026, 5, 29, 21, 0, tzinfo=UTC).timestamp()) // 60
    k1 = int(dt.datetime(2026, 10, 16, 21, 0, tzinfo=UTC).timestamp()) // 60
    ts = np.arange(k0, k1, dtype=np.int64) * NS_MIN
    et = c.etichette(ts)
    om, oe = oracolo_cripto(dt.date(2026, 6, 1), dt.date(2026, 10, 16))
    assert np.array_equal(et[np.isin(ts, om)], oe)               # i minuti aperti hanno l'etichetta dell'oracolo
    assert not np.any(et < np.datetime64("2026-06-01"))          # dal «dal» nessuna etichetta torna indietro


@pytest.mark.parametrize("giorno, atteso", [
    ("2026-06-01", 570 + 3600),        # ven 29/05 16:30 → sab 02:00 (570) + sab 04:00 → lun 16:00 (60 h = 3600)
    ("2026-06-02", 1438),              # lun 16:02 → mar 16:00
    ("2026-06-08", 72 * 60 - 2 - 120),  # lunedì tipico: 72 h meno la pausa del venerdì e la manutenzione del sabato
    ("2026-06-22", 96 * 60 - 2 - 2 - 120),    # ven 19/06 festivo: da gio 18/06 16:00, pause di giovedì e venerdì
    ("2026-07-06", 96 * 60 - 2 - 2 - 120),    # ven 03/07 festivo
    ("2026-09-08", 96 * 60 - 2 - 2 - 120),    # lun 07/09 festivo: da ven 04/09 16:00, pausa del venerdì e del lunedì
    ("2026-06-19", 0), ("2026-07-03", 0), ("2026-09-07", 0),      # i festivi non hanno una sessione loro
])
def test_minuti_delle_sessioni_cripto_del_regime(cal, giorno, atteso):
    assert minuti_sessione(cal["cripto"], giorno) == atteso


@pytest.mark.parametrize("locale, atteso", [
    ("2026-05-29 15:59", "2026-05-29"),    # ultima sessione del vecchio regime
    ("2026-05-29 16:30", "2026-06-01"),    # la prima barra del regime: etichetta del lunedì
    ("2026-05-30 10:00", "2026-06-01"), ("2026-05-31 20:00", "2026-06-01"), ("2026-06-01 15:59", "2026-06-01"),
    ("2026-06-01 16:02", "2026-06-02"),
    ("2026-06-18 16:02", "2026-06-22"),    # giovedì dopo la pausa: il venerdì 19/06 è festivo
    ("2026-06-19 12:00", "2026-06-22"), ("2026-06-19 16:02", "2026-06-22"), ("2026-06-22 15:59", "2026-06-22"),
    ("2026-07-02 15:59", "2026-07-02"), ("2026-07-02 16:02", "2026-07-06"), ("2026-07-03 12:00", "2026-07-06"),
    ("2026-09-04 16:03", "2026-09-08"), ("2026-09-07 16:03", "2026-09-08"), ("2026-09-08 16:03", "2026-09-09"),
    ("2026-10-16 15:59", "2026-10-16"), ("2026-10-16 16:02", "2026-10-19"),
])
def test_etichette_cripto_di_istanti_scelti(cal, locale, atteso):
    assert str(cal["cripto"].etichette(np.array([utc_ns(locale)]))[0]) == atteso


def test_la_manutenzione_del_sabato_e_la_pausa_del_lunedi_festivo_sono_chiuse_e_il_resto_e_aperto(cal):
    m, _e, _a = cal["cripto"].griglia(dt.date(2026, 9, 8), dt.date(2026, 9, 8))
    aperti = set((m // NS_MIN).tolist())
    for locale, e_aperto in [("2026-09-05 01:59", True), ("2026-09-05 02:00", False), ("2026-09-05 03:59", False),
                             ("2026-09-05 04:00", True), ("2026-09-07 15:59", True), ("2026-09-07 16:00", False),
                             ("2026-09-07 16:01", False), ("2026-09-07 16:02", True), ("2026-09-06 12:00", True),
                             ("2026-09-04 16:01", False), ("2026-09-04 16:02", True)]:
        assert (utc_ns(locale) // NS_MIN in aperti) is e_aperto, locale


def test_la_manutenzione_estesa_del_primo_giorno_chiude_fino_alle_16_30(cal):
    m, _e, _a = cal["cripto"].griglia(dt.date(2026, 6, 1), dt.date(2026, 6, 1))
    aperti = set((m // NS_MIN).tolist())
    for locale, e_aperto in [("2026-05-29 16:02", False), ("2026-05-29 16:29", False), ("2026-05-29 16:30", True),
                             ("2026-05-30 01:59", True), ("2026-05-30 02:00", False), ("2026-05-30 04:00", True)]:
        assert (utc_ns(locale) // NS_MIN in aperti) is e_aperto, locale


# ------------------------------------------------------------------------------------------------ interruzioni dichiarate
@pytest.fixture(scope="module")
def interruzioni() -> list[dict]:
    return json.loads(INTERRUZIONI.read_text(encoding="utf-8"))


def test_le_interruzioni_dichiarate_si_leggono_col_caricatore_delle_eccezioni(interruzioni):
    """Il file è un elenco di oggetti {id, da, a, fonte, consultata, descrizione, mercati}: lo legge il caricatore vero
    delle eccezioni (istanti ISO con fuso, id non ripetuti, «da» dal taglio in poi, mercati obbligatori)."""
    assert isinstance(interruzioni, list) and len(interruzioni) == 3
    assert all(sorted(v) == sorted(["id", "da", "a", "fonte", "consultata", "descrizione", "mercati"])
               for v in interruzioni)
    nodo = Nodo({"solo_tempi_dal": "2025-09-28T00:00:00+00:00", "interruzioni_dichiarate": interruzioni}, "comune.json")
    regime = RegimeSenzaPrezzi.da_nodo(nodo)
    assert [i.id for i in regime.interruzioni] == [v["id"] for v in interruzioni]


def test_le_interruzioni_dichiarate_dicono_gli_orari_della_ricerca(interruzioni):
    per_id = {v["id"]: v for v in interruzioni}
    guasto = per_id["globex_20251127_guasto_raffreddamento_chi1"]
    assert (guasto["da"], guasto["a"]) == ("2025-11-27T20:36:00-06:00", "2025-11-28T07:30:00-06:00")
    # 20:36 CT = 02:36 UTC del 28/11 (inverno, UTC-6); la ripresa 07:30 CT = 13:30 UTC; durata 10 h 54
    assert pd.Timestamp(guasto["da"]).tz_convert("UTC") == pd.Timestamp("2025-11-28T02:36:00Z")
    assert pd.Timestamp(guasto["a"]).tz_convert("UTC") == pd.Timestamp("2025-11-28T13:30:00Z")
    assert guasto["mercati"] == ["GC", "CL", "NG", "ES", "NQ", "ZN", "6E", "BTC"]
    metalli = per_id["globex_20260225_metalli"]
    assert (metalli["da"], metalli["a"]) == ("2026-02-25T12:15:00-06:00", "2026-02-25T13:45:00-06:00")
    assert metalli["mercati"] == ["GC"]
    gas = per_id["globex_20260225_gas_naturale"]
    assert (gas["da"], gas["a"]) == ("2026-02-25T12:15:00-06:00", "2026-02-25T12:50:00-06:00")
    assert gas["mercati"] == ["NG"]


def test_le_interruzioni_dichiarano_solo_asset_della_config(interruzioni):
    """Un nome sbagliato in «mercati» (per esempio MGC invece di GC) farebbe sparire l'interruzione in silenzio."""
    noti = {p.stem for p in (RADICE / "pipeline" / "config" / "asset").glob("*.json")}
    for v in interruzioni:
        assert set(v["mercati"]) <= noti, v["id"]
    # lo stesso controllo del codice (proponi e accetta_conferma), sulla cartella di config vera
    nodo = Nodo({"solo_tempi_dal": "2025-09-28T00:00:00+00:00", "interruzioni_dichiarate": interruzioni}, "comune.json")
    verifica_mercati_noti(RegimeSenzaPrezzi.da_nodo(nodo), CARTELLA_CONFIG)


PAROLE_VIETATE = re.compile(r"\b(?:rall|plung|slump|soar|surg|tumbl|jump|drop|fell|rose|record|high|low|gain|loss|"
                            r"ounce|oncia|rialz|ribass|prezz|price|usd|worst|best|moment)\w*|[$%]", re.IGNORECASE)


def test_le_fonti_delle_interruzioni_non_dicono_nulla_dei_prezzi_del_periodo_chiuso(interruzioni):
    """NOTA2 D3.2 e NOTA3 F14: la fonte finisce nel perché delle proposte del periodo chiuso, che ammette solo tempi,
    conteggi e indirizzi. Nessuna parola di direzione o livello di prezzo, né giudizio sul mercato del periodo (uno slug
    «…worst-possible-moment»), né nell'indirizzo né nel testo."""
    for v in interruzioni:
        for campo in ("fonte", "descrizione"):
            assert not PAROLE_VIETATE.search(v[campo]), (v["id"], campo, PAROLE_VIETATE.search(v[campo]).group(0))


def test_le_parole_vietate_intercettano_lo_slug_di_giudizio_tolto_dalle_fonti():
    """Lo slug tolto il 20/10/2026 (revisione R1) giudica il mercato del periodo chiuso: il filtro deve fermarlo."""
    slug = ("https://www.financemagnates.com/forex/cme-breaks-down-again-and-this-time-it-happened-at-the-"
            "worst-possible-moment/")
    assert PAROLE_VIETATE.search(slug).group(0).lower() == "worst"
    assert PAROLE_VIETATE.search("the best moment") and PAROLE_VIETATE.search("at this moment")


def test_le_fonti_delle_interruzioni_sono_quelle_con_slug_neutri(interruzioni):
    """Revisione R1 (20/10/2026): niente Finance Magnates; restano FNN e MarketScreener per il 25/02, The TRADE, The DESK,
    Kitco/Reuters e NST per il 27-28/11."""
    domini = {v["id"]: set(re.findall(r"https://(?:www\.)?([^/\s]+)/", v["fonte"])) for v in interruzioni}
    assert domini["globex_20251127_guasto_raffreddamento_chi1"] == {"thetradenews.com", "fi-desk.com", "kitco.com",
                                                                     "nst.com.my"}
    for id_ in ("globex_20260225_metalli", "globex_20260225_gas_naturale"):
        assert domini[id_] == {"finnewsnetwork.com.au", "marketscreener.com"}, id_


def test_le_interruzioni_hanno_fonti_con_indirizzo_e_non_sono_nel_calendario_degli_orari(interruzioni, dati):
    for v in interruzioni:
        assert re.search(r"https://\S+", v["fonte"]) and v["consultata"] in ("2026-10-18", "2026-10-20")
        assert pd.Timestamp(v["da"]).tzinfo is not None and pd.Timestamp(v["a"]).tzinfo is not None
        assert pd.Timestamp(v["da"]) >= pd.Timestamp("2025-09-28T00:00:00Z") and pd.Timestamp(v["da"]) < pd.Timestamp(v["a"])
        assert v["consultata"] <= "2026-10-20"
    # nessuna voce degli orari porta il guasto: il 28/11 ha le sue chiusure programmate, il calendario non sa del fermo
    for g in GRUPPI:
        voce = dati["gruppi"][g]["speciali"].get("2025-11-28")
        if voce:
            assert voce["intervalli"][0][1] in ("2025-11-28 12:15", "2025-11-28 13:45")
    assert "interruzioni_dichiarate.json" in dati["descrizione"]


def test_le_interruzioni_cadono_dentro_minuti_che_il_calendario_dichiara_aperti(interruzioni, cal):
    """Un'interruzione dichiarata spiega un buco in un'ora che il calendario dà per aperta: se il calendario la desse per
    chiusa non ci sarebbe niente da spiegare. Il guasto del 27-28/11 tocca la sessione del 28/11 di ogni gruppo, quello del
    25/02 la sessione dei metalli e quella dell'energia (gas naturale)."""
    def aperti(gruppo: str, giorno: str) -> set[int]:
        d = dt.date.fromisoformat(giorno)
        return set((cal[gruppo].griglia(d, d)[0] // NS_MIN).tolist())

    guasto, metalli, gas = interruzioni
    da, a = (int(pd.Timestamp(guasto[k]).value) // NS_MIN for k in ("da", "a"))
    for g in GRUPPI:
        sessione = aperti(g, "2025-11-28")
        nel_buco = {k for k in sessione if da <= k < a}
        # le sessioni dal 17:00 di giovedì: il buco dalle 20:36 CT in poi ricade nei minuti aperti fino alla chiusura anticipata
        assert nel_buco and min(nel_buco) == da, g
    da, a = (int(pd.Timestamp(metalli[k]).value) // NS_MIN for k in ("da", "a"))
    assert all(k in aperti("metalli", "2026-02-25") for k in range(da, a))
    da, a = (int(pd.Timestamp(gas[k]).value) // NS_MIN for k in ("da", "a"))
    assert all(k in aperti("energia", "2026-02-25") for k in range(da, a))


# ------------------------------------------------------------------------------------------------ generatore
@pytest.fixture(scope="module")
def generatore():
    """Il generatore importato per percorso, senza lasciare un ``__pycache__`` dentro docs/."""
    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location("genera_cme_conferma_in_prova",
                                                  RADICE / "pipeline" / "tools" / "calendario" / "genera_cme.py")
    modulo = importlib.util.module_from_spec(spec)
    prima, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(modulo)
    finally:
        sys.dont_write_bytecode = prima
    return modulo


def test_una_voce_nuova_su_un_giorno_che_ha_gia_una_voce_e_un_errore(generatore, monkeypatch):
    """Il generatore non sovrascrive in silenzio: una riga di ``VOCI_NUOVE`` su una data già presa (da un'altra riga, o dalle
    regole degli anni sigillati) ferma tutto. Il difetto trovato con le mutazioni: il controllo cercava una data fra chiavi
    di testo e non scattava mai."""
    monkeypatch.setattr(generatore, "VOCI_NUOVE", generatore.VOCI_NUOVE + (generatore.VOCI_NUOVE[0],))
    with pytest.raises(ValueError, match="già una voce"):
        generatore.voci("equity")
    # il 04/07/2025 ha una voce delle regole sigillate (equity: sosta alle 12:00)
    riga = (dt.date(2025, 7, 4), ("equity",), "12:00", "x", "mlk_2026", True)
    monkeypatch.setattr(generatore, "VOCI_NUOVE", (riga,))
    with pytest.raises(ValueError, match="già una voce"):
        generatore.voci("equity")
    monkeypatch.setattr(generatore, "VOCI_NUOVE", ())
    assert generatore.voci("equity")["2025-07-04"]["fonte"] == generatore.FONTI["indipendenza_2025"]


def test_le_regole_degli_anni_sigillati_non_producono_voci_dopo_il_26_settembre_2025(generatore, monkeypatch):
    monkeypatch.setattr(generatore, "VOCI_NUOVE", ())
    for g in GRUPPI:
        senza_tabella = {d for d in generatore.voci(g) if d > FINO_SIGILLO}
        assert senza_tabella == ({"2026-06-01"} if g == "cripto" else set()), g
