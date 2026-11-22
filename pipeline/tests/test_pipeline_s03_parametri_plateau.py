"""Stadio 3 in pipeline: parametri (3.1) identici alle griglie della ricerca (SWEEP_PIANO 2.2), livelli, e regola del plateau con la
scala del null letta da un file congelato (qui un file FINTO: quello vero lo produce la ricerca)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from pipeline.comune.config import ConfigError, sha256_file
from pipeline.s03_etichette import etichette as ET
from pipeline.s03_etichette import plateau as PL
from pipeline.s03_etichette import stadio as ST
from pipeline.s03_etichette.parametri import FILE_CONFIG, LIVELLI, Parametri
from pipeline.s03_etichette.congelato import griglia as SG
from pipeline.s03_etichette.congelato import regola_plateau as SR

MERCATI = ("MNQ", "MES", "MGC")


@pytest.fixture(scope="module")
def p() -> Parametri:
    return Parametri()


# ------------------------------------------------------------------------------------------------ 3.1 parametri
def test_i_valori_di_oggi_sono_i_centrali_del_31_10(p):
    assert [p.centro(f).nome for f in ("Q", "M", "V", "RVF", "TB")] == ["Q_h30_k075", "M_h30", "V_h30_k100", "RVF_h30", "TB_u1_H30"]
    assert p.famiglie_mercato("MGC") == ("Q", "M", "V", "RVF", "TB")
    assert p.famiglie_mercato("MNQ") == ("Q", "M", "V", "RVF") == p.famiglie_mercato("MES")
    assert p.livello_predefinito == "esteso"
    assert [p.mercato_di(a) for a in ("GC", "ES", "NQ")] == ["MGC", "MES", "MNQ"]


def _variante(tmp_path, mutazione):
    d = json.loads(FILE_CONFIG.read_text(encoding="utf-8"))
    mutazione(d)
    f = tmp_path / "s03_etichette.json"
    f.write_text(json.dumps(d), encoding="utf-8")
    return f


def test_la_config_e_sigillata_e_una_modifica_non_sigillata_e_un_errore_duro(tmp_path):
    falso = _variante(tmp_path, lambda d: d["etichette"]["Q"]["valore_scelto"].update(k=0.9))
    with pytest.raises(ConfigError, match="sigilli|sigillo|assente"):
        Parametri(falso)                                         # non è nei sigilli


def test_un_valore_scelto_non_centrale_e_valido_e_la_griglia_resta_quella_fissa(p, tmp_path):
    """Punto 1: la griglia dichiarata è fissa (le 205 celle); il valore scelto è un puntatore dentro la griglia. Nessun asse si ricentra:
    centro, vicini e celle restano quelli di prima, e σ si legge per le stesse celle."""
    f = _variante(tmp_path, lambda d: d["etichette"]["Q"]["valore_scelto"].update(h=20, k=0.9))
    q = Parametri(f, verifica_sigillo=False)
    assert q.scelta("Q").nome == "Q_h20_k090" and q.scelta("Q").idx == (1, 3)
    assert q.centro("Q").nome == "Q_h30_k075" and q.centro("Q").idx == (2, 2)               # il centro della griglia non si muove
    for liv in LIVELLI:
        for m in MERCATI:
            assert [(c.nome, c.idx) for c in q.celle(liv, m)] == [(c.nome, c.idx) for c in p.celle(liv, m)]
    assert q.vicini("Q", q.scelta("Q").idx, "esteso") == SG.vicini("Q", (1, 3), "esteso")
    assert q.vicini("Q", q.centro("Q").idx, "esteso") == p.vicini("Q", (2, 2), "esteso")
    assert q.nomi_esteso_globali() == p.nomi_esteso_globali()
    # σ: lo stesso insieme di celle, con la config del valore scelto diverso
    sig = _sigma_finto(q)
    assert sig == _sigma_finto(p)
    g, sha = _scrivi(tmp_path, sig)
    s = PL.carica_sigma(q, g, sha)
    assert {m: set(v) for m, v in s.items()} == {m: {c.nome for c in p.celle("esteso", m)} for m in MERCATI}


def test_valore_scelto_fuori_dalla_griglia_o_griglia_malformata_sono_errori_duri(tmp_path):
    f = _variante(tmp_path, lambda d: d["etichette"]["Q"]["valore_scelto"].update(k=0.8))
    with pytest.raises(ConfigError, match="non sta nella griglia"):
        Parametri(f, verifica_sigillo=False)
    f = _variante(tmp_path, lambda d: d["griglie"]["orizzonte"].update(esteso=[15, 20, 30, 30, 60]))
    with pytest.raises(ConfigError, match="distinti e crescenti"):
        Parametri(f, verifica_sigillo=False)


@pytest.mark.parametrize("mutazione, messaggio", [
    (lambda d: d["pieghe"].update(anni_valutazione=[2018, 2019, 2020, 2021, 2022]), "anni_valutazione"),
    (lambda d: d["pieghe"].update(inizio_allenamento="2016-01-01"), "inizio_allenamento"),
    (lambda d: d["pieghe"].update(fine_allenamento_mese_giorno="12-20"), "fine_allenamento"),
    (lambda d: d["pieghe"].update(embargo_giorni=5), "embargo_giorni"),
    (lambda d: d["pieghe"].update(minimo_righe_per_classe=10), "minimo_righe_per_classe"),
    (lambda d: d["pieghe"].update(minimo_pieghe_misurabili=3), "minimo_pieghe_misurabili"),
    (lambda d: d["decisione"].update(passo_griglia_minuti=5), "passo_griglia_minuti"),
])
def test_i_parametri_di_facciata_devono_essere_le_costanti_congelate(tmp_path, mutazione, messaggio):
    f = _variante(tmp_path, mutazione)
    with pytest.raises(ConfigError, match=messaggio):
        Parametri(f, verifica_sigillo=False)
    Parametri(f, verifica_sigillo=False, controlla_costanti_ricerca=False)                  # solo per i test con serie piccole


@pytest.mark.parametrize("mutazione, messaggio", [
    (lambda d: d["etichette"]["Q"].pop("valore_scelto"), "valore_scelto"),
    (lambda d: d["griglie"]["orizzonte"].pop("esteso"), "esteso"),
    (lambda d: d.update(livello_predefinito="altro"), "livello_predefinito"),
    (lambda d: d["etichette"]["V"].update(blocco="B1"), "blocco"),
    (lambda d: d["griglie"]["soglia_V"].update(completo=[0.75, 1.0]), "completo"),
])
def test_chiavi_assenti_o_incoerenti_sono_errori_duri(tmp_path, mutazione, messaggio):
    f = _variante(tmp_path, mutazione)
    with pytest.raises(ConfigError, match=messaggio):
        Parametri(f, verifica_sigillo=False)


def test_griglie_identiche_a_quelle_della_ricerca(p):
    """SWEEP_PIANO 2.2: stessi nomi, stessi indici, stessi parametri, stesso ordine, per ogni livello; conteggi 39 / 81 / 205."""
    totali = {}
    for liv in LIVELLI:
        for m in MERCATI:
            mio = [(c.nome, c.idx, c.par) for c in p.celle(liv, m)]
            ric = [(c.nome, c.idx, c.par) for c in SG.celle(liv, m)]
            assert mio == ric, (liv, m)
            totali[(liv, m)] = len(mio)
    assert [sum(totali[(l, m)] for m in MERCATI) for l in LIVELLI] == [39, 81, 205]
    assert [totali[("esteso", m)] for m in MERCATI] == [60, 60, 85]
    assert p.nomi_esteso_globali() == SG.nomi_esteso_globali()
    for f in ("Q", "M", "V", "RVF", "TB"):
        for liv in LIVELLI:
            for c in p.celle_etichetta(f, liv):
                assert p.vicini(f, c.idx, liv) == SG.vicini(f, c.idx, liv)
        assert p.centro(f).nome == SG.centro(f).nome and p.centro(f).idx == SG.centro(f).idx


def test_i_livelli_sono_inclusi_l_uno_nell_altro_con_lo_stesso_centro(p):
    for f in ("Q", "M", "V", "RVF", "TB"):
        r, c, e = (set(p.livello(f, liv)) for liv in LIVELLI)
        assert r <= c <= e and p.centro(f).nome in r


def test_cfg_delle_205_celle_sono_quelle_della_ricerca(p):
    """La Cfg viene da sw_griglia.cfg (nessuna copia): stesso oggetto; i nomi con oggetto congelato nei cataloghi sono 14 su 205 per l'oro."""
    for m in MERCATI:
        for c in p.celle("esteso", m):
            assert ET.cfg_cella(p, c) == SG.cfg(c.nome)
    assert len(SG.nomi_congelati()) == 14


# ------------------------------------------------------------------------------------------------ file congelato della scala del null
def _sigma_finto(p, valore=0.002, togli=None):
    org = p.sezione("plateau")["sigma_origine"]
    return {"schema": PL.SCHEMA_SIGMA, "livello": "esteso", "repliche": 99, "ddof": 1,
            "mercati": {m: {c.nome: valore for c in p.celle("esteso", m) if c.nome != togli} for m in MERCATI},
            "origine": {"piano_sha256": org["piano_sha256"], "commit": org["commit"], "nota": "file finto dei test"}}


def _scrivi(tmp_path, d):
    f = tmp_path / "sigma.json"
    f.write_text(json.dumps(d), encoding="utf-8")
    return f, sha256_file(f)


def test_il_file_vero_della_scala_del_null_e_consegnato_e_un_file_mancante_e_un_errore_duro(p, tmp_path):
    f = PL.percorso_sigma(p)
    assert f.is_file() and sha256_file(f) == p.sezione("plateau")["file_sigma_sha256"]      # consegnato dalla ricerca il 02/11/2026
    s = PL.carica_sigma(p)
    assert set(s) == set(MERCATI) and len(s["MGC"]) == 85 and len(s["MNQ"]) == 60 and len(s["MES"]) == 60
    with pytest.raises(PL.SigmaMancante, match="non esiste"):
        PL.carica_sigma(p, tmp_path / "manca.json", "0" * 64)


def test_esteso_senza_il_file_non_parte_prima_di_calcolare(p, monkeypatch, tmp_path):
    import datetime as dt
    monkeypatch.setattr(ST, "versione_codice", lambda: {"commit": "0" * 40, "albero_pulito": True, "modifiche": [], "file": {}})
    monkeypatch.setattr(ST, "modifiche_ricerca", lambda chiusura: [])
    monkeypatch.setattr(PL, "percorso_sigma", lambda _p: tmp_path / "manca.json")       # il file vero esiste: qui lo si fa mancare
    with pytest.raises(PL.SigmaMancante):
        ST.esegui("GC", dt.date(2017, 1, 1), dt.date(2025, 9, 26), "x", "y", "esteso", prova=False, p=p)
    with pytest.raises(ConfigError, match="livello più alto"):
        ST.esegui("GC", dt.date(2017, 1, 1), dt.date(2025, 9, 26), "x", "y", "completo", prova=False, p=p)


def test_file_finto_valido_si_legge(p, tmp_path):
    f, sha = _scrivi(tmp_path, _sigma_finto(p))
    s = PL.carica_sigma(p, f, sha)
    assert set(s) == set(MERCATI) and len(s["MGC"]) == 85 and len(s["MNQ"]) == 60 and s["MES"]["Q_h30_k075"] == 0.002


@pytest.mark.parametrize("difetto", ["sha", "schema", "cella", "sigma_zero", "sigma_nan", "livello", "repliche", "ddof", "piano", "commit",
                                     "mercato"])
def test_file_finto_difettoso_e_un_errore_duro(p, tmp_path, difetto):
    d = _sigma_finto(p, togli="M_h30" if difetto == "cella" else None)
    if difetto == "schema":
        d["schema"] = "altro"
    if difetto == "livello":
        d["livello"] = "completo"
    if difetto == "repliche":
        d["repliche"] = 399
    if difetto == "ddof":
        d["ddof"] = 0
    if difetto == "piano":
        d["origine"]["piano_sha256"] = "0" * 64
    if difetto == "commit":
        d["origine"]["commit"] = "1" * 40
    if difetto == "mercato":
        d["mercati"].pop("MGC")
    if difetto == "sigma_zero":
        d["mercati"]["MES"]["Q_h30_k075"] = 0.0
    if difetto == "sigma_nan":
        d["mercati"]["MES"]["Q_h30_k075"] = "nan"
    f, sha = _scrivi(tmp_path, d)
    with pytest.raises(PL.SigmaMancante):
        PL.carica_sigma(p, f, "0" * 64 if difetto == "sha" else sha)
    with pytest.raises(PL.SigmaMancante, match="non è dichiarato"):
        PL.carica_sigma(p, f, "")


# ------------------------------------------------------------------------------------------------ regola del plateau su Δ costruiti
def _misure(p, mercato, delta_per_cella: dict, default=0.005, pieghe=None):
    """{cella: {delta (5,), misurabile (5,)}} con Δ costante su tutte le pieghe; ``pieghe``: {cella: array(5)} per eccezioni."""
    out = {}
    for c in p.celle("esteso", mercato):
        d = np.full(5, delta_per_cella.get(c.nome, default))
        if pieghe and c.nome in pieghe:
            d = np.asarray(pieghe[c.nome], float)
        out[c.nome] = {"delta": d, "misurabile": np.ones(5, bool)}
    return out


def _sigma(p, valore=0.002):
    return {m: {c.nome: valore for c in p.celle("esteso", m)} for m in MERCATI}


def test_plateau_piatto_mantiene_il_centro(p):
    misure = {m: _misure(p, m, {}) for m in MERCATI}
    dec = PL.decisioni(p, misure, _sigma(p))
    for fam, d in dec.items():
        assert d["decisione"] == "MANTIENI" and d["adotta_nome"] is None and not d["riserva"], fam
        assert all(v == SR.PLATEAU for v in d["profili"].values()), fam
    assert PL.coerenza_con_la_config(p, dec) == []
    assert PL.profili_mercato(p, misure["MES"], _sigma(p)["MES"], "MES")["Q"] == SR.PLATEAU


def test_picco_isolato_mantiene_il_centro_con_riserva(p):
    # il centro di Q è Q_h30_k075 e vale 0,02 in tutte le pieghe; i vicini 0,005; 3 sigma = 0,006 < 0,015
    misure = {m: _misure(p, m, {"Q_h30_k075": 0.02}) for m in MERCATI}
    dec = PL.decisioni(p, misure, _sigma(p))
    q = dec["Q"]
    assert q["decisione"] == "MANTIENI" and q["riserva"] is True
    assert all(v == SR.PICCO for v in q["profili"].values())
    assert dec["M"]["decisione"] == "MANTIENI" and dec["M"]["riserva"] is False


def test_un_vicino_migliore_e_confermato_dai_suoi_vicini_viene_adottato(p):
    # Q: il vicino Q_h30_k090 e i suoi altri vicini (Q_h20_k090, Q_h45_k090, Q_h30_k100) valgono 0,02 in tutti i mercati;
    # il centro e gli altri 0,005: il vicino batte il centro in 5 pieghe, ed e' simile ai suoi vicini -> ADOTTA
    alti = {n: 0.02 for n in ("Q_h30_k090", "Q_h20_k090", "Q_h45_k090", "Q_h30_k100")}
    misure = {m: _misure(p, m, alti) for m in MERCATI}
    dec = PL.decisioni(p, misure, _sigma(p))
    assert dec["Q"]["decisione"] == "ADOTTA" and dec["Q"]["adotta_nome"] == "Q_h30_k090"
    assert PL.coerenza_con_la_config(p, dec) == ["Q: Q_h30_k075 -> Q_h30_k090"]
    # solo in due mercati su tre: non si adotta (deve essere candidato ovunque)
    misure2 = dict(misure)
    misure2["MGC"] = _misure(p, "MGC", {})
    dec2 = PL.decisioni(p, misure2, _sigma(p))
    assert dec2["Q"]["decisione"] == "MANTIENI" and dec2["Q"]["adotta_nome"] is None


def test_il_vicino_che_vince_in_meno_di_quattro_pieghe_non_basta(p):
    vicino = {"Q_h30_k090": [0.02, 0.02, 0.02, 0.0, 0.0]}
    alti = {n: 0.02 for n in ("Q_h20_k090", "Q_h45_k090", "Q_h30_k100")}
    misure = {m: _misure(p, m, alti, pieghe=vicino) for m in MERCATI}
    assert PL.decisioni(p, misure, _sigma(p))["Q"]["decisione"] == "MANTIENI"


def test_tb_un_solo_mercato_non_decide(p):
    alti = {n: 0.05 for n in ("TB_u075_H30", "TB_u075_H20", "TB_u075_H45", "TB_u050_H30", "TB_u1_H20", "TB_u1_H45", "TB_u125_H30")}
    dec = PL.decisioni(p, {"MGC": _misure(p, "MGC", alti)}, {"MGC": _sigma(p)["MGC"]}, parziale=True)
    assert dec["TB"]["decisione"] == "MANTIENI" and dec["TB"]["mercati"] == ["MGC"]
    assert any("un solo mercato" in n for n in dec["TB"]["note"])


def test_mercato_dichiarato_mancante_e_un_errore_duro_salvo_prova(p):
    misure = {m: _misure(p, m, {}) for m in ("MNQ", "MGC")}
    sig = {m: _sigma(p)[m] for m in ("MNQ", "MGC")}
    with pytest.raises(ConfigError, match="mercati dichiarati \\['MES'\\]"):
        PL.decisioni(p, misure, sig)
    dec = PL.decisioni(p, misure, sig, parziale=True)          # --prova
    assert dec["Q"]["mercati"] == ["MNQ", "MGC"]


def test_la_coerenza_si_misura_sul_valore_scelto_non_sul_centro(p, tmp_path):
    """Con il valore scelto non centrale: MANTIENI al centro non coincide con la scelta (da aggiornare); ADOTTA proprio la scelta sì."""
    f = _variante(tmp_path, lambda d: d["etichette"]["Q"]["valore_scelto"].update(h=30, k=0.9))
    q = Parametri(f, verifica_sigillo=False)
    piatto = PL.decisioni(q, {m: _misure(q, m, {}) for m in MERCATI}, _sigma(q))
    assert PL.coerenza_con_la_config(q, piatto) == ["Q: Q_h30_k090 -> Q_h30_k075"]
    alti = {n: 0.02 for n in ("Q_h30_k090", "Q_h20_k090", "Q_h45_k090", "Q_h30_k100")}
    adotta = PL.decisioni(q, {m: _misure(q, m, alti) for m in MERCATI}, _sigma(q))
    assert adotta["Q"]["adotta_nome"] == "Q_h30_k090" and PL.coerenza_con_la_config(q, adotta) == []


def uscite_finte(p, tmp_path, delta=None, livello="esteso", config=None, commit="c" * 40, prova=False, mercati=MERCATI) -> dict:
    """Cartelle d'uscita finte (misura.json e manifest.json) per i test della decisione fra i mercati."""
    cartelle = {}
    for m in mercati:
        misure = {n: {"delta": list(v["delta"]), "misurabile": [True] * 5} for n, v in _misure(p, m, delta or {}).items()}
        c = tmp_path / m
        c.mkdir(parents=True, exist_ok=True)
        (c / "misura.json").write_text(json.dumps({"mercato": m, "livello": livello, "celle": misure}), encoding="utf-8")
        (c / "manifest.json").write_text(json.dumps({"mercato": m, "livello": livello, "prova": prova,
                                                     "ingressi": {"config": {"sha256": config or p.sha256}},
                                                     "codice": {"commit": commit}}), encoding="utf-8")
        cartelle[m] = c
    return cartelle


def test_decisione_da_uscite_legge_misura_json_e_il_file_congelato(p, tmp_path, monkeypatch):
    f, sha = _scrivi(tmp_path, _sigma_finto(p))
    cartelle = uscite_finte(p, tmp_path)
    sigma = PL.carica_sigma(p, f, sha)
    misure = {m: PL.leggi_misura(cartelle[m] / "misura.json") for m in MERCATI}
    assert all(d["decisione"] == "MANTIENI" for d in PL.decisioni(p, misure, sigma).values())
    # un None nel json (NaN) torna NaN e la cella non è misurabile
    (cartelle["MNQ"] / "misura.json").write_text(json.dumps({"celle": {"Q_h30_k075": {"delta": [None] * 5, "misurabile": [False] * 5}}}),
                                                  encoding="utf-8")
    assert np.isnan(PL.leggi_misura(cartelle["MNQ"] / "misura.json")["Q_h30_k075"]["delta"]).all()
    # la decisione fra i mercati dalle uscite esige il file congelato dichiarato in config (qui lo si fa mancare)
    monkeypatch.setattr(PL, "percorso_sigma", lambda _p: tmp_path / "manca.json")
    with pytest.raises(PL.SigmaMancante):
        PL.decisione_da_uscite(p, cartelle)


def test_decisione_da_uscite_controlla_livello_config_commit_e_mercati(p, tmp_path, monkeypatch):
    monkeypatch.setattr(PL, "carica_sigma", lambda _p: _sigma(p))
    ok = PL.decisione_da_uscite(p, uscite_finte(p, tmp_path / "a"), "esteso")
    assert all(d["decisione"] == "MANTIENI" for d in ok.values())
    with pytest.raises(ConfigError, match="livello completo"):
        PL.decisione_da_uscite(p, uscite_finte(p, tmp_path / "b", livello="completo"), "esteso")
    with pytest.raises(ConfigError, match="config diversa"):
        PL.decisione_da_uscite(p, uscite_finte(p, tmp_path / "c", config="0" * 64), "esteso")
    cart = uscite_finte(p, tmp_path / "d")
    man = json.loads((cart["MES"] / "manifest.json").read_text(encoding="utf-8"))
    man["codice"]["commit"] = "d" * 40
    (cart["MES"] / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
    with pytest.raises(ConfigError, match="commit diversi"):
        PL.decisione_da_uscite(p, cart, "esteso")
    with pytest.raises(ConfigError, match="mercati dichiarati"):
        PL.decisione_da_uscite(p, uscite_finte(p, tmp_path / "e", mercati=("MNQ", "MGC")), "esteso")
    dec = PL.decisione_da_uscite(p, uscite_finte(p, tmp_path / "f", mercati=("MNQ", "MGC"), prova=True), "esteso", prova=True)
    assert dec["Q"]["mercati"] == ["MNQ", "MGC"]
    with pytest.raises(ConfigError, match="mercato MNQ, non di MES"):
        c = uscite_finte(p, tmp_path / "g")
        PL.decisione_da_uscite(p, {"MES": c["MNQ"], "MNQ": c["MES"], "MGC": c["MGC"]}, "esteso")


def test_le_costanti_della_regola_sono_quelle_della_ricerca(p):
    PL.controlla_costanti_della_regola(p)
    assert SR.TOLL == 3.0 and SR.MIN_FOLD == 4
