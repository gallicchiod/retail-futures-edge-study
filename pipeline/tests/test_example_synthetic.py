"""The synthetic example runs from stage 1 to the stage-3 labels with the real stage code and the public cost pair.

A demonstration that the code runs, not a result: the data are a seeded random walk (see the example's docstring)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pyarrow.parquet as pq

ESEMPIO = Path(__file__).resolve().parents[1] / "examples" / "synthetic" / "run_example.py"


def _modulo():
    spec = importlib.util.spec_from_file_location("run_example_synthetic", ESEMPIO)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_l_esempio_sintetico_gira_fino_alle_etichette_e_ogni_controllo_passa(tmp_path, monkeypatch):
    for v in ("RFES_COSTS_FILE", "RFES_COSTS_READER", "RFES_PRICE_RANGE_FILE"):
        monkeypatch.setenv(v, "set-by-the-example")                     # the example sets them; restored after the test
    m = _modulo()
    s = m.esegui(tmp_path / "out")
    st = s["stages"]
    for k in ("1.2", "2", "1.4"):
        assert st[k]["rows"] > 80_000 and st[k]["checks"] > 0 and st[k]["checks_passed"] == st[k]["checks"], (k, st[k])
    assert st["1.4"]["rows_with_cost"] > 0.99 * st["1.4"]["rows"]
    assert st["3"]["market"] == "MES" and len(st["3"]["cells"]) >= 4
    for nome, c in st["3"]["cells"].items():
        assert c["checks_pass"] and c["finite_labels"] > 1000, (nome, c)
        assert pq.read_table(tmp_path / "out" / f"labels_{nome}.parquet").num_rows == c["decision_rows"]
    assert s["cost_file_sha256"] == json.loads((tmp_path / "out" / "summary.json").read_text())["cost_file_sha256"]
    assert "not a result" in s["declaration"]


def test_l_esempio_rifiuta_una_cartella_non_vuota(tmp_path):
    (tmp_path / "x").write_text("x")
    m = _modulo()
    try:
        m.esegui(tmp_path)
    except SystemExit as e:
        assert "must be new or empty" in str(e)
    else:
        raise AssertionError("a non-empty folder was accepted")
