"""Test dello strumento delle proposte di eccezione (pipeline/s01_dati/eccezioni.py) su dati sintetici, file solo in tmp_path."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from pipeline.s01_dati import eccezioni as EC
from pipeline.comune.calendario import NS_MIN, Calendario
from pipeline.comune.config import ConfigError, Nodo
from pipeline.s01_dati.s1_2_continui import Eccezioni

R = EC.Regole(minuti_dopo_l_evento=2, riapertura_entro_minuti=2, barre_prima=5, barre_dopo=10, quota_campione=0.10,
              minimo_campione=5, seme=1, k_salto=20.0)


def cal(speciali=None) -> Calendario:
    """Calendario sintetico tipo CME (17:00-16:00 di Chicago, lunedì-venerdì), coperto dal 2017 al 2025."""
    return Calendario(fuso=ZoneInfo("America/Chicago"), apertura=dt.time(17, 0), chiusura=dt.time(16, 0),
                      giorni=frozenset(range(5)), speciali=speciali or {}, pause=(),
                      copertura=((dt.date(2017, 1, 1), dt.date(2025, 12, 31)),))


def ns(testo: str) -> int:
    return int(pd.Timestamp(testo, tz="UTC").value)


def salto(rend: float = 30.0, close: float = 101.0, prec: float | None = 100.0, chiusura: bool = False) -> dict:
    return {"rendimento_su_scala": rend, "range_su_scala": rend, "close": close, "close_precedente": prec,
            "dopo_una_chiusura": chiusura}


EVENTI = [EC.CalendarioEventi(nome="macro", file="cpi.csv", sha256="a" * 64,
                              tempi=np.array([ns("2024-10-10 12:30")], np.int64))]


def test_salto_nel_minuto_di_un_evento_o_subito_dopo():
    inizi = np.array([ns("2024-10-09 22:00")], np.int64)
    for minuto, attesa in (("12:30", "evento_macro"), ("12:32", "evento_macro"), ("12:33", EC.DA_SPIEGARE),
                           ("12:29", EC.DA_SPIEGARE)):
        classe, _ = EC.classe_salto(salto(), ns(f"2024-10-10 {minuto}"), EVENTI, inizi, "tiene", R)
        assert classe == attesa, minuto


def test_riapertura_solo_vicino_al_primo_minuto_aperto():
    inizi = np.array([ns("2024-10-27 22:00")], np.int64)
    assert EC.classe_salto(salto(chiusura=True), ns("2024-10-27 22:00"), EVENTI, inizi, "tiene", R)[0] == "riapertura"
    classe, perche = EC.classe_salto(salto(chiusura=True), ns("2024-10-27 22:05"), EVENTI, inizi, "tiene", R)
    assert classe == EC.DA_SPIEGARE and "lontano" in perche
    assert EC.classe_salto(salto(chiusura=False), ns("2024-10-27 22:00"), EVENTI, inizi, "tiene", R)[0] == EC.DA_SPIEGARE


def test_un_salto_del_close_che_non_tiene_resta_da_spiegare_anche_su_un_evento():
    s = salto(close=101.0, prec=100.0)
    assert EC.tenuta(s, {"close_dopo": [100.9, 101.1, 101.0]}, R.k_salto) == "tiene"
    assert EC.tenuta(s, {"close_dopo": [100.0, 100.1, 99.9]}, R.k_salto) == "non_tiene"
    assert EC.tenuta(s, {"close_dopo": []}, R.k_salto) == "non_verificabile"
    assert EC.tenuta(salto(rend=3.0), {"close_dopo": []}, R.k_salto) == "non_serve"
    for livello in ("non_tiene", "non_verificabile"):
        classe, _ = EC.classe_salto(s, ns("2024-10-10 12:30"), EVENTI, np.empty(0, np.int64), livello, R)
        assert classe == EC.DA_SPIEGARE


def test_contesto_salta_i_minuti_riempiti():
    ts = np.arange(ns("2024-10-10 12:25"), ns("2024-10-10 12:40"), NS_MIN, dtype=np.int64)
    close = np.arange(ts.size, dtype=float) + 100.0
    vero = np.ones(ts.size, bool)
    vero[[3, 7]] = False
    ctx = EC.contesto(ts, close, vero, int(ts[5]), 2, 3)
    assert ctx["close_prima"] == [102.0, 104.0] and ctx["close_dopo"] == [106.0, 108.0, 109.0]
    with pytest.raises(ConfigError):
        EC.contesto(ts, close, vero, int(ts[3]), 2, 3)


def test_giorno_di_scadenza_e_l_ultima_sessione_entro_l_ultimo_venerdi():
    c = cal(speciali={dt.date(2024, 3, 29): ()})          # venerdì santo chiuso
    assert EC.ultima_sessione_entro_l_ultimo_venerdi(c, 2024, 9) == dt.date(2024, 9, 27)
    assert EC.ultima_sessione_entro_l_ultimo_venerdi(c, 2024, 10) == dt.date(2024, 10, 25)
    assert EC.ultima_sessione_entro_l_ultimo_venerdi(c, 2024, 3) == dt.date(2024, 3, 28)
    assert EC.ultima_sessione_entro_l_ultimo_venerdi(c, 2024, 5) == dt.date(2024, 5, 31)


REGOLA = Nodo({"regola": "ultima_sessione_entro_l_ultimo_venerdi_del_mese",
               "fine_negoziazione": {"ora": "16:00", "fuso": "Europe/London"}, "ultima_barra_entro_minuti": 30,
               "fonte": "sintetica", "decisione": "test"}, "test")


def _righe_scadenza(ultima: str, nuovo: int = 2):
    """Due sessioni: il 27/09/2024 (contratto 1, ultima barra a ``ultima`` UTC) e il 30/09 (contratto ``nuovo``)."""
    ts = np.r_[np.arange(ns("2024-09-27 13:00"), ns(f"2024-09-27 {ultima}") + NS_MIN, NS_MIN),
               np.arange(ns("2024-09-29 22:00"), ns("2024-09-29 22:10"), NS_MIN)].astype(np.int64)
    n1 = int(np.sum(ts < ns("2024-09-28 00:00")))
    sess = np.r_[np.full(n1, np.datetime64("2024-09-27", "D")), np.full(ts.size - n1, np.datetime64("2024-09-30", "D"))]
    inst = np.r_[np.full(n1, 1), np.full(ts.size - n1, nuovo)].astype(np.int64)
    return sess, ts, inst


VUOTO = 60   # soglia dello step 1 (comune.json → sessione_vuoto_estremo_min)


def test_scadenza_nel_continuo_solo_con_la_regola_il_cambio_e_l_ultima_barra_al_suo_posto():
    c = cal()
    x = {"sessione": "2024-09-27", "vuoto_iniziale_min": 0, "vuoto_finale_min": 360, "spiegata": False}
    classe, testo = EC.classe_sessione(x, REGOLA, c, *_righe_scadenza("14:58"), VUOTO)   # 16:00 di Londra = 15:00 UTC
    assert classe == EC.SCADENZA and "contratto 1" in testo and "contratto 2" in testo
    assert EC.classe_sessione(x, REGOLA, c, *_righe_scadenza("13:59"), VUOTO)[0] == EC.DA_SPIEGARE
    assert EC.classe_sessione(x, REGOLA, c, *_righe_scadenza("14:58", nuovo=1), VUOTO)[0] == EC.DA_SPIEGARE
    assert EC.classe_sessione(x, None, c, *_righe_scadenza("14:58"), VUOTO)[0] == EC.DA_SPIEGARE
    altro = dict(x, sessione="2024-09-26")
    assert EC.classe_sessione(altro, REGOLA, c, *_righe_scadenza("14:58"), VUOTO)[0] == EC.DA_SPIEGARE
    assert EC.classe_sessione({"sessione": "2024-09-27", "vuota": True, "spiegata": False}, REGOLA, c,
                              *_righe_scadenza("14:58"), VUOTO)[0] == EC.DA_SPIEGARE


def test_la_scadenza_non_spiega_un_vuoto_iniziale():
    """Voce 12 di ERRATA: BTC 25/11/2022 era fuori norma per 168 minuti senza barre all'inizio, con 1 minuto di vuoto
    finale, ed era finita in classe scadenza; BTC 26/01/2018 aveva anche 118 minuti di vuoto iniziale."""
    c = cal()
    for v_ini, v_fin in ((168, 1), (118, 360), (0, VUOTO)):
        x = {"sessione": "2024-09-27", "vuoto_iniziale_min": v_ini, "vuoto_finale_min": v_fin, "spiegata": False}
        classe, motivo = EC.classe_sessione(x, REGOLA, c, *_righe_scadenza("14:58"), VUOTO)
        assert classe == EC.DA_SPIEGARE and "vuoto iniziale" in motivo, (v_ini, v_fin)
    x = {"sessione": "2024-09-27", "vuoto_iniziale_min": VUOTO, "vuoto_finale_min": VUOTO + 1, "spiegata": False}
    assert EC.classe_sessione(x, REGOLA, c, *_righe_scadenza("14:58"), VUOTO)[0] == EC.SCADENZA


def test_campione_deterministico_minimo_e_quota():
    voci = [{"classe": "evento_macro"} for _ in range(30)] + [{"classe": "riapertura"} for _ in range(3)] \
        + [{"classe": EC.DA_SPIEGARE} for _ in range(4)]
    for v in voci:
        v["campione_da_leggere"] = False
    EC._campione(voci, R)
    scelti = [i for i, v in enumerate(voci) if v["campione_da_leggere"]]
    assert sum(voci[i]["classe"] == "evento_macro" for i in scelti) == 5
    assert sum(voci[i]["classe"] == "riapertura" for i in scelti) == 3
    assert not any(voci[i]["classe"] == EC.DA_SPIEGARE for i in scelti)
    voci2 = [dict(v, campione_da_leggere=False) for v in voci]
    EC._campione(voci2, R)
    assert scelti == [i for i, v in enumerate(voci2) if v["campione_da_leggere"]]


def _proposte(tmp_path: Path, verifica: bool = False) -> Path:
    voci = [{"tipo": "salto", "id": "2024-10-10 12:30:00+00:00", "ts_utc": "2024-10-10 12:30:00+00:00",
             "classe": "evento_macro", "spiegazione": "evento", "campione_da_leggere": True},
            {"tipo": "salto", "id": "2024-10-27 22:00:00+00:00", "ts_utc": "2024-10-27 22:00:00+00:00",
             "classe": "riapertura", "spiegazione": "riapertura", "campione_da_leggere": False},
            {"tipo": "barra_fuori_sessione", "id": "2024-11-15 22:00:00+00:00", "ts_utc": "2024-11-15 22:00:00+00:00",
             "posizione": "al_minuto_di_chiusura", "classe": "bordo_al_minuto_di_chiusura", "spiegazione": "bordo",
             "campione_da_leggere": True},
            {"tipo": "sessione", "id": "2024-09-27", "sessione": "2024-09-27", "classe": EC.SCADENZA,
             "spiegazione": "scadenza", "campione_da_leggere": True},
            {"tipo": "salto", "id": "2024-10-07 22:33:00+00:00", "ts_utc": "2024-10-07 22:33:00+00:00",
             "classe": EC.DA_SPIEGARE, "spiegazione": "", "campione_da_leggere": False}]
    f = tmp_path / ("X_prova_verifica.json" if verifica else "X_prova.json")
    f.write_text(json.dumps({"asset": "X", "ignora_sigillate": verifica, "voci": voci}), encoding="utf-8")
    return f


def _config(tmp_path: Path) -> Path:
    (tmp_path / "cfg" / "eccezioni").mkdir(parents=True)
    (tmp_path / "cfg" / "eccezioni" / "X.json").write_text(json.dumps(
        {"descrizione": "x", "salti_spiegati": [], "sessioni_spiegate": [], "barre_fuori_sessione_spiegate": []}),
        encoding="utf-8")
    # accetta legge da comune.json l'istante del periodo di conferma (eccezioni_proposte.solo_tempi_dal, chiave
    # obbligatoria): qui il regime è spento, come per tutte le proposte della scoperta
    (tmp_path / "cfg" / "comune.json").write_text(json.dumps(
        {"eccezioni_proposte": {"solo_tempi_dal": None, "interruzioni_dichiarate": []}}), encoding="utf-8")
    return tmp_path / "cfg"


def test_accetta_solo_col_campione_letto_e_mai_le_voci_da_spiegare(tmp_path: Path):
    f, cfg = _proposte(tmp_path), _config(tmp_path)
    letti = ["2024-10-10 12:30:00+00:00", "2024-11-15 22:00:00+00:00", "2024-09-27"]
    oggi = dt.date(2026, 10, 12)
    with pytest.raises(ConfigError, match="campione non letto"):
        EC.accetta("X", f, letti[:2], "lettore", oggi, cfg)
    with pytest.raises(ConfigError, match="non stanno nelle proposte"):
        EC.accetta("X", f, letti + ["2030-01-01"], "lettore", oggi, cfg)
    with pytest.raises(ConfigError, match="chi ha letto"):
        EC.accetta("X", f, letti, " ", oggi, cfg)
    with pytest.raises(ConfigError, match="non di Y"):
        EC.accetta("Y", f, letti, "lettore", oggi, cfg)
    with pytest.raises(ConfigError, match="verifica"):
        EC.accetta("X", _proposte(tmp_path, verifica=True), letti, "lettore", oggi, cfg)
    esito = EC.accetta("X", f, letti, "lettore", oggi, cfg)
    assert esito["aggiunte"] == {"salti": 2, "barre": 1, "sessioni": 1}
    assert esito["da_spiegare_lasciate"] == ["2024-10-07 22:33:00+00:00"]
    ecc = json.loads((cfg / "eccezioni" / "X.json").read_text(encoding="utf-8"))
    assert "2024-10-07 22:33:00+00:00" not in {v["ts_utc"] for v in ecc["salti_spiegati"]}
    assert all("lettore" in v["aggiunto"] and "sha256" in v["aggiunto"] for v in ecc["salti_spiegati"])
    e = Eccezioni.da_config(Nodo(ecc, "X.json"))
    assert len(e.salti) == 2 and e.sessioni == {dt.date(2024, 9, 27)} and len(e.fuori_sessione) == 1
    with pytest.raises(ConfigError, match="già nell'elenco"):
        EC.accetta("X", f, letti, "lettore", oggi, cfg)


def _proposte_complete(tmp_path: Path) -> tuple[Path, Path, Path]:
    """Proposte con evidenza, una voce da spiegare; cartelle di config e di proposte in tmp_path."""
    prova_salto = {"open": 1.0, "high": 1.2, "low": 0.9, "close": 1.1, "volume": 50, "close_precedente": 1.0,
                   "rendimento_su_scala": 25.0, "range_su_scala": 30.0, "scala_bp": 4.0, "contiguo": True,
                   "dopo_una_chiusura": False}
    voci = [{"tipo": "salto", "id": "2024-10-10 12:30:00+00:00", "ts_utc": "2024-10-10 12:30:00+00:00",
             "classe": "evento_macro", "motivo": "evento", "spiegazione": "evento", "campione_da_leggere": True,
             "prova": prova_salto, "contesto": {"close_prima": [1.0], "close_dopo": [1.1]}, "livello": "tiene"},
            {"tipo": "sessione", "id": "2024-09-27", "sessione": "2024-09-27", "classe": EC.SCADENZA,
             "spiegazione": "scadenza", "campione_da_leggere": False, "motivo": "",
             "prova": {"vuoto_iniziale_min": 0, "vuoto_finale_min": 360}},
            {"tipo": "salto", "id": "2024-10-07 22:33:00+00:00", "ts_utc": "2024-10-07 22:33:00+00:00",
             "classe": EC.DA_SPIEGARE, "motivo": "", "spiegazione": "", "campione_da_leggere": False,
             "prova": prova_salto, "contesto": {"close_prima": [1.0], "close_dopo": [1.0]}, "livello": "non_tiene"}]
    cprop = tmp_path / "proposte"
    cprop.mkdir()
    f = cprop / "X_2024-09-16_2024-11-29.json"
    f.write_text(json.dumps({"asset": "X", "ignora_sigillate": False, "voci": voci}), encoding="utf-8")
    return f, _config(tmp_path), cprop


def test_accetta_registra_chi_ha_letto_ogni_voce(tmp_path: Path):
    f, cfg, _cprop = _proposte_complete(tmp_path)
    EC.accetta("X", f, ["2024-10-10 12:30:00+00:00", "2024-09-27"], "lettore", dt.date(2026, 10, 12), cfg)
    ecc = json.loads((cfg / "eccezioni" / "X.json").read_text(encoding="utf-8"))
    assert ecc["salti_spiegati"][0]["ts_utc"] == "2024-10-10T12:30:00+00:00"          # formato delle voci a mano
    assert ecc["salti_spiegati"][0]["letta"] and ecc["salti_spiegati"][0]["nel_campione"]
    assert ecc["sessioni_spiegate"][0]["letta"] and not ecc["sessioni_spiegate"][0]["nel_campione"]
    assert "2 su 2" in ecc["salti_spiegati"][0]["aggiunto"]


def test_sigilla_a_mano_solo_le_voci_da_spiegare_con_una_spiegazione_vera(tmp_path: Path):
    f, cfg, cprop = _proposte_complete(tmp_path)
    oggi = dt.date(2026, 10, 12)
    testo = ("Shock comune a più mercati nello stesso minuto, volume 30 volte la mediana; il livello non tiene ma la "
             "barra non è una stampa isolata: movimento vero, resta com'è.")

    def mano(voci, autore="Claude"):
        m = tmp_path / "mano.json"
        m.write_text(json.dumps({"asset": "X", "autore": autore, "proposte": f.name, "voci": voci}), encoding="utf-8")
        return m
    with pytest.raises(ConfigError, match="non è fra le voci da spiegare"):
        EC.aggiungi_a_mano("X", mano([{"id": "2024-10-10 12:30:00+00:00", "spiegazione": testo}]), oggi, cfg, cprop)
    with pytest.raises(ConfigError, match="troppo corta"):
        EC.aggiungi_a_mano("X", mano([{"id": "2024-10-07 22:33:00+00:00", "spiegazione": "vero"}]), oggi, cfg, cprop)
    with pytest.raises(ConfigError, match="autore"):
        EC.aggiungi_a_mano("X", mano([{"id": "2024-10-07 22:33:00+00:00", "spiegazione": testo}], " "), oggi, cfg,
                           cprop)
    esito = EC.aggiungi_a_mano("X", mano([{"id": "2024-10-07 22:33:00+00:00", "spiegazione": testo}]), oggi, cfg, cprop)
    assert esito["aggiunte"]["salti"] == 1 and esito["ancora_da_spiegare"] == []
    ecc = json.loads((cfg / "eccezioni" / "X.json").read_text(encoding="utf-8"))
    v = ecc["salti_spiegati"][0]
    assert v["classe"] == "spiegata_a_mano" and v["letta"] and "a mano" in v["aggiunto"]
    with pytest.raises(ConfigError, match="già nell'elenco"):
        EC.aggiungi_a_mano("X", mano([{"id": "2024-10-07 22:33:00+00:00", "spiegazione": testo}]), oggi, cfg, cprop)


def test_campione_per_revisione_deterministico_con_evidenza(tmp_path: Path):
    f, cfg, cprop = _proposte_complete(tmp_path)
    d0, d1 = dt.date(2024, 9, 16), dt.date(2024, 11, 29)
    with pytest.raises(ConfigError, match="senza sigillo"):
        EC.campione_per_revisione(["X"], d0, d1, 2, 7, cfg, cprop)
    EC.accetta("X", f, ["2024-10-10 12:30:00+00:00", "2024-09-27"], "lettore", dt.date(2026, 10, 12), cfg)
    m = tmp_path / "mano.json"
    m.write_text(json.dumps({"asset": "X", "autore": "Claude", "proposte": f.name, "voci": [
        {"id": "2024-10-07 22:33:00+00:00", "spiegazione": "x" * 90}]}), encoding="utf-8")
    EC.aggiungi_a_mano("X", m, dt.date(2026, 10, 12), cfg, cprop)
    testo = EC.campione_per_revisione(["X"], d0, d1, 2, 7, cfg, cprop)
    assert testo.count("\n## ") == 2 and "**Sigillo**" in testo and "volume 50" in testo
    assert testo == EC.campione_per_revisione(["X"], d0, d1, 2, 7, cfg, cprop)


def test_nella_finestra_per_etichetta_di_sessione():
    c = cal()
    d0 = dt.date(2024, 1, 2)
    salto = {"tipo": "salto", "ts_utc": "2024-01-01 23:30:00+00:00"}       # 17:30 CT del 1/1: sessione del 2/1
    prima = {"tipo": "salto", "ts_utc": "2023-12-29 20:00:00+00:00"}       # 14:00 CT del 29/12: sessione del 29/12
    assert EC.nella_finestra(salto, c, d0) and not EC.nella_finestra(prima, c, d0)
    assert EC.nella_finestra({"tipo": "sessione", "sessione": "2024-01-02"}, c, d0)
    assert not EC.nella_finestra({"tipo": "sessione", "sessione": "2023-12-29"}, c, d0)


def test_una_bozza_non_si_sigilla(tmp_path: Path):
    f, cfg, cprop = _proposte_complete(tmp_path)
    m = tmp_path / "bozza.json"
    m.write_text(json.dumps({"asset": "X", "autore": "Claude", "proposte": f.name, "stato": "BOZZA: non sigillare",
                             "voci": [{"id": "2024-10-07 22:33:00+00:00", "spiegazione": "x" * 90}]}), encoding="utf-8")
    with pytest.raises(ConfigError, match="bozza"):
        EC.aggiungi_a_mano("X", m, dt.date(2026, 10, 12), cfg, cprop)
    ecc = json.loads((cfg / "eccezioni" / "X.json").read_text(encoding="utf-8"))
    assert ecc["salti_spiegati"] == []
