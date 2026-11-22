"""Test dello step 1 della pipeline pulita su dati sintetici (nessun dato vero, nessun file fuori da tmp_path)."""
from __future__ import annotations

import ast
import dataclasses
import datetime as dt
import json
import re
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from pipeline.comune import config as C
from pipeline.comune import taglio as T
from pipeline.comune.calendario import NS_MIN, Calendario
from pipeline.comune.costi import Specifiche
from pipeline.comune.fonti import Barre, Continuo, FinestraRoll, Quote
from pipeline.s01_dati.s1_2_continui import ControlloFallito, Eccezioni, Parametri, SecondaFonte, a_parquet, calcola

CT = ZoneInfo("America/Chicago")
PAR = Parametri(buco_max_min=30, quote_eta_max_min=5, spread_max_tick=50, salto_k_atr=20, salto_barre_atr=60,
                vuoto_estremo_min=60, tolleranza_griglia=1e-6)
SPEC = Specifiche(voce="X", tick=0.1, banda=(500.0, 8000.0))


def cal(pause=(), speciali=None) -> Calendario:
    """Calendario sintetico tipo CME, coperto dal 2017 al 2025."""
    return Calendario(fuso=CT, apertura=dt.time(17, 0), chiusura=dt.time(16, 0), giorni=frozenset(range(5)),
                      speciali=speciali or {}, pause=tuple(pause),
                      copertura=((dt.date(2017, 1, 1), dt.date(2025, 12, 31)),))


def utc_ns(locale: str) -> int:
    """«AAAA-MM-GG HH:MM» ora di Chicago → ns UTC."""
    return int(pd.Timestamp(locale).tz_localize(CT).tz_convert("UTC").value)


def barre_da_minuti(minuti_ns: np.ndarray, inst: np.ndarray | int = 7, base: float = 2000.0, passi=None) -> Barre:
    """Barre sintetiche sulla griglia del tick 0,1 con piccoli passi deterministici."""
    m = np.asarray(minuti_ns, dtype=np.int64)
    if passi is None:
        passi = np.tile([1, -1, 2, -2, 0], m.size // 5 + 1)[:m.size] * 0.1
    close = np.round(base + np.cumsum(passi), 1)
    open_ = np.round(np.r_[base, close[:-1]], 1)
    high = np.round(np.maximum(open_, close) + 0.1, 1)
    low = np.round(np.minimum(open_, close) - 0.1, 1)
    inst_a = np.full(m.size, inst, np.int64) if np.isscalar(inst) else np.asarray(inst, np.int64)
    return Barre(ts=m, open=open_, high=high, low=low, close=close, volume=np.full(m.size, 3, np.int64), inst=inst_a)


def continuo_fisso(*intervalli) -> Continuo:
    """Continuo sintetico: intervalli (inizio, fine, inst) per data UTC."""
    ini = np.array([np.datetime64(a, "D") for a, _b, _i in intervalli])
    fin = np.array([np.datetime64(b, "D") for _a, b, _i in intervalli])
    return Continuo(simbolo="X.v.0", inizio=ini, fine=fin, inst=np.array([i for *_r, i in intervalli], np.int64),
                    sha256_dbn=("0" * 64,))


def quote_ogni_minuto(da_ns: int, a_ns: int, inst: int = 9, mid: float = 2000.0) -> Quote:
    """Una quota per minuto, spread di un tick."""
    ts = np.arange(da_ns, a_ns + NS_MIN, NS_MIN, dtype=np.int64)
    return Quote(ts=ts, bid=np.full(ts.size, mid - 0.1), ask=np.full(ts.size, mid), inst=np.full(ts.size, inst, np.int64))


def esegui_calcola(b: Barre, q: Quote, c: Calendario, d0: dt.date, d1: dt.date, ric: Continuo, neg: Continuo,
                   codici=None, ecc=None, fino=None):
    return calcola(b, q, c, d0, d1, ric, neg, codici or {7: "XZ4", 8: "XG5"}, SPEC, SPEC,
                   ecc or Eccezioni(frozenset(), frozenset(), {}), PAR, {"15": 94}, fino)


def griglia_sessione(c: Calendario, giorno: dt.date) -> np.ndarray:
    return c.griglia(giorno, giorno)[0]


# --------------------------------------------------------------------------------------------- calendario e ora legale
def domeniche_cambio_ora() -> list[dt.date]:
    """Domeniche di cambio d'ora USA 2017-2025: seconda di marzo, prima di novembre."""
    out = []
    for anno in range(2017, 2026):
        marzo = [dt.date(anno, 3, d) for d in range(1, 32) if dt.date(anno, 3, d).weekday() == 6]
        novembre = [dt.date(anno, 11, d) for d in range(1, 31) if dt.date(anno, 11, d).weekday() == 6]
        out += [marzo[1], novembre[0]]
    return out


@pytest.mark.parametrize("domenica", domeniche_cambio_ora())
def test_una_sola_etichetta_nelle_domeniche_di_cambio_ora(domenica: dt.date):
    c = cal()
    lunedi = domenica + dt.timedelta(days=1)
    istanti = [f"{domenica} 17:00", f"{domenica} 18:00", f"{domenica} 23:59", f"{lunedi} 00:00", f"{lunedi} 09:00",
               f"{lunedi} 15:59"]
    et = c.etichette(np.array([utc_ns(x) for x in istanti]))
    assert set(et.astype("datetime64[D]").tolist()) == {lunedi}


def test_sessione_regolare_ha_1380_minuti_e_la_pausa_programmata_15():
    giorno = dt.date(2020, 6, 2)
    assert griglia_sessione(cal(), giorno).size == 1380
    con_pausa = cal(pause=[(dt.date(2017, 1, 1), dt.date(2021, 6, 25), dt.time(15, 15), dt.time(15, 30))])
    g = griglia_sessione(con_pausa, giorno)
    assert g.size == 1365
    assert utc_ns(f"{giorno} 15:20") not in set(g.tolist())
    assert griglia_sessione(con_pausa, dt.date(2021, 6, 28)).size == 1380


def test_giorno_speciale_chiuso_e_mezza_sessione():
    spec = {dt.date(2024, 12, 25): (),
            dt.date(2024, 12, 24): ((dt.datetime(2024, 12, 23, 17), dt.datetime(2024, 12, 24, 12, 15)),)}
    c = cal(speciali=spec)
    assert griglia_sessione(c, dt.date(2024, 12, 25)).size == 0
    assert griglia_sessione(c, dt.date(2024, 12, 24)).size == 7 * 60 + 12 * 60 + 15
    with pytest.raises(C.ConfigError):
        cal().verifica_copertura(dt.date(2016, 12, 30), dt.date(2017, 1, 2))


# --------------------------------------------------------------------------------------------- riempimento e buchi
def _sessione_con_buchi(c: Calendario, giorno: dt.date, togli: list[tuple[str, int]]) -> np.ndarray:
    g = griglia_sessione(c, giorno)
    via = set()
    for inizio, durata in togli:
        t0 = utc_ns(inizio)
        via |= {t0 + i * NS_MIN for i in range(durata)}
    return np.array([x for x in g.tolist() if x not in via], dtype=np.int64)


def test_riempie_solo_buchi_aperti_sotto_i_30_minuti():
    giorno = dt.date(2024, 11, 12)
    c = cal()
    m = _sessione_con_buchi(c, giorno, [(f"{giorno} 02:00", 1), (f"{giorno} 04:00", 29), (f"{giorno} 06:00", 30)])
    b = barre_da_minuti(m)
    q = quote_ogni_minuto(int(m[0]) - 10 * NS_MIN, int(m[-1]) + NS_MIN)
    k = continuo_fisso(("2024-01-01", "2025-01-01", 7))
    neg = continuo_fisso(("2024-01-01", "2025-01-01", 9))
    r = esegui_calcola(b, q, c, giorno, giorno, k, neg)
    righe = r.minuto.num_rows
    assert righe == 1380 - 30
    riempito = r.minuto.column("riempito").to_numpy(zero_copy_only=False)
    assert riempito.sum() == 30
    classi = r.buchi.column("classe").to_pylist()
    assert classi.count("riempito") == 2 and classi.count("buco_lungo") == 1
    ts = r.minuto.column("ts").cast(pa.int64()).to_numpy()
    i = int(np.flatnonzero(ts == utc_ns(f"{giorno} 02:00"))[0])
    close = r.minuto.column("close").to_numpy()
    assert riempito[i] and r.minuto.column("volume").to_numpy()[i] == 0
    assert r.minuto.column("open").to_numpy()[i] == close[i - 1] == close[i]


def test_le_mezze_sessioni_festive_non_si_riempiono():
    giorno = dt.date(2024, 11, 28)
    spec = {giorno: ((dt.datetime(2024, 11, 27, 17), dt.datetime(2024, 11, 28, 13, 30)),)}
    c = cal(speciali=spec)
    m = _sessione_con_buchi(c, giorno, [(f"{giorno} 02:00", 5), (f"{giorno} 04:00", 1)])
    b = barre_da_minuti(m)
    q = quote_ogni_minuto(int(m[0]) - 10 * NS_MIN, int(m[-1]) + NS_MIN)
    k = continuo_fisso(("2024-01-01", "2025-01-01", 7))
    r = esegui_calcola(b, q, c, giorno, giorno, k, continuo_fisso(("2024-01-01", "2025-01-01", 9)))
    assert r.minuto.column("riempito").to_numpy(zero_copy_only=False).sum() == 0
    assert r.minuto.num_rows == griglia_sessione(c, giorno).size - 6
    assert r.buchi.column("classe").to_pylist().count("giorno_speciale") == 2
    assert r.sessioni.column("minuti_mancanti").to_pylist() == [6]


def test_la_pausa_programmata_resta_un_buco_mai_barre_inventate():
    giorno = dt.date(2020, 6, 2)
    c = cal(pause=[(dt.date(2017, 1, 1), dt.date(2021, 6, 25), dt.time(15, 15), dt.time(15, 30))])
    m = _sessione_con_buchi(c, giorno, [(f"{giorno} 15:14", 1)])
    b = barre_da_minuti(m)
    q = quote_ogni_minuto(int(m[0]) - 10 * NS_MIN, int(m[-1]) + NS_MIN)
    k = continuo_fisso(("2020-01-01", "2021-01-01", 7))
    r = esegui_calcola(b, q, c, giorno, giorno, k, continuo_fisso(("2020-01-01", "2021-01-01", 9)))
    ts = set(r.minuto.column("ts").cast(pa.int64()).to_pylist())
    for minuto in ["15:14", "15:15", "15:29"]:
        assert utc_ns(f"{giorno} {minuto}") not in ts
    assert r.minuto.column("riempito").to_numpy(zero_copy_only=False).sum() == 0
    assert "misto" in r.buchi.column("classe").to_pylist()


def test_una_barra_dentro_una_chiusura_ferma_lo_step():
    giorno = dt.date(2024, 11, 12)
    c = cal()
    m = np.sort(np.r_[griglia_sessione(c, giorno), utc_ns(f"{giorno} 16:30")])
    b = barre_da_minuti(m)
    k = continuo_fisso(("2024-01-01", "2025-01-01", 7))
    with pytest.raises(ControlloFallito, match="fuori dai minuti aperti"):
        esegui_calcola(b, quote_ogni_minuto(int(m[0]), int(m[-1])), c, giorno, giorno, k,
                       continuo_fisso(("2024-01-01", "2025-01-01", 9)))
    # dentro una chiusura non si sigilla: la posizione calcolata («altrove») non coincide con nessun bordo
    ecc = Eccezioni(frozenset(), frozenset(), {utc_ns(f"{giorno} 16:30"): "al_minuto_di_chiusura"})
    with pytest.raises(ControlloFallito, match="dentro una chiusura"):
        esegui_calcola(b, quote_ogni_minuto(int(m[0]), int(m[-1])), c, giorno, giorno, k,
                       continuo_fisso(("2024-01-01", "2025-01-01", 9)), ecc=ecc)


def test_barra_di_bordo_fuori_sessione_solo_se_sigillata_una_per_una():
    g1, g2 = dt.date(2024, 11, 14), dt.date(2024, 11, 15)
    c = cal()
    bordo, prima = utc_ns(f"{g1} 16:00"), utc_ns(f"{g1} 16:59")   # tutte e due con l'etichetta del 14
    m = np.sort(np.r_[griglia_sessione(c, g1), griglia_sessione(c, g2), bordo, prima])
    b = barre_da_minuti(m)
    k = continuo_fisso(("2024-01-01", "2025-01-01", 7))
    neg = continuo_fisso(("2024-01-01", "2025-01-01", 9))
    q = quote_ogni_minuto(int(m[0]) - 10 * NS_MIN, int(m[-1]) + NS_MIN)
    with pytest.raises(ControlloFallito, match="2 non sigillate"):
        esegui_calcola(b, q, c, g1, g2, k, neg)
    solo_una = Eccezioni(frozenset(), frozenset(), {bordo: "al_minuto_di_chiusura"})
    with pytest.raises(ControlloFallito, match="1 non sigillate"):
        esegui_calcola(b, q, c, g1, g2, k, neg, ecc=solo_una)
    scambiate = Eccezioni(frozenset(), frozenset(), {bordo: "al_minuto_prima_della_riapertura",
                                                      prima: "al_minuto_di_chiusura"})
    with pytest.raises(ControlloFallito, match="posizione"):
        esegui_calcola(b, q, c, g1, g2, k, neg, ecc=scambiate)
    giuste = Eccezioni(frozenset(), frozenset(), {bordo: "al_minuto_di_chiusura",
                                                   prima: "al_minuto_prima_della_riapertura"})
    r = esegui_calcola(b, q, c, g1, g2, k, neg, ecc=giuste)
    assert r.minuto.num_rows == griglia_sessione(c, g1).size + griglia_sessione(c, g2).size
    ts = set(r.minuto.column("ts").cast(pa.int64()).to_pylist())
    assert bordo not in ts and prima not in ts
    assert [x["posizione"] for x in r.misure["barre_fuori_sessione_escluse"]] == [
        "al_minuto_di_chiusura", "al_minuto_prima_della_riapertura"]
    # la sessione che riapre sta dopo la finestra: la posizione si riconosce lo stesso
    r1 = esegui_calcola(b, q, c, g1, g1, k, neg, ecc=giuste)
    assert len(r1.misure["barre_fuori_sessione_escluse"]) == 2
    # il venerdì alle 16:59 non è «prima della riapertura»: dopo c'è il fine settimana
    venerdi = utc_ns(f"{g2} 16:59")
    m2 = np.sort(np.r_[griglia_sessione(c, g2), venerdi])
    with pytest.raises(ControlloFallito, match="dentro una chiusura"):
        esegui_calcola(barre_da_minuti(m2), q, c, g2, g2, k, neg,
                       ecc=Eccezioni(frozenset(), frozenset(), {venerdi: "al_minuto_prima_della_riapertura"}))


def test_le_eccezioni_di_bordo_rifiutano_una_posizione_dentro_la_chiusura():
    base = {"salti_spiegati": [], "sessioni_spiegate": []}
    with pytest.raises(C.ConfigError, match="barre_fuori_sessione_spiegate"):
        Eccezioni.da_config(C.Nodo(base, "ecc"))
    voce = {"ts_utc": "2024-11-15T22:30:00+00:00", "posizione": "altrove", "spiegazione": "x", "aggiunto": "y"}
    with pytest.raises(C.ConfigError, match="minuto di bordo"):
        Eccezioni.da_config(C.Nodo({**base, "barre_fuori_sessione_spiegate": [voce]}, "ecc"))
    voce["posizione"] = "al_minuto_di_chiusura"
    del voce["spiegazione"]
    with pytest.raises(C.ConfigError, match="spiegazione"):
        Eccezioni.da_config(C.Nodo({**base, "barre_fuori_sessione_spiegate": [voce]}, "ecc"))


def test_mercato_senza_contratto_negoziato_ha_le_quote_vuote():
    giorno = dt.date(2024, 11, 12)
    c = cal()
    m = griglia_sessione(c, giorno)
    b = barre_da_minuti(m)
    k = continuo_fisso(("2024-01-01", "2025-01-01", 7))
    r = calcola(b, None, c, giorno, giorno, k, None, {7: "XZ4"}, SPEC, None, Eccezioni(frozenset(), frozenset(), {}),
                PAR, None)
    assert r.minuto.num_rows == m.size
    assert np.isnan(r.minuto.column("q_bid").to_numpy()).all()
    assert (r.minuto.column("q_instrument_id").to_numpy() == -1).all()
    for nome in ("q_ok_ordine", "q_ok_griglia", "q_ok_banda", "q_ok_spread", "q_ok_eta"):
        assert not r.minuto.column(nome).to_numpy(zero_copy_only=False).any()
    assert r.misure["quote"]["contratto_negoziato"] is None
    with pytest.raises(C.ConfigError, match="o tutti o nessuno"):
        calcola(b, None, c, giorno, giorno, k, continuo_fisso(("2024-01-01", "2025-01-01", 9)), {7: "XZ4"}, SPEC,
                None, Eccezioni(frozenset(), frozenset(), {}), PAR, None)


# --------------------------------------------------------------------------------------------- roll e pause
def _due_sessioni_con_roll():
    c = cal()
    g1, g2, g3 = dt.date(2024, 11, 12), dt.date(2024, 11, 13), dt.date(2024, 11, 14)
    m = np.r_[griglia_sessione(c, g1), griglia_sessione(c, g2), griglia_sessione(c, g3)]
    giorni = m.astype("datetime64[ns]").astype("datetime64[D]")
    inst = np.where(giorni >= np.datetime64("2024-11-13"), 8, 7)
    b = barre_da_minuti(m, inst=inst)
    nuovo = inst == 8  # il contratto nuovo quota 25 punti sopra il vecchio: tutte le sue barre, non solo la prima
    b = dataclasses.replace(b, open=np.round(b.open + 25.0 * nuovo, 1), high=np.round(b.high + 25.0 * nuovo, 1),
                            low=np.round(b.low + 25.0 * nuovo, 1), close=np.round(b.close + 25.0 * nuovo, 1))
    k = continuo_fisso(("2024-01-01", "2024-11-13", 7), ("2024-11-13", "2025-01-01", 8))
    q = quote_ogni_minuto(int(m[0]) - 10 * NS_MIN, int(m[-1]) + NS_MIN)
    return c, b, q, k, g1, g3


def test_roll_ancorato_alla_prima_barra_e_continuo():
    c, b, q, k, g1, g3 = _due_sessioni_con_roll()
    r = esegui_calcola(b, q, c, g1, g3, k, continuo_fisso(("2024-01-01", "2025-01-01", 9)))
    agg = r.minuto.column("agg_roll").to_numpy()
    roll = r.minuto.column("roll").to_numpy(zero_copy_only=False)
    o, cl = r.minuto.column("open").to_numpy(), r.minuto.column("close").to_numpy()
    assert agg[0] == 0.0 and roll.sum() == 1
    i = int(np.flatnonzero(roll)[0])
    assert np.isclose(np.log(o[i]) + agg[i], np.log(cl[i - 1]) + agg[i - 1], rtol=0, atol=1e-12)
    assert np.all(agg[:i] == 0.0)


def test_la_correzione_di_pausa_conta_una_volta_il_roll():
    c, b, q, k, g1, g3 = _due_sessioni_con_roll()
    r = esegui_calcola(b, q, c, g1, g3, k, continuo_fisso(("2024-01-01", "2025-01-01", 9)))
    roll = r.minuto.column("roll").to_numpy(zero_copy_only=False)
    pausa = r.minuto.column("dopo_pausa").to_numpy(zero_copy_only=False)
    o, cl = r.minuto.column("open").to_numpy(), r.minuto.column("close").to_numpy()
    agg_p = r.minuto.column("agg_pausa").to_numpy()
    salti = np.r_[0.0, np.log(cl[:-1]) - np.log(o[1:])]
    atteso = np.cumsum(np.where((roll | pausa) & (np.arange(roll.size) > 0), salti, 0.0))
    assert np.array_equal(agg_p, atteso)


def test_spostamento_al_bit_dentro_e_dopo_il_roll():
    c, b, q, k, g1, g3 = _due_sessioni_con_roll()
    neg = continuo_fisso(("2024-01-01", "2025-01-01", 9))
    piena = esegui_calcola(b, q, c, g1, g3, k, neg)
    ts_p = piena.minuto.column("ts").cast(pa.int64()).to_numpy()
    for fino in (int(b.ts[1500]) + NS_MIN, int(b.ts[2000]), int(b.ts[-10])):
        etichetta = pd.Timestamp(c.etichette(np.array([fino - NS_MIN]))[0]).date()
        parz = esegui_calcola(b, q, c, g1, etichetta, k, neg, fino=fino)
        n = parz.minuto.num_rows
        assert ts_p[n - 1] == parz.minuto.column("ts").cast(pa.int64()).to_numpy()[-1]
        for nome in piena.minuto.column_names:
            a = piena.minuto.column(nome).slice(0, n)
            assert a.equals(parz.minuto.column(nome)), nome


# --------------------------------------------------------------------------------------------- seconda fonte ai roll
def _ns(utc: str) -> int:
    return int(pd.Timestamp(utc, tz="UTC").value)


def _roll_delle_quote(simbolo: str = "QG5", da: str = "2024-11-13", a: str = "2024-11-14", righe: bool = True):
    """Tre sessioni (12-14/11/2024). Il contratto negoziato passa da QZ4 a QG5 il 13/11 alle 00:00 UTC, il continuo
    delle quote da 9 (QZ4) a 10 (QG5) il 14/11: il 13/11 UTC il continuo sta su un altro contratto. Le quote del
    continuo hanno mid 2000, quelle comprate 2010."""
    c = cal()
    g1, g3 = dt.date(2024, 11, 12), dt.date(2024, 11, 14)
    m = c.griglia(g1, g3)[0]
    b = barre_da_minuti(m)
    k = continuo_fisso(("2024-01-01", "2025-01-01", 7))
    neg = continuo_fisso(("2024-01-01", "2024-11-14", 9), ("2024-11-14", "2025-01-01", 10))
    qts = np.arange(int(m[0]) - 10 * NS_MIN, int(m[-1]) + 2 * NS_MIN, NS_MIN, dtype=np.int64)
    q = Quote(ts=qts, bid=np.full(qts.size, 1999.9), ask=np.full(qts.size, 2000.0),
              inst=np.where(qts < _ns("2024-11-14"), 9, 10).astype(np.int64))
    ini, fin = _ns(da), _ns(a)
    rts = np.arange(ini, fin, NS_MIN, dtype=np.int64) if righe else np.zeros(0, np.int64)
    f = FinestraRoll(nome=f"{simbolo}_{da}", simbolo=simbolo, inizio_ns=ini, fine_ns=fin, inst=10, ts=rts,
                     bid=np.full(rts.size, 2009.9), ask=np.full(rts.size, 2010.0))
    sf = SecondaFonte(finestre=(f,), codici_v0={9: "QZ4", 10: "QG5"},
                      contratti=[{"contratto": "QZ4", "uscita_ns": _ns("2024-11-13")},
                                 {"contratto": "QG5", "uscita_ns": None}])
    return c, b, q, k, neg, g1, g3, sf


def _con_seconda(b, q, c, d0, d1, k, neg, sf, fino=None):
    return calcola(b, q, c, d0, d1, k, neg, {7: "XZ4"}, SPEC, SPEC, Eccezioni(frozenset(), frozenset(), {}), PAR,
                   {"15": 94}, fino, False, sf)


def test_la_seconda_fonte_sostituisce_le_quote_solo_nei_giorni_del_roll():
    c, b, q, k, neg, g1, g3, sf = _roll_delle_quote()
    r = _con_seconda(b, q, c, g1, g3, k, neg, sf)
    ts = r.minuto.column("ts").cast(pa.int64()).to_numpy()
    cod = np.array(r.minuto.column("q_contratto").to_pylist(), dtype=object)
    bid = r.minuto.column("q_bid").to_numpy()
    inst = r.minuto.column("q_instrument_id").to_numpy()
    dentro = (ts >= _ns("2024-11-13")) & (ts < _ns("2024-11-14"))
    assert dentro.any() and (~dentro).any()
    assert set(cod[dentro]) == {"QG5"} and set(cod[~dentro]) == {""}
    assert np.all(bid[dentro] == 2009.9) and np.all(inst[dentro] == 10)
    assert np.all(bid[~dentro] == 1999.9) and set(inst[ts < _ns("2024-11-13")]) == {9}
    assert set(inst[ts >= _ns("2024-11-14")]) == {10}
    mis = r.misure["quote"]["seconda_fonte_ai_roll"]
    assert mis["righe"] == int(dentro.sum()) == mis["righe_con_quota"] and mis["righe_senza_quota"] == 0
    assert r.minuto.column("q_ok_eta").to_numpy(zero_copy_only=False)[dentro].all()


def test_seconda_fonte_mancante_o_sbagliata_ferma_lo_step():
    c, b, q, k, neg, g1, g3, sf = _roll_delle_quote()
    with pytest.raises(ControlloFallito, match="seconda fonte in ogni riga"):
        _con_seconda(b, q, c, g1, g3, k, neg, dataclasses.replace(sf, finestre=()))
    *_r, sf_altro = _roll_delle_quote(simbolo="QJ5")
    with pytest.raises(ControlloFallito, match="uguale al contratto negoziato"):
        _con_seconda(b, q, c, g1, g3, k, neg, sf_altro)
    *_r, sf_lunga = _roll_delle_quote(a="2024-11-15")
    with pytest.raises(ControlloFallito, match="solo dove il continuo"):
        _con_seconda(b, q, c, g1, g3, k, neg, sf_lunga)
    with pytest.raises(ControlloFallito, match="codice noto"):
        _con_seconda(b, q, c, g1, g3, k, neg, dataclasses.replace(sf, codici_v0={9: "QZ4"}))


def test_una_riga_della_finestra_senza_quota_comprata_resta_senza_quota():
    c, b, q, k, neg, g1, g3, sf = _roll_delle_quote(righe=False)
    r = _con_seconda(b, q, c, g1, g3, k, neg, sf)
    ts = r.minuto.column("ts").cast(pa.int64()).to_numpy()
    dentro = (ts >= _ns("2024-11-13")) & (ts < _ns("2024-11-14"))
    assert np.all(r.minuto.column("q_instrument_id").to_numpy()[dentro] == -1)
    assert np.isnan(r.minuto.column("q_bid").to_numpy()[dentro]).all()
    assert set(np.array(r.minuto.column("q_contratto").to_pylist())[dentro]) == {"QG5"}
    assert r.misure["quote"]["seconda_fonte_ai_roll"]["righe_senza_quota"] == int(dentro.sum())


def test_spostamento_al_bit_con_la_seconda_fonte():
    c, b, q, k, neg, g1, g3, sf = _roll_delle_quote()
    piena = _con_seconda(b, q, c, g1, g3, k, neg, sf)
    ts_p = piena.minuto.column("ts").cast(pa.int64()).to_numpy()
    for fino in (_ns("2024-11-13 00:00"), _ns("2024-11-13 10:17"), _ns("2024-11-14 00:03"), int(b.ts[-10])):
        etichetta = pd.Timestamp(c.etichette(np.array([fino - NS_MIN]))[0]).date()
        parz = _con_seconda(b, q, c, g1, etichetta, k, neg, sf, fino=fino)
        n = parz.minuto.num_rows
        assert ts_p[n - 1] == parz.minuto.column("ts").cast(pa.int64()).to_numpy()[-1]
        for nome in piena.minuto.column_names:   # a dizionario si confrontano i valori, come in verifica1.py
            x, y = piena.minuto.column(nome).slice(0, n), parz.minuto.column(nome)
            if pa.types.is_dictionary(x.type):
                x, y = x.cast(pa.string()), y.cast(pa.string())
            assert x.equals(y), (fino, nome)


def _manifesto_roll(tmp_path: Path, inst=(10, 10, 10), righe: int | None = None, sha_man: str | None = None):
    """Un file comprato (finestra 13/11/2024) col suo manifesto, nel formato di acquisto_quote_roll.py."""
    ts = pd.to_datetime(["2024-11-13 00:00", "2024-11-13 00:01", "2024-11-13 00:02"], utc=True)
    p = tmp_path / "bbo_QG5_2024-11-13.parquet"
    pq.write_table(pa.table({"bid": [2009.9, 2009.9, 2010.0], "ask": [2010.0, 2010.0, 2010.1],
                             "instrument_id": pa.array(list(inst), pa.uint32()), "ts_recv": pa.array(ts)}), p)
    man = {"schema": "bbo-1m", "file": {"QG5_2024-11-13": {
        "simbolo": "QG5", "inizio": "2024-11-13", "fine_esclusa": "2024-11-14", "righe": righe or 3,
        "instrument_id": [10], "sha256_parquet": C.sha256_file(p)}}}
    pm = tmp_path / "manifest_bbo_roll.json"
    pm.write_text(json.dumps(man), encoding="utf-8")
    return C.Nodo({"cartella": str(tmp_path), "manifest": "manifest_bbo_roll.json",
                   "sha256_manifest": sha_man or C.sha256_file(pm), "schema": "bbo-1m", "file": "bbo_{nome}.parquet",
                   "campo_sha": "sha256_parquet"}, "quote_roll")


def test_lettore_della_seconda_fonte_controlla_sha_contratto_e_righe(tmp_path: Path):
    from pipeline.comune import fonti as F
    taglio = T.taglio_ns("2025-09-28T00:00:00+00:00")
    da, a = _ns("2024-11-12"), _ns("2024-11-15")
    finestre, fonti = F.leggi_quote_roll(_manifesto_roll(tmp_path), da, a, taglio)
    assert len(finestre) == 1 and finestre[0].simbolo == "QG5" and finestre[0].inst == 10
    assert finestre[0].ts.size == 3 and fonti[0]["ruolo"] == "quote_roll_manifesto" and len(fonti) == 2
    assert F.leggi_quote_roll(_manifesto_roll(tmp_path), _ns("2024-11-14"), a, taglio)[0] == ()
    with pytest.raises(C.ConfigError, match="diverso dal manifesto"):
        F.leggi_quote_roll(_manifesto_roll(tmp_path, sha_man="0" * 64), da, a, taglio)
    with pytest.raises(C.ConfigError, match="contratto diverso"):
        F.leggi_quote_roll(_manifesto_roll(tmp_path, inst=(10, 11, 10)), da, a, taglio)
    with pytest.raises(C.ConfigError, match="il manifesto ne dichiara"):
        F.leggi_quote_roll(_manifesto_roll(tmp_path, righe=4), da, a, taglio)


def test_codici_del_continuo_solo_dagli_stessi_intervalli_del_dbn(tmp_path: Path):
    from pipeline.comune import fonti as F
    neg = continuo_fisso(("2024-01-01", "2024-11-14", 9), ("2024-11-14", "2025-01-01", 10))
    righe = [{"d0": "2024-01-01", "d1": "2024-11-14", "instrument_id": 9, "codice": "QZ4"},
             {"d0": "2024-11-14", "d1": "2025-01-01", "instrument_id": 10, "codice": "QG5"}]
    p = tmp_path / "simbologia.json"

    def nodo(r):
        p.write_text(json.dumps({"intervalli": r}), encoding="utf-8")
        return C.Nodo({"file": str(p), "sha256": C.sha256_file(p), "chiave": "intervalli"}, "simbologia_v0")
    codici, _f = F.codici_continuo(nodo(righe), neg, _ns("2024-11-12"), _ns("2024-11-15"))
    assert codici == {9: "QZ4", 10: "QG5"}
    with pytest.raises(C.ConfigError, match="nessun codice"):
        F.codici_continuo(nodo([dict(righe[0], d1="2024-11-13"), righe[1]]), neg, _ns("2024-11-12"), _ns("2024-11-15"))
    with pytest.raises(C.ConfigError, match="stesso codice"):
        F.codici_continuo(nodo([righe[0], dict(righe[1], codice="QZ4")]), neg, _ns("2024-11-12"), _ns("2024-11-15"))


# --------------------------------------------------------------------------------------------- salti, quote, taglio
def test_salto_assurdo_ferma_lo_step_salvo_eccezione_sigillata():
    giorno = dt.date(2024, 11, 12)
    c = cal()
    m = griglia_sessione(c, giorno)
    passi = np.tile([0.1, -0.1], m.size // 2 + 1)[:m.size]
    passi[700] = 300.0
    b = barre_da_minuti(m, passi=passi)
    k = continuo_fisso(("2024-01-01", "2025-01-01", 7))
    neg = continuo_fisso(("2024-01-01", "2025-01-01", 9))
    q = quote_ogni_minuto(int(m[0]) - 10 * NS_MIN, int(m[-1]) + NS_MIN)
    with pytest.raises(ControlloFallito, match="salto"):
        esegui_calcola(b, q, c, giorno, giorno, k, neg)
    ecc = Eccezioni(salti=frozenset({int(m[700])}), sessioni=frozenset(), fuori_sessione={})
    r = esegui_calcola(b, q, c, giorno, giorno, k, neg, ecc=ecc)
    assert r.misure["salti"]["oltre_soglia"][0]["spiegato"] is True


def test_la_quota_non_viene_mai_dal_futuro():
    giorno = dt.date(2024, 11, 12)
    c = cal()
    m = griglia_sessione(c, giorno)
    b = barre_da_minuti(m)
    k = continuo_fisso(("2024-01-01", "2025-01-01", 7))
    neg = continuo_fisso(("2024-01-01", "2025-01-01", 9))
    qts = m + NS_MIN
    bid = 1000.0 + np.arange(m.size) * 0.1
    q = Quote(ts=qts, bid=np.round(bid, 1), ask=np.round(bid + 0.2, 1), inst=np.full(m.size, 9, np.int64))
    r = esegui_calcola(b, q, c, giorno, giorno, k, neg)
    righe_ts = r.minuto.column("ts").cast(pa.int64()).to_numpy()
    q_bid = r.minuto.column("q_bid").to_numpy()
    idx = np.searchsorted(qts, righe_ts + NS_MIN, side="right") - 1
    assert np.array_equal(q_bid, q.bid[idx])
    assert np.all(qts[idx] <= righe_ts + NS_MIN)
    eta = r.minuto.column("q_eta_s").to_numpy()
    assert np.all(eta == 0)
    ok_spread = r.minuto.column("q_ok_spread").to_numpy(zero_copy_only=False)
    assert ok_spread.all()


def test_quote_vecchie_segnalate_non_scartate():
    giorno = dt.date(2024, 11, 12)
    c = cal()
    m = griglia_sessione(c, giorno)
    b = barre_da_minuti(m)
    k = continuo_fisso(("2024-01-01", "2025-01-01", 7))
    neg = continuo_fisso(("2024-01-01", "2025-01-01", 9))
    q = Quote(ts=m[:1].copy(), bid=np.array([1999.9]), ask=np.array([2000.0]), inst=np.array([9], np.int64))
    r = esegui_calcola(b, q, c, giorno, giorno, k, neg)
    ok_eta = r.minuto.column("q_ok_eta").to_numpy(zero_copy_only=False)
    assert ok_eta[:5].all() and not ok_eta[5:].any()  # età della riga k = (k + 1) minuti: valida fino a 5
    assert np.isfinite(r.minuto.column("q_bid").to_numpy()).all()


def test_taglio_sulla_fonte_e_sulle_tabelle(tmp_path: Path):
    taglio = T.taglio_ns("2025-09-28T00:00:00+00:00")
    with pytest.raises(T.TaglioViolato):
        T.verifica(np.array([taglio - 1, taglio], np.int64), taglio, "prova")
    ts = pd.to_datetime(["2025-09-26 20:59", "2025-09-29 00:00"], utc=True)
    p = tmp_path / "fonte.parquet"
    pq.write_table(pa.table({"ts_event": pa.array(ts), "close": [1.0, 2.0]}), p)
    with pytest.raises(T.TaglioViolato):
        T.verifica_fonte(pq.ParquetFile(p), "ts_event", taglio, "fonte")


def _fonte_sintetica(tmp_path: Path, sha: str | None = None):
    ts = pd.to_datetime(["2024-11-12 00:00", "2024-11-12 00:01", "2024-11-12 00:02"], utc=True)
    tab = pa.table({"instrument_id": pa.array([7, 7, 7], pa.uint32()), "open": [2000.0, 2000.1, 2000.2],
                    "volume": pa.array([3, 4, 5], pa.uint64()), "ts_event": pa.array(ts)})
    p = tmp_path / "minuto_X.parquet"
    pq.write_table(tab, p)
    (tmp_path / "manifest_minuto.json").write_text(
        json.dumps({"file": {"minuto_X": {"sha256_parquet": sha or C.sha256_file(p)}}}))
    fonte = C.Nodo({"cartella": str(tmp_path), "manifest": "manifest_minuto.json", "campo_sha": "sha256_parquet",
                    "campo_sha_dbn": "sha256_dbn"}, "fonte")
    desc = C.Nodo({"file": "minuto_X.parquet", "chiave_manifest": "minuto_X"}, "desc")
    return fonte, desc, ts


def test_lettura_di_una_fonte_parquet_con_fuso(tmp_path: Path):
    from pipeline.comune import fonti as F
    fonte, desc, ts = _fonte_sintetica(tmp_path)
    taglio = T.taglio_ns("2025-09-28T00:00:00+00:00")
    dati, info = F._leggi(fonte, desc, "ts_event", ["instrument_id", "open", "volume"], int(ts[0].value),
                          int(ts[2].value), taglio, "prova")
    assert dati["ts"].tolist() == [int(ts[0].value), int(ts[1].value)]
    assert dati["open"].tolist() == [2000.0, 2000.1] and info.righe_lette == 2


def test_una_fonte_con_sha_diverso_ferma_lo_step(tmp_path: Path):
    from pipeline.comune import fonti as F
    fonte, desc, ts = _fonte_sintetica(tmp_path, sha="0" * 64)
    with pytest.raises(C.ConfigError, match="diverso dal manifesto"):
        F._leggi(fonte, desc, "ts_event", ["open"], int(ts[0].value), int(ts[2].value),
                 T.taglio_ns("2025-09-28T00:00:00+00:00"), "prova")


def test_il_confronto_al_bit_regge_ogni_tipo_di_colonna_dello_step():
    from pipeline.s01_dati.s1_3_controlli import _come_numeri, punti_di_taglio
    c, b, q, k, g1, g3 = _due_sessioni_con_roll()
    r = esegui_calcola(b, q, c, g1, g3, k, continuo_fisso(("2024-01-01", "2025-01-01", 9)))
    for tab in (r.minuto, r.buchi, r.sessioni):
        for nome in tab.column_names:
            a = _come_numeri(tab.column(nome))
            assert a.shape[0] == tab.num_rows and np.array_equal(a, _come_numeri(tab.column(nome))), nome
    x = pa.chunked_array([pa.array([0.0, -0.0, np.nan])])
    assert not np.array_equal(_come_numeri(x)[:1], _come_numeri(x)[1:2])  # +0 e −0 sono bit diversi
    punti = punti_di_taglio(r.minuto, c)
    assert {p for p, _t in punti} >= {"subito prima del primo roll", "fine della prima sessione", "metà della finestra"}


# --------------------------------------------------------------------------------------------- config e codice
def test_chiave_assente_e_errore_non_default():
    nodo = C.Nodo({"a": 1}, "prova.json")
    with pytest.raises(C.ConfigError, match="nessun default"):
        _ = nodo["b"]


def test_un_file_diverso_dal_sigillo_ferma_lo_step(tmp_path: Path, monkeypatch):
    f = tmp_path / "x.json"
    f.write_text("{}")
    sig = tmp_path / "sigilli.json"
    sig.write_text(json.dumps({"file": {str(f.resolve()): "0" * 64}}))
    monkeypatch.setattr(C, "FILE_SIGILLI", sig)
    with pytest.raises(C.ConfigError, match="diverso dal sigillo"):
        C.verifica_sigilli({"x": f})


NOMI_DI_ASSET = {"GC", "MGC", "ES", "MES", "NQ", "MNQ", "CL", "MCL", "BTC", "MBT", "ZN", "6E", "oro", "gold"}


def _costanti_stringa_senza_docstring(albero: ast.AST) -> list[str]:
    docstring = set()
    for nodo in ast.walk(albero):
        if isinstance(nodo, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and nodo.body:
            primo = nodo.body[0]
            if isinstance(primo, ast.Expr) and isinstance(primo.value, ast.Constant):
                docstring.add(id(primo.value))
    return [n.value for n in ast.walk(albero)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstring]


def test_nessun_nome_di_asset_nel_codice():
    radice = Path(__file__).resolve().parents[1]
    trovati = []
    for p in radice.rglob("*.py"):
        if p.relative_to(radice).parts[0] in ("tests", "examples", "tools"):
            continue        # public release: tests, example and tools live under pipeline/ but are not stage code
        if "congelato" in p.relative_to(radice).parts:
            continue        # funzioni della ricerca spostate il 02/11/2026 e congelate per sha: nominano i mercati per costruzione
        for s in _costanti_stringa_senza_docstring(ast.parse(p.read_text(encoding="utf-8"))):
            parole = set(re.split(r"[^0-9A-Za-zÀ-ÿ]+", s))
            if parole & NOMI_DI_ASSET:
                trovati.append((p.name, s))
    assert not trovati, trovati


def test_rilancio_identico_al_bit():
    c, b, q, k, g1, g3 = _due_sessioni_con_roll()
    neg = continuo_fisso(("2024-01-01", "2025-01-01", 9))
    r1 = esegui_calcola(b, q, c, g1, g3, k, neg)
    r2 = esegui_calcola(b, q, c, g1, g3, k, neg)
    for t1, t2 in ((r1.minuto, r2.minuto), (r1.buchi, r2.buchi), (r1.sessioni, r2.sessioni)):
        assert a_parquet(t1) == a_parquet(t2)



def test_la_scala_dei_salti_non_dipende_da_dove_comincia_la_finestra():
    """Voce 17 di ERRATA: con la scala come differenza di una somma cumulata dall'inizio, un salto esattamente sulla
    soglia (ZN, 04/07/2019, rapporto 20,0) cambiava esito fra le proposte di un anno e la storia intera."""
    from pipeline.s01_dati.s1_2_continui import scala_salti
    rng = np.random.default_rng(11)
    tr = np.abs(rng.normal(0, 1e-4, 5000))
    tr[2000:2060] = 0.0
    tr[[2010, 2030, 2050]] = np.log(2000.1) - np.log(2000.0)        # tre tick in 60 righe: la soglia 20 × scala = 1 tick
    sola = scala_salti(tr, 60)
    for k in (1, 777, 100_000):                                      # storie davanti di lunghezza diversa
        lunga = scala_salti(np.r_[np.abs(rng.normal(0, 3e-3, k)), tr], 60)[k:]
        assert np.array_equal(lunga[60:], sola[60:])
    t = np.log(2000.1) - np.log(2000.0)
    assert sola[2060] == pytest.approx(3 * t / 60, rel=1e-12)


def test_nome_finestra_stesso_mese_di_anni_diversi_non_e_un_mese():
    """Una finestra 2022-06-01 → 2024-06-30 non si chiama «2022-06» (difetto trovato il 16/10/2026, ERRATA 36)."""
    import datetime as dt

    from pipeline.s01_dati.s1_2_continui import nome_finestra

    assert nome_finestra(dt.date(2022, 6, 1), dt.date(2022, 6, 30)) == "2022-06"
    assert nome_finestra(dt.date(2022, 6, 1), dt.date(2024, 6, 30)) == "2022-06-01_2024-06-30"
    assert nome_finestra(dt.date(2022, 6, 1), dt.date(2022, 7, 31)) == "2022-06-01_2022-07-31"
