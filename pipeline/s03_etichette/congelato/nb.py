"""Nuclei numba: sequenza delle operazioni (una posizione alla volta) e ingressi casuali senza sovrapposizione."""
from __future__ import annotations

import numpy as np
from numba import njit


@njit(cache=True)
def sequenza(riga, usc, lordo, lato, cin, cout):
    """Come ``research.s04_quando.modello_v2.soldi.sequenza``: righe in ordine di tempo; si entra solo da piatti; esclusi i trade senza
    lato, senza esito valido o senza costo all'ingresso o all'uscita."""
    n = riga.size
    tieni = np.zeros(n, np.bool_)
    libero = -1
    for i in range(n):
        if lato[i] == 0 or riga[i] <= libero or not np.isfinite(lordo[i]) or usc[i] < 0:
            continue
        if not (np.isfinite(cin[i]) and np.isfinite(cout[i])):
            continue
        tieni[i] = True
        libero = usc[i]
    return tieni


@njit(cache=True)
def estrazione(ordine, versi, s_in, s_p, s_m, net_p, net_m, n_slot):
    """Una estrazione di ingressi casuali: righe prese una alla volta nell'ordine dato, verso assegnato dal vettore
    ``versi`` senza reinserimento (consumato solo quando la riga e' accettata), riga scartata se la sua operazione si
    sovrappone a una gia' scelta (occupazione a slot di 5 minuti). Si ferma a len(versi) operazioni o a righe finite.
    Restituisce (somma dei netti, numero di operazioni)."""
    occ = np.zeros(n_slot, np.bool_)
    n = versi.size
    cnt = 0
    tot = 0.0
    for q in range(ordine.size):
        if cnt >= n:
            break
        i = ordine[q]
        v = versi[cnt]
        so = s_p[i] if v > 0 else s_m[i]
        net = net_p[i] if v > 0 else net_m[i]
        if so < 0 or not np.isfinite(net):
            continue
        a = s_in[i]
        libero = True
        for s in range(a, so + 1):
            if occ[s]:
                libero = False
                break
        if libero:
            for s in range(a, so + 1):
                occ[s] = True
            tot += net
            cnt += 1
    return tot, cnt
