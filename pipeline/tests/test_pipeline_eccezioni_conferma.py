"""Test del periodo di conferma di pipeline/s01_dati/eccezioni.py (NOTA2 D3) su dati sintetici, file solo in tmp_path.

Nessun dato vero: un calendario di Chicago sintetico (17:00-16:00, lunedì-venerdì), un minuto unico costruito a mano
con prezzi inventati, gli elenchi che lo step 1 consegna a ``proponi`` (salti, barre di bordo, sessioni fuori norma)
scritti a mano. L'istante del regime è sintetico (domenica 2024-10-20 00:00 UTC, sabato sera a Chicago, borsa
chiusa: come il 2025-09-28). Le impronte ``IMPRONTA_VECCHIO_*`` sono state prodotte dal codice di prima (il
``pipeline/s01_dati/eccezioni.py`` del commit db5698d9, che legge prezzi e contesto) sullo stesso scenario: provano che le
righe prima dell'istante restano uguali al bit.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow as pa
import pytest

from pipeline.s01_dati import eccezioni as EC
from pipeline.s01_dati import s1_2_continui as S1
from pipeline.comune.calendario import NS_MIN, Calendario
from pipeline.comune.config import ConfigError, Nodo

DAL = "2024-10-20T00:00:00+00:00"
TAGLIO = "2024-11-02T00:00:00+00:00"      # sintetico: dopo la fine della finestra
D0, D1 = dt.date(2024, 9, 23), dt.date(2024, 11, 1)
R = EC.Regole(minuti_dopo_l_evento=2, riapertura_entro_minuti=2, barre_prima=5, barre_dopo=10, quota_campione=0.10,
              minimo_campione=5, seme=1, k_salto=20.0)
VUOTO = 60
REGOLA_SCADENZA = {"regola": "ultima_sessione_entro_l_ultimo_venerdi_del_mese",
                   "fine_negoziazione": {"ora": "16:00", "fuso": "Europe/London"}, "ultima_barra_entro_minuti": 30,
                   "fonte": "sintetica", "decisione": "test"}
INTERRUZIONI = [
    {"id": "sospensione_sessione", "da": "2024-10-20T22:00:00+00:00", "a": "2024-10-21T21:00:00+00:00",
     "fonte": "https://esempio.test/avviso-1", "consultata": "2026-10-18", "descrizione": "sospensione di una sessione",
     "mercati": ["X"]},
    {"id": "ritardo_apertura", "da": "2024-10-28T22:00:00+00:00", "a": "2024-10-29T01:00:00+00:00",
     "fonte": "https://esempio.test/avviso-2", "consultata": "2026-10-18", "descrizione": "apertura in ritardo",
     "mercati": ["X"]},
    {"id": "arresto_breve", "da": "2024-10-30T14:00:00+00:00", "a": "2024-10-30T15:30:00+00:00",
     "fonte": "https://esempio.test/avviso-3", "consultata": "2026-10-18", "descrizione": "arresto di mezz'ora",
     "mercati": ["X"]},
]
# Impronte prodotte dal codice di prima (vedi la docstring del modulo) con questo stesso scenario:
# TUTTO = proposte intere della finestra col regime spento; SOLO = voci e campione della finestra che finisce prima
# dell'istante (la sezione di prima, estratta da sola).
IMPRONTA_VECCHIO_TUTTO = "f9a9bc3e54c2c22cab63a23c6c0cfc6d28e63a97e04c0a934521909f09b04261"
IMPRONTA_VECCHIO_SOLO = "ef3796ba7cf4102d2e1b2dc41d51a98967c21ee04b8a270ad9c8d032f2d99beb"


def ns(testo: str) -> int:
    """Istante UTC di un testo, in nanosecondi."""
    return int(pd.Timestamp(testo, tz="UTC").value)


def cal() -> Calendario:
    """Calendario sintetico tipo CME (17:00-16:00 di Chicago, lunedì-venerdì), coperto dal 2017 al 2025."""
    return Calendario(fuso=ZoneInfo("America/Chicago"), apertura=dt.time(17, 0), chiusura=dt.time(16, 0),
                      giorni=frozenset(range(5)), speciali={}, pause=(),
                      copertura=((dt.date(2017, 1, 1), dt.date(2025, 12, 31)),))


# ---------------------------------------------------------------------------------------------------------------------
# Scenario sintetico: la finestra 2024-09-23 → 2024-11-01 con sezione di prima (< DAL) e sezione di conferma (≥ DAL)
# ---------------------------------------------------------------------------------------------------------------------

EVENTI_VECCHI = ["2024-09-25 12:30", "2024-09-26 12:30", "2024-10-01 12:30", "2024-10-02 18:00", "2024-10-03 12:30",
                 "2024-10-04 12:30", "2024-10-09 18:00", "2024-10-10 12:30",
                 "2024-10-18 20:55"]    # l'ultimo: a 4 barre dalla fine del periodo di prima (le 20:59 di venerdì)
SENTINELLA = 4321.0                      # close delle prime righe dopo l'istante: se compare in una voce di prima, è una fuga
EVENTI_NUOVI = ["2024-10-22 18:00", "2024-10-24 12:30"]
# (istante, dopo_una_chiusura): i salti oltre soglia che lo step 1 elenca nella sezione di conferma
SALTI_NUOVI = [("2024-10-22 00:00", False),    # prima barra del contratto 3, a metà sessione: roll
               ("2024-10-22 18:00", False),    # minuto di un evento
               ("2024-10-23 15:07", False),    # niente
               ("2024-10-23 22:30", True),     # dopo la chiusura giornaliera ma lontano dalla riapertura
               ("2024-10-24 12:30", False),    # minuto di un evento, e il livello dopo non tiene
               ("2024-10-27 22:00", True),     # riapertura della domenica sera (e primo minuto di un contratto nuovo)
               ("2024-10-30 15:31", False),    # subito dopo la fine di un'interruzione dichiarata
               ("2024-10-30 15:33", False)]    # un minuto oltre la tolleranza
CAMPI_PREZZO = ("rendimento_su_scala", "range_su_scala", "open", "high", "low", "close", "volume", "close_precedente",
                "scala_bp")


def _inst(ts: np.ndarray) -> np.ndarray:
    """Contratto di ricerca: 1 fino al 29/09 22:00 UTC, 2 fino al 22/10 00:00, 3 fino al 27/10 22:00, 4 dopo."""
    return np.select([ts < ns("2024-09-29 22:00"), ts < ns("2024-10-22 00:00"), ts < ns("2024-10-27 22:00")],
                     [1, 2, 3], default=4).astype(np.int64)


def scenario(prezzi: float = 2500.0, ritocca: bool = False, veleno: bool = False) -> SimpleNamespace:
    """Minuto unico (tabella), elenchi dello step 1 e calendari degli eventi della finestra sintetica.

    ``prezzi`` sposta tutti i livelli; ``ritocca`` cambia in più rendimenti e ampiezze dei salti; ``veleno`` toglie
    ogni prezzo dalla sezione di conferma (close della tabella NaN, campi di prezzo dei salti nulli). La sezione di
    conferma non deve accorgersene."""
    c = cal()
    E, lab, _att = c.griglia(D0, D1)
    rng = np.random.default_rng(7)
    close = np.round(prezzi + np.cumsum(rng.normal(0, 0.3, E.size)), 1)
    sess_i = {g: np.flatnonzero(lab == np.datetime64(g, "D")) for g in sorted({x for x in lab.astype("datetime64[D]")})}

    def riga(testo: str) -> int:
        return int(np.searchsorted(E, ns(testo)))

    def sessione(testo: str) -> np.ndarray:
        return sess_i[np.datetime64(testo, "D")]

    vecchi = [(t, "tiene", False) for t in EVENTI_VECCHI] + [("2024-10-13 22:00", "tiene", True),
                                                              ("2024-10-08 15:07", "non_tiene", False)]
    for t, livello, _dc in vecchi:    # il close salta di 5; poi il livello tiene (resta su) o non tiene (torna)
        j = riga(t)
        close[j] = close[j - 1] + 5.0
        close[j + 1:j + 11] = close[j] + 0.1 if livello == "tiene" else close[j - 1] + 0.1
    for t, _dc in SALTI_NUOVI:         # prezzi riconoscibili (circa 9875): un decimale compare solo se un prezzo trapela
        j = riga(t)
        close[j] = prezzi * 3.95 + (j % 7) / 10
        close[j + 1:j + 11] = close[j - 1] + 0.1 if t == "2024-10-24 12:30" else close[j] + 0.1
    presente = np.ones(E.size, bool)
    fuori = {"2024-09-27": ("fine", ns("2024-09-27 14:58")),    # scadenza: ultima barra alle 14:58 UTC
             "2024-10-02": ("inizio", 168), "2024-10-25": ("fine", ns("2024-10-25 14:58")),
             "2024-10-29": ("inizio", 180), "2024-10-31": ("inizio", 120), "2024-10-21": ("vuota", 0)}
    for g, (come, v) in fuori.items():
        ix = sessione(g)
        if come == "fine":
            presente[ix[E[ix] > v]] = False
        elif come == "inizio":
            presente[ix[:v]] = False
        else:
            presente[ix] = False
    x_sessioni = []
    for g, (come, _v) in sorted(fuori.items()):
        ix = sessione(g)
        pv = ix[presente[ix]]
        if come == "vuota":
            x_sessioni.append({"sessione": g, "vuota": True, "spiegata": False})
        else:
            x_sessioni.append({"sessione": g, "vuoto_iniziale_min": int(pv[0] - ix[0]),
                               "vuoto_finale_min": int(ix[-1] - pv[-1]), "spiegata": False})
    x_sessioni.sort(key=lambda x: (x.get("vuota", False), x["sessione"]))
    close[np.flatnonzero(presente & (E >= ns(DAL)))[:6]] = SENTINELLA + np.arange(6)
    if veleno:
        close[E >= ns(DAL)] = np.nan
    ts, inst = E[presente], _inst(E[presente])
    roll = np.zeros(ts.size, bool)
    roll[1:] = inst[1:] != inst[:-1]
    tab = pa.table({"ts": pa.array(ts.astype("datetime64[ns]"), pa.timestamp("ns", tz="UTC")),
                    "close": pa.array(close[presente], pa.float64()), "riempito": pa.array(np.zeros(ts.size, bool)),
                    "sessione": pa.array(lab[presente].astype("datetime64[D]"), pa.date32()),
                    "instrument_id": pa.array(inst, pa.int64()), "roll": pa.array(roll)})

    def salto(testo: str, dopo_chiusura: bool) -> dict:
        j = riga(testo)
        s = {"ts_utc": str(pd.Timestamp(testo, tz="UTC")), "rendimento_su_scala": 12.0 if ritocca else 30.0,
             "range_su_scala": 31.5, "open": float(close[j - 1]), "high": float(close[j] + 0.2),
             "low": float(close[j - 1] - 0.1), "close": float(close[j]), "volume": 1234,
             "close_precedente": float(close[j - 1]), "scala_bp": 0.9 if ritocca else 0.4, "contiguo": True,
             "dopo_una_chiusura": dopo_chiusura, "spiegato": False}
        if veleno and ns(testo) >= ns(DAL):
            s.update({k: None for k in CAMPI_PREZZO})
        return s
    salti = [salto(t, dc) for t, _l, dc in vecchi] + [salto(t, dc) for t, dc in SALTI_NUOVI]
    barre = [{"ts_utc": "2024-10-11 21:00:00+00:00", "posizione": "al_minuto_di_chiusura", "volume": 3,
              "open": float(prezzi + 1.1), "close": float(prezzi + 1.2), "sigillata": False},
             {"ts_utc": "2024-10-25 21:00:00+00:00", "posizione": "al_minuto_di_chiusura", "volume": 4,
              "open": float(prezzi * 3.95 + 0.5), "close": float(prezzi * 3.95 + 0.6), "sigillata": False},
             {"ts_utc": "2024-10-27 21:59:00+00:00", "posizione": "al_minuto_prima_della_riapertura", "volume": 2,
              "open": float(prezzi * 3.95 + 0.7), "close": float(prezzi * 3.95 + 0.8), "sigillata": False}]
    if veleno:
        for b in barre[1:]:
            b.update(volume=None, open=None, close=None)
    eventi = [EC.CalendarioEventi(nome="macro", file="calendari/cpi.csv", sha256="a" * 64,
                                  tempi=np.array(sorted(ns(t) for t in EVENTI_VECCHI + EVENTI_NUOVI), np.int64))]
    misure = {"salti": {"oltre_soglia": salti}, "barre_fuori_sessione_escluse": barre,
              "sessioni": {"fuori_norma": x_sessioni}}
    return SimpleNamespace(tab=tab, misure=misure, eventi=eventi)


def solo_vecchio(dati: SimpleNamespace) -> SimpleNamespace:
    """Lo stesso scenario senza le righe dalla sezione di conferma: la finestra che finisce prima dell'istante, come
    l'avrebbe vista il codice di prima (minuto unico tagliato, nessun elenco dopo)."""
    dal = ns(DAL)
    m = dati.misure
    ts = dati.tab.column("ts").cast(pa.int64()).to_numpy()
    return SimpleNamespace(tab=dati.tab.slice(0, int(np.searchsorted(ts, dal))), eventi=dati.eventi, misure={
        "salti": {"oltre_soglia": [s for s in m["salti"]["oltre_soglia"] if int(pd.Timestamp(s["ts_utc"]).value) < dal]},
        "barre_fuori_sessione_escluse": [b for b in m["barre_fuori_sessione_escluse"]
                                         if int(pd.Timestamp(b["ts_utc"]).value) < dal],
        "sessioni": {"fuori_norma": [x for x in m["sessioni"]["fuori_norma"] if x["sessione"] < "2024-10-20"]}})


def comune_sintetico(dal: str | None, interruzioni: list | None, oscura: str | None = None) -> dict:
    """``comune.json`` sintetico: il blocco delle eccezioni, il taglio e l'oscuramento dei prezzi degli step 1 e 3
    (che di norma vale lo stesso istante del regime, o il taglio se il regime è spento). ``dal="assente"`` e
    ``interruzioni=None`` lasciano assente la chiave."""
    blocco = {"minuti_dopo_l_evento": 2, "riapertura_entro_minuti": 2, "barre_di_contesto": {"prima": 5, "dopo": 10},
              "campione": {"quota": 0.1, "minimo": 5, "seme": 1}}
    if dal != "assente":
        blocco["solo_tempi_dal"] = dal
    if interruzioni is not None:
        blocco["interruzioni_dichiarate"] = interruzioni
    return {"eccezioni_proposte": blocco, "taglio_utc": TAGLIO,
            "input": {"eventi": {"tappo_min": 10080, "macro": [{"file": "calendari/cpi.csv"}]}},
            "conferma": {"oscura_prezzi_dal": oscura or (dal if dal not in (None, "assente") else TAGLIO)}}


def asset_sintetico() -> dict:
    """``asset/X.json`` sintetico: il calendario (gruppo «g», file letto con ``Calendario.da_config`` simulato) e la
    regola di scadenza."""
    return {"asset": "X", "calendario": {"file": "calendario/cal.json", "gruppo": "g"}, "eccezioni": "eccezioni/X.json",
            "ricerca": {"scadenze_nel_continuo": REGOLA_SCADENZA}}


def configurazione(dal: str | None, interruzioni: list | None, oscura: str | None = None,
                   file_letti: dict | None = None) -> SimpleNamespace:
    """Config sintetica come la leggono ``carica`` e ``S1.prepara``; ``file_letti`` sono i file di una cartella di
    config sintetica (``_cartella_config``), da cui le proposte prendono i ``config_sha256``."""
    return SimpleNamespace(
        comune=Nodo(comune_sintetico(dal, interruzioni, oscura), "comune.json"), file_letti=file_letti or {},
        calendario=None, attivo=Nodo(asset_sintetico(), "X.json"))


def predisponi(modulo, monkeypatch, tmp_path: Path, dati: SimpleNamespace, cfg: SimpleNamespace) -> None:
    """Sostituisce tutto ciò che leggerebbe dati veri con lo scenario sintetico (``proponi`` non apre nulla)."""
    ing = SimpleNamespace(cfg=cfg, cal=cal(), par=SimpleNamespace(salto_k_atr=20.0, vuoto_estremo_min=VUOTO),
                          eccezioni=S1.Eccezioni(frozenset(), frozenset(), {}))
    monkeypatch.setattr(modulo, "carica", lambda asset: cfg)
    monkeypatch.setattr(Calendario, "da_config", classmethod(lambda cls, nodo, gruppo: cal()))
    monkeypatch.setattr(modulo.S1, "prepara", lambda asset, da, a: ing)
    monkeypatch.setattr(modulo.S1, "calcola_da",
                        lambda i, raccogli=False: SimpleNamespace(minuto=dati.tab, misure=dati.misure))
    monkeypatch.setattr(modulo, "leggi_eventi", lambda c: dati.eventi)
    monkeypatch.setattr(modulo, "versione_codice", lambda: {"commit": "x", "albero_pulito": True})
    monkeypatch.setattr(modulo, "CARTELLA_PROPOSTE", tmp_path / "proposte")
    # gli asset con una config, contro cui ``proponi`` controlla i «mercati» delle interruzioni: X e Y sintetici
    noti = tmp_path / "config_asset_noti"
    (noti / "asset").mkdir(parents=True, exist_ok=True)
    for nome in ("X", "Y"):
        (noti / "asset" / f"{nome}.json").write_text(json.dumps({"asset": nome}), encoding="utf-8")
    monkeypatch.setattr(modulo, "CARTELLA_CONFIG", noti)


def esegui(modulo, monkeypatch, tmp_path: Path, dati: SimpleNamespace, dal: str | None = None,
           interruzioni: list | None = None, file_letti: dict | None = None) -> dict:
    """Lancia ``modulo.proponi`` su dati sintetici e restituisce le proposte lette dal file."""
    predisponi(modulo, monkeypatch, tmp_path, dati,
               configurazione(dal, [] if interruzioni is None else interruzioni, file_letti=file_letti))
    return json.loads(modulo.proponi("X", D0, D1).read_text(encoding="utf-8"))


def impronta(oggetto: object) -> str:
    """sha256 della forma canonica di un oggetto JSON."""
    return hashlib.sha256(json.dumps(oggetto, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def parte_stabile(p: dict) -> dict:
    """Le proposte senza ciò che cambia a ogni corsa o con la config (data, codice, sha delle config)."""
    return {k: p[k] for k in ("asset", "finestra", "calcolo_da", "ignora_sigillate", "regole", "conteggi", "campione",
                              "regola", "voci")}


def voci_nuove(p: dict) -> list[dict]:
    """Le voci del periodo di conferma di una proposta."""
    return [v for v in p["voci"] if v.get("senza_prezzi")]


def voci_vecchie(p: dict) -> list[dict]:
    """Le voci di prima di una proposta."""
    return [v for v in p["voci"] if not v.get("senza_prezzi")]


def ha_un_decimale(testo: str) -> bool:
    """Vero se nel testo c'è un numero con la virgola mobile (un prezzo o un rendimento): tempi, sha e conteggi no."""
    return re.search(r"\d\.\d", testo) is not None


# ---------------------------------------------------------------------------------------------------------------------
# Config: due chiavi obbligatorie
# ---------------------------------------------------------------------------------------------------------------------

def test_il_testo_fisso_e_quello_della_nota():
    atteso = ("Periodo di conferma: anomalia sigillata senza lettura di prezzi (nota del 18/10/2026, B6 e NOTA2 D3); "
              "dati non modificati.")
    assert EC.TESTO_NON_CLASSIFICATA_CONFERMA == atteso
    assert len(atteso) == 122 >= EC.MINIMO_SPIEGAZIONE_CONFERMA == 80
    assert EC.NON_CLASSIFICATA_CONFERMA == "non_classificata_conferma"


def test_le_chiavi_nuove_sono_obbligatorie_e_senza_ripiego():
    with pytest.raises(ConfigError, match="solo_tempi_dal"):
        EC.RegimeSenzaPrezzi.da_config(configurazione("assente", []))
    with pytest.raises(ConfigError, match="interruzioni_dichiarate"):
        EC.RegimeSenzaPrezzi.da_config(configurazione(None, None))
    with pytest.raises(ConfigError, match="interruzioni_dichiarate"):
        EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, "nessuna"))     # non è un elenco


def test_proponi_senza_le_chiavi_nuove_si_ferma_prima_di_leggere_dati(monkeypatch, tmp_path):
    predisponi(EC, monkeypatch, tmp_path, scenario(), configurazione("assente", []))

    def letto(asset, da, a):
        raise AssertionError("i dati non si leggono con la config incompleta")
    monkeypatch.setattr(EC.S1, "prepara", letto)
    with pytest.raises(ConfigError, match="solo_tempi_dal"):
        EC.proponi("X", D0, D1)


def test_il_regime_e_l_oscuramento_dei_prezzi_di_manifest_sono_lo_stesso_istante():
    """Il regime delle eccezioni e ``conferma.oscura_prezzi_dal`` (step 1 e 3) non possono divergere."""
    def comune(dal, oscura=None, interruzioni=None):
        cfg = configurazione(dal, [] if interruzioni is None else interruzioni, oscura)
        return EC.RegimeSenzaPrezzi.da_config(cfg), cfg.comune
    EC.verifica_oscuramento_coerente(*comune(DAL))                     # acceso: stesso istante
    EC.verifica_oscuramento_coerente(*comune(None))                    # spento: l'oscuramento vale il taglio
    EC.verifica_oscuramento_coerente(*comune(TAGLIO, interruzioni=[]))  # acceso al taglio: nessuna riga, coerente
    with pytest.raises(ConfigError, match="lo stesso istante"):
        EC.verifica_oscuramento_coerente(*comune(DAL, oscura="2024-10-21T00:00:00+00:00"))
    with pytest.raises(ConfigError, match="lo stesso istante"):        # eccezioni spente ma i prezzi oscurati da DAL
        EC.verifica_oscuramento_coerente(*comune(None, oscura=DAL))
    with pytest.raises(ConfigError, match="lo stesso istante"):        # eccezioni accese ma nulla oscurato
        EC.verifica_oscuramento_coerente(*comune(DAL, oscura=TAGLIO))
    senza = configurazione(DAL, [])
    del senza.comune.dati["conferma"]
    with pytest.raises(ConfigError, match="conferma"):
        EC.verifica_oscuramento_coerente(EC.RegimeSenzaPrezzi.da_config(senza), senza.comune)


def test_proponi_con_istanti_diversi_si_ferma_prima_di_leggere_dati(monkeypatch, tmp_path):
    predisponi(EC, monkeypatch, tmp_path, scenario(), configurazione(DAL, [], oscura="2024-10-21T00:00:00+00:00"))

    def letto(asset, da, a):
        raise AssertionError("i dati non si leggono con le due date in disaccordo")
    monkeypatch.setattr(EC.S1, "prepara", letto)
    with pytest.raises(ConfigError, match="lo stesso istante"):
        EC.proponi("X", D0, D1)


def test_istante_nullo_spegne_il_regime_e_vuole_l_elenco_vuoto():
    assert EC.RegimeSenzaPrezzi.da_config(configurazione(None, [])) is None
    with pytest.raises(ConfigError, match="regime è spento"):
        EC.RegimeSenzaPrezzi.da_config(configurazione(None, INTERRUZIONI))


@pytest.mark.parametrize("istante", ["2024-10-20", "2024-10-20T00:00:00", "", "non è una data", 20241020])
def test_l_istante_vuole_il_fuso_esplicito(istante):
    with pytest.raises(ConfigError, match="solo_tempi_dal"):
        EC.RegimeSenzaPrezzi.da_config(configurazione(istante, []))


def test_una_interruzione_dichiarata_ha_tutti_i_campi_e_sta_nel_periodo():
    regime = EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, INTERRUZIONI))
    assert regime.dal_ns == ns("2024-10-20 00:00")
    assert [i.id for i in regime.interruzioni] == ["sospensione_sessione", "ritardo_apertura", "arresto_breve"]
    assert regime.interruzioni[2].da_ns == ns("2024-10-30 14:00")
    assert regime.interruzioni[2].consultata == dt.date(2026, 10, 18)
    base = INTERRUZIONI[2]
    for chiave in ("id", "da", "a", "fonte", "consultata", "descrizione", "mercati"):
        senza = {k: v for k, v in base.items() if k != chiave}
        with pytest.raises(ConfigError, match=chiave):
            EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, [senza]))
    for cattiva, parola in (({"fonte": " "}, "fonte"), ({"consultata": "ieri"}, "consultata"),
                            ({"da": "2024-10-30T14:00:00"}, "fuso"), ({"a": "2024-10-30T14:00:00+00:00"}, "cominciare"),
                            ({"da": "2024-10-19T23:00:00+00:00"}, "prima di"), ({"id": ""}, "id"),
                            ({"mercati": []}, "mercati"), ({"mercati": "X"}, "mercati"), ({"mercati": ["X", "X"]}, "mercati"),
                            ({"mercati": [" X"]}, "mercati"), ({"mercati": [""]}, "mercati")):
        with pytest.raises(ConfigError, match=parola):
            EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, [dict(base, **cattiva)]))
    with pytest.raises(ConfigError, match="ripetuto"):
        EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, [base, base]))


def test_la_sessione_del_confine_e_quella_dell_istante_sul_calendario():
    """Sabato sera a Chicago: l'etichetta è la domenica, e la prima sessione vera è quella del lunedì."""
    regime = EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, []))
    assert regime.sessione_dal(cal()) == dt.date(2024, 10, 20)
    # l'istante vero del 2025: sabato 27/09 sera a Chicago, e l'ultima sessione di scoperta (26/09) resta fuori
    vero = EC.RegimeSenzaPrezzi.da_config(configurazione("2025-09-28T00:00:00+00:00", []))
    assert vero.sessione_dal(cal()) == dt.date(2025, 9, 28) > dt.date(2025, 9, 26)


# ---------------------------------------------------------------------------------------------------------------------
# Classi dai soli tempi
# ---------------------------------------------------------------------------------------------------------------------

def _regime() -> EC.RegimeSenzaPrezzi:
    return EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, INTERRUZIONI))


EVENTI = [EC.CalendarioEventi(nome="macro", file="cpi.csv", sha256="b" * 64,
                              tempi=np.array([ns("2024-10-24 12:30")], np.int64))]
INIZI = np.array([ns("2024-10-27 22:00")], np.int64)
NESSUN_ROLL = np.empty(0, np.int64)


def test_salto_a_un_evento_anche_se_il_livello_non_tiene():
    """Nessun livello in ingresso: la classe viene dal tempo. Nella finestra dell'evento, non prima né oltre."""
    for minuto, attesa in (("12:30", "evento_macro"), ("12:32", "evento_macro"), ("12:33", EC.NON_CLASSIFICATA_CONFERMA),
                           ("12:29", EC.NON_CLASSIFICATA_CONFERMA)):
        classe, perche = EC.classe_salto_conferma(ns(f"2024-10-24 {minuto}"), False, EVENTI, INIZI, NESSUN_ROLL,
                                                  _regime(), R)
        assert classe == attesa, minuto
        if classe == "evento_macro":
            assert "cpi.csv" in perche and "bbbbbbbbbbbb" in perche and "2024-10-24 12:30 UTC" in perche


def _config_eventi() -> SimpleNamespace:
    """Config sintetica di ``leggi_eventi``: un solo calendario («occupazione») con un solo file."""
    return SimpleNamespace(comune=Nodo({"taglio_utc": "2026-10-17T00:00:00+00:00", "input": {
        "fonti": {"cot_calendari": {"cartella": "non-si-legge", "manifest": "m.json"}},
        "eventi": {"tappo_min": 10080, "occupazione": [{"file": "nfp.csv"}]}}}, "comune.json"))


def test_la_finestra_di_un_evento_e_solo_quella_delle_uscite_effettive(monkeypatch):
    """Un evento rinviato non è uscito alla data originaria (D5): lì un salto non ha classe; alla data nuova sì."""
    originaria, nuova = ns("2025-10-03 12:30"), ns("2025-11-20 13:30")
    annuncio = ns("2025-11-15 05:00")
    causale = esterni_causali([originaria, nuova], [esterni_senza("noto"), annuncio], [annuncio, esterni_senza("fine")])
    monkeypatch.setattr(EC.esterni, "leggi_eventi",
                        lambda fonte, voci, taglio: (causale, np.ones(2, bool), [SimpleNamespace(sha256="c" * 64)]))
    eventi = EC.leggi_eventi(_config_eventi())
    assert len(eventi) == 1 and eventi[0].nome == "occupazione" and eventi[0].file == "nfp.csv"
    assert eventi[0].tempi.tolist() == [nuova]
    assert isinstance(eventi[0].tempi, np.ndarray) and not isinstance(eventi[0].tempi, EC.esterni.TempiCausali)
    r = _regime()
    assert EC.classe_salto_conferma(originaria, False, eventi, INIZI, NESSUN_ROLL, r, R)[0] == \
        EC.NON_CLASSIFICATA_CONFERMA
    classe, perche = EC.classe_salto_conferma(nuova + NS_MIN, False, eventi, INIZI, NESSUN_ROLL, r, R)
    assert classe == "evento_occupazione" and "2025-11-20 13:30 UTC" in perche
    # un file senza i campi nuovi (tutti quelli di prima) resta com'è
    semplice = np.array([originaria, nuova], np.int64)
    monkeypatch.setattr(EC.esterni, "leggi_eventi",
                        lambda fonte, voci, taglio: (semplice, np.ones(2, bool), [SimpleNamespace(sha256="c" * 64)]))
    assert EC.leggi_eventi(_config_eventi())[0].tempi.tolist() == [originaria, nuova]


def esterni_causali(tempi: list[int], noto: list[int], fine: list[int]) -> np.ndarray:
    """Un calendario causale (D5) come lo restituisce ``esterni.leggi_eventi`` per un file con i campi nuovi."""
    return EC.esterni.TempiCausali(np.array(tempi, np.int64), np.array(noto, np.int64), np.array(fine, np.int64))


def esterni_senza(quale: str) -> int:
    """Il valore dei campi nuovi quando la cella è vuota."""
    return EC.esterni.SENZA_NOTO if quale == "noto" else EC.esterni.SENZA_FINE


def test_salto_a_una_riapertura_dopo_una_chiusura_dichiarata():
    r = _regime()
    assert EC.classe_salto_conferma(ns("2024-10-27 22:00"), True, EVENTI, INIZI, NESSUN_ROLL, r, R)[0] == "riapertura"
    assert EC.classe_salto_conferma(ns("2024-10-27 22:02"), True, EVENTI, INIZI, NESSUN_ROLL, r, R)[0] == "riapertura"
    classe, motivo = EC.classe_salto_conferma(ns("2024-10-27 22:05"), True, EVENTI, INIZI, NESSUN_ROLL, r, R)
    assert classe == EC.NON_CLASSIFICATA_CONFERMA and "lontano dalla riapertura" in motivo
    # senza una chiusura prima della barra non c'è riapertura, nemmeno nel primo minuto aperto
    assert EC.classe_salto_conferma(ns("2024-10-27 22:00"), False, EVENTI, INIZI, NESSUN_ROLL, r, R)[0] == \
        EC.NON_CLASSIFICATA_CONFERMA


def test_salto_in_un_arresto_dichiarato_o_subito_dopo():
    r = _regime()
    for istante, attesa in (("2024-10-30 13:59", EC.NON_CLASSIFICATA_CONFERMA), ("2024-10-30 14:00", EC.INTERRUZIONE),
                            ("2024-10-30 15:00", EC.INTERRUZIONE), ("2024-10-30 15:32", EC.INTERRUZIONE),
                            ("2024-10-30 15:33", EC.NON_CLASSIFICATA_CONFERMA)):
        classe, perche = EC.classe_salto_conferma(ns(istante), False, EVENTI, INIZI, NESSUN_ROLL, r, R)
        assert classe == attesa, istante
        if classe == EC.INTERRUZIONE:
            assert "arresto_breve" in perche and "https://esempio.test/avviso-3" in perche and "2026-10-18" in perche


def test_salto_al_roll_del_contratto_solo_sulla_prima_barra_del_contratto_nuovo():
    r = _regime()
    rolls = np.array([ns("2024-10-22 00:00"), ns("2024-11-01 00:00")], np.int64)
    classe, perche = EC.classe_salto_conferma(ns("2024-10-22 00:00"), False, EVENTI, INIZI, rolls, r, R)
    assert classe == EC.ROLL and "2024-10-22" in perche
    assert EC.classe_salto_conferma(ns("2024-10-22 00:01"), False, EVENTI, INIZI, rolls, r, R)[0] == \
        EC.NON_CLASSIFICATA_CONFERMA


def test_ordine_delle_classi_evento_interruzione_riapertura_roll():
    r = _regime()
    t = ns("2024-10-24 12:30")
    rolls = np.array([t], np.int64)
    ev = [EC.CalendarioEventi(nome="macro", file="cpi.csv", sha256="b" * 64, tempi=np.array([t], np.int64))]
    arresto = EC.RegimeSenzaPrezzi(dal_ns=r.dal_ns, interruzioni=(EC.Interruzione(
        id="x", da_ns=t - NS_MIN, a_ns=t + NS_MIN, fonte="f", consultata=dt.date(2026, 10, 18), descrizione="d",
        mercati=("X",)),))
    inizi = np.array([t], np.int64)
    assert EC.classe_salto_conferma(t, True, ev, inizi, rolls, arresto, R)[0] == "evento_macro"
    assert EC.classe_salto_conferma(t, True, [], inizi, rolls, arresto, R)[0] == EC.INTERRUZIONE
    assert EC.classe_salto_conferma(t, True, [], inizi, rolls, r, R)[0] == "riapertura"
    assert EC.classe_salto_conferma(t, False, [], inizi, rolls, r, R)[0] == EC.ROLL


SESSIONE_BUCA = {"sessione": "2024-10-29", "vuoto_iniziale_min": 180, "vuoto_finale_min": 0, "spiegata": False}


def _righe_sessione(g: str, primo: str, ultimo: str, nuovo: int = 2) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``sess``, ``ts``, ``inst`` con la sessione ``g`` dal primo all'ultimo minuto (UTC) e quella dopo su ``nuovo``."""
    ts = np.r_[np.arange(ns(primo), ns(ultimo) + NS_MIN, NS_MIN),
               np.arange(ns("2024-11-03 23:00"), ns("2024-11-03 23:10"), NS_MIN)]
    n1 = int(np.sum(ts <= ns(ultimo)))
    sess = np.r_[np.full(n1, np.datetime64(g, "D")), np.full(ts.size - n1, np.datetime64("2024-11-04", "D"))]
    inst = np.r_[np.full(n1, 1), np.full(ts.size - n1, nuovo)].astype(np.int64)
    return sess, ts.astype(np.int64), inst


def test_sessione_fuori_norma_per_la_scadenza_dichiarata_in_config():
    """La regola è quella di sempre (nessun prezzo): anche nel periodo di conferma la scadenza ha la sua classe."""
    x = {"sessione": "2024-10-25", "vuoto_iniziale_min": 0, "vuoto_finale_min": 360, "spiegata": False}
    sess, ts, inst = _righe_sessione("2024-10-25", "2024-10-24 22:00", "2024-10-25 14:58")
    classe, testo = EC.classe_sessione_conferma(x, Nodo(REGOLA_SCADENZA, "t"), cal(), sess, ts, inst, VUOTO, _regime(), R)
    assert classe == EC.SCADENZA and "contratto 1" in testo and "contratto 2" in testo
    v = EC.voce_sessione_conferma(x, classe, testo)
    EC.verifica_voce_senza_prezzi(v)
    assert v["spiegazione"].startswith(EC.PREFISSO_CONFERMA) and v["campione_da_leggere"] is False
    assert not ha_un_decimale(json.dumps(v))


def test_sessione_fuori_norma_in_un_arresto_dichiarato_e_no_se_il_vuoto_esce_dall_arresto():
    c, r = cal(), _regime()
    # la sessione del 29/10 comincia alle 22:00 UTC del 28/10; la prima barra arriva all'01:00 UTC: vuoto iniziale 180
    sess, ts, inst = _righe_sessione("2024-10-29", "2024-10-29 01:00", "2024-10-29 20:59")
    classe, testo = EC.classe_sessione_conferma(SESSIONE_BUCA, None, c, sess, ts, inst, VUOTO, r, R)
    assert classe == EC.INTERRUZIONE and "ritardo_apertura" in testo
    # la prima barra arriva alle 01:10: 10 minuti dopo la fine dell'arresto, oltre la tolleranza
    sess, ts, inst = _righe_sessione("2024-10-29", "2024-10-29 01:10", "2024-10-29 20:59")
    x = dict(SESSIONE_BUCA, vuoto_iniziale_min=190)
    classe, testo = EC.classe_sessione_conferma(x, None, c, sess, ts, inst, VUOTO, r, R)
    assert classe == EC.NON_CLASSIFICATA_CONFERMA
    v = EC.voce_sessione_conferma(x, classe, testo)
    assert v["spiegazione"] == EC.TESTO_NON_CLASSIFICATA_CONFERMA and "vuoto iniziale 190 minuti" in v["motivo"]
    EC.verifica_voce_senza_prezzi(v)
    # nessun arresto dichiarato per quella sessione
    sess, ts, inst = _righe_sessione("2024-10-31", "2024-10-31 00:00", "2024-10-31 20:59")
    x = {"sessione": "2024-10-31", "vuoto_iniziale_min": 120, "vuoto_finale_min": 0, "spiegata": False}
    assert EC.classe_sessione_conferma(x, None, c, sess, ts, inst, VUOTO, r, R)[0] == EC.NON_CLASSIFICATA_CONFERMA


def test_sessione_vuota_dentro_un_arresto_dichiarato():
    c, r = cal(), _regime()
    x = {"sessione": "2024-10-21", "vuota": True, "spiegata": False}
    sess, ts, inst = _righe_sessione("2024-10-22", "2024-10-22 00:00", "2024-10-22 20:59")
    classe, testo = EC.classe_sessione_conferma(x, None, c, sess, ts, inst, VUOTO, r, R)
    assert classe == EC.INTERRUZIONE and "sospensione_sessione" in testo
    v = EC.voce_sessione_conferma(x, classe, testo)
    EC.verifica_voce_senza_prezzi(v, _dichiarati())     # l'interruzione porta la sua fonte (una stringa di config)
    assert "sessione vuota" in v["motivo"]
    altra = EC.RegimeSenzaPrezzi(dal_ns=r.dal_ns, interruzioni=r.interruzioni[1:])
    assert EC.classe_sessione_conferma(x, None, c, sess, ts, inst, VUOTO, altra, R)[0] == EC.NON_CLASSIFICATA_CONFERMA


def test_un_vuoto_iniziale_e_uno_finale_vanno_spiegati_tutti_e_due():
    """Una sessione con due vuoti oltre la soglia: se uno solo cade in un arresto dichiarato, resta non classificata."""
    c, r = cal(), _regime()
    sess, ts, inst = _righe_sessione("2024-10-29", "2024-10-29 01:00", "2024-10-29 15:00")
    x = dict(SESSIONE_BUCA, vuoto_finale_min=360)
    assert EC.classe_sessione_conferma(x, None, c, sess, ts, inst, VUOTO, r, R)[0] == EC.NON_CLASSIFICATA_CONFERMA


def test_una_sessione_fuori_norma_senza_barre_nel_minuto_unico_e_un_errore():
    sess, ts, inst = _righe_sessione("2024-10-29", "2024-10-29 01:00", "2024-10-29 20:59")
    x = {"sessione": "2024-10-30", "vuoto_iniziale_min": 180, "vuoto_finale_min": 0, "spiegata": False}
    with pytest.raises(ConfigError, match="senza barre"):
        EC.classe_sessione_conferma(x, None, cal(), sess, ts, inst, VUOTO, _regime(), R)


# ---------------------------------------------------------------------------------------------------------------------
# Le voci: solo tempi, classe e motivo
# ---------------------------------------------------------------------------------------------------------------------

def test_le_voci_senza_prezzi_hanno_una_lista_chiusa_di_campi_e_nessun_numero():
    voci = [EC.voce_salto_conferma("2024-10-24 12:30:00+00:00", "evento_macro", "evento_macro: 2024-10-24 12:30 UTC, x"),
            EC.voce_salto_conferma("2024-10-23 15:07:00+00:00", EC.NON_CLASSIFICATA_CONFERMA, "nessun evento"),
            EC.voce_barra_conferma("2024-10-25 21:00:00+00:00", "al_minuto_di_chiusura"),
            EC.voce_sessione_conferma({"sessione": "2024-10-31", "vuoto_iniziale_min": 120, "vuoto_finale_min": 0},
                                      EC.NON_CLASSIFICATA_CONFERMA, "")]
    for v in voci:
        EC.verifica_voce_senza_prezzi(v)
        assert set(v) <= EC.CAMPI_VOCE_CONFERMA and all(isinstance(x, (str, bool)) for x in v.values())
        assert v["senza_prezzi"] is True and v["campione_da_leggere"] is False
        assert len(v["spiegazione"]) >= EC.MINIMO_SPIEGAZIONE_CONFERMA
    assert voci[1]["spiegazione"] == voci[3]["spiegazione"] == EC.TESTO_NON_CLASSIFICATA_CONFERMA
    assert voci[1]["classe"] == "non_classificata_conferma"
    assert voci[2]["posizione"] == "al_minuto_di_chiusura" and voci[2]["classe"] == "bordo_al_minuto_di_chiusura"


def test_verifica_voce_rifiuta_posizione_e_tipo_sconosciuti():
    barra = EC.voce_barra_conferma("2024-10-25 21:00:00+00:00", "altrove")
    with pytest.raises(ConfigError, match="minuto di bordo"):
        EC.verifica_voce_senza_prezzi(barra)
    with pytest.raises(ConfigError, match="tipo di voce"):
        EC.verifica_voce_senza_prezzi(dict(barra, tipo="altro"))
    with pytest.raises(ConfigError, match="senza"):
        EC.verifica_voce_senza_prezzi({k: v for k, v in barra.items() if k != "posizione"})


# ---------------------------------------------------------------------------------------------------------------------
# proponi su dati sintetici: periodo di conferma senza prezzi, righe di prima invariate al bit
# ---------------------------------------------------------------------------------------------------------------------

def test_proponi_con_il_regime_spento_e_il_codice_di_prima(monkeypatch, tmp_path):
    """Chiavi nuove «come oggi» (istante nullo, nessuna interruzione): la proposta è quella di prima, al bit."""
    p = esegui(EC, monkeypatch, tmp_path, scenario(), dal=None)
    assert "senza_prezzi" not in p and not voci_nuove(p)
    assert impronta(parte_stabile(p)) == IMPRONTA_VECCHIO_TUTTO


def test_proponi_senza_regime_non_chiede_la_colonna_roll(monkeypatch, tmp_path):
    dati = scenario()
    dati.tab = dati.tab.drop_columns(["roll"])
    p = esegui(EC, monkeypatch, tmp_path, dati, dal=None)
    assert impronta(parte_stabile(p)) == IMPRONTA_VECCHIO_TUTTO


def test_proponi_righe_di_prima_invariate_al_bit_con_il_regime_acceso(monkeypatch, tmp_path):
    dati = scenario()
    sola = esegui(EC, monkeypatch, tmp_path, solo_vecchio(dati), dal=DAL, interruzioni=INTERRUZIONI)
    assert not voci_nuove(sola) and "senza_prezzi" in sola
    assert impronta({"voci": sola["voci"], "campione": sola["campione"]}) == IMPRONTA_VECCHIO_SOLO
    tutta = esegui(EC, monkeypatch, tmp_path, dati, dal=DAL, interruzioni=INTERRUZIONI)
    assert voci_vecchie(tutta) == sola["voci"]          # stesse voci, stesse prove, stesso campione da leggere
    assert tutta["campione"] == sola["campione"]
    assert impronta({"voci": voci_vecchie(tutta), "campione": tutta["campione"]}) == IMPRONTA_VECCHIO_SOLO
    assert len(voci_nuove(tutta)) == 14


def test_proponi_il_contesto_di_un_salto_vicino_all_istante_non_pesca_nel_periodo_chiuso(monkeypatch, tmp_path):
    """Il salto delle 20:55 di venerdì 18/10 ha solo 4 barre vere prima della chiusura: il contesto di prima si ferma
    lì, come se non esistesse altro. Nelle righe dopo l'istante il close vale la SENTINELLA: se compare, è una fuga."""
    boundary = "2024-10-18 20:55:00+00:00"
    acceso = esegui(EC, monkeypatch, tmp_path, scenario(), dal=DAL, interruzioni=INTERRUZIONI)
    voce = next(v for v in voci_vecchie(acceso) if v["id"] == boundary)
    assert voce["classe"] == "evento_macro" and len(voce["contesto"]["close_dopo"]) == 4
    assert all(c < 3000 for c in voce["contesto"]["close_dopo"]) and SENTINELLA not in voce["contesto"]["close_dopo"]
    assert str(SENTINELLA) not in voce["spiegazione"] and "4321" not in voce["spiegazione"]
    assert voce["contesto"]["ts_dopo"][-1] == "2024-10-18 20:59:00+00:00"
    # regime spento sulla stessa tabella (che qui contiene righe oltre l'istante): il codice di prima le legge, e
    # questo è proprio ciò che il regime acceso evita
    spento = esegui(EC, monkeypatch, tmp_path, scenario(), dal=None)
    voce_spenta = next(v for v in spento["voci"] if v["id"] == boundary)
    assert len(voce_spenta["contesto"]["close_dopo"]) == 10 and SENTINELLA in voce_spenta["contesto"]["close_dopo"]


def test_proponi_la_sezione_di_conferma_non_ha_prezzi_ne_campione(monkeypatch, tmp_path):
    p = esegui(EC, monkeypatch, tmp_path, scenario(), dal=DAL, interruzioni=INTERRUZIONI)
    nuove = voci_nuove(p)
    assert len(nuove) == 14
    assert p["senza_prezzi"]["dal_utc"] == "2024-10-20 00:00:00+00:00" and p["senza_prezzi"]["sessione_dal"] == "2024-10-20"
    assert p["senza_prezzi"]["interruzioni_dichiarate"] == ["sospensione_sessione", "ritardo_apertura", "arresto_breve"]
    for v in nuove:
        EC.verifica_voce_senza_prezzi(v, _dichiarati())
        assert not {"contesto", "livello", "prova"} & set(v)
        assert v["campione_da_leggere"] is False
    assert not set(p["campione"]) & {v["id"] for v in nuove}
    testo = json.dumps(nuove, ensure_ascii=False) + json.dumps(p["senza_prezzi"], ensure_ascii=False)
    assert not ha_un_decimale(testo), "un decimale: un prezzo o un rendimento è finito nelle voci di conferma"
    assert "Movimento vero" not in testo and "livello" not in testo and "close" not in testo.lower()
    assert ha_un_decimale(json.dumps(voci_vecchie(p)))     # prima dell'istante i prezzi ci sono, come sempre


def test_proponi_le_classi_della_sezione_di_conferma(monkeypatch, tmp_path):
    p = esegui(EC, monkeypatch, tmp_path, scenario(), dal=DAL, interruzioni=INTERRUZIONI)
    per_id = {v["id"]: v for v in voci_nuove(p)}
    classi = {i: v["classe"] for i, v in per_id.items()}
    assert classi["2024-10-22 00:00:00+00:00"] == EC.ROLL
    assert classi["2024-10-22 18:00:00+00:00"] == "evento_macro"
    assert classi["2024-10-23 15:07:00+00:00"] == EC.NON_CLASSIFICATA_CONFERMA
    assert classi["2024-10-23 22:30:00+00:00"] == EC.NON_CLASSIFICATA_CONFERMA
    assert classi["2024-10-24 12:30:00+00:00"] == "evento_macro"     # il livello dopo non tiene, e non conta
    assert classi["2024-10-27 22:00:00+00:00"] == "riapertura"       # anche primo minuto di un contratto nuovo
    assert classi["2024-10-30 15:31:00+00:00"] == EC.INTERRUZIONE
    assert classi["2024-10-30 15:33:00+00:00"] == EC.NON_CLASSIFICATA_CONFERMA
    assert classi["2024-10-25 21:00:00+00:00"] == "bordo_al_minuto_di_chiusura"
    assert classi["2024-10-27 21:59:00+00:00"] == "bordo_al_minuto_prima_della_riapertura"
    assert classi["2024-10-25"] == EC.SCADENZA
    assert classi["2024-10-29"] == EC.INTERRUZIONE
    assert classi["2024-10-21"] == EC.INTERRUZIONE
    assert classi["2024-10-31"] == EC.NON_CLASSIFICATA_CONFERMA
    assert per_id["2024-10-23 15:07:00+00:00"]["spiegazione"] == EC.TESTO_NON_CLASSIFICATA_CONFERMA
    assert per_id["2024-10-31"]["spiegazione"] == EC.TESTO_NON_CLASSIFICATA_CONFERMA
    assert p["conteggi"][EC.NON_CLASSIFICATA_CONFERMA] == 4 and p["conteggi"][EC.INTERRUZIONE] == 3
    # le voci di prima restano nel registro di prima: classi e prove con i prezzi
    assert {v["classe"] for v in voci_vecchie(p)} == {"evento_macro", "riapertura", EC.DA_SPIEGARE, EC.SCADENZA,
                                                      "bordo_al_minuto_di_chiusura"}
    assert all("prova" in v for v in voci_vecchie(p))


def test_proponi_i_prezzi_non_cambiano_la_sezione_di_conferma(monkeypatch, tmp_path):
    """Livelli, ampiezze e rendimenti diversi, o nessun prezzo: le voci del periodo di conferma sono le stesse."""
    a = esegui(EC, monkeypatch, tmp_path, scenario(2500.0), dal=DAL, interruzioni=INTERRUZIONI)
    b = esegui(EC, monkeypatch, tmp_path, scenario(1111.0, ritocca=True), dal=DAL, interruzioni=INTERRUZIONI)
    assert voci_nuove(a) == voci_nuove(b) and len(voci_nuove(a)) == 14
    assert json.dumps(voci_vecchie(a)) != json.dumps(voci_vecchie(b))       # prima dell'istante i prezzi si leggono
    senza = esegui(EC, monkeypatch, tmp_path, scenario(2500.0, veleno=True), dal=DAL, interruzioni=INTERRUZIONI)
    assert voci_nuove(a) == voci_nuove(senza)       # close NaN dall'istante in poi, campi di prezzo dei salti nulli
    assert voci_vecchie(a) == voci_vecchie(senza)


# ---------------------------------------------------------------------------------------------------------------------
# accetta_conferma: in blocco, senza lettura, con chi e quando
# ---------------------------------------------------------------------------------------------------------------------

def _cartella_config(tmp_path: Path, dal: str | None = DAL) -> Path:
    """Cartella di config sintetica come quella vera: comune, config dell'asset, calendario, eccezioni sigillate."""
    cfg = tmp_path / "cfg"
    for sotto in ("eccezioni", "asset", "calendario"):
        (cfg / sotto).mkdir(parents=True, exist_ok=True)
    (cfg / "eccezioni" / "X.json").write_text(json.dumps(
        {"descrizione": "x", "salti_spiegati": [], "sessioni_spiegate": [], "barre_fuori_sessione_spiegate": []}),
        encoding="utf-8")
    (cfg / "comune.json").write_text(json.dumps(comune_sintetico(dal, INTERRUZIONI if dal else [])), encoding="utf-8")
    (cfg / "asset" / "X.json").write_text(json.dumps(asset_sintetico()), encoding="utf-8")
    (cfg / "calendario" / "cal.json").write_text(json.dumps({"gruppi": {}}), encoding="utf-8")
    return cfg


def _file_proposte(monkeypatch, tmp_path: Path) -> Path:
    """Proposte di ``proponi`` sullo scenario sintetico, fatte con la cartella di config di ``_cartella_config``."""
    cfg = _cartella_config(tmp_path)
    letti = {"comune": cfg / "comune.json", "asset": cfg / "asset" / "X.json",
             "calendario": cfg / "calendario" / "cal.json", "eccezioni": cfg / "eccezioni" / "X.json"}
    esegui(EC, monkeypatch, tmp_path, scenario(), dal=DAL, interruzioni=INTERRUZIONI, file_letti=letti)
    return tmp_path / "proposte" / f"X_{S1.nome_finestra(D0, D1)}.json"


def _dichiarati(dal: str | None = DAL, interruzioni: list | None = None) -> EC.Dichiarati:
    """I testi e i gruppi dichiarati dalla config sintetica, come li ricava ``accetta_conferma``."""
    cfg = configurazione(dal, INTERRUZIONI if interruzioni is None else interruzioni)
    return EC.dichiarati_della_config(cfg.comune, EC.RegimeSenzaPrezzi.da_config(cfg), cfg.attivo)


def test_accetta_conferma_scrive_chi_quando_e_nessun_prezzo(monkeypatch, tmp_path):
    f, cfg = _file_proposte(monkeypatch, tmp_path), _cartella_config(tmp_path)
    prop = json.loads(f.read_text(encoding="utf-8"))
    oggi, chi = dt.date(2026, 10, 18), "Claude (sessione di preparazione della conferma)"
    esito = EC.accetta_conferma("X", f, chi, oggi, cfg)
    assert esito["aggiunte"] == {"salti": 8, "barre": 2, "sessioni": 4} and esito["accettante"] == chi
    assert esito["voci_di_prima_lasciate"] == [v["id"] for v in voci_vecchie(prop)]
    assert esito["per_classe"][EC.NON_CLASSIFICATA_CONFERMA] == 4
    ecc = json.loads((cfg / "eccezioni" / "X.json").read_text(encoding="utf-8"))
    voci = ecc["salti_spiegati"] + ecc["barre_fuori_sessione_spiegate"] + ecc["sessioni_spiegate"]
    assert len(voci) == 14
    sha = hashlib.sha256(f.read_bytes()).hexdigest()
    for v in voci:
        assert v["letta"] is False and v["nel_campione"] is False and v["senza_prezzi"] is True
        assert v["accettata_da"] == chi and v["accettata_il"] == "2026-10-18"
        assert "accetta-eccezioni-conferma" in v["aggiunto"] and chi in v["aggiunto"] and sha in v["aggiunto"]
        assert "2026-10-18" in v["aggiunto"] and "senza lettura di prezzi" in v["aggiunto"]
        assert all(isinstance(x, (str, bool)) for x in v.values())              # nessun numero: nessun prezzo
    assert not ha_un_decimale(json.dumps([{k: x for k, x in v.items() if k != "aggiunto"} for v in voci]))
    # lo step 1 le legge come ogni altra eccezione sigillata
    e = S1.Eccezioni.da_config(Nodo(ecc, "X.json"))
    assert len(e.salti) == 8 and len(e.sessioni) == 4 and len(e.fuori_sessione) == 2
    assert e.fuori_sessione[ns("2024-10-25 21:00")] == "al_minuto_di_chiusura"
    with pytest.raises(ConfigError, match="già nell'elenco"):
        EC.accetta_conferma("X", f, chi, oggi, cfg)


def test_accetta_conferma_rifiuta_tutto_quello_che_non_e_senza_prezzi(monkeypatch, tmp_path):
    f, cfg = _file_proposte(monkeypatch, tmp_path), _cartella_config(tmp_path)
    oggi = dt.date(2026, 10, 18)
    prop = json.loads(f.read_text(encoding="utf-8"))
    primo = next(v for v in prop["voci"] if v.get("senza_prezzi") and v["tipo"] == "salto")

    def con(modifica) -> Path:
        q = json.loads(json.dumps(prop))
        modifica(q)
        g = tmp_path / "modificate.json"
        g.write_text(json.dumps(q), encoding="utf-8")
        return g

    def sul_primo(**campi):
        return lambda q: [v.update(campi) for v in q["voci"] if v["id"] == primo["id"]]
    with pytest.raises(ConfigError, match="non di Y"):
        EC.accetta_conferma("Y", f, "Claude", oggi, cfg)
    with pytest.raises(ConfigError, match="chi accetta"):
        EC.accetta_conferma("X", f, "  ", oggi, cfg)
    with pytest.raises(ConfigError, match="verifica"):
        EC.accetta_conferma("X", con(lambda q: q.update(ignora_sigillate=True)), "Claude", oggi, cfg)
    with pytest.raises(ConfigError, match="nullo"):
        EC.accetta_conferma("X", f, "Claude", oggi, _cartella_config(tmp_path / "spento", dal=None))
    with pytest.raises(ConfigError, match="blocco"):
        EC.accetta_conferma("X", con(lambda q: q.pop("senza_prezzi")), "Claude", oggi, cfg)
    with pytest.raises(ConfigError, match="diverso da"):
        EC.accetta_conferma("X", con(lambda q: q["senza_prezzi"].update(dal_utc="2024-10-21 00:00:00+00:00")),
                            "Claude", oggi, cfg)
    with pytest.raises(ConfigError, match="interruzioni dichiarate"):
        EC.accetta_conferma("X", con(lambda q: q["senza_prezzi"].update(interruzioni_dichiarate=["altra"])),
                            "Claude", oggi, cfg)
    with pytest.raises(ConfigError, match="deve avere"):
        EC.accetta_conferma("X", con(lambda q: q.update(senza_prezzi={"dal_utc": DAL})), "Claude", oggi, cfg)
    with pytest.raises(ConfigError, match="lo stesso istante"):      # l'oscuramento dei prezzi dice un altro istante
        spezzata = _cartella_config(tmp_path / "diverso")
        (spezzata / "comune.json").write_text(json.dumps(comune_sintetico(DAL, INTERRUZIONI, oscura=TAGLIO)),
                                              encoding="utf-8")
        EC.accetta_conferma("X", f, "Claude", oggi, spezzata)
    with pytest.raises(ConfigError, match="campi non ammessi"):
        EC.accetta_conferma("X", con(sul_primo(prova={"close": 9876.5})), "Claude", oggi, cfg)
    with pytest.raises(ConfigError, match="campi non ammessi"):
        EC.accetta_conferma("X", con(sul_primo(contesto={"close_dopo": []})), "Claude", oggi, cfg)
    with pytest.raises(ConfigError, match="niente numeri"):
        EC.accetta_conferma("X", con(sul_primo(motivo=1234.5)), "Claude", oggi, cfg)
    with pytest.raises(ConfigError, match="campione_da_leggere"):
        EC.accetta_conferma("X", con(sul_primo(campione_da_leggere=True)), "Claude", oggi, cfg)
    with pytest.raises(ConfigError, match="non ammessa"):
        EC.accetta_conferma("X", con(sul_primo(classe=EC.DA_SPIEGARE)), "Claude", oggi, cfg)
    with pytest.raises(ConfigError, match="più corta"):
        EC.accetta_conferma("X", con(sul_primo(spiegazione="troppo corta")), "Claude", oggi, cfg)
    with pytest.raises(ConfigError, match="testo fisso"):
        EC.accetta_conferma("X", con(lambda q: [v.update(spiegazione="x" * 130) for v in q["voci"]
                                                if v["classe"] == EC.NON_CLASSIFICATA_CONFERMA]), "Claude", oggi, cfg)
    # una voce di una riga prima dell'istante, marcata a mano come senza prezzi: decide la config, non il file
    vecchia = dict(primo, id="2024-10-10 12:30:00+00:00", ts_utc="2024-10-10 12:30:00+00:00")
    with pytest.raises(ConfigError, match="prima del periodo di conferma"):
        EC.accetta_conferma("X", con(lambda q: q["voci"].append(vecchia)), "Claude", oggi, cfg)
    with pytest.raises(ConfigError, match="nessuna voce"):
        EC.accetta_conferma("X", con(lambda q: q.update(voci=voci_vecchie(q))), "Claude", oggi, cfg)
    ecc = json.loads((cfg / "eccezioni" / "X.json").read_text(encoding="utf-8"))
    assert not (ecc["salti_spiegati"] or ecc["sessioni_spiegate"] or ecc["barre_fuori_sessione_spiegate"])


def test_accetta_di_prima_non_prende_le_voci_di_conferma_e_non_le_fa_dichiarare_lette(monkeypatch, tmp_path):
    f, cfg = _file_proposte(monkeypatch, tmp_path), _cartella_config(tmp_path)
    prop = json.loads(f.read_text(encoding="utf-8"))
    oggi = dt.date(2026, 10, 18)
    nuove = voci_nuove(prop)
    with pytest.raises(ConfigError, match="periodo di conferma dichiarate lette"):
        EC.accetta("X", f, prop["campione"] + [nuove[0]["id"]], "lettore", oggi, cfg)
    esito = EC.accetta("X", f, prop["campione"], "lettore", oggi, cfg)
    assert esito["periodo_di_conferma_lasciate"] == [v["id"] for v in nuove]
    assert esito["aggiunte"]["salti"] == 10 and esito["da_spiegare_lasciate"] == ["2024-10-08 15:07:00+00:00",
                                                                                  "2024-10-02"]
    ecc = json.loads((cfg / "eccezioni" / "X.json").read_text(encoding="utf-8"))
    assert not {pd.Timestamp(v["ts_utc"]).value for v in ecc["salti_spiegati"]} & {ns(DAL[:10]) + k * NS_MIN for k in
                                                                                  range(0, 60 * 24 * 14)}
    # un file con le sole voci di conferma non si accetta con lettura
    solo = tmp_path / "solo.json"
    solo.write_text(json.dumps(dict(prop, voci=nuove)), encoding="utf-8")
    with pytest.raises(ConfigError, match="del solo periodo di conferma"):
        EC.accetta("X", solo, [], "lettore", oggi, cfg)


def test_le_voci_di_conferma_non_si_spiegano_a_mano(monkeypatch, tmp_path):
    f, cfg = _file_proposte(monkeypatch, tmp_path), _cartella_config(tmp_path)
    prop = json.loads(f.read_text(encoding="utf-8"))
    m = tmp_path / "mano.json"
    m.write_text(json.dumps({"asset": "X", "autore": "Claude", "proposte": f.name,
                             "voci": [{"id": voci_nuove(prop)[0]["id"], "spiegazione": "x" * 90}]}), encoding="utf-8")
    with pytest.raises(ConfigError, match="non è fra le voci da spiegare"):
        EC.aggiungi_a_mano("X", m, dt.date(2026, 10, 18), cfg, f.parent)


def test_campione_per_revisione_mostra_tempi_e_classe_delle_voci_di_conferma(monkeypatch, tmp_path):
    f, cfg = _file_proposte(monkeypatch, tmp_path), _cartella_config(tmp_path)
    prop = json.loads(f.read_text(encoding="utf-8"))
    oggi = dt.date(2026, 10, 18)
    EC.accetta_conferma("X", f, "Claude", oggi, cfg)
    EC.accetta("X", f, prop["campione"], "lettore", oggi, cfg)
    m = tmp_path / "mano.json"
    m.write_text(json.dumps({"asset": "X", "autore": "Claude", "proposte": f.name, "voci": [
        {"id": v["id"], "spiegazione": "y" * 90} for v in prop["voci"] if v["classe"] == EC.DA_SPIEGARE]}),
        encoding="utf-8")
    EC.aggiungi_a_mano("X", m, oggi, cfg, f.parent)
    testo = EC.campione_per_revisione(["X"], D0, D1, 1000, 3, cfg, f.parent)
    assert testo.count("\n## ") == len(prop["voci"]) == 28
    assert testo.count("periodo di conferma: sigillata senza lettura di prezzi") == 14
    for v in voci_nuove(prop):
        assert f" · {v['id']}\n" in testo
    sezioni = [s for s in testo.split("\n## ")[1:] if "periodo di conferma: sigillata" in s]
    assert len(sezioni) == 14 and not any(ha_un_decimale(s.split("* aggiunto:")[0]) for s in sezioni)


# ---------------------------------------------------------------------------------------------------------------------
# Revisione avversaria (18/10, onda 3): difetti trovati e chiusi
# ---------------------------------------------------------------------------------------------------------------------

def test_una_barra_dentro_una_chiusura_dal_periodo_di_conferma_ferma_le_proposte(monkeypatch, tmp_path):
    """«altrove» non è un minuto di bordo: la voce avrebbe detto il falso («minuto di bordo del calendario») e
    ``accetta_conferma`` avrebbe rifiutato tutto il blocco. Si ferma subito, con soli istanti e conteggi; prima
    dell'istante, e col regime spento, resta il comportamento di prima."""
    def con_altrove(testo: str) -> SimpleNamespace:
        dati = scenario()
        dati.misure["barre_fuori_sessione_escluse"].append(
            {"ts_utc": testo, "posizione": "altrove", "volume": 7, "open": 9876.5, "close": 9877.5, "sigillata": False})
        return dati
    with pytest.raises(ConfigError, match=r"1 barre fuori sessione dal .* dentro una chiusura") as e:
        esegui(EC, monkeypatch, tmp_path, con_altrove("2024-10-26 12:00:00+00:00"), dal=DAL, interruzioni=INTERRUZIONI)
    assert "2024-10-26 12:00:00+00:00" in str(e.value) and not ha_un_decimale(str(e.value))
    prima = esegui(EC, monkeypatch, tmp_path, con_altrove("2024-10-12 12:00:00+00:00"), dal=DAL,
                   interruzioni=INTERRUZIONI)
    assert next(v for v in prima["voci"] if v["id"] == "2024-10-12 12:00:00+00:00")["classe"] == "bordo_altrove"
    spento = esegui(EC, monkeypatch, tmp_path, con_altrove("2024-10-26 12:00:00+00:00"), dal=None)
    assert any(v["id"] == "2024-10-26 12:00:00+00:00" for v in spento["voci"])
    # una barra «altrove» già sigillata non c'è mai (lo step 1 la rifiuta): non conta
    dati = con_altrove("2024-10-26 12:00:00+00:00")
    dati.misure["barre_fuori_sessione_escluse"][-1]["sigillata"] = True
    esegui(EC, monkeypatch, tmp_path, dati, dal=DAL, interruzioni=INTERRUZIONI)


def test_la_fonte_di_un_interruzione_e_un_indirizzo():
    base = INTERRUZIONI[2]
    for cattiva in ("avviso del 30 ottobre", "www.esempio.test/avviso", "ftp://esempio.test/x"):
        with pytest.raises(ConfigError, match="URL"):
            EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, [dict(base, fonte=cattiva)]))
    EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, [dict(base, fonte="http://esempio.test/x")]))


def test_l_impronta_delle_interruzioni_cambia_con_ogni_campo():
    ref = EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, INTERRUZIONI)).sha256_interruzioni()
    assert ref == EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, INTERRUZIONI)).sha256_interruzioni()
    for campo, nuovo in (("id", "altro"), ("da", "2024-10-30T14:01:00+00:00"), ("a", "2024-10-30T15:31:00+00:00"),
                         ("fonte", "https://esempio.test/altro"), ("consultata", "2026-10-17"),
                         ("descrizione", "altra"), ("mercati", ["X", "Y"])):
        modificate = [INTERRUZIONI[0], INTERRUZIONI[1], dict(INTERRUZIONI[2], **{campo: nuovo})]
        assert EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, modificate)).sha256_interruzioni() != ref, campo
    assert EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, INTERRUZIONI[:2])).sha256_interruzioni() != ref


def test_accetta_conferma_rifiuta_classi_nate_con_interruzioni_o_parametri_diversi(monkeypatch, tmp_path):
    """Le classi dipendono dalle interruzioni dichiarate e dalle finestre in minuti della config. Se la config cambia
    dopo le proposte (stesso id, altro intervallo o altra fonte; altra finestra di evento) il blocco non vale più."""
    f = _file_proposte(monkeypatch, tmp_path)
    oggi = dt.date(2026, 10, 18)

    def config_con(modifica) -> Path:
        cfg = _cartella_config(tmp_path / f"c{modifica.__name__}")
        comune = comune_sintetico(DAL, [dict(x) for x in INTERRUZIONI])
        modifica(comune)
        (cfg / "comune.json").write_text(json.dumps(comune), encoding="utf-8")
        return cfg

    def intervallo(c):
        c["eccezioni_proposte"]["interruzioni_dichiarate"][2]["a"] = "2024-10-30T20:00:00+00:00"

    def fonte(c):
        c["eccezioni_proposte"]["interruzioni_dichiarate"][0]["fonte"] = "https://esempio.test/altro-avviso"

    def finestra_evento(c):
        c["eccezioni_proposte"]["minuti_dopo_l_evento"] = 3

    def finestra_riapertura(c):
        c["eccezioni_proposte"]["riapertura_entro_minuti"] = 5
    for modifica in (intervallo, fonte):
        with pytest.raises(ConfigError, match="interruzioni dichiarate"):
            EC.accetta_conferma("X", f, "Claude", oggi, config_con(modifica))
    for modifica, nome in ((finestra_evento, "minuti_dopo_l_evento"), (finestra_riapertura, "riapertura_entro_minuti")):
        with pytest.raises(ConfigError, match=nome):
            EC.accetta_conferma("X", f, "Claude", oggi, config_con(modifica))
    q = json.loads(f.read_text(encoding="utf-8"))
    del q["regole"]
    g = tmp_path / "senza_regole.json"
    g.write_text(json.dumps(q), encoding="utf-8")
    with pytest.raises(ConfigError, match="minuti_dopo_l_evento"):
        EC.accetta_conferma("X", g, "Claude", oggi, _cartella_config(tmp_path / "ok"))
    EC.accetta_conferma("X", f, "Claude", oggi, _cartella_config(tmp_path / "ok2"))     # la config giusta passa


def _voce_buona(tipo: str = "salto") -> dict:
    if tipo == "salto":
        return EC.voce_salto_conferma("2024-10-24 12:30:00+00:00", "evento_macro", "evento_macro: 2024-10-24 12:30 UTC")
    if tipo == "barra":
        return EC.voce_barra_conferma("2024-10-25 21:00:00+00:00", "al_minuto_di_chiusura")
    return EC.voce_sessione_conferma({"sessione": "2024-10-31", "vuoto_iniziale_min": 120, "vuoto_finale_min": 0},
                                     EC.NON_CLASSIFICATA_CONFERMA, "")


@pytest.mark.parametrize("tipo, modifica, parola", [
    ("salto", {"classe": "inventata"}, "classe che le proposte non producono"),
    ("salto", {"classe": "bordo_al_minuto_di_chiusura"}, "classe che le proposte non producono"),
    ("salto", {"classe": EC.SCADENZA}, "classe che le proposte non producono"),
    ("salto", {"classe": "evento_"}, "classe che le proposte non producono"),
    ("salto", {"classe": "evento_MACRO 1.5"}, "classe che le proposte non producono"),
    ("barra", {"classe": "riapertura"}, "classe che le proposte non producono"),
    ("barra", {"classe": "bordo_al_minuto_prima_della_riapertura"}, "classe che le proposte non producono"),
    ("sessione", {"classe": "riapertura"}, "classe che le proposte non producono"),
    ("sessione", {"classe": EC.ROLL}, "classe che le proposte non producono"),
    ("salto", {"id": "2024-10-24 12:31:00+00:00"}, "è il suo istante"),
    ("salto", {"ts_utc": "2024-10-24 12:30:00", "id": "2024-10-24 12:30:00"}, "senza fuso"),
    ("salto", {"ts_utc": "non un istante", "id": "non un istante"}, "non è un istante"),
    ("sessione", {"id": "2024-11-01"}, "è la sua data"),
    ("sessione", {"sessione": "31/10/2024", "id": "31/10/2024"}, "AAAA-MM-GG"),
    ("salto", {"spiegazione": "x" * 130}, "prefisso"),
    ("barra", {"spiegazione": "y" * 130}, "prefisso"),
])
def test_verifica_voce_chiude_classi_tempi_e_spiegazioni(tipo, modifica, parola):
    v = dict(_voce_buona(tipo), **modifica)
    with pytest.raises(ConfigError, match=parola):
        EC.verifica_voce_senza_prezzi(v)
    EC.verifica_voce_senza_prezzi(_voce_buona(tipo))


def test_i_messaggi_di_verifica_non_ripetono_valori_del_file():
    """Un file alterato non può portare un prezzo in un messaggio d'errore (NOTA3 F14): campi e valori non si citano."""
    barra = EC.voce_barra_conferma("2024-10-25 21:00:00+00:00", "al_minuto_di_chiusura")
    casi = [dict(barra, posizione="9876.5"), dict(barra, tipo="9876.5"), dict(barra, close_9876=1), dict(barra, **{"9876.5": "x"}),
            dict(barra, motivo=9876.5), dict(barra, id=9876.5), dict(barra, id="9876.5", ts_utc="9876.5"),
            dict(barra, classe="9876.5")]
    for v in casi:
        with pytest.raises(ConfigError) as e:
            EC.verifica_voce_senza_prezzi(v)
        assert "9876" not in str(e.value), v
    with pytest.raises(ConfigError, match="serve un oggetto"):
        EC.verifica_voce_senza_prezzi(["9876.5"])


def test_la_classe_bordo_viene_dal_calendario_e_non_ha_modo_di_leggere_prezzi():
    """Punto 3 della consegna: ``bordo_<posizione>`` resta (D3 ammette le classi da tempi e calendari). La funzione che
    costruisce la voce riceve solo istante e posizione, e le due posizioni sono quelle del calendario."""
    import inspect
    assert list(inspect.signature(EC.voce_barra_conferma).parameters) == ["ts_utc", "posizione"]
    assert S1.POSIZIONI_DI_BORDO == ("al_minuto_di_chiusura", "al_minuto_prima_della_riapertura")
    for posizione in S1.POSIZIONI_DI_BORDO:
        v = EC.voce_barra_conferma("2024-10-25 21:00:00+00:00", posizione)
        EC.verifica_voce_senza_prezzi(v)
        assert v["classe"] == f"bordo_{posizione}" and v["motivo"] == "minuto di bordo del calendario"


def test_un_salto_vicino_a_un_rapporto_eia_resta_non_classificato_senza_calendario_eia_esteso():
    """NOTA3 F3.3 (CL): il calendario EIA di config finisce prima dell'istante, e nel periodo di conferma nessuna uscita
    EIA è nota: un salto all'ora di un rapporto settimanale (mercoledì 15:30 UTC) non ha classe di evento."""
    eia = [EC.CalendarioEventi(nome="eia", file="calendari/eia.csv", sha256="d" * 64,
                               tempi=np.array([ns("2024-10-09 14:30"), ns("2024-10-16 14:30")], np.int64))]
    r = _regime()
    for istante in ("2024-10-23 14:30", "2024-10-23 14:32", "2024-10-23 15:30"):
        assert EC.classe_salto_conferma(ns(istante), False, eia, INIZI, NESSUN_ROLL, r, R)[0] == \
            EC.NON_CLASSIFICATA_CONFERMA, istante


# ---------------------------------------------------------------------------------------------------------------------
# Integrazione con lo step 1 vero: le voci di conferma non dipendono dai campi che l'oscuramento toglie
# ---------------------------------------------------------------------------------------------------------------------

def _scenario_step1() -> SimpleNamespace:
    """Tre sessioni sintetiche (12-14/11/2024) per lo ``calcola`` vero dello step 1: due salti (uno prima, uno dopo
    l'istante), due roll e due barre sul bordo della chiusura (una prima, una dopo)."""
    from pipeline.comune.costi import Specifiche
    from pipeline.comune.fonti import Barre, Continuo, Quote
    c = cal()
    g1, g3 = dt.date(2024, 11, 12), dt.date(2024, 11, 14)
    ct = ZoneInfo("America/Chicago")

    def utc_ns(locale: str) -> int:
        return int(pd.Timestamp(locale).tz_localize(ct).tz_convert("UTC").value)
    griglie = [c.griglia(g, g)[0] for g in (g1, dt.date(2024, 11, 13), g3)]
    bordo_v, bordo_n = utc_ns(f"{g1} 16:00"), utc_ns(f"{g3} 16:00")
    salto_v, salto_n = utc_ns(f"{g1} 03:00"), utc_ns(f"{g3} 03:00")
    m = np.sort(np.r_[np.concatenate(griglie), bordo_v, bordo_n])
    giorni = m.astype("datetime64[ns]").astype("datetime64[D]")
    inst = 7 + (giorni >= np.datetime64("2024-11-13")).astype(int) + (giorni >= np.datetime64("2024-11-14")).astype(int)
    passi = np.tile([1, -1, 2, -2, 0], m.size // 5 + 1)[:m.size] * 0.1
    passi[np.searchsorted(m, salto_v)] = 300.0
    passi[np.searchsorted(m, salto_n)] = 300.0
    close = np.round(2000.0 + np.cumsum(passi), 1)
    close = np.where(inst == 8, close + 25.0, np.where(inst == 9, close + 345.0, close))
    open_ = np.round(np.r_[2000.0, close[:-1]], 1)
    open_ = np.where(inst == 8, np.round(open_ + 0.0, 1), open_)
    barre = Barre(ts=m, open=open_, high=np.round(np.maximum(open_, close) + 0.1, 1),
                  low=np.round(np.minimum(open_, close) - 0.1, 1), close=close, volume=np.full(m.size, 3, np.int64),
                  inst=np.asarray(inst, np.int64))
    ts_q = np.arange(int(m[0]) - 10 * NS_MIN, int(m[-1]) + 2 * NS_MIN, NS_MIN, dtype=np.int64)
    quote = Quote(ts=ts_q, bid=np.full(ts_q.size, 1999.9), ask=np.full(ts_q.size, 2000.0), inst=np.full(ts_q.size, 9))

    def continuo(*intervalli) -> Continuo:
        return Continuo(simbolo="X.v.0", inizio=np.array([np.datetime64(a, "D") for a, _b, _i in intervalli]),
                        fine=np.array([np.datetime64(b, "D") for _a, b, _i in intervalli]),
                        inst=np.array([i for *_r, i in intervalli], np.int64), sha256_dbn=("0" * 64,))
    return SimpleNamespace(
        c=c, barre=barre, quote=quote, d0=g1, d1=g3, bordo_v=bordo_v, bordo_n=bordo_n, salto_v=salto_v, salto_n=salto_n,
        ricerca=continuo(("2024-01-01", "2024-11-13", 7), ("2024-11-13", "2024-11-14", 8), ("2024-11-14", "2025-01-01", 9)),
        negoziato=continuo(("2024-01-01", "2025-01-01", 9)), spec=Specifiche(voce="X", tick=0.1, banda=(500.0, 8000.0)),
        oscura=ns("2024-11-13 12:00"))


def _ris_step1(sc: SimpleNamespace, oscura: int | None):
    par = S1.Parametri(buco_max_min=30, quote_eta_max_min=5, spread_max_tick=50, salto_k_atr=20, salto_barre_atr=60,
                       vuoto_estremo_min=VUOTO, tolleranza_griglia=1e-6, oscura_dal_ns=oscura)
    return S1.calcola(sc.barre, sc.quote, sc.c, sc.d0, sc.d1, sc.ricerca, sc.negoziato, {7: "XZ4", 8: "XG5", 9: "XH5"},
                      sc.spec, sc.spec, S1.Eccezioni(frozenset(), frozenset(), {}), par, {"15": 94}, None, True)


def test_con_lo_step_1_vero_le_voci_di_conferma_non_dipendono_dall_oscuramento():
    """``calcola`` vero, con e senza l'oscuramento dei prezzi dal 13/11 12:00 UTC: il salto e la barra di bordo dopo
    l'istante sono voci senza prezzi, uguali nei due casi; quelle di prima hanno i loro prezzi, uguali nei due casi."""
    sc = _scenario_step1()
    aperto, oscurato = _ris_step1(sc, None), _ris_step1(sc, sc.oscura)
    assert oscurato.misure["oscuramento"]["salti_oscurati"] == 2 and aperto.misure["oscuramento"] is None   # salto e roll
    salti_n = [s for s in oscurato.misure["salti"]["oltre_soglia"] if s["ts_utc"] == _iso(sc.salto_n)]
    assert salti_n and salti_n[0]["close"] is None and salti_n[0]["prezzi_oscurati"] is True
    regime = EC.RegimeSenzaPrezzi(dal_ns=sc.oscura, interruzioni=())
    E = sc.c.griglia(sc.d0, sc.d1)[0]
    args = (sc.c, R, [], EC.inizi_dopo_chiusura(E), None, VUOTO, sc.d0, regime)
    voci_a, voci_o = EC.voci_della_finestra(aperto, *args), EC.voci_della_finestra(oscurato, *args)
    assert voci_a == voci_o
    nuove, vecchie = voci_nuove({"voci": voci_o}), voci_vecchie({"voci": voci_o})
    assert {v["id"] for v in nuove} >= {_iso(sc.salto_n), _iso(sc.bordo_n)}
    assert {v["id"] for v in vecchie} >= {_iso(sc.salto_v), _iso(sc.bordo_v)}
    for v in nuove:
        EC.verifica_voce_senza_prezzi(v)
    assert not ha_un_decimale(json.dumps(nuove)) and ha_un_decimale(json.dumps(vecchie))
    assert next(v for v in nuove if v["id"] == _iso(sc.bordo_n))["classe"] == "bordo_al_minuto_di_chiusura"
    assert next(v for v in nuove if v["id"] == _iso(sc.salto_n))["classe"] == EC.NON_CLASSIFICATA_CONFERMA
    roll_n = _iso(ns("2024-11-14 00:00"))      # il roll vero dello step 1: il salto oscurato prende la sua classe
    assert next(v for v in nuove if v["id"] == roll_n)["classe"] == EC.ROLL
    assert next(v for v in vecchie if v["id"] == _iso(ns("2024-11-13 00:00")))["classe"] == EC.DA_SPIEGARE
    # senza regime il codice di prima legge i prezzi dal minuto unico anche dopo l'istante: nessuna voce senza prezzi
    assert not voci_nuove({"voci": EC.voci_della_finestra(aperto, sc.c, R, [], args[3], None, VUOTO, sc.d0, None)})


def _iso(t: int) -> str:
    return str(pd.Timestamp(t, tz="UTC"))


def test_la_tolleranza_degli_estremi_vale_per_la_sessione_come_per_il_salto():
    """Il vuoto iniziale può finire fino a ``riapertura_entro_minuti`` dopo la fine dell'arresto dichiarato, e può
    cominciare fino a altrettanti minuti prima del suo inizio: oltre, la sessione non è classificata."""
    c, r = cal(), _regime()
    for prima_barra, attesa in (("01:00", EC.INTERRUZIONE), ("01:02", EC.INTERRUZIONE),
                                ("01:03", EC.NON_CLASSIFICATA_CONFERMA)):
        sess, ts, inst = _righe_sessione("2024-10-29", f"2024-10-29 {prima_barra}", "2024-10-29 20:59")
        x = dict(SESSIONE_BUCA, vuoto_iniziale_min=180 + int(prima_barra[-2:]))
        assert EC.classe_sessione_conferma(x, None, c, sess, ts, inst, VUOTO, r, R)[0] == attesa, prima_barra
    # l'arresto comincia due minuti dopo l'inizio della sessione (22:00 UTC): coperto dalla tolleranza; tre no
    for da, attesa in (("22:02", EC.INTERRUZIONE), ("22:03", EC.NON_CLASSIFICATA_CONFERMA)):
        arresto = dict(INTERRUZIONI[1], da=f"2024-10-28T{da}:00+00:00")
        regime = EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, [arresto]))
        sess, ts, inst = _righe_sessione("2024-10-29", "2024-10-29 01:00", "2024-10-29 20:59")
        assert EC.classe_sessione_conferma(SESSIONE_BUCA, None, c, sess, ts, inst, VUOTO, regime, R)[0] == attesa, da


def test_un_salto_esattamente_all_istante_e_gia_del_periodo_di_conferma(monkeypatch, tmp_path):
    """Il confine è incluso: la barra delle 00:00 del 22/10 (il roll dello scenario) sta sull'istante di config."""
    dal = "2024-10-22T00:00:00+00:00"
    p = esegui(EC, monkeypatch, tmp_path, scenario(), dal=dal, interruzioni=INTERRUZIONI[1:])
    sul_confine = next(v for v in p["voci"] if v["id"] == "2024-10-22 00:00:00+00:00")
    assert sul_confine["senza_prezzi"] is True and sul_confine["classe"] == EC.ROLL and "prova" not in sul_confine
    prima = next(v for v in p["voci"] if v["id"] == "2024-10-18 20:55:00+00:00")
    assert "prova" in prima and "senza_prezzi" not in prima
    assert p["senza_prezzi"]["dal_utc"] == "2024-10-22 00:00:00+00:00"


# ---------------------------------------------------------------------------------------------------------------------
# Quarto giro di revisione (18/10, eccezioni e riga di comando): difetti trovati e chiusi
# ---------------------------------------------------------------------------------------------------------------------

PREZZO = "9876.5"


def _con(tmp_path: Path, prop: dict, modifica) -> Path:
    """Copia delle proposte con ``modifica(copia)`` applicata, in un file nuovo."""
    q = json.loads(json.dumps(prop))
    modifica(q)
    g = tmp_path / f"alterate_{len(list(tmp_path.glob('alterate_*.json')))}.json"
    g.write_text(json.dumps(q), encoding="utf-8")
    return g


def _salto_di_conferma(prop: dict, classe: str) -> dict:
    return next(v for v in voci_nuove(prop) if v["tipo"] == "salto" and v["classe"] == classe)


@pytest.mark.parametrize("tipo, campo", [("salto", "motivo"), ("salto", "spiegazione"), ("barra", "motivo"),
                                         ("barra", "spiegazione"), ("sessione", "motivo")])
def test_un_prezzo_nel_testo_libero_di_una_voce_di_conferma_e_un_errore(tipo, campo):
    """Difetto 1 del revisore: motivo e spiegazione non sono più testo libero. Un prezzo (decimale o intero, in
    qualunque parola) fa fallire il controllo; la voce buona passa, anche con gli stessi testi senza il prezzo."""
    base = _voce_buona(tipo)
    EC.verifica_voce_senza_prezzi(base)
    for testo in (f" close {PREZZO}", f" close{PREZZO}", " close 9876", f", prezzo {PREZZO}", " 9876,5"):
        with pytest.raises(ConfigError, match="niente prezzi") as e:
            EC.verifica_voce_senza_prezzi(dict(base, **{campo: base[campo] + testo}))
        assert "9876" not in str(e.value)


def test_i_testi_di_config_con_cifre_si_tolgono_solo_se_dichiarati():
    """Una fonte di interruzione ha cifre (URL, orari): vale solo come stringa intera di config. Cambiata di una
    virgola, o con un prezzo accodato, non passa."""
    dich = _dichiarati()
    v = EC.voce_salto_conferma("2024-10-30 15:31:00+00:00", EC.INTERRUZIONE,
                               EC._perche_interruzione(EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, INTERRUZIONI))
                                                       .interruzioni[2]))
    EC.verifica_voce_senza_prezzi(v, dich)
    with pytest.raises(ConfigError, match="niente prezzi"):
        EC.verifica_voce_senza_prezzi(v)                                   # senza la config, le cifre della fonte no
    for alterata in (v["motivo"] + f" close {PREZZO}", v["motivo"].replace("avviso-3", "avviso-4")):
        with pytest.raises(ConfigError, match="niente prezzi"):
            EC.verifica_voce_senza_prezzi(dict(v, motivo=alterata, spiegazione=v["spiegazione"] + alterata), dich)
    # il nome di un file di calendario con cifre, dichiarato in config, passa dentro il perché di un evento
    ev = EC.voce_salto_conferma("2024-10-24 12:30:00+00:00", "evento_macro",
                                "evento_macro: 2024-10-24 12:30 UTC, calendari/cpi_2010_2025.csv (sha256 123456789012…)")
    with pytest.raises(ConfigError, match="niente prezzi"):
        EC.verifica_voce_senza_prezzi(ev, dich)
    EC.verifica_voce_senza_prezzi(ev, EC.Dichiarati(testi=("calendari/cpi_2010_2025.csv",),
                                                    gruppi_evento=frozenset({"macro"})))


def test_una_classe_evento_vale_solo_per_un_calendario_della_config():
    v = EC.voce_salto_conferma("2024-10-24 12:30:00+00:00", "evento_eia", "evento_eia: 2024-10-24 12:30 UTC, x.csv")
    EC.verifica_voce_senza_prezzi(v)                        # senza config si controlla la forma
    with pytest.raises(ConfigError, match="classe che le proposte non producono"):
        EC.verifica_voce_senza_prezzi(v, _dichiarati())     # con la config, «eia» non c'è nei calendari
    with pytest.raises(ConfigError, match="classe che le proposte non producono"):
        EC.verifica_voce_senza_prezzi(dict(_voce_buona("salto"), classe="evento_9876"))


def test_accetta_conferma_rifiuta_un_prezzo_nel_testo_e_non_scrive_niente(monkeypatch, tmp_path):
    """Sonda del revisore: «close 9876.5» in motivo e spiegazione di una voce evento_macro. Prima passava e finiva
    nel sigillo, che si committa."""
    f, cfg = _file_proposte(monkeypatch, tmp_path), _cartella_config(tmp_path)
    prop = json.loads(f.read_text(encoding="utf-8"))
    evento = _salto_di_conferma(prop, "evento_macro")

    def avvelena(q):
        for v in q["voci"]:
            if v["id"] == evento["id"]:
                v["motivo"] += f" close {PREZZO}"
                v["spiegazione"] += f" close {PREZZO}"
    with pytest.raises(ConfigError, match="niente prezzi") as e:
        EC.accetta_conferma("X", _con(tmp_path, prop, avvelena), "Claude", dt.date(2026, 10, 18), cfg)
    assert "9876" not in str(e.value)
    ecc = json.loads((cfg / "eccezioni" / "X.json").read_text(encoding="utf-8"))
    assert not (ecc["salti_spiegati"] or ecc["sessioni_spiegate"] or ecc["barre_fuori_sessione_spiegate"])
    EC.accetta_conferma("X", f, "Claude", dt.date(2026, 10, 18), cfg)       # le proposte vere passano


def test_accetta_con_lettura_rifiuta_le_voci_del_periodo_di_conferma_senza_il_flag(monkeypatch, tmp_path):
    """Difetto 2: un file di proposte prodotto dal codice di prima (o alterato) ha voci dal periodo chiuso con prova e
    contesto. ``accetta`` non le legge né le sigilla: errore duro, con soli conteggi e istanti di config."""
    f, cfg = _file_proposte(monkeypatch, tmp_path), _cartella_config(tmp_path)
    prop = json.loads(f.read_text(encoding="utf-8"))
    oggi = dt.date(2026, 10, 18)
    vecchio_salto = next(v for v in voci_vecchie(prop) if v["tipo"] == "salto")
    vecchia_barra = next(v for v in voci_vecchie(prop) if v["tipo"] == "barra_fuori_sessione")
    vecchia_sessione = next(v for v in voci_vecchie(prop) if v["tipo"] == "sessione")
    casi = {
        "salto": dict(vecchio_salto, id="2024-10-24 12:30:00+00:00", ts_utc="2024-10-24 12:30:00+00:00"),
        "salto esattamente all'istante": dict(vecchio_salto, id=DAL.replace("T", " "), ts_utc=DAL),
        "barra": dict(vecchia_barra, id="2024-10-25 21:00:00+00:00", ts_utc="2024-10-25 21:00:00+00:00"),
        "sessione": dict(vecchia_sessione, id="2024-10-31", sessione="2024-10-31"),
        "sessione dell'istante": dict(vecchia_sessione, id="2024-10-20", sessione="2024-10-20")}
    for nome, voce in casi.items():
        voce["campione_da_leggere"] = False
        with pytest.raises(ConfigError, match="senza «senza_prezzi» vero") as e:
            EC.accetta("X", _con(tmp_path, prop, lambda q: q["voci"].append(voce)), prop["campione"], "lettore", oggi, cfg)
        assert "1 voci" in str(e.value) and PREZZO not in str(e.value), nome
    # una sessione appena prima di quella di confine (il 18/10, venerdì) è di prima: non si rifiuta
    ultima_prima = dict(vecchia_sessione, id="2024-10-18", sessione="2024-10-18", classe=EC.DA_SPIEGARE,
                        campione_da_leggere=False)
    EC.accetta("X", _con(tmp_path, prop, lambda q: q["voci"].append(ultima_prima)), prop["campione"], "lettore", oggi,
               _cartella_config(tmp_path / "prima_ok"))
    # il blocco del file non decide: anche con un «dal_utc» e un «sessione_dal» alterati, decide la config
    alterato = _con(tmp_path, prop, lambda q: (q["voci"].append(casi["salto"]),
                                               q["senza_prezzi"].update(dal_utc="2030-01-01 00:00:00+00:00")))
    with pytest.raises(ConfigError, match="senza «senza_prezzi» vero"):
        EC.accetta("X", alterato, prop["campione"], "lettore", oggi, cfg)
    # una voce di prima dell'istante, o una di conferma col flag, non dà fastidio; il file vero passa
    EC.accetta("X", f, prop["campione"], "lettore", oggi, cfg)
    ecc = json.loads((cfg / "eccezioni" / "X.json").read_text(encoding="utf-8"))
    assert not (ecc["salti_spiegati"] and any(v.get("senza_prezzi") for v in ecc["salti_spiegati"]))


def test_accetta_con_lettura_non_cambia_a_regime_spento(monkeypatch, tmp_path):
    """Chiave nulla in config: tutte le righe sono di prima, anche quelle che avrebbero tempi del periodo di conferma."""
    f = _file_proposte(monkeypatch, tmp_path)
    prop = json.loads(f.read_text(encoding="utf-8"))
    cfg = _cartella_config(tmp_path / "spento", dal=None)
    nuovo = dict(voci_vecchie(prop)[0], id="2024-10-24 12:30:00+00:00", ts_utc="2024-10-24 12:30:00+00:00")
    g = _con(tmp_path, prop, lambda q: (q.update(voci=voci_vecchie(q)), q["voci"].append(nuovo)))
    esito = EC.accetta("X", g, [v["id"] for v in json.loads(g.read_text("utf-8"))["voci"]
                                if v["campione_da_leggere"]], "lettore", dt.date(2026, 10, 18), cfg)
    assert esito["aggiunte"]["salti"] >= 1 and "periodo_di_conferma_lasciate" not in esito


def test_la_sessione_di_confine_la_decide_la_config_e_non_il_file(monkeypatch, tmp_path):
    """Difetto 3: con un «sessione_dal» alterato nel file una sessione di prima dell'istante, marcata senza prezzi,
    veniva accettata senza lettura. Ora il valore del file deve essere quello ricavato dal calendario; e una voce di
    sessione di prima, con il valore giusto, è rifiutata."""
    f, cfg = _file_proposte(monkeypatch, tmp_path), _cartella_config(tmp_path)
    prop = json.loads(f.read_text(encoding="utf-8"))
    oggi = dt.date(2026, 10, 18)
    prima = EC.voce_sessione_conferma({"sessione": "2024-10-02", "vuoto_iniziale_min": 168, "vuoto_finale_min": 0},
                                      EC.NON_CLASSIFICATA_CONFERMA, "")
    EC.verifica_voce_senza_prezzi(prima)
    with pytest.raises(ConfigError, match="prima del periodo di conferma"):
        EC.accetta_conferma("X", _con(tmp_path, prop, lambda q: q["voci"].append(prima)), "Claude", oggi, cfg)
    with pytest.raises(ConfigError, match="sessione_dal"):
        EC.accetta_conferma("X", _con(tmp_path, prop, lambda q: (q["voci"].append(prima),
                                                                 q["senza_prezzi"].update(sessione_dal="2024-09-01"))),
                            "Claude", oggi, cfg)
    for cattivo in ("non una data", 20241020, None):
        with pytest.raises(ConfigError, match="sessione_dal"):
            EC.accetta_conferma("X", _con(tmp_path, prop, lambda q: q["senza_prezzi"].update(sessione_dal=cattivo)),
                                "Claude", oggi, cfg)
    ecc = json.loads((cfg / "eccezioni" / "X.json").read_text(encoding="utf-8"))
    assert not ecc["sessioni_spiegate"]


def test_accetta_conferma_rifiuta_se_comune_asset_o_calendario_sono_cambiati(monkeypatch, tmp_path):
    """Difetto 7: le proposte portano gli sha256 della config con cui sono state fatte; se comune, asset o calendario
    cambiano prima dell'accettazione, le classi non valgono più. L'elenco sigillato (che l'accettazione stessa
    cambia) non conta."""
    f = _file_proposte(monkeypatch, tmp_path)
    oggi = dt.date(2026, 10, 18)
    for nome, percorso, modifica in (("comune", "comune.json", lambda t: t.replace('"seme": 1', '"seme": 2')),
                                     ("asset", "asset/X.json", lambda t: t.replace('"g"', '"h"')),
                                     ("calendario", "calendario/cal.json", lambda t: t.replace("{}", '{"x": 1}'))):
        cfg = _cartella_config(tmp_path / f"c_{nome}")
        (cfg / percorso).write_text(modifica((cfg / percorso).read_text(encoding="utf-8")), encoding="utf-8")
        assert (cfg / percorso).read_text("utf-8") != (_cartella_config(tmp_path / "ref") / percorso).read_text("utf-8")
        with pytest.raises(ConfigError, match=rf"config cambiata dopo le proposte \({nome}\)"):
            EC.accetta_conferma("X", f, "Claude", oggi, cfg)
    for togli in ("config_sha256", "comune"):
        q = json.loads(f.read_text(encoding="utf-8"))
        q.pop(togli) if togli == "config_sha256" else q["config_sha256"].pop(togli)
        g = tmp_path / f"senza_{togli}.json"
        g.write_text(json.dumps(q), encoding="utf-8")
        with pytest.raises(ConfigError, match="config_sha256|config cambiata"):
            EC.accetta_conferma("X", g, "Claude", oggi, _cartella_config(tmp_path / f"ok_{togli}"))
    EC.accetta_conferma("X", f, "Claude", oggi, _cartella_config(tmp_path / "giusta"))


def test_i_messaggi_di_accettazione_non_ripetono_valori_del_file_delle_proposte(monkeypatch, tmp_path):
    """Difetto 4: «dal_utc» e «asset» del file (anche in ``accetta``) non compaiono nel testo dell'errore, e la causa
    originale, che li citerebbe, non si concatena."""
    f, cfg = _file_proposte(monkeypatch, tmp_path), _cartella_config(tmp_path)
    prop = json.loads(f.read_text(encoding="utf-8"))
    oggi = dt.date(2026, 10, 18)
    for valore in (PREZZO, 9876, "2024-10-20 00:00:00", f"close {PREZZO}", f"2024-10-20 {PREZZO}"):
        # (testo non leggibile come istante, non un testo, senza fuso)
        with pytest.raises(ConfigError) as e:
            EC.accetta_conferma("X", _con(tmp_path, prop, lambda q: q["senza_prezzi"].update(dal_utc=valore)),
                                "Claude", oggi, cfg)
        assert "9876" not in str(e.value) and e.value.__cause__ is None
        assert e.value.__context__ is None or e.value.__suppress_context__
    g = _con(tmp_path, prop, lambda q: q.update(asset=PREZZO))
    for chiamata in (lambda: EC.accetta_conferma("X", g, "Claude", oggi, cfg),
                     lambda: EC.accetta("X", g, [], "lettore", oggi, cfg)):
        with pytest.raises(ConfigError, match="non di X") as e:
            chiamata()
        assert "9876" not in str(e.value)


def test_un_calendario_di_eventi_che_non_e_macro_non_arriva_nel_periodo_di_conferma(monkeypatch, tmp_path):
    """Difetto 8 (NOTA3 F3.3): un file EIA con eventi dall'istante di config darebbe ``evento_eia`` a un salto. Con il
    regime acceso è un errore di ``proponi``, prima di leggere i dati; con il regime spento, e per eventi di prima
    dell'istante, non cambia niente."""
    ora = ns("2024-10-23 14:30")
    eia = EC.CalendarioEventi(nome="eia", file="calendari/eia.csv", sha256="d" * 64,
                              tempi=np.array([ns("2024-10-16 14:30"), ora], np.int64))
    dati = scenario()
    dati.eventi = dati.eventi + [eia]
    with pytest.raises(ConfigError, match="«eia»: 1 eventi dal 2024-10-20 00:00:00\\+00:00") as e:
        esegui(EC, monkeypatch, tmp_path, dati, dal=DAL, interruzioni=INTERRUZIONI)
    assert "esiste solo il calendario ['macro']" in str(e.value) and "9876" not in str(e.value)
    vecchio = dataclasses_replace_eia(eia, [ns("2024-10-09 14:30"), ns("2024-10-16 14:30")])
    dati.eventi = dati.eventi[:-1] + [vecchio]
    esegui(EC, monkeypatch, tmp_path, dati, dal=DAL, interruzioni=INTERRUZIONI)
    dati.eventi = dati.eventi[:-1] + [eia]
    esegui(EC, monkeypatch, tmp_path, dati, dal=None)       # regime spento: come prima, nessun controllo
    EC.verifica_gruppi_evento_conferma([eia], None)
    with pytest.raises(ConfigError, match="«eia»"):
        EC.verifica_gruppi_evento_conferma([eia], _regime())
    EC.verifica_gruppi_evento_conferma([EC.CalendarioEventi(nome="macro", file="m.csv", sha256="e" * 64,
                                                            tempi=np.array([ora], np.int64))], _regime())


def dataclasses_replace_eia(ev: EC.CalendarioEventi, tempi: list[int]) -> EC.CalendarioEventi:
    """Lo stesso calendario con altri tempi."""
    import dataclasses
    return dataclasses.replace(ev, tempi=np.array(tempi, np.int64))


def test_il_modulo_dichiara_quattro_comandi_e_l_interpretazione_di_d3_1():
    """Difetti 9 e 10: la documentazione dice tutto quello che c'è."""
    doc = EC.__doc__
    for nome in ("proponi-eccezioni", "accetta-eccezioni", "accetta-eccezioni-conferma", "sigilla-a-mano"):
        assert f"``{nome}``" in doc, nome
    assert "Quattro comandi" in doc and "Due comandi" not in doc
    assert "da confermare a Dennis" in doc and "date EFFETTIVE" in doc and "03/10/2025" in doc
    assert "da confermare a Dennis" in EC.leggi_eventi.__doc__


def test_una_barra_sul_confine_non_porta_il_suo_close_nel_contesto_di_una_voce_di_prima(monkeypatch, tmp_path):
    """Mutazione sopravvissuta (a): con ``side="right"`` il close della riga che sta ESATTAMENTE sull'istante di config
    entrava nelle «barre dopo» di un salto del minuto prima. Qui il confine è alle 00:00 del 22/10, che ha una barra,
    e il salto è alle 23:58 del 21/10: dopo di lui, nelle righe di prima, resta una sola barra (le 23:59)."""
    dal = "2024-10-22T00:00:00+00:00"
    dati = scenario()
    modello = next(s for s in dati.misure["salti"]["oltre_soglia"] if s["ts_utc"].startswith("2024-10-08 15:07"))
    dati.misure["salti"]["oltre_soglia"].append(dict(modello, ts_utc="2024-10-21 23:58:00+00:00"))
    ts = dati.tab.column("ts").cast(pa.int64()).to_numpy()
    assert ns(dal.replace("T", " ")[:16]) in set(ts.tolist()) and ns("2024-10-21 23:59") in set(ts.tolist())
    p = esegui(EC, monkeypatch, tmp_path, dati, dal=dal, interruzioni=INTERRUZIONI[1:])
    voce = next(v for v in p["voci"] if v["id"] == "2024-10-21 23:58:00+00:00")
    assert "prova" in voce and voce["contesto"]["ts_dopo"] == ["2024-10-21 23:59:00+00:00"]
    assert len(voce["contesto"]["close_dopo"]) == 1


def test_il_vuoto_sotto_soglia_non_conta_ne_per_l_iniziale_ne_per_il_finale():
    """Mutazione sopravvissuta (d): la sessione è fuori norma per un solo vuoto; l'altro, sotto la soglia dello step 1
    (60 minuti), non va spiegato. Se contasse (soglia a zero) la sessione resterebbe non classificata."""
    c, r = cal(), _regime()
    # iniziale dichiarato (180 minuti, nell'arresto), finale di 30 minuti sotto soglia e non dichiarato
    sess, ts, inst = _righe_sessione("2024-10-29", "2024-10-29 01:00", "2024-10-29 20:29")
    x = dict(SESSIONE_BUCA, vuoto_finale_min=30)
    assert EC._vuoti_estremi(x, c, sess, ts, VUOTO) == [(ns("2024-10-28 22:00"), ns("2024-10-29 01:00"))]
    assert EC.classe_sessione_conferma(x, None, c, sess, ts, inst, VUOTO, r, R)[0] == EC.INTERRUZIONE
    # finale dichiarato (un arresto di fine sessione), iniziale di 30 minuti sotto soglia e non dichiarato
    fine = dict(INTERRUZIONI[2], id="chiusura_anticipata", da="2024-10-29T18:00:00+00:00", a="2024-10-29T21:00:00+00:00")
    regime = EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, [fine]))
    sess, ts, inst = _righe_sessione("2024-10-29", "2024-10-28 22:30", "2024-10-29 17:59")
    x = {"sessione": "2024-10-29", "vuoto_iniziale_min": 30, "vuoto_finale_min": 180, "spiegata": False}
    assert EC._vuoti_estremi(x, c, sess, ts, VUOTO) == [(ns("2024-10-29 18:00"), ns("2024-10-29 21:00"))]
    assert EC.classe_sessione_conferma(x, None, c, sess, ts, inst, VUOTO, regime, R)[0] == EC.INTERRUZIONE
    # e se il vuoto sotto soglia passa la soglia, va spiegato anche lui
    x = dict(x, vuoto_iniziale_min=90)
    sess, ts, inst = _righe_sessione("2024-10-29", "2024-10-28 23:30", "2024-10-29 17:59")
    assert EC.classe_sessione_conferma(x, None, c, sess, ts, inst, VUOTO, regime, R)[0] == EC.NON_CLASSIFICATA_CONFERMA


def test_la_classe_evento_ha_un_nome_che_inizia_con_una_lettera():
    """Mutazione sopravvissuta (b): ``match`` al posto di ``fullmatch`` accettava un nome seguito da altro testo."""
    for cattiva in ("evento_macro 9876.5", "evento_macro.9876", "evento_macro,", "evento_macro\n", "evento_1macro"):
        with pytest.raises(ConfigError, match="classe che le proposte non producono"):
            EC.verifica_voce_senza_prezzi(dict(_voce_buona("salto"), classe=cattiva))
    EC.verifica_voce_senza_prezzi(dict(_voce_buona("salto"), classe="evento_macro2"))


def test_la_barra_dentro_una_chiusura_ferma_anche_lo_step_1_vero():
    """Difetto 5: nel flusso vero la barra «altrove» ferma lo step 1 (``ControlloFallito``) prima ancora che ``proponi``
    arrivi a ``voci_della_finestra``, anche in modo «raccogli». Il controllo di ``voci_della_finestra`` è una difesa se
    quel controllo cambiasse (provata sopra con ``calcola_da`` simulato); il messaggio, dopo l'oscuramento, ha solo
    istanti."""
    sc = _scenario_step1()
    altrove = int(pd.Timestamp("2024-11-14 16:30").tz_localize("America/Chicago").tz_convert("UTC").value)
    assert altrove > sc.oscura
    b = sc.barre
    ts = np.sort(np.r_[b.ts, altrove])
    i = np.searchsorted(b.ts, altrove)
    def con(x, valore):
        return np.insert(x, i, valore)
    from pipeline.comune.fonti import Barre
    barre = Barre(ts=ts, open=con(b.open, b.close[i - 1]), high=con(b.high, b.close[i - 1] + 0.1),
                  low=con(b.low, b.close[i - 1] - 0.1), close=con(b.close, b.close[i - 1]),
                  volume=con(b.volume, 3), inst=con(b.inst, b.inst[i - 1]))
    par = S1.Parametri(buco_max_min=30, quote_eta_max_min=5, spread_max_tick=50, salto_k_atr=20, salto_barre_atr=60,
                       vuoto_estremo_min=VUOTO, tolleranza_griglia=1e-6, oscura_dal_ns=sc.oscura)
    with pytest.raises(S1.ControlloFallito, match="nessuna barra dentro una chiusura") as e:
        S1.calcola(barre, sc.quote, sc.c, sc.d0, sc.d1, sc.ricerca, sc.negoziato, {7: "XZ4", 8: "XG5", 9: "XH5"},
                   sc.spec, sc.spec, S1.Eccezioni(frozenset(), frozenset(), {}), par, {"15": 94}, None, True)
    assert "1 dentro una chiusura" in str(e.value) and not ha_un_decimale(str(e.value))


def test_il_motivo_di_una_scadenza_non_calcolabile_ha_un_anno_e_un_mese():
    """Mutazione sopravvissuta (n10): il testo di ``classe_sessione`` per un giorno di scadenza non calcolabile cita
    «anno-mese» (nessuna sessione aperta nell'ultima settimana di 2024-10): non è un prezzo e deve passare."""
    x = {"sessione": "2024-10-31", "vuoto_iniziale_min": 120, "vuoto_finale_min": 0}
    v = EC.voce_sessione_conferma(x, EC.NON_CLASSIFICATA_CONFERMA,
                                  "giorno di scadenza non calcolabile: nessuna sessione aperta nell'ultima settimana di 2024-10")
    EC.verifica_voce_senza_prezzi(v)
    with pytest.raises(ConfigError, match="niente prezzi"):
        EC.verifica_voce_senza_prezzi(dict(v, motivo=v["motivo"] + "-9876"))


@pytest.mark.parametrize("valore", ["vero", "true", False, 1])
def test_il_flag_senza_prezzi_deve_essere_il_booleano_vero(valore):
    """Mutazione sopravvissuta (k3): un testo «vero» passa il controllo dei soli testi e booleani, ma non è ``True``."""
    with pytest.raises(ConfigError):
        EC.verifica_voce_senza_prezzi(dict(_voce_buona("salto"), senza_prezzi=valore))


def test_i_testi_dichiarati_in_config_vengono_dalla_config_dell_asset_e_dei_calendari():
    """Mutazioni sopravvissute (f1, f3): fonte e decisione della scadenza e i nomi dei file dei calendari di eventi, con
    le loro cifre, passano solo perché la config li dichiara."""
    regola = dict(REGOLA_SCADENZA, fonte="https://esempio.test/regola-2024", decisione="decisione n. 7 del 2024-10-01")
    cfg = configurazione(DAL, INTERRUZIONI)
    cfg.attivo.dati["ricerca"]["scadenze_nel_continuo"] = regola
    cfg.comune.dati["input"]["eventi"]["macro"] = [{"file": "calendari/cpi_2010_2025.csv"}]
    dich = EC.dichiarati_della_config(cfg.comune, EC.RegimeSenzaPrezzi.da_config(cfg), cfg.attivo)
    assert {"https://esempio.test/regola-2024", "decisione n. 7 del 2024-10-01", "calendari/cpi_2010_2025.csv"} <= \
        set(dich.testi)
    x = {"sessione": "2024-10-25", "vuoto_iniziale_min": 0, "vuoto_finale_min": 360, "spiegata": False}
    sess, ts, inst = _righe_sessione("2024-10-25", "2024-10-24 22:00", "2024-10-25 14:58")
    classe, testo = EC.classe_sessione_conferma(x, Nodo(regola, "t"), cal(), sess, ts, inst, VUOTO, _regime(), R)
    assert classe == EC.SCADENZA
    scadenza = EC.voce_sessione_conferma(x, classe, testo)
    EC.verifica_voce_senza_prezzi(scadenza, dich)
    with pytest.raises(ConfigError, match="niente prezzi"):
        EC.verifica_voce_senza_prezzi(scadenza, _dichiarati())
    evento = EC.voce_salto_conferma("2024-10-24 12:30:00+00:00", "evento_macro",
                                    "evento_macro: 2024-10-24 12:30 UTC, calendari/cpi_2010_2025.csv (sha256 aaaaaaaaaaaa…)")
    EC.verifica_voce_senza_prezzi(evento, dich)
    with pytest.raises(ConfigError, match="niente prezzi"):
        EC.verifica_voce_senza_prezzi(evento, _dichiarati())
    cfg.attivo.dati["ricerca"]["scadenze_nel_continuo"] = None       # asset senza scadenze (GC): nessun testo di regola
    assert not {"https://esempio.test/regola-2024"} & set(
        EC.dichiarati_della_config(cfg.comune, EC.RegimeSenzaPrezzi.da_config(cfg), cfg.attivo).testi)


def test_i_confini_dell_istante_sono_inclusi_per_eventi_e_barre_dentro_una_chiusura(monkeypatch, tmp_path):
    """Mutazioni sopravvissute (e2, w1): un evento non macro ESATTAMENTE sull'istante di config, o una barra dentro una
    chiusura esattamente sull'istante, sono già del periodo di conferma."""
    eia = EC.CalendarioEventi(nome="eia", file="calendari/eia.csv", sha256="d" * 64,
                              tempi=np.array([ns("2024-10-16 14:30"), ns(DAL[:10] + " 00:00")], np.int64))
    with pytest.raises(ConfigError, match="«eia»: 1 eventi"):
        EC.verifica_gruppi_evento_conferma([eia], _regime())
    dati = scenario()
    dati.misure["barre_fuori_sessione_escluse"].append(
        {"ts_utc": DAL.replace("T", " "), "posizione": "altrove", "volume": 7, "open": 9876.5, "close": 9877.5,
         "sigillata": False})
    with pytest.raises(ConfigError, match=r"1 barre fuori sessione dal .* dentro una chiusura"):
        esegui(EC, monkeypatch, tmp_path, dati, dal=DAL, interruzioni=INTERRUZIONI)


def test_un_interruzione_spiega_solo_i_mercati_che_dichiara():
    """Un guasto dei soli metalli non spiega i salti degli altri mercati, che hanno lavorato normalmente."""
    solo_y = [dict(v, mercati=["Y"]) for v in INTERRUZIONI]
    regime = EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, [INTERRUZIONI[0], solo_y[1], solo_y[2]]))
    assert [i.id for i in regime.per_asset("X").interruzioni] == ["sospensione_sessione"]
    assert [i.id for i in regime.per_asset("Y").interruzioni] == ["ritardo_apertura", "arresto_breve"]
    assert regime.per_asset("Z").interruzioni == ()
    t = ns("2024-10-30 14:10")
    assert EC.classe_salto_conferma(t, False, [], INIZI, NESSUN_ROLL, regime.per_asset("Y"), R)[0] == EC.INTERRUZIONE
    assert EC.classe_salto_conferma(t, False, [], INIZI, NESSUN_ROLL, regime.per_asset("X"), R)[0] == \
        EC.NON_CLASSIFICATA_CONFERMA


def test_proponi_usa_le_sole_interruzioni_dell_asset(monkeypatch, tmp_path):
    """proponi passa alla classificazione il regime filtrato per l'asset; il blocco senza_prezzi porta l'elenco intero
    (lo rifà accetta_conferma dalla config)."""
    visti = {}
    vero = EC.voci_della_finestra

    def spia(*args):
        visti["regime"] = args[-1]
        return vero(*args)

    monkeypatch.setattr(EC, "voci_della_finestra", spia)
    solo_y = [INTERRUZIONI[0], dict(INTERRUZIONI[1], mercati=["Y"]), INTERRUZIONI[2]]
    prop = esegui(EC, monkeypatch, tmp_path, scenario(), dal=DAL, interruzioni=solo_y)
    assert [i.id for i in visti["regime"].interruzioni] == ["sospensione_sessione", "arresto_breve"]
    assert prop["senza_prezzi"]["interruzioni_dichiarate"] == [v["id"] for v in solo_y]


# ---------------------------------------------------------------------------------------------------------------------
# Revisione R1 (20/10): difetti bassi chiusi
# ---------------------------------------------------------------------------------------------------------------------

def test_proponi_rifiuta_un_interruzione_con_un_mercato_senza_config(monkeypatch, tmp_path):
    """Un «MGC» al posto di «GC» non corrisponde a nessun asset: ``per_asset`` lo scarterebbe e l'interruzione
    sparirebbe in silenzio. Errore duro prima di leggere dati, col nome sbagliato nel messaggio."""
    sbagliata = [dict(INTERRUZIONI[0], mercati=["X", "MGC"])] + INTERRUZIONI[1:]
    with pytest.raises(ConfigError, match=r"sospensione_sessione.*MGC"):
        esegui(EC, monkeypatch, tmp_path, scenario(), dal=DAL, interruzioni=sbagliata)
    esegui(EC, monkeypatch, tmp_path, scenario(), dal=DAL, interruzioni=INTERRUZIONI)        # i nomi giusti passano


def test_accetta_conferma_rifiuta_un_interruzione_con_un_mercato_senza_config(monkeypatch, tmp_path):
    """Lo stesso controllo al sigillo, contro gli asset della cartella di config che accetta (qui solo X)."""
    f = _file_proposte(monkeypatch, tmp_path)
    cfg = _cartella_config(tmp_path / "mgc")
    comune = json.loads((cfg / "comune.json").read_text(encoding="utf-8"))
    comune["eccezioni_proposte"]["interruzioni_dichiarate"][1]["mercati"] = ["MGC"]
    (cfg / "comune.json").write_text(json.dumps(comune), encoding="utf-8")
    with pytest.raises(ConfigError, match=r"ritardo_apertura.*MGC"):
        EC.accetta_conferma("X", f, "Claude", dt.date(2026, 10, 20), cfg)
    vuota = _cartella_config(tmp_path / "senza_asset")
    (vuota / "asset" / "X.json").rename(vuota / "X.json")
    with pytest.raises(ConfigError, match="asset"):
        EC.verifica_mercati_noti(EC.RegimeSenzaPrezzi.da_config(configurazione(DAL, INTERRUZIONI)), vuota)


def test_una_sessione_che_contiene_l_istante_vale_tutta_come_periodo_di_conferma(monkeypatch, tmp_path):
    """Docstring di ``sessione_dal``: con l'istante a metà della sessione del 29/10 (fuori norma: 180 minuti di vuoto
    iniziale, prima dell'istante) la sessione intera è del periodo di conferma, senza prezzi né prova. Il mutante
    ``>=`` → ``>`` sul confine delle sessioni la tratterebbe come una sessione di prima."""
    dal = "2024-10-29T15:00:00+00:00"
    p = esegui(EC, monkeypatch, tmp_path, scenario(), dal=dal, interruzioni=INTERRUZIONI[2:])
    assert p["senza_prezzi"]["sessione_dal"] == "2024-10-29"
    voce = next(v for v in p["voci"] if v["tipo"] == "sessione" and v["sessione"] == "2024-10-29")
    assert voce.get("senza_prezzi") is True and "prova" not in voce
    assert voce["classe"] == EC.NON_CLASSIFICATA_CONFERMA        # il ritardo d'apertura non è fra le dichiarate
    prima = next(v for v in p["voci"] if v["tipo"] == "sessione" and v["sessione"] == "2024-10-25")
    assert "prova" in prima and "senza_prezzi" not in prima
