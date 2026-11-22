"""Colonne di prezzo e di scala per i bersagli (step 3), e la validità di una finestra in avanti.

* Log OHLC aggiustati sulla serie R (solo il salto di roll tolto): i bersagli misurano movimenti veri, compreso il salto
  di riapertura, ma una finestra che attraversa un buco non riempito o un roll non è valida (``finestra_valida``).
* ``atr60_pct``: ATR orario causale alla maniera di LVG (media dei range di 14 finestre consecutive non sovrapposte di
  60 righe che finiscono alla riga t), sulla serie P: il salto di riapertura non entra nel range (regola unica delle
  pause). Per 100, come ``atr_pct``.
"""
from __future__ import annotations

import numpy as np

from pipeline.comune.calendario import NS_MIN
from pipeline.s02_ingressi.input.serie import Serie, massimo_mobile, minimo_mobile


def atr60_pct(s: Serie, righe: int, finestre: int) -> np.ndarray:
    """100 × media dei range log (max high − min low) di ``finestre`` finestre di ``righe`` righe, serie P; NaN finché
    non ci sono tutte (righe × finestre − 1 righe di riscaldamento)."""
    _lo, lh, ll, _lc = s.log_prezzi("P")
    r = massimo_mobile(lh, righe, righe) - minimo_mobile(ll, righe, righe)
    n = r.size
    somma = np.zeros(n)
    conto = np.zeros(n)
    for k in range(finestre):
        x = np.full(n, np.nan)
        if k == 0:
            x[:] = r
        elif righe * k < n:
            x[righe * k:] = r[:n - righe * k]
        somma += np.nan_to_num(x)
        conto += np.isfinite(x)
    return np.where(conto == finestre, 100.0 * somma / finestre, np.nan)


def finestra_valida(ts: np.ndarray, contratto: np.ndarray, roll: np.ndarray, righe: np.ndarray, h: int) -> np.ndarray:
    """Le h righe dopo t sono valide se: t + h dentro i dati; coprono esattamente h minuti (nessun buco non riempito,
    nessuna chiusura); stesso contratto di ricerca a t e a t + h; nessun roll in t+1..t+h (LVG/lvg_common.py:75-85)."""
    n = ts.size
    ok = (righe >= 0) & (righe + h < n)
    e = np.where(ok, righe + h, 0)
    s = np.where(ok, righe, 0)
    ok &= (ts[e] - ts[s]) == h * NS_MIN
    ok &= contratto[e] == contratto[s]
    cr = np.r_[0, np.cumsum(roll.astype(np.int64))]
    ok &= (cr[e + 1] - cr[s + 1]) == 0
    return ok
