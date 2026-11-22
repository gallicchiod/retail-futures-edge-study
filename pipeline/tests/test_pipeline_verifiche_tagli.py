"""Test dei tagli di verifica nel periodo nuovo (nota di chiarimento del 18/10/2026, NOTA2 D6), su dati SINTETICI.

Nessun dato vero e nessun file fuori da tmp_path: le tre verifiche (``verifica1``, ``verifica2``, ``verifica3``) girano
sul serio, con i calcoli veri degli step 1, 2 e 3, su mercati sintetici; le sole cose sostituite sono la preparazione degli
ingressi (che leggerebbe i file veri) e la versione del codice (che chiede il commit a git). Le config sono quelle vere,
mai toccate, con le chiavi nuove aggiunte in memoria.

Che cosa provano:

* la config: ``comune.json → verifica.tagli_aggiuntivi`` e ``verifica.controllo_negativo_prima_di`` sono obbligatorie
  (nessun default), ogni voce malformata è un errore duro e ferma la verifica prima di qualunque ricalcolo;
* i tagli dichiarati si aggiungono in coda ai tagli di oggi, nell'ordine della config, e ognuno cade dentro i dati;
* con l'elenco vuoto le verifiche sono quelle di prima: i valori ``GOLDEN_*`` sono quelli che il codice precedente alle
  modifiche ha dato sugli stessi scenari (chiavi del file, tagli, righe confrontate, esiti);
* il controllo negativo di ``verifica2`` resta sul taglio di prima, che deve cadere prima di
  ``controllo_negativo_prima_di`` (errore duro altrimenti, anche se le righe lette arrivano a quell'istante);
* ``verifica3`` confronta le righe entrate nei controlli con quelle registrate nel manifesto;
* il calendario macro causale (D5) arriva al calcolo troncato come lo conosceva T: senza le righe annunciate dopo T e
  senza i ritiri futuri (``calendario_noto_in``), e con un calendario senza i campi è la regola di prima, al bit;
* i tagli dichiarati hanno i denti: una fuga dal futuro nel solo troncamento dichiarato lo fa fallire.
"""
from __future__ import annotations

import copy
import dataclasses
import datetime as dt
import json
import shutil
import types
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from pipeline.s01_dati import s1_2_continui as S1
from pipeline.s02_ingressi import step2_input as S2
from pipeline.s01_dati import s1_4_prezzi_costi as S3
from pipeline.s01_dati import s1_3_controlli as V1
from pipeline.s02_ingressi import verifica2 as V2
from pipeline.s01_dati import verifica3 as V3
from pipeline.comune import costi as K
from pipeline.comune import taglio as T
from pipeline.comune.calendario import NS_MIN, Calendario
from pipeline.comune.config import CARTELLA_CONFIG, Config, ConfigError, Nodo, carica, carica_json
from pipeline.comune.costi import Specifiche
from pipeline.comune.fonti import Barre, Continuo, Quote
from pipeline.comune.manifesto import scrivi_json, sha256_bytes
from pipeline.s02_ingressi.input import esterni
from pipeline.s01_dati.s1_2_continui import Eccezioni, Ingressi, Parametri, a_parquet

PREFISSO = V1.PREFISSO_DICHIARATO
ASSENTE = object()                  # la chiave non c'è (diverso da «null» nel file)
VERO = object()                     # verifica.conteggio_d55_atteso: il valore atteso dello scenario
LIMITE_LONTANO = "2030-01-01T00:00:00+00:00"        # dopo ogni dato sintetico: il controllo negativo non lo tocca
CODICE = {"commit": "b" * 40, "albero_pulito": True}


def ns(testo: str) -> int:
    """Istante ISO con fuso → nanosecondi UTC."""
    return int(pd.Timestamp(testo).value)


def voce(istante: str, descrizione: str) -> dict:
    """Una voce di ``verifica.tagli_aggiuntivi``."""
    return {"istante": istante, "descrizione": descrizione}


def sezione(tagli=ASSENTE, prima_di=ASSENTE, calendario=ASSENTE, d55=ASSENTE) -> dict:
    """La sezione ``verifica`` di comune.json, con le chiavi che servono (``ASSENTE`` = la chiave non c'è)."""
    s = {}
    if d55 is not ASSENTE:
        s["conteggio_d55_atteso"] = d55
    if tagli is not ASSENTE:
        s["tagli_aggiuntivi"] = tagli
    if prima_di is not ASSENTE:
        s["controllo_negativo_prima_di"] = prima_di
    if calendario is not ASSENTE:
        s["controllo_negativo_calendario"] = calendario
    return s


def cfg_solo_verifica(verifica=ASSENTE) -> Config:
    """Config minima per i test della sola lettura: ``comune.json`` ha al più la sezione ``verifica``."""
    dati = {} if verifica is ASSENTE else {"verifica": verifica}
    return Config(asset="X", comune=Nodo(dati, "comune.json"), attivo=Nodo({}, "X.json"), calendario=Nodo({}, "cal"),
                  eccezioni=Nodo({}, "ecc"), file_letti={})


# ================================================================================================ lettura della config
def test_i_tagli_dichiarati_escono_nell_ordine_della_config_con_la_loro_etichetta():
    cfg = cfg_solo_verifica(sezione([voce("2025-10-03T12:31:00+00:00", "dopo"),
                                     voce("2025-10-03T14:30:00+02:00", "con un altro fuso: le 12:30 UTC"),
                                     voce("2025-06-06T00:00:00Z", "con la Z")]))
    assert V1.tagli_dichiarati(cfg) == [(PREFISSO + "dopo", ns("2025-10-03T12:31:00+00:00")),
                                        (PREFISSO + "con un altro fuso: le 12:30 UTC", ns("2025-10-03T12:30:00+00:00")),
                                        (PREFISSO + "con la Z", ns("2025-06-06T00:00:00+00:00"))]


def test_un_elenco_vuoto_e_ammesso_e_non_da_tagli():
    assert V1.tagli_dichiarati(cfg_solo_verifica(sezione([]))) == []


@pytest.mark.parametrize("verifica, messaggio", [
    (ASSENTE, "chiave «verifica» assente"),
    ({}, "chiave «tagli_aggiuntivi» assente \\(nessun default\\)"),
    ([], "«verifica» deve essere un oggetto"),
    (sezione(None), "serve un elenco"),
    (sezione({"istante": "2025-10-03T12:30:00+00:00"}), "serve un elenco"),
    (sezione(["2025-10-03T12:30:00+00:00"]), "le sole chiavi «istante» e «descrizione»"),
    (sezione([{"istante": "2025-10-03T12:30:00+00:00"}]), "le sole chiavi «istante» e «descrizione»"),
    (sezione([{**voce("2025-10-03T12:30:00+00:00", "x"), "asset": "GC"}]), "le sole chiavi «istante» e «descrizione»"),
    (sezione([voce("2025-10-03T12:30:00+00:00", "")]), "\\.descrizione: serve un testo non vuoto"),
    (sezione([voce("2025-10-03T12:30:00+00:00", "   ")]), "\\.descrizione: serve un testo non vuoto"),
    (sezione([voce("2025-10-03T12:30:00+00:00", 5)]), "\\.descrizione: serve un testo non vuoto"),
    (sezione([voce("2025-10-03T12:30:00", "senza fuso")]), "non è un istante ISO con fuso"),
    (sezione([voce("2025-10-03", "solo la data")]), "non è un istante ISO con fuso"),
    (sezione([voce("domani", "non è una data")]), "non è un istante ISO con fuso"),
    (sezione([voce(5, "non è un testo")]), "serve un istante ISO con fuso \\(testo\\)"),
    (sezione([voce(None, "null")]), "serve un istante ISO con fuso \\(testo\\)"),
    (sezione([voce("2025-10-03T12:30:30+00:00", "con i secondi")]), "deve cadere su un minuto intero"),
    (sezione([voce("2025-10-03T12:30:00.5+00:00", "con i decimi")]), "deve cadere su un minuto intero"),
    (sezione([voce("2025-10-03T12:30:00+00:00", "uno"), voce("2025-10-03T14:30:00+02:00", "lo stesso istante")]),
     "già dichiarato nella voce \\[0\\]"),
])
def test_una_config_mancante_o_malformata_e_un_errore_duro(verifica, messaggio):
    with pytest.raises(ConfigError, match=messaggio):
        V1.tagli_dichiarati(cfg_solo_verifica(verifica))


def test_il_limite_del_controllo_negativo_e_un_istante_con_fuso_e_la_chiave_e_obbligatoria():
    assert V2.limite_controllo_negativo(cfg_solo_verifica(sezione([], "2025-09-28T00:00:00+00:00"))) == \
        ns("2025-09-28T00:00:00+00:00")
    assert V2.limite_controllo_negativo(cfg_solo_verifica(sezione([], "2025-09-28T02:00:00+02:00"))) == \
        ns("2025-09-28T00:00:00+00:00")
    for verifica, messaggio in [(ASSENTE, "chiave «verifica» assente"),
                                (sezione([]), "chiave «controllo_negativo_prima_di» assente \\(nessun default\\)"),
                                (sezione([], None), "serve un istante ISO con fuso \\(testo\\)"),
                                (sezione([], 20250928), "serve un istante ISO con fuso \\(testo\\)"),
                                (sezione([], "2025-09-28"), "non è un istante ISO con fuso"),
                                (sezione([], "2025-09-28T00:00:00"), "non è un istante ISO con fuso")]:
        with pytest.raises(ConfigError, match=messaggio):
            V2.limite_controllo_negativo(cfg_solo_verifica(verifica))


def test_le_tre_verifiche_leggono_i_tagli_con_le_stesse_funzioni():
    assert V2.tagli_dichiarati is V1.tagli_dichiarati and V3.tagli_dichiarati is V1.tagli_dichiarati
    assert V2.unisci_tagli is V1.unisci_tagli and V3.unisci_tagli is V1.unisci_tagli


# ================================================================================================ unione dei tagli
TS_PROVA = np.arange(ns("2025-01-06T00:00:00+00:00"), ns("2025-01-06T02:00:00+00:00"), NS_MIN, dtype=np.int64)  # 120 righe


def test_i_dichiarati_vanno_in_coda_e_i_tagli_di_oggi_restano_come_sono():
    auto = [("a", int(TS_PROVA[5])), ("b", int(TS_PROVA[60]))]
    dich = [(PREFISSO + "tardi", int(TS_PROVA[100])), (PREFISSO + "presto", int(TS_PROVA[10]))]     # l'ordine è quello dato
    out = V1.unisci_tagli(auto, dich, lambda: TS_PROVA)
    assert out == auto + dich and out[:2] == auto and auto == [("a", int(TS_PROVA[5])), ("b", int(TS_PROVA[60]))]


def test_senza_tagli_dichiarati_si_restituiscono_quelli_di_oggi_e_non_si_guardano_le_righe():
    auto = [("a", int(TS_PROVA[5]))]
    out = V1.unisci_tagli(auto, [], lambda: pytest.fail("le righe non servono senza tagli dichiarati"))
    assert out == auto and out is not auto


@pytest.mark.parametrize("fino, dentro", [
    (int(TS_PROVA[0]), False),                   # prima della chiusura della prima riga: il troncamento sarebbe vuoto
    (int(TS_PROVA[0]) - NS_MIN, False),
    (int(TS_PROVA[0]) + NS_MIN, True),           # una riga prima di T
    (int(TS_PROVA[-1]), True),                   # tutte le righe tranne l'ultima
    (int(TS_PROVA[-1]) + NS_MIN, False),         # coinciderebbe con la corsa intera
    (int(TS_PROVA[-1]) + 3600 * 10**9, False),
])
def test_un_taglio_dichiarato_deve_cadere_dentro_i_dati(fino, dentro):
    dich = [(PREFISSO + "prova", fino)]
    if dentro:
        assert V1.unisci_tagli([], dich, lambda: TS_PROVA) == dich
    else:
        with pytest.raises(ConfigError, match="fuori dai dati della finestra"):
            V1.unisci_tagli([], dich, lambda: TS_PROVA)


def test_senza_righe_un_taglio_dichiarato_e_un_errore():
    with pytest.raises(ConfigError, match="non ha righe"):
        V1.unisci_tagli([], [(PREFISSO + "x", ns("2025-01-06T00:30:00+00:00"))], lambda: np.empty(0, np.int64))


# ================================================================================================ verifica1 (step 1)
CT = ZoneInfo("America/Chicago")
PAR1 = Parametri(buco_max_min=30, quote_eta_max_min=5, spread_max_tick=50, salto_k_atr=20, salto_barre_atr=60,
                 vuoto_estremo_min=60, tolleranza_griglia=1e-6)
SPEC1 = Specifiche(voce="X", tick=0.1, banda=(500.0, 8000.0))
CAL1 = Calendario(fuso=CT, apertura=dt.time(17, 0), chiusura=dt.time(16, 0), giorni=frozenset(range(5)), speciali={},
                  pause=(), copertura=((dt.date(2017, 1, 1), dt.date(2026, 12, 31)),))
D0_1, D1_1 = dt.date(2024, 10, 30), dt.date(2024, 11, 8)
ROLL_DAL = "2024-11-05"                          # il contratto cambia a mezzanotte UTC (a metà sessione)
DST_1 = "2024-11-03T23:00:00+00:00"             # domenica: riapertura dopo il cambio d'ora USA (17:00 CST)
CHIAVI_V1 = ["punto", "T_utc", "righe_confrontate", "colonne_diverse", "identiche_al_bit",
             "righe_che_dipendono_dal_futuro", "di_cui_minuti_riempiti_di_un_buco_aperto"]


def ingressi_step1(cfg: Config) -> Ingressi:
    """Un mercato sintetico di 8 sessioni: passi deterministici, un cambio di contratto, due buchi riempiti, un cambio
    d'ora, quote di un tick ogni minuto."""
    m = CAL1.griglia(D0_1, D1_1)[0]
    togli = np.zeros(m.size, bool)
    for i, n in ((5000, 4), (9000, 12)):
        togli[i:i + n] = True
    m = m[~togli]
    inst = np.where(m.astype("datetime64[ns]").astype("datetime64[D]") >= np.datetime64(ROLL_DAL), 8, 7).astype(np.int64)
    passi = np.tile([1, -1, 2, -2, 0], m.size // 5 + 1)[:m.size] * 0.1
    close = np.round(2000.0 + np.cumsum(passi), 1)
    open_ = np.round(np.r_[2000.0, close[:-1]], 1)
    high = np.round(np.maximum(open_, close) + 0.1, 1)
    low = np.round(np.minimum(open_, close) - 0.1, 1)
    nuovo = inst == 8                             # il contratto nuovo quota 25 punti sopra il vecchio, tutte le sue barre
    open_, high, low, close = (np.round(x + 25.0 * nuovo, 1) for x in (open_, high, low, close))
    barre = Barre(ts=m, open=open_, high=high, low=low, close=close, volume=np.full(m.size, 3, np.int64), inst=inst)
    ricerca = Continuo(simbolo="X.v.0", inizio=np.array([np.datetime64("2024-01-01", "D"), np.datetime64(ROLL_DAL, "D")]),
                       fine=np.array([np.datetime64(ROLL_DAL, "D"), np.datetime64("2027-01-01", "D")]),
                       inst=np.array([7, 8], np.int64), sha256_dbn=("0" * 64,))
    negoziato = Continuo(simbolo="X.v.0", inizio=np.array([np.datetime64("2024-01-01", "D")]),
                         fine=np.array([np.datetime64("2027-01-01", "D")]), inst=np.array([9], np.int64),
                         sha256_dbn=("0" * 64,))
    tq = np.arange(int(m[0]) - 10 * NS_MIN, int(m[-1]) + 2 * NS_MIN, NS_MIN, dtype=np.int64)
    quote = Quote(ts=tq, bid=np.full(tq.size, 1999.9), ask=np.full(tq.size, 2000.0), inst=np.full(tq.size, 9, np.int64))
    return Ingressi(cfg=cfg, par=PAR1, cal=CAL1, d0=D0_1, d1=D1_1, barre=barre, quote=quote, ricerca=ricerca,
                    negoziato=negoziato, codici={7: "XZ4", 8: "XG5"}, spec_ricerca=SPEC1, spec_negoziato=SPEC1,
                    eccezioni=Eccezioni(frozenset(), frozenset(), {}), anticipi={"15": 94}, fonti=[], taglio=0,
                    seconda=None)


def esegui_v1(mod, mp: pytest.MonkeyPatch, cartella: Path, tagli=ASSENTE, prima_di=LIMITE_LONTANO, **sostituti) -> dict:
    """``mod.verifica`` (``verifica1``, o il suo congelato di prova) su uno step 1 sintetico, con una corsa ufficiale finta
    (il manifesto con lo sha delle tre uscite). ``sostituti`` rimpiazza altri nomi del modulo (spie, fughe)."""
    ing = ingressi_step1(cfg_solo_verifica(sezione(tagli, prima_di)))
    ris = S1.calcola_da(ing)
    cartella.mkdir(parents=True, exist_ok=True)
    scrivi_json({"esito": "passa", "codice": {"commit": "a" * 40},
                 "uscite": {nome: {"sha256": sha256_bytes(a_parquet(tab))}
                            for nome, tab in (("minuto.parquet", ris.minuto), ("buchi.parquet", ris.buchi),
                                              ("sessioni.parquet", ris.sessioni))}}, cartella / "manifest.json")
    mp.setattr(mod, "prepara", lambda asset, d0, d1: ing)
    mp.setattr(mod, "versione_codice", lambda: CODICE)
    for nome, valore in sostituti.items():
        mp.setattr(mod, nome, valore)
    return mod.verifica("X", D0_1, D1_1, cartella)


def sintesi(tagli: list[dict], chiavi: list[str]) -> list[tuple]:
    """I tagli di un file di verifica ridotti alle voci che contano, per confrontarli con i valori di prima."""
    return [tuple(t[k] for k in chiavi) for t in tagli]


# Tagli di oggi sullo scenario dello step 1, come li dava il codice PRIMA delle modifiche (tagli_aggiuntivi vuoto):
GOLDEN_V1: list[tuple] = [
    ("subito prima del primo roll", "2024-11-05 00:00:00+00:00", 5580, [], True, 0, 0),
    ("dentro un buco riempito (ancora aperto in T)", "2024-11-04 13:22:00+00:00", 5000, [], True, 2, 2),
    ("un'ora dopo la riapertura col nuovo orario legale", "2024-11-04 00:00:00+00:00", 4200, [], True, 0, 0),
    ("fine della prima sessione", "2024-10-30 21:00:00+00:00", 1380, [], True, 0, 0),
    ("metà della finestra", "2024-11-04 23:01:00+00:00", 5521, [], True, 0, 0),
]
CHIAVI_ESITO_V1 = ["albero_pulito_alla_verifica", "asset", "cartella", "commit_della_verifica", "commit_delle_uscite",
                   "finestra", "passa", "rilancio", "spostamento", "step"]


def test_verifica1_con_l_elenco_vuoto_e_quella_di_prima(monkeypatch, tmp_path):
    esito = esegui_v1(V1, monkeypatch, tmp_path / "u", tagli=[])
    assert sorted(esito) == CHIAVI_ESITO_V1                              # nessuna voce nuova nel file
    assert esito["passa"] is True and all(v["uguale_al_manifesto"] for v in esito["rilancio"].values())
    assert sintesi(esito["spostamento"], CHIAVI_V1) == GOLDEN_V1
    assert json.loads((tmp_path / "u" / "verifica.json").read_text(encoding="utf-8")) == json.loads(
        json.dumps(esito, default=str))


def test_verifica1_i_tagli_dichiarati_si_aggiungono_in_coda_senza_toccare_quelli_di_oggi(monkeypatch, tmp_path):
    prima = esegui_v1(V1, monkeypatch, tmp_path / "a", tagli=[])
    dichiarati = [voce("2024-11-05T00:01:00+00:00", "roll: prima riga dopo"),
                  voce(DST_1, "riapertura dopo il cambio d'ora: ultima riga prima"),
                  voce("2024-11-03T23:01:00+00:00", "riapertura dopo il cambio d'ora: prima riga dopo"),
                  voce("2024-11-02T12:00:00+00:00", "dentro la chiusura del fine settimana"),
                  voce("2024-11-08T20:59:00+00:00", "una riga prima dell'ultima")]
    dopo = esegui_v1(V1, monkeypatch, tmp_path / "b", tagli=dichiarati)
    n = len(prima["spostamento"])
    assert dopo["spostamento"][:n] == prima["spostamento"]               # i tagli di oggi: gli stessi, nello stesso ordine
    aggiunti = dopo["spostamento"][n:]
    assert [t["punto"] for t in aggiunti] == [PREFISSO + d["descrizione"] for d in dichiarati]    # ordine della config
    assert [t["T_utc"] for t in aggiunti] == [str(pd.Timestamp(d["istante"])) for d in dichiarati]
    assert all(t["identiche_al_bit"] and t["colonne_diverse"] == [] for t in aggiunti)
    assert dopo["passa"] is True
    # un minuto in più per riga: la riga che apre la sessione di domenica entra solo nel taglio «prima riga dopo»
    righe = {t["punto"].removeprefix(PREFISSO): t["righe_confrontate"] for t in aggiunti}
    assert righe["riapertura dopo il cambio d'ora: prima riga dopo"] == \
        righe["riapertura dopo il cambio d'ora: ultima riga prima"] + 1


def test_verifica1_un_taglio_dichiarato_ha_i_denti(monkeypatch, tmp_path):
    """Una fuga dal futuro che compare nel solo troncamento dichiarato fa fallire quel taglio e la verifica; quelli di oggi
    restano a posto."""
    fuga_a = ns("2024-11-05T00:01:00+00:00")
    vero = S1.calcola_da

    def calcola_con_fuga(ing, fino_ns=None, raccogli=False):
        ris = vero(ing, fino_ns, raccogli)
        if fino_ns == fuga_a:
            close = ris.minuto.column("close").to_numpy().copy()
            close[-1] += 0.1                                              # l'ultima riga conosce un prezzo che non c'era
            ris = dataclasses.replace(ris, minuto=ris.minuto.set_column(
                ris.minuto.schema.get_field_index("close"), "close", pa.array(close)))
        return ris
    esito = esegui_v1(V1, monkeypatch, tmp_path / "u", tagli=[voce("2024-11-05T00:01:00+00:00", "con la fuga"),
                                                               voce("2024-11-05T00:02:00+00:00", "senza")],
                      calcola_da=calcola_con_fuga)
    *gli_altri, con_fuga, senza = esito["spostamento"]
    assert con_fuga["colonne_diverse"] == ["close"] and con_fuga["identiche_al_bit"] is False
    assert senza["identiche_al_bit"] is True and all(t["identiche_al_bit"] for t in gli_altri)
    assert esito["passa"] is False


@pytest.mark.parametrize("tagli, prima_di, messaggio", [
    (ASSENTE, LIMITE_LONTANO, "chiave «tagli_aggiuntivi» assente"),
    (None, LIMITE_LONTANO, "serve un elenco"),
    ([voce("2024-11-05T00:00:30+00:00", "secondi")], LIMITE_LONTANO, "minuto intero"),
    ([voce("2024-12-01T00:00:00+00:00", "dopo l'ultima riga")], LIMITE_LONTANO, "fuori dai dati della finestra"),
    ([voce("2024-10-01T00:00:00+00:00", "prima della prima riga")], LIMITE_LONTANO, "fuori dai dati della finestra"),
])
def test_verifica1_una_config_sbagliata_ferma_la_verifica_prima_del_ricalcolo(monkeypatch, tmp_path, tagli, prima_di,
                                                                              messaggio):
    chiamate = []
    vero = S1.calcola_da

    def spia(ing, fino_ns=None, raccogli=False):
        chiamate.append(fino_ns)
        return vero(ing, fino_ns, raccogli)
    # il rilancio è la prima chiamata (fino_ns None): per i tagli fuori dai dati si ferma subito dopo, mai su un troncamento
    with pytest.raises(ConfigError, match=messaggio):
        esegui_v1(V1, monkeypatch, tmp_path / "u", tagli=tagli, prima_di=prima_di, calcola_da=spia)
    assert all(c is None for c in chiamate) and len(chiamate) <= 1
    assert not (tmp_path / "u" / "verifica.json").exists()


# ================================================================================================ verifica2 (step 2)
D0_2, D1_2 = dt.date(2024, 10, 1), dt.date(2024, 11, 15)
DATI_2 = "1111111"
CHIAVI_V2 = ["punto", "T_utc", "righe_confrontate", "colonne_diverse", "identiche_al_bit", "righe_prima_di_T_assenti",
             "di_cui_minuti_riempiti_di_un_buco_aperto", "blocco"]
CHIAVI_ESITO_V2_DI_PRIMA = ["albero_pulito_alla_verifica", "asset", "cartella", "commit_della_verifica",
                            "commit_delle_uscite", "controllo_negativo", "finestra", "passa", "rilancio", "spostamento",
                            "step"]
CHIAVI_ESITO_V2 = sorted(CHIAVI_ESITO_V2_DI_PRIMA + ["controllo_negativo_calendario", "conteggio_d55"])
OSCURA_2 = "2024-11-01T00:00:00+00:00"            # ``conferma.oscura_prezzi_dal`` dello scenario (le righe «nuove» del D5.5)
LIMITE_2 = "2024-11-01T00:00:00+00:00"           # i tagli dichiarati stanno dopo: il «periodo nuovo» dello scenario
HOST = "metà della finestra"                       # il taglio del controllo negativo: l'ultimo di ``punti_di_taglio``


def mercato_step1(seme: int, base: float, buco: tuple[int, int]) -> Ingressi:
    """Step 1 sintetico di un mercato: passeggiata casuale sulla griglia del tick, un buco corto riempito."""
    m = CAL1.griglia(D0_2, D1_2)[0]
    togli = np.zeros(m.size, bool)
    togli[buco[0]:buco[0] + buco[1]] = True
    m = m[~togli]
    rng = np.random.default_rng(seme)
    close = np.round(base + np.cumsum(rng.choice([-0.3, -0.2, -0.1, 0.0, 0.1, 0.2, 0.3], size=m.size)), 1)
    open_ = np.round(np.r_[base, close[:-1]], 1)
    high = np.round(np.maximum(open_, close) + rng.choice([0.0, 0.1, 0.2], size=m.size), 1)
    low = np.round(np.minimum(open_, close) - rng.choice([0.0, 0.1, 0.2], size=m.size), 1)
    barre = Barre(ts=m, open=open_, high=high, low=low, close=close, volume=rng.integers(1, 50, size=m.size).astype(np.int64),
                  inst=np.full(m.size, 7, np.int64))
    ricerca = Continuo(simbolo="X.v.0", inizio=np.array([np.datetime64("2024-01-01", "D")]),
                       fine=np.array([np.datetime64("2025-01-01", "D")]), inst=np.array([7], np.int64), sha256_dbn=("0" * 64,))
    par = dataclasses.replace(PAR1, salto_k_atr=1e9, vuoto_estremo_min=10_000)
    return Ingressi(cfg=None, par=par, cal=CAL1, d0=D0_2, d1=D1_2, barre=barre, quote=None, ricerca=ricerca, negoziato=None,
                    codici={7: "XZ4"}, spec_ricerca=Specifiche(voce="X", tick=0.1, banda=(1.0, 1e9)), spec_negoziato=None,
                    eccezioni=Eccezioni(frozenset(), frozenset(), {}), anticipi=None, fonti=[], taglio=0, seconda=None)


def cfg_step2(verifica: dict) -> Config:
    """La config vera dello step 2 (comune.json), blocchi di un mese, più la sezione ``verifica`` data, e un asset X che
    incrocia Y con un calendario macro e il COT."""
    comune = copy.deepcopy(carica_json(CARTELLA_CONFIG / "comune.json").dati)
    comune["input"]["blocchi"] = {"mesi": 1, "riscaldamento_giorni": 45, "nota": "prova"}
    comune.pop("verifica", None)
    comune["conferma"] = {"oscura_prezzi_dal": OSCURA_2}
    if verifica is not ASSENTE:
        comune["verifica"] = verifica
    attivo = Nodo({"asset": "X", "input": {"incrociati": ["Y"], "eventi": ["macro"],
                                          "cot": {"file": "-", "categoria": "-", "colonna_disponibile": "-"}}}, "X.json")
    return Config(asset="X", comune=Nodo(comune, "comune.json"), attivo=attivo,
                  calendario=Nodo({"fuso": "America/Chicago"}, "cal"), eccezioni=Nodo({}, "ecc"), file_letti={})


ANNUNCIO = ns("2024-11-05T05:00:00+00:00")        # l'annuncio che anticipa l'evento del 13/11 all'8/11


def calendario_causale() -> tuple[esterni.TempiCausali, np.ndarray]:
    """Un calendario macro sintetico con un annuncio (nota D5): il 05/11 alle 05:00 UTC l'evento del 13/11 (13:30) è
    anticipato all'08/11 (19:00). Righe: 10/10 12:30; 24/10 18:00 non programmata; 08/11 19:00 con ``noto_dal`` = annuncio;
    13/11 13:30 con ``valido_fino`` = annuncio; 14/11 13:30. L'anticipo è il caso in cui ignorare ``noto_dal`` si vede:
    la data nuova è più vicina di quella vecchia."""
    righe = [("2024-10-10 12:30", True, None, None), ("2024-10-24 18:00", False, None, None),
             ("2024-11-08 19:00", True, ANNUNCIO, None), ("2024-11-13 13:30", True, None, ANNUNCIO),
             ("2024-11-14 13:30", True, None, None)]
    t = np.array([ns(f"{x}:00+00:00".replace(" ", "T")) for x, *_ in righe], np.int64)
    noto = np.array([esterni.SENZA_NOTO if n is None else n for *_, n, _f in righe], np.int64)
    fino = np.array([esterni.SENZA_FINE if f is None else f for *_, f in righe], np.int64)
    return esterni.TempiCausali(t, noto, fino), np.array([r[1] for r in righe])


def eventi_e_cot() -> tuple[dict, esterni.Cot]:
    """Il calendario macro causale di ``calendario_causale`` e sei rapporti COT, dentro la finestra sintetica."""
    eventi = {"macro": calendario_causale()}
    disp = np.array([pd.Timestamp(x, tz="UTC").value for x in ("2024-10-04 20:31", "2024-10-11 20:31", "2024-10-18 20:31",
                                                               "2024-10-25 20:31", "2024-11-01 20:31", "2024-11-08 20:31")])
    netto = np.linspace(0.1, 0.2, disp.size)
    cot = esterni.Cot(disponibile=disp, netto=netto, variazione=np.r_[np.nan, np.diff(netto)],
                      file=esterni.FileLetto("-", "-", disp.size, 0, "-"))
    return eventi, cot


class ScenarioStep2:
    """Due mercati sintetici con i loro file dello step 1 e una corsa dello step 2 (``input.parquet`` e manifesto)."""

    def __init__(self, cartella: Path):
        cartella.mkdir(parents=True, exist_ok=True)
        self.base = {"X": mercato_step1(1, 2000.0, (3000, 12)), "Y": mercato_step1(2, 50.0, (9000, 19))}
        self.percorsi = {}
        for m, i1 in self.base.items():
            self.percorsi[m] = cartella / f"{m}_minuto.parquet"
            self.percorsi[m].write_bytes(a_parquet(S1.calcola_da(i1).minuto))
        self.uscite = cartella / "uscite"
        self.uscite.mkdir()
        w = S2.scrivi_a_flusso(S2.calcola_da(self.ingressi(cfg_step2(sezione([], LIMITE_LONTANO)))),
                               self.uscite / "input.parquet")
        scrivi_json({"esito": "passa", "codice": {"commit": "a" * 40}, "uscite": {"input.parquet": {"sha256": w.sha256}}},
                    self.uscite / "manifest.json")

    def copia(self, dest: Path) -> Path:
        """Una copia pulita della corsa (``input.parquet`` e manifesto, senza i file delle verifiche già fatte)."""
        dest.mkdir()
        for nome in ("input.parquet", "manifest.json"):
            shutil.copy2(self.uscite / nome, dest / nome)
        return dest

    def ingressi(self, cfg: Config) -> S2.Ingressi2:
        """Gli ingressi dello step 2, come li dà ``S2.prepara``: con l'istante di oscuramento della config."""
        eventi, cot = eventi_e_cot()
        return S2.Ingressi2(cfg=cfg, d0=D0_2, d1=D1_2, taglio=2**62, percorsi=self.percorsi, eventi=eventi, cot=cot,
                            fonti=[], oscura_dal_ns=ns(OSCURA_2))

    def d55_atteso(self) -> int:
        """Il valore atteso del conteggio di D5.5 dello scenario, dalle definizioni e senza il codice della pipeline: le
        righe con chiusura dall'istante (01/11) in cui la data nuova (08/11 19:00, annunciata il 05/11 alle 05:00) è il
        prossimo evento per la versione a date effettive ma non per quella causale, cioè le chiusure in (01/11 19:00,
        05/11 05:00): più vicine all'08/11 di sette giorni e prima dell'annuncio."""
        chiusure = pq.read_table(self.percorsi["X"], columns=["ts"]).column("ts").cast(pa.int64()).to_numpy() + NS_MIN
        return int(((chiusure >= ns(OSCURA_2)) & (chiusure > ns("2024-11-01T19:00:00+00:00"))
                    & (chiusure < ANNUNCIO)).sum())

    def esegui(self, mp: pytest.MonkeyPatch, tagli=ASSENTE, prima_di=LIMITE_LONTANO, mod=V2,
               cartella: Path | None = None, calendario=True, d55=VERO, **sostituti) -> dict:
        """``mod.verifica`` sullo scenario (sulla corsa in ``cartella``, o su quella dello scenario); ``calendario`` è
        ``verifica.controllo_negativo_calendario``, ``d55`` è ``verifica.conteggio_d55_atteso`` (``VERO``: il valore
        atteso dello scenario, ``d55_atteso``); ``sostituti`` rimpiazza nomi del modulo (spie)."""
        ing = self.ingressi(cfg_step2(sezione(tagli, prima_di, calendario, self.d55_atteso() if d55 is VERO else d55)))
        mp.setattr(S2, "prepara", lambda asset, d0, d1, dati, ufficiale: ing)
        mp.setattr(S2, "finestra_step1", lambda mercato, d0, d1: (d0, d1))
        mp.setattr(S1, "prepara", lambda mercato, d0, d1: dataclasses.replace(self.base[mercato], d0=d0, d1=d1))
        mp.setattr(mod, "versione_codice", lambda: CODICE)
        for nome, valore in sostituti.items():
            mp.setattr(mod, nome, valore)
        return mod.verifica("X", D0_2, D1_2, DATI_2, cartella or self.uscite)


@pytest.fixture(scope="module")
def sc2(tmp_path_factory) -> ScenarioStep2:
    return ScenarioStep2(tmp_path_factory.mktemp("verifiche_step2"))


# Tagli di oggi e controllo negativo sullo scenario dello step 2, come li dava il codice PRIMA delle modifiche:
GOLDEN_V2: list[tuple] = [
    ("all'uscita del COT (+ 1 minuto di latenza)", "2024-10-11 20:31:00+00:00", 12391, [], True, 0, 0,
     ["2024-10-01", "2024-10-31"]),
    ("un minuto dopo l'evento macro", "2024-10-10 12:31:00+00:00", 10531, [], True, 0, 0, ["2024-10-01", "2024-10-31"]),
    ("un'ora dopo la riapertura col nuovo orario", "2024-11-04 00:00:00+00:00", 1440, [], True, 0, 0,
     ["2024-11-01", "2024-11-15"]),
    ("chiusura del venerdì", "2024-10-11 21:00:00+00:00", 12420, [], True, 0, 0, ["2024-10-01", "2024-10-31"]),
    ("cinque minuti dopo la riapertura della domenica", "2024-10-13 22:05:00+00:00", 12425, [], True, 0, 0,
     ["2024-10-01", "2024-10-31"]),
    ("metà della finestra", "2024-10-23 22:01:00+00:00", 23461, [], True, 0, 0, ["2024-10-01", "2024-10-31"]),
]
GOLDEN_NEGATIVO: dict = {
    "punto": "metà della finestra", "colonna_che_guarda_avanti_scoperta": True,
    "colonne_diverse": ["controllo_negativo_close_futuro (prima riga diversa 2024-10-23 22:00:00+00:00)"],
    "stessa_colonna_col_ritardo_passa": True}
DICHIARATI_2 = [voce("2024-11-09T12:00:00+00:00", "dentro il fine settimana"),
                voce("2024-11-05T04:59:00+00:00", "annuncio dell'anticipo (05/11 05:00): ultima riga prima"),
                voce("2024-11-05T05:01:00+00:00", "annuncio dell'anticipo: prima riga dopo"),
                voce("2024-11-08T19:01:00+00:00", "nuova data dell'evento (08/11 19:00): prima riga dopo"),
                voce("2024-11-08T20:32:00+00:00", "COT uscito alle 20:31: prima riga dopo")]


@pytest.fixture(scope="module")
def vuoto2(sc2) -> dict:
    """La verifica dello step 2 con l'elenco dei tagli dichiarati vuoto e il limite del controllo negativo al
    01/11/2024 (la si fa una volta sola: dura qualche secondo)."""
    with pytest.MonkeyPatch.context() as mp:
        return sc2.esegui(mp, [], prima_di=LIMITE_2)


def test_verifica2_con_l_elenco_vuoto_e_quella_di_prima(vuoto2):
    esito = vuoto2
    assert sorted(esito) == CHIAVI_ESITO_V2                       # le sole voci nuove: il calendario e il conteggio di D5.5
    assert esito["passa"] is True and esito["rilancio"]["uguale_al_manifesto"] is True
    assert sintesi(esito["spostamento"], CHIAVI_V2) == GOLDEN_V2
    assert esito["controllo_negativo"] == GOLDEN_NEGATIVO


def test_verifica2_i_dichiarati_vanno_in_coda_e_il_controllo_negativo_resta_sul_taglio_di_prima(sc2, monkeypatch, vuoto2):
    prima = vuoto2
    n = len(prima["spostamento"])
    chiamate = []
    vero = V2._controllo_negativo

    def spia(ing, descr, fino, b, d1_t, tr, limite):
        chiamate.append((descr, fino, limite))
        return vero(ing, descr, fino, b, d1_t, tr, limite)
    dopo = sc2.esegui(monkeypatch, DICHIARATI_2, prima_di=LIMITE_2, _controllo_negativo=spia)
    assert dopo["spostamento"][:n] == prima["spostamento"]                    # quelli di oggi: invariati, nell'ordine
    aggiunti = dopo["spostamento"][n:]
    assert [t["punto"] for t in aggiunti] == [PREFISSO + d["descrizione"] for d in DICHIARATI_2]
    assert [t["T_utc"] for t in aggiunti] == [str(pd.Timestamp(d["istante"])) for d in DICHIARATI_2]
    assert all(t["identiche_al_bit"] and t["righe_prima_di_T_assenti"] == 0 for t in aggiunti)
    assert {tuple(t["blocco"]) for t in aggiunti} == {("2024-11-01", "2024-11-15")}      # il blocco di novembre
    # il controllo negativo: una volta sola, sul taglio di prima (prima del limite), con lo stesso esito di prima
    assert chiamate == [(HOST, ns(prima["spostamento"][n - 1]["T_utc"]), ns(LIMITE_2))]
    assert prima["spostamento"][n - 1]["punto"] == HOST and chiamate[0][1] < chiamate[0][2]
    assert dopo["controllo_negativo"] == prima["controllo_negativo"] and dopo["passa"] is True
    assert dopo["controllo_negativo"]["colonna_che_guarda_avanti_scoperta"] is True
    assert all(ns(t["T_utc"]) >= ns(LIMITE_2) for t in aggiunti)


def test_verifica2_un_taglio_dichiarato_ha_i_denti(sc2, monkeypatch):
    """Una fuga dal futuro nel solo troncamento dichiarato (l'incrociato conosce una riga in più) lo fa fallire."""
    fuga_a = ns("2024-11-05T05:01:00+00:00")
    vero = S1.calcola_da

    def calcola_con_fuga(ing, fino_ns=None, raccogli=False):
        ris = vero(ing, fino_ns, raccogli)
        if fino_ns == fuga_a and ing.barre.close[0] < 100:                  # solo il mercato incrociato Y (prezzi ~50)
            close = ris.minuto.column("close").to_numpy().copy()
            close[-1] += 0.1
            ris = dataclasses.replace(ris, minuto=ris.minuto.set_column(
                ris.minuto.schema.get_field_index("close"), "close", pa.array(close)))
        return ris
    monkeypatch.setattr(S1, "calcola_da", calcola_con_fuga)
    esito = sc2.esegui(monkeypatch, DICHIARATI_2[1:3], prima_di=LIMITE_2)
    fallito = [t for t in esito["spostamento"] if not t["identiche_al_bit"]]
    assert [t["punto"] for t in fallito] == [PREFISSO + "annuncio dell'anticipo: prima riga dopo"]
    assert esito["passa"] is False


@pytest.mark.parametrize("prima_di, tagli, errore, messaggio", [
    ("2024-10-23T22:01:00+00:00", [], ConfigError, "non cade prima di verifica.controllo_negativo_prima_di"),   # T = limite
    ("2024-10-20T00:00:00+00:00", DICHIARATI_2, ConfigError, "non cade prima di verifica.controllo_negativo_prima_di"),
    (LIMITE_LONTANO, [voce("2024-12-01T00:00:00+00:00", "dopo l'ultima riga")], ConfigError, "fuori dai dati della finestra"),
    (LIMITE_LONTANO, [voce("2024-09-01T00:00:00+00:00", "prima della prima")], ConfigError, "fuori dai dati della finestra"),
    (LIMITE_LONTANO, ASSENTE, ConfigError, "chiave «tagli_aggiuntivi» assente"),
    (ASSENTE, [], ConfigError, "chiave «controllo_negativo_prima_di» assente"),
    ("2024-11-01", [], ConfigError, "non è un istante ISO con fuso"),
    (LIMITE_LONTANO, [voce("2024-11-07T19:00:30+00:00", "secondi")], ConfigError, "minuto intero"),
])
def test_verifica2_una_config_sbagliata_ferma_la_verifica_prima_del_rilancio(sc2, monkeypatch, tmp_path, prima_di, tagli,
                                                                            errore, messaggio):
    corsa = sc2.copia(tmp_path / "corsa")
    monkeypatch.setattr(S2, "scrivi_a_flusso", lambda *a, **k: pytest.fail("il rilancio è partito"))
    monkeypatch.setattr(S1, "calcola_da", lambda *a, **k: pytest.fail("un ricalcolo dello step 1 è partito"))
    with pytest.raises(errore, match=messaggio):
        sc2.esegui(monkeypatch, tagli, prima_di=prima_di, cartella=corsa)
    assert not (corsa / "verifica.json").exists()


def test_verifica2_le_righe_lette_per_il_controllo_negativo_non_arrivano_al_limite(sc2, monkeypatch, tmp_path):
    """Il taglio è prima del limite (T < limite), ma la sessione che lo contiene arriva oltre: il blocco su cui si pianta
    close[t+1] contiene righe dal limite in poi, e il controllo si ferma prima di piantare la colonna."""
    piantate = []
    vero, tutti = V2._blocco, V2.punti_di_taglio

    def spia(*a, **k):
        piantate.append(len(a))
        return vero(*a, **k)
    corsa = sc2.copia(tmp_path / "corsa")
    with pytest.raises(T.TaglioViolato, match="controllo negativo.*oltre il taglio"):
        # per far presto, solo l'ultimo dei tagli di oggi (quello del controllo negativo)
        sc2.esegui(monkeypatch, [], prima_di="2024-10-23T22:02:00+00:00", cartella=corsa, _blocco=spia,
                   punti_di_taglio=lambda ing: tutti(ing)[-1:])
    assert len(piantate) == 1                          # il blocco del taglio, nessuno col close[t+1] piantato
    assert not (corsa / "verifica.json").exists()


def test_verifica2_il_limite_del_controllo_negativo_non_entra_nell_uscita(sc2, tmp_path):
    """Riallineamento del 31/10/2026 (``verifica.controllo_negativo_prima_di`` da 2025-09-27 a 2025-09-28): il limite è solo una
    guardia (il taglio che ospita il controllo e le righe lette devono cadere prima); con i due valori ``verifica.json`` ha gli
    lo stesso contenuto (il ricalcolo da zero lo verifica sulle corse vere)."""
    uscite = []
    for i, limite in enumerate(("2025-09-27T00:00:00+00:00", "2025-09-28T00:00:00+00:00")):
        corsa = sc2.copia(tmp_path / f"c{i}")
        with pytest.MonkeyPatch.context() as mp:
            sc2.esegui(mp, [], prima_di=limite, cartella=corsa)
        testo = (corsa / "verifica.json").read_text(encoding="utf-8")
        assert "controllo_negativo_prima_di" not in testo
        uscite.append(json.loads(testo))
    for u in uscite:
        u.pop("cartella")                       # l'unica voce che differisce è il percorso della copia della corsa
    assert uscite[0] == uscite[1]


# ------------------------------------------------------------------------------------------------ calendario noto in T
TAPPO = 10080.0


def stessi_byte(a: np.ndarray, b: np.ndarray) -> bool:
    """Due coppie di distanze uguali al bit (i NaN uguali fra loro)."""
    return all(np.array_equal(x.view(np.int64), y.view(np.int64)) for x, y in zip(a, b))


def chiusure_di_barra() -> np.ndarray:
    """Chiusure di barra ogni 11 minuti su tutta la finestra del calendario sintetico."""
    return np.arange(ns("2024-10-01T00:00:00+00:00"), ns("2024-11-16T00:00:00+00:00"), 11 * NS_MIN, dtype=np.int64)


def test_il_calendario_noto_in_t_non_ha_gli_annunci_futuri_e_nasconde_il_ritiro_futuro():
    t, p = calendario_causale()
    originali = t.tolist()
    # un minuto prima dell'annuncio: la data nuova (08/11) non esiste; la vecchia (13/11) è valida e il suo ritiro non è
    # noto: resta una non-uscita ritirata all'istante finto T + 1, che nessuna chiusura fino a T raggiunge
    T0 = ANNUNCIO - NS_MIN
    t0, p0 = V2.calendario_noto_in(t, p, T0)
    assert isinstance(t0, esterni.TempiCausali) and t0.tolist() == [originali[0], originali[1], originali[3], originali[4]]
    assert p0.tolist() == [True, False, True, True] and t0.noto_dal.tolist() == [esterni.SENZA_NOTO] * 4
    assert t0.valido_fino.tolist() == [esterni.SENZA_FINE, esterni.SENZA_FINE, T0 + 1, esterni.SENZA_FINE]
    # all'annuncio: la data nuova c'è (noto_dal = T) e il ritiro della vecchia è quello vero; il 14/11 è programmato, quindi
    # noto in anticipo, e il non programmato del 24/10 è già avvenuto
    t1, p1 = V2.calendario_noto_in(t, p, ANNUNCIO)
    assert t1.tolist() == originali and p1.tolist() == p.tolist()
    assert t1.noto_dal.tolist()[2] == ANNUNCIO and t1.valido_fino.tolist()[3] == ANNUNCIO
    # un evento non programmato futuro non esiste ancora (come prima), e nemmeno la data nuova, annunciata dopo
    t3, p3 = V2.calendario_noto_in(t, p, ns("2024-10-20T00:00:00+00:00"))
    assert t3.tolist() == [originali[0], originali[3], originali[4]] and p3.all()


def test_il_calendario_noto_in_t_da_le_stesse_distanze_del_calendario_intero_fino_a_t():
    """Per ogni istante T attorno a ogni riga, annuncio e ritiro, le distanze calcolate col calendario noto in T sono, per
    le chiusure fino a T, uguali al bit a quelle del calendario intero."""
    t, p = calendario_causale()
    x = chiusure_di_barra()
    pieno = esterni.distanze_eventi(x, t, p, TAPPO)
    nodi = sorted({v + d * NS_MIN for v in t.tolist() + [ANNUNCIO] for d in (-1, 0, 1)})
    assert len(nodi) == 18
    for T in nodi:
        k = x <= T
        parz = esterni.distanze_eventi(x[k], *V2.calendario_noto_in(t, p, T), TAPPO)
        assert stessi_byte(parz, (pieno[0][k], pieno[1][k])), pd.Timestamp(T, tz="UTC")


def test_senza_il_filtro_per_noto_dal_una_fuga_dal_calendario_passerebbe_inosservata(monkeypatch):
    """Una distanza che conosce le righe prima del loro annuncio: la regola di prima (programmati o già avvenuti) lascia nel
    calendario troncato anche la riga annunciata dopo T, quindi il troncamento è uguale al pieno e la fuga non si vede; il
    calendario noto in T la toglie e il confronto fallisce."""
    t, p = calendario_causale()
    vero = esterni.distanze_causali
    monkeypatch.setattr(esterni, "distanze_causali", lambda x, tempi, prog, noto, fino, tappo: vero(
        x, tempi, prog, np.full(noto.shape, esterni.SENZA_NOTO, np.int64), fino, tappo))        # ignora gli annunci
    x = chiusure_di_barra()
    pieno = esterni.distanze_eventi(x, t, p, TAPPO)
    T = ANNUNCIO - NS_MIN
    k = x <= T
    regola_di_prima = esterni.distanze_eventi(x[k], t[p | (t <= T)], p[p | (t <= T)], TAPPO)
    assert stessi_byte(regola_di_prima, (pieno[0][k], pieno[1][k]))                      # la fuga passa inosservata
    nuova = esterni.distanze_eventi(x[k], *V2.calendario_noto_in(t, p, T), TAPPO)
    assert not stessi_byte(nuova, (pieno[0][k], pieno[1][k]))                            # il calendario noto in T la vede


def test_con_un_calendario_senza_i_campi_il_calendario_noto_in_t_e_la_regola_di_prima():
    t = np.array([ns("2024-10-10T12:30:00+00:00"), ns("2024-10-24T18:00:00+00:00"), ns("2024-11-08T19:00:00+00:00")])
    p = np.array([True, False, True])
    for T in (t[0] - NS_MIN, t[0], t[1] - NS_MIN, t[1], t[2], t[2] + NS_MIN):
        atteso_t, atteso_p = t[p | (t <= T)], p[p | (t <= T)]
        dato_t, dato_p = V2.calendario_noto_in(t, p, int(T))
        assert type(dato_t) is np.ndarray and dato_t.tolist() == atteso_t.tolist() and dato_p.tolist() == atteso_p.tolist()


# ================================================================================================ verifica3 (step 3)
D0_3, D1_3 = dt.date(2024, 9, 2), dt.date(2024, 12, 31)
RIGHE_SESSIONE = 240
ROLL_1, ROLL_2 = dt.date(2024, 9, 20), dt.date(2024, 12, 13)      # i due cambi del contratto di ricerca (e negoziato)
MESE_3 = "2024-11"
FINE_FINESTRA = "2099-01-01T00:00:00+00:00"            # oltre ogni riga: il filtro dei controlli non toglie niente
OSCURA_3 = "2024-09-12T00:00:00+00:00"                 # ``conferma.oscura_prezzi_dal`` dello scenario (le quote usabili finiscono il 19/9)
TAGLIO_IN_SESSIONE = "2024-12-03T15:00:00+00:00"       # a metà della sessione del 3/12: i controlli vedono solo il prima
DATI_3, INPUT_3 = "1111111", "2222222"
# parametri dei controlli ridotti: le stesse formule, meno ricampionamenti e meno iterazioni (tempo del test)
VELOCI = {"controlli.righe_c1": 600, "controlli.righe_c2_per_classe": 8, "controlli.bootstrap": 40,
          "controlli.hgb.max_iter": 12}
CHIAVI_V3 = CHIAVI_V2
CHIAVI_ESITO_V3_DI_PRIMA = ["albero_pulito_alla_verifica", "asset", "cartella", "commit_della_verifica",
                            "commit_delle_uscite", "controlli_fino_a", "controlli_ricalcolati_uguali", "finestra", "passa",
                            "rilancio", "spostamento", "step"]


def minuto_step3(seme: int = 11) -> pa.Table:
    """Un «minuto dello step 1» minimo ma con le colonne che lo step 3 legge: sessioni di 240 minuti contigui, passeggiata
    casuale sulla griglia di 0,25, roll del contratto di ricerca a metà settembre e a metà dicembre, minuti riempiti
    isolati, quote di un tick con la consegna del contratto di ricerca."""
    rng = np.random.default_rng(seme)
    giorni = [g.date() for g in pd.bdate_range(D0_3, D1_3)]
    ts = np.concatenate([(pd.Timestamp(g, tz="UTC") + pd.Timedelta(hours=14, minutes=30)).value
                         + np.arange(RIGHE_SESSIONE, dtype=np.int64) * NS_MIN for g in giorni])
    sess = np.repeat(np.array(giorni, dtype="datetime64[D]"), RIGHE_SESSIONE)
    n = ts.size
    close = np.round((5500.0 + np.cumsum(rng.choice([-0.5, -0.25, 0.0, 0.25, 0.5], size=n))) * 4) / 4
    open_ = np.round(np.r_[5500.0, close[:-1]] * 4) / 4
    high = np.maximum(open_, close) + rng.choice([0.0, 0.25], size=n)
    low = np.minimum(open_, close) - rng.choice([0.0, 0.25], size=n)
    primo = np.zeros(n, bool)
    primo[::RIGHE_SESSIONE] = True
    codici = np.where(ts >= ns(f"{ROLL_2}T00:00:00+00:00"), "ESH5",
                      np.where(ts >= ns(f"{ROLL_1}T00:00:00+00:00"), "ESZ4", "ESU4"))
    roll = np.r_[False, codici[1:] != codici[:-1]]
    riempito = np.zeros(n, bool)
    riempito[7::500] = True
    riempito[primo] = False
    ok = np.ones(n, bool)
    return pa.table({
        "ts": pa.array(ts, pa.int64()).cast(pa.timestamp("ns", tz="UTC")),
        "open": open_, "high": high, "low": low, "close": close, "volume": rng.integers(1, 90, n).astype(np.float64),
        "riempito": riempito, "roll": roll, "dopo_pausa": primo, "agg_roll": np.zeros(n), "agg_pausa": np.zeros(n),
        "sessione": pa.array(sess, pa.date32()),
        "min_sessione": pa.array(np.tile(np.arange(RIGHE_SESSIONE), len(giorni)), pa.int16()),
        "contratto": pa.array(codici, pa.string()).dictionary_encode(),
        "q_bid": close - 0.25, "q_ask": close, "q_instrument_id": np.full(n, 9, np.int64),
        "q_ok_ordine": ok, "q_ok_griglia": ok, "q_ok_banda": ok, "q_ok_spread": ok, "q_ok_eta": ok,
        "q_contratto": pa.array([""] * n, pa.string()).dictionary_encode(), "q_eta_s": np.zeros(n),
    })


@dataclasses.dataclass
class Step1Finto:
    """Quanto di ``S1.prepara`` serve a ``verifica3``: il calendario e la fine della finestra (per ``replace``)."""

    cal: Calendario
    d1: dt.date


class ScenarioStep3:
    """Un mercato sintetico con la config di ES (il contratto negoziato segue quello di ricerca): ``minuto.parquet`` dello
    step 1, ``input.parquet`` dello step 2 e, per ogni istante del filtro dei controlli, una corsa dello step 3
    (``prep.parquet``, ``controlli.json``, manifesto)."""

    def __init__(self, cartella: Path, cfg_es: Config):
        cartella.mkdir(parents=True, exist_ok=True)
        self.cartella, self.cfg_es, self.corse = cartella, cfg_es, {}
        self.minuto = minuto_step3()
        p_minuto = cartella / "minuto.parquet"
        pq.write_table(self.minuto, p_minuto, row_group_size=20_000)
        cfg = self.cfg(FINE_FINESTRA)
        self.ing0 = S3.Ingressi3(cfg=cfg, d0=D0_3, d1=D1_3, taglio=T.taglio_ns(cfg.comune["taglio_utc"]),
                                 cal=Calendario.da_config(cfg.calendario, cfg.attivo["calendario"]["gruppo"]),
                                 tariffa=K.tariffa(cfg, cfg.attivo["negoziato"]["voce_costi"]), p_minuto=p_minuto,
                                 p_input=cartella / "input.parquet", p_catalogo=cartella / "catalogo.json", fonti=[])
        self.p_prep = cartella / "prep.parquet"
        self.sha_prep = S3.scrivi_a_flusso(S3.calcola_da(self.ing0).blocchi, self.p_prep).sha256
        prep = pq.read_table(self.p_prep, columns=["ts", "sessione", "min_sessione", "atr_pct"])
        rng = np.random.default_rng(5)
        colonne = {"ts": prep.column("ts"), "sessione": prep.column("sessione"), "atr_pct": prep.column("atr_pct")}
        for k in range(5):
            colonne[f"f{k}"] = rng.normal(0, 1, prep.num_rows).astype(np.float32)
        colonne["o_mod_et"] = (prep.column("min_sessione").to_numpy() % 1440).astype(np.float32)
        colonne["o_dow_et"] = rng.integers(0, 5, prep.num_rows).astype(np.float32)
        pq.write_table(pa.table(colonne), self.ing0.p_input, row_group_size=20_000)
        (cartella / "catalogo.json").write_text(json.dumps(
            {"colonne": ["atr_pct", "f0", "f1", "f2", "f3", "f4", "o_mod_et", "o_dow_et"],
             "gruppi": {"CLOCK": ["o_mod_et", "o_dow_et"]}}), encoding="utf-8")

    def cfg(self, fino: str, verifica=ASSENTE) -> Config:
        """La config vera di ES con ``prep.controlli_fino_a`` = ``fino``, i controlli ridotti e la sezione ``verifica``."""
        dc, da = copy.deepcopy(self.cfg_es.comune.dati), copy.deepcopy(self.cfg_es.attivo.dati)
        dc["prep"]["controlli_fino_a"] = fino
        for percorso, valore in VELOCI.items():
            *testa, ultima = percorso.split(".")
            nodo = dc["prep"]
            for k in testa:
                nodo = nodo[k]
            nodo[ultima] = valore
        dc.pop("verifica", None)
        dc["conferma"] = {"oscura_prezzi_dal": OSCURA_3}
        if verifica is not ASSENTE:
            dc["verifica"] = verifica
        return dataclasses.replace(self.cfg_es, comune=Nodo(dc, self.cfg_es.comune.percorso),
                                   attivo=Nodo(da, self.cfg_es.attivo.percorso))

    def corsa(self, fino: str) -> Path:
        """La cartella delle uscite di una corsa con il filtro dei controlli a ``fino`` (la si rifà una volta sola)."""
        if fino not in self.corse:
            out = self.cartella / f"uscite_{len(self.corse)}"
            out.mkdir()
            shutil.copy2(self.p_prep, out / "prep.parquet")
            cfg = self.cfg(fino)
            controlli, righe = S3.controlli_dal_file(cfg, out / "prep.parquet", self.ing0.p_input, self.ing0.p_catalogo,
                                                     D0_3, MESE_3, self.ing0.p_input.parent / "verifica.json")
            scrivi_json(controlli, out / "controlli.json")
            scrivi_json({"esito": "passa", "codice": {"commit": "a" * 40}, "mese_dei_controlli": MESE_3,
                         "uscite": {"prep.parquet": {"sha256": self.sha_prep}},
                         "controlli_fino_a": {"istante": fino, "ns_utc": S3.controlli_fino_a_ns(cfg),
                                              "righe_nei_controlli": righe}}, out / "manifest.json")
            self.corse[fino] = out
        return self.corse[fino]

    def copia(self, fino: str, dest: Path) -> Path:
        """Una copia pulita della corsa col filtro a ``fino`` (senza i file delle verifiche già fatte)."""
        dest.mkdir()
        for nome in ("prep.parquet", "controlli.json", "manifest.json"):
            shutil.copy2(self.corsa(fino) / nome, dest / nome)
        return dest

    def esegui(self, mp: pytest.MonkeyPatch, tagli=ASSENTE, fino: str = FINE_FINESTRA, cartella: Path | None = None,
               mod=V3, fuga_a: int | None = None, tariffa: K.Tariffa | None = None, **sostituti) -> dict:
        """``mod.verifica`` sullo scenario. ``fuga_a``: nel troncamento dello step 1 a quell'istante l'ultima riga conosce
        un prezzo che non c'era. ``tariffa``: la tariffa degli ingressi, se diversa da quella vera. ``sostituti``
        rimpiazza nomi del modulo (spie)."""
        ing = dataclasses.replace(self.ing0, cfg=self.cfg(fino, sezione(tagli)))
        if tariffa is not None:
            ing = dataclasses.replace(ing, tariffa=tariffa)
        ts = self.minuto.column("ts").cast(pa.int64()).to_numpy()

        def calcola_da_troncato(i1, fino_ns=None, raccogli=False):
            tab = self.minuto.filter(pa.array(ts + NS_MIN <= fino_ns))
            if fino_ns == fuga_a:
                close = tab.column("close").to_numpy().copy()
                close[-1] += 0.25
                tab = tab.set_column(tab.schema.get_field_index("close"), "close", pa.array(close))
            return types.SimpleNamespace(minuto=tab)
        mp.setattr(S3, "prepara", lambda asset, d0, d1, dati, input_, ufficiale: ing)
        mp.setattr(S1, "prepara", lambda asset, d0, d1: Step1Finto(cal=ing.cal, d1=d1))
        mp.setattr(S1, "calcola_da", calcola_da_troncato)
        mp.setattr(mod, "versione_codice", lambda: CODICE)
        for nome, valore in sostituti.items():
            mp.setattr(mod, nome, valore)
        return mod.verifica("ES", D0_3, D1_3, DATI_3, INPUT_3, cartella or self.corsa(fino))


@pytest.fixture(scope="module")
def sc3(tmp_path_factory) -> ScenarioStep3:
    return ScenarioStep3(tmp_path_factory.mktemp("verifiche_step3"), carica("ES"))


GOLDEN_V3: list[tuple] = [
    ("subito prima dell'uscita da MESU4", "2024-09-20 14:30:00+00:00", 3360, [], True, 0, 0, ["2024-09-02", "2024-09-20"]),
    ("subito dopo l'uscita da MESU4", "2024-09-20 14:32:00+00:00", 3362, [], True, 0, 0, ["2024-09-02", "2024-09-20"]),
    ("subito prima dell'uscita da MESZ4", "2024-12-13 14:30:00+00:00", 17760, [], True, 0, 0, ["2024-09-02", "2024-12-13"]),
    ("subito dopo l'uscita da MESZ4", "2024-12-13 14:32:00+00:00", 17762, [], True, 0, 0, ["2024-09-02", "2024-12-13"]),
    ("subito dopo il roll del contratto di ricerca", "2024-09-20 14:31:00+00:00", 3361, [], True, 0, 0,
     ["2024-09-02", "2024-09-20"]),
    ("un'ora dopo la riapertura col nuovo orario", "2024-11-04 15:30:00+00:00", 10860, [], True, 0, 0,
     ["2024-09-02", "2024-11-04"]),
    ("metà della finestra", "2024-10-31 16:31:00+00:00", 10441, [], True, 0, 0, ["2024-09-02", "2024-10-31"]),
]
DICHIARATI_3 = [voce("2024-12-20T14:30:00+00:00", "nel periodo nuovo sintetico: ultima riga prima"),
                voce("2024-11-04T15:31:00+00:00", "cambio d'ora: prima riga dopo"),
                voce("2024-11-04T15:30:00+00:00", "cambio d'ora: ultima riga prima"),
                voce("2024-12-21T12:00:00+00:00", "dentro il fine settimana")]


@pytest.fixture(scope="module")
def vuoto3(sc3) -> dict:
    """La verifica dello step 3 con l'elenco dei tagli dichiarati vuoto (la si fa una volta sola)."""
    with pytest.MonkeyPatch.context() as mp:
        return sc3.esegui(mp, [])


def test_verifica3_con_l_elenco_vuoto_e_quella_di_prima_piu_le_righe_dei_controlli(sc3, vuoto3):
    esito = vuoto3
    assert sorted(set(esito) - {"righe_nei_controlli"}) == CHIAVI_ESITO_V3_DI_PRIMA       # l'unica voce nuova
    assert esito["passa"] is True and esito["rilancio"]["uguale_al_manifesto"] is True
    assert esito["controlli_ricalcolati_uguali"] is True
    assert sintesi(esito["spostamento"], CHIAVI_V3) == GOLDEN_V3
    # i tagli di oggi sono quelli di ``punti_di_taglio``, nell'ordine in cui li dà
    prep = pq.read_table(sc3.p_prep, columns=["ts", "contratto_quote", "roll", "riempito"])
    contratti = S3.calcola_da(sc3.ing0).costi.contratti
    attesi = V3.punti_di_taglio(sc3.ing0, prep, contratti)
    assert [(t["punto"], t["T_utc"]) for t in esito["spostamento"]] == [(p, str(pd.Timestamp(f, tz="UTC")))
                                                                         for p, f in attesi]


def test_verifica3_i_dichiarati_vanno_in_coda_nell_ordine_della_config(sc3, monkeypatch, vuoto3):
    prima = vuoto3
    dopo = sc3.esegui(monkeypatch, DICHIARATI_3)
    n = len(prima["spostamento"])
    assert dopo["spostamento"][:n] == prima["spostamento"]
    aggiunti = dopo["spostamento"][n:]
    assert [t["punto"] for t in aggiunti] == [PREFISSO + d["descrizione"] for d in DICHIARATI_3]
    assert [t["T_utc"] for t in aggiunti] == [str(pd.Timestamp(d["istante"])) for d in DICHIARATI_3]
    assert all(t["identiche_al_bit"] and t["righe_prima_di_T_assenti"] == 0 for t in aggiunti)
    assert aggiunti[1]["righe_confrontate"] == aggiunti[2]["righe_confrontate"] + 1      # «prima riga dopo» = una riga in più
    assert dopo["passa"] is True and dopo["righe_nei_controlli"] == prima["righe_nei_controlli"]


def test_verifica3_un_taglio_dichiarato_ha_i_denti(sc3, monkeypatch):
    esito = sc3.esegui(monkeypatch, DICHIARATI_3, fuga_a=ns("2024-11-04T15:31:00+00:00"))
    fallito = [t for t in esito["spostamento"] if not t["identiche_al_bit"]]
    assert [t["punto"] for t in fallito] == [PREFISSO + "cambio d'ora: prima riga dopo"]
    assert fallito[0]["colonne_diverse"] and esito["passa"] is False
    assert esito["righe_nei_controlli"]["uguali"] is True and esito["controlli_ricalcolati_uguali"] is True


@pytest.mark.parametrize("tagli, messaggio", [
    (ASSENTE, "chiave «tagli_aggiuntivi» assente|chiave «verifica» assente"),
    ({"x": 1}, "serve un elenco"),
    ([voce("2024-11-04T15:30:10+00:00", "secondi")], "minuto intero"),
    ([voce("2025-02-01T00:00:00+00:00", "dopo l'ultima riga")], "fuori dai dati della finestra"),
    ([voce("2024-08-01T00:00:00+00:00", "prima della prima")], "fuori dai dati della finestra"),
])
def test_verifica3_una_config_sbagliata_ferma_la_verifica_prima_del_rilancio(sc3, monkeypatch, tmp_path, tagli, messaggio):
    corsa = sc3.copia(FINE_FINESTRA, tmp_path / "corsa")
    monkeypatch.setattr(S3, "calcola_da", lambda *a, **k: pytest.fail("il rilancio è partito"))
    monkeypatch.setattr(V3, "rifai_controlli_e_righe", lambda *a, **k: pytest.fail("i controlli sono ripartiti"))
    with pytest.raises(ConfigError, match=messaggio):
        sc3.esegui(monkeypatch, tagli, cartella=corsa)
    assert not (corsa / "verifica.json").exists()


# ------------------------------------------------------------------------------------------------ righe dei controlli
def righe_prima_di(p_prep: Path, fino: str) -> int:
    """Righe di prep.parquet con istante < ``fino``, contate a parte (solo per controllare il numero del manifesto)."""
    ts = pq.read_table(p_prep, columns=["ts"]).column("ts").cast(pa.int64()).to_numpy()
    return int((ts < ns(fino)).sum())


def test_verifica3_le_righe_dei_controlli_sono_confrontate_con_il_manifesto(sc3, monkeypatch):
    for fino in (FINE_FINESTRA, TAGLIO_IN_SESSIONE):
        esito = sc3.esegui(monkeypatch, [], fino=fino)
        attese = righe_prima_di(sc3.p_prep, fino)
        assert esito["righe_nei_controlli"] == {"manifesto": attese, "ricalcolate": attese, "uguali": True}
        assert esito["passa"] is True
    assert righe_prima_di(sc3.p_prep, TAGLIO_IN_SESSIONE) < righe_prima_di(sc3.p_prep, FINE_FINESTRA)   # il filtro toglie


def test_verifica3_un_numero_di_righe_diverso_dal_manifesto_fa_fallire_la_verifica(sc3, monkeypatch, tmp_path):
    copia = sc3.copia(TAGLIO_IN_SESSIONE, tmp_path / "corsa")
    man = json.loads((copia / "manifest.json").read_text(encoding="utf-8"))
    attese = man["controlli_fino_a"]["righe_nei_controlli"]
    for sbagliato in (attese + 1, attese - 1):
        man["controlli_fino_a"]["righe_nei_controlli"] = sbagliato
        scrivi_json(man, copia / "manifest.json")
        esito = sc3.esegui(monkeypatch, [], fino=TAGLIO_IN_SESSIONE, cartella=copia)
        assert esito["righe_nei_controlli"] == {"manifesto": sbagliato, "ricalcolate": attese, "uguali": False}
        assert esito["controlli_ricalcolati_uguali"] is True and esito["passa"] is False
        assert all(t["identiche_al_bit"] for t in esito["spostamento"])


@pytest.mark.parametrize("voce_manifesto", [None, {}, {"istante": "x", "ns_utc": 1}, {"righe_nei_controlli": None},
                                            {"righe_nei_controlli": True}, {"righe_nei_controlli": -1},
                                            {"righe_nei_controlli": 12.0}, {"righe_nei_controlli": "100"}])
def test_la_voce_righe_nei_controlli_del_manifesto_e_obbligatoria(voce_manifesto):
    with pytest.raises(ConfigError, match="righe_nei_controlli"):
        V3.righe_registrate({"controlli_fino_a": voce_manifesto})
    with pytest.raises(ConfigError, match="righe_nei_controlli"):
        V3.righe_registrate({})
    assert V3.righe_registrate({"controlli_fino_a": {"righe_nei_controlli": 0}}) == 0
    assert V3.righe_registrate({"controlli_fino_a": {"righe_nei_controlli": 17}}) == 17


def test_verifica3_senza_la_voce_del_manifesto_non_parte(sc3, monkeypatch, tmp_path):
    copia = sc3.copia(FINE_FINESTRA, tmp_path / "corsa")
    man = json.loads((copia / "manifest.json").read_text(encoding="utf-8"))
    del man["controlli_fino_a"]["righe_nei_controlli"]
    scrivi_json(man, copia / "manifest.json")
    monkeypatch.setattr(S3, "calcola_da", lambda *a, **k: pytest.fail("il rilancio è partito"))
    with pytest.raises(ConfigError, match="non registra controlli_fino_a.righe_nei_controlli"):
        sc3.esegui(monkeypatch, [], cartella=copia)
    assert not (copia / "verifica.json").exists()


def test_rifai_controlli_resta_un_booleano_e_le_righe_vengono_dallo_stesso_calcolo(sc3):
    for fino in (FINE_FINESTRA, TAGLIO_IN_SESSIONE):
        out = sc3.corsa(fino)
        ing = dataclasses.replace(sc3.ing0, cfg=sc3.cfg(fino))
        man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        assert V3.rifai_controlli(ing, out / "prep.parquet", man, out) is True
        uguali, righe = V3.rifai_controlli_e_righe(ing, out / "prep.parquet", man, out)
        assert uguali is True and righe == man["controlli_fino_a"]["righe_nei_controlli"] == righe_prima_di(sc3.p_prep, fino)


# ================================================================================================ verifica3: oscuramento
def test_verifica3_passa_l_istante_di_oscuramento_a_ogni_rilancio_dello_step_3(sc3, monkeypatch):
    """Il rilancio intero e ogni rilancio troncato (di oggi e dichiarato) costruiscono il dettaglio del controllo sulla
    tariffa con ``conferma.oscura_prezzi_dal``, e lo stesso istante arriva a ``calcola_da`` e a ``calcola``."""
    visti, chiamate = [], []
    dettaglio, calcola, calcola_da = S3._dettaglio_tariffa, S3.calcola, S3.calcola_da

    def spia_dettaglio(bps, ts_u, dentro, oscura_dal_ns):
        visti.append(oscura_dal_ns)
        return dettaglio(bps, ts_u, dentro, oscura_dal_ns)
    monkeypatch.setattr(S3, "_dettaglio_tariffa", spia_dettaglio)
    monkeypatch.setattr(S3, "calcola", lambda *a, **k: (chiamate.append(("calcola", a[7:] or k)), calcola(*a, **k))[1])
    monkeypatch.setattr(S3, "calcola_da", lambda *a, **k: (chiamate.append(("calcola_da", a[1:] or k)),
                                                          calcola_da(*a, **k))[1])
    esito = sc3.esegui(monkeypatch, DICHIARATI_3[:1])
    attese = len(esito["spostamento"]) + 1                     # un rilancio intero e uno per taglio
    assert esito["passa"] is True and len(visti) == attese and set(visti) == {ns(OSCURA_3)}
    # ``calcola_da`` chiama ``calcola``: il rilancio intero è una chiamata di ognuna, i troncati una di ``calcola`` ciascuno
    assert [c[0] for c in chiamate].count("calcola_da") == 1 and [c[0] for c in chiamate].count("calcola") == attese
    assert all(c[1] == (ns(OSCURA_3),) for c in chiamate), chiamate


def test_verifica3_un_controllo_fallito_non_stampa_le_tariffe_delle_righe_oscurate(sc3, monkeypatch, tmp_path):
    """Con la tariffa attesa troppo stretta il controllo fallisce: il messaggio dice il numero di righe dall'istante in poi
    e non il loro minimo e massimo (con l'istante di prima, ``None``, le avrebbe stampate)."""
    ing = dataclasses.replace(sc3.ing0, cfg=sc3.cfg(FINE_FINESTRA, sezione([])))
    stretta = dataclasses.replace(ing.tariffa, intervallo_atteso_bps_lato=(0.0, 1e-9))
    costi = S3.calcola_da(ing).costi
    bps = costi.costo[np.isfinite(costi.costo)] * 1e4
    ts = costi.ts[np.isfinite(costi.costo)]
    prima, dopo = bps[ts < ns(OSCURA_3)], bps[ts >= ns(OSCURA_3)]
    assert dopo.size and prima.size                                       # premessa: righe con tariffa da una parte e dall'altra
    assert float(dopo.max()) != float(prima.max()) or float(dopo.min()) != float(prima.min())
    corsa = sc3.copia(FINE_FINESTRA, tmp_path / "corsa")
    with pytest.raises(S3.ControlloFallito3) as errore:
        sc3.esegui(monkeypatch, [], tariffa=stretta, cartella=corsa)
    testo = str(errore.value)
    assert "minimo e massimo non stampati" in testo and str(pd.Timestamp(OSCURA_3)) in testo
    for estremo in (float(dopo.max()), float(dopo.min())):
        if estremo not in (float(prima.max()), float(prima.min())):
            assert str(estremo) not in testo
    assert not (corsa / "verifica.json").exists()


def test_verifica3_senza_l_istante_di_oscuramento_non_parte(sc3, monkeypatch, tmp_path):
    corsa = sc3.copia(FINE_FINESTRA, tmp_path / "corsa")
    vera = sc3.cfg

    def senza_conferma(fino, verifica=ASSENTE):
        cfg = vera(fino, verifica)
        dati = copy.deepcopy(cfg.comune.dati)
        del dati["conferma"]
        return dataclasses.replace(cfg, comune=Nodo(dati, cfg.comune.percorso))
    monkeypatch.setattr(sc3, "cfg", senza_conferma)
    monkeypatch.setattr(S3, "calcola_da", lambda *a, **k: pytest.fail("il rilancio è partito"))
    with pytest.raises(ConfigError, match="conferma"):
        sc3.esegui(monkeypatch, [], cartella=corsa)
    assert not (corsa / "verifica.json").exists()


# ================================================================================================ costo_lato senza il prezzo
def cfg_costi() -> Config:
    """Config con la sola sezione ``fonti.costi`` di comune.json (senza i sigilli: serve solo al lettore dei costi)."""
    comune = carica_json(CARTELLA_CONFIG / "comune.json")
    return Config(asset="X", comune=comune, attivo=Nodo({}, "X.json"), calendario=Nodo({}, "cal"),
                  eccezioni=Nodo({}, "ecc"), file_letti={})


def test_costo_lato_fuori_banda_dice_strumento_e_istante_e_non_il_prezzo():
    import traceback
    ts = np.array([ns("2025-11-03T10:00:00+00:00"), ns("2025-11-03T10:01:00+00:00"), ns("2025-11-03T10:02:00+00:00")])
    prezzi = np.array([2700.0, 346.75, 2701.0])
    with pytest.raises(ConfigError) as errore:
        K.costo_lato(cfg_costi(), "MGC", prezzi, ts)
    testo = str(errore.value)
    assert "MGC" in testo and "2025-11-03 10:01:00+00:00" in testo and "fuori dalla banda" in testo
    tutto = "".join(traceback.format_exception(errore.value))                # anche la traccia: nessun errore concatenato
    assert "346" not in tutto and "2700" not in tutto and errore.value.__cause__ is None
    assert errore.value.__suppress_context__ is True


def test_costo_lato_senza_gli_istanti_lo_dice_e_non_stampa_il_prezzo():
    with pytest.raises(ConfigError) as errore:
        K.costo_lato(cfg_costi(), "MGC", np.array([346.75]))
    assert "istante non fornito dal chiamante" in str(errore.value) and "346" not in str(errore.value)


def test_costo_lato_con_gli_istanti_da_gli_stessi_numeri_di_prima():
    cfg = cfg_costi()
    prezzi = np.array([2700.0, np.nan, 2700.0, 2650.5])
    ts = ns("2025-11-03T10:00:00+00:00") + np.arange(4) * NS_MIN
    assert _stessi_byte_1d(K.costo_lato(cfg, "MGC", prezzi), K.costo_lato(cfg, "MGC", prezzi, ts))
    with pytest.raises(ConfigError, match="forma"):
        K.costo_lato(cfg, "MGC", prezzi, ts[:3])


def test_costo_lato_con_una_voce_assente_non_stampa_il_prezzo():
    with pytest.raises(ConfigError) as errore:
        K.costo_lato(cfg_costi(), "NONESISTE", np.array([2700.0]), np.array([ns("2025-11-03T10:00:00+00:00")]))
    assert "NONESISTE" in str(errore.value) and "2700" not in str(errore.value) and errore.value.__cause__ is None


def _stessi_byte_1d(a: np.ndarray, b: np.ndarray) -> bool:
    return a.shape == b.shape and bool(np.array_equal(a.view(np.int64), b.view(np.int64)))


# ================================================================================================ verifica2: calendario e D5.5
def ingressi_scenario2(sc2: ScenarioStep2, calendario=True) -> S2.Ingressi2:
    return sc2.ingressi(cfg_step2(sezione([], LIMITE_LONTANO, calendario)))


def test_la_chiave_del_controllo_negativo_del_calendario_e_booleana_e_obbligatoria():
    assert V2.controllo_negativo_calendario_acceso(cfg_solo_verifica(sezione([], LIMITE_LONTANO, True))) is True
    assert V2.controllo_negativo_calendario_acceso(cfg_solo_verifica(sezione([], LIMITE_LONTANO, False))) is False
    for verifica, messaggio in [(ASSENTE, "chiave «verifica» assente"),
                                (sezione([], LIMITE_LONTANO), "chiave «controllo_negativo_calendario» assente"),
                                (sezione([], LIMITE_LONTANO, None), "deve essere true o false"),
                                (sezione([], LIMITE_LONTANO, 1), "deve essere true o false"),
                                (sezione([], LIMITE_LONTANO, "true"), "deve essere true o false")]:
        with pytest.raises(ConfigError, match=messaggio):
            V2.controllo_negativo_calendario_acceso(cfg_solo_verifica(verifica))


def test_verifica2_porta_nel_file_il_controllo_negativo_del_calendario_e_il_conteggio_di_d55(sc2, vuoto2):
    cal, d55 = vuoto2["controllo_negativo_calendario"], vuoto2["conteggio_d55"]
    ing = ingressi_scenario2(sc2)
    ts = V2._ts_dell_asset(ing, D0_2, D1_2)
    chiusure = ts + NS_MIN
    # un solo evento programmato con noto_dal: la data nuova (08/11 19:00), annunciata il 05/11 alle 05:00
    assert cal["eseguito"] is True and cal["passa"] is True and cal["calendario"] == "macro" and cal["tappo_min"] == 10080.0
    assert (cal["eventi_con_noto_dal"], cal["eventi_provati"], cal["eventi_saltati"]) == (1, 1, 0)
    assert cal["tutte_le_versioni_vere_identiche_al_bit"] is True and cal["tutte_le_versioni_piantate_differiscono"] is True
    (e,) = cal["eventi"]
    # T = l'ultima chiusura di riga prima di noto_dal (la riga delle 04:58 chiude alle 04:59)
    assert e["T_utc"] == str(pd.Timestamp(ANNUNCIO - NS_MIN, tz="UTC")) == str(pd.Timestamp(chiusure[chiusure < ANNUNCIO].max(), tz="UTC"))
    assert e["righe_confrontate"] == int((chiusure <= ANNUNCIO - NS_MIN).sum())
    assert e["versione_vera_identica_al_bit"] is True and e["versione_piantata_differisce"] is True
    # il codice piantato differisce proprio dove la data nuova è più vicina di quella vecchia: chiusure in (01/11 19:00, 05/11 05:00)
    nel_buco = (chiusure > ns("2024-11-01T19:00:00+00:00")) & (chiusure < ANNUNCIO)
    assert e["righe_dove_la_piantata_differisce"] == int(nel_buco.sum()) > 0
    # D5.5: le righe con chiusura dall'01/11 in poi in cui le due versioni del calendario differiscono: le stesse
    assert d55 == {"calendario": "macro", "dal_utc": "2024-11-01 00:00:00+00:00",
                   "righe_dal_istante": int((chiusure >= ns(OSCURA_2)).sum()), "righe_che_differiscono": int(nel_buco.sum()),
                   "o_since_last_macro_differisce": 0, "o_to_next_macro_differisce": int(nel_buco.sum()),
                   "atteso": sc2.d55_atteso(), "uguale_all_atteso": True}
    assert sc2.d55_atteso() == int(nel_buco.sum())


def test_il_controllo_del_calendario_sceglie_l_ultima_chiusura_prima_di_noto_dal(sc2):
    """Con un buco di righe in fondo all'intervallo (il mercato chiuso) il taglio è l'ultima chiusura che c'è, non
    ``noto_dal`` meno un minuto."""
    ing = ingressi_scenario2(sc2)
    ts = V2._ts_dell_asset(ing, D0_2, D1_2)
    chiuso = (ts + NS_MIN >= ANNUNCIO - 90 * NS_MIN) & (ts + NS_MIN < ANNUNCIO + 30 * NS_MIN)
    cal = V2.controllo_negativo_calendario(ing, ts[~chiuso])
    assert cal["eventi"][0]["T_utc"] == str(pd.Timestamp(ANNUNCIO - 91 * NS_MIN, tz="UTC"))
    assert cal["passa"] is True


def test_il_controllo_del_calendario_salta_l_evento_senza_righe_e_si_ferma_se_non_ne_resta_nessuno(sc2):
    ing = ingressi_scenario2(sc2)
    ts = V2._ts_dell_asset(ing, D0_2, D1_2)
    tappo_ns = 10080 * NS_MIN
    ora = ns("2024-11-08T19:00:00+00:00")
    vuoto = (ts + NS_MIN >= ora - tappo_ns) & (ts + NS_MIN < ANNUNCIO)
    # nessuna riga con chiusura in [ora − tappo, noto_dal): l'unico evento si salta e non ne resta nessuno: prova cieca
    with pytest.raises(ConfigError, match="prova cieca"):
        V2.controllo_negativo_calendario(ing, ts[~vuoto])
    # con due eventi con noto_dal, uno senza righe nel suo intervallo: si salta, col motivo, e l'altro si prova
    t, p = calendario_causale()
    nuovo = ns("2024-12-20T13:30:00+00:00")                       # fuori dai dati: il suo intervallo non ha righe
    t2 = esterni.TempiCausali(np.r_[t.view(np.ndarray), nuovo], np.r_[t.noto_dal, ns("2024-12-18T00:00:00+00:00")],
                              np.r_[t.valido_fino, esterni.SENZA_FINE])
    ing2 = dataclasses.replace(ing, eventi={"macro": (t2, np.r_[p, True])})
    cal = V2.controllo_negativo_calendario(ing2, ts)
    assert (cal["eventi_con_noto_dal"], cal["eventi_provati"], cal["eventi_saltati"]) == (2, 1, 1) and cal["passa"] is True
    saltato = [e for e in cal["eventi"] if "saltato" in e]
    assert len(saltato) == 1 and saltato[0]["evento_utc"] == str(pd.Timestamp(nuovo, tz="UTC"))
    assert "nessuna riga con chiusura in" in saltato[0]["saltato"]


def test_il_controllo_del_calendario_e_un_errore_con_un_calendario_senza_noto_dal(sc2):
    ing = ingressi_scenario2(sc2)
    t, p = calendario_causale()
    for senza in ({"macro": (t.view(np.ndarray), p)}, {"macro": (esterni.TempiCausali(
            t.view(np.ndarray), np.full(t.size, esterni.SENZA_NOTO), t.valido_fino), p)}):
        with pytest.raises(ConfigError, match="cieco|prova cieca"):
            V2.controllo_negativo_calendario(dataclasses.replace(ing, eventi=senza), V2._ts_dell_asset(ing, D0_2, D1_2))
    with pytest.raises(ConfigError, match="non ha il calendario «macro»"):
        V2.controllo_negativo_calendario(dataclasses.replace(ing, eventi={}), V2._ts_dell_asset(ing, D0_2, D1_2))


def test_il_controllo_del_calendario_rifiuta_righe_non_ordinate(sc2):
    ing = ingressi_scenario2(sc2)
    ts = V2._ts_dell_asset(ing, D0_2, D1_2)
    with pytest.raises(ConfigError, match="ordinate e uniche"):
        V2.controllo_negativo_calendario(ing, ts[::-1].copy())


# ---- le mutazioni: guasti piantati che il controllo deve scoprire
def regola_di_prima(tempi, prog, fino):
    """``calendario_noto_in`` come era prima di G4: programmati o già avvenuti, senza guardare ``noto_dal``."""
    tieni = prog | (tempi <= fino)
    return tempi[tieni], prog[tieni]


def test_se_il_calendario_noto_in_t_non_toglie_gli_annunci_futuri_la_prova_e_cieca(sc2, monkeypatch):
    """Il difetto C della terza revisione: con la regola di prima il calendario intero e il troncato hanno lo stesso
    ``noto_dal``, quindi anche il codice piantato li legge allo stesso modo e non differisce: la prova è cieca."""
    ing = ingressi_scenario2(sc2)
    ts = V2._ts_dell_asset(ing, D0_2, D1_2)
    monkeypatch.setattr(V2, "calendario_noto_in", regola_di_prima)
    with pytest.raises(ConfigError, match="prova cieca"):         # in nessun T le versioni differiscono: si ferma
        V2.controllo_negativo_calendario(ing, ts)


def test_se_il_codice_piantato_rispetta_noto_dal_la_prova_e_cieca(sc2, monkeypatch):
    ing = ingressi_scenario2(sc2)
    ts = V2._ts_dell_asset(ing, D0_2, D1_2)
    monkeypatch.setattr(V2, "o_to_next_ignorando_noto_dal",
                        lambda x, tempi, prog, tappo: esterni.distanze_eventi(x, tempi, prog, tappo)[0])
    with pytest.raises(ConfigError, match="prova cieca"):
        V2.controllo_negativo_calendario(ing, ts)


def test_se_il_codice_vero_ignora_noto_dal_la_versione_vera_non_coincide(sc2, monkeypatch):
    """Il guasto vero: la distanza della pipeline che ignora ``noto_dal`` (il codice di prima di D5) dà, con il calendario
    intero, una riga vista in anticipo che quello troncato non ha."""
    ing = ingressi_scenario2(sc2)
    ts = V2._ts_dell_asset(ing, D0_2, D1_2)
    vero = esterni.distanze_causali
    monkeypatch.setattr(esterni, "distanze_causali", lambda x, tempi, prog, noto, fino, tappo: vero(
        x, tempi, prog, np.full(noto.shape, esterni.SENZA_NOTO, np.int64), fino, tappo))
    cal = V2.controllo_negativo_calendario(ing, ts)
    assert cal["tutte_le_versioni_vere_identiche_al_bit"] is False and cal["passa"] is False
    assert cal["eventi"][0]["versione_vera_identica_al_bit"] is False


def test_verifica2_con_una_prova_cieca_non_parte_e_con_un_calendario_senza_noto_dal_nemmeno(sc2, monkeypatch, tmp_path):
    corsa = sc2.copia(tmp_path / "corsa")
    tutti = V2.punti_di_taglio
    with monkeypatch.context() as mp:
        mp.setattr(S2, "scrivi_a_flusso", lambda *a, **k: pytest.fail("il rilancio è partito"))
        with pytest.raises(ConfigError, match="prova cieca"):
            sc2.esegui(mp, [], prima_di=LIMITE_2, cartella=corsa, calendario_noto_in=regola_di_prima,
                       punti_di_taglio=lambda ing: tutti(ing)[-1:])
    assert not (corsa / "verifica.json").exists()

    plain = sc2.copia(tmp_path / "plain")
    t, p = calendario_causale()
    monkeypatch.setitem(globals(), "eventi_e_cot", lambda: ({"macro": (t.view(np.ndarray), p)}, eventi_e_cot_vero()[1]))
    monkeypatch.setattr(S2, "scrivi_a_flusso", lambda *a, **k: pytest.fail("il rilancio è partito"))
    with pytest.raises(ConfigError, match="cieco"):
        sc2.esegui(monkeypatch, [], prima_di=LIMITE_2, cartella=plain)
    assert not (plain / "verifica.json").exists()


def eventi_e_cot_vero() -> tuple[dict, esterni.Cot]:
    return _EVENTI_E_COT_VERO()


_EVENTI_E_COT_VERO = eventi_e_cot


def test_verifica2_con_il_controllo_del_calendario_spento_lo_dice_e_non_lo_conta(sc2, monkeypatch, tmp_path):
    corsa = sc2.copia(tmp_path / "corsa")
    tutti = V2.punti_di_taglio
    chiamate = []
    esito = sc2.esegui(monkeypatch, [], prima_di=LIMITE_2, cartella=corsa, calendario=False,
                       controllo_negativo_calendario=lambda *a: chiamate.append(a),
                       punti_di_taglio=lambda ing: tutti(ing)[-1:])
    assert chiamate == [] and esito["passa"] is True
    assert esito["controllo_negativo_calendario"] == {"eseguito": False, "passa": True,
                                                      "motivo": "spento in config (verifica.controllo_negativo_calendario = false)"}
    assert esito["conteggio_d55"]["righe_che_differiscono"] > 0                         # il conteggio c'è comunque


def test_verifica2_senza_la_chiave_del_calendario_o_dell_oscuramento_non_parte(sc2, monkeypatch, tmp_path):
    for calendario, messaggio in ((ASSENTE, "chiave «controllo_negativo_calendario» assente"), (None, "true o false")):
        corsa = sc2.copia(tmp_path / f"corsa_{calendario!r}")
        monkeypatch.setattr(S2, "scrivi_a_flusso", lambda *a, **k: pytest.fail("il rilancio è partito"))
        with pytest.raises(ConfigError, match=messaggio):
            sc2.esegui(monkeypatch, [], prima_di=LIMITE_2, cartella=corsa, calendario=calendario)
        assert not (corsa / "verifica.json").exists()
    corsa = sc2.copia(tmp_path / "corsa_senza_conferma")
    vera = cfg_step2

    def senza_conferma(verifica):
        cfg = vera(verifica)
        dati = copy.deepcopy(cfg.comune.dati)
        del dati["conferma"]
        return dataclasses.replace(cfg, comune=Nodo(dati, cfg.comune.percorso))
    monkeypatch.setitem(globals(), "cfg_step2", senza_conferma)
    with pytest.raises(ConfigError, match="conferma"):
        sc2.esegui(monkeypatch, [], prima_di=LIMITE_2, cartella=corsa)
    assert not (corsa / "verifica.json").exists()


# ------------------------------------------------------------------------------------------------ verifica2: oscuramento
def test_verifica2_passa_l_istante_di_oscuramento_a_ogni_ricalcolo_dello_step_2(sc2, monkeypatch, tmp_path):
    """Revisione R3 (MEDIA): il rilancio, i troncati dei tagli e i due calcoli del controllo negativo chiamano
    ``S2.calcola`` con ``conferma.oscura_prezzi_dal``: un controllo fallito non stamperebbe altrimenti i massimi di
    ``plus_di``/``minus_di``/``adx`` delle righe dall'istante."""
    vero, tutti = S2.calcola, V2.punti_di_taglio
    visti = []

    def spia(*a, **k):
        visti.append(a[7] if len(a) > 7 else k.get("oscura_dal_ns"))
        return vero(*a, **k)
    monkeypatch.setattr(S2, "calcola", spia)
    esito = sc2.esegui(monkeypatch, DICHIARATI_2[1:2], prima_di=LIMITE_2, cartella=sc2.copia(tmp_path / "corsa"),
                       punti_di_taglio=lambda ing: tutti(ing)[-1:])
    assert esito["passa"] is True
    # rilancio (due blocchi), taglio di ottobre, i due calcoli del controllo negativo (×2), taglio dichiarato di novembre
    assert len(visti) >= 7 and visti == [ns(OSCURA_2)] * len(visti)


def test_verifica2_un_controllo_fallito_in_un_taglio_non_stampa_i_massimi_delle_righe_oscurate(sc2, monkeypatch, tmp_path):
    """Un ADX fuori da 0-100 sulle sole righe dall'istante, solo nei ricalcoli dei tagli (il rilancio passa): il
    controllo ferma la verifica e il messaggio dice il numero delle righe dall'istante, non il loro massimo."""
    vero_fe, vero_blocco, tutti = S2.fe.calcola, V2._blocco, V2.punti_di_taglio
    stato = {"guasto": False}
    marcato = 177.25

    def fe_guasto(s, par, chiave):
        valori = vero_fe(s, par, chiave)
        if stato["guasto"]:
            adx = valori["adx"].copy()
            adx[(s.ts >= ns(OSCURA_2)) & np.isfinite(adx)] = marcato
            valori["adx"] = adx
        return valori

    def blocco_col_guasto(*a, **k):
        stato["guasto"] = True
        try:
            return vero_blocco(*a, **k)
        finally:
            stato["guasto"] = False
    monkeypatch.setattr(S2.fe, "calcola", fe_guasto)
    corsa = sc2.copia(tmp_path / "corsa")
    with pytest.raises(S2.ControlloFallito2, match="adx fra 0 e 100") as errore:
        sc2.esegui(monkeypatch, DICHIARATI_2[1:2], prima_di=LIMITE_2, cartella=corsa, _blocco=blocco_col_guasto,
                   punti_di_taglio=lambda ing: tutti(ing)[-1:])
    testo = str(errore.value)
    assert str(marcato) not in testo and "177" not in testo
    assert "massimo non stampato" in testo and str(pd.Timestamp(OSCURA_2)) in testo
    assert not (corsa / "verifica.json").exists()


def test_verifica2_si_ferma_se_gli_ingressi_non_hanno_l_istante_della_config(sc2, monkeypatch, tmp_path):
    corsa = sc2.copia(tmp_path / "corsa")
    vero = sc2.ingressi
    monkeypatch.setattr(sc2, "ingressi", lambda cfg: dataclasses.replace(vero(cfg), oscura_dal_ns=None))
    monkeypatch.setattr(S2, "scrivi_a_flusso", lambda *a, **k: pytest.fail("il rilancio è partito"))
    with pytest.raises(ConfigError, match="istante di oscuramento"):
        sc2.esegui(monkeypatch, [], prima_di=LIMITE_2, cartella=corsa)
    with pytest.raises(ConfigError, match="senza l'istante di oscuramento"):
        V2._blocco(cfg_step2(sezione([], LIMITE_2, True, 0)), S2.fonte_da_file(sc2.percorsi),
                   _blocco_di_ottobre(), dt.date(2024, 10, 5), *eventi_e_cot(), 2**62, oscura_dal_ns=None)
    assert not (corsa / "verifica.json").exists()


def _blocco_di_ottobre() -> S2.Blocco:
    return V2._blocco_di(cfg_step2(sezione([], LIMITE_2, True, 0)), D0_2, D1_2, dt.date(2024, 10, 5))


# ------------------------------------------------------------------------------------------------ verifica2: atteso di D5.5
def test_la_chiave_del_conteggio_atteso_di_d55_e_obbligatoria_e_vuole_un_intero_o_null():
    assert V2.conteggio_d55_atteso(cfg_solo_verifica(sezione(d55=12))) == 12
    assert V2.conteggio_d55_atteso(cfg_solo_verifica(sezione(d55=0))) == 0
    assert V2.conteggio_d55_atteso(cfg_solo_verifica(sezione(d55=None))) is None
    for d55, messaggio in [(ASSENTE, "chiave «conteggio_d55_atteso» assente"), (True, "intero ≥ 0"), (False, "intero ≥ 0"),
                           (3.0, "intero ≥ 0"), ("12", "intero ≥ 0"), (-1, "intero ≥ 0"), ([12], "intero ≥ 0")]:
        with pytest.raises(ConfigError, match=messaggio):
            V2.conteggio_d55_atteso(cfg_solo_verifica(sezione(d55=d55)))


def test_confronta_d55_null_solo_senza_righe_di_conferma():
    base = {"calendario": "macro", "dal_utc": "2024-11-01 00:00:00+00:00", "righe_dal_istante": 0,
            "righe_che_differiscono": 0}
    assert V2.confronta_d55(base, None)["uguale_all_atteso"] is True
    with pytest.raises(ConfigError, match="null ma la finestra ha 5 righe"):
        V2.confronta_d55({**base, "righe_dal_istante": 5}, None)
    con = {**base, "righe_dal_istante": 5, "righe_che_differiscono": 3}
    assert V2.confronta_d55(con, 3) == {**con, "atteso": 3, "uguale_all_atteso": True}
    assert V2.confronta_d55(con, 2)["uguale_all_atteso"] is False and V2.confronta_d55(con, 4)["uguale_all_atteso"] is False


def test_verifica2_con_un_conteggio_di_d55_diverso_dall_atteso_non_passa(sc2, monkeypatch, tmp_path):
    """NOTA3 F4.3: «il conteggio prodotto dalla pipeline deve coincidere. Differenza = STOP». Il resto della verifica
    passa: solo l'atteso sbagliato di una riga la fa non passare."""
    tutti = V2.punti_di_taglio
    atteso = sc2.d55_atteso()
    for valore, passa in ((atteso, True), (atteso + 1, False), (atteso - 1, False)):
        esito = sc2.esegui(monkeypatch, [], prima_di=LIMITE_2, cartella=sc2.copia(tmp_path / f"corsa_{valore}"),
                           d55=valore, punti_di_taglio=lambda ing: tutti(ing)[-1:])
        assert esito["conteggio_d55"]["atteso"] == valore
        assert esito["conteggio_d55"]["uguale_all_atteso"] is passa and esito["passa"] is passa
        assert esito["rilancio"]["uguale_al_manifesto"] is True and esito["controllo_negativo_calendario"]["passa"] is True


def test_verifica2_senza_l_atteso_di_d55_o_con_null_su_righe_di_conferma_non_parte(sc2, monkeypatch, tmp_path):
    monkeypatch.setattr(S2, "scrivi_a_flusso", lambda *a, **k: pytest.fail("il rilancio è partito"))
    for d55, messaggio in ((ASSENTE, "chiave «conteggio_d55_atteso» assente"), (None, "null ma la finestra ha"),
                           ("7", "intero ≥ 0")):
        corsa = sc2.copia(tmp_path / f"corsa_{d55!r}"[:60].replace("<", "").replace(">", "").replace(" ", "_"))
        with pytest.raises(ConfigError, match=messaggio):
            sc2.esegui(monkeypatch, [], prima_di=LIMITE_2, cartella=corsa, d55=d55)
        assert not (corsa / "verifica.json").exists()
