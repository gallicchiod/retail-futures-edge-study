"""Costanti e funzioni pure di ``research/s03_etichette/b_comune.py`` usate dalle etichette (estratte senza modifiche,
emendamento di percorso, classe E/F): le 25 configurazioni di B2, ``x_eff``, le pieghe, ``Bloccata``."""
from __future__ import annotations

import numpy as np

from pipeline.s03_etichette.congelato.famiglie import Cfg


FOLD = (1, 2, 3, 4, 5)                  # indici di MO.PIEGHE: F2019 ... F2023

ANNO_FOLD = {1: 2019, 2: 2020, 3: 2021, 4: 2022, 5: 2023}

MIN_PER_CLASSE = 30

MIN_FOLD = 4

NS_MIN = 60_000_000_000

# Unita' di volatilita' di B2 (emendamento 2, sezione 1): a1 = atr60 / sqrt(60); x_eff = x / sqrt(60) alle funzioni congelate
RADICE_60 = float(np.sqrt(60.0))

def x_eff(x: float) -> float:
    """Argomento delle funzioni congelate che moltiplicano atr60 per x: x / sqrt(60) in float64 (mai arrotondato)."""
    return float(x) / float(np.sqrt(60.0))

def configurazioni_b2() -> list[Cfg]:
    """Le 25 configurazioni nuove per mercato (B_PIANO §3.3), numeri 57-81 nell'ordine della §14."""
    L: list[Cfg] = []

    def aggiungi(nome, fam, tipo, par, eventi=False):
        L.append(Cfg(nome, 56 + len(L) + 1, fam, tipo, par, eventi, "modello"))
    sig = {0.75: "075", 1.0: "100"}
    for h in (30, 60, 120):
        for k in (0.75, 1.0):
            aggiungi(f"Q_h{h}_k{sig[k]}", "Q", "B", {"h": h, "k": k})
    for h in (30, 60, 120):
        for k in (0.75, 1.0):
            aggiungi(f"V_h{h}_k{sig[k]}", "V", "B", {"h": h, "k": k})
    for h in (30, 60, 120):
        aggiungi(f"M_h{h}", "M", "C", {"h": h})
    for x in (4, 8):
        aggiungi(f"O_x{x}_bin", "OB", "B", {"x": x}, eventi=True)
    for x in (4, 8):
        aggiungi(f"O_x{x}_cont", "OC", "C", {"x": x}, eventi=True)
    aggiungi("Z_dir_N30", "ZD", "O", {"N": 30})
    aggiungi("Z_within_N30", "ZW", "B", {"N": 30})
    aggiungi("TS_bin_L120", "TS", "B", {"Lmax": 120})
    for h in (30, 60, 120):
        aggiungi(f"Z_h{h}", "ZH", "C", {"h": h})
    assert len(L) == 25 and L[-1].c == 81
    return L

class Bloccata(RuntimeError):
    """Un controllo di partenza (sigillo, codice, costi, dati) non torna: nessuna corsa parte (K7)."""
