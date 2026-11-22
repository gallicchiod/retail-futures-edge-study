"""Test con risposta nota dello stadio 4 in goal_train (integrazione del 06/11/2026): ordine, salto, livelli (completo predefinito per lo
stadio 4, esteso disponibile, rapido solo in prova), ``--repliche``, guardia sugli ingressi definitivi. Operatori finti su dati sintetici in
tmp_path: la logica di goal_train è tutta qui; lo stadio vero ha i suoi test (``test_pipeline_s04_*``)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipeline import goal_train as G
from pipeline.comune.config import ConfigError
from pipeline.comune.definitivi import IngressoNonDefinitivo
from pipeline.tests.test_pipeline_goal_train import D0, D1, Finti3, azioni


class Finti4(Finti3):
    """Operatori finti con lo stadio 4: livelli (predefinito completo), partner, file delle etichette, uscite per livello e repliche."""

    def __init__(self, base: Path, commit: str = "aaaaaaa1111") -> None:
        super().__init__(base, commit)
        self.cod["4"] = {"stadio.py": "v0"}
        self.cod["4v"] = {"verifica.py": "v0"}
        self.fonti4 = {"config_s04": "c0"}
        self.ricevute4: list[tuple] = []

    def livelli4(self):
        return "completo", ("completo", "esteso")

    def partner4(self, asset):
        return ["X"]

    def file_etichette4(self, asset):
        return [f"etichette_{self.MERCATI[asset]}.json"]

    def impronte4(self, livello, repliche):
        return {**self.fonti4, "livello": livello, "repliche": str(repliche)}

    def uscite4(self, mercato, livello, repliche):
        return [f"uscite_{livello}.json"] + (["caso.json"] if repliche else [])

    def esegui4(self, mercato, d0, d1, prova, etichette, livello, repliche):
        self.chiamate.append(("4", mercato))
        self.ricevute4.append((dict(etichette), livello, repliche))
        c = self.cartella("4", mercato, d0, d1, "prova" if prova else self._commit[:7])
        c.mkdir(parents=True, exist_ok=True)
        for nome in self.uscite4(mercato, livello, repliche):
            (c / nome).write_text(json.dumps(["4", mercato, livello, repliche, self.cod["4"], self.fonti4, sorted(etichette.items())]))
        return c

    def verifica4(self, mercato, d0, d1, cartella, etichette, livello, prova, repliche):
        self.chiamate.append(("4v", mercato))
        passa = self.bocciata != "4v"
        (cartella / "verifica.json").write_text(json.dumps({"passa": passa, "livello": livello}))
        return {"passa": passa}


def corri4(op, assets=("A",), **kw):
    kw.setdefault("stadio3", True)
    kw.setdefault("stadio4", True)
    kw.setdefault("stadio5", False)            # lo stadio 5 e' attivo dall'08/11/2026: i suoi test stanno in test_pipeline_goal_train_s05.py (i finti di questo file non lo hanno)
    return G.goal_train(list(assets), D0, D1, kw.pop("prova", True), op=op, **kw)


def test_lo_stadio_4_e_attivo_con_l_interruttore_ma_si_puo_spegnere_e_la_tabella_degli_stadi_lo_conosce(tmp_path):
    assert G.STADIO_4_ATTIVO is True                                      # acceso il 06/11/2026 dopo il revisore, l'emendamento sigillato e il merge
    assert G.STADI["4"]["modulo"] == "pipeline.s04_quando.stadio" and G.STADI["4v"]["modulo"] == "pipeline.s04_quando.verifica"
    assert G.STADI["4"]["cartella"] == G.STADI["4v"]["cartella"] == "s04_quando" and G.STADI["4v"]["verifica"] is True
    op = Finti4(tmp_path)
    r = G.goal_train(["A"], D0, D1, True, op=op, stadio4=False, stadio5=False)           # interruttore spento a mano: la catena si ferma a 3v
    assert ("4", "A") not in op.chiamate and r[-1]["stadio"] == "3"
    with pytest.raises(ConfigError, match="non ancora attivo"):
        G.goal_train(["A"], D0, D1, True, fino_a="4", op=op, stadio4=False, stadio5=False)
    r = G.goal_train(["A"], D0, D1, True, op=Finti4(tmp_path / "b"), stadio5=False)      # senza argomento: lo stadio 4 e' nella catena
    assert {x["stadio"] for x in r} >= {"4", "4v"}
    with pytest.raises(ConfigError, match="serve lo stadio 3"):
        corri4(op, stadio3=False)


def test_stadio_4_in_ordine_dopo_la_verifica_del_3_con_le_etichette_di_tutti_gli_stadi(tmp_path):
    op = Finti4(tmp_path, commit="ddddddd4444")
    corri4(op, prova=False)
    assert op.chiamate[-3:] == [("3v", "A"), ("4", "A"), ("4v", "A")]
    etichette, livello, repliche = op.ricevute4[0]
    assert etichette == {"dati": "ddddddd", "input": "ddddddd", "prep": "ddddddd", "s03": "ddddddd"} and livello == "completo" and repliche is False
    m = json.loads(next((tmp_path / "A" / "s04_quando").rglob("stadio_4.json")).read_text())
    assert m["schema"] == "stadio_v1" and m["parametri"]["livello"] == "completo" and m["parametri"]["repliche"] is False
    assert sorted(m["uscite"]) == ["uscite_completo.json"] and m["ingressi"]["fonti"]["config_s04"] == "c0"
    assert set(m["ingressi"]["etichette_s03"]) == {"etichette_MA.json"} and set(m["ingressi"]["minuto_partner"]) == {"X"}
    assert {p.name for p in tmp_path.glob("A/*")} == {"1_dati", "2_input", "3_prep", "s03_etichette", "s04_quando"}


def test_secondo_lancio_salta_tutto_incluso_il_4(tmp_path):
    op = Finti4(tmp_path)
    corri4(op)
    prima = list(op.chiamate)
    r = corri4(op)
    assert op.chiamate == prima
    assert {a for _, _, a in azioni(r) if a != "decisione"} == {"saltato"} and [(s, a) for s, _, a in azioni(r)][-4:-1] == [
        ("3v", "saltato"), ("4", "saltato"), ("4v", "saltato")]


def test_cambia_una_fonte_o_il_codice_del_4_si_rifanno_solo_il_4_e_il_4v(tmp_path):
    op = Finti4(tmp_path)
    corri4(op)
    op.chiamate.clear()
    op.fonti4 = {"config_s04": "c1"}
    r = corri4(op)
    assert op.chiamate == [("4", "A"), ("4v", "A")]
    assert [a for s, _, a in azioni(r) if s in ("1.2", "1.3", "2", "2v", "1.4", "1.4v", "3", "3v") and a != "decisione"] == ["saltato"] * 9
    op.chiamate.clear()
    op.cod["4"] = {"stadio.py": "v1"}
    corri4(op)
    assert op.chiamate == [("4", "A"), ("4v", "A")]


def test_cambia_il_codice_del_3_si_rifa_anche_il_4_se_le_etichette_cambiano(tmp_path):
    op = Finti4(tmp_path)
    corri4(op)
    op.chiamate.clear()
    op.cod["3"] = {"stadio.py": "v1"}                         # le uscite finte del 3 dipendono dal codice: sha diverso
    corri4(op)
    assert op.chiamate == [("3", "A"), ("3v", "A"), ("4", "A"), ("4v", "A")]


def test_livelli_il_4_va_a_completo_il_3_a_esteso_e_l_esteso_si_porta_anche_al_4(tmp_path):
    op = Finti4(tmp_path)
    corri4(op, prova=False)                                                       # livello assente: i predefiniti di ogni stadio
    assert op.ricevute4[-1][1] == "completo" and op.ricevute[-1] is not None
    m3 = json.loads(next((tmp_path / "A" / "s03_etichette").rglob("stadio_3.json")).read_text())
    assert m3["parametri"]["livello"] == "esteso"
    op2 = Finti4(tmp_path / "e")
    corri4(op2, prova=False, livello="esteso")                                    # --livello esteso vale per i due stadi
    assert op2.ricevute4[-1][1] == "esteso"
    assert json.loads(next((tmp_path / "e" / "A" / "s04_quando").rglob("stadio_4.json")).read_text())["parametri"]["livello"] == "esteso"
    op3 = Finti4(tmp_path / "p")
    with pytest.raises(ConfigError, match="livello più alto"):
        corri4(op3, prova=False, livello="completo")                              # lo stadio 3 ufficiale resta all'esteso
    with pytest.raises(ConfigError, match="livello più alto"):
        corri4(op3, prova=False, livello="rapido")
    corri4(op3, livello="rapido")                                                 # in prova qualunque livello
    assert op3.ricevute4[-1][1] == "rapido"
    with pytest.raises(ConfigError, match="sconosciuto"):
        corri4(op3, livello="enorme")


def test_il_livello_ufficiale_del_4_viene_dalla_config_e_un_livello_non_ufficiale_e_errore(tmp_path):
    class SoloEsteso(Finti4):
        def livelli4(self):
            return "esteso", ("esteso",)
    op = SoloEsteso(tmp_path)
    corri4(op, prova=False)
    assert op.ricevute4[-1][1] == "esteso"


def test_repliche_cambiano_le_uscite_e_l_impronta_del_solo_4_e_non_vanno_prima_del_4(tmp_path):
    op = Finti4(tmp_path)
    corri4(op)
    op.chiamate.clear()
    r = corri4(op, repliche=True)
    assert op.chiamate == [("4", "A"), ("4v", "A")] and op.ricevute4[-1][2] is True
    assert [a for s, _, a in azioni(r) if s in ("1.2", "1.3", "2", "2v", "1.4", "1.4v", "3", "3v") and a != "decisione"] == ["saltato"] * 9
    m = json.loads(next((tmp_path / "A" / "s04_quando").rglob("stadio_4.json")).read_text())
    assert m["parametri"]["repliche"] is True and sorted(m["uscite"]) == ["caso.json", "uscite_completo.json"]
    with pytest.raises(ConfigError, match="--repliche vale per lo stadio 4"):
        corri4(op, repliche=True, fino_a="3")


def test_il_default_e_senza_repliche(tmp_path):
    op = Finti4(tmp_path)
    corri4(op)
    assert op.ricevute4[-1][2] is False


def test_una_verifica_4v_bocciata_ferma_la_catena(tmp_path):
    op = Finti4(tmp_path)
    op.bocciata = "4v"
    with pytest.raises(G.StadioFallito, match="4v"):
        corri4(op)


# ------------------------------------------------------------------------------------------ guardia sugli ingressi definitivi
def test_la_guardia_si_applica_solo_nelle_uscite_ufficiali(tmp_path):
    op = Finti4(tmp_path / "prova")
    corri4(op, prova=True)
    assert op.guardie == []                                                       # --prova: ingressi non definitivi ammessi
    op2 = Finti4(tmp_path / "uff")
    corri4(op2, prova=False)
    # prima del 3: 2 e 1.4 dell'asset; prima del 4: 1.2 dell'asset e del partner, 2, 1.4, 3
    assert op2.guardie == [("2", "A"), ("1.4", "A"), ("1.2", "A"), ("1.2", "X"), ("2", "A"), ("1.4", "A"), ("3", "A")]


def test_un_ingresso_non_definitivo_ferma_lo_stadio_3_prima_di_partire(tmp_path):
    op = Finti4(tmp_path)
    op.non_definitivo = "2"
    with pytest.raises(IngressoNonDefinitivo, match="non definitivo"):
        corri4(op, prova=False)
    assert ("3", "A") not in op.chiamate and ("4", "A") not in op.chiamate


def test_un_ingresso_non_definitivo_ferma_lo_stadio_4_prima_di_partire(tmp_path):
    op = Finti4(tmp_path)
    op.non_definitivo = "3"
    with pytest.raises(IngressoNonDefinitivo, match="non definitivo"):
        corri4(op, prova=False)
    assert ("3", "A") in op.chiamate and ("4", "A") not in op.chiamate


def test_la_guardia_vale_anche_quando_gli_stadi_sono_saltati(tmp_path):
    op = Finti4(tmp_path)
    corri4(op, prova=False)
    op.chiamate.clear()
    op.non_definitivo = "1.2"                                                     # un ingresso del 4 diventa non definitivo fra due lanci
    with pytest.raises(IngressoNonDefinitivo):
        corri4(op, prova=False)
    assert op.chiamate == []
