"""The historical LSTM chain is switched off: ``config/system_mode.json`` says so and the guard stops every entry point."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

RADICE = Path(__file__).resolve().parents[1]


def _switch():
    spec = importlib.util.spec_from_file_location("chain_switch_phase1", RADICE / "algorithm" / "chain_switch.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_the_chain_is_off_and_the_guard_stops_an_entry_point():
    m = _switch()
    assert m.lstm_chain_enabled() is False
    with pytest.raises(m.LSTMChainDisabled):
        m.assert_lstm_chain_enabled("gold_train.py")


def test_a_missing_or_broken_switch_file_counts_as_off(tmp_path):
    m = _switch()
    assert m.lstm_chain_enabled(tmp_path / "missing.json") is False
    (tmp_path / "broken.json").write_text("{not json")
    assert m.lstm_chain_enabled(tmp_path / "broken.json") is False


def test_gold_train_calls_the_guard_in_its_main():
    testo = (RADICE / "gold_train.py").read_text(encoding="utf-8")
    assert "assert_lstm_chain_enabled('gold_train.py')" in testo
