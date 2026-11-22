"""Bersaglio piantato dello step 3: serve solo a provare che i sette controlli funzionano, non è un bersaglio di ricerca.

``rendimento_h``: alla riga t (decisione alla chiusura di t) y = 1 se il close di t + h supera l'open di t + 1 (prezzo
d'ingresso), 0 altrimenti; NaN se la finestra delle h righe dopo t non è valida. L'anticipo dichiarato è h righe
(= h minuti, perché una finestra valida copre esattamente h minuti). Due implementazioni indipendenti: vettoriale
(quella che si userebbe) e riga per riga (per il controllo 1).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from pipeline.s01_dati.prep.colonne import finestra_valida


@dataclass(frozen=True)
class Prezzi:
    """Quanto serve a un bersaglio: tempi, contratto di ricerca (codice intero), roll e log OHLC aggiustati (R)."""

    ts: np.ndarray
    contratto: np.ndarray
    roll: np.ndarray
    lo: np.ndarray
    lh: np.ndarray
    ll: np.ndarray
    lc: np.ndarray

    def copia(self) -> "Prezzi":
        return Prezzi(*(np.array(x, copy=True) for x in (self.ts, self.contratto, self.roll, self.lo, self.lh,
                                                           self.ll, self.lc)))


@dataclass(frozen=True)
class RendimentoH:
    """La famiglia piantata, con i suoi parametri dichiarati."""

    h: int
    nome: str = "rendimento_h"

    def parametri(self) -> dict:
        return {"famiglia": self.nome, "h_minuti": self.h}

    @property
    def anticipo_righe(self) -> int:
        return self.h

    def calcola(self, M: Prezzi, righe: np.ndarray | None = None) -> np.ndarray:
        """Vettoriale."""
        righe = np.arange(M.ts.size) if righe is None else np.asarray(righe)
        ok = finestra_valida(M.ts, M.contratto, M.roll, righe, self.h)
        y = np.full(righe.size, np.nan)
        r = righe[ok]
        y[ok] = (M.lc[r + self.h] > M.lo[r + 1]).astype(float)
        return y

    def ingenua(self, M: Prezzi, i: int) -> float:
        """Riga per riga, senza riusare il codice vettoriale."""
        if i + self.h >= M.ts.size:
            return np.nan
        for k in range(1, self.h + 1):
            if M.ts[i + k] - M.ts[i + k - 1] != 60_000_000_000 or M.contratto[i + k] != M.contratto[i] or M.roll[i + k]:
                return np.nan
        return 1.0 if M.lc[i + self.h] > M.lo[i + 1] else 0.0

    def esito_lordo(self, M: Prezzi, righe: np.ndarray, lato: float) -> np.ndarray:
        """Rendimento log dall'open di t+1 al close di t+h, col segno del lato (NaN se la finestra non è valida)."""
        ok = finestra_valida(M.ts, M.contratto, M.roll, righe, self.h)
        out = np.full(righe.size, np.nan)
        r = righe[ok]
        out[ok] = lato * (M.lc[r + self.h] - M.lo[r + 1])
        return out
