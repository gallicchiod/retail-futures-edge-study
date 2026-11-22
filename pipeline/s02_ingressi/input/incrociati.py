"""Mercati incrociati (5 colonne per mercato), come DEF (``common.py:331-356``) con due correzioni.

* ``x_rv60`` sulla serie P (salto di riapertura tolto, regola unica delle pause); i rendimenti sulla serie R.
* Allineamento: alla riga t dell'asset va l'ultima riga del mercato incrociato già ESISTENTE alla chiusura di t. Una
  barra vera esiste alla sua chiusura; un minuto riempito solo alla chiusura del suo buco, perché prima non si sa se
  il buco resterà sotto i 30 minuti (allegato §5.2). In DEF il merge_asof sulla griglia già riempita prendeva anche i
  minuti riempiti di un buco ancora aperto: valori che dipendevano da una barra futura del mercato incrociato.
  Tolleranza: NaN se quella riga è più vecchia di 60 minuti (come DEF).
"""
from __future__ import annotations

import numpy as np

from pipeline.comune.calendario import NS_MIN
from pipeline.s02_ingressi.input.serie import Serie, dev_std_mobile, ritardo

NOMI = ("x_r1", "x_r15", "x_r60", "x_r240", "x_rv60")


def tabella(s: Serie, p) -> dict[str, np.ndarray]:
    """Le colonne del mercato sulla sua griglia."""
    _loR, _lhR, _llR, lcR = s.log_prezzi("R")
    _loP, _lhP, _llP, lcP = s.log_prezzi("P")
    out = {f"x_r{int(n)}": lcR - ritardo(lcR, int(n)) for n in p["rendimenti"]}
    n = int(p["rv_righe"])
    out[f"x_rv{n}"] = dev_std_mobile(lcP - ritardo(lcP, 1), n, int(p["rv_min"]))
    if tuple(out) != NOMI:
        raise RuntimeError(f"colonne dei mercati incrociati diverse da quelle di DEF: {tuple(out)}")
    return out


def allinea(ts_asset: np.ndarray, s: Serie, tab: dict[str, np.ndarray], tolleranza_min: int, mercato: str
            ) -> tuple[dict[str, np.ndarray], dict, np.ndarray, np.ndarray]:
    """Colonne <nome>_<mercato> sulla griglia dell'asset, misure, maschera «riga entro la tolleranza» e indice della
    riga del mercato usata (per i NaN dichiarati)."""
    if s.n == 0:   # il mercato non ha righe nel tratto (per esempio prima del suo primo giorno): tutto NaN
        vuoto = np.full(ts_asset.size, np.nan)
        return ({f"{nome}_{mercato}": vuoto.copy() for nome in NOMI},
                {"righe_senza_dato_entro_tolleranza": int(ts_asset.size), "righe_su_minuto_riempito": 0,
                 "eta_mediana_min": None, "nota": "nessuna riga del mercato nel tratto"},
                np.zeros(ts_asset.size, bool), np.zeros(ts_asset.size, np.int64))
    disp = s.disponibile()
    if np.any(np.diff(disp) < 0):
        raise RuntimeError(f"{mercato}: disponibilità non monotona")
    j = np.searchsorted(disp, ts_asset + NS_MIN, side="right") - 1
    jj = np.maximum(j, 0)
    eta = ts_asset - s.ts[jj]
    ok = (j >= 0) & (eta <= int(tolleranza_min) * NS_MIN)
    if np.any(ok & (eta < 0)):
        raise RuntimeError(f"{mercato}: riga incrociata posteriore alla riga dell'asset")
    out = {f"{nome}_{mercato}": np.where(ok, tab[nome][jj], np.nan) for nome in NOMI}
    misure = {"righe_senza_dato_entro_tolleranza": int((~ok).sum()),
              "righe_su_minuto_riempito": int((ok & s.riempito[jj]).sum()),
              "eta_mediana_min": float(np.median(eta[ok]) / NS_MIN) if ok.any() else None}
    return out, misure, ok, jj
