"""Trade e conti in soldi della delega V2: una posizione alla volta su un contratto, ingresso all'open della riga t+1
dopo la decisione alla chiusura di t, costi per lato dello step 3 (COSTI_IBKR.json, quote Databento del contratto
negoziato) all'ingresso (riga t) e all'uscita (riga d'uscita). Un trade senza costo all'ingresso o all'uscita esce dai
conti (righe senza costo escluse, delega V2 fase F punto 1).

Primitive (rendimenti in log, serie R; finestre come i bersagli):
* ``a_tempo``: uscita al close di t+h;
* ``a_barriere``: presa di profitto a e ± tp, stop a e ∓ sl (all'open se superato in apertura; stop se tutte e due
  nella stessa barra), altrimenti al close di t+h.
``sequenza`` sceglie i trade in ordine di tempo senza sovrapposizioni: dopo un ingresso non si decide fino all'uscita.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from pipeline.s03_etichette.congelato.barriere_dati import Dati
from pipeline.s01_dati.prep.colonne import finestra_valida


def a_tempo(D: Dati, righe: np.ndarray, lato: np.ndarray, h: int) -> tuple[np.ndarray, np.ndarray]:
    """Rendimento lordo e riga d'uscita (−1 se la finestra non è valida)."""
    righe = np.asarray(righe, dtype=np.int64)
    ok = finestra_valida(D.M.ts, D.M.contratto, D.M.roll, righe, h)
    out = np.full(righe.size, np.nan)
    r = righe[ok]
    out[ok] = lato[ok] * (D.M.lc[r + h] - D.M.lo[r + 1])
    return out, np.where(ok, righe + h, -1)


def a_barriere(D: Dati, righe: np.ndarray, lato: np.ndarray, tp: np.ndarray, sl: np.ndarray,
               h: int) -> tuple[np.ndarray, np.ndarray]:
    """Rendimento lordo e riga d'uscita di un trade con presa di profitto, stop e uscita a tempo."""
    righe = np.asarray(righe, dtype=np.int64)
    ok = finestra_valida(D.M.ts, D.M.contratto, D.M.roll, righe, h) & np.isfinite(tp) & np.isfinite(sl)
    out = np.full(righe.size, np.nan)
    uscita = np.full(righe.size, -1, np.int64)
    r, s, a, b = righe[ok], lato[ok], tp[ok], sl[ok]
    e = D.M.lo[r + 1]
    tp_liv, sl_liv = e + s * a, e - s * b
    k_tp = np.zeros(r.size, np.int64)
    k_sl = np.zeros(r.size, np.int64)
    for k in range(1, h + 1):
        hi, lo = D.M.lh[r + k], D.M.ll[r + k]
        tocca_tp = np.where(s > 0, hi >= tp_liv, lo <= tp_liv)
        tocca_sl = np.where(s > 0, lo <= sl_liv, hi >= sl_liv)
        k_tp[(k_tp == 0) & tocca_tp] = k
        k_sl[(k_sl == 0) & tocca_sl] = k
    vince = (k_tp > 0) & ((k_sl == 0) | (k_tp < k_sl))
    perde = (k_sl > 0) & ((k_tp == 0) | (k_sl <= k_tp))
    k = np.where(vince, k_tp, np.where(perde, k_sl, h))
    j = r + k
    apertura = D.M.lo[j]
    stop = np.where(s > 0, np.minimum(sl_liv, apertura), np.maximum(sl_liv, apertura))
    prezzo = np.where(vince, tp_liv, np.where(perde, stop, D.M.lc[j]))
    out[ok] = s * (prezzo - e)
    uscita[ok] = j
    return out, uscita


@dataclass(frozen=True)
class Trade:
    """Trade scelti: riga di decisione, lato, riga d'uscita, lordo, costo totale, netto."""

    riga: np.ndarray
    lato: np.ndarray
    uscita: np.ndarray
    lordo: np.ndarray
    costo: np.ndarray

    @property
    def netto(self) -> np.ndarray:
        return self.lordo - self.costo

    def riassunto(self) -> dict:
        n = self.netto
        return {"trade": int(n.size), "netto_somma": float(n.sum()) if n.size else 0.0,
                "netto_medio_bps": float(n.mean() * 1e4) if n.size else None,
                "lordo_medio_bps": float(self.lordo.mean() * 1e4) if n.size else None,
                "costo_medio_bps": float(self.costo.mean() * 1e4) if n.size else None,
                "quota_vincenti": float((n > 0).mean()) if n.size else None}


def sequenza(D: Dati, righe: np.ndarray, lato: np.ndarray, lordo: np.ndarray, uscita: np.ndarray,
             costi_doppi: bool = False) -> Trade:
    """Trade senza sovrapposizioni, in ordine di tempo: si entra solo da piatti; esclusi i trade senza esito valido o
    senza costo all'ingresso o all'uscita. ``costi_doppi``: stesse decisioni, costi per lato raddoppiati (fase F)."""
    righe = np.asarray(righe, dtype=np.int64)
    ordine = np.argsort(righe, kind="mergesort")
    scelti = []
    libero_da = -1
    for q in ordine:
        r = int(righe[q])
        if lato[q] == 0 or r <= libero_da or not np.isfinite(lordo[q]) or uscita[q] < 0:
            continue
        j = int(uscita[q])
        if not (np.isfinite(D.costo[r]) and np.isfinite(D.costo[j])):
            continue
        scelti.append(q)
        libero_da = j
    s = np.array(scelti, dtype=np.int64)
    rr, uu = righe[s], uscita[s]
    k = 2.0 if costi_doppi else 1.0
    return Trade(riga=rr, lato=lato[s], uscita=uu, lordo=lordo[s], costo=k * (D.costo[rr] + D.costo[uu]))
