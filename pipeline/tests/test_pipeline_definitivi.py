"""Test con risposta nota della guardia sugli ingressi definitivi (``pipeline/comune/definitivi.py``): ingressi finti non definitivi in tmp_path
(prova, livello sbagliato, verifica non passata o di un altro lancio, codice o config cambiati, file toccato, commit estraneo, ``manifest.json`` assente)
sono errori duri; un ingresso ufficiale, al livello previsto, con la verifica passata, passa. 08/11/2026: ``manifest.json`` mancante e' errore duro e ``scipy`` e'
confrontato (correzioni rinviate dal revisore dello Stadio 4, punto 11)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from pipeline.comune.definitivi import Atteso, IngressoNonDefinitivo, controlla_definitivo

CODICE = {"pipeline/s03_etichette/stadio.py": "aa"}
CONFIG = {"comune": "c0", "sigilli": "s0"}


def scrivi_ingresso(base: Path, nome: str = "abc1234", stadio: str = "3", verifica: str | None = "3v", **modif) -> Path:
    """Una cartella come la lascia goal_train ufficiale: un file d'uscita, ``stadio_S.json``, ``stadio_Sv.json`` e ``verifica.json``."""
    c = base / nome
    c.mkdir(parents=True)
    (c / "uscita.bin").write_bytes(b"dati")
    (c / "manifest.json").write_text(json.dumps({"ambiente": {}}))                  # il manifest dello stadio esiste sempre (errore duro se manca)
    sha = hashlib.sha256(b"dati").hexdigest()
    m = {"schema": "stadio_v1", "stadio": stadio, "asset": "A", "prova": False, "commit_goal_train": "abc1234def", "ingressi": {"config": dict(CONFIG)},
         "parametri": {"livello": "esteso"}, "codice": dict(CODICE), "impronta": "imp1", "uscite": {"uscita.bin": sha}}
    for k, v in modif.items():
        if k == "ingressi_config":
            m["ingressi"]["config"] = v
        elif k == "livello":
            m["parametri"]["livello"] = v
        else:
            m[k] = v
    (c / f"stadio_{stadio}.json").write_text(json.dumps(m))
    if verifica is not None:
        (c / f"stadio_{verifica}.json").write_text(json.dumps({"schema": "stadio_v1", "stadio": verifica, "prova": False,
                                                                "ingressi": {f"impronta_{stadio}": "imp1"}, "impronta": "imp2", "uscite": {}}))
        (c / "verifica.json").write_text(json.dumps({"passa": True}))
    return c


def atteso(**kw) -> Atteso:
    base = dict(stadio="3", verifica="3v", livelli=("esteso",), codice=dict(CODICE), config=dict(CONFIG), commit_ammesso=lambda c: c == "abc1234def")
    base.update(kw)
    return Atteso(**base)


def test_un_ingresso_ufficiale_al_livello_previsto_con_verifica_passata_passa(tmp_path):
    r = controlla_definitivo(scrivi_ingresso(tmp_path), atteso())
    assert r["stadio"] == "3" and r["livello"] == "esteso" and r["impronta"] == "imp1" and r["commit_goal_train"] == "abc1234def"


def test_una_cartella_di_prova_non_e_definitiva(tmp_path):
    with pytest.raises(IngressoNonDefinitivo, match="prova"):
        controlla_definitivo(scrivi_ingresso(tmp_path, nome="prova"), atteso())


def test_un_manifest_eseguito_con_prova_non_e_definitivo_anche_in_una_cartella_col_nome_di_un_commit(tmp_path):
    with pytest.raises(IngressoNonDefinitivo, match="--prova"):
        controlla_definitivo(scrivi_ingresso(tmp_path, prova=True), atteso())


def test_manifest_assente_di_altro_schema_o_di_altro_stadio_e_errore_duro(tmp_path):
    vuota = tmp_path / "x"
    vuota.mkdir()
    with pytest.raises(IngressoNonDefinitivo, match="non viene da goal_train"):
        controlla_definitivo(vuota, atteso())
    c = scrivi_ingresso(tmp_path / "a", schema="altro")
    with pytest.raises(IngressoNonDefinitivo, match="schema"):
        controlla_definitivo(c, atteso())
    c = scrivi_ingresso(tmp_path / "b", stadio="3")
    (c / "stadio_3.json").write_text((c / "stadio_3.json").read_text().replace('"stadio": "3"', '"stadio": "2"'))
    with pytest.raises(IngressoNonDefinitivo, match="schema"):
        controlla_definitivo(c, atteso())


def test_livello_diverso_da_quello_previsto_e_errore(tmp_path):
    with pytest.raises(IngressoNonDefinitivo, match="livello «completo»"):
        controlla_definitivo(scrivi_ingresso(tmp_path, livello="completo"), atteso())
    controlla_definitivo(scrivi_ingresso(tmp_path / "ok", livello="completo"), atteso(livelli=("completo", "esteso")))      # stadio 4: due livelli ufficiali
    controlla_definitivo(scrivi_ingresso(tmp_path / "senza", stadio="2", verifica="2v", livello=None), atteso(stadio="2", verifica="2v", livelli=None))


def test_verifica_non_passata_assente_o_di_un_altro_lancio_e_errore(tmp_path):
    c = scrivi_ingresso(tmp_path / "a")
    (c / "verifica.json").write_text(json.dumps({"passa": False}))
    with pytest.raises(IngressoNonDefinitivo, match="non passata"):
        controlla_definitivo(c, atteso())
    c = scrivi_ingresso(tmp_path / "b")
    (c / "verifica.json").unlink()
    with pytest.raises(IngressoNonDefinitivo, match="non passata"):
        controlla_definitivo(c, atteso())
    c = scrivi_ingresso(tmp_path / "c")
    (c / "stadio_3v.json").unlink()
    with pytest.raises(IngressoNonDefinitivo, match="3v"):
        controlla_definitivo(c, atteso())
    c = scrivi_ingresso(tmp_path / "d")
    v = json.loads((c / "stadio_3v.json").read_text())
    v["ingressi"]["impronta_3"] = "altra"                          # la verifica è di un altro lancio dello stadio
    (c / "stadio_3v.json").write_text(json.dumps(v))
    with pytest.raises(IngressoNonDefinitivo, match="impronta"):
        controlla_definitivo(c, atteso())
    c = scrivi_ingresso(tmp_path / "e")
    v = json.loads((c / "stadio_3v.json").read_text())
    v["prova"] = True
    (c / "stadio_3v.json").write_text(json.dumps(v))
    with pytest.raises(IngressoNonDefinitivo, match="--prova"):
        controlla_definitivo(c, atteso())


def test_codice_o_config_cambiati_dopo_il_lancio_sono_errori(tmp_path):
    c = scrivi_ingresso(tmp_path)
    with pytest.raises(IngressoNonDefinitivo, match="codice"):
        controlla_definitivo(c, atteso(codice={"pipeline/s03_etichette/stadio.py": "bb"}))
    with pytest.raises(IngressoNonDefinitivo, match="codice"):
        controlla_definitivo(c, atteso(codice={**CODICE, "pipeline/nuovo.py": "cc"}))
    with pytest.raises(IngressoNonDefinitivo, match="config"):
        controlla_definitivo(c, atteso(config={"comune": "c0", "sigilli": "s1"}))


def test_un_file_d_uscita_toccato_o_mancante_e_errore(tmp_path):
    c = scrivi_ingresso(tmp_path / "a")
    (c / "uscita.bin").write_bytes(b"alterato")
    with pytest.raises(IngressoNonDefinitivo, match="sha256 diverso"):
        controlla_definitivo(c, atteso())
    c = scrivi_ingresso(tmp_path / "b")
    (c / "uscita.bin").unlink()
    with pytest.raises(IngressoNonDefinitivo, match="assente"):
        controlla_definitivo(c, atteso())


def test_un_commit_che_non_e_antenato_dell_attuale_e_errore(tmp_path):
    with pytest.raises(IngressoNonDefinitivo, match="antenato"):
        controlla_definitivo(scrivi_ingresso(tmp_path), atteso(commit_ammesso=lambda c: False))


def test_senza_verifica_dichiarata_non_la_cerca(tmp_path):
    controlla_definitivo(scrivi_ingresso(tmp_path, verifica=None), atteso(verifica=None))


def test_commit_ammesso_vero_usa_git(commit_git):
    """``OperatoriPipeline.commit_ammesso``: HEAD è antenato di se stesso; un commit inesistente no."""
    from pipeline.goal_train import OperatoriPipeline
    import subprocess
    from pipeline.comune.config import RADICE_REPO
    head = subprocess.run(["git", "-C", str(RADICE_REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    op = OperatoriPipeline()
    assert op.commit_ammesso(head) is True and op.commit_ammesso("0" * 40) is False


def test_le_versioni_delle_librerie_del_manifest_devono_essere_quelle_correnti(tmp_path, monkeypatch):
    """ERRATA 52 (lezione d): numpy, pandas, pyarrow, scikit-learn, shap registrati nel ``manifest.json`` dello stadio sono confrontati con quelli
    correnti; una diversa e' ``IngressoNonDefinitivo``; una non registrata non si confronta; l'impronta non c'entra."""
    from importlib import metadata
    c = scrivi_ingresso(tmp_path)
    attuali = {n: metadata.version(n) for n in ("numpy", "pandas", "pyarrow", "scikit-learn", "shap", "scipy")}
    (c / "manifest.json").write_text(json.dumps({"ambiente": {"pacchetti": {"numpy": attuali["numpy"], "pandas": attuali["pandas"],
                                                                            "pyarrow": attuali["pyarrow"], "databento": "0.0.0"},
                                                              "modelli": {"scikit-learn": attuali["scikit-learn"], "shap": attuali["shap"],
                                                                          "scipy": attuali["scipy"]}}}))
    assert controlla_definitivo(c, atteso())["impronta"] == "imp1"                 # le altre librerie (databento) non si confrontano
    for nome, sezione in (("numpy", "pacchetti"), ("pandas", "pacchetti"), ("pyarrow", "pacchetti"), ("scikit-learn", "modelli"), ("shap", "modelli"),
                          ("scipy", "modelli")):
        man = json.loads((c / "manifest.json").read_text())
        man["ambiente"][sezione][nome] = "0.0.1"
        (c / "manifest.json").write_text(json.dumps(man))
        with pytest.raises(IngressoNonDefinitivo, match=f"librerie.*{nome} 0.0.1 nel manifest, {attuali[nome]} ora"):
            controlla_definitivo(c, atteso())
        man["ambiente"][sezione][nome] = attuali[nome]
        (c / "manifest.json").write_text(json.dumps(man))
    assert controlla_definitivo(c, atteso())["stadio"] == "3"
    monkeypatch.setattr(metadata, "version", lambda n: "9.9.9" if n == "numpy" else attuali.get(n, "0"))
    with pytest.raises(IngressoNonDefinitivo, match="numpy"):
        controlla_definitivo(c, atteso())


def test_un_manifest_senza_versioni_registrate_non_confronta_nulla(tmp_path):
    c = scrivi_ingresso(tmp_path)
    assert controlla_definitivo(c, atteso())["stadio"] == "3"                      # manifest.json senza versioni: niente da confrontare
    (c / "manifest.json").write_text(json.dumps({"ambiente": {"pacchetti": {"numpy": None}}}))
    assert controlla_definitivo(c, atteso())["stadio"] == "3"


def test_manifest_json_assente_o_illeggibile_e_errore_duro_non_un_ripiego_silenzioso(tmp_path):
    """Correzione dell'08/11/2026 (revisore dello Stadio 4, punto 11): prima il confronto delle versioni tornava in silenzio senza ``manifest.json``."""
    c = scrivi_ingresso(tmp_path / "a")
    (c / "manifest.json").unlink()
    with pytest.raises(IngressoNonDefinitivo, match="manifest.json.*assente o illeggibile"):
        controlla_definitivo(c, atteso())
    c = scrivi_ingresso(tmp_path / "b")
    (c / "manifest.json").write_text("{non json")
    with pytest.raises(IngressoNonDefinitivo, match="manifest.json.*assente o illeggibile"):
        controlla_definitivo(c, atteso())
    c = scrivi_ingresso(tmp_path / "c")
    (c / "manifest.json").unlink()
    from pipeline.comune.definitivi import controlla_librerie
    with pytest.raises(IngressoNonDefinitivo, match="versioni delle librerie"):
        controlla_librerie(c, "3")
