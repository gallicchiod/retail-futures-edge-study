"""Zigzag causale e colonne di pivot: ``pivot_zigzag`` e ``pivot_feature``, estratte senza modifiche da
``research/direzione/tecniche.py`` (emendamento di percorso, classe E/F). L'annotazione ``Frame`` di ``pivot_feature`` resta
una stringa (``from __future__ import annotations``): il tipo vive nel modulo di campagna e non si importa da qui."""
from __future__ import annotations

import numpy as np

from pipeline.s03_etichette.congelato.barriere import NS_MIN
from pipeline.s03_etichette.congelato.barriere_dati import Dati


def pivot_zigzag(D: Dati, x: float = 1.0) -> dict[str, np.ndarray]:
    """Zigzag causale: un massimo corrente diventa pivot alto quando lc scende di x·ATR60 sotto di esso (simmetrico).
    Alla riga t: tipo dell'ultimo pivot confermato (+1 massimo, −1 minimo, 0 nessuno), riga del pivot, ampiezza
    dell'ultimo swing (|pivot − pivot precedente|). Stato azzerato a ogni roll. I pivot si alternano: dopo un minimo
    (o all'inizio) si conferma un massimo, dopo un massimo (o all'inizio) un minimo. Fino al 23/10/2026 le due
    condizioni erano scambiate e dopo il primo pivot si confermavano solo pivot dello stesso tipo (ERRATA 44)."""
    n = D.n
    lc, atr, roll = D.M.lc, D.atr60, D.M.roll
    tipo = np.zeros(n, np.int8)
    riga_piv = np.full(n, -1, np.int64)
    ampiezza = np.full(n, np.nan)
    ult_tipo, ult_riga, ult_val, prec_val = 0, -1, np.nan, np.nan
    mx, mx_i, mn, mn_i = -np.inf, -1, np.inf, -1
    for i in range(n):
        if roll[i]:
            ult_tipo, ult_riga, ult_val, prec_val = 0, -1, np.nan, np.nan
            mx, mx_i, mn, mn_i = -np.inf, -1, np.inf, -1
        c, a = lc[i], atr[i]
        if c > mx:
            mx, mx_i = c, i
        if c < mn:
            mn, mn_i = c, i
        if np.isfinite(a) and a > 0:
            if ult_tipo <= 0 and mx_i >= 0 and c <= mx - x * a and (ult_tipo == 0 or mx_i > ult_riga):
                prec_val, ult_val, ult_tipo, ult_riga = ult_val, mx, 1, mx_i
                mn, mn_i = c, i
            elif ult_tipo >= 0 and mn_i >= 0 and c >= mn + x * a and (ult_tipo == 0 or mn_i > ult_riga):
                prec_val, ult_val, ult_tipo, ult_riga = ult_val, mn, -1, mn_i
                mx, mx_i = c, i
        tipo[i], riga_piv[i] = ult_tipo, ult_riga
        ampiezza[i] = abs(ult_val - prec_val) if np.isfinite(prec_val) else np.nan
    return {"piv_tipo": tipo.astype(np.float64), "piv_riga": riga_piv, "piv_ampiezza": ampiezza}

def pivot_feature(F: Frame, r: np.ndarray) -> dict[str, np.ndarray]:
    tipo = F.piv["piv_tipo"][r]
    riga = F.piv["piv_riga"][r]
    ok = tipo != 0
    rr = np.maximum(riga, 0)
    val = np.where(tipo > 0, F.D.M.lh[rr], F.D.M.ll[rr])
    dist = np.where(ok, (F.D.M.lc[r] - val) / F.D.atr60[r], np.nan)
    minuti = np.where(ok, (F.D.M.ts[r] - F.D.M.ts[rr]) / NS_MIN, np.nan)
    amp = F.piv["piv_ampiezza"][r]
    ritr = np.where(ok & np.isfinite(amp) & (amp > 0), np.abs(F.D.M.lc[r] - val) / np.where(amp > 0, amp, 1.0), np.nan)
    v = np.where(ok, -tipo, np.nan)      # continuazione dello swing: dopo un minimo si sale, dopo un massimo si scende
    return {"v_pivot": v, "piv_tipo": np.where(ok, tipo, np.nan), "piv_dist": dist, "piv_minuti": minuti, "piv_ritr": ritr}
