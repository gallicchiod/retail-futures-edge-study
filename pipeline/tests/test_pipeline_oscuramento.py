"""Oscuramento dei prezzi (step 1 e 3), quote assenti e minuto di sessione sotto un regime continuo, su dati SINTETICI.

Nota di chiarimento del 18/10/2026, B2-B3 e B5 (d); NOTA2 D3 punto 2 e D6 punto 4. Nessun dato vero (nemmeno una barra del
periodo nuovo) e nessun file fuori da tmp_path: barre, quote, DBN e calendari sono inventati. Le config vere (sigillate)
si leggono soltanto; la chiave nuova ``comune.json → conferma.oscura_prezzi_dal`` si aggiunge in memoria, perché la config
reale la avrà solo quando la preparazione la scrive. Tre gruppi:

* oscuramento: dall'istante in poi manifesto e messaggi dello step 1 e 3 non stampano prezzi né rendimenti; prima
  dell'istante ogni voce e ogni uscita è identica a prima;
* quote assenti: un segmento ``assente`` di ``negoziato.quote`` (``fonti.py``) e la sua regola in ``calcola``;
* minuto di sessione: il controllo 0-1439 sotto un regime continuo del calendario (sessioni di più giorni).
"""
from __future__ import annotations

import copy
import dataclasses
import datetime as dt
import json
import re
import types
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from pipeline.s01_dati import s1_4_prezzi_costi as S3
from pipeline.comune import config as C
from pipeline.comune import costi as K
from pipeline.comune import fonti as F
from pipeline.comune import taglio as T
from pipeline.comune.calendario import NS_MIN, Calendario
from pipeline.comune.config import Config, ConfigError, Nodo, carica
from pipeline.comune.costi import Specifiche
from pipeline.comune.fonti import Barre, Continuo, Quote
from pipeline.s01_dati import s1_2_continui as S1
from pipeline.s01_dati.s1_2_continui import (ControlloFallito, Eccezioni, Parametri, _esempi, _ts_iso, a_parquet, calcola,
                                 oscura_prezzi_dal_ns)

CT = ZoneInfo("America/Chicago")
PAR = Parametri(buco_max_min=30, quote_eta_max_min=5, spread_max_tick=50, salto_k_atr=20, salto_barre_atr=60,
                vuoto_estremo_min=60, tolleranza_griglia=1e-6)
SPEC = Specifiche(voce="X", tick=0.1, banda=(500.0, 8000.0))
CODICI = {7: "XZ4", 8: "XG5", 9: "XH5"}
G1, G2, G3 = dt.date(2024, 11, 12), dt.date(2024, 11, 13), dt.date(2024, 11, 14)
ASSENTE = object()          # la chiave non c'è


def ns(testo: str) -> int:
    """Istante ISO con fuso → ns UTC."""
    return int(pd.Timestamp(testo).value)


def utc_ns(locale: str) -> int:
    """«AAAA-MM-GG HH:MM» ora di Chicago → ns UTC."""
    return int(pd.Timestamp(locale).tz_localize(CT).tz_convert("UTC").value)


def con_istante(par: Parametri, quando: int | None) -> Parametri:
    """I parametri dello step 1 con l'istante di oscuramento."""
    return dataclasses.replace(par, oscura_dal_ns=quando)


# ------------------------------------------------------------------------------------------------ strumenti dello step 1
def cal(speciali=None, copertura=((dt.date(2017, 1, 1), dt.date(2025, 12, 31)),)) -> Calendario:
    """Calendario sintetico tipo CME."""
    return Calendario(fuso=CT, apertura=dt.time(17, 0), chiusura=dt.time(16, 0), giorni=frozenset(range(5)),
                      speciali=speciali or {}, pause=(), copertura=tuple(copertura))


def barre_da_minuti(minuti_ns: np.ndarray, inst: np.ndarray, passi: np.ndarray | None = None, base: float = 2000.0,
                    livelli: dict[int, float] | None = None) -> Barre:
    """Barre sintetiche sulla griglia del tick 0,1; ``livelli``: contratto → punti sommati a tutte le sue barre."""
    m = np.asarray(minuti_ns, dtype=np.int64)
    if passi is None:
        passi = np.tile([1, -1, 2, -2, 0], m.size // 5 + 1)[:m.size] * 0.1
    close = np.round(base + np.cumsum(passi), 1)
    open_ = np.round(np.r_[base, close[:-1]], 1)
    for k, punti in (livelli or {}).items():
        sel = inst == k
        close, open_ = np.where(sel, close + punti, close), np.where(sel, open_ + punti, open_)
    high = np.round(np.maximum(open_, close) + 0.1, 1)
    low = np.round(np.minimum(open_, close) - 0.1, 1)
    return Barre(ts=m, open=open_, high=high, low=low, close=close, volume=np.full(m.size, 3, np.int64),
                 inst=np.asarray(inst, np.int64))


def continuo_fisso(*intervalli) -> Continuo:
    """Continuo sintetico: intervalli (inizio, fine, inst) per data UTC."""
    ini = np.array([np.datetime64(a, "D") for a, _b, _i in intervalli])
    fin = np.array([np.datetime64(b, "D") for _a, b, _i in intervalli])
    return Continuo(simbolo="X.v.0", inizio=ini, fine=fin, inst=np.array([i for *_r, i in intervalli], np.int64),
                    sha256_dbn=("0" * 64,))


def quote_ogni_minuto(da_ns: int, a_ns: int, inst: int = 9, mid: float = 2000.0, **resto) -> Quote:
    """Una quota per minuto, spread di un tick."""
    ts = np.arange(da_ns, a_ns + NS_MIN, NS_MIN, dtype=np.int64)
    return Quote(ts=ts, bid=np.full(ts.size, mid - 0.1), ask=np.full(ts.size, mid), inst=np.full(ts.size, inst, np.int64),
                 **resto)


def esegui(s: "Scenario", par: Parametri = PAR, **modifiche):
    """``calcola`` sullo scenario; ``modifiche`` sostituisce barre, eccezioni, quote o altro (nomi dell'argomento)."""
    a = {"b": s.b, "q": s.q, "c": s.c, "d0": s.d0, "d1": s.d1, "k": s.k, "neg": s.neg, "ecc": s.ecc, "raccogli": False,
         "fino": None, **modifiche}
    return calcola(a["b"], a["q"], a["c"], a["d0"], a["d1"], a["k"], a["neg"], CODICI, SPEC, SPEC, a["ecc"], par,
                   {"15": 94}, a["fino"], a["raccogli"])


@dataclasses.dataclass
class Scenario:
    """Tre sessioni sintetiche (12, 13 e 14/11/2024) con due salti, due roll e due barre sul bordo della chiusura: la
    metà di ognuno prima dell'istante di oscuramento e la metà dopo. Il livello dei prezzi sale a ogni roll e a ogni
    salto: i prezzi delle righe nascoste non si confondono con quelli delle righe visibili."""

    c: Calendario
    b: Barre
    q: Quote
    k: Continuo
    neg: Continuo
    ecc: Eccezioni
    d0: dt.date
    d1: dt.date
    oscura: int
    salto_visibile: int
    salto_nascosto: int
    bordo_visibile: int
    bordo_nascosto: int


def costruisci_scenario() -> Scenario:
    """Lo scenario: istante di oscuramento il 13/11 alle 12:00 UTC (a metà della seconda sessione)."""
    c = cal()
    griglie = [c.griglia(g, g)[0] for g in (G1, G2, G3)]
    bordo_v, bordo_n = utc_ns(f"{G1} 16:00"), utc_ns(f"{G3} 16:00")
    salto_v, salto_n = utc_ns(f"{G1} 03:00"), utc_ns(f"{G3} 03:00")
    m = np.sort(np.r_[np.concatenate(griglie), bordo_v, bordo_n])
    giorni = m.astype("datetime64[ns]").astype("datetime64[D]")
    inst = 7 + (giorni >= np.datetime64("2024-11-13")).astype(int) + (giorni >= np.datetime64("2024-11-14")).astype(int)
    passi = np.tile([1, -1, 2, -2, 0], m.size // 5 + 1)[:m.size] * 0.1
    passi[np.searchsorted(m, salto_v)] = 300.0
    passi[np.searchsorted(m, salto_n)] = 300.0
    b = barre_da_minuti(m, inst, passi, livelli={8: 25.0, 9: 345.0})
    k = continuo_fisso(("2024-01-01", "2024-11-13", 7), ("2024-11-13", "2024-11-14", 8), ("2024-11-14", "2025-01-01", 9))
    ecc = Eccezioni(frozenset({salto_v, salto_n}), frozenset(),
                    {bordo_v: "al_minuto_di_chiusura", bordo_n: "al_minuto_di_chiusura"})
    return Scenario(c=c, b=b, q=quote_ogni_minuto(int(m[0]) - 10 * NS_MIN, int(m[-1]) + NS_MIN), k=k,
                    neg=continuo_fisso(("2024-01-01", "2025-01-01", 9)), ecc=ecc, d0=G1, d1=G3,
                    oscura=ns("2024-11-13T12:00:00+00:00"), salto_visibile=salto_v, salto_nascosto=salto_n,
                    bordo_visibile=bordo_v, bordo_nascosto=bordo_n)


@pytest.fixture(scope="module")
def sc() -> Scenario:
    return costruisci_scenario()


def senza_oscuramento(misure: dict) -> dict:
    """Le misure senza la voce nuova ``oscuramento``."""
    return {k: v for k, v in misure.items() if k != "oscuramento"}


def valori_non_nulli(voce: dict) -> set[str]:
    """Le chiavi di una voce del manifesto che hanno un valore."""
    return {k for k, v in voce.items() if v is not None}


# ================================================================================================ oscuramento: la chiave
@pytest.fixture(scope="module")
def cfg_gc() -> Config:
    return carica("GC")


def con_conferma(cfg: Config, valore) -> Config:
    """La config vera con ``conferma.oscura_prezzi_dal`` = valore in memoria (``ASSENTE``: tolta; la config reale non
    ha ancora la chiave)."""
    dc = copy.deepcopy(cfg.comune.dati)
    if valore is ASSENTE:
        dc.pop("conferma", None)
    else:
        dc["conferma"] = {"oscura_prezzi_dal": valore}
    return dataclasses.replace(cfg, comune=Nodo(dc, cfg.comune.percorso))


def test_la_chiave_e_obbligatoria_e_vuole_un_istante_con_fuso_non_dopo_il_taglio(cfg_gc):
    with pytest.raises(ConfigError, match=r"«conferma» assente \(nessun default\)"):
        oscura_prezzi_dal_ns(con_conferma(cfg_gc, ASSENTE))
    dc = copy.deepcopy(cfg_gc.comune.dati)
    dc["conferma"] = {}
    with pytest.raises(ConfigError, match=r"«oscura_prezzi_dal» assente \(nessun default\)"):
        oscura_prezzi_dal_ns(dataclasses.replace(cfg_gc, comune=Nodo(dc, "comune.json")))
    taglio = cfg_gc.comune["taglio_utc"]
    assert oscura_prezzi_dal_ns(con_conferma(cfg_gc, taglio)) == ns(taglio)          # come oggi: il taglio stesso
    assert oscura_prezzi_dal_ns(con_conferma(cfg_gc, "2025-09-28T02:00:00+02:00")) == ns(taglio)
    assert oscura_prezzi_dal_ns(con_conferma(cfg_gc, "2025-09-27T22:00:00+00:00")) < ns(taglio)
    for sbagliato in (None, 5, "2025-09-28", "2025-09-28T00:00:00", "ieri", "2025-09-28T00:00:01+00:00",
                      "3000-01-01T00:00:00+00:00"):
        with pytest.raises(ConfigError, match="oscura_prezzi_dal"):
            oscura_prezzi_dal_ns(con_conferma(cfg_gc, sbagliato))
    dc["conferma"] = "2025-09-28T00:00:00+00:00"
    with pytest.raises(ConfigError, match="deve essere un oggetto"):
        oscura_prezzi_dal_ns(dataclasses.replace(cfg_gc, comune=Nodo(dc, "comune.json")))


def test_i_parametri_dello_step_1_leggono_l_istante_dalla_config_e_a_mano_non_oscurano(cfg_gc):
    par = Parametri.da_config(con_conferma(cfg_gc, "2025-09-27T22:00:00+00:00"))
    assert par.oscura_dal_ns == ns("2025-09-27T22:00:00+00:00")
    assert par.buco_max_min == int(cfg_gc.comune["dati"]["buco_max_riempito_min"])
    with pytest.raises(ConfigError, match="nessun default"):                 # la config esige sempre la chiave
        Parametri.da_config(con_conferma(cfg_gc, ASSENTE))
    assert PAR.oscura_dal_ns is None                                         # chi costruisce i parametri a mano (test)


# ================================================================================================ step 1: le voci del manifesto
def test_prima_dell_istante_ogni_voce_e_identica_e_le_uscite_non_cambiano(sc):
    ref = esegui(sc)                                                         # come oggi: niente oscuramento
    lontano = esegui(sc, con_istante(PAR, ns("2099-01-01T00:00:00+00:00")))  # oltre l'ultima riga: non toglie niente
    mezzo = esegui(sc, con_istante(PAR, sc.oscura))
    assert ref.misure["oscuramento"] is None
    for r in (lontano, mezzo):                                               # le uscite sono gli stessi byte
        for prima, dopo in ((ref.minuto, r.minuto), (ref.buchi, r.buchi), (ref.sessioni, r.sessioni)):
            assert a_parquet(prima) == a_parquet(dopo)
        assert r.controlli == ref.controlli
    assert senza_oscuramento(lontano.misure) == senza_oscuramento(ref.misure)
    assert lontano.misure["oscuramento"] == {
        "dal_utc": "2099-01-01 00:00:00+00:00", "dal_ns": ns("2099-01-01T00:00:00+00:00"), "righe_dal_istante": 0,
        "salti_oscurati": 0, "roll_oscurati": 0, "barre_fuori_sessione_oscurate": 0}
    # a istante dentro la finestra le voci di PRIMA dell'istante sono identiche a prima, una per una
    for chiave in ("salti", "roll", "barre_fuori_sessione_escluse"):
        voci_ref = ref.misure["salti"]["oltre_soglia"] if chiave == "salti" else ref.misure[chiave]
        voci = mezzo.misure["salti"]["oltre_soglia"] if chiave == "salti" else mezzo.misure[chiave]
        assert len(voci) == len(voci_ref) == 2
        assert voci[0] == voci_ref[0] and "prezzi_oscurati" not in voci[0]
    resto = {k: v for k, v in senza_oscuramento(mezzo.misure).items() if k not in ("salti", "roll", "barre_fuori_sessione_escluse")}
    assert resto == {k: v for k, v in senza_oscuramento(ref.misure).items()
                     if k not in ("salti", "roll", "barre_fuori_sessione_escluse")}
    assert {k: v for k, v in mezzo.misure["salti"].items() if k != "oltre_soglia"} == \
        {k: v for k, v in ref.misure["salti"].items() if k != "oltre_soglia"}


def test_dall_istante_dei_salti_dei_roll_e_delle_barre_fuori_sessione_restano_solo_tempi_e_booleani(sc):
    ref, mezzo = esegui(sc), esegui(sc, con_istante(PAR, sc.oscura))
    salto, roll, fuori = (mezzo.misure["salti"]["oltre_soglia"][1], mezzo.misure["roll"][1],
                          mezzo.misure["barre_fuori_sessione_escluse"][1])
    s_ref, r_ref, f_ref = (ref.misure["salti"]["oltre_soglia"][1], ref.misure["roll"][1],
                           ref.misure["barre_fuori_sessione_escluse"][1])
    assert s_ref["rendimento_su_scala"] > 20 and r_ref["salto_log"] != 0 and f_ref["open"] > 1000   # c'era qualcosa da nascondere
    assert valori_non_nulli(salto) == {"ts_utc", "contiguo", "dopo_una_chiusura", "spiegato", "prezzi_oscurati"}
    assert valori_non_nulli(roll) == {"ts_utc", "da", "a", "dopo_pausa", "prezzi_oscurati"}
    assert valori_non_nulli(fuori) == {"ts_utc", "posizione", "sigillata", "prezzi_oscurati"}
    for oscurata, vera, campi in ((salto, s_ref, ("ts_utc", "contiguo", "dopo_una_chiusura", "spiegato")),
                                  (roll, r_ref, ("ts_utc", "da", "a", "dopo_pausa")),
                                  (fuori, f_ref, ("ts_utc", "posizione", "sigillata"))):
        assert all(oscurata[k] == vera[k] for k in campi)                    # i tempi e i booleani non cambiano
        assert list(oscurata)[:-1] == list(vera) and oscurata["prezzi_oscurati"] is True   # stesse chiavi, stesso ordine
    n_righe = int(np.count_nonzero(mezzo.minuto.column("ts").cast(pa.int64()).to_numpy() >= sc.oscura))
    assert mezzo.misure["oscuramento"] == {
        "dal_utc": _ts_iso(sc.oscura), "dal_ns": sc.oscura, "righe_dal_istante": n_righe, "salti_oscurati": 1,
        "roll_oscurati": 1, "barre_fuori_sessione_oscurate": 1}
    assert 0 < n_righe < mezzo.minuto.num_rows


def test_nessun_prezzo_delle_righe_nascoste_sta_nel_manifesto_ma_quelli_delle_visibili_si(sc):
    ref, mezzo = esegui(sc), esegui(sc, con_istante(PAR, sc.oscura))
    testo = json.dumps({"misure": mezzo.misure, "controlli": mezzo.controlli}, default=str, ensure_ascii=False)
    ts = sc.b.ts
    ohlc, aperta_e_chiusa = (sc.b.open, sc.b.high, sc.b.low, sc.b.close), (sc.b.open, sc.b.close)
    nascosto = [int(np.searchsorted(ts, t)) for t in (sc.salto_nascosto, sc.bordo_nascosto)]
    nascosto += [int(np.flatnonzero(np.diff(sc.b.inst) != 0)[1]) + 1]       # la barra del secondo roll
    for i in nascosto:                                                      # nessuno dei quattro prezzi delle barre nascoste
        for campo in ohlc:
            assert repr(float(campo[i])) not in testo, ("nascosta", i, float(campo[i]))
    # il controllo del controllo: quelli che il manifesto stampa per le barre visibili ci sono (il salto: OHLC e close
    # prima; la barra fuori sessione: open e close)
    i_salto, i_bordo = int(np.searchsorted(ts, sc.salto_visibile)), int(np.searchsorted(ts, sc.bordo_visibile))
    for campo in ohlc:
        assert repr(float(campo[i_salto])) in testo
    assert repr(float(sc.b.close[i_salto - 1])) in testo
    for campo in aperta_e_chiusa:
        assert repr(float(campo[i_bordo])) in testo
    r2 = ref.misure["roll"][1]["salto_log"]
    assert repr(r2) in json.dumps(ref.misure["roll"]) and repr(r2) not in testo        # il salto del secondo roll
    assert repr(ref.misure["salti"]["oltre_soglia"][1]["rendimento_su_scala"]) not in testo


# ================================================================================================ step 1: i messaggi d'errore
def barra_con(s: Scenario, ts_barra: int, **campi) -> Barre:
    """Le barre dello scenario con la barra ``ts_barra`` ritoccata (tutte le sue colonne di prezzo, o il volume)."""
    i = int(np.searchsorted(s.b.ts, ts_barra))
    nuove = {}
    for nome in ("open", "high", "low", "close"):
        a = getattr(s.b, nome).copy()
        if nome in campi:
            a[i] = campi[nome]
        nuove[nome] = a
    return dataclasses.replace(s.b, **nuove)


def tempo_nascosto() -> int:
    """Una barra qualunque della terza sessione (dopo l'istante), né un salto né un bordo."""
    return utc_ns(f"{G3} 10:00")


VARIANTI = {
    "banda": (lambda s, t: barra_con(s, t, open=9000.0, high=9000.0, low=9000.0, close=9000.0), "prezzi nella banda"),
    "OHLC": (lambda s, t: barra_con(s, t, high=1.0), "OHLC coerenti"),
    "positivi": (lambda s, t: barra_con(s, t, low=-1.0), "prezzi positivi"),
    "griglia": (lambda s, t: barra_con(s, t, close=float(sc_close(s, t)) + 0.05), "griglia del tick"),
}


def sc_close(s: Scenario, ts_barra: int) -> float:
    """Close della barra (per la variante «griglia»)."""
    return float(s.b.close[int(np.searchsorted(s.b.ts, ts_barra))])


@pytest.mark.parametrize("variante", list(VARIANTI))
def test_i_controlli_di_prezzo_non_elencano_gli_istanti_dopo_l_istante(sc, variante):
    ritocca, controllo = VARIANTI[variante]
    t = tempo_nascosto()
    b = ritocca(sc, t)
    iso = _ts_iso(t)
    # come oggi (nessun oscuramento): il messaggio elenca l'istante
    with pytest.raises(ControlloFallito, match=controllo) as vecchio:
        esegui(sc, b=b)
    assert iso in str(vecchio.value)
    # istante prima della barra: l'istante non si elenca, se ne dice il numero; il controllo ferma lo step lo stesso
    with pytest.raises(ControlloFallito, match=controllo) as nuovo:
        esegui(sc, con_istante(PAR, sc.oscura), b=b)
    messaggio = str(nuovo.value)
    assert iso not in messaggio and "[1 dal " in messaggio and "istanti non elencati" in messaggio
    # istante dopo la barra: la barra è visibile come prima
    with pytest.raises(ControlloFallito, match=controllo) as dopo:
        esegui(sc, con_istante(PAR, t + NS_MIN), b=b)
    assert str(dopo.value) == str(vecchio.value)


def test_un_salto_non_spiegato_dopo_l_istante_ferma_lo_step_ma_il_messaggio_ne_dice_solo_il_numero(sc):
    senza = Eccezioni(frozenset({sc.salto_visibile}), frozenset(), sc.ecc.fuori_sessione)       # il salto nascosto non spiegato
    iso = _ts_iso(sc.salto_nascosto)
    with pytest.raises(ControlloFallito, match="salto") as vecchio:
        esegui(sc, ecc=senza)
    assert "1 non spiegati" in str(vecchio.value) and iso in str(vecchio.value)
    with pytest.raises(ControlloFallito, match="salto") as nuovo:
        esegui(sc, con_istante(PAR, sc.oscura), ecc=senza)
    assert "2 salti oltre soglia, 1 non spiegati" in str(nuovo.value)
    assert iso not in str(nuovo.value) and "[1 dal " in str(nuovo.value)
    # con la raccolta (proposte di eccezione) il controllo non ferma e l'elenco ha il tempo del salto nascosto
    r = esegui(sc, con_istante(PAR, sc.oscura), ecc=senza, raccogli=True)
    nascosto = r.misure["salti"]["oltre_soglia"][1]
    assert nascosto["ts_utc"] == iso and nascosto["spiegato"] is False and nascosto["prezzi_oscurati"] is True


def test_i_controlli_di_calendario_e_di_tempo_elencano_gli_istanti_anche_dopo_l_istante(sc):
    """Un'anomalia di tempo (una barra dentro la chiusura) è un tempo: ammesso. Serve a diagnosticare il calendario."""
    t = utc_ns(f"{G3} 16:30")
    m = np.sort(np.r_[sc.b.ts, t])
    inst = 9 * np.ones(m.size, int)
    inst[m < ns("2024-11-14T00:00:00+00:00")] = 8
    inst[m < ns("2024-11-13T00:00:00+00:00")] = 7
    b = barre_da_minuti(m, inst, livelli={8: 25.0, 9: 345.0})
    with pytest.raises(ControlloFallito, match="dentro una chiusura") as e:
        esegui(sc, con_istante(PAR, sc.oscura), b=b, ecc=Eccezioni(frozenset(), frozenset(), {}))
    assert _ts_iso(t) in str(e.value)


def test_esempi_senza_righe_da_oscurare_e_il_testo_di_sempre():
    ts = np.array([ns("2024-11-12T10:00:00+00:00") + i * NS_MIN for i in range(12)], np.int64)
    base = _esempi(ts)
    assert base.endswith(" …") and base.count(",") == 9
    assert _esempi(ts, oscura_dal_ns=ns("2099-01-01T00:00:00+00:00")) == base
    assert _esempi(ts, oscura_dal_ns=int(ts[0])).startswith("[12 dal ")                  # tutto nascosto: solo il numero
    misto = _esempi(ts, oscura_dal_ns=int(ts[3]))
    assert misto.startswith(_esempi(ts[:3])) and misto.endswith("[9 dal 2024-11-12 10:03:00+00:00: istanti non elencati, "
                                                               "periodo di conferma]")
    assert _esempi(ts[:0], oscura_dal_ns=0) == ""


# ================================================================================================ quote assenti: fonti.py
class _FintoDbn:
    """Quanto ``continuo`` legge di un DBN: ``metadata.mappings``."""

    def __init__(self, mappings: dict) -> None:
        self.metadata = types.SimpleNamespace(mappings=mappings)


@pytest.fixture
def dbn(monkeypatch) -> dict[str, dict]:
    """Registro dei metadati DBN finti (percorso del file → ``mappings``); ``from_file`` li legge da qui."""
    import databento

    registro: dict[str, dict] = {}
    monkeypatch.setattr(databento.DBNStore, "from_file", staticmethod(lambda p: _FintoDbn(registro[str(p)])))
    return registro


TAGLIO_Q = T.taglio_ns("2024-11-20T00:00:00+00:00")
INIZIO_Q, FINE_VECCHIO, FINE_Q = "2024-11-11", "2024-11-13", "2024-11-20"      # vecchio [11-11, 11-13), assente [11-13, 11-20)
MOTIVO = "quote bbo non comprate per il periodo di conferma (prova)"


def scrivi_quote_vecchie(cartella: Path, dbn: dict, id_quote: int = 19, fine: str = FINE_VECCHIO) -> dict:
    """Un parquet di quote (una al minuto da 11-11 22:50 UTC al giorno prima di ``fine``), il DBN finto e il manifesto;
    restituisce le chiavi di config del file."""
    cartella.mkdir(parents=True, exist_ok=True)
    t = np.arange(ns("2024-11-11T22:50:00+00:00"), ns(fine + "T00:00:00+00:00"), NS_MIN, dtype=np.int64)
    pq.write_table(pa.table({"bid": np.full(t.size, 1999.9), "ask": np.full(t.size, 2000.0),
                             "instrument_id": pa.array(np.full(t.size, id_quote), pa.uint32()),
                             "ts_recv": pa.array(t, pa.int64()).cast(pa.timestamp("ns", tz="UTC"))}),
                   cartella / "bbo_Y.parquet")
    (cartella / "bbo_Y.dbn.zst").write_bytes(b"dbn finto")
    (cartella / "manifest_bbo.json").write_text(json.dumps({"file": {"Y": {
        "sha256_parquet": C.sha256_file(cartella / "bbo_Y.parquet"),
        "sha256_dbn": C.sha256_file(cartella / "bbo_Y.dbn.zst")}}}), encoding="utf-8")
    dbn[str(cartella / "bbo_Y.dbn.zst")] = {"Y.v.0": [
        {"start_date": dt.date(2024, 11, 11), "end_date": dt.date.fromisoformat(fine), "symbol": str(id_quote)}]}
    return {"cartella": str(cartella), "manifest": "manifest_bbo.json",
            "sha256_manifest": C.sha256_file(cartella / "manifest_bbo.json"), "campo_sha": "sha256_parquet",
            "campo_sha_dbn": "sha256_dbn", "file": "bbo_Y.parquet", "chiave_manifest": "Y", "dbn": "bbo_Y.dbn.zst",
            "continuo": "Y.v.0"}


def assente(da: str, a: str, **resto) -> dict:
    """Un segmento dichiarato assente."""
    return {"da": da, "a": a, "assente": True, "motivo": MOTIVO, **resto}


def config_quote(segmenti: list[dict], unico: dict | None = None, ricerca: dict | None = None) -> Config:
    """Una config con le sole quote del contratto negoziato (a segmenti, oppure a file unico con ``unico``)."""
    quote = {"segmenti": segmenti} if unico is None else {k: unico[k] for k in ("file", "chiave_manifest", "dbn", "continuo")}
    comune = {"fonti": {"quote": ({k: unico[k] for k in ("cartella", "manifest", "campo_sha", "campo_sha_dbn")}
                                  if unico else {})}}
    return Config(asset="X", comune=Nodo(comune, "comune.json"),
                  attivo=Nodo({"negoziato": {"quote": quote}, "ricerca": ricerca or {}}, "X.json"),
                  calendario=Nodo({}, "calendario"), eccezioni=Nodo({}, "eccezioni"), file_letti={})


def segmenti_vecchio_e_assente(chiavi: dict, assenza: dict | None = None) -> list[dict]:
    """[vecchio (11-11, 11-13)] + [assente (11-13, 11-20)]."""
    return [{"da": INIZIO_Q, "a": FINE_VECCHIO, **chiavi}, assenza or assente(FINE_VECCHIO, FINE_Q)]


def test_un_segmento_assente_non_si_legge_ha_la_sua_voce_e_le_righe_vecchie_restano_quelle_del_file_unico(tmp_path, dbn):
    chiavi = scrivi_quote_vecchie(tmp_path, dbn)
    seg = config_quote(segmenti_vecchio_e_assente(chiavi))
    unico = config_quote([], unico=chiavi)
    da, a = ns("2024-11-11T22:50:00+00:00"), ns("2024-11-12T20:00:00+00:00")        # prima dell'assenza: non la tocca
    q_u, voci_u = F.leggi_quote(unico, da, a, TAGLIO_Q)
    q_s, voci_s = F.leggi_quote(seg, da, a, TAGLIO_Q)
    for c in ("ts", "bid", "ask", "inst"):
        assert getattr(q_s, c).dtype == getattr(q_u, c).dtype and np.array_equal(getattr(q_s, c), getattr(q_u, c)), c
    assert q_s.assenti == () and len(voci_s) == 2 and all("assente" not in v for v in voci_s)      # due voci: manifesto e file
    c_u, _ = F.continuo_negoziato(unico, da, a)
    c_s, vc = F.continuo_negoziato(seg, da, a)
    assert (c_s.simbolo, c_s.inst.tolist()) == (c_u.simbolo, c_u.inst.tolist()) and np.array_equal(c_s.inizio, c_u.inizio)
    assert len(vc) == 1 and "assente" not in vc[0]
    # finestra a cavallo dell'assenza: le quote sono le stesse (il file finisce al 12/11), l'intervallo assente è dichiarato
    da2, a2 = ns("2024-11-12T20:00:00+00:00"), ns("2024-11-14T00:00:00+00:00")
    q2, voci2 = F.leggi_quote(seg, da2, a2, TAGLIO_Q)
    assert q2.assenti == ((ns("2024-11-13T00:00:00+00:00"), ns("2024-11-20T00:00:00+00:00")),)
    assert np.array_equal(q2.ts, F.leggi_quote(unico, da2, a2, TAGLIO_Q)[0].ts)
    assert [v.get("assente") for v in voci2] == [None, None, True]
    assert voci2[2] == {"ruolo": "quote_negoziato [2024-11-13, 2024-11-20)", "assente": True, "motivo": MOTIVO,
                        "percorso": None, "sha256": None, "righe_lette": 0, "segmento_da": "2024-11-13",
                        "segmento_a": "2024-11-20"}
    c2, vc2 = F.continuo_negoziato(seg, da2, a2)
    assert c2.contratto_del_giorno(np.array(["2024-11-12", "2024-11-13", "2024-11-15"], "datetime64[D]")).tolist() == [19, -1, -1]
    assert vc2[1]["assente"] is True and vc2[1]["ruolo"] == "continuo_negoziato [2024-11-13, 2024-11-20)"


def test_una_finestra_tutta_dentro_l_assenza_da_quote_e_continuo_vuoti_con_il_simbolo_dichiarato(tmp_path, dbn):
    seg = config_quote(segmenti_vecchio_e_assente(scrivi_quote_vecchie(tmp_path, dbn)))
    da, a = ns("2024-11-14T00:00:00+00:00"), ns("2024-11-15T00:00:00+00:00")
    q, voci = F.leggi_quote(seg, da, a, TAGLIO_Q)
    assert q.ts.size == q.bid.size == q.ask.size == q.inst.size == 0 and q.ts.dtype == np.int64
    assert q.bid.dtype == q.ask.dtype == np.float64 and q.inst.dtype == np.int64
    assert q.assenti == ((ns("2024-11-13T00:00:00+00:00"), ns("2024-11-20T00:00:00+00:00")),)
    assert len(voci) == 1 and voci[0]["assente"] is True
    cont, vc = F.continuo_negoziato(seg, da, a)
    assert cont.simbolo == "Y.v.0" and cont.inizio.dtype == cont.fine.dtype == np.dtype("datetime64[D]")
    assert cont.inst.dtype == np.int64 and cont.sha256_dbn == () and len(vc) == 1 and vc[0]["assente"] is True
    giorni = np.array(["2024-11-14", "2024-11-16"], dtype="datetime64[D]")
    assert cont.contratto_del_giorno(giorni).tolist() == [-1, -1]
    assert cont.contratto_del_giorno(giorni[:0]).tolist() == []


def test_un_segmento_assente_all_inizio_o_in_mezzo_si_legge_senza_toccare_i_vicini(tmp_path, dbn):
    chiavi = scrivi_quote_vecchie(tmp_path, dbn)
    # [assente 11-01, 11-11) + vecchio [11-11, 11-13) + assente [11-13, 11-20)
    seg = config_quote([assente("2024-11-01", INIZIO_Q), {"da": INIZIO_Q, "a": FINE_VECCHIO, **chiavi},
                        assente(FINE_VECCHIO, FINE_Q)])
    q, voci = F.leggi_quote(seg, ns("2024-11-05T00:00:00+00:00"), ns("2024-11-06T00:00:00+00:00"), TAGLIO_Q)
    assert q.ts.size == 0 and q.assenti == ((ns("2024-11-01T00:00:00+00:00"), ns("2024-11-11T00:00:00+00:00")),)
    cont, _ = F.continuo_negoziato(seg, ns("2024-11-05T00:00:00+00:00"), ns("2024-11-06T00:00:00+00:00"))
    assert cont.simbolo == "Y.v.0" and cont.inizio.size == 0
    tutto, voci = F.leggi_quote(seg, ns("2024-11-01T00:00:00+00:00"), ns("2024-11-20T00:00:00+00:00"), TAGLIO_Q)
    assert tutto.ts.size == 24 * 60 + 70 and len(tutto.assenti) == 2 and len(voci) == 4


@pytest.mark.parametrize("difetto, messaggio", [
    ({"cartella": "x"}, r"un segmento assente porta solo"),
    ({"file": "bbo_Y.parquet"}, r"un segmento assente porta solo"),
    ({"assente": False}, r"serve true"),
    ({"assente": "si"}, r"serve true"),
    ({"motivo": ""}, r"serve il motivo"),
    ({"motivo": "   "}, r"serve il motivo"),
    ({"motivo": 7}, r"serve il motivo"),
    ({"motivo": None}, r"serve il motivo"),
])
def test_un_segmento_assente_scritto_male_e_un_errore(tmp_path, dbn, difetto, messaggio):
    chiavi = scrivi_quote_vecchie(tmp_path, dbn)
    voce = {**assente(FINE_VECCHIO, FINE_Q), **difetto}
    with pytest.raises(ConfigError, match=messaggio):
        F.leggi_quote(config_quote(segmenti_vecchio_e_assente(chiavi, voce)), ns("2024-11-12T00:00:00+00:00"),
                      ns("2024-11-14T00:00:00+00:00"), TAGLIO_Q)
    voce_senza = {k: v for k, v in assente(FINE_VECCHIO, FINE_Q).items() if k != "motivo"}
    with pytest.raises(ConfigError, match=r"«motivo» assente \(nessun default\)"):
        F.continuo_negoziato(config_quote(segmenti_vecchio_e_assente(chiavi, voce_senza)),
                             ns("2024-11-12T00:00:00+00:00"), ns("2024-11-14T00:00:00+00:00"))


def test_tutti_i_segmenti_assenti_e_un_errore_un_mercato_senza_quote_si_dichiara_nullo(tmp_path, dbn):
    seg = config_quote([assente(INIZIO_Q, FINE_VECCHIO), assente(FINE_VECCHIO, FINE_Q)])
    for lettura in (lambda: F.leggi_quote(seg, ns("2024-11-12T00:00:00+00:00"), ns("2024-11-14T00:00:00+00:00"), TAGLIO_Q),
                    lambda: F.continuo_negoziato(seg, ns("2024-11-12T00:00:00+00:00"), ns("2024-11-14T00:00:00+00:00"))):
        with pytest.raises(ConfigError, match="tutti i segmenti sono dichiarati assenti"):
            lettura()


def test_l_assenza_e_ammessa_solo_nelle_quote_del_contratto_negoziato(tmp_path, dbn):
    chiavi = scrivi_quote_vecchie(tmp_path, dbn)
    ricerca = {"minuto": {"segmenti": [{"da": INIZIO_Q, "a": FINE_VECCHIO, **chiavi}, assente(FINE_VECCHIO, FINE_Q)]},
               "simboli": {"segmenti": [{"da": INIZIO_Q, "a": FINE_VECCHIO, "cartella": str(tmp_path), "file": "m.json",
                                         "chiave": "Y.v.0"}, assente(FINE_VECCHIO, FINE_Q)]}}
    cfg = config_quote(segmenti_vecchio_e_assente(chiavi), ricerca=ricerca)
    cfg = dataclasses.replace(cfg, attivo=Nodo({**cfg.attivo.dati, "ricerca": ricerca}, "X.json"))
    finestra = (ns("2024-11-12T00:00:00+00:00"), ns("2024-11-14T00:00:00+00:00"))
    for lettura in (lambda: F.leggi_barre(cfg, *finestra, TAGLIO_Q), lambda: F.continuo_ricerca(cfg, *finestra),
                    lambda: F.codici_ricerca(cfg, *finestra)):
        with pytest.raises(ConfigError, match="«assente» non è ammesso in questa sorgente"):
            lettura()
    roll = Nodo({"segmenti": [{"da": INIZIO_Q, "a": FINE_VECCHIO}, assente(FINE_VECCHIO, FINE_Q)]}, "quote_roll")
    with pytest.raises(ConfigError, match="«assente» non è ammesso"):
        F.leggi_quote_roll(roll, *finestra, TAGLIO_Q)
    # le quote, invece, la ammettono: stessa config, stesse finestre
    assert F.leggi_quote(cfg, *finestra, TAGLIO_Q)[0].assenti


def test_la_forma_a_file_unico_non_ha_assenze(tmp_path, dbn):
    chiavi = scrivi_quote_vecchie(tmp_path, dbn)
    q, voci = F.leggi_quote(config_quote([], unico=chiavi), ns("2024-11-12T00:00:00+00:00"),
                            ns("2024-11-13T00:00:00+00:00"), TAGLIO_Q)
    assert q.assenti == () and len(voci) == 1 and "assente" not in voci[0]


# ================================================================================================ quote assenti: step 1
def sessione_di_quote(s: Scenario, assenti, ts: np.ndarray, inst: int = 9) -> Quote:
    """Quote ai minuti ``ts`` (bid/ask costanti) con gli intervalli ``assenti``."""
    return Quote(ts=ts, bid=np.full(ts.size, 1999.9), ask=np.full(ts.size, 2000.0), inst=np.full(ts.size, inst, np.int64),
                 assenti=tuple(assenti))


def colonna(r, nome: str) -> np.ndarray:
    return r.minuto.column(nome).to_numpy(zero_copy_only=False)


def righe_ts(r) -> np.ndarray:
    return r.minuto.column("ts").cast(pa.int64()).to_numpy()


CAMPI_QUOTA = ("q_bid", "q_ask", "q_instrument_id", "q_eta_s", "q_ok_ordine", "q_ok_griglia", "q_ok_banda", "q_ok_spread",
               "q_ok_eta")


CHIUSURA_12 = "2024-11-12T22:00:00+00:00"      # 16:00 CT: il primo minuto chiuso dopo la sessione del 12/11
CHIUSURA_13 = "2024-11-13T22:00:00+00:00"      # 16:00 CT del 13/11


def test_dentro_un_intervallo_assente_le_righe_non_hanno_quota_e_prima_sono_quelle_di_sempre(sc):
    da = ns(CHIUSURA_12)                         # un'assenza comincia a mercato chiuso (verifica_inizio_delle_assenze)
    ts_q = np.arange(int(sc.b.ts[0]) - 10 * NS_MIN, da, NS_MIN, dtype=np.int64)           # il file finisce a mezzanotte UTC
    ref = esegui(sc, q=sessione_di_quote(sc, (), ts_q))
    ass = esegui(sc, q=sessione_di_quote(sc, ((da, ns("2024-11-20T00:00:00+00:00")),), ts_q))
    t = righe_ts(ref)
    prima, dopo = t < da, t >= da
    assert prima.sum() > 100 and dopo.sum() > 1000
    for nome in CAMPI_QUOTA:                                                            # prima: identico al bit
        a, b = colonna(ref, nome)[prima], colonna(ass, nome)[prima]
        assert a.dtype == b.dtype and np.array_equal(a, b, equal_nan=a.dtype.kind == "f"), nome
    # senza la dichiarazione, l'ultima quota resta alle righe dopo, sempre più vecchia; con la dichiarazione no
    assert (colonna(ref, "q_instrument_id")[dopo] == 9).all() and colonna(ref, "q_eta_s")[dopo].max() > 3600
    assert (colonna(ass, "q_instrument_id")[dopo] == -1).all() and (colonna(ass, "q_eta_s")[dopo] == -1).all()
    assert np.isnan(colonna(ass, "q_bid")[dopo]).all() and np.isnan(colonna(ass, "q_ask")[dopo]).all()
    for nome in CAMPI_QUOTA[4:]:
        assert not colonna(ass, nome)[dopo].any(), nome
    # il resto delle uscite non dipende dalle quote
    for nome in ("ts", "open", "close", "riempito", "roll", "agg_roll", "sessione", "min_sessione", "contratto"):
        assert colonna(ref, nome).tolist() == colonna(ass, nome).tolist(), nome
    assert ass.misure["quote"]["righe_con_quota"] == int(prima.sum())
    assert senza_oscuramento(ass.misure)["roll"] == senza_oscuramento(ref.misure)["roll"]


def test_la_quota_non_attraversa_un_buco_dichiarato_in_mezzo_e_riprende_con_la_prima_quota_nuova(sc):
    inizio, fine = ns(CHIUSURA_12), ns("2024-11-13T06:00:00+00:00")                     # assenza [12/11 22:00, 13/11 06:00)
    prima = np.arange(int(sc.b.ts[0]) - 10 * NS_MIN, inizio, NS_MIN, dtype=np.int64)
    ripresa = ns("2024-11-13T07:00:00+00:00")                                           # la prima quota nuova, un'ora dopo la fine
    dopo = np.arange(ripresa, int(sc.b.ts[-1]) + 2 * NS_MIN, NS_MIN, dtype=np.int64)
    ts_q = np.r_[prima, dopo]
    ref = esegui(sc, q=sessione_di_quote(sc, (), ts_q))
    ass = esegui(sc, q=sessione_di_quote(sc, ((inizio, fine),), ts_q))
    t = righe_ts(ass)
    senza = (t >= inizio) & (t < ripresa - NS_MIN)                                       # righe senza una quota loro
    con = ~senza
    ha_ass, ha_ref = colonna(ass, "q_instrument_id") >= 0, colonna(ref, "q_instrument_id") >= 0
    assert senza.sum() > 360 and not ha_ass[senza].any() and ha_ref[senza].all()         # col file «vecchio» avrebbero quota
    assert ha_ass[con].all()                                                            # prima e dopo la ripresa: la quota c'è
    for nome in ("q_bid", "q_ask", "q_instrument_id", "q_eta_s"):
        assert np.array_equal(colonna(ass, nome)[con], colonna(ref, nome)[con], equal_nan=True), nome
    # una riga della ripresa ha una quota vera (uscita dopo la fine dell'assenza), non una di prima del buco
    assert colonna(ass, "q_eta_s")[(t >= ripresa - NS_MIN) & (t < ripresa + 5 * NS_MIN)].max() <= 120


def test_le_righe_prima_dell_intervallo_non_cambiano_nemmeno_se_la_loro_chiusura_lo_sfiora(sc):
    da = ns(CHIUSURA_13)                                                                 # la chiusura del 13/11: la riga delle 21:59
    ts_q = np.arange(int(sc.b.ts[0]) - 10 * NS_MIN, da, NS_MIN, dtype=np.int64)          # nessuna quota da `da` in poi
    ref = esegui(sc, q=sessione_di_quote(sc, (), ts_q))
    ass = esegui(sc, q=sessione_di_quote(sc, ((da, da + 10_000 * NS_MIN),), ts_q))
    t = righe_ts(ass)
    ultima_prima = t < da                                                                # la riga che chiude esattamente a `da`
    assert ultima_prima.sum() > 2700 and int(t[ultima_prima].max()) == da - NS_MIN
    assert np.array_equal(colonna(ref, "q_eta_s")[ultima_prima], colonna(ass, "q_eta_s")[ultima_prima])
    assert (colonna(ass, "q_instrument_id")[t >= da] == -1).all()


def test_la_causalita_delle_quote_assenti_troncare_i_dati_non_cambia_le_righe_gia_calcolate(sc):
    da = ns(CHIUSURA_12)
    ts_q = np.arange(int(sc.b.ts[0]) - 10 * NS_MIN, da, NS_MIN, dtype=np.int64)
    q = sessione_di_quote(sc, ((da, ns("2024-11-20T00:00:00+00:00")),), ts_q)
    piena = esegui(sc, q=q)
    fino = int(sc.b.ts[2500]) + NS_MIN
    etichetta = pd.Timestamp(sc.c.etichette(np.array([fino - NS_MIN]))[0]).date()
    parz = esegui(sc, q=q, d1=etichetta, fino=fino)
    n = parz.minuto.num_rows
    for nome in CAMPI_QUOTA:
        x, y = piena.minuto.column(nome).slice(0, n).to_numpy(), parz.minuto.column(nome).to_numpy()
        assert x.dtype == y.dtype and np.array_equal(x, y, equal_nan=x.dtype.kind == "f"), nome


# un'assenza che comincia a mercato chiuso: sabato 16/11/2024 00:00 UTC (venerdì 18:00 CT), come la vera (28/09/2025)
FINE_SETTIMANA, FINE_ASSENZA, TAGLIO_W = "2024-11-16", "2024-11-23", T.taglio_ns("2024-11-23T00:00:00+00:00")


def test_dalla_config_alle_righe_il_segmento_assente_arriva_fino_al_manifest(tmp_path, dbn):
    """Catena intera: segmenti di config → ``fonti`` → ``calcola`` → misure e voci. Vecchio [11-11, 11-16), assente
    [11-16, 11-23): sessioni di venerdì 15 e lunedì 18/11 (le righe dal 16/11 00:00 UTC, cioè la sessione del lunedì, non
    hanno quota), poi martedì 19/11 tutta dentro l'assenza (quote e continuo vuoti)."""
    chiavi = scrivi_quote_vecchie(tmp_path, dbn, fine=FINE_SETTIMANA)
    cfg = config_quote([{"da": INIZIO_Q, "a": FINE_SETTIMANA, **chiavi}, assente(FINE_SETTIMANA, FINE_ASSENZA)])
    c = cal()
    risultati = {}
    for nome, (d0, d1) in {"a_cavallo": (dt.date(2024, 11, 15), dt.date(2024, 11, 18)),
                           "tutta_assente": (dt.date(2024, 11, 19), dt.date(2024, 11, 19))}.items():
        E, _lab, _att = c.griglia(d0, d1)
        giorno_ns = 86_400 * 1_000_000_000
        da, a = int(E[0]) - giorno_ns, min(int(E[-1]) + NS_MIN + giorno_ns, TAGLIO_W)
        da_q, a_q = int(E[0]) - 10 * NS_MIN, a + NS_MIN
        quote, voci_q = F.leggi_quote(cfg, da_q, a_q, TAGLIO_W)
        neg, voci_n = F.continuo_negoziato(cfg, da_q, a_q)
        b = barre_da_minuti(E, np.full(E.size, 7))
        r = calcola(b, quote, c, d0, d1, continuo_fisso(("2024-01-01", "2025-01-01", 7)), neg, {7: "XZ4"}, SPEC, SPEC,
                    Eccezioni(frozenset(), frozenset(), {}), PAR, {"15": 94})
        risultati[nome] = (r, voci_q, voci_n)
    r, voci_q, voci_n = risultati["a_cavallo"]
    t = righe_ts(r)
    ha = colonna(r, "q_instrument_id") >= 0
    assert ha[t < ns("2024-11-16T00:00:00+00:00")].all() and not ha[t >= ns("2024-11-16T00:00:00+00:00")].any()
    assert ha.any() and not ha.all()
    assert r.misure["quote"]["contratto_negoziato"] == "Y.v.0" and r.misure["quote"]["contratti"]["19"] == int(ha.sum())
    assert [v.get("assente") for v in voci_q + voci_n].count(True) == 2
    r, voci_q, voci_n = risultati["tutta_assente"]
    assert (colonna(r, "q_instrument_id") == -1).all() and r.misure["quote"]["righe_con_quota"] == 0
    assert r.misure["quote"]["contratto_negoziato"] == "Y.v.0" and r.misure["quote"]["eta_s_mediana"] is None
    assert [v.get("assente") for v in voci_q + voci_n] == [True, True]


# ================================================================================================ quote assenti: i confini
def test_un_assenza_che_comincia_a_sessione_aperta_e_un_errore(sc):
    """Revisione R3 (basso «quota assente»): un'assenza deve cominciare a mercato chiuso. Mezzanotte UTC di un giorno
    feriale (le 18:00 CT) è sessione aperta: errore duro, come l'ultimo minuto aperto prima della chiusura (21:59 UTC);
    il primo minuto chiuso (22:00 UTC, le 16:00 CT) va bene."""
    fine = ns("2024-11-20T00:00:00+00:00")
    ts_q = np.arange(int(sc.b.ts[0]) - 10 * NS_MIN, ns(CHIUSURA_12), NS_MIN, dtype=np.int64)
    for da in ("2024-11-13T00:00:00+00:00", "2024-11-12T21:59:00+00:00", "2024-11-13T12:00:00+00:00"):
        with pytest.raises(ConfigError, match="comincia in un minuto di sessione aperta"):
            esegui(sc, q=sessione_di_quote(sc, ((ns(da), fine),), ts_q))
    r = esegui(sc, q=sessione_di_quote(sc, ((ns(CHIUSURA_12), fine),), ts_q))
    assert (colonna(r, "q_instrument_id")[righe_ts(r) >= ns(CHIUSURA_12)] == -1).all()
    S1.verifica_inizio_delle_assenze(sc.c, ((ns("2024-11-16T00:00:00+00:00"), fine),))   # sabato: chiuso, nessun errore
    with pytest.raises(ConfigError, match="sessione aperta"):                                # un'altra assenza aperta dopo
        S1.verifica_inizio_delle_assenze(sc.c, ((ns(CHIUSURA_12), ns(CHIUSURA_13)), (ns(CHIUSURA_13) - NS_MIN, fine)))


def nodo_negoziato(segmenti_quote: list[dict] | None, roll: bool = True) -> Nodo:
    """Il nodo ``negoziato`` di un asset, con le sole chiavi lette da ``verifica_assenze_e_quote_roll``."""
    quote = {"segmenti": segmenti_quote} if segmenti_quote is not None else {"file": "q.parquet", "chiave_manifest": "Q",
                                                                            "dbn": "q.dbn.zst", "continuo": "Q.v.0"}
    return Nodo({"quote": quote, "quote_roll": {"segmenti": []} if roll else None}, "X.json:negoziato")


def test_un_assenza_in_mezzo_non_convive_con_la_seconda_fonte_ai_roll():
    dati = {"cartella": "c", "manifest": "m.json", "file": "f.parquet"}
    in_mezzo = [{"da": "2024-11-01", "a": "2024-11-11", **dati}, assente("2024-11-11", "2024-11-16"),
                {"da": "2024-11-16", "a": "2024-11-23", **dati}]
    in_coda = [{"da": "2024-11-01", "a": "2024-11-16", **dati}, assente("2024-11-16", "2024-11-23")]
    all_inizio = [assente("2024-11-01", "2024-11-11"), {"da": "2024-11-11", "a": "2024-11-23", **dati}]
    for segmenti in (in_mezzo, all_inizio):
        with pytest.raises(ConfigError, match="segmenti assenti in mezzo") as errore:
            S1.verifica_assenze_e_quote_roll(nodo_negoziato(segmenti))
        assert "negoziato.quote_roll" in str(errore.value)
        S1.verifica_assenze_e_quote_roll(nodo_negoziato(segmenti, roll=False))      # senza seconda fonte: ammessa
    S1.verifica_assenze_e_quote_roll(nodo_negoziato(in_coda))                      # in coda (la conferma): ammessa
    S1.verifica_assenze_e_quote_roll(nodo_negoziato(None))                         # file unico: niente da guardare
    S1.verifica_assenze_e_quote_roll(None)                                         # mercato senza negoziato


def test_prepara_si_ferma_su_un_assenza_in_mezzo_con_la_seconda_fonte_prima_di_leggere_un_dato(monkeypatch):
    dati = {"cartella": "c", "manifest": "m.json", "file": "f.parquet"}
    vera = carica("GC")
    neg = dict(vera.attivo["negoziato"].dati)
    assert neg["quote_roll"] is not None                                           # GC ha la seconda fonte ai roll
    neg["quote"] = {"segmenti": [{"da": "2024-11-01", "a": "2024-11-11", **dati}, assente("2024-11-11", "2024-11-16"),
                                 {"da": "2024-11-16", "a": "2024-11-23", **dati}]}
    cfg = dataclasses.replace(vera, attivo=Nodo({**vera.attivo.dati, "negoziato": neg}, vera.attivo.percorso))
    monkeypatch.setattr(S1, "carica", lambda asset: cfg)
    monkeypatch.setattr(S1.Parametri, "da_config", classmethod(lambda cls, c: pytest.fail("è andata avanti")))
    with pytest.raises(ConfigError, match="segmenti assenti in mezzo"):
        S1.prepara("GC", dt.date(2024, 11, 12), dt.date(2024, 11, 13))


def test_la_quota_uscita_esattamente_alla_fine_dell_assenza_resta(sc):
    """Confine ``a`` dell'assenza: la quota con ts_recv = a è una quota vera e resta alla riga che chiude in a (la riga
    che comincia un minuto prima di a), con età 0; le righe prima, dentro l'assenza, restano senza quota."""
    inizio, fine = ns(CHIUSURA_12), ns("2024-11-13T06:00:00+00:00")
    prima = np.arange(int(sc.b.ts[0]) - 10 * NS_MIN, inizio, NS_MIN, dtype=np.int64)
    dopo = np.arange(fine, int(sc.b.ts[-1]) + 2 * NS_MIN, NS_MIN, dtype=np.int64)         # la prima quota nuova è in `a`
    ass = esegui(sc, q=sessione_di_quote(sc, ((inizio, fine),), np.r_[prima, dopo]))
    t, inst, eta = righe_ts(ass), colonna(ass, "q_instrument_id"), colonna(ass, "q_eta_s")
    (k,) = np.flatnonzero(t == fine - NS_MIN)
    assert inst[k] == 9 and eta[k] == 0
    assert (inst[(t >= inizio) & (t < fine - NS_MIN)] == -1).all() and (inst[t >= fine] == 9).all()


def test_la_riga_che_comincia_un_minuto_prima_dell_assenza_tiene_la_sua_quota(sc):
    """Confine ``da``: la riga che comincia un minuto prima di ``da`` (la riga delle 21:59 UTC, che chiude in ``da``) non
    sta nell'assenza e tiene la sua quota, anche quella uscita esattamente in ``da``; la prima riga dopo ``da`` (riapertura
    delle 23:00 UTC) no."""
    da = ns(CHIUSURA_12)
    ts_q = np.arange(int(sc.b.ts[0]) - 10 * NS_MIN, da + NS_MIN, NS_MIN, dtype=np.int64)    # l'ultima quota è in `da`
    ass = esegui(sc, q=sessione_di_quote(sc, ((da, ns("2024-11-20T00:00:00+00:00")),), ts_q))
    t, inst, eta = righe_ts(ass), colonna(ass, "q_instrument_id"), colonna(ass, "q_eta_s")
    (k,) = np.flatnonzero(t == da - NS_MIN)
    assert inst[k] == 9 and eta[k] == 0                                                   # la quota uscita in `da`
    assert (inst[t >= da] == -1).all() and int(t[t >= da][0]) == ns("2024-11-12T23:00:00+00:00")


# ================================================================================================ oscuramento: i confini
def test_un_salto_un_roll_e_una_barra_fuori_sessione_esattamente_all_istante_si_oscurano(sc):
    """Revisione R3 (mutazioni sopravvissute ``>=`` → ``>``): l'istante di oscuramento è incluso. Un salto, un roll e una
    barra fuori sessione esattamente all'istante si oscurano; con l'istante un minuto dopo restano visibili."""
    righe = righe_ts(esegui(sc))
    roll_2 = int(righe[np.flatnonzero(colonna(esegui(sc), "roll"))[1]])
    for voce, quando in ((("salti", "oltre_soglia"), sc.salto_nascosto), (("roll",), roll_2),
                         (("barre_fuori_sessione_escluse",), sc.bordo_nascosto)):
        def la_voce(r):
            m = r.misure
            for k in voce:
                m = m[k]
            return [v for v in m if v["ts_utc"] == _ts_iso(quando)]
        (esatto,) = la_voce(esegui(sc, con_istante(PAR, quando)))
        (dopo,) = la_voce(esegui(sc, con_istante(PAR, quando + NS_MIN)))
        assert esatto.get("prezzi_oscurati") is True, voce
        assert "prezzi_oscurati" not in dopo, voce


def test_un_mese_con_la_sola_ultima_riga_esattamente_all_istante_si_oscura(cfg_es):
    """Il confine dei mesi dello step 3: ottobre si oscura se la sua ultima riga cade esattamente all'istante."""
    c, _ctrl = costi_3(cfg_es, tabella_costi_sintetica(), None)
    mesi = c.sessione.astype("datetime64[M]")
    ultima_ottobre = int(c.ts[mesi == np.datetime64("2024-10", "M")].max())
    esatto = S3.misure_costi(c, ultima_ottobre)["per_mese"]
    dopo = S3.misure_costi(c, ultima_ottobre + NS_MIN)["per_mese"]
    assert esatto["2024-10"].get("prezzi_oscurati") is True and esatto["2024-10"]["giro_bps_mediana"] is None
    assert "prezzi_oscurati" not in dopo["2024-10"] and dopo["2024-10"]["giro_bps_mediana"] > 0
    assert "prezzi_oscurati" not in esatto["2024-09"]


# ================================================================================================ step 1: misure su disco
def test_su_disco_dei_salti_dall_istante_restano_solo_i_conteggi(sc):
    """Decisione della sessione sulla revisione R3: in memoria (proposta delle eccezioni, D3.1) il salto nascosto ha il
    suo tempo; nelle misure per il disco no, solo i conteggi. Le voci di prima sono identiche; senza oscuramento le misure
    sono le stesse, intere."""
    ref, mezzo = esegui(sc), esegui(sc, con_istante(PAR, sc.oscura))
    assert S1.misure_per_il_disco(ref.misure) is ref.misure                    # niente oscuramento: com'era
    disco = S1.misure_per_il_disco(mezzo.misure)
    nascosto = mezzo.misure["salti"]["oltre_soglia"][1]
    assert nascosto["ts_utc"] == _ts_iso(sc.salto_nascosto)                    # in memoria il tempo c'è (D3.1)
    assert disco["salti"]["oltre_soglia"] == mezzo.misure["salti"]["oltre_soglia"][:1]
    assert disco["salti"]["oltre_soglia_dal_istante"] == {"numero": 1, "spiegati": 1, "non_spiegati": 0,
                                                          "contigui": int(nascosto["contiguo"]),
                                                          "dopo_una_chiusura": int(nascosto["dopo_una_chiusura"])}
    assert {k: v for k, v in disco.items() if k != "salti"} == {k: v for k, v in mezzo.misure.items() if k != "salti"}
    testo = json.dumps(disco, default=str)
    assert _ts_iso(sc.salto_nascosto) not in testo and _ts_iso(sc.salto_visibile) in testo
    assert mezzo.misure["salti"]["oltre_soglia"][1]["ts_utc"] == _ts_iso(sc.salto_nascosto)   # la memoria non cambia


def test_esegui_scrive_nel_manifesto_le_misure_per_il_disco(sc, monkeypatch, tmp_path):
    """Il manifesto dello step 1 non porta il tempo del salto oltre soglia dall'istante in poi (nemmeno da un'altra
    parte del file), e porta il conteggio."""
    vera = carica("GC")
    ing = S1.Ingressi(cfg=vera, par=con_istante(PAR, sc.oscura), cal=sc.c, d0=sc.d0, d1=sc.d1, barre=sc.b, quote=sc.q,
                      ricerca=sc.k, negoziato=sc.neg, codici=CODICI, spec_ricerca=SPEC, spec_negoziato=SPEC,
                      eccezioni=sc.ecc, anticipi={"15": 94}, fonti=[], taglio=2**62, seconda=None)
    monkeypatch.setattr(S1, "prepara", lambda asset, d0, d1: ing)
    monkeypatch.setattr(S1, "versione_codice", lambda: {"commit": "c" * 40, "albero_pulito": True, "modifiche": []})
    monkeypatch.setattr(S1, "cartella_uscite", lambda *a, **k: tmp_path / "uscite")
    cartella = S1.esegui("GC", sc.d0, sc.d1, prova=True)
    testo = (cartella / "manifest.json").read_text(encoding="utf-8")
    man = json.loads(testo)
    assert man["misure"]["salti"]["oltre_soglia_dal_istante"]["numero"] == 1
    assert len(man["misure"]["salti"]["oltre_soglia"]) == 1
    iso = _ts_iso(sc.salto_nascosto)
    assert iso not in testo and iso.replace(" ", "T") not in testo


# ================================================================================================ minuto di sessione
def gruppo_con_regime(speciali: dict | None = None, copertura=(("2026-01-01", "2027-12-31"),), regimi=None) -> Calendario:
    """Calendario sintetico con un regime continuo (orari di pausa e di manutenzione INVENTATI: contano le regole)."""
    regime = {"dal": "2026-05-29 16:00", "tipo": "continuo", "cambio_data": "16:00",
              "pause_giornaliere": [{"giorni": [0, 1, 2, 3, 4], "inizio": "16:00", "fine": "17:00"}],
              "manutenzioni": [{"giorno_settimana": 5, "inizio": "12:00", "fine": "14:00"}],
              "fonte": "sintetica: orari inventati per i test, non CME"}
    gruppo = {"copertura": [{"da": a, "a": b, "nota": "prova"} for a, b in copertura], "speciali": speciali or {},
              "pause_programmate": [], "festivi_completi": False, "regimi": [regime] if regimi is None else regimi}
    return Calendario.da_config(Nodo({"fuso": "America/Chicago", "apertura": "17:00", "chiusura": "16:00",
                                      "giorni_di_negoziazione": [0, 1, 2, 3, 4], "gruppi": {"g": gruppo}},
                                     "sintetico.json"), "g")


def corsa_regime(c: Calendario, d0: dt.date, d1: dt.date):
    """``calcola`` su tutti i minuti aperti delle sessioni d0…d1 di un calendario sintetico."""
    E, _lab, _att = c.griglia(d0, d1)
    b = barre_da_minuti(E, np.full(E.size, 7))
    q = quote_ogni_minuto(int(E[0]) - 10 * NS_MIN, int(E[-1]) + NS_MIN)
    return calcola(b, q, c, d0, d1, continuo_fisso(("2026-01-01", "2028-01-01", 7)), continuo_fisso(("2026-01-01", "2028-01-01", 9)),
                   {7: "XZ6"}, SPEC, SPEC, Eccezioni(frozenset(), frozenset(), {}), PAR, None)


NOME_VECCHIO = "minuto di sessione nell'intervallo 0-1439"


@pytest.mark.parametrize("d0, d1", [(dt.date(2026, 5, 29), dt.date(2026, 6, 3)),          # l'inizio del regime
                                    (dt.date(2026, 10, 30), dt.date(2026, 11, 3)),        # il cambio d'ora di novembre
                                    (dt.date(2027, 3, 12), dt.date(2027, 3, 16))])        # il cambio d'ora di marzo
def test_sotto_il_regime_il_minuto_di_sessione_arriva_alla_durata_della_sessione(d0, d1):
    c = gruppo_con_regime()
    r = corsa_regime(c, d0, d1)
    controllo = [x for x in r.controlli if x["controllo"].startswith(NOME_VECCHIO)]
    assert len(controllo) == 1 and controllo[0]["esito"] == "passa" and "regime continuo" in controllo[0]["controllo"]
    assert "durata massima di una sessione 4320 minuti" in controllo[0]["dettaglio"]
    mins, sess = colonna(r, "min_sessione"), colonna(r, "sessione")
    assert r.minuto.schema.field("min_sessione").type == pa.int16() and mins.dtype == np.int16
    giorni = [d0 + dt.timedelta(days=k) for k in range((d1 - d0).days + 1)]
    lunedi = next(g for g in giorni if g.weekday() == 0)
    martedi = next(g for g in giorni if g.weekday() == 1)
    lun, mar = sess == np.datetime64(lunedi, "D"), sess == np.datetime64(martedi, "D")
    # il lunedì: dal venerdì alle 16:00 al lunedì alle 16:00 sull'orologio da parete, anche nel weekend del cambio d'ora;
    # il primo minuto aperto è alle 17:00 del venerdì (la pausa delle 16:00 dura un'ora)
    assert lun.any() and int(mins[lun].max()) == 4319 and int(mins[lun].min()) == 60
    assert mar.any() and int(mins[mar].max()) == 1439 and int(mins[mar].min()) == 60      # il martedì dura un giorno solo
    assert (mins >= 0).all() and int(mins.max()) == 4319


def test_dopo_un_festivo_la_sessione_dura_ancora_di_piu():
    festivo = {"intervalli": [], "festivo": True, "fonte": "sintetica", "nota": "prova"}
    c = gruppo_con_regime(speciali={"2026-06-01": festivo})                                # il lunedì è chiuso
    r = corsa_regime(c, dt.date(2026, 5, 29), dt.date(2026, 6, 3))
    mins, sess = colonna(r, "min_sessione"), colonna(r, "sessione")
    assert dt.date(2026, 6, 1) not in {pd.Timestamp(x).date() for x in sess}              # nessuna sessione il lunedì
    mar = sess == np.datetime64("2026-06-02", "D")
    assert int(mins[mar].max()) == 5759                                                  # venerdì 16:00 → martedì 16:00 = 96 ore
    assert "durata massima di una sessione 5760 minuti" in [x for x in r.controlli if "regime" in x["controllo"]][0]["dettaglio"]


def test_prima_del_regime_o_senza_regime_il_controllo_e_quello_di_sempre_con_lo_stesso_nome():
    prima = corsa_regime(gruppo_con_regime(), dt.date(2026, 3, 2), dt.date(2026, 3, 6))
    senza = corsa_regime(gruppo_con_regime(regimi=[]), dt.date(2026, 5, 29), dt.date(2026, 6, 3))
    for r in (prima, senza):
        x = [x for x in r.controlli if "minuto di sessione" in x["controllo"]]
        assert len(x) == 1 and x[0]["controllo"] == NOME_VECCHIO and x[0]["dettaglio"].startswith("min ")
        assert "regime" not in x[0]["dettaglio"] and int(colonna(r, "min_sessione").max()) < 1440
    assert prima.minuto.num_rows > 5000 and senza.minuto.num_rows > 5000
    assert cal().regimi == () and len(gruppo_con_regime().regimi) == 1 and gruppo_con_regime(regimi=[]).regimi == ()


def test_un_minuto_oltre_la_durata_della_sessione_ferma_lo_step(monkeypatch):
    """Rete di sicurezza: la griglia del calendario non dà minuti fuori sessione, quindi per vederla scattare si sposta
    l'orologio locale di un giorno (i minuti di sessione crescono di 1 440, la durata della sessione no)."""
    originale = Calendario.locali
    monkeypatch.setattr(Calendario, "locali", lambda self, ts: originale(self, ts) + np.timedelta64(1, "D"))
    with pytest.raises(ControlloFallito, match=r"minuto di sessione nell'intervallo 0-1439 \(sotto un regime continuo"):
        corsa_regime(gruppo_con_regime(), dt.date(2026, 6, 2), dt.date(2026, 6, 3))      # martedì e mercoledì: durano 1 440 minuti
    with pytest.raises(ControlloFallito, match=r"intervallo 0-1439: min 1440, max 2819"):          # senza regime il controllo di sempre
        corsa_regime(gruppo_con_regime(regimi=[]), dt.date(2026, 6, 2), dt.date(2026, 6, 3))


def test_min_sessione_resta_int16_una_sessione_piu_lunga_di_32767_minuti_ferma_lo_step():
    chiusi = {(dt.date(2026, 6, 8) + dt.timedelta(days=k)).isoformat(): {"intervalli": [], "festivo": True,
                                                                         "fonte": "sintetica", "nota": "prova"}
              for k in range(19) if (dt.date(2026, 6, 8) + dt.timedelta(days=k)).weekday() < 5}   # 15 giorni lavorativi di fila
    c = gruppo_con_regime(speciali=chiusi)
    with pytest.raises(ControlloFallito, match="int16") as e:                            # venerdì 5/6 16:00 → lunedì 29/6 16:00
        corsa_regime(c, dt.date(2026, 6, 29), dt.date(2026, 6, 29))
    assert "durata massima di una sessione 34560 minuti" in str(e.value)


# ================================================================================================ step 3
@pytest.fixture(scope="module")
def cfg_es() -> Config:
    return carica("ES")


D0_3, D1_3 = dt.date(2024, 9, 23), dt.date(2024, 11, 29)
RIGHE_SESSIONE = 240
ISTANTE_3 = ns("2024-11-01T00:00:00+00:00")        # le righe di novembre sono «periodo di conferma»
SALTO_3 = ns("2024-11-05T00:00:00+00:00")          # da qui il livello dei prezzi sale (la tariffa in bps esce dall'intervallo)


def tabella_costi_sintetica(sale_dal: int | None = None) -> pa.Table:
    """Le colonne dello step 1 che legge ``costi_finestra``, per un mercato sintetico con la config di ES (il contratto
    negoziato segue il contratto di ricerca, quote di un tick al prezzo di ricerca). Con ``sale_dal`` i prezzi, di ricerca e
    di quota insieme, salgono di 3 500 punti da quell'istante."""
    rng = np.random.default_rng(3)
    giorni = [g.date() for g in pd.bdate_range(D0_3, D1_3)]
    ts = np.concatenate([(pd.Timestamp(g, tz="UTC") + pd.Timedelta(hours=14, minutes=30)).value
                         + np.arange(RIGHE_SESSIONE, dtype=np.int64) * NS_MIN for g in giorni])
    sess = np.repeat(np.array(giorni, dtype="datetime64[D]"), RIGHE_SESSIONE)
    n = ts.size
    close = np.round((5500.0 + np.cumsum(rng.choice([-0.5, -0.25, 0.0, 0.25, 0.5], size=n))) * 4) / 4
    if sale_dal is not None:
        close = close + np.where(ts >= sale_dal, 3500.0, 0.0)
    codici = np.full(n, "ESZ4", dtype=object)            # un solo contratto di ricerca: le quote sono tutte dello stesso
    ok = np.ones(n, bool)
    return pa.table({
        "ts": pa.array(ts, pa.int64()).cast(pa.timestamp("ns", tz="UTC")), "close": close,
        "contratto": pa.array(codici, pa.string()).dictionary_encode(), "sessione": pa.array(sess, pa.date32()),
        "q_bid": close - 0.25, "q_ask": close, "q_instrument_id": np.full(n, 9, np.int64), "q_ok_ordine": ok,
        "q_ok_griglia": ok, "q_ok_banda": ok, "q_ok_spread": ok, "q_ok_eta": ok,
        "q_contratto": pa.array([""] * n, pa.string()).dictionary_encode()})


def costi_3(cfg: Config, tab: pa.Table, oscura: int | None) -> tuple[S3.Costi, list[dict]]:
    controlli: list[dict] = []
    c = S3.costi_finestra(cfg, tab, K.tariffa(cfg, cfg.attivo["negoziato"]["voce_costi"]),
                          Calendario.da_config(cfg.calendario, cfg.attivo["calendario"]["gruppo"]), D0_3, D1_3,
                          T.taglio_ns(cfg.comune["taglio_utc"]), controlli, oscura)
    return c, controlli


def test_i_mesi_con_righe_dall_istante_non_stampano_le_mediane_dei_costi_in_bps(cfg_es):
    tab = tabella_costi_sintetica()
    c, _ctrl = costi_3(cfg_es, tab, None)
    ref = S3.misure_costi(c)                                                             # come oggi
    mis = S3.misure_costi(c, ISTANTE_3)
    assert ref["oscuramento"] is None
    mesi = list(ref["per_mese"])
    assert len(mesi) == 3                                                                # settembre, ottobre, novembre
    for m in mesi[:2]:                                                                   # settembre e ottobre: identici a prima
        assert mis["per_mese"][m] == ref["per_mese"][m] and "prezzi_oscurati" not in mis["per_mese"][m]
        assert ref["per_mese"][m]["giro_bps_mediana"] > 0
    for m in mesi[2:]:                                                                   # novembre: solo conteggi e motivi
        v, vera = mis["per_mese"][m], ref["per_mese"][m]
        assert v["prezzi_oscurati"] is True and vera["giro_bps_mediana"] > 0 and vera["con_costo"] > 4000
        assert v["mezzo_spread_bps_mediana"] is v["tariffa_lato_bps_mediana"] is v["giro_bps_mediana"] is None
        assert (v["righe"], v["con_costo"], v["motivi"]) == (vera["righe"], vera["con_costo"], vera["motivi"])
        assert list(v)[:-1] == list(vera)                                                # stesse chiavi, stesso ordine
    assert {k: x for k, x in mis.items() if k not in ("per_mese", "oscuramento")} == \
        {k: x for k, x in ref.items() if k not in ("per_mese", "oscuramento")}
    assert mis["oscuramento"] == {"dal_utc": _ts_iso(ISTANTE_3), "dal_ns": ISTANTE_3, "mesi_oscurati": mesi[2:],
                                  "righe_dal_istante": int(np.count_nonzero(c.ts >= ISTANTE_3))}
    testo = json.dumps(mis, default=str)
    for chiave in ("giro_bps_mediana", "tariffa_lato_bps_mediana", "mezzo_spread_bps_mediana"):
        assert repr(ref["per_mese"][mesi[2]][chiave]) not in testo, chiave               # il controllo del controllo:
        assert repr(ref["per_mese"][mesi[0]][chiave]) in testo, chiave                   # quelli di settembre ci sono
    # istante oltre l'ultima riga: niente da oscurare, le misure sono quelle di prima più la voce nuova
    lontano = S3.misure_costi(c, ns("2099-01-01T00:00:00+00:00"))
    assert lontano["per_mese"] == ref["per_mese"] and lontano["oscuramento"]["mesi_oscurati"] == []


def test_il_controllo_sull_intervallo_della_tariffa_ferma_lo_step_ma_non_stampa_minimo_e_massimo_dopo_l_istante(cfg_es):
    """Dal 5/11 i prezzi (e le quote) salgono a ~9 000 punti: la tariffa MES in bps scende sotto il minimo atteso di
    COSTI_IBKR (0,14457) e il controllo ferma lo step, come oggi; ma il messaggio non dice a che prezzo."""
    tab = tabella_costi_sintetica(sale_dal=SALTO_3)
    ts = tab.column("ts").cast(pa.int64()).to_numpy()
    with pytest.raises(S3.ControlloFallito3, match="tariffa per lato nell'intervallo atteso") as vecchio:
        costi_3(cfg_es, tab, None)
    assert re.search(r"min 0\.13\d*, max 0\.2\d*$", str(vecchio.value))                 # oggi: minimo e massimo nel messaggio
    with pytest.raises(S3.ControlloFallito3, match="tariffa per lato nell'intervallo atteso") as nuovo:
        costi_3(cfg_es, tab, ISTANTE_3)
    m = str(nuovo.value).split("] bps: ", 1)[1]                                          # il dettaglio, senza il nome del controllo
    prima = re.search(r"min (0\.\d+), max (0\.\d+) sulle righe prima di ", m)         # minimo e massimo delle sole righe di prima
    assert prima and 0.2 < float(prima.group(1)) <= float(prima.group(2)) < 0.25
    n_dopo, n_fuori = int(np.count_nonzero(ts >= ISTANTE_3)), int(np.count_nonzero(ts >= SALTO_3))
    assert f"dal {_ts_iso(ISTANTE_3)}: {n_dopo} righe con quota usabile, {n_fuori} fuori intervallo " \
           "(minimo e massimo non stampati)" in m
    assert "0.13" not in m and "0.14" not in m                                           # niente del periodo nuovo
    assert "sotto" not in m and "sopra" not in m                                         # né da che parte è il prezzo
    # istante dopo l'ultima riga: il messaggio è quello di oggi
    with pytest.raises(S3.ControlloFallito3) as lontano:
        costi_3(cfg_es, tab, ns("2099-01-01T00:00:00+00:00"))
    assert str(lontano.value) == str(vecchio.value)


def test_dettaglio_della_tariffa_senza_righe_oscurate_e_il_testo_di_sempre():
    bps = np.array([0.2, 0.3, 0.25])
    ts = np.array([10, 20, 30], np.int64)
    dentro = np.ones(3, bool)
    assert S3._dettaglio_tariffa(bps, ts, dentro, None) == "min 0.2, max 0.3"
    assert S3._dettaglio_tariffa(bps, ts, dentro, 31) == "min 0.2, max 0.3"               # istante dopo l'ultima riga
    assert S3._dettaglio_tariffa(bps[:0], ts[:0], dentro[:0], 5) == "min None, max None"
    misto = S3._dettaglio_tariffa(bps, ts, np.array([True, False, False]), 20)
    assert misto.startswith("min 0.2, max 0.2 sulle righe prima di ") and "2 righe con quota usabile, 2 fuori intervallo" in misto
    assert "0.3" not in misto and "0.25" not in misto


def test_esegui_si_ferma_senza_la_chiave_prima_di_leggere_un_dato_e_passa_l_istante_ai_calcoli(monkeypatch, tmp_path, cfg_es):
    letti = []
    monkeypatch.setattr(S3, "versione_codice", lambda: letti.append("codice") or pytest.fail("è partito"))
    monkeypatch.setattr(S3, "prepara", lambda *a, **k: letti.append("prepara") or pytest.fail("ha letto un dato"))

    def cfg_con(oscura) -> Config:
        dc = copy.deepcopy(cfg_es.comune.dati)
        dc["prep"]["controlli_fino_a"] = "2099-01-01T00:00:00+00:00"
        dc["radice_uscite"] = str(tmp_path)
        if oscura is ASSENTE:
            dc.pop("conferma", None)
        else:
            dc["conferma"] = {"oscura_prezzi_dal": oscura}
        return dataclasses.replace(cfg_es, comune=Nodo(dc, cfg_es.comune.percorso))

    for oscura, messaggio in ((ASSENTE, "«conferma» assente"), ("2030-01-01T00:00:00+00:00", "dopo il taglio"),
                              ("2025-09-28", "oscura_prezzi_dal")):
        cfg = cfg_con(oscura)
        monkeypatch.setattr(S3, "carica", lambda asset, cfg=cfg: cfg)
        with pytest.raises(ConfigError, match=messaggio):
            S3.esegui("ES", D0_3, D1_3, "1111111", "2222222", "2024-11", True)
    assert letti == [] and list(tmp_path.iterdir()) == []                                 # nessun dato letto, nessun file scritto
    # con la chiave, l'istante arriva a ``calcola_da``: lo si cattura e si ferma lì
    cfg = cfg_con("2025-09-27T22:00:00+00:00")
    catturato = {}

    def finto_calcola_da(ing, oscura_dal_ns=None):
        catturato["oscura"] = oscura_dal_ns
        raise RuntimeError("fermo qui")

    monkeypatch.setattr(S3, "carica", lambda asset: cfg)
    monkeypatch.setattr(S3, "versione_codice", lambda: {"albero_pulito": True, "commit": "0" * 40, "modifiche": []})
    monkeypatch.setattr(S3, "prepara", lambda *a, **k: types.SimpleNamespace(cfg=cfg))
    monkeypatch.setattr(S3, "calcola_da", finto_calcola_da)
    with pytest.raises(RuntimeError, match="fermo qui"):
        S3.esegui("ES", D0_3, D1_3, "1111111", "2222222", "2024-11", True)
    assert catturato["oscura"] == ns("2025-09-27T22:00:00+00:00")
