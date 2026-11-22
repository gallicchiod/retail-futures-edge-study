"""Test delle scadenze e del roll del contratto negoziato sul calendario sigillato della borsa (metalli)."""
from __future__ import annotations

import datetime as dt

import pytest

from pipeline.comune import scadenze as S
from pipeline.comune.calendario import Calendario
from pipeline.comune.config import CARTELLA_CONFIG, ConfigError, carica_json


@pytest.fixture(scope="module")
def metalli() -> Calendario:
    return Calendario.da_config(carica_json(CARTELLA_CONFIG / "calendario" / "cme.json"), "metalli")


def test_roll_di_dicembre_2024_salta_il_ringraziamento(metalli):
    r = S.data_di_roll("MGCZ4", "MGC", 2024, "first_notice_day", 2, metalli)
    assert r["first_notice_day"] == "2024-11-29"        # il venerdì del Ringraziamento è lavorativo (chiude presto)
    assert r["data_roll"] == "2024-11-26"               # 28/11 festivo: 27 e 26 sono i due giorni lavorativi prima


def test_venerdi_santo_non_e_lavorativo(metalli):
    # 29/03/2024 Venerdì santo: borsa chiusa, quindi il first notice day di aprile è giovedì 28
    r = S.data_di_roll("MGCJ4", "MGC", 2024, "first_notice_day", 2, metalli)
    assert r["first_notice_day"] == "2024-03-28" and r["data_roll"] == "2024-03-26"
    assert not metalli.lavorativo(dt.date(2024, 3, 29)) and metalli.lavorativo(dt.date(2024, 11, 29))


def test_anno_a_una_cifra_dal_dato_mai_dall_orologio():
    assert S.consegna("MGCZ4", "MGC", 2024) == (2024, 12)
    assert S.consegna("MGCG5", "MGC", 2024) == (2025, 2)
    assert S.consegna("MGCZ9", "MGC", 2021) == (2019, 12)
    with pytest.raises(ConfigError):
        S.consegna("GCZ4", "MGC", 2024)


def test_fuori_copertura_o_senza_festivi_completi_e_errore(metalli):
    # il calendario copre fino al 17/10/2026 (esteso al periodo di conferma): il MGCZ7 (dicembre 2027) ne è fuori
    with pytest.raises(ConfigError, match="non copre"):
        S.data_di_roll("MGCZ7", "MGC", 2027, "first_notice_day", 2, metalli)
    # il MGCZ5 ora è dentro: roll al 25/11/2025, il cambio del contratto negoziato della NOTA2 D6.1
    roll = S.data_di_roll("MGCZ5", "MGC", 2025, "first_notice_day", 2, metalli)
    assert (roll["first_notice_day"], roll["data_roll"]) == ("2025-11-28", "2025-11-25")
    cripto = Calendario.da_config(carica_json(CARTELLA_CONFIG / "calendario" / "cme.json"), "cripto")
    with pytest.raises(ConfigError, match="elenco completo"):
        cripto.lavorativo(dt.date(2024, 11, 26))
    with pytest.raises(ConfigError, match="riferimento"):
        S.data_di_roll("MGCZ4", "MGC", 2024, "last_trading_day", 2, metalli)
