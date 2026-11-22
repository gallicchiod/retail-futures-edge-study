"""Test con risposta nota di goal_train (passo 0.5): ordine degli stadi, salto quando nulla cambia, ricalcolo quando
cambia un parametro, il codice o la config, errori duri sui manifest che non tornano. Operatori finti su dati sintetici
in tmp_path (nessun dato vero, nessuno step vero): la logica di goal_train è tutta qui; gli step veri hanno i loro test."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pytest

import pipeline.__main__ as M
from pipeline import goal_train as G
from pipeline.comune.config import ConfigError
from pipeline.comune.definitivi import IngressoNonDefinitivo

D0, D1 = dt.date(2024, 1, 1), dt.date(2024, 3, 29)


class Finti:
    """Operatori sintetici: ogni esecuzione scrive file il cui contenuto dipende da stadio, mercato, codice e config."""

    def __init__(self, base: Path, commit: str = "aaaaaaa1111") -> None:
        self.base = base
        self._commit = commit
        self.chiamate: list[tuple[str, str]] = []
        self.cfg = {"A": {"comune": "c0"}, "X": {"comune": "c0"}}
        self.cod = {s: {"modulo.py": "v0"} for s in G.ORDINE}
        self.bocciata: str | None = None

    def incrociati(self, asset: str) -> list[str]:
        return ["X"]

    def finestra(self, mercato: str, d0: dt.date, d1: dt.date) -> tuple[dt.date, dt.date]:
        return d0, d1

    def cartella(self, stadio: str, mercato: str, d0: dt.date, d1: dt.date, etichetta: str) -> Path:
        return self.base / mercato / G.STADI[stadio]["cartella"] / f"{d0}_{d1}" / etichetta

    def config_sha(self, mercato: str) -> dict[str, str]:
        return dict(self.cfg[mercato])

    def codice(self, stadio: str) -> dict[str, str]:
        return dict(self.cod[stadio])

    def commit(self) -> str:
        return self._commit

    def esegui(self, stadio, mercato, d0, d1, prova, etichette, mese) -> Path:
        self.chiamate.append((stadio, mercato))
        c = self.cartella(stadio, mercato, d0, d1, "prova" if prova else self._commit[:7])
        c.mkdir(parents=True, exist_ok=True)
        for nome in G.STADI[stadio]["uscite"]:
            (c / nome).write_text(json.dumps([stadio, mercato, self.cod[stadio], self.cfg[mercato], mese,
                                              sorted(etichette.items())]))
        return c

    def verifica(self, stadio, mercato, d0, d1, cartella, etichette) -> dict:
        self.chiamate.append((stadio, mercato))
        passa = self.bocciata != stadio
        (cartella / "verifica.json").write_text(json.dumps({"passa": passa}))
        return {"passa": passa}


def corri(op: Finti, **kw) -> list[dict]:
    kw.setdefault("stadio3", False)            # catena degli stadi 1-2-1.4 (lo stadio 3 e' attivo dal 02/11/2026, i test dello stadio 3 usano corri3)
    kw.setdefault("stadio4", False)            # lo stadio 4 e' attivo dal 06/11/2026: i test dello stadio 4 stanno in test_pipeline_goal_train_s04.py
    kw.setdefault("stadio5", False)            # lo stadio 5 e' attivo dall'08/11/2026: i suoi test stanno in test_pipeline_goal_train_s05.py
    return G.goal_train(["A"], D0, D1, kw.pop("prova", True), op=op, **kw)


def azioni(rapporto: list[dict]) -> list[tuple[str, str, str]]:
    return [(r["stadio"], r["mercato"], r["azione"]) for r in rapporto]


def test_ordine_degli_stadi_e_dei_mercati(tmp_path):
    op = Finti(tmp_path)
    corri(op)
    # 1.2 e 1.3 dell'asset, poi 1.2 dell'incrociato (in prova non si verifica), poi 2 → verifica → 1.4 → verifica
    assert op.chiamate == [("1.2", "A"), ("1.3", "A"), ("1.2", "X"), ("2", "A"), ("2v", "A"), ("1.4", "A"),
                           ("1.4v", "A")]
    assert G.ORDINE_BASE == ("1.2", "1.3", "2", "2v", "1.4", "1.4v")
    assert G.ORDINE_3 == G.ORDINE_BASE + ("3", "3v")     # lo stadio 3 e' nella tabella; senza stadio3 la catena si ferma a 1.4v
    assert G.ORDINE_4 == G.ORDINE_3 + ("4", "4v")        # lo stadio 4 e' nella tabella; senza stadio4 la catena si ferma a 3v
    assert G.ORDINE == G.ORDINE_4 + ("5", "5v")          # lo stadio 5 e' nella tabella; senza stadio5 la catena si ferma a 4v


def test_ogni_stadio_riceve_l_etichetta_dell_uscita_prima(tmp_path):
    op = Finti(tmp_path, commit="bbbbbbb2222")
    corri(op, prova=False)
    for stadio, cartella in (("2", "2_input"), ("1.4", "3_prep")):
        uscita = next((tmp_path / "A" / cartella).rglob(G.STADI[stadio]["uscite"][0]))
        etichette = json.loads(uscita.read_text())[-1]
        assert ["dati", "bbbbbbb"] in etichette
        if stadio == "1.4":
            assert ["input", "bbbbbbb"] in etichette


def test_secondo_lancio_identico_salta_tutto_e_non_chiama_nessuno_step(tmp_path):
    op = Finti(tmp_path)
    corri(op)
    prima = list(op.chiamate)
    r = corri(op)
    assert op.chiamate == prima                         # nessuna chiamata in più
    assert {a for _, _, a in azioni(r)} == {"saltato"} and len(r) == 7


def test_cambia_un_parametro_si_ricalcola_solo_da_li_in_poi(tmp_path):
    op = Finti(tmp_path)
    corri(op, mese="2024-11")
    op.chiamate.clear()
    r = corri(op, mese="2024-12")
    assert azioni(r) == [("1.2", "A", "saltato"), ("1.3", "A", "saltato"), ("1.2", "X", "saltato"),
                         ("2", "A", "saltato"), ("2v", "A", "saltato"), ("1.4", "A", "calcolato"),
                         ("1.4v", "A", "calcolato")]
    assert op.chiamate == [("1.4", "A"), ("1.4v", "A")]


def test_cambia_il_codice_di_uno_stadio_si_ricalcola_lui_e_quello_che_ne_dipende(tmp_path):
    op = Finti(tmp_path)
    corri(op)
    op.chiamate.clear()
    op.cod["2"] = {"modulo.py": "v1"}
    r = corri(op)
    assert op.chiamate == [("2", "A"), ("2v", "A"), ("1.4", "A"), ("1.4v", "A")]   # le uscite di 2 cambiano
    assert [a for s, _, a in azioni(r) if s in ("1.2", "1.3")] == ["saltato"] * 3     # 1.2 A, 1.3 A, 1.2 X


def test_codice_cambiato_ma_uscita_identica_a_valle_non_si_ricalcolano(tmp_path):
    """L'impronta degli ingressi è lo sha256 delle uscite: se lo stadio cambia ma scrive gli stessi byte, lo stadio
    dopo non ha nulla di nuovo da leggere (la verifica del suo stadio, che porta il codice, si rifà)."""
    op = Finti(tmp_path)
    corri(op)
    op.chiamate.clear()
    # stesse uscite: il contenuto finto dipende dal codice, quindi lo rendiamo indipendente
    originale = op.esegui

    def esegui_costante(stadio, mercato, d0, d1, prova, etichette, mese):
        c = originale(stadio, mercato, d0, d1, prova, etichette, mese)
        for nome in G.STADI[stadio]["uscite"]:
            (c / nome).write_text("costante")
        return c

    op.esegui = esegui_costante
    op.cod["2"] = {"modulo.py": "v1"}
    corri(op)                                          # 2 e 2v si rifanno con uscite «costante»
    op.chiamate.clear()
    op.cod["2"] = {"modulo.py": "v2"}
    r = corri(op)
    assert op.chiamate == [("2", "A"), ("2v", "A")]    # 1.4 e 1.4v: ingressi (sha delle uscite di 2) uguali → saltati
    assert azioni(r)[-2:] == [("1.4", "A", "saltato"), ("1.4v", "A", "saltato")]


def test_cambia_la_config_dell_asset_si_ricalcola_la_catena_ma_non_l_incrociato(tmp_path):
    op = Finti(tmp_path)
    corri(op)
    op.chiamate.clear()
    op.cfg["A"] = {"comune": "c1"}
    r = corri(op)
    assert ("1.2", "X", "saltato") in azioni(r)
    assert op.chiamate == [("1.2", "A"), ("1.3", "A"), ("2", "A"), ("2v", "A"), ("1.4", "A"), ("1.4v", "A")]


def test_fino_a_si_ferma_allo_stadio_indicato(tmp_path):
    op = Finti(tmp_path)
    corri(op, fino_a="2")
    assert op.chiamate == [("1.2", "A"), ("1.3", "A"), ("1.2", "X"), ("2", "A")]
    op.chiamate.clear()
    corri(op, fino_a="1.2")
    assert op.chiamate == []                           # già fatto e invariato
    with pytest.raises(ConfigError, match="sconosciuto"):
        corri(op, fino_a="9")


def test_una_verifica_bocciata_ferma_la_catena(tmp_path):
    op = Finti(tmp_path)
    op.bocciata = "2v"
    with pytest.raises(G.StadioFallito, match="2v"):
        corri(op)
    assert op.chiamate[-1] == ("2v", "A") and ("1.4", "A") not in op.chiamate


def test_un_file_d_uscita_toccato_e_errore_duro(tmp_path):
    op = Finti(tmp_path)
    corri(op)
    (next((tmp_path / "A" / "1_dati").rglob("minuto.parquet"))).write_text("alterato")
    with pytest.raises(G.ManifestoIncoerente, match="sha256 diverso"):
        corri(op)


def test_un_manifest_di_stadio_illeggibile_o_di_altro_schema_e_errore_duro(tmp_path):
    op = Finti(tmp_path)
    corri(op)
    p = next((tmp_path / "A" / "2_input").rglob("stadio_2.json"))
    p.write_text("{non json")
    with pytest.raises(G.ManifestoIncoerente, match="illeggibile"):
        corri(op)
    p.write_text(json.dumps({"schema": "altro", "stadio": "2"}))
    with pytest.raises(G.ManifestoIncoerente, match="schema"):
        corri(op)


def test_uscita_registrata_ma_assente_e_errore_duro(tmp_path):
    op = Finti(tmp_path)
    corri(op)
    next((tmp_path / "A" / "2_input").rglob("catalogo.json")).rename(tmp_path / "spostato.json")
    with pytest.raises(G.ManifestoIncoerente, match="assente"):
        corri(op)


def test_verifica_cancellata_dopo_il_salto_e_errore_duro(tmp_path):
    op = Finti(tmp_path)
    corri(op)
    next((tmp_path / "A" / "3_prep").rglob("verifica.json")).write_text(json.dumps({"passa": False}))
    with pytest.raises(G.ManifestoIncoerente, match="non passata"):
        corri(op)


def test_uscite_ufficiali_stesso_codice_commit_nuovo_riusa_la_cartella_vecchia(tmp_path):
    op = Finti(tmp_path, commit="1111111aaaa")
    corri(op, prova=False)
    assert ("1.2", "X") in op.chiamate and ("1.3", "X") in op.chiamate     # senza --prova si verificano anche gli incrociati
    op.chiamate.clear()
    op._commit = "2222222bbbb"                         # un commit nuovo che non tocca il codice degli stadi
    r = corri(op, prova=False)
    assert op.chiamate == [] and {r_["etichetta"] for r_ in r} == {"1111111"}
    # il manifest registra il commit di goal_train che ha fatto l'uscita
    m = json.loads(next((tmp_path / "A" / "3_prep").rglob("stadio_1.4.json")).read_text())
    assert m["commit_goal_train"] == "1111111aaaa" and m["schema"] == "stadio_v1"
    assert set(m) >= {"ingressi", "parametri", "codice", "impronta", "uscite"}


def test_il_manifest_di_stadio_non_cambia_il_nome_delle_cartelle_di_uscita(tmp_path):
    op = Finti(tmp_path)
    corri(op)
    assert {p.name for p in tmp_path.glob("A/*")} == {"1_dati", "2_input", "3_prep"}


# ------------------------------------------------------------------------------------------ impronta del codice
def _pacchetto(base: Path, file: dict[str, str]) -> None:
    for rel, testo in file.items():
        p = base / "pipeline" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(testo)


def test_chiusura_del_codice_segue_gli_import_anche_dentro_le_funzioni(tmp_path):
    _pacchetto(tmp_path, {"__init__.py": "", "s/__init__.py": "", "s/uno.py": "def f():\n    from pipeline.s import due\n",
                          "s/due.py": "import pipeline.s.tre as T\n", "s/tre.py": "x = 1\n", "s/fuori.py": "y = 2\n",
                          "goal_train.py": "from pipeline.s import uno\n"})
    a = G.chiusura_codice("pipeline.s.uno", tmp_path)
    assert set(a) == {"pipeline/__init__.py", "pipeline/s/__init__.py", "pipeline/s/uno.py", "pipeline/s/due.py",
                      "pipeline/s/tre.py"}
    (tmp_path / "pipeline/s/fuori.py").write_text("y = 3\n")           # un file non raggiunto non cambia l'impronta
    assert G.chiusura_codice("pipeline.s.uno", tmp_path) == a
    (tmp_path / "pipeline/s/tre.py").write_text("x = 2\n")             # uno raggiunto sì
    assert G.chiusura_codice("pipeline.s.uno", tmp_path) != a


def test_chiusura_del_codice_modulo_mancante_e_import_relativo_sono_errori_duri(tmp_path):
    _pacchetto(tmp_path, {"__init__.py": "", "a.py": "import pipeline.manca\n", "b.py": "from . import a\n"})
    with pytest.raises(ConfigError, match="non trovato"):
        G.chiusura_codice("pipeline.a", tmp_path)
    with pytest.raises(ConfigError, match="relativo"):
        G.chiusura_codice("pipeline.b", tmp_path)


def test_chiusura_del_codice_vero_dello_stadio_1_4_include_lo_stadio_2_ed_esclude_goal_train():
    c = G.chiusura_codice(G.STADI["1.4"]["modulo"])
    assert "pipeline/s02_ingressi/step2_input.py" in c and "pipeline/s01_dati/s1_2_continui.py" in c
    assert "pipeline/goal_train.py" not in c and "pipeline/__main__.py" not in c
    c12 = G.chiusura_codice(G.STADI["1.2"]["modulo"])
    assert "pipeline/s01_dati/s1_4_prezzi_costi.py" not in c12        # 1.2 non dipende da 1.4


def test_ogni_stadio_ha_un_modulo_che_esiste():
    for stadio in G.ORDINE:
        assert G.chiusura_codice(G.STADI[stadio]["modulo"])


# ------------------------------------------------------------------------------------------ riga di comando
def test_il_comando_goal_train_passa_gli_argomenti(monkeypatch, capsys):
    visto = {}

    def finto(assets, d0, d1, prova, fino_a, mese, livello, repliche):
        visto.update(assets=assets, d0=d0, d1=d1, prova=prova, fino_a=fino_a, mese=mese, livello=livello, repliche=repliche)
        return [{"stadio": "1.2", "azione": "saltato"}]

    monkeypatch.setattr(M, "goal_train", finto)
    rc = M.main(["goal-train", "--asset", "GC", "ES", "--da", "2024-01-01", "--a", "2024-03-29", "--fino-a", "2",
                 "--prova"])
    assert rc == 0
    assert visto == {"assets": ["GC", "ES"], "d0": dt.date(2024, 1, 1), "d1": dt.date(2024, 3, 29), "prova": True,
                     "fino_a": "2", "mese": "2024-11", "livello": None, "repliche": False}      # livello assente = il predefinito di ogni stadio
    assert json.loads(capsys.readouterr().out)[0]["azione"] == "saltato"


def test_i_comandi_di_prima_sono_ancora_raggiungibili():
    for comando in ("dati", "verifica-dati", "input", "verifica-input", "confronta-def", "misura-volume", "prep",
                    "verifica-prep", "sigilla", "proponi-eccezioni", "accetta-eccezioni", "accetta-eccezioni-conferma",
                    "sigilla-a-mano", "campione-sigilli", "goal-train"):
        with pytest.raises(SystemExit) as e:
            M.main([comando, "--help"])
        assert e.value.code == 0


# ------------------------------------------------------------------------------------------ stadio 3 (preparato, non attivo)
class Finti3(Finti):
    """Operatori finti con lo stadio 3: uscite dipendenti da mercato e livello, impronte della ricerca, decisione fra i mercati."""

    MERCATI = {"A": "MA", "X": "MX"}

    def __init__(self, base: Path, commit: str = "aaaaaaa1111") -> None:
        super().__init__(base, commit)
        self.cod["3"] = {"stadio.py": "v0"}
        self.cod["3v"] = {"verifica.py": "v0"}
        self.ricerca = {"cluster": "k0", "sigma_null": "s0"}
        self.decisioni: list[tuple] = []
        self.ricevute: list[dict] = []
        self.guardie: list[tuple[str, str]] = []
        self.non_definitivo: str | None = None

    def guardia(self, stadio, mercato, cartella):
        """Guardia sugli ingressi definitivi (finta): registra la chiamata; boccia lo stadio indicato in ``non_definitivo``."""
        self.guardie.append((stadio, mercato))
        if self.non_definitivo == stadio:
            raise IngressoNonDefinitivo(f"{cartella}: ingresso non definitivo (finto)")
        return {"stadio": stadio}

    def uscite(self, stadio, mercato, livello):
        return [f"etichette_{self.MERCATI[mercato]}.json", f"misura_{livello}.json"] if stadio == "3" else list(G.STADI[stadio]["uscite"])

    def mercato3(self, asset):
        return self.MERCATI[asset]

    def impronte3(self, livello):
        return {**self.ricerca, "livello": livello}

    def esegui3(self, mercato, d0, d1, prova, etichette, livello):
        self.chiamate.append(("3", mercato))
        self.ricevute.append(dict(etichette))
        c = self.cartella("3", mercato, d0, d1, "prova" if prova else self._commit[:7])
        c.mkdir(parents=True, exist_ok=True)
        for nome in self.uscite("3", mercato, livello):
            (c / nome).write_text(json.dumps(["3", mercato, livello, self.cod["3"], self.ricerca, sorted(etichette.items())]))
        return c

    def verifica3(self, stadio, mercato, d0, d1, cartella, etichette, livello, prova):
        self.chiamate.append(("3v", mercato))
        passa = self.bocciata != "3v"
        (cartella / "verifica.json").write_text(json.dumps({"passa": passa, "livello": livello}))
        return {"passa": passa}

    def decisione3(self, cartelle, livello, prova):
        self.decisioni.append((sorted(cartelle), livello, prova))
        return {"Q": {"decisione": "MANTIENI"}}


def corri3(op, assets=("A",), **kw):
    kw.setdefault("stadio3", True)
    kw.setdefault("stadio4", False)            # catena fino a 3v: i finti di questo file non hanno lo stadio 4
    kw.setdefault("stadio5", False)
    return G.goal_train(list(assets), D0, D1, kw.pop("prova", True), op=op, **kw)


def test_lo_stadio_3_e_attivo_nella_catena_predefinita_e_si_spegne_con_stadio3_falso(tmp_path):
    assert G.STADIO_3_ATTIVO is True                                   # acceso il 02/11/2026, dopo la tabella dello spostamento
    op = Finti3(tmp_path)
    corri(op)                                                          # stadio3=False: la catena si ferma a 1.4v
    assert ("3", "A") not in op.chiamate and op.decisioni == []
    with pytest.raises(ConfigError, match="non ancora attivo"):
        corri(op, fino_a="3")
    with pytest.raises(ConfigError, match="non ancora attivo"):
        corri(op, fino_a="3v")
    op3 = Finti3(tmp_path / "p")
    r = G.goal_train(["A"], D0, D1, True, op=op3, stadio4=False, stadio5=False)  # senza argomento: STADIO_3_ATTIVO (lo stadio 4 ha i suoi test)
    assert ("3", "A") in op3.chiamate and ("3v", "A") in op3.chiamate and r[-1]["azione"] == "decisione"


def test_stadio_3_in_ordine_dopo_la_verifica_di_prep_e_input_con_le_loro_etichette(tmp_path):
    op = Finti3(tmp_path, commit="ccccccc3333")
    corri3(op, prova=False, livello="esteso")
    assert op.chiamate[-3:] == [("1.4v", "A"), ("3", "A"), ("3v", "A")]
    assert op.ricevute[0] == {"dati": "ccccccc", "input": "ccccccc", "prep": "ccccccc"}
    # l'uscita ha i file di mercato e livello, registrati nel manifest di stadio con il loro sha256
    m = json.loads(next((tmp_path / "A" / "s03_etichette").rglob("stadio_3.json")).read_text())
    assert sorted(m["uscite"]) == ["etichette_MA.json", "misura_esteso.json"] and m["schema"] == "stadio_v1"
    assert m["parametri"]["livello"] == "esteso" and m["ingressi"]["ricerca"] == {"cluster": "k0", "sigma_null": "s0", "livello": "esteso"}
    assert (tmp_path / "A" / "s03_etichette").is_dir() and {p.name for p in tmp_path.glob("A/*")} == {"1_dati", "2_input", "3_prep", "s03_etichette"}


def test_stadio_3_calcolato_al_primo_lancio_saltato_al_secondo(tmp_path):
    op = Finti3(tmp_path)
    corri3(op)
    prima = list(op.chiamate)
    r = corri3(op)
    assert op.chiamate == prima                          # nessuno step richiamato
    assert {a for _, _, a in azioni(r) if a != "decisione"} == {"saltato"} and len(r) == 9 + 1     # 7 + 3 + 3v + decisione
    assert [(s, a) for s, _, a in azioni(r)][-3:] == [("3", "saltato"), ("3v", "saltato"), ("3", "decisione")]


def test_cambia_una_fonte_della_ricerca_o_il_codice_dello_stadio_si_rifa_solo_il_3(tmp_path):
    op = Finti3(tmp_path)
    corri3(op)
    op.chiamate.clear()
    op.ricerca = {"cluster": "k0", "sigma_null": "s1"}               # arriva il file congelato di σ
    r = corri3(op)
    assert op.chiamate == [("3", "A"), ("3v", "A")]
    assert [a for s, _, a in azioni(r) if s in ("1.2", "1.3", "2", "2v", "1.4", "1.4v")] == ["saltato"] * 7
    op.chiamate.clear()
    op.cod["3"] = {"stadio.py": "v1"}
    corri3(op)
    assert op.chiamate == [("3", "A"), ("3v", "A")]


def test_il_livello_e_un_parametro_rapido_solo_con_prova_e_ricalcola(tmp_path):
    op = Finti3(tmp_path)
    with pytest.raises(ConfigError, match="livello più alto"):
        corri3(op, prova=False, livello="rapido")
    with pytest.raises(ConfigError, match="livello più alto"):
        corri3(op, prova=False, livello="completo")
    with pytest.raises(ConfigError, match="sconosciuto"):
        corri3(op, livello="enorme")
    corri3(op, livello="esteso")
    op.chiamate.clear()
    r = corri3(op, livello="rapido")
    assert op.chiamate == [("3", "A"), ("3v", "A")]                  # altro livello: altra impronta
    assert [d[1] for d in op.decisioni] == ["esteso"]                # il rapido non applica nessuna regola: nessuna decisione in più
    assert [x for x in r if x["azione"] == "decisione"] == []


def test_la_decisione_fra_i_mercati_si_prende_dopo_l_ultimo_asset(tmp_path):
    op = Finti3(tmp_path)
    r = corri3(op, assets=("A", "X"), prova=True)
    chiamate3 = [c for c in op.chiamate if c[0] in ("3", "3v")]
    assert chiamate3 == [("3", "A"), ("3v", "A"), ("3", "X"), ("3v", "X")]
    assert len(op.decisioni) == 1 and op.decisioni[0] == (["MA", "MX"], "esteso", True)       # una sola, dopo l'ultimo asset
    assert r[-1]["azione"] == "decisione" and set(r[-1]["cartelle"]) == {"MA", "MX"}


def test_una_verifica_3v_bocciata_ferma_la_catena_e_la_decisione(tmp_path):
    op = Finti3(tmp_path)
    op.bocciata = "3v"
    with pytest.raises(G.StadioFallito, match="3v"):
        corri3(op)
    assert op.decisioni == []


def test_goal_train_non_importa_la_ricerca_ne_usa_importlib_e_lo_stadio_3_si_raggiunge_con_import_diretto():
    """Dal 02/11/2026 (spostamento delle funzioni congelate nel livello core) lo stadio 3 si importa in modo diretto, come gli altri:
    nessun ``importlib`` e nessun ``import_module`` nel sorgente, nessun import della ricerca."""
    import ast
    sorgente = Path(G.__file__).read_text(encoding="utf-8")
    albero = ast.parse(sorgente)
    importati = {n.module for n in ast.walk(albero) if isinstance(n, ast.ImportFrom) and n.module} | \
                {a.name for n in ast.walk(albero) if isinstance(n, ast.Import) for a in n.names}
    assert not [m for m in importati if m.startswith("research") or m.startswith("importlib")]
    assert "import_module" not in sorgente and "importlib" not in sorgente
    assert "pipeline.s03_etichette" in importati
    assert G.STADI["3"]["modulo"] == "pipeline.s03_etichette.stadio" and G.STADI["3v"]["modulo"] == "pipeline.s03_etichette.verifica"
    assert G._modulo3("3").__name__ == "pipeline.s03_etichette.stadio" and G._modulo3("3v").__name__ == "pipeline.s03_etichette.verifica"


def test_operatori_veri_dello_stadio_3_uscite_codice_e_impronte():
    op = G.OperatoriPipeline()
    uscite = op.uscite("3", "GC", "esteso")
    assert len(uscite) == 85 + 5 and uscite[-1] == "shap.json" and len(op.uscite("3", "ES", "esteso")) == 60 + 5
    assert len(op.uscite("3", "NQ", "rapido")) == 12 + 4 and op.uscite("1.4", "GC", "esteso") == G.STADI["1.4"]["uscite"]
    assert op.mercato3("GC") == "MGC" and op.mercato3("MGC") == "MGC"
    codice = op.codice("3")
    assert "pipeline/s03_etichette/congelato/b_etichette.py" in codice and "pipeline/s03_etichette/stadio.py" in codice
    assert not [k for k in codice if k.startswith("research/")]                  # la chiusura sta tutta in pipeline/
    assert "pipeline/s03_etichette/verifica.py" in op.codice("3v") and "pipeline/s03_etichette/verifica.py" not in codice
    imp = op.impronte3("rapido")
    assert imp["sigma_null"] is None and imp["livello"] == "rapido" and len(imp["cluster"]) == 64
