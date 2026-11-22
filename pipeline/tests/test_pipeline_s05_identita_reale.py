"""Test d'identità al bit dello Stadio 5 su dati veri, senza corse lunghe: leggono le uscite ufficiali di goal_train (commit bc63fc2) e la cache del mondo dello sweep di ricerca
(``storage/pipeline_pulita/s05_quanto_verso/SWEEP_f920494/mondo/<mercato>``, commit f9204943, verdetto CONFIRMED).

* il mondo di GC (132 colonne, V, Q, M, righe) costruito da ``dati.costruisci_mondo5`` uguale al bit alla cache dello sweep, e l'identità con ``C1.parquet`` dello Stadio 4 passa;
* il mondo di ES (59 colonne, senza V) uguale al bit alle prime 59 colonne della cache dello sweep; un file di C1 toccato è un errore duro;
* la tabella di una piega (rapido: una cella) scritta dallo stadio sul mondo vero e una prova di ``lavora_piega`` sono nella prova manuale (``INTEGRAZIONE_DECISIONI_AUTONOME.md``)."""
from __future__ import annotations

import dataclasses
import datetime as dt
import json
import shutil

import numpy as np
import pyarrow.parquet as pq
import pytest

from pathlib import Path

from pipeline.comune.config import ConfigError, variabile
from pipeline.comune.taglio import taglio_ns
from pipeline.s05_quanto_verso import dati as DA
from pipeline.s05_quanto_verso import parametri as PA

D0, D1 = dt.date(2017, 1, 1), dt.date(2025, 9, 26)
# passi 1-3 (dati, input, prep) non rifatti dalla rigenerazione: restano a 53c721c; gli Stadi 3 e 4 definitivi sono a bc63fc2
ET = {"dati": "53c721c", "input": "53c721c", "prep": "53c721c", "s03": "bc63fc2", "s04": "bc63fc2"}
try:                     # public release: without the environment variables the real outputs cannot be located
    SWEEP = Path(variabile("RFES_OUTPUT_ROOT")) / "s05_quanto_verso/SWEEP_f920494"
    p5 = PA.parametri()
    perc_gc = DA.percorsi_uscite("GC", D0, D1, ET, p5)
    perc_es = DA.percorsi_uscite("ES", D0, D1, ET, p5)
    manca = not (all(p.is_file() for p in perc_gc.tutti(p5.anni).values()) and all(p.is_file() for p in perc_es.tutti(p5.anni).values())
                 and (SWEEP / "mondo/MGC/manifest.json").is_file() and (SWEEP / "mondo/MES/manifest.json").is_file())
except ConfigError:
    manca = True
pytestmark = pytest.mark.skipif(manca, reason="needs the real goal_train outputs (bc63fc2) and the sweep world cache (vendor "
                                "data, not distributed): set RFES_OUTPUT_ROOT and the other RFES_* variables")


def cache(mercato: str) -> dict:
    d = SWEEP / "mondo" / mercato
    man = json.loads((d / "manifest.json").read_text())
    return {"man": man, **{k: np.load(d / f"{k}.npy") for k in ("X", "ts", "riga", "yq", "ym", "yv")}}


def test_il_mondo_di_gc_e_uguale_alla_cache_dello_sweep_al_bit():
    c = DA.costruisci_mondo5("GC", perc_gc, p5)
    ref = cache("MGC")
    m = c.mondo.m
    assert m.nome == "MGC" and m.id == 3 and m.X.shape == (162903, 132) and m.colonne == ref["man"]["colonne"] and m.ts.max() < taglio_ns(p5.esame_dal)
    for k, v in (("X", m.X), ("ts", m.ts), ("riga", m.riga), ("yq", m.yq), ("ym", m.ym)):
        assert np.array_equal(ref[k], v, equal_nan=True), k
    assert np.array_equal(ref["yv"], c.mondo.yv, equal_nan=True) and c.info["righe"] == 162903 and c.info["colonne"] == 132
    assert set(c.c1) == set(p5.anni) and all(np.isfinite(v["p_cal"]).sum() > 20000 and 0 < v["q80"] < 1 for v in c.c1.values())
    assert c.info["sha256"]["etichetta_v"] == DA.sha256_file(perc_gc.etichetta_v) and c.info["righe_c1"]["2021"] > 20000


def test_il_mondo_di_es_ha_59_colonne_nessun_verso_ed_e_uguale_alla_cache_dello_sweep_al_bit():
    c = DA.costruisci_mondo5("ES", perc_es, p5)
    ref = cache("MES")
    m = c.mondo.m
    assert m.nome == "MES" and c.mondo.yv is None and perc_es.etichetta_v is None and m.X.shape[1] == 59 and m.colonne == ref["man"]["colonne"][:59]
    assert np.array_equal(ref["X"][:, :59], m.X, equal_nan=True) and np.array_equal(ref["ts"], m.ts) and np.array_equal(ref["yq"], m.yq, equal_nan=True) and np.array_equal(ref["ym"], m.ym, equal_nan=True)


def test_un_c1_toccato_o_un_blocco_diverso_e_un_errore_duro(tmp_path):
    """Risposta nota: l'identita' con C1 (righe, is_test, blocchi, y_q, y_m) e' un controllo duro; la copia toccata non coincide e lo dice."""
    c = DA.costruisci_mondo5("ES", perc_es, p5)
    m = c.mondo.m
    s04 = tmp_path / "s04"
    shutil.copytree(perc_es.s04 / "uscite" / "F2021", s04 / "uscite" / "F2021")
    perc = dataclasses.replace(perc_es, s04=s04)
    t = pq.read_table(s04 / "uscite/F2021/C1.parquet")
    b = t.column("blocco_interno").to_numpy().copy()
    b[np.flatnonzero(b == 3)[0]] = 2
    import pyarrow as pa
    pq.write_table(t.set_column(t.schema.get_field_index("blocco_interno"), "blocco_interno", pa.array(b)), s04 / "uscite/F2021/C1.parquet")
    with pytest.raises(DA.IdentitaC1, match="blocco_interno"):
        DA.identita_c1(m, perc, [2021], {3: 2021})
    ok = DA.identita_c1(m, dataclasses.replace(perc_es), [2021], {3: 2021})
    assert ok[2021]["righe_c1"] > 20000
