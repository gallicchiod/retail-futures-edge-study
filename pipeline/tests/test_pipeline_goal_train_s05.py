"""Test con risposta nota dello stadio 5 in goal_train (integrazione dell'08/11/2026): interruttore spento al merge, ordine dopo la 4v, salto, ricalcolo mirato, livelli (esteso
predefinito per lo stadio 5, completo per il 4), ``--repliche`` errore duro, guardia sugli ingressi definitivi (compreso lo stadio 4). Operatori finti su dati sintetici in tmp_path:
la logica di goal_train e' tutta qui; lo stadio vero ha i suoi test (``test_pipeline_s05_*``)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipeline import goal_train as G
from pipeline.comune.config import ConfigError
from pipeline.comune.definitivi import IngressoNonDefinitivo
from pipeline.tests.test_pipeline_goal_train import D0, D1, azioni
from pipeline.tests.test_pipeline_goal_train_s04 import Finti4


class Finti5(Finti4):
    """Operatori finti con lo stadio 5: livelli (predefinito esteso), file delle etichette e di C1, uscite per mercato, fonti."""

    def __init__(self, base: Path, commit: str = "aaaaaaa1111") -> None:
        super().__init__(base, commit)
        self.cod["5"] = {"stadio.py": "v0"}
        self.cod["5v"] = {"verifica.py": "v0"}
        self.fonti5 = {"config_s05": "c0"}
        self.ricevute5: list[tuple] = []

    def livelli5(self):
        return "esteso", ("completo", "esteso")

    def file_etichette5(self, asset):
        return list(self.file_etichette4(asset))

    def file_c1_5(self):
        return [f"uscite_{self.ricevute4[-1][1]}.json"]                 # le uscite finte dello stadio 4 portano il nome del suo livello

    def impronte5(self, livello):
        return {**self.fonti5, "livello": livello}

    def uscite5(self, mercato, livello):
        return [f"quanto_{livello}.json"]

    def esegui5(self, mercato, d0, d1, prova, etichette, livello):
        self.chiamate.append(("5", mercato))
        self.ricevute5.append((dict(etichette), livello))
        c = self.cartella("5", mercato, d0, d1, "prova" if prova else self._commit[:7])
        c.mkdir(parents=True, exist_ok=True)
        for nome in self.uscite5(mercato, livello):
            (c / nome).write_text(json.dumps(["5", mercato, livello, self.cod["5"], self.fonti5, sorted(etichette.items())]))
        return c

    def verifica5(self, mercato, d0, d1, cartella, etichette, livello, prova):
        self.chiamate.append(("5v", mercato))
        passa = self.bocciata != "5v"
        (cartella / "verifica.json").write_text(json.dumps({"passa": passa, "livello": livello}))
        return {"passa": passa}


def corri5(op, assets=("A",), **kw):
    kw.setdefault("stadio3", True)
    kw.setdefault("stadio4", True)
    kw.setdefault("stadio5", True)
    return G.goal_train(list(assets), D0, D1, kw.pop("prova", True), op=op, **kw)


def test_lo_stadio_5_e_acceso_e_la_tabella_degli_stadi_lo_conosce(tmp_path):
    assert G.STADIO_5_ATTIVO is True                                     # acceso l'08/11/2026 in un commit proprio, dopo il revisore pre-integrazione e il merge
    assert G.STADI["5"]["modulo"] == "pipeline.s05_quanto_verso.stadio" and G.STADI["5v"]["modulo"] == "pipeline.s05_quanto_verso.verifica"
    assert G.STADI["5"]["cartella"] == G.STADI["5v"]["cartella"] == "s05_quanto_verso" and G.STADI["5v"]["verifica"] is True and G.STADI["5"]["uscite"] is None
    assert G.ORDINE == G.ORDINE_4 + ("5", "5v") and G.ORDINE_4 == G.ORDINE_3 + ("4", "4v") and G.VERIFICA_DI["5"] == "5v"
    op = Finti5(tmp_path)
    r = G.goal_train(["A"], D0, D1, True, op=op, stadio5=False)           # interruttore spento a mano: la catena si ferma a 4v
    assert ("5", "A") not in op.chiamate and [x["stadio"] for x in r if x["azione"] != "decisione"][-1] == "4v"
    with pytest.raises(ConfigError, match="non ancora attivo"):
        G.goal_train(["A"], D0, D1, True, fino_a="5", op=op, stadio5=False)
    with pytest.raises(ConfigError, match="non ancora attivo"):
        G.goal_train(["A"], D0, D1, True, fino_a="5v", op=op, stadio5=False)
    op_a = Finti5(tmp_path / "acceso")
    r = G.goal_train(["A"], D0, D1, True, op=op_a)                        # senza argomento: STADIO_5_ATTIVO vero, lo stadio 5 e' nella catena
    assert ("5", "A") in op_a.chiamate and [x["stadio"] for x in r if x["azione"] != "decisione"][-1] == "5v"
    with pytest.raises(ConfigError, match="serve lo stadio 4"):
        corri5(op, stadio4=False)
    r = corri5(Finti5(tmp_path / "b"))
    assert {x["stadio"] for x in r} >= {"5", "5v"}


def test_stadio_5_in_ordine_dopo_la_verifica_del_4_con_le_etichette_di_tutti_gli_stadi(tmp_path):
    op = Finti5(tmp_path, commit="eeeeeee5555")
    corri5(op, prova=False)
    assert op.chiamate[-3:] == [("4v", "A"), ("5", "A"), ("5v", "A")]
    etichette, livello = op.ricevute5[0]
    assert etichette == {"dati": "eeeeeee", "input": "eeeeeee", "prep": "eeeeeee", "s03": "eeeeeee", "s04": "eeeeeee"} and livello == "esteso"
    m = json.loads(next((tmp_path / "A" / "s05_quanto_verso").rglob("stadio_5.json")).read_text())
    assert m["schema"] == "stadio_v1" and m["parametri"]["livello"] == "esteso" and "repliche" not in m["parametri"] and m["parametri"]["s04"] == "eeeeeee"
    assert sorted(m["uscite"]) == ["quanto_esteso.json"] and m["ingressi"]["fonti"]["config_s05"] == "c0" and set(m["ingressi"]["uscite_4"]) == {"uscite_completo.json"}
    assert set(m["ingressi"]["etichette_s03"]) == {"etichette_MA.json"} and set(m["ingressi"]["minuto_partner"]) == {"X"} and "impronta_4" in m["ingressi"]
    assert {p.name for p in tmp_path.glob("A/*")} == {"1_dati", "2_input", "3_prep", "s03_etichette", "s04_quando", "s05_quanto_verso"}


def test_secondo_lancio_salta_tutto_incluso_il_5(tmp_path):
    op = Finti5(tmp_path)
    corri5(op)
    prima = list(op.chiamate)
    r = corri5(op)
    assert op.chiamate == prima
    assert {a for _, _, a in azioni(r) if a != "decisione"} == {"saltato"} and [(s, a) for s, _, a in azioni(r)][-5:-1] == [
        ("4", "saltato"), ("4v", "saltato"), ("5", "saltato"), ("5v", "saltato")]


def test_cambia_una_fonte_o_il_codice_del_5_si_rifanno_solo_il_5_e_il_5v(tmp_path):
    op = Finti5(tmp_path)
    corri5(op)
    op.chiamate.clear()
    op.fonti5 = {"config_s05": "c1"}
    r = corri5(op)
    assert op.chiamate == [("5", "A"), ("5v", "A")]
    assert [a for s, _, a in azioni(r) if s != "5" and s != "5v" and a != "decisione"] == ["saltato"] * 11
    op.chiamate.clear()
    op.cod["5"] = {"stadio.py": "v1"}
    corri5(op)
    assert op.chiamate == [("5", "A"), ("5v", "A")]


def test_cambia_il_codice_del_4_si_rifanno_il_4_e_il_5_se_le_uscite_cambiano(tmp_path):
    op = Finti5(tmp_path)
    corri5(op)
    op.chiamate.clear()
    op.cod["4"] = {"stadio.py": "v1"}                         # le uscite finte del 4 dipendono dal codice: sha diverso
    corri5(op)
    assert op.chiamate == [("4", "A"), ("4v", "A"), ("5", "A"), ("5v", "A")]


def test_livelli_il_5_va_a_esteso_il_4_a_completo_e_un_livello_esplicito_vale_per_tutti(tmp_path):
    op = Finti5(tmp_path)
    corri5(op, prova=False)                                                       # livello assente: i predefiniti di ogni stadio
    assert op.ricevute4[-1][1] == "completo" and op.ricevute5[-1][1] == "esteso"
    op2 = Finti5(tmp_path / "e")
    corri5(op2, prova=True, livello="esteso")                                     # --livello esteso vale per i tre stadi (in prova)
    assert op2.ricevute4[-1][1] == "esteso" and op2.ricevute5[-1][1] == "esteso"
    op3 = Finti5(tmp_path / "p")
    with pytest.raises(ConfigError, match="livello più alto"):
        corri5(op3, prova=False, livello="completo")                              # lo stadio 3 ufficiale resta all'esteso: il completo del 5 si lancia solo in prova
    corri5(op3, livello="completo")
    assert op3.ricevute5[-1][1] == "completo"
    corri5(op3, livello="rapido")
    assert op3.ricevute5[-1][1] == "rapido"
    with pytest.raises(ConfigError, match="sconosciuto"):
        corri5(op3, livello="enorme")


def test_d2_stadio_5_ufficiale_con_livello_del_4_non_predefinito_e_errore_subito(tmp_path):
    """Revisore pre-integrazione, D2: ``--livello esteso`` ufficiale porterebbe lo stadio 4 all'esteso e la guardia del 5 lo boccerebbe dopo ore: l'errore e' in testa, prima di ogni calcolo."""
    op = Finti5(tmp_path)
    with pytest.raises(ConfigError, match="solo il livello predefinito"):
        corri5(op, prova=False, livello="esteso")
    assert op.chiamate == []
    with pytest.raises(ConfigError, match="solo il livello predefinito"):
        corri5(op, prova=False, livello="esteso", fino_a="5v")
    assert op.chiamate == []
    corri5(op, prova=True, livello="esteso")                                      # in prova e' ammesso
    corri5(Finti5(tmp_path / "s"), prova=False, livello="esteso", fino_a="4v")     # senza lo stadio 5 nella catena nessuna restrizione nuova
    corri5(Finti5(tmp_path / "t"), prova=False)                                   # livello assente: i predefiniti


def test_il_livello_ufficiale_del_5_viene_dalla_config_e_un_livello_non_ufficiale_e_errore(tmp_path):
    class SoloCompleto(Finti5):
        def livelli5(self):
            return "completo", ("completo",)
    op = SoloCompleto(tmp_path)
    corri5(op, prova=False, livello=None)
    assert op.ricevute5[-1][1] == "completo"
    with pytest.raises(ConfigError, match="nelle uscite ufficiali dello stadio 5"):
        corri5(SoloCompleto(tmp_path / "x"), prova=False, livello="esteso")


def test_repliche_sono_un_errore_duro_con_lo_stadio_5_e_valgono_ancora_fino_al_4(tmp_path):
    op = Finti5(tmp_path)
    with pytest.raises(ConfigError, match="--repliche non esiste per lo stadio 5"):
        corri5(op, repliche=True)
    with pytest.raises(ConfigError, match="--repliche non esiste per lo stadio 5"):
        corri5(op, repliche=True, fino_a="5v")
    assert op.chiamate == []                                                       # errore prima di calcolare qualunque stadio
    r = corri5(op, repliche=True, fino_a="4v")
    assert op.ricevute4[-1][2] is True and [x["stadio"] for x in r if x["azione"] != "decisione"][-1] == "4v" and ("5", "A") not in op.chiamate


def test_una_verifica_5v_bocciata_ferma_la_catena(tmp_path):
    op = Finti5(tmp_path)
    op.bocciata = "5v"
    with pytest.raises(G.StadioFallito, match="5v"):
        corri5(op)


# ------------------------------------------------------------------------------------------ guardia sugli ingressi definitivi
def test_la_guardia_dello_stadio_5_copre_1_2_2_1_4_3_e_4_solo_nelle_uscite_ufficiali(tmp_path):
    op = Finti5(tmp_path / "prova")
    corri5(op, prova=True)
    assert op.guardie == []
    op2 = Finti5(tmp_path / "uff")
    corri5(op2, prova=False)
    assert op2.guardie == [("2", "A"), ("1.4", "A"), ("1.2", "A"), ("1.2", "X"), ("2", "A"), ("1.4", "A"), ("3", "A"),
                           ("1.2", "A"), ("1.2", "X"), ("2", "A"), ("1.4", "A"), ("3", "A"), ("4", "A")]


def test_un_ingresso_non_definitivo_ferma_lo_stadio_5_prima_di_partire(tmp_path):
    op = Finti5(tmp_path)
    op.non_definitivo = "4"
    with pytest.raises(IngressoNonDefinitivo, match="non definitivo"):
        corri5(op, prova=False)
    assert ("4", "A") in op.chiamate and ("5", "A") not in op.chiamate


def test_la_guardia_vale_anche_quando_gli_stadi_sono_saltati(tmp_path):
    op = Finti5(tmp_path)
    corri5(op, prova=False)
    op.chiamate.clear()
    op.non_definitivo = "4"                                                        # l'uscita del 4 diventa non definitiva fra due lanci
    with pytest.raises(IngressoNonDefinitivo):
        corri5(op, prova=False)
    assert op.chiamate == []


# ------------------------------------------------------------------------------------------ operatori veri (solo config, nessun dato)
def test_gli_operatori_veri_leggono_livelli_file_e_uscite_dalla_config_sigillata():
    op = G.OperatoriPipeline()
    assert op.livelli5() == ("esteso", ("completo", "esteso")) and op.livelli4() == ("completo", ("completo", "esteso"))
    assert len(op.uscite5("GC", "esteso")) == len(op.uscite5("NQ", "esteso")) == 37 and len(op.uscite5("ES", "esteso")) == 22
    assert not any("V_" in n for n in op.uscite5("ES", "esteso")) and "uscite/F2023/V_d2.parquet" in op.uscite5("NQ", "esteso")
    assert op.file_etichette5("NQ")[-1] == "etichette/V_h30_k100.parquet" and op.file_etichette5("ES") == op.file_etichette4("ES") and len(op.file_etichette5("NQ")) == 3
    assert op.file_c1_5()[:3] == ["uscite/F2019/C1.parquet", "uscite/F2019/soglie.json", "uscite/F2019/selezione.json"] and len(op.file_c1_5()) == 15
    f = op.impronte5("esteso")
    assert set(f) == {"config_s05", "config_s04", "config_s03", "calendario_cme", "livello"} and f["livello"] == "esteso"


def test_la_guardia_vera_accetta_per_lo_stadio_5_solo_il_livello_predefinito(tmp_path):
    """Con un'uscita finta al livello «completo» la guardia dice «livello»; all'«esteso» passa il controllo di livello e si ferma sul codice (la cartella e' finta)."""
    from pipeline.tests.test_pipeline_definitivi import scrivi_ingresso
    op = G.OperatoriPipeline()
    with pytest.raises(IngressoNonDefinitivo, match="livello «completo»"):
        op.guardia("5", "GC", scrivi_ingresso(tmp_path / "a", stadio="5", verifica="5v", livello="completo"))
    with pytest.raises(IngressoNonDefinitivo, match="codice|config"):
        op.guardia("5", "GC", scrivi_ingresso(tmp_path / "b", stadio="5", verifica="5v", livello="esteso"))
    with pytest.raises(IngressoNonDefinitivo, match="livello «esteso»"):
        op.guardia("4", "GC", scrivi_ingresso(tmp_path / "c", stadio="4", verifica="4v", livello="esteso"))                  # per lo stadio 4 l'esteso non e' definitivo
