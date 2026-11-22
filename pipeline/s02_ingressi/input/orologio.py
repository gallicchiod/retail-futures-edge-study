"""Orologio (3 colonne) e distanze dagli eventi (2 per calendario), come DEF (``common.py:206-247``).

L'orologio etichetta l'APERTURA della barra (ts), noto in anticipo; le distanze dagli eventi partono dalla CHIUSURA
della barra (ts + 1 minuto), come in DEF (build_data.py:52).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from pipeline.comune.calendario import NS_MIN
from pipeline.s02_ingressi.input.esterni import distanze_eventi


def calcola(ts: np.ndarray, p) -> dict[str, np.ndarray]:
    """o_mod_et (minuto del giorno ET), o_dow_et (0 = lunedì), o_min_since_open (minuti dall'apertura Globex)."""
    et = pd.DatetimeIndex(ts.astype("datetime64[ns]"), tz="UTC").tz_convert(p["fuso"])
    mod = (et.hour * 60 + et.minute).to_numpy().astype(np.float64)
    dow = et.dayofweek.to_numpy().astype(np.float64)
    a = float(p["apertura_globex_min"])
    since = np.where(mod >= a, mod - a, mod + (1440.0 - a))
    return {"o_mod_et": mod, "o_dow_et": dow, "o_min_since_open": since}


def eventi(ts: np.ndarray, nome: str, tempi: np.ndarray, programmati: np.ndarray, tappo: float) -> dict[str, np.ndarray]:
    """o_to_next_<nome>, o_since_last_<nome> dalla chiusura della barra."""
    prossimo, ultimo = distanze_eventi(ts + NS_MIN, tempi, programmati, tappo)
    return {f"o_to_next_{nome}": prossimo, f"o_since_last_{nome}": ultimo}
