"""Fonti esterne per voce, sha del manifesto e copertura (correzione A3 del 20/10/2026, revisione R2 punti 1 e 6).

Difetto: lo step 2 leggeva calendari e COT da una sola fonte senza sha del manifesto e senza controllare che i file
arrivassero alla fine del periodo: una config che puntava ai soli file vecchi (fino al 2025-09-27) passava e
``o_to_next_macro`` andava al tappo in silenzio per 12 mesi. Ora ``esterni.leggi_calendario`` / ``leggi_cot_config``
pretendono la chiave ``fonte`` per voce, ``sha256_manifest`` per fonte, e una copertura non prima dell'ultima sessione.

Gruppi: sintetici (ogni errore duro, al bit uguale alla lettura di prima quando passa; COT con celle non leggibili in
``colonna_disponibile``); file veri (saltati se mancano): la config attuale adattata alla forma nuova dà gli stessi
array al bit sulla finestra della scoperta, anche attraverso ``step2_input.prepara``; la config di conferma per GC passa,
per CL (COT e EIA solo fino al 2025-09-27) si ferma. Nessun valore del periodo nuovo si stampa: solo uguaglianze.
"""
from __future__ import annotations

import copy
import os
import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pipeline.comune import taglio as T
from pipeline.comune.config import RADICE_PIPELINE, Config, ConfigError, Nodo, carica_json, espandi, sha256_file
from pipeline.s02_ingressi.input import esterni

TAGLIO = int(pd.Timestamp("2026-10-17", tz="UTC").value)


# ======================================================================================== sintetici
def _cartella(tmp: Path, nome: str, limite: str, file: dict[str, str], copre: dict[str, str] | None = None) -> dict:
    """Una cartella di fonte con i CSV ``file`` (relativo → testo) e il manifesto; restituisce il nodo di config."""
    c = tmp / nome
    voci = []
    for rel, testo in file.items():
        p = c / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(testo, encoding="utf-8")
        v = {"file": rel, "sha256": sha256_file(p)}
        if copre and rel in copre:
            v["copre_fino"] = copre[rel]
        voci.append(v)
    m = c / "M.json"
    m.write_text(json.dumps({"limite_dati": limite, "file": voci}), encoding="utf-8")
    return {"cartella": str(c), "manifest": "M.json", "sha256_manifest": sha256_file(m)}


CAL_VECCHIO = "data,ora_utc\n2025-09-10,2025-09-10T12:30:00Z\n2025-09-17,2025-09-17T18:00:00Z\n"
CAL_NUOVO = "data,ora_utc\n2025-10-29,2025-10-29T18:00:00Z\n2026-10-14,2026-10-14T12:30:00Z\n"


def _par(fonti: dict, voci: list[dict], cot: dict | None = None) -> Nodo:
    return Nodo({"fonti": fonti, "eventi": {"tappo_min": 10080, "macro": voci},
                 "cot": cot or {"latenza_min": 1, "colonna_rilascio": "release_datetime_utc"}}, "comune.json.input")


def _voce(fonte: str, file: str) -> dict:
    return {"fonte": fonte, "file": file, "colonna_ora": "ora_utc", "colonna_non_programmata": None}


@pytest.fixture
def due_fonti(tmp_path):
    vecchia = _cartella(tmp_path, "vecchia", "2025-09-27", {"calendari/a.csv": CAL_VECCHIO})
    nuova = _cartella(tmp_path, "nuova", "2026-10-16", {"calendari/a.csv": CAL_VECCHIO, "calendari/b.csv": CAL_NUOVO},
                      copre={"calendari/a.csv": "2025-09-27"})
    return {"vecchia": vecchia, "nuova": nuova}


def test_la_copertura_si_controlla_prima_di_leggere(due_fonti):
    par = _par(due_fonti, [_voce("vecchia", "calendari/a.csv")])
    t, p, letti = esterni.leggi_calendario(par, "macro", TAGLIO, dt.date(2025, 9, 27))   # uguale: passa
    assert t.size == 2 and len(letti) == 1
    with pytest.raises(ConfigError, match="coprono fino al 2025-09-27.*2025-09-28"):
        esterni.leggi_calendario(par, "macro", TAGLIO, dt.date(2025, 9, 28))
    with pytest.raises(ConfigError, match="coprono fino al 2025-09-27.*2026-10-16"):
        esterni.leggi_calendario(par, "macro", TAGLIO, dt.date(2026, 10, 16))     # i soli file vecchi: si ferma


def test_la_copia_vecchia_in_una_cartella_nuova_copre_solo_fin_dove_copriva(due_fonti):
    """``copre_fino`` della voce vale più del ``limite_dati`` del manifesto: la copia al byte del 2010-2025 nella
    cartella di conferma non basta da sola; con il file nuovo il calendario copre fino al 16/10/2026."""
    sola = _par(due_fonti, [_voce("nuova", "calendari/a.csv")])
    with pytest.raises(ConfigError, match="coprono fino al 2025-09-27"):
        esterni.leggi_calendario(sola, "macro", TAGLIO, dt.date(2026, 10, 16))
    tutte = _par(due_fonti, [_voce("nuova", "calendari/a.csv"), _voce("nuova", "calendari/b.csv")])
    t, _p, letti = esterni.leggi_calendario(tutte, "macro", TAGLIO, dt.date(2026, 10, 16))
    assert t.size == 4 and len(letti) == 2
    with pytest.raises(ConfigError, match="coprono fino al 2026-10-16.*2026-10-17"):
        esterni.leggi_calendario(tutte, "macro", TAGLIO, dt.date(2026, 10, 17))
    mista = _par(due_fonti, [_voce("vecchia", "calendari/a.csv"), _voce("nuova", "calendari/b.csv")])
    t2, _p2, _l2 = esterni.leggi_calendario(mista, "macro", TAGLIO, dt.date(2026, 10, 16))
    assert np.array_equal(t, t2)


def test_al_bit_uguale_alla_lettura_a_mano(due_fonti):
    par = _par(due_fonti, [_voce("nuova", "calendari/a.csv"), _voce("nuova", "calendari/b.csv")])
    t, p, letti = esterni.leggi_calendario(par, "macro", TAGLIO, dt.date(2026, 10, 16))
    a_mano = Nodo({k: due_fonti["nuova"][k] for k in ("cartella", "manifest")}, "fonte")
    voci = [{k: v for k, v in x.items() if k != "fonte"} for x in par["eventi"]["macro"]]
    t0, p0, l0 = esterni.leggi_eventi(a_mano, voci, TAGLIO)
    assert t.dtype == t0.dtype and t.tobytes() == t0.tobytes() and p.tobytes() == p0.tobytes() and letti == l0


@pytest.mark.parametrize("guasto,atteso", [
    (lambda v, f: v.pop("fonte"), "chiave «fonte» assente"),
    (lambda v, f: v.update(fonte="non_c_e"), "chiave «non_c_e» assente"),
    (lambda v, f: v.update(fonte=7), "stringa non vuota"),
    (lambda v, f: f["nuova"].pop("sha256_manifest"), "servono esattamente le chiavi"),
    (lambda v, f: f["nuova"].update(copre_fino="2026-10-16"), "servono esattamente le chiavi"),
    (lambda v, f: f["nuova"].update(sha256_manifest="0" * 64), "diverso da sha256_manifest"),
    (lambda v, f: f["nuova"].update(sha256_manifest="ABC"), "64 cifre"),
])
def test_errori_duri_di_fonte(due_fonti, guasto, atteso):
    fonti = copy.deepcopy(due_fonti)
    v = _voce("nuova", "calendari/b.csv")
    guasto(v, fonti)
    with pytest.raises(ConfigError, match=atteso):
        esterni.leggi_calendario(_par(fonti, [v]), "macro", TAGLIO, dt.date(2026, 10, 16))


@pytest.mark.parametrize("manifesto,atteso", [
    ({"file": []}, "limite_dati"),
    ({"limite_dati": "16/10/2026", "file": []}, "AAAA-MM-GG"),
    ({"limite_dati": "2026-10-16"}, "lista «file»"),
])
def test_manifesto_senza_limite_o_senza_file(tmp_path, manifesto, atteso):
    m = tmp_path / "M.json"
    m.write_text(json.dumps(manifesto), encoding="utf-8")
    fonti = Nodo({"x": {"cartella": str(tmp_path), "manifest": "M.json", "sha256_manifest": sha256_file(m)}}, "fonti")
    with pytest.raises(ConfigError, match=atteso):
        esterni.fonte_esterna(fonti, "x")


def test_copre_fino_dopo_il_limite_e_un_errore(tmp_path):
    f = _cartella(tmp_path, "c", "2025-09-27", {"calendari/a.csv": CAL_VECCHIO}, copre={"calendari/a.csv": "2025-09-28"})
    with pytest.raises(ConfigError, match="dopo limite_dati"):
        esterni.leggi_calendario(_par({"c": f}, [_voce("c", "calendari/a.csv")]), "macro", TAGLIO, dt.date(2025, 9, 1))


def test_una_voce_con_fonte_non_si_legge_con_un_nodo_a_mano(due_fonti):
    """La lettura a mano (``leggi_eventi`` con un Nodo) salterebbe sha del manifesto e copertura: con la chiave
    ``fonte`` nella voce è un errore, e lo è anche con la FonteEsterna di un altro nome."""
    v = _voce("nuova", "calendari/b.csv")
    a_mano = Nodo({k: due_fonti["nuova"][k] for k in ("cartella", "manifest")}, "fonte")
    with pytest.raises(ConfigError, match="leggi_calendario"):
        esterni.leggi_eventi(a_mano, [v], TAGLIO)
    altra = esterni.fonte_esterna(Nodo(due_fonti, "fonti"), "vecchia")
    with pytest.raises(ConfigError, match="leggi_calendario"):
        esterni.leggi_eventi(altra, [v], TAGLIO)
    giusta = esterni.fonte_esterna(Nodo(due_fonti, "fonti"), "nuova")
    assert esterni.leggi_eventi(giusta, [v], TAGLIO)[0].size == 2


# ---------------------------------------------------------------------------------------- COT
COT_TESTA = "report_date,release_datetime_utc,disp_utc,mm_long,mm_short,oi\n"
COT_RIGHE = ("2025-09-23,2025-09-26T19:30:00Z,2025-09-26T19:30:00Z,10,5,100\n"
             "2025-09-30,2025-11-19T20:30:00Z,2025-11-19T20:30:00Z,11,4,100\n")


def _cot(tmp_path, righe: str = COT_RIGHE, limite: str = "2026-10-16", copre: str | None = None):
    f = _cartella(tmp_path, "cot", limite, {"cot/x.csv": COT_TESTA + righe},
                  copre=None if copre is None else {"cot/x.csv": copre})
    desc = Nodo({"fonte": "cot", "file": "cot/x.csv", "categoria": "mm", "colonna_disponibile": "disp_utc"}, "X.json.input.cot")
    return _par({"cot": f}, []), desc, f


def test_cot_copertura_e_fonte(tmp_path):
    par, desc, f = _cot(tmp_path, copre="2025-09-27")
    with pytest.raises(ConfigError, match="COT cot/x.csv: i file coprono fino al 2025-09-27"):
        esterni.leggi_cot_config(par, desc, TAGLIO, dt.date(2026, 10, 16))
    cot = esterni.leggi_cot_config(par, desc, TAGLIO, dt.date(2025, 9, 26))
    a_mano = Nodo({k: f[k] for k in ("cartella", "manifest")}, "fonte")
    senza = Nodo({k: v for k, v in desc.dati.items() if k != "fonte"}, "desc")
    vecchio = esterni.leggi_cot(a_mano, senza, "release_datetime_utc", 1, TAGLIO)
    assert cot.disponibile.tobytes() == vecchio.disponibile.tobytes() and cot.netto.tobytes() == vecchio.netto.tobytes()
    assert np.array_equal(cot.variazione, vecchio.variazione, equal_nan=True) and cot.file == vecchio.file
    with pytest.raises(ConfigError, match="leggi_cot_config"):
        esterni.leggi_cot(a_mano, desc, "release_datetime_utc", 1, TAGLIO)
    with pytest.raises(ConfigError, match="chiave «fonte» assente"):
        esterni.leggi_cot_config(par, senza, TAGLIO, dt.date(2025, 9, 26))


@pytest.mark.parametrize("cella", ["non-una-data", "", "2025-13-40T00:00:00Z"])
def test_cot_cella_non_leggibile_in_colonna_disponibile_e_un_errore(tmp_path, cella):
    """Revisione R2, punto 6: prima un NaT in ``colonna_disponibile`` spariva nel massimo con il rilascio."""
    righe = "2025-09-23,2025-09-26T19:30:00Z,2025-09-26T19:30:00Z,10,5,100\n" \
            f"2025-09-30,2025-11-19T20:30:00Z,{cella},11,4,100\n"
    par, desc, _f = _cot(tmp_path, righe)
    with pytest.raises(ConfigError, match="1 celle di «disp_utc» vuote o non leggibili.*riga 3"):
        esterni.leggi_cot_config(par, desc, TAGLIO, dt.date(2025, 9, 26))


def test_cot_taglio_anche_su_colonna_disponibile(tmp_path):
    righe = COT_RIGHE.replace("2025-11-19T20:30:00Z,11", "2026-10-17T00:00:00Z,11")
    par, desc, _f = _cot(tmp_path, righe)
    with pytest.raises(T.TaglioViolato, match="disp_utc"):
        esterni.leggi_cot_config(par, desc, TAGLIO, dt.date(2025, 9, 26))


# ======================================================================================== file veri
DATI = Path(os.environ.get("RFES_DATA_ROOT") or "/nonexistent-RFES_DATA_ROOT")   # public release: real COT and calendars only from the data root
NUOVA = DATI / "conferma_cot_calendari_20261018"
VECCHIO_MAN = DATI / "MANIFEST_COT_CALENDARI.json"
NUOVO_MAN = NUOVA / "MANIFEST_COT_CALENDARI_CONFERMA.json"
SHA_MANIFEST_VECCHIO = "7f154cb03ba8c029d9f269a47d0a41374430daa74175526a9c3cf430f6701aab"
veri = pytest.mark.skipif(not (VECCHIO_MAN.exists() and NUOVO_MAN.exists()), reason="needs the real COT and calendar files (set RFES_DATA_ROOT)")
FINE_SCOPERTA = dt.date(2025, 9, 26)          # ultima sessione prima del taglio 2025-09-28
FINE_CONFERMA = dt.date(2026, 10, 16)


def _comune_attuale() -> dict:
    return copy.deepcopy(carica_json(RADICE_PIPELINE / "config" / "comune.json").dati)


def _attivo(asset: str) -> dict:
    return copy.deepcopy(carica_json(RADICE_PIPELINE / "config" / "asset" / f"{asset}.json").dati)


def forma_vecchia(comune: dict, attivo: dict) -> tuple[dict, dict]:
    """La forma di prima di A3, costruita esplicitamente (la config attuale porta già le chiavi ``fonte``): una fonte
    senza ``sha256_manifest``, nessuna chiave ``fonte`` nelle voci di calendario né nel nodo cot dell'asset."""
    c, a = copy.deepcopy(comune), copy.deepcopy(attivo)
    c["input"]["fonti"]["cot_calendari"].pop("sha256_manifest", None)
    for nome, voci in c["input"]["eventi"].items():
        if nome != "tappo_min":
            for v in voci:
                v.pop("fonte", None)
    if a["input"]["cot"] is not None:
        a["input"]["cot"].pop("fonte", None)
    return c, a


def forma_nuova_scoperta(comune: dict, attivo: dict) -> tuple[dict, dict]:
    """La config attuale nella forma nuova, senza cambiare un file: la fonte ``cot_calendari`` con ``sha256_manifest``,
    e ``fonte: cot_calendari`` in ogni voce di calendario e nel nodo cot dell'asset."""
    c, a = forma_vecchia(comune, attivo)
    f = c["input"]["fonti"]["cot_calendari"]
    f["sha256_manifest"] = sha256_file(Path(espandi(f["cartella"])) / f["manifest"])
    for nome, voci in c["input"]["eventi"].items():
        if nome != "tappo_min":
            for v in voci:
                v["fonte"] = "cot_calendari"
    if a["input"]["cot"] is not None:
        a["input"]["cot"]["fonte"] = "cot_calendari"
    return c, a


def forma_conferma(comune: dict, attivo: dict) -> tuple[dict, dict]:
    """La config di conferma proposta (la scrive un passo successivo): fonte nuova ``cot_calendari_conferma``; macro
    = copie 2010-2025 + file 2025-2026 della cartella nuova; COT GC dalla cartella nuova; EIA e gli altri COT restano
    sulla fonte vecchia (non esistono per il periodo nuovo)."""
    c, a = forma_nuova_scoperta(comune, attivo)
    c["input"]["fonti"]["cot_calendari_conferma"] = {"cartella": str(NUOVA), "manifest": NUOVO_MAN.name,
                                                     "sha256_manifest": sha256_file(NUOVO_MAN)}
    c["input"]["eventi"]["macro"] = [
        {"fonte": "cot_calendari_conferma", "file": f"calendari/{n}", "colonna_ora": "ora_utc", "colonna_non_programmata": np_}
        for n, np_ in (("fomc_statement_2010_2025.csv", "non_programmata"), ("fomc_statement_2025_2026.csv", "non_programmata"),
                       ("cpi_2010_2025.csv", None), ("cpi_2025_2026.csv", None),
                       ("nfp_employment_situation_2010_2025.csv", None), ("nfp_employment_situation_2025_2026.csv", None))]
    if a["input"]["cot"] is not None and a["input"]["cot"]["file"] == "cot/cot_GC_088691.csv":
        a["input"]["cot"]["fonte"] = "cot_calendari_conferma"
    return c, a


@veri
def test_il_manifest_vecchio_e_quello_di_sempre():
    """Lo sha del manifest vecchio da mettere in comune.json (forma nuova): fissato qui, così una sua modifica si vede."""
    assert sha256_file(VECCHIO_MAN) == SHA_MANIFEST_VECCHIO



@veri
@pytest.mark.parametrize("asset", ["GC", "CL", "ES", "NQ", "ZN", "6E", "NG", "BTC"])
def test_scoperta_forma_nuova_al_bit_uguale_alla_lettura_di_prima(asset):
    """Finestra della scoperta (ultima sessione 2025-09-26, taglio della config attuale): ogni calendario di comune.json
    (macro ed eia) e il COT di ogni asset, letti dalla forma nuova, sono identici al bit a quelli della lettura di prima
    (una fonte, nessuno sha); un giorno oltre la copertura (2025-09-28) si fermano."""
    comune, attivo = forma_vecchia(_comune_attuale(), _attivo(asset))      # la forma di prima, costruita a mano
    taglio = T.taglio_ns(comune["taglio_utc"])
    assert all("fonte" not in v for n, vv in comune["input"]["eventi"].items() if n != "tappo_min" for v in vv)
    c, a = forma_nuova_scoperta(comune, attivo)
    assert all(v["fonte"] == "cot_calendari" for n, vv in c["input"]["eventi"].items() if n != "tappo_min" for v in vv)
    par = Nodo(c, "comune.json")["input"]
    vecchia = Nodo(comune, "comune.json")["input"]["fonti"]["cot_calendari"]
    esterni.azzera_registro_causali()
    calendari = [n for n in comune["input"]["eventi"] if n != "tappo_min"]
    assert set(attivo["input"]["eventi"]) <= set(calendari) and "eia" in calendari
    for nome in calendari:
        with pytest.raises(ConfigError, match=f"calendario {nome}: i file coprono fino al 2025-09-27"):
            esterni.leggi_calendario(par, nome, taglio, dt.date(2025, 9, 28))
        t, p, letti = esterni.leggi_calendario(par, nome, taglio, FINE_SCOPERTA)
        t0, p0, l0 = esterni.leggi_eventi(vecchia, comune["input"]["eventi"][nome], taglio)
        assert type(t) is type(t0) and t.dtype == t0.dtype and t.tobytes() == t0.tobytes()
        assert p.tobytes() == p0.tobytes() and letti == l0
    if attivo["input"]["cot"] is not None:
        par_cot = comune["input"]["cot"]
        cot = esterni.leggi_cot_config(par, Nodo(a, "a")["input"]["cot"], taglio, FINE_SCOPERTA)
        cot0 = esterni.leggi_cot(vecchia, Nodo(attivo, "a")["input"]["cot"], par_cot["colonna_rilascio"],
                                 int(par_cot["latenza_min"]), taglio)
        assert cot.disponibile.tobytes() == cot0.disponibile.tobytes() and cot.netto.tobytes() == cot0.netto.tobytes()
        assert cot.variazione.tobytes() == cot0.variazione.tobytes() and cot.file == cot0.file
        with pytest.raises(ConfigError, match="coprono fino al 2025-09-27"):
            esterni.leggi_cot_config(par, Nodo(a, "a")["input"]["cot"], taglio, dt.date(2025, 9, 28))


@veri
def test_scoperta_prepara_dello_step_2_al_bit(monkeypatch, tmp_path):
    """Lo step 2 vero (``prepara``) con la config adattata: eventi, COT e righe di fonte uguali alla lettura di prima."""
    import pipeline.s02_ingressi.step2_input as S2
    comune, attivo = forma_vecchia(_comune_attuale(), _attivo("GC"))
    c, a = forma_nuova_scoperta(comune, attivo)
    a["input"]["incrociati"] = []
    cfg = Config(asset="GC", comune=Nodo(c, "comune.json"), attivo=Nodo(a, "GC.json"), calendario=Nodo({}, "cal"),
                 eccezioni=Nodo({}, "ecc"), file_letti={})
    if "conferma" not in c:
        c["conferma"] = {"oscura_prezzi_dal": "2025-09-28T00:00:00+00:00"}
    monkeypatch.setattr(S2, "carica", lambda asset: cfg)
    monkeypatch.setattr(S2, "cartella_step1", lambda *x: tmp_path)
    monkeypatch.setattr(S2, "controlla_step1", lambda cart, u: {"percorso": str(tmp_path / "m.parquet"), "sha256": "-",
                                                                "righe": 0, "commit_step_1": "-",
                                                                "verifica_step_1_passata": None})
    esterni.azzera_registro_causali()
    ing = S2.prepara("GC", dt.date(2020, 1, 2), FINE_SCOPERTA, "dati", False)
    taglio = T.taglio_ns(comune["taglio_utc"])
    vecchia = Nodo(comune, "comune.json")["input"]["fonti"]["cot_calendari"]
    t0, p0, l0 = esterni.leggi_eventi(vecchia, comune["input"]["eventi"]["macro"], taglio)
    assert ing.eventi["macro"][0].tobytes() == t0.tobytes() and ing.eventi["macro"][1].tobytes() == p0.tobytes()
    cot0 = esterni.leggi_cot(vecchia, Nodo(attivo, "a")["input"]["cot"], "release_datetime_utc", 1, taglio)
    assert ing.cot.disponibile.tobytes() == cot0.disponibile.tobytes() and ing.cot.file == cot0.file
    attese = [{"ruolo": "calendario macro", **vars(f)} for f in l0] + [{"ruolo": "COT", **vars(cot0.file)}]
    assert ing.fonti[1:] == attese
    with pytest.raises(ConfigError, match="calendario macro: i file coprono fino al 2025-09-27"):
        S2.prepara("GC", dt.date(2020, 1, 2), FINE_CONFERMA, "dati", False)
    a["input"]["eventi"] = []                                    # senza calendari si ferma sul COT
    with pytest.raises(ConfigError, match="COT cot/cot_GC_088691.csv: i file coprono fino al 2025-09-27"):
        S2.prepara("GC", dt.date(2020, 1, 2), FINE_CONFERMA, "dati", False)


@veri
def test_conferma_gc_passa_cl_si_ferma():
    """Config di conferma proposta, ultima sessione 2026-10-16, taglio 2026-10-17: GC (macro + COT GC della cartella
    nuova) passa; CL si ferma sul COT (cot_CL solo fino al 2025-09-27), e l'EIA si ferma allo stesso modo; il COT CL
    cercato nella cartella nuova non c'è. Nessun valore letto si confronta o si stampa: solo esito e conteggi."""
    esterni.azzera_registro_causali()
    try:
        c, a = forma_conferma(_comune_attuale(), _attivo("GC"))
        par = Nodo(c, "comune.json")["input"]
        t, _p, letti = esterni.leggi_calendario(par, "macro", TAGLIO, FINE_CONFERMA)
        assert isinstance(t, esterni.TempiCausali) and len(letti) == 6
        cot = esterni.leggi_cot_config(par, Nodo(a, "GC.json")["input"]["cot"], TAGLIO, FINE_CONFERMA)
        assert cot.file.righe == 1084
        c2, a2 = forma_conferma(_comune_attuale(), _attivo("CL"))
        par2 = Nodo(c2, "comune.json")["input"]
        with pytest.raises(ConfigError, match="COT cot/cot_CL_067651.csv: i file coprono fino al 2025-09-27"):
            esterni.leggi_cot_config(par2, Nodo(a2, "CL.json")["input"]["cot"], TAGLIO, FINE_CONFERMA)
        with pytest.raises(ConfigError, match="calendario eia: i file coprono fino al 2025-09-27"):
            esterni.leggi_calendario(par2, "eia", TAGLIO, FINE_CONFERMA)
        a2["input"]["cot"]["fonte"] = "cot_calendari_conferma"
        with pytest.raises(ConfigError, match="nessuna voce con sha per cot/cot_CL_067651.csv"):
            esterni.leggi_cot_config(par2, Nodo(a2, "CL.json")["input"]["cot"], TAGLIO, FINE_CONFERMA)
        # la config di conferma che punta ai soli file vecchi (il difetto di R2): si ferma, mai il tappo in silenzio
        c3, _a3 = forma_nuova_scoperta(_comune_attuale(), _attivo("GC"))
        with pytest.raises(ConfigError, match="calendario macro: i file coprono fino al 2025-09-27"):
            esterni.leggi_calendario(Nodo(c3, "comune.json")["input"], "macro", TAGLIO, FINE_CONFERMA)
        # solo le copie 2010-2025 dalla cartella nuova: copre_fino 2025-09-27, si ferma
        c4 = copy.deepcopy(c)
        c4["input"]["eventi"]["macro"] = [v for v in c4["input"]["eventi"]["macro"] if "2010_2025" in v["file"]]
        with pytest.raises(ConfigError, match="calendario macro: i file coprono fino al 2025-09-27"):
            esterni.leggi_calendario(Nodo(c4, "comune.json")["input"], "macro", TAGLIO, FINE_CONFERMA)
    finally:
        esterni.azzera_registro_causali()
