"""Costanti dello Stadio 5 usate dalle funzioni pure del verso e del quanto (estratte senza modifiche da ``research/s05_quanto_verso/b_comune.py``,
SWEEP_PIANO.md 11.5, classe E/F). Le costanti dello Stadio 4 sono rilette da ``pipeline.s04_quando.congelato.costanti``."""
from __future__ import annotations

from pipeline.s04_quando.congelato.costanti import (  # noqa: F401  (le stesse costanti e la stessa classe d'errore di research)
    ANNO_FOLD,
    ASSET,
    EMBARGO_GIORNI,
    FOLD,
    GRUPPO_CALENDARIO,
    MAX_SHAP_RIGHE,
    MIN_PER_CLASSE,
    NS_GIORNO,
    NS_MIN,
    N_BASE_RICCA,
    N_BLOCCHI,
    PARTNER,
    TOL_PARITA,
    Bloccata,
)


MERCATI = ("MNQ", "MES", "MGC")

ID_MERCATO = {m: i + 1 for i, m in enumerate(MERCATI)}

ASSET_DI = {"MNQ": "NQ", "MES": "ES", "MGC": "GC"}

MERCATO_DI = {v: k for k, v in ASSET_DI.items()}

CANDIDATI = ("V", "RVF", "TB")

CANDIDATI_DI = {"MNQ": ("V", "RVF"), "MES": ("V", "RVF"), "MGC": ("V", "RVF", "TB")}

ETICHETTA_FILE = {"Q": "Q_h30_k075", "M": "M_h30", "V": "V_h30_k100", "RVF": "RVF_h30", "TB": "TB_u1_H30"}

N_COLONNE = 132

N_BASE = 59
