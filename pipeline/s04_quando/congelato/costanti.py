"""Costanti e nomi puri di ``research/s04_quando/b_comune.py`` usati dal modello del quando (estratti senza modifiche,
emendamento di percorso dello Stadio 4, classe E/F): pieghe, blocchi, tolleranza di parita', partner, nomi."""
from __future__ import annotations

from pipeline.s03_etichette.congelato.catalogo_b2 import Bloccata  # noqa: F401  (la stessa classe di research)


NS_MIN = 60_000_000_000

NS_GIORNO = 86_400 * 10**9

FOLD = (1, 2, 3, 4, 5)                      # indici di MO.PIEGHE: F2019 ... F2023

ANNO_FOLD = {1: 2019, 2: 2020, 3: 2021, 4: 2022, 5: 2023}

N_BASE_RICCA = 59

N_BASE_R3 = 26

MIN_PER_CLASSE = 30

TOL_PARITA = 0.002                          # sezione 3.2: «a parita'» = entro 0,002 dalla migliore

N_BLOCCHI = 5

EMBARGO_GIORNI = 7

MAX_SHAP_RIGHE = 20_000

PARTNER = {"MNQ": ("ES", "GC"), "MES": ("NQ", "GC"), "MGC": ("ES", "NQ")}

ASSET = {"MNQ": "NQ", "MES": "ES", "MGC": "GC"}

GRUPPO_CALENDARIO = {"MNQ": "equity", "MES": "equity", "MGC": "metalli"}


# ------------------------------------------------------------------------------------------------ target (sezione 2.1)
def nome_quando(h: int, k: float) -> str:
    """``Q_h30_k075`` (k in centesimi, tre cifre)."""
    return f"Q_h{int(h)}_k{int(round(100 * k)):03d}"


def nome_sv_fwd(h: int) -> str:
    """Nome della climatologia dell'etichetta: ``sv_fwd30_tod20`` per h = 30."""
    return f"sv_fwd{int(h)}_tod20"
