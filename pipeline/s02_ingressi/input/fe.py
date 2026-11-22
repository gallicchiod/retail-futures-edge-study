"""Le 31 colonne del vecchio FeatureEngineer (whitelist LSTM meno rsi14, range_ratio e log_return), riscritte.

Formule e periodi di FEPY (``algorithm/features/feature_engineering.py``, letto con i default come in DEF), con le
correzioni D3 approvate da Dennis:

1. nessun bfill/ffill: le righe senza storia sufficiente sono NaN dichiarati (FEPY:208, 228, 311, 382);
2. una sola regola delle pause, con la serie P (salto di riapertura tolto dopo ogni buco non riempito) per le misure
   di volatilità e gli incrementi di 1 minuto, al posto della maschera «buco > 60 minuti» (FEPY:256-274);
3. DM mascherato alla riapertura e al roll, e lisciato con la stessa Wilder del TR: DI ≤ 100 per costruzione
   (FEPY:637-673 divideva una Wilder del DM per una media semplice del TR: minus_di fino a 10 682 su NQ);
4. «atr_percentile_52w» su una finestra fissa di 6 240 righe (FEPY:970-976 la riduceva alla lunghezza del frame), e sul
   rapporto atr_pct invece che sull'ATR in prezzo, così il livello della serie aggiustata non entra nel rango;
5. il volume: nessuna scelta sull'intero campione (FEPY:984 decideva il ramo contando i volumi di tutto il frame).

E una decisione di Dennis del 12/10/2026, fuori da D3: su una finestra piatta stoch_k vale 50 e williams_r −50 (in
FEPY 100 e 0).

Le colonne che mettono insieme due serie (MACD e momentum sull'ATR) usano i rapporti adimensionali di ciascuna serie,
così il diverso livello di R e P non entra nel valore.
"""
from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from pipeline.s02_ingressi.input.serie import (Serie, dev_std_mobile, dividi, ewm_wilder, massimo_mobile, media_mobile,
                                  minimo_mobile, ritardo, s_)

COLONNE_FE = ["price_change_pct", "daily_range_pct", "high_dist_pct", "low_dist_pct", "rsi", "adx", "plus_di",
              "minus_di", "stoch_k", "stoch_d", "cci", "williams_r", "roc", "bb_percent", "bb_width_pct",
              "ma_5_dist_pct", "ma_10_dist_pct", "ma_20_dist_pct", "ma_50_dist_pct", "ma_200_dist_pct", "macd_norm",
              "macd_signal_norm", "macd_hist_norm", "vwap_dist_pct", "atr_pct", "atr_percentile_52w", "volatility",
              "volatility_shift", "momentum_atr", "price_change_atr", "volume_rel_log"]


def true_range_p(s: Serie) -> np.ndarray:
    """True range sulla serie P; alla prima riga high − low. Alla riapertura e al roll il close precedente della serie
    P coincide con l'open, quindi il true range è high − low senza bisogno di maschere."""
    _o, h, l, c = s.prezzi("P")
    cp = ritardo(c, 1)
    tr = np.fmax(h - l, np.fmax(np.abs(h - cp), np.abs(l - cp)))
    tr[0] = h[0] - l[0]
    return tr


def atr_p(s: Serie, periodo: int) -> np.ndarray:
    """Media semplice del true range su ``periodo`` righe (NaN nelle prime periodo − 1), serie P, in prezzo P."""
    return media_mobile(true_range_p(s), periodo, periodo)


def _deviazione_media(x: np.ndarray, n: int, blocco: int = 65536) -> np.ndarray:
    """Media di |x − media(x)| sulla finestra delle ultime n righe (finestra parziale all'inizio, come min_periods=1;
    FEPY:153-157). A blocchi, per non materializzare tutte le finestre insieme."""
    out = np.empty(x.size)
    for i in range(min(n - 1, x.size)):
        w = x[:i + 1]
        out[i] = np.mean(np.abs(w - np.mean(w)))
    if x.size >= n:
        W = sliding_window_view(x, n)
        for a in range(0, W.shape[0], blocco):
            blk = W[a:a + blocco]
            out[n - 1 + a:n - 1 + a + blk.shape[0]] = np.mean(np.abs(blk - blk.mean(axis=1, keepdims=True)), axis=1)
    return out


def rango_mobile(x: np.ndarray, n: int, minimo: int, blocco: int = 2048) -> np.ndarray:
    """Quota dei valori precedenti nella finestra delle ultime n righe ≤ valore attuale (semantica di FEPY:973-976:
    NaN nella finestra contano nel denominatore e non come ≤). NaN se i valori non NaN della finestra sono < minimo."""
    x = np.asarray(x, dtype=np.float64)
    N = x.size
    out = np.full(N, np.nan)
    validi = np.cumsum(np.isfinite(x))
    # finestre parziali all'inizio (lunghezza i + 1 < n)
    for i in range(min(n - 1, N)):
        conto = validi[i]
        if conto >= minimo:
            w = x[:i + 1]
            out[i] = float(np.sum(w[:-1] <= w[-1])) / max(w.size - 1, 1)
    if N >= n:
        W = sliding_window_view(x, n)
        conto = validi[n - 1:] - np.r_[0, validi[:-n]]
        for a in range(0, W.shape[0], blocco):
            b = min(a + blocco, W.shape[0])
            blk = W[a:b]
            with np.errstate(invalid="ignore"):
                quota = np.sum(blk[:, :-1] <= blk[:, -1:], axis=1) / (n - 1)
            out[n - 1 + a:n - 1 + b] = np.where(conto[a:b] >= minimo, quota, np.nan)
    return out


def volume_relativo(volume: np.ndarray, righe: int, minimo: int, tappo: float) -> np.ndarray:
    """log1p(clip(volume / mediana dei volumi > 0 delle ultime ``righe`` righe, 0, tappo)); NaN se la finestra ha meno
    di ``minimo`` volumi > 0 (FEPY:978-1003, senza il ramo deciso sull'intero campione)."""
    vnz = np.where(volume > 0, volume, np.nan)
    med = s_(vnz).rolling(righe, min_periods=minimo).median().to_numpy()
    return np.log1p(np.clip(dividi(volume, med, se_zero=np.nan), 0.0, tappo))


def calcola(s: Serie, p, chiave_orologio: np.ndarray) -> dict[str, np.ndarray]:
    """Le 31 colonne, in float64. ``p`` = nodo comune.json → input → fe; ``chiave_orologio`` non serve qui (firma
    comune alle famiglie)."""
    del chiave_orologio
    out: dict[str, np.ndarray] = {}
    _oR, hR, lR, cR = s.prezzi("R")
    _oP, hP, lP, cP = s.prezzi("P")
    c_prec_p = ritardo(cP, 1)

    # misure dentro una sola barra: prezzi grezzi (il fattore della serie si cancella)
    out["daily_range_pct"] = 100.0 * (s.h - s.l) / s.c
    out["high_dist_pct"] = 100.0 * (s.h - s.c) / s.c
    out["low_dist_pct"] = 100.0 * (s.c - s.l) / s.c

    # incrementi di 1 minuto e ATR: serie P
    atr = atr_p(s, int(p["atr"]))
    atr_pct = 100.0 * atr / cP
    out["atr_pct"] = atr_pct
    out["price_change_pct"] = 100.0 * (cP / c_prec_p - 1.0)
    out["price_change_atr"] = dividi(cP - c_prec_p, atr, se_zero=0.0)
    r1p = np.log(cP) - np.log(c_prec_p)
    out["volatility"] = dev_std_mobile(r1p, int(p["volatilita"]), int(p["volatilita"])) * np.sqrt(float(p["volatilita_annua"]))
    sma_atr = media_mobile(atr_pct, int(p["volatility_shift"]), int(p["volatility_shift"]))
    out["volatility_shift"] = dividi(atr_pct, sma_atr, se_zero=1.0)
    out["atr_percentile_52w"] = rango_mobile(atr_pct, int(p["atr_percentile_righe"]), int(p["atr_percentile_min"]))

    # RSI: incrementi di 1 minuto della serie P, EMA span 14 non Wilder (FEPY:367-382), casi limite 100/0/50
    delta = cP - c_prec_p
    with np.errstate(invalid="ignore"):
        guadagno = np.where(delta > 0, delta, 0.0)
        perdita = np.where(delta < 0, -delta, 0.0)
    span = int(p["rsi_span"])
    G = s_(guadagno).ewm(span=span, adjust=False).mean().to_numpy()
    L = s_(perdita).ewm(span=span, adjust=False).mean().to_numpy()
    rs = dividi(G, L, se_zero=np.nan)
    rsi = 100.0 - 100.0 / (1.0 + rs)
    rsi = np.where((L == 0) & (G > 0), 100.0, rsi)
    rsi = np.where((G == 0) & (L > 0), 0.0, rsi)
    rsi = np.where((G == 0) & (L == 0), 50.0, rsi)
    out["rsi"] = rsi

    # DM/DI/ADX: serie P, DM mascherato alla riapertura e al roll, Wilder su DM e TR (D3, punto 3)
    periodo = int(p["adx"])
    su = hP - ritardo(hP, 1)
    giu = ritardo(lP, 1) - lP
    with np.errstate(invalid="ignore"):
        piu = np.where((su < giu) | (su < 0), 0.0, su)
        meno = np.where((giu < su) | (giu < 0), 0.0, giu)
    salto = s.dopo_pausa | s.roll
    piu[salto] = 0.0
    meno[salto] = 0.0
    piu[0] = meno[0] = np.nan
    tr = true_range_p(s)
    tr[0] = np.nan
    W_tr = ewm_wilder(tr, periodo)
    di_piu = dividi(100.0 * ewm_wilder(piu, periodo), W_tr, se_zero=0.0)
    di_meno = dividi(100.0 * ewm_wilder(meno, periodo), W_tr, se_zero=0.0)
    dx = dividi(100.0 * np.abs(di_piu - di_meno), di_piu + di_meno, se_zero=0.0)
    out["plus_di"] = di_piu
    out["minus_di"] = di_meno
    out["adx"] = ewm_wilder(dx, periodo)

    # posizioni dentro un intervallo: serie R (FEPY:104-189), finestra parziale all'inizio come min_periods=1
    k = int(p["stoch_k"])
    LL = minimo_mobile(lR, k, 1)
    HH = massimo_mobile(hR, k, 1)
    # finestra piatta: 50 (decisione di Dennis del 12/10/2026; FEPY:123 dava 100 × il default 50, poi clip → 100)
    stoch = np.clip(dividi(100.0 * (cR - LL), HH - LL, se_zero=50.0), 0.0, 100.0)
    out["stoch_k"] = stoch
    out["stoch_d"] = media_mobile(stoch, int(p["stoch_d"]), 1)
    w = int(p["williams"])
    HHw, LLw = massimo_mobile(hR, w, 1), minimo_mobile(lR, w, 1)
    # finestra piatta: −50, coerente con stoch_k (decisione di Dennis del 12/10/2026; FEPY:184 dava 0)
    out["williams_r"] = np.clip(dividi(-100.0 * (HHw - cR), HHw - LLw, se_zero=-50.0), -100.0, 0.0)
    n_cci = int(p["cci"])
    tp = (hR + lR + cR) / 3.0
    sma_tp = media_mobile(tp, n_cci, 1)
    md = _deviazione_media(tp, n_cci)
    out["cci"] = dividi(tp - sma_tp, float(p["cci_costante"]) * md, se_zero=0.0)

    # rendimenti su più minuti: serie R, NaN dove manca la storia (niente bfill, D3 punto 1)
    out["roc"] = 100.0 * (cR / ritardo(cR, int(p["roc"])) - 1.0)
    mom_rel = (cR - ritardo(cR, int(p["momentum"]))) / cR
    out["momentum_atr"] = dividi(mom_rel, atr / cP, se_zero=0.0)

    # Bollinger: posizione sulla serie R, ampiezza sulla serie P
    nb, kb = int(p["bb"]), float(p["bb_std"])
    sma_r, sd_r = media_mobile(cR, nb, nb), dev_std_mobile(cR, nb, nb)
    larghezza_r = 2.0 * kb * sd_r
    out["bb_percent"] = dividi(cR - (sma_r - kb * sd_r), larghezza_r, se_zero=0.5)
    out["bb_width_pct"] = 100.0 * 2.0 * kb * dev_std_mobile(cP, nb, nb) / cP

    # distanze dalle medie: serie R
    for n in p["ma"]:
        out[f"ma_{int(n)}_dist_pct"] = 100.0 * (cR - media_mobile(cR, int(n), int(n))) / cR

    # MACD sulla serie R (EMA con adjust True, FEPY:468-475), normalizzato col rapporto ATR/close della serie P
    f_, l_, g_ = (int(x) for x in p["macd"])
    macd = s_(cR).ewm(span=f_).mean().to_numpy() - s_(cR).ewm(span=l_).mean().to_numpy()
    segnale = s_(macd).ewm(span=g_).mean().to_numpy()
    scala = atr / cP
    out["macd_norm"] = dividi(macd / cR, scala, se_zero=0.0)
    out["macd_signal_norm"] = dividi(segnale / cR, scala, se_zero=0.0)
    out["macd_hist_norm"] = dividi((macd - segnale) / cR, scala, se_zero=0.0)

    # VWAP della sessione (etichetta dello step 1) sulla serie R
    tp_v = tp * s.volume
    nuova = np.r_[True, s.sessione[1:] != s.sessione[:-1]]
    gruppo = np.cumsum(nuova)
    cum_pv = s_(tp_v).groupby(gruppo).cumsum().to_numpy()
    cum_v = s_(s.volume).groupby(gruppo).cumsum().to_numpy()
    vwap = dividi(cum_pv, cum_v, se_zero=np.nan)
    out["vwap_dist_pct"] = 100.0 * (cR - vwap) / cR

    out["volume_rel_log"] = volume_relativo(s.volume, int(p["volume_mediana_righe"]), int(p["volume_mediana_min"]),
                                            float(p["volume_clip"]))

    mancano = [c for c in COLONNE_FE if c not in out]
    if mancano or len(out) != len(COLONNE_FE):
        raise RuntimeError(f"colonne FE: mancano {mancano}, in più {sorted(set(out) - set(COLONNE_FE))}")
    return {c: out[c] for c in COLONNE_FE}
