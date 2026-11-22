"""Calendario causale nelle verifiche: calendario noto in T (NOTA4 G4), controllo negativo che pianta il CODICE (G3) e
conteggio di D5.5 da tutti gli eventi (G6), su dati SINTETICI.

Nessun dato vero: righe di mercato inventate (solo gli istanti), calendari scritti in ``tmp_path``. Il conteggio di D5.5 si
prova a tre voci: il codice della pipeline (``verifica2.conteggio_d55``, che legge i CSV con ``esterni.leggi_eventi``), lo
script indipendente ``pipeline/tools/conferma/conteggio_d55.py`` e un terzo conteggio scritto qui dalle definizioni,
riga per riga, senza ricerche ordinate.

* ``calendario_noto_in``: gli eventi senza ``noto_dal`` sono sempre noti (identico al bit alla regola di prima sui
  calendari vecchi); quelli con ``noto_dal`` ≤ T ci sono; un ritiro dopo T non è noto; vale la proprietà di fondo: per le
  chiusure fino a T, le distanze col calendario noto in T sono quelle del calendario intero, al bit;
* il controllo negativo: il caso di NOTA4 (NFP del 20/11/2025, ``noto_dal`` 15/11/2025 05:00, T = 14/11/2025 21:59), gli
  eventi senza righe nel loro intervallo che si saltano, la prova cieca che ferma, e i guasti piantati nel codice;
* D5.5: tre conteggi uguali sul calendario del 2025 (rinvii di BLS), un evento regolare che nasconde un rinvio (se il
  conteggio guardasse solo i rinviati verrebbe un altro numero), e lo script contro le funzioni della pipeline su calendari
  casuali.
"""
from __future__ import annotations

import ast
import csv
import dataclasses
import datetime as dt
import importlib.util
import json
import os
import types
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from pipeline.s02_ingressi import verifica2 as V2
from pipeline.comune.calendario import NS_MIN
from pipeline.comune.config import Config, ConfigError, Nodo
from pipeline.comune.manifesto import sha256_bytes
from pipeline.s02_ingressi.input import esterni

RADICE = Path(__file__).resolve().parents[2]
SCRIPT = RADICE / "pipeline" / "tools" / "conferma" / "conteggio_d55.py"
TAPPO = 10080.0
SENZA_NOTO, SENZA_FINE = esterni.SENZA_NOTO, esterni.SENZA_FINE
OSCURA = "2025-09-28T00:00:00+00:00"


def ns(testo: str) -> int:
    """Istante ISO con fuso → nanosecondi UTC."""
    return int(pd.Timestamp(testo).value)


def carica_script() -> types.ModuleType:
    spec = importlib.util.spec_from_file_location("conteggio_d55_prova", SCRIPT)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def d55() -> types.ModuleType:
    return carica_script()


# ================================================================================================ dati sintetici
def righe_di_mercato(da: str, a: str) -> np.ndarray:
    """Istanti di apertura (ns UTC) delle barre di un mercato inventato: un minuto, dalla domenica alle 23:00 al venerdì;
    ogni giorno chiuso dalle 22:00 alle 22:59 UTC e il venerdì dalle 21:59 (l'ultima barra apre alle 21:58: la sua chiusura
    è alle 21:59, come nell'esempio di NOTA4). Il fine settimana è chiuso."""
    m = np.arange(ns(da), ns(a), NS_MIN, dtype=np.int64)
    d = m.astype("datetime64[ns]")
    giorno = ((d.astype("datetime64[D]").astype(np.int64) + 3) % 7)          # 0 = lunedì
    minuto = ((d - d.astype("datetime64[D]")) // np.timedelta64(1, "m")).astype(np.int64)
    aperto = np.zeros(m.size, bool)
    feriale = giorno <= 3
    aperto |= feriale & ((minuto < 22 * 60) | (minuto >= 23 * 60)) | (giorno == 4) & (minuto < 21 * 60 + 59)
    aperto |= (giorno == 6) & (minuto >= 23 * 60)
    return m[aperto]


def calendario(righe: list[tuple]) -> tuple[esterni.TempiCausali, np.ndarray]:
    """Un calendario causale da righe (ora, programmato, noto_dal | None, valido_fino | None), come ``leggi_eventi``."""
    righe = sorted(righe, key=lambda r: ns(r[0]))
    t = np.array([ns(r[0]) for r in righe], np.int64)
    noto = np.array([SENZA_NOTO if r[2] is None else ns(r[2]) for r in righe], np.int64)
    fino = np.array([SENZA_FINE if r[3] is None else ns(r[3]) for r in righe], np.int64)
    return esterni.TempiCausali(t, noto, fino), np.array([r[1] for r in righe])


# I rinvii e gli annullamenti del 2025 di NOTA2 D5.4 (BLS), più i programmati regolari che li circondano.
BLS_2025 = [
    ("2025-10-03T13:30:00+00:00", True, None, "2025-11-15T05:00:00+00:00"),       # NFP settembre, data originaria
    ("2025-11-20T13:30:00+00:00", True, "2025-11-15T05:00:00+00:00", None),       # NFP settembre, data nuova
    ("2025-11-07T13:30:00+00:00", True, None, "2025-11-20T05:00:00+00:00"),       # NFP ottobre, annullato
    ("2025-12-05T13:30:00+00:00", True, None, "2025-11-20T05:00:00+00:00"),       # NFP novembre, data originaria
    ("2025-12-16T13:30:00+00:00", True, "2025-11-20T05:00:00+00:00", None),       # NFP novembre, data nuova
    ("2025-10-15T12:30:00+00:00", True, None, "2025-10-11T05:00:00+00:00"),       # CPI settembre, data originaria
    ("2025-10-24T12:30:00+00:00", True, "2025-10-11T05:00:00+00:00", None),       # CPI settembre, data nuova
    ("2025-11-13T13:30:00+00:00", True, None, "2025-11-22T05:00:00+00:00"),       # CPI ottobre, annullato
    ("2025-10-01T18:00:00+00:00", True, None, None),                              # regolare, prima del rinvio dell'NFP
    ("2025-10-29T18:00:00+00:00", True, None, None),                              # FOMC
    ("2025-12-10T19:00:00+00:00", True, None, None),                              # FOMC
    ("2025-11-09T03:00:00+00:00", False, None, None),                             # non programmato, avvenuto
]


def ingressi(righe_eventi: list[tuple], tappo: float = TAPPO, oscura: str = OSCURA, asset: str = "X") -> types.SimpleNamespace:
    """I soli campi di ``Ingressi2`` che usano il controllo e il conteggio: la config e i calendari."""
    comune = {"input": {"eventi": {"tappo_min": tappo}}, "conferma": {"oscura_prezzi_dal": oscura},
              "taglio_utc": "2026-10-17T00:00:00+00:00"}
    cfg = Config(asset=asset, comune=Nodo(comune, "comune.json"), attivo=Nodo({}, "X.json"), calendario=Nodo({}, "cal"),
                 eccezioni=Nodo({}, "ecc"), file_letti={})
    return types.SimpleNamespace(cfg=cfg, eventi={"macro": calendario(righe_eventi)} if righe_eventi else {})


def stessi_byte(a: np.ndarray, b: np.ndarray) -> bool:
    return a.shape == b.shape and bool(np.array_equal(a.view(np.int64), b.view(np.int64)))


# ================================================================================================ G4: calendario noto in T
def test_il_calendario_noto_in_t_contiene_gli_eventi_senza_noto_dal_e_quelli_con_noto_dal_fino_a_t():
    T0 = ns("2025-11-10T12:00:00+00:00")
    t, p = calendario([
        ("2025-11-01T10:00:00+00:00", True, None, None),                      # a: senza noto_dal, programmato, già passato
        ("2025-11-02T11:00:00+00:00", False, None, None),                     # b: non programmato, già avvenuto
        ("2025-11-12T20:00:00+00:00", True, "2025-11-10T12:00:01+00:00", None),   # c: annunciato un secondo dopo T
        ("2025-11-12T21:00:00+00:00", True, None, "2025-11-10T12:00:01+00:00"),   # d: ritirato un secondo dopo T: aperto
        ("2025-11-12T22:00:00+00:00", True, "2025-11-10T12:00:00+00:00", None),   # e: noto_dal = T: c'è
        ("2025-11-15T10:00:00+00:00", True, None, None),                      # f: senza noto_dal, programmato, futuro
        ("2025-11-16T10:00:00+00:00", False, None, None),                     # g: non programmato futuro: non esiste
        ("2025-11-12T23:00:00+00:00", True, None, "2025-11-10T12:00:00+00:00"),   # h: ritirato esattamente in T: ritirato
    ])
    nomi = "abcdefgh"
    ordine = sorted(range(8), key=lambda k: [ns(x) for x in (
        "2025-11-01T10:00:00+00:00", "2025-11-02T11:00:00+00:00", "2025-11-12T20:00:00+00:00", "2025-11-12T21:00:00+00:00",
        "2025-11-12T22:00:00+00:00", "2025-11-15T10:00:00+00:00", "2025-11-16T10:00:00+00:00", "2025-11-12T23:00:00+00:00")][k])
    per_riga = [nomi[k] for k in ordine]
    t_t, p_t = V2.calendario_noto_in(t, p, T0)
    presenti = [per_riga[i] for i in range(8) if ns(str(pd.Timestamp(int(t[i]), tz="UTC"))) in set(t_t.tolist())]
    assert presenti == sorted("abdefh", key=per_riga.index)               # c (annuncio dopo T) e g (non programmato futuro) no
    fine_t = dict(zip(t_t.tolist(), t_t.valido_fino.tolist()))
    assert fine_t[ns("2025-11-12T21:00:00+00:00")] == T0 + 1               # d: il ritiro futuro non è noto: finto T + 1
    assert fine_t[ns("2025-11-12T23:00:00+00:00")] == T0                   # h: ritirato in T: il ritiro è quello vero
    assert fine_t[ns("2025-11-01T10:00:00+00:00")] == SENZA_FINE
    assert t_t.noto_dal.tolist() == [SENZA_NOTO if ns(str(pd.Timestamp(int(x), tz="UTC"))) != ns("2025-11-12T22:00:00+00:00")
                                     else ns("2025-11-10T12:00:00+00:00") for x in t_t.tolist()]


def test_sui_calendari_senza_i_campi_il_calendario_noto_in_t_e_la_regola_di_prima_al_bit():
    rng = np.random.default_rng(20261018)
    for _ in range(300):
        n = int(rng.integers(0, 25))
        t = np.sort(rng.integers(ns("2024-01-01T00:00:00+00:00"), ns("2024-03-01T00:00:00+00:00"), size=n)).astype(np.int64)
        p = rng.random(n) < 0.7
        fino = int(rng.integers(ns("2023-12-25T00:00:00+00:00"), ns("2024-03-05T00:00:00+00:00")))
        atteso_t, atteso_p = t[p | (t <= fino)], p[p | (t <= fino)]
        dato_t, dato_p = V2.calendario_noto_in(t, p, fino)
        assert type(dato_t) is np.ndarray and np.array_equal(dato_t, atteso_t) and np.array_equal(dato_p, atteso_p)


def calendario_casuale(rng: np.random.Generator) -> tuple[esterni.TempiCausali, np.ndarray]:
    """Un calendario causale a caso, con le regole della lettura (``noto_dal`` ≤ ora; ``valido_fino`` dopo ``noto_dal``)."""
    n = int(rng.integers(1, 25))
    base, ora = ns("2025-10-01T00:00:00+00:00"), 86_400 * 10**9
    t = np.sort(base + rng.integers(0, 50 * 24 * 60, size=n) * NS_MIN).astype(np.int64)
    noto = np.where(rng.random(n) < 0.4, t - rng.integers(0, 12 * 24 * 60, size=n) * NS_MIN, SENZA_NOTO)
    fino = np.where(rng.random(n) < 0.3, t + (rng.integers(-8 * 24 * 60, 6 * 24 * 60, size=n)) * NS_MIN, SENZA_FINE)
    fino = np.where((fino != SENZA_FINE) & (noto != SENZA_NOTO) & (fino <= noto), noto + NS_MIN, fino)
    return esterni.TempiCausali(t, noto.astype(np.int64), fino.astype(np.int64)), rng.random(n) < 0.8


def test_le_distanze_col_calendario_noto_in_t_sono_quelle_del_calendario_intero_fino_a_t_su_calendari_casuali():
    rng = np.random.default_rng(18102026)
    base = ns("2025-09-25T00:00:00+00:00")
    x = base + np.arange(0, 60 * 24 * 60, 7, dtype=np.int64) * NS_MIN              # chiusure ogni 7 minuti per 60 giorni
    for _ in range(120):
        t, p = calendario_casuale(rng)
        pieno = esterni.distanze_eventi(x, t, p, TAPPO)
        # T su una chiusura, e attorno a ogni annuncio, ritiro e ora di evento
        candidati = [int(x[int(rng.integers(0, x.size))])]
        for v in (*t.tolist(), *t.noto_dal[t.noto_dal != SENZA_NOTO].tolist(), *t.valido_fino[t.valido_fino != SENZA_FINE].tolist()):
            candidati += [v - NS_MIN, v, v + NS_MIN]
        for fino in candidati[:40]:
            k = x <= fino
            parziale = esterni.distanze_eventi(x[k], *V2.calendario_noto_in(t, p, fino), TAPPO)
            assert stessi_byte(parziale[0], pieno[0][k]) and stessi_byte(parziale[1], pieno[1][k]), \
                (pd.Timestamp(fino, tz="UTC"), t.tolist(), t.noto_dal.tolist(), t.valido_fino.tolist())


# ================================================================================================ G3: il controllo negativo
def test_il_caso_di_nota4_l_nfp_del_20_novembre_ha_il_suo_taglio_e_la_piantata_differisce():
    ts = righe_di_mercato("2025-10-26T22:00:00+00:00", "2025-11-30T00:00:00+00:00")
    ing = ingressi(BLS_2025)
    cal = V2.controllo_negativo_calendario(ing, ts)
    provati = [e for e in cal["eventi"] if "saltato" not in e]
    # l'NFP del 20/11 è l'unico annunciato a meno di un tappo: la data nuova del CPI (24/10, annuncio l'11/10) e quella
    # dell'NFP di novembre (16/12, annuncio il 20/11) hanno l'annuncio più lontano di 7 giorni
    assert len(provati) == 1 and cal["eventi_provati"] == 1 and cal["eventi_saltati"] == 2 and cal["eventi_con_noto_dal"] == 3
    (e,) = provati
    assert e["evento_utc"] == "2025-11-20 13:30:00+00:00" and e["noto_dal_utc"] == "2025-11-15 05:00:00+00:00"
    assert e["T_utc"] == "2025-11-14 21:59:00+00:00"          # l'ultima chiusura prima del fine settimana, come in NOTA4
    assert e["versione_vera_identica_al_bit"] is True and e["versione_piantata_differisce"] is True
    assert cal["passa"] is True and cal["tutte_le_versioni_vere_identiche_al_bit"] is True
    assert all("nessuna riga" in s["saltato"] for s in cal["eventi"] if "saltato" in s)
    chiusure = ts + NS_MIN
    assert e["righe_confrontate"] == int((chiusure <= ns("2025-11-14T21:59:00+00:00")).sum())
    # la piantata differisce nelle chiusure da 7 giorni prima dell'evento (13/11 13:30, escluso) fino a T
    attese = (chiusure > ns("2025-11-13T13:30:00+00:00")) & (chiusure <= ns("2025-11-14T21:59:00+00:00"))
    assert e["righe_dove_la_piantata_differisce"] == int(attese.sum()) > 0


def test_il_taglio_di_ogni_evento_e_l_ultima_chiusura_in_ora_meno_tappo_noto_dal():
    ts = righe_di_mercato("2025-10-26T22:00:00+00:00", "2025-11-30T00:00:00+00:00")
    chiusure = ts + NS_MIN
    righe = [("2025-11-12T13:30:00+00:00", True, "2025-11-10T08:00:00+00:00", None),
             ("2025-11-18T13:30:00+00:00", True, "2025-11-14T10:00:00+00:00", None)]
    cal = V2.controllo_negativo_calendario(ingressi(righe), ts)
    for e, noto in zip(cal["eventi"], ("2025-11-10T08:00:00+00:00", "2025-11-14T10:00:00+00:00")):
        assert e["T_utc"] == str(pd.Timestamp(int(chiusure[chiusure < ns(noto)].max()), tz="UTC"))
    assert cal["eventi"][0]["T_utc"] == "2025-11-10 07:59:00+00:00"          # lunedì: il mercato è aperto
    assert cal["eventi"][1]["T_utc"] == "2025-11-14 09:59:00+00:00"          # la chiusura delle 10:00 non è < noto_dal


def test_un_evento_regolare_fra_noto_dal_e_l_evento_nasconde_il_rinvio_e_l_evento_si_salta():
    """Se un altro evento programmato e già noto sta fra ogni T possibile e la data nuova, in ogni riga fino a T il
    prossimo evento è quello: in nessun T le due versioni differiscono (G3.3), l'evento si salta col motivo e, se non ne
    resta nessun altro, la verifica si ferma (prova cieca). Con un altro evento provabile, la prova passa."""
    ts = righe_di_mercato("2025-10-26T22:00:00+00:00", "2025-11-30T00:00:00+00:00")
    senza = V2.controllo_negativo_calendario(ingressi(BLS_2025), ts)
    assert senza["passa"] is True
    regolare = ("2025-11-17T13:30:00+00:00", True, None, None)
    with pytest.raises(ConfigError, match="prova cieca"):
        V2.controllo_negativo_calendario(ingressi(BLS_2025 + [regolare]), ts)
    altro = ("2025-11-27T13:30:00+00:00", True, "2025-11-22T12:00:00+00:00", None)      # un annuncio provabile
    con = V2.controllo_negativo_calendario(ingressi(BLS_2025 + [regolare, altro]), ts)
    celato = [e for e in con["eventi"] if e["evento_utc"] == "2025-11-20 13:30:00+00:00"]
    assert len(celato) == 1 and celato[0]["saltato"].startswith("nessun T dove le versioni differiscono")
    (e,) = [e for e in con["eventi"] if "saltato" not in e]
    assert e["evento_utc"] == "2025-11-27 13:30:00+00:00" and e["versione_piantata_differisce"] is True
    assert con["passa"] is True and con["eventi_provati"] == 1 and con["eventi_saltati"] == 3


def test_la_data_originaria_ancora_valida_e_piu_vicina_non_da_un_falso_stop():
    """Il difetto ALTA della revisione R3: NFP di gennaio 2026, data originaria 06/02 13:30 ritirata all'annuncio (05/02
    05:00), data nuova 11/02 13:30 con ``noto_dal`` 05/02 05:00. In [04/02 13:30, 05/02 05:00) la data originaria è ancora
    valida e più vicina: in nessun T la piantata col calendario intero differisce da quella col calendario noto in T.
    Prima si prendeva comunque l'ultima chiusura prima di ``noto_dal`` e la prova falliva sempre (falso STOP); ora
    l'evento si salta col motivo e la prova, con l'NFP di novembre 2025 che ha il suo taglio, passa."""
    ts = righe_di_mercato("2025-10-26T22:00:00+00:00", "2026-02-28T00:00:00+00:00")
    febbraio = [("2026-02-06T13:30:00+00:00", True, None, "2026-02-05T05:00:00+00:00"),
                ("2026-02-11T13:30:00+00:00", True, "2026-02-05T05:00:00+00:00", None)]
    cal = V2.controllo_negativo_calendario(ingressi(BLS_2025 + febbraio), ts)
    (nfp_feb,) = [e for e in cal["eventi"] if e["evento_utc"] == "2026-02-11 13:30:00+00:00"]
    assert nfp_feb["saltato"].startswith("nessun T dove le versioni differiscono")
    (nov,) = [e for e in cal["eventi"] if "saltato" not in e]
    assert nov["evento_utc"] == "2025-11-20 13:30:00+00:00" and nov["T_utc"] == "2025-11-14 21:59:00+00:00"
    assert cal["passa"] is True and cal["tutte_le_versioni_piantate_differiscono"] is True
    with pytest.raises(ConfigError, match="prova cieca"):                    # da solo, l'evento di febbraio non si prova
        V2.controllo_negativo_calendario(ingressi([BLS_2025[8]] + febbraio), ts)


def test_il_taglio_e_l_ultima_chiusura_dove_le_versioni_differiscono_non_sempre_l_ultima_prima_di_noto_dal():
    """Un evento K (18/11 13:30) annunciato il 14/11 alle 12:00 sta prima della data nuova N (20/11 13:30, annunciata il
    15/11 alle 05:00): da quando K è noto, in ogni riga il prossimo evento è K in tutte e due le versioni e N è nascosto;
    prima, la piantata col calendario intero vede K e quella col calendario noto in T no. Il taglio di N è quindi l'ultima
    chiusura prima delle 12:00 del 14/11, non le 21:59 del venerdì."""
    ts = righe_di_mercato("2025-10-26T22:00:00+00:00", "2025-11-30T00:00:00+00:00")
    righe = [("2025-11-20T13:30:00+00:00", True, "2025-11-15T05:00:00+00:00", None),
             ("2025-11-18T13:30:00+00:00", True, "2025-11-14T12:00:00+00:00", None)]
    cal = V2.controllo_negativo_calendario(ingressi(righe), ts)
    per_evento = {e["evento_utc"]: e for e in cal["eventi"]}
    assert per_evento["2025-11-20 13:30:00+00:00"]["T_utc"] == "2025-11-14 11:59:00+00:00"
    assert per_evento["2025-11-18 13:30:00+00:00"]["T_utc"] == "2025-11-14 11:59:00+00:00"
    assert cal["passa"] is True and cal["eventi_provati"] == 2


# public release: the real macro calendars live under the data root, which is not distributed
CALENDARI_VERI = (Path(os.environ["RFES_DATA_ROOT"]) / "conferma_cot_calendari_20261018" / "calendari"
                  if os.environ.get("RFES_DATA_ROOT") else None)


def calendario_vero_2025_2026() -> list[tuple]:
    """Le righe dei calendari macro veri (FOMC, CPI, NFP: 2010-2025 e 2025-2026) dal 01/06/2025: SOLO tempi (ora,
    programmato, ``noto_dal``, ``valido_fino``), nessun prezzo. Un file mancante è un errore, non un salto del test."""
    righe = set()
    for nome in ("fomc_statement_2025_2026.csv", "cpi_2025_2026.csv", "nfp_employment_situation_2025_2026.csv",
                 "fomc_statement_2010_2025.csv", "cpi_2010_2025.csv", "nfp_employment_situation_2010_2025.csv"):
        with open(CALENDARI_VERI / nome, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if not r["ora_utc"] or pd.Timestamp(r["ora_utc"]) < pd.Timestamp("2025-06-01", tz="UTC"):
                    continue
                prog = (r.get("non_programmata") or "False").strip().lower() != "true"
                righe.add((str(pd.Timestamp(r["ora_utc"])), prog, str(pd.Timestamp(r["noto_dal"])) if r.get("noto_dal") else None,
                           str(pd.Timestamp(r["valido_fino"])) if r.get("valido_fino") else None))
    return sorted(righe, key=lambda r: (ns(r[0]), r[1], r[2] or "", r[3] or ""))


@pytest.mark.skipif(CALENDARI_VERI is None, reason="needs the real macro calendars 2025-2026 (set RFES_DATA_ROOT)")
def test_con_i_tempi_dei_calendari_veri_2025_2026_la_prova_passa():
    """I tempi veri del periodo nuovo (rinvii e annullamenti di BLS del 2025-2026) su righe sintetiche in orario CME: la
    prova passa, l'NFP del 20/11/2025 ha il taglio del venerdì e quello dell'11/02/2026 si salta col motivo."""
    ts = righe_di_mercato("2025-09-28T22:00:00+00:00", "2026-10-17T00:00:00+00:00")
    cal = V2.controllo_negativo_calendario(ingressi(calendario_vero_2025_2026()), ts)
    assert cal["passa"] is True and cal["eventi_provati"] >= 1
    per_evento = {e["evento_utc"]: e for e in cal["eventi"]}
    assert per_evento["2025-11-20 13:30:00+00:00"]["T_utc"] == "2025-11-14 21:59:00+00:00"
    assert per_evento["2026-02-11 13:30:00+00:00"]["saltato"].startswith("nessun T dove le versioni differiscono")


def test_senza_nessun_evento_con_un_taglio_valido_la_verifica_si_ferma():
    ts = righe_di_mercato("2025-10-26T22:00:00+00:00", "2025-11-30T00:00:00+00:00")
    solo_lontani = [r for r in BLS_2025 if r[0] != "2025-11-20T13:30:00+00:00"]          # senza l'unico provabile
    with pytest.raises(ConfigError, match="prova cieca"):
        V2.controllo_negativo_calendario(ingressi(solo_lontani), ts)
    senza_righe = righe_di_mercato("2025-10-26T22:00:00+00:00", "2025-11-12T00:00:00+00:00")   # il mercato finisce prima
    with pytest.raises(ConfigError, match="prova cieca"):
        V2.controllo_negativo_calendario(ingressi(BLS_2025), senza_righe)
    plain = [("2025-11-20T13:30:00+00:00", True, None, None)]
    t, p = calendario(plain)
    with pytest.raises(ConfigError, match="cieco"):
        V2.controllo_negativo_calendario(types.SimpleNamespace(cfg=ingressi(plain).cfg,
                                                               eventi={"macro": (t.view(np.ndarray), p)}), ts)


def test_il_tappo_viene_dalla_config_e_non_dal_codice():
    ts = righe_di_mercato("2025-10-26T22:00:00+00:00", "2025-11-30T00:00:00+00:00")
    with pytest.raises(ConfigError, match="prova cieca"):                  # con tre giorni di tappo l'annuncio è troppo lontano
        V2.controllo_negativo_calendario(ingressi(BLS_2025, tappo=3 * 1440.0), ts)
    lungo = V2.controllo_negativo_calendario(ingressi(BLS_2025, tappo=10 * 1440.0), ts)       # dieci giorni
    normale = V2.controllo_negativo_calendario(ingressi(BLS_2025), ts)
    (e,) = [e for e in lungo["eventi"] if "saltato" not in e]
    (n,) = [e for e in normale["eventi"] if "saltato" not in e]
    assert lungo["tappo_min"] == 14400.0 and e["T_utc"] == n["T_utc"]
    assert e["righe_dove_la_piantata_differisce"] > n["righe_dove_la_piantata_differisce"]


def test_i_guasti_piantati_nel_calendario_e_nel_codice_si_scoprono(monkeypatch):
    ts = righe_di_mercato("2025-10-26T22:00:00+00:00", "2025-11-30T00:00:00+00:00")
    ing = ingressi(BLS_2025)
    assert V2.controllo_negativo_calendario(ing, ts)["passa"] is True
    with monkeypatch.context() as mp:                    # (1) il calendario noto in T della regola di prima: prova cieca
        mp.setattr(V2, "calendario_noto_in", lambda t, p, f: (t[p | (t <= f)], p[p | (t <= f)]))
        with pytest.raises(ConfigError, match="prova cieca"):      # in nessun T le versioni differiscono: si ferma
            V2.controllo_negativo_calendario(ing, ts)
    with monkeypatch.context() as mp:                    # (2) il codice piantato che rispetta noto_dal: prova cieca
        mp.setattr(V2, "o_to_next_ignorando_noto_dal",
                   lambda x, t, p, tappo: esterni.distanze_eventi(x, t, p, tappo)[0])
        with pytest.raises(ConfigError, match="prova cieca"):
            V2.controllo_negativo_calendario(ing, ts)
    with monkeypatch.context() as mp:                    # (3) il codice vero che ignora noto_dal: non coincide
        vero = esterni.distanze_causali
        mp.setattr(esterni, "distanze_causali", lambda x, t, p, n, f, tappo: vero(
            x, t, p, np.full(n.shape, SENZA_NOTO, np.int64), f, tappo))
        cal = V2.controllo_negativo_calendario(ing, ts)
        assert cal["passa"] is False and cal["tutte_le_versioni_vere_identiche_al_bit"] is False
    with monkeypatch.context() as mp:                    # (4) un calendario noto in T che butta il ritiro vero dell'altro
        vero_noto = V2.calendario_noto_in

        def senza_ritiri(t, p, f):
            tt, pp = vero_noto(t, p, f)
            if isinstance(tt, esterni.TempiCausali):
                tt = esterni.TempiCausali(tt.view(np.ndarray), tt.noto_dal, np.full(tt.shape, SENZA_FINE, np.int64))
            return tt, pp
        mp.setattr(V2, "calendario_noto_in", senza_ritiri)
        assert V2.controllo_negativo_calendario(ing, ts)["tutte_le_versioni_vere_identiche_al_bit"] is False
    assert V2.controllo_negativo_calendario(ing, ts)["passa"] is True            # tolti i guasti, torna a posto


def test_il_controllo_del_calendario_stampa_solo_tempi_conteggi_e_booleani():
    ts = righe_di_mercato("2025-10-26T22:00:00+00:00", "2025-11-30T00:00:00+00:00")
    cal = V2.controllo_negativo_calendario(ingressi(BLS_2025), ts)

    def foglie(x):
        if isinstance(x, dict):
            for v in x.values():
                yield from foglie(v)
        elif isinstance(x, list):
            for v in x:
                yield from foglie(v)
        else:
            yield x
    for f in foglie(cal):
        assert isinstance(f, (bool, int, str)) or f == TAPPO, f
    stringhe = [f for f in foglie(cal) if isinstance(f, str)]
    assert all(s.startswith("20") or s in ("macro",) or "nessuna riga" in s for s in stringhe), stringhe


# ================================================================================================ D5.5
CSV_COLONNE = ["data", "ora_utc", "non_programmata", "noto_dal", "valido_fino"]


def scrivi_calendari(cartella: Path, righe: list[tuple]) -> Path:
    """Tre file di calendario (fomc con ``non_programmata``, cpi, nfp) con le righe date, il manifesto con gli sha256 e un
    ``comune.json`` minimo. Restituisce il percorso del ``comune.json``."""
    cartella.mkdir(parents=True, exist_ok=True)
    per_file = {"fomc.csv": [], "cpi.csv": [], "nfp.csv": []}
    for r in righe:
        nome = "fomc.csv" if not r[1] or r[0] in ("2025-10-29T18:00:00+00:00", "2025-12-10T19:00:00+00:00") else (
            "nfp.csv" if ("13:30:00" in r[0] and r[0] != "2025-11-13T13:30:00+00:00") else "cpi.csv")
        per_file[nome].append(r)
    voci, manifest = [], []
    for nome, lista in per_file.items():
        con_colonna = nome == "fomc.csv"
        with open(cartella / nome, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(CSV_COLONNE if con_colonna else [c for c in CSV_COLONNE if c != "non_programmata"])
            for ora, prog, noto, fino in lista:
                riga = [ora[:10], ora.replace("+00:00", "Z")] + ([str(not prog)] if con_colonna else []) + \
                       [(noto or "").replace("+00:00", "Z"), (fino or "").replace("+00:00", "Z")]
                w.writerow(riga)
        manifest.append({"file": nome, "sha256": sha256_bytes((cartella / nome).read_bytes())})
        voci.append({"file": nome, "colonna_ora": "ora_utc", "colonna_non_programmata": "non_programmata" if con_colonna else None})
    (cartella / "MANIFEST.json").write_text(json.dumps({"file": manifest}), encoding="utf-8")
    comune = {"input": {"fonti": {"cot_calendari": {"cartella": str(cartella), "manifest": "MANIFEST.json"}},
                        "eventi": {"tappo_min": 10080, "macro": voci}},
              "conferma": {"oscura_prezzi_dal": OSCURA}, "taglio_utc": "2026-10-17T00:00:00+00:00"}
    p = cartella / "comune.json"
    p.write_text(json.dumps(comune), encoding="utf-8")
    return p


def eventi_dalla_pipeline(comune_json: Path) -> tuple[esterni.TempiCausali, np.ndarray]:
    """I calendari letti con il lettore della pipeline, come fa lo step 2."""
    comune = json.loads(comune_json.read_text(encoding="utf-8"))
    fonte = Nodo(comune["input"]["fonti"]["cot_calendari"], "fonte")
    tempi, prog, _ = esterni.leggi_eventi(fonte, comune["input"]["eventi"]["macro"], ns("2026-10-17T00:00:00+00:00"))
    return tempi, prog


def scrivi_minuto(percorso: Path, ts: np.ndarray) -> Path:
    """Il minuto dell'asset ridotto alle due colonne che legge lo script: ``ts`` e ``sessione`` (nessun prezzo)."""
    sessione = (pd.DatetimeIndex(ts.astype("datetime64[ns]")) + pd.Timedelta(hours=1)).normalize().date
    pq.write_table(pa.table({"ts": pa.array(ts, pa.int64()).cast(pa.timestamp("ns", tz="UTC")),
                             "sessione": pa.array(sessione, pa.date32())}), percorso)
    return percorso


def conteggio_semplice(righe: list[tuple], ts: np.ndarray, dal: int, tappo_min: float = TAPPO) -> tuple[int, int, int]:
    """Il terzo conteggio, dalle definizioni e senza ricerche ordinate: per ogni chiusura x ≥ dal, il prossimo evento e
    l'ultimo nelle due versioni, in minuti. Restituisce (righe che differiscono, solo prossimo, solo ultimo)."""
    ev = [(ns(o), p, None if n is None else ns(n), None if f is None else ns(f)) for o, p, n, f in righe]
    qualunque = prossimo = ultimo = 0
    for x in (int(t) + NS_MIN for t in ts if int(t) + NS_MIN >= dal):
        def minuti(candidati, segno):
            return min([tappo_min] + [(segno * (e - x)) / 60e9 for e in candidati])
        nc = minuti([o for o, p, n, f in ev if p and o > x and (n is None or n <= x) and (f is None or x < f)], 1)
        ne = minuti([o for o, p, n, f in ev if p and o > x and f is None], 1)
        uc = minuti([o for o, p, n, f in ev if o <= x and f is None], -1)
        ue = minuti([o for o, p, n, f in ev if o <= x and f is None], -1)
        prossimo += nc != ne
        ultimo += uc != ue
        qualunque += (nc != ne) or (uc != ue)
    return qualunque, prossimo, ultimo


def test_il_conteggio_di_d55_e_uguale_nella_pipeline_nello_script_e_nel_conto_semplice(tmp_path, d55):
    comune = scrivi_calendari(tmp_path / "cal", BLS_2025)
    ts = righe_di_mercato("2025-09-22T22:00:00+00:00", "2025-12-20T00:00:00+00:00")
    minuto = scrivi_minuto(tmp_path / "minuto.parquet", ts)
    ing = types.SimpleNamespace(cfg=ingressi(BLS_2025).cfg, eventi={"macro": eventi_dalla_pipeline(comune)})
    pipeline = V2.conteggio_d55(ing, ts)
    script = d55.conta(comune, minuto, dt.date(2025, 9, 22), dt.date(2025, 12, 31))
    semplice = conteggio_semplice(BLS_2025, ts, ns(OSCURA))
    assert pipeline["righe_che_differiscono"] == script["righe_che_differiscono"] == semplice[0] > 0
    assert pipeline["o_to_next_macro_differisce"] == script["o_to_next_macro_differisce"] == semplice[1]
    assert pipeline["o_since_last_macro_differisce"] == script["o_since_last_macro_differisce"] == semplice[2] == 0
    assert pipeline["righe_dal_istante"] == script["righe_dal_istante"] == int((ts + NS_MIN >= ns(OSCURA)).sum())
    assert pipeline["dal_utc"] == script["dal_utc"] == "2025-09-28 00:00:00+00:00"
    assert script["con_noto_dal"] == 3 and script["con_valido_fino"] == 5 and script["righe_del_calendario"] == len(BLS_2025)


def test_il_conteggio_di_d55_a_mano_per_le_due_fasi_del_rinvio_dell_nfp(tmp_path, d55):
    """Il solo rinvio dell'NFP di settembre, con l'evento regolare delle 18:00 del 01/10. Fase 1: dalle 18:00 del 01/10
    (prima l'evento regolare è il più vicino per tutte e due le versioni) fino all'uscita originaria del 03/10 la versione
    causale vede l'NFP del 03/10 e quella a date effettive no. Fase 2: dalle 13:30 del 13/11 (un tappo prima) fino
    all'annuncio la versione a date effettive vede l'NFP del 20/11 e quella causale no. Le righe che differiscono sono
    esattamente quelle delle due fasi, con chiusura dal 28/09."""
    righe = [r for r in BLS_2025 if r[0] in ("2025-10-03T13:30:00+00:00", "2025-11-20T13:30:00+00:00",
                                              "2025-10-01T18:00:00+00:00")]
    ts = righe_di_mercato("2025-09-22T22:00:00+00:00", "2025-12-20T00:00:00+00:00")
    c = ts + NS_MIN
    fase1 = (c >= ns("2025-10-01T18:00:00+00:00")) & (c < ns("2025-10-03T13:30:00+00:00"))
    fase2 = (c > ns("2025-11-13T13:30:00+00:00")) & (c < ns("2025-11-15T05:00:00+00:00"))
    atteso = int(((fase1 | fase2) & (c >= ns(OSCURA))).sum())
    assert int(fase1.sum()) > 500 and int(fase2.sum()) > 500
    comune = scrivi_calendari(tmp_path / "cal", righe)
    ing = types.SimpleNamespace(cfg=ingressi(righe).cfg, eventi={"macro": eventi_dalla_pipeline(comune)})
    script = d55.conta(comune, scrivi_minuto(tmp_path / "m.parquet", ts), dt.date(2025, 9, 22), dt.date(2025, 12, 31))
    assert V2.conteggio_d55(ing, ts)["righe_che_differiscono"] == script["righe_che_differiscono"] == atteso
    assert conteggio_semplice(righe, ts, ns(OSCURA))[0] == atteso


def test_un_evento_regolare_piu_vicino_nasconde_un_rinvio_e_il_conteggio_usa_tutti_gli_eventi(tmp_path, d55):
    """G6: con i soli eventi rinviati il conteggio sarebbe più alto (le 18:00 del 01/10 non nasconderebbero l'NFP del 03/10
    fra il 28/09 e il 01/10): il valore atteso è quello calcolato su tutti gli eventi."""
    ts = righe_di_mercato("2025-09-22T22:00:00+00:00", "2025-12-20T00:00:00+00:00")
    comune = scrivi_calendari(tmp_path / "cal", BLS_2025)
    minuto = scrivi_minuto(tmp_path / "m.parquet", ts)
    tutti = d55.conta(comune, minuto, dt.date(2025, 9, 22), dt.date(2025, 12, 31))["righe_che_differiscono"]
    solo_rinviati = [r for r in BLS_2025 if r[2] is not None or r[3] is not None]
    pochi = conteggio_semplice(solo_rinviati, ts, ns(OSCURA))[0]
    assert pochi > tutti                                                # il valore atteso dai soli rinviati sarebbe sbagliato
    c = ts + NS_MIN
    celate = (c >= ns(OSCURA)) & (c < ns("2025-10-01T18:00:00+00:00"))
    assert 0 < pochi - tutti <= int(celate.sum()) + 5


def test_il_conteggio_e_zero_senza_righe_dall_istante_e_con_calendari_senza_campi(tmp_path, d55):
    ts = righe_di_mercato("2025-09-22T22:00:00+00:00", "2025-12-20T00:00:00+00:00")
    comune = scrivi_calendari(tmp_path / "cal", BLS_2025)
    prima = ts[ts + NS_MIN < ns(OSCURA)]
    ing = types.SimpleNamespace(cfg=ingressi(BLS_2025).cfg, eventi={"macro": eventi_dalla_pipeline(comune)})
    assert V2.conteggio_d55(ing, prima)["righe_dal_istante"] == 0 and V2.conteggio_d55(ing, prima)["righe_che_differiscono"] == 0
    vecchio = [r[:2] + (None, None) for r in BLS_2025 if r[2] is None and r[3] is None]
    cartella = tmp_path / "vecchio"
    comune_v = scrivi_calendari(cartella, vecchio)
    ing_v = types.SimpleNamespace(cfg=ingressi(vecchio).cfg, eventi={"macro": eventi_dalla_pipeline(comune_v)})
    assert not isinstance(ing_v.eventi["macro"][0], esterni.TempiCausali)
    assert V2.conteggio_d55(ing_v, ts)["righe_che_differiscono"] == 0
    assert d55.conta(comune_v, scrivi_minuto(tmp_path / "mv.parquet", ts), dt.date(2025, 9, 22),
                     dt.date(2025, 12, 31))["righe_che_differiscono"] == 0


def test_lo_script_e_le_funzioni_della_pipeline_danno_le_stesse_distanze_su_calendari_casuali(d55):
    """Il ciclo semplice dello script contro ``distanze_causali`` e ``distanze_eventi`` della pipeline, riga per riga, su
    calendari casuali e su chiusure che cadono anche esattamente sugli eventi, sugli annunci e sui ritiri."""
    rng = np.random.default_rng(55)
    for _ in range(80):
        t, p = calendario_casuale(rng)
        eventi = [{"ora": int(o), "programmato": bool(pp), "noto": None if n == SENZA_NOTO else int(n),
                   "fino": None if f == SENZA_FINE else int(f)}
                  for o, pp, n, f in zip(t.tolist(), p.tolist(), t.noto_dal.tolist(), t.valido_fino.tolist())]
        ore = [e["ora"] for e in eventi]
        speciali = [v + d * NS_MIN for v in (*ore, *[e["noto"] for e in eventi if e["noto"] is not None],
                                              *[e["fino"] for e in eventi if e["fino"] is not None]) for d in (-1, 0, 1)]
        x = np.unique(np.r_[ns("2025-09-28T00:00:00+00:00") + rng.integers(0, 60 * 1440, size=300) * NS_MIN,
                            np.array(speciali, np.int64)]).astype(np.int64)
        causale = esterni.distanze_eventi(x, t, p, TAPPO)
        effettiva = esterni.distanze_eventi(x, *esterni.date_effettive(t, p), TAPPO)
        tappo = int(TAPPO * NS_MIN)
        for i, xi in enumerate(x.tolist()):
            for versione, ref in ((True, causale), (False, effettiva)):
                prossimo, ultimo = d55.distanze(xi, ore, eventi, tappo, versione)
                assert prossimo / 60e9 == ref[0][i] and ultimo / 60e9 == ref[1][i], (versione, xi)


def test_lo_script_si_ferma_su_input_sbagliati_senza_ripieghi(tmp_path, d55, capsys):
    comune = scrivi_calendari(tmp_path / "cal", BLS_2025)
    ts = righe_di_mercato("2025-09-22T22:00:00+00:00", "2025-10-20T00:00:00+00:00")
    minuto = scrivi_minuto(tmp_path / "m.parquet", ts)
    d0, d1 = dt.date(2025, 9, 22), dt.date(2025, 12, 31)
    assert d55.conta(comune, minuto, d0, d1)["righe_dal_istante"] > 0
    # un CSV cambiato dopo il manifesto
    with open(tmp_path / "cal" / "nfp.csv", "a", encoding="utf-8") as f:
        f.write("2025-12-31,2025-12-31T13:30:00Z,,\n")
    with pytest.raises(d55.Errore, match="sha256 diverso dal manifesto"):
        d55.conta(comune, minuto, d0, d1)
    # una cella che non è un istante
    cal2 = scrivi_calendari(tmp_path / "cal2", BLS_2025)
    testo = (tmp_path / "cal2" / "cpi.csv").read_text(encoding="utf-8").replace("2025-10-24T12:30:00Z", "domani", 1)
    (tmp_path / "cal2" / "cpi.csv").write_text(testo, encoding="utf-8")
    manifest = json.loads((tmp_path / "cal2" / "MANIFEST.json").read_text(encoding="utf-8"))
    for v in manifest["file"]:
        v["sha256"] = sha256_bytes((tmp_path / "cal2" / v["file"]).read_bytes())
    (tmp_path / "cal2" / "MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(d55.Errore, match="non è un istante ISO"):
        d55.conta(cal2, minuto, d0, d1)
    # chiave dell'oscuramento assente: nessun ripiego
    cal3 = scrivi_calendari(tmp_path / "cal3", BLS_2025)
    dati = json.loads(cal3.read_text(encoding="utf-8"))
    del dati["conferma"]
    cal3.write_text(json.dumps(dati), encoding="utf-8")
    with pytest.raises(d55.Errore, match="chiave «conferma.oscura_prezzi_dal» assente"):
        d55.conta(cal3, minuto, d0, d1)
    # da riga di comando: un errore dà codice 2 e il messaggio, un buon input il JSON
    assert d55.main(["--minuto", str(minuto), "--d0", "2025-09-22", "--d1", "2025-12-31", "--comune", str(cal2)]) == 2
    assert "ERRORE" in capsys.readouterr().err
    cal4 = scrivi_calendari(tmp_path / "cal4", BLS_2025)
    assert d55.main(["--minuto", str(minuto), "--d0", "2025-09-22", "--d1", "2025-12-31", "--comune", str(cal4)]) == 0
    uscita = json.loads(capsys.readouterr().out)
    assert uscita["righe_che_differiscono"] > 0 and set(uscita["sha256"]) >= {"comune.json", "minuto.parquet", "MANIFEST.json"}


def test_lo_script_non_dipende_dalla_pipeline_e_stampa_solo_tempi_conteggi_e_sha(tmp_path, d55):
    albero = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    importati = set()
    for nodo in ast.walk(albero):
        if isinstance(nodo, ast.Import):
            importati |= {a.name.split(".")[0] for a in nodo.names}
        elif isinstance(nodo, ast.ImportFrom):
            importati.add((nodo.module or "").split(".")[0])
    assert importati <= {"__future__", "argparse", "bisect", "csv", "datetime", "hashlib", "json", "sys", "pathlib", "pyarrow"}
    comune = scrivi_calendari(tmp_path / "cal", BLS_2025)
    ts = righe_di_mercato("2025-09-22T22:00:00+00:00", "2025-12-20T00:00:00+00:00")
    esito = d55.conta(comune, scrivi_minuto(tmp_path / "m.parquet", ts), dt.date(2025, 9, 22), dt.date(2025, 12, 31))
    assert set(esito) == {"calendario", "dal_utc", "tappo_min", "righe_dell_asset", "righe_dal_istante", "righe_che_differiscono",
                          "o_to_next_macro_differisce", "o_since_last_macro_differisce", "righe_del_calendario",
                          "con_noto_dal", "con_valido_fino", "sha256"}
    assert all(isinstance(v, (int, str)) for k, v in esito.items() if k != "sha256")
    assert all(len(v) == 64 for v in esito["sha256"].values())
    # i soli dati dell'asset che lo script legge sono le due colonne d'orologio
    letto = pq.read_schema(tmp_path / "m.parquet").names
    assert letto == ["ts", "sessione"]


def test_il_conteggio_della_pipeline_stampa_solo_conteggi_e_tempi(tmp_path):
    ts = righe_di_mercato("2025-09-22T22:00:00+00:00", "2025-12-20T00:00:00+00:00")
    out = V2.conteggio_d55(ingressi(BLS_2025), ts)
    assert set(out) == {"calendario", "dal_utc", "righe_dal_istante", "righe_che_differiscono", "o_to_next_macro_differisce",
                        "o_since_last_macro_differisce"}
    assert all(isinstance(v, (int, str)) for v in out.values())


def test_il_conteggio_di_d55_si_ferma_senza_la_chiave_di_oscuramento_e_senza_calendario_macro():
    ts = righe_di_mercato("2025-09-22T22:00:00+00:00", "2025-10-20T00:00:00+00:00")
    ing = ingressi(BLS_2025)
    dati = json.loads(json.dumps(ing.cfg.comune.dati))
    del dati["conferma"]
    senza = dataclasses.replace(ing.cfg, comune=Nodo(dati, "comune.json"))
    with pytest.raises(ConfigError, match="conferma"):
        V2.conteggio_d55(types.SimpleNamespace(cfg=senza, eventi=ing.eventi), ts)
    with pytest.raises(ConfigError, match="non ha il calendario «macro»"):
        V2.conteggio_d55(types.SimpleNamespace(cfg=ing.cfg, eventi={}), ts)


def test_la_riga_che_chiude_esattamente_all_istante_di_oscuramento_e_dentro_al_conteggio(tmp_path, d55):
    dal = ns(OSCURA)
    ts = np.array([dal - 2 * NS_MIN, dal - NS_MIN, dal, dal + NS_MIN], np.int64)          # chiusure: dal−1, dal, dal+1, dal+2
    comune = scrivi_calendari(tmp_path / "cal", BLS_2025)
    ing = types.SimpleNamespace(cfg=ingressi(BLS_2025).cfg, eventi={"macro": eventi_dalla_pipeline(comune)})
    script = d55.conta(comune, scrivi_minuto(tmp_path / "m.parquet", ts), dt.date(2025, 9, 27), dt.date(2025, 9, 29))
    assert V2.conteggio_d55(ing, ts)["righe_dal_istante"] == script["righe_dal_istante"] == 3


def test_il_conteggio_dello_script_conta_le_sole_sessioni_della_finestra(tmp_path, d55):
    """Il minuto dell'asset può avere sessioni fuori da [d0, d1] (la pipeline le legge con lo stesso filtro): lo script
    conta le righe delle sole sessioni date, e il numero è quello del conto semplice su quelle righe."""
    ts = righe_di_mercato("2025-09-22T22:00:00+00:00", "2025-12-20T00:00:00+00:00")
    comune = scrivi_calendari(tmp_path / "cal", BLS_2025)
    minuto = scrivi_minuto(tmp_path / "m.parquet", ts)
    d1 = dt.date(2025, 10, 2)                       # a metà della prima fase del rinvio dell'NFP di settembre
    sessione = (pd.DatetimeIndex(ts.astype("datetime64[ns]")) + pd.Timedelta(hours=1)).normalize().date
    dentro = np.array([s <= d1 for s in sessione])
    script = d55.conta(comune, minuto, dt.date(2025, 9, 22), d1)
    assert script["righe_dell_asset"] == int(dentro.sum()) < ts.size
    assert script["righe_che_differiscono"] == conteggio_semplice(BLS_2025, ts[dentro], ns(OSCURA))[0]
    intera = d55.conta(comune, minuto, dt.date(2025, 9, 22), dt.date(2025, 12, 31))
    assert intera["righe_che_differiscono"] > script["righe_che_differiscono"]
