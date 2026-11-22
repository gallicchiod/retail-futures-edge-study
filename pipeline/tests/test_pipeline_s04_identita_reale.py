"""Test d'identità al bit dello Stadio 4 su dati veri, senza corse lunghe: leggono le uscite ufficiali di goal_train (GC, commit 6948a23) e le uscite
della corsa di ricerca B3 (commit f8d85f4e, ``storage/pipeline_pulita/s04_quando/B3_f8d85f4``).

* le 59 colonne della base ricca di un mese reale (dicembre 2017), calcolate sul prefisso dei dati fino a fine mese, uguali al bit a quelle della ricerca;
* le 59 colonne, le righe e le etichette dell'intero mercato (13 s) uguali al bit;
* C1 della piega 2019: modello finale, previsioni fuori piega, calibratore, blocchi, soglie e scelta della cella uguali al bit alle uscite della ricerca
  (la cella provata dalla ricerca; la ricerca fra le 16 celle è provata sull'intero mercato dall'esecuzione di 4v)."""
from __future__ import annotations

import datetime as dt
import json

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from pathlib import Path

from pipeline.comune.config import ConfigError, variabile
from pipeline.comune.taglio import taglio_ns
from pipeline.s04_quando import dati as DA
from pipeline.s04_quando import parametri as PA
from pipeline.s04_quando.congelato import candidati as CA
from pipeline.s04_quando.congelato import colonne_base as BB
from pipeline.s04_quando.congelato import costanti as BC
from pipeline.s04_quando.congelato import piega as PG

ET = {"dati": "6948a23", "input": "6948a23", "prep": "6948a23", "s03": "6948a23"}
try:                     # public release: without the environment variables the real outputs cannot be located
    USCITE = Path(variabile("RFES_OUTPUT_ROOT"))
    RICERCA = USCITE / "s04_quando/B3_f8d85f4"
    perc_reale = DA.percorsi_uscite("GC", dt.date(2017, 1, 1), dt.date(2025, 9, 26), ET, PA.parametri())
    manca = not (all(p.is_file() for p in perc_reale.tutti().values()) and (RICERCA / "base/MGC.parquet").is_file())
except ConfigError:
    manca = True
pytestmark = pytest.mark.skipif(manca, reason="needs the real goal_train outputs and the B3 research run (vendor data, "
                                "not distributed): set RFES_OUTPUT_ROOT and the other RFES_* variables")


def test_le_59_colonne_di_un_mese_reale_sono_uguali_alla_ricerca_al_bit():
    p4 = PA.parametri()
    fine = taglio_ns("2018-01-01T00:00:00+00:00")                           # prefisso dei dati: fino a fine dicembre 2017
    inp = DA.carica_ingressi_minuto("MGC", perc_reale, fine)
    assert inp.ts.max() < fine
    riga, yq, ym = DA.etichette_stadio3(perc_reale, fine)
    riga = riga[riga < inp.ts.size]
    t = p4.target()
    nuove = BB.calcola32(inp, "MGC", t.h, t.k)
    b26 = DA.base_r3(p4, "MGC", perc_reale, inp.ts, riga, fine)
    X = BB.compone_base(b26, inp.atr60, nuove, riga, BB.nomi_base_ricca("MGC", t.h))
    ref = pq.read_table(RICERCA / "base/MGC.parquet")
    r_ref = ref.column("riga").to_numpy()
    assert np.array_equal(r_ref[: riga.size], riga)                         # stesse righe di decisione
    dicembre = (inp.ts[riga] >= taglio_ns("2017-12-01T00:00:00+00:00"))
    assert dicembre.sum() > 1000
    diverse = []
    for j, nome in enumerate(BB.nomi_base_ricca("MGC", t.h)):
        x = ref.column(nome).to_numpy(zero_copy_only=False)[: riga.size]
        if not np.array_equal(x[dicembre], X[dicembre, j], equal_nan=True) or not np.array_equal(x, X[:, j], equal_nan=True):
            diverse.append(nome)
    assert diverse == []
    # colonne non banali: almeno la meta' delle 59 e' finita nel mese (le altre sono scaldamento o costanti di sessione)
    assert np.isfinite(X[dicembre]).all(axis=0).sum() >= 50


def test_il_mondo_dell_intero_mercato_e_uguale_alla_ricerca_al_bit():
    p4 = PA.parametri()
    m = DA.costruisci_mondo("GC", perc_reale, p4).mondo
    ref = pq.read_table(RICERCA / "base/MGC.parquet")
    assert m.X.shape == (162903, 59) and m.nome == "MGC" and m.id == 3 and m.colonne == [c for c in ref.column_names if c not in ("riga", "ts")]
    assert np.array_equal(m.riga, ref.column("riga").to_numpy()) and np.array_equal(m.ts, ref.column("ts").to_numpy())
    for j, nome in enumerate(m.colonne):
        assert np.array_equal(ref.column(nome).to_numpy(zero_copy_only=False), m.X[:, j], equal_nan=True), nome
    e = pq.read_table(RICERCA / "base/MGC_etichette.parquet")
    assert np.array_equal(e.column("y_q").to_numpy(), m.yq, equal_nan=True) and np.array_equal(e.column("y_m").to_numpy(), m.ym, equal_nan=True)
    assert m.ts.max() < taglio_ns(p4.esame_dal)


def test_c1_piega_2019_uguale_alla_ricerca_al_bit_dalle_uscite_di_ricerca():
    f, anno = 1, 2019
    ref = pq.read_table(RICERCA / "base/MGC.parquet")
    et = pq.read_table(RICERCA / "base/MGC_etichette.parquet")
    uscita = pq.read_table(RICERCA / f"uscite/MGC/F{anno}/C1.parquet")
    r0 = json.loads((RICERCA / f"gara/MGC/F{anno}/r0.json").read_text())
    risu = json.loads((RICERCA / f"gara/MGC/F{anno}/risultato.json").read_text())
    soglie = json.loads((RICERCA / f"uscite/MGC/F{anno}/soglie.json").read_text())["C1"]
    fine = taglio_ns("2024-01-01T00:00:00+00:00")
    minuti = pq.read_table(perc_reale.minuto, columns=["ts", "sessione"], filters=[("ts", "<", pa.scalar(fine, pq.read_schema(perc_reale.minuto).field("ts").type))])
    riga = ref.column("riga").to_numpy()
    sess = minuti.column("sessione").cast(pa.int32()).to_numpy().astype(np.int64)[riga].astype("datetime64[D]")
    colonne = [c for c in ref.column_names if c not in ("riga", "ts")]
    X = np.stack([ref.column(c).to_numpy(zero_copy_only=False) for c in colonne], axis=1).astype(np.float32)
    m = CA.Mondo(nome="MGC", id=3, ts=ref.column("ts").to_numpy(), riga=riga, sessione=sess, X=X, colonne=colonne,
                 yq=et.column("y_q").to_numpy(), ym=et.column("y_m").to_numpy())
    y = m.yq
    rp = CA.righe_piega(m, f, y)
    assert CA.misurabilita(y, rp)["misurabile"] and PG.controlla_ammesse(rp).size
    # la cella: la regola di parita' applicata alle 16 AUC di validazione della ricerca sceglie la cella della ricerca
    celle = CA.griglia_livello("completo")
    auc_val = risu["selezione"]["C1"]["auc_val"]
    i = CA.scegli_indice(auc_val, celle)
    assert i == risu["selezione"]["C1"]["indice"] == int(uscita.column("cella")[0].as_py()) and celle[i] == r0["celle_scelte"]["C1"]
    # blocchi interni = blocco_interno delle uscite di ricerca
    blocco = np.zeros(m.n, np.int8)
    for b, idx in enumerate(rp.blocchi):
        blocco[idx] = b + 1
    pos = np.searchsorted(riga, uscita.column("riga").to_numpy())
    assert np.array_equal(blocco[pos], uscita.column("blocco_interno").to_numpy())
    # modello finale e previsioni fuori piega: i punteggi della ricerca, al bit
    sc = CA.Scelta(par=celle[i], indice=i, celle=celle, valori=auc_val, rango=1, modello=None)
    cand = PG.candidato_clf(m, y, rp, "C1", {"C1": sc})
    assert np.array_equal(cand["score"][pos], uscita.column("score").to_numpy(), equal_nan=True)
    assert np.array_equal(cand["p_cal"][pos], uscita.column("p_cal").to_numpy(), equal_nan=True)
    assert cand["calibrazione"]["tipo"] == "isotonica" and set(uscita.column("calibratore").to_pylist()) == {"isotonica"}
    assert PG.auc_prova(y, rp, cand["score"]) == r0["auc_test"]["C1"]
    p = cand["p_cal"][rp.val]
    assert {"q80": float(np.quantile(p, 0.8)), "q90": float(np.quantile(p, 0.9))} == soglie


def test_la_guardia_legge_i_manifest_veri_di_goal_train_e_boccia_il_codice_di_oggi():
    """Sulle uscite ufficiali vere (commit 6948a23): la guardia, nei soli controlli di contenuto, le trova definitive (ufficiali, esteso, verifica
    passata, sha dei file); con il codice di oggi (config.py cambiato per sigillare la config dello Stadio 4) le boccia: vanno rigenerate."""
    from pipeline.comune.definitivi import Atteso, IngressoNonDefinitivo, controlla_definitivo
    from pipeline.goal_train import OperatoriPipeline, VERIFICA_DI
    radice = USCITE / "GC"
    cartelle = {"1.2": radice / "1_dati/2017-01-01_2025-09-26/6948a23", "2": radice / "2_input/2017-01-01_2025-09-26/6948a23",
                "1.4": radice / "3_prep/2017-01-01_2025-09-26/6948a23", "3": radice / "s03_etichette/2017-01-01_2025-09-26/6948a23"}
    for stadio, c in cartelle.items():
        r = controlla_definitivo(c, Atteso(stadio=stadio, verifica=VERIFICA_DI[stadio], livelli=("esteso",) if stadio == "3" else None))
        assert r["stadio"] == stadio and r["commit_goal_train"].startswith("6948a23")
    op = OperatoriPipeline()
    with pytest.raises(IngressoNonDefinitivo, match="codice|config"):
        op.guardia("3", "GC", cartelle["3"])
    with pytest.raises(IngressoNonDefinitivo, match="livello"):
        controlla_definitivo(cartelle["3"], Atteso(stadio="3", verifica="3v", livelli=("completo",)))
