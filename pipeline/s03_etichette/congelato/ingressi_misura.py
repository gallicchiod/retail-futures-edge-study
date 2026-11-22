"""Colonne d'ingresso della misura e costanti di ``research/s03_etichette/r1_comune.py`` (estratte senza modifiche,
emendamento di percorso, classe E/F): base, pieno, calendario noto in anticipo, pieghe."""
from __future__ import annotations

import copy
import datetime as dt
from zoneinfo import ZoneInfo

import numpy as np

from pipeline.s03_etichette.congelato import catalogo_b2 as BC


FOLD = BC.FOLD                   # indici 1..5 -> F2019..F2023

ANNO_FOLD = BC.ANNO_FOLD

N_BASE = 26                      # colonne del modello di base: 23 di R1/R2 + 3 di calendario (sezione 2.3)

N_PIENO = 68

N_BASE_R2 = 23

N_PIENO_R2 = 65

BASE_CALENDARIO = ("c_mod_utc", "c_dst_ny", "c_mese_utc")

MIN_FOLD = 4

MIN_PER_CLASSE = 30

BASE_COMUNE = ("daily_range_pct", "bb_width_pct", "atr_pct", "atr_percentile_52w", "volatility", "volatility_shift",
               "v_rv30", "v_rv120", "v_rv1380", "v_rv6900", "v_range60", "v_range240", "v_compr")

BASE_OROLOGIO = ("o_mod_et", "o_dow_et", "o_min_since_open", "o_since_last_macro")

PARTNER_RV60 = {"MNQ": ("BTC", "ES", "CL", "ZN", "6E", "GC"), "MES": ("BTC", "CL", "NQ", "ZN", "6E", "GC"),
                "MGC": ("BTC", "ES", "CL", "NQ", "ZN", "6E")}

def colonne_base_r2(mercato: str) -> list[str]:
    """Le 23 colonne di R1/R2 (sezione 2.3 di R1_PIANO), nell'ordine del gruppo BASE del manifest meno ``o_to_next_macro``."""
    return (list(BASE_COMUNE) + [f"x_rv60_{p}" for p in PARTNER_RV60[mercato]] + list(BASE_OROLOGIO[:3])
            + list(BASE_OROLOGIO[3:]))

def colonne_base_attese(mercato: str) -> list[str]:
    """Le 26 colonne della base (sezione 2.3 di R3): le 23 di R1/R2 poi ``c_mod_utc``, ``c_dst_ny``, ``c_mese_utc``."""
    return colonne_base_r2(mercato) + list(BASE_CALENDARIO)

def colonne_pieno_attese(mercato: str, rappresentanti: list[str]) -> list[str]:
    """Le 68 colonne del pieno: base (26) + le 42 rappresentanti di ``cluster.json`` nel loro ordine."""
    return colonne_base_attese(mercato) + list(rappresentanti)

# ------------------------------------------------------------------------------------------------ calendario noto in anticipo
_NY = ZoneInfo("America/New_York")

_NS_ORA = 3_600 * 10**9

_NS_MIN = 60 * 10**9

def colonne_calendario(ts_ns: np.ndarray) -> np.ndarray:
    """``c_mod_utc`` (minuto del giorno UTC), ``c_dst_ny`` (1 se America/New_York e' in ora legale), ``c_mese_utc`` (1-12) dal solo
    ``ts`` (ns, UTC) -> float32 (n, 3). Funzioni pure del ts. L'ora legale si valuta con zoneinfo una volta per ora UTC distinta
    (le transizioni cadono a ore intere UTC)."""
    t = np.asarray(ts_ns, dtype=np.int64)
    mod = (t // _NS_MIN) % 1440
    ore, inv = np.unique(t // _NS_ORA, return_inverse=True)
    dst_ora = np.array([1.0 if dt.datetime.fromtimestamp(int(h) * 3600, tz=_NY).dst() else 0.0 for h in ore])
    mese = t.astype("datetime64[ns]").astype("datetime64[M]").astype(np.int64) % 12 + 1
    return np.c_[mod, dst_ora[inv], mese].astype(np.float32)

def con_calendario(M):
    """Mercato con le tre colonne di calendario in posizione 23-25 di ``X`` (calcolate da ``M.ts[M.riga]``) e ``colonne``
    aggiornato. Se ``X`` e' None aggiorna solo ``colonne``. ``M`` deve avere le 65 colonne di R1/R2."""
    col = list(M.colonne)
    if len(col) != N_PIENO_R2:
        raise BC.Bloccata(f"{M.nome}: {len(col)} colonne d'ingresso, attese {N_PIENO_R2} prima del calendario")
    nuove = col[:N_BASE_R2] + list(BASE_CALENDARIO) + col[N_BASE_R2:]
    X = None
    if M.X is not None:
        cal = colonne_calendario(M.ts[M.riga])
        X = np.ascontiguousarray(np.c_[M.X[:, :N_BASE_R2], cal, M.X[:, N_BASE_R2:]]).astype(np.float32, copy=False)
    M2 = copy.copy(M)
    M2.X, M2.colonne = X, nuove
    return M2
