"""Le 25 colonne proprie di DEF (``common.py:293-328``: volatilità, L1, L2, estremi, sessione), con le correzioni D3.

* volatilità (v_rv*, v_range*, v_compr): serie P, salto di riapertura tolto come al roll (in DEF solo al roll);
* rendimenti su più minuti, scarti dalle EMA, distanze dagli estremi, rendimenti di sessione: serie R;
* sessione = etichetta dello step 1 (data di negoziazione sul calendario locale della borsa). In DEF veniva da
  ``et_clock`` (common.py:212), che sommava 24 ore assolute alla mezzanotte ET e nelle domeniche di marzo passava a
  ``c_r_prevsession`` il rendimento del lunedì (errata della corsa definitiva).
"""
from __future__ import annotations

import numpy as np

from pipeline.s02_ingressi.input.serie import Serie, dev_std_mobile, dividi, massimo_mobile, minimo_mobile, ritardo, s_

COLONNE_PROPRIE = ["v_rv30", "v_rv120", "v_rv1380", "v_rv6900", "v_range60", "v_range240", "v_compr", "l1_r5",
                   "l1_r15", "l1_r60", "l1_r240", "l1_r1380", "l1_clv", "l1_volrel_mod", "l2_ema8", "l2_ema32",
                   "l2_ema128", "l2_ema512", "l2_slope32", "m_dhi1380", "m_dlo1380", "m_dhi6900", "m_dlo6900",
                   "c_r_session", "c_r_prevsession"]


def volume_relativo_al_minuto(volume: np.ndarray, chiave: np.ndarray, occorrenze: int, minimo: int) -> np.ndarray:
    """log1p(volume) − media dei log1p(volume) dello stesso minuto ET nelle ``occorrenze`` righe precedenti con la
    stessa chiave (shift 1 dentro il gruppo: mai il valore della riga stessa). DEF/common.py:310-313."""
    lv = s_(np.log1p(volume))
    media = lv.groupby(chiave).transform(lambda g: g.shift(1).rolling(occorrenze, min_periods=minimo).mean())
    return (lv - media).to_numpy()


def calcola(s: Serie, p, chiave_orologio: np.ndarray) -> dict[str, np.ndarray]:
    """Le 25 colonne, in float64. ``p`` = nodo comune.json → input → propri; ``chiave_orologio`` = minuto del giorno
    ET della riga (o_mod_et), per il volume relativo allo stesso minuto."""
    out: dict[str, np.ndarray] = {}
    _loP, lhP, llP, lcP = s.log_prezzi("P")
    _loR, lhR, llR, lcR = s.log_prezzi("R")
    r1p = lcP - ritardo(lcP, 1)
    for n in p["rv"]:
        n = int(n)
        out[f"v_rv{n}"] = dev_std_mobile(r1p, n, n // 2)
    for n in p["range"]:
        n = int(n)
        out[f"v_range{n}"] = massimo_mobile(lhP, n, n // 2) - minimo_mobile(llP, n, n // 2)
    a, b = (int(x) for x in p["compressione"])
    out["v_compr"] = dividi(out[f"v_rv{a}"], out[f"v_rv{b}"], se_zero=np.nan)
    for n in p["rendimenti"]:
        n = int(n)
        out[f"l1_r{n}"] = lcR - ritardo(lcR, n)
    out["l1_clv"] = dividi(s.c - s.l, s.h - s.l, se_zero=0.5)
    out["l1_volrel_mod"] = volume_relativo_al_minuto(s.volume, chiave_orologio, int(p["volrel_occorrenze"]),
                                                     int(p["volrel_min"]))
    for hl in p["ema_emivite"]:
        hl = int(hl)
        out[f"l2_ema{hl}"] = lcR - s_(lcR).ewm(halflife=hl, adjust=False).mean().to_numpy()
    e = s_(lcR).ewm(halflife=int(p["pendenza_emivita"]), adjust=False).mean().to_numpy()
    out[f"l2_slope{int(p['pendenza_emivita'])}"] = e - ritardo(e, int(p["pendenza_righe"]))
    for n in p["estremi"]:
        n = int(n)
        out[f"m_dhi{n}"] = lcR - massimo_mobile(lhR, n, n // 2)
        out[f"m_dlo{n}"] = lcR - minimo_mobile(llR, n, n // 2)
    # sessione: etichetta dello step 1 (righe ordinate nel tempo, etichette che non decrescono)
    if np.any(np.diff(s.sessione.astype(np.int64)) < 0):
        raise RuntimeError("etichette di sessione non ordinate")
    nuova = np.r_[True, s.sessione[1:] != s.sessione[:-1]]
    gruppo = np.cumsum(nuova)
    prima = lcR[np.flatnonzero(nuova)][gruppo - 1]
    out["c_r_session"] = lcR - prima
    fine = np.r_[np.flatnonzero(nuova)[1:] - 1, lcR.size - 1]
    rend_sessione = lcR[fine] - lcR[np.flatnonzero(nuova)]          # una voce per sessione, nell'ordine
    precedente = np.r_[np.nan, rend_sessione[:-1]]
    out["c_r_prevsession"] = precedente[gruppo - 1]
    mancano = [c for c in COLONNE_PROPRIE if c not in out]
    if mancano or len(out) != len(COLONNE_PROPRIE):
        raise RuntimeError(f"colonne proprie: mancano {mancano}, in più {sorted(set(out) - set(COLONNE_PROPRIE))}")
    return {c: out[c] for c in COLONNE_PROPRIE}
