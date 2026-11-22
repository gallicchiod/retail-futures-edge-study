"""Le 32 colonne nuove della base ricca (sezione 2.2 di B3_PIANO.md) e la composizione delle 59 di C1: funzioni pure di
``research/s04_quando/b_base.py`` (estratte senza modifiche, emendamento di percorso dello Stadio 4, classe E/F). Il
caricamento dei file dal disco di ricerca resta in ``b_base.py``; quello di goal_train e' in ``pipeline/s04_quando/dati.py``."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow as pa

from pipeline.s01_dati.prep.piantato import Prezzi
from pipeline.s03_etichette.congelato import b_etichette as BE
from pipeline.s03_etichette.congelato import ingressi_misura as RC
from pipeline.s04_quando.congelato import costanti as BC


NS_MIN = BC.NS_MIN

ET = ZoneInfo("America/New_York")

CT = ZoneInfo("America/Chicago")

TAPPO = 1380

COLONNE_NUOVE_FISSE = (
    "v_rv60", "v_rv30360", "u_rv30", "u_rv120", "u_rv1380", "pk_60", "pk_1380", "gk_60", "gk_1380", "rs_60", "rs_1380", "vv_1380",
    "rq_1380", "jq_1380", "s_range", "s_range_u", "v_atr1d", "s_range_prev", "yz_14s", "g_open", "c_min_to_close", "t_since_q",
    "n_q_1380", "t_since_jump")

SEGUENTI = ("sv_past30_tod20", "c_first_friday", "c_third_friday", "c_sessione_speciale")


def nomi_nuove(mercato: str, h: int) -> list[str]:
    """Le 32 colonne nuove nell'ordine della tabella 2.2 (partner del mercato, ``sv_fwd<h>_tod20``)."""
    p1, p2 = BC.PARTNER[mercato]
    return (list(COLONNE_NUOVE_FISSE) + [f"x_rv1380_{p1}", f"x_rv1380_{p2}", "sv_past30_tod20", BC.nome_sv_fwd(h), "sv_surprise",
                                         "c_first_friday", "c_third_friday", "c_sessione_speciale"])


def nomi_base_ricca(mercato: str, h: int) -> list[str]:
    """Le 59 colonne di C1: 26 di R3, ``atr60_pct``, 32 nuove."""
    return RC.colonne_base_attese(mercato) + ["atr60_pct"] + nomi_nuove(mercato, h)


@dataclass
class IngressiMinuto:
    """Quanto serve alle 32 colonne: serie P (log OHLC con ``agg_pausa``) e R (``lo``, ``lc`` del prep), sessione, scala, prezzi
    per le etichette passate, partner e calendario."""

    ts: np.ndarray                      # ns UTC, int64
    o: np.ndarray                       # serie P
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    lo_r: np.ndarray                    # serie R
    lc_r: np.ndarray
    sess: np.ndarray                    # etichetta di sessione, int64 (giorni)
    min_sess: np.ndarray
    atr60: np.ndarray                   # frazione (atr60_pct / 100)
    prezzi: Prezzi                      # serie R con contratto e roll (etichette congelate)
    partner: dict[str, tuple[np.ndarray, np.ndarray]]      # nome -> (ts, log close P)
    cal: dict                           # contenuto di cme.json
    gruppo: str
    speciale: dict[int, bool]           # sessione (giorni) -> giorno speciale


# ------------------------------------------------------------------------------------------------ utilita' (stesse operazioni di b_scala)
def roll_mean(x: np.ndarray, n: int, minimo: int) -> np.ndarray:
    return pd.Series(x).rolling(n, min_periods=minimo).mean().to_numpy()


def roll_sum(x: np.ndarray, n: int, minimo: int) -> np.ndarray:
    return pd.Series(x).rolling(n, min_periods=minimo).sum().to_numpy()


def roll_std(x: np.ndarray, n: int, minimo: int) -> np.ndarray:
    return pd.Series(x).rolling(n, min_periods=minimo).std(ddof=1).to_numpy()


def roll_max(x: np.ndarray, n: int, minimo: int) -> np.ndarray:
    return pd.Series(x).rolling(n, min_periods=minimo).max().to_numpy()


def roll_min(x: np.ndarray, n: int, minimo: int) -> np.ndarray:
    return pd.Series(x).rolling(n, min_periods=minimo).min().to_numpy()


def minuto_locale(ts_ns: np.ndarray, fuso: ZoneInfo) -> tuple[np.ndarray, np.ndarray]:
    """(minuto del giorno locale, data locale come giorni dall'epoca): zoneinfo valutata una volta per ora UTC."""
    ore, inv = np.unique(ts_ns // (60 * NS_MIN), return_inverse=True)
    off = np.array([dt.datetime.fromtimestamp(int(h) * 3600, tz=fuso).utcoffset().total_seconds() for h in ore])
    loc_s = ts_ns // 10**9 + off[inv].astype(np.int64)
    return (loc_s // 60) % 1440, loc_s // 86400


def fine_programmata(cal: dict, gruppo: str, date_sessione: np.ndarray) -> np.ndarray:
    """Fine programmata (ns UTC) di ogni sessione: ultimo istante dell'ultimo intervallo della voce speciale del gruppo, altrimenti le
    16:00 di Chicago della data di sessione (NaN se la voce speciale non ha intervalli)."""
    speciali = cal["gruppi"][gruppo]["speciali"]
    out = np.full(date_sessione.size, np.nan)
    for i, d in enumerate(date_sessione):
        g = str(d)
        if g in speciali:
            iv = speciali[g]["intervalli"]
            if not iv:
                continue
            fine = dt.datetime.fromisoformat(iv[-1][1]).replace(tzinfo=CT)
        else:
            fine = dt.datetime.combine(dt.date.fromisoformat(g), dt.time(16, 0), tzinfo=CT)
        out[i] = fine.timestamp() * 1e9
    return out


def _mercato_etichette(inp: IngressiMinuto) -> SimpleNamespace:
    """Oggetto minimo per le funzioni congelate delle etichette (``M.D.M``, ``M.D.atr60``)."""
    return SimpleNamespace(D=SimpleNamespace(M=inp.prezzi, atr60=inp.atr60))


def etichette_passate(inp: IngressiMinuto, h: int, k: float, blocco: int = 400_000) -> tuple[np.ndarray, np.ndarray]:
    """(``Q`` congelata, ``M`` congelata) valutate in ogni riga s con (h, k): NaN dove la finestra in avanti non e' valida. A blocchi
    di righe per la memoria; il risultato non dipende dal blocco."""
    M = _mercato_etichette(inp)
    n = inp.ts.size
    q = np.empty(n)
    m = np.empty(n)
    for a in range(0, n, blocco):
        r = np.arange(a, min(a + blocco, n), dtype=np.int64)
        q[a:a + r.size] = BE.calcola_q(M, r, {"h": h, "k": k})[0].y
        m[a:a + r.size] = BE.calcola_m(M, r, {"h": h})[0].y
    return q, m


def calcola32(inp: IngressiMinuto, mercato: str, h: int, k: float) -> dict[str, np.ndarray]:
    """Le 32 colonne nuove su TUTTE le righe a minuto (lunghe n), nell'ordine di ``nomi_nuove``. Valori grezzi: infiniti e NaN come
    escono dalle formule (la composizione della tabella converte gli infiniti in NaN)."""
    ts, o, hh, ll, c = inp.ts, inp.o, inp.h, inp.l, inp.c
    n = ts.size
    a1 = inp.atr60 / np.sqrt(60.0)
    out: dict[str, np.ndarray] = {}
    r1 = np.r_[np.nan, np.diff(c)]
    v_rv30 = roll_std(r1, 30, 15)
    v_rv120 = roll_std(r1, 120, 60)
    v_rv1380 = roll_std(r1, 1380, 690)
    out["v_rv60"] = roll_std(r1, 60, 30)
    out["v_rv30360"] = roll_std(r1, 30360, 15180)
    with np.errstate(all="ignore"):
        a1_ok = np.where(np.isfinite(a1) & (a1 > 0), a1, np.nan)
        out["u_rv30"] = v_rv30 / a1_ok
        out["u_rv120"] = v_rv120 / a1_ok
        out["u_rv1380"] = v_rv1380 / a1_ok
    hl = hh - ll
    pk = hl ** 2 / (4 * np.log(2))
    gk = 0.5 * hl ** 2 - (2 * np.log(2) - 1) * (c - o) ** 2
    rs = (hh - c) * (hh - o) + (ll - c) * (ll - o)
    with np.errstate(all="ignore"):
        for nome, x in (("pk", pk), ("gk", gk), ("rs", rs)):
            for w in (60, 1380):
                mm = roll_mean(x, w, w // 2)
                out[f"{nome}_{w}"] = np.where(mm >= 0, np.sqrt(np.maximum(mm, 0)), np.nan)
        out["vv_1380"] = roll_std(np.log(out["v_rv60"]), 1380, 690)
        out["rq_1380"] = np.log((1380 / 3) * roll_sum(r1 ** 4, 1380, 690))
        bv = (np.pi / 2) * roll_sum(np.abs(r1) * np.abs(np.r_[np.nan, r1[:-1]]), 1380, 690)
        rv2 = roll_sum(r1 ** 2, 1380, 690)
        out["jq_1380"] = np.clip(1 - bv / rv2, 0, 1)
    # ---- sessione
    sess = inp.sess
    nuova = np.r_[True, sess[1:] != sess[:-1]]
    inizi = np.flatnonzero(nuova)
    fini = np.r_[inizi[1:] - 1, n - 1]
    gruppo = np.cumsum(nuova) - 1
    sess_range = np.array([hh[a:b + 1].max() - ll[a:b + 1].min() for a, b in zip(inizi, fini)])
    sess_o, sess_c = o[inizi], c[fini]
    sess_h = np.array([hh[a:b + 1].max() for a, b in zip(inizi, fini)])
    sess_l = np.array([ll[a:b + 1].min() for a, b in zip(inizi, fini)])
    cummax = pd.Series(hh).groupby(gruppo).cummax().to_numpy()
    cummin = pd.Series(ll).groupby(gruppo).cummin().to_numpy()
    out["s_range"] = cummax - cummin
    with np.errstate(all="ignore"):
        out["s_range_u"] = out["s_range"] / (a1_ok * np.sqrt(inp.min_sess + 1))
        v_atr1d_s = pd.Series(sess_range).shift(1).rolling(14, min_periods=14).mean().to_numpy()
        out["v_atr1d"] = v_atr1d_s[gruppo]
        prev_range = np.r_[np.nan, sess_range[:-1]]
        out["s_range_prev"] = (prev_range / v_atr1d_s)[gruppo]
    sess_o_r, sess_c_r = inp.lo_r[inizi], inp.lc_r[fini]
    ret_o = np.r_[np.nan, sess_o_r[1:] - sess_c_r[:-1]]
    ret_c = sess_c - sess_o
    rs_s = (sess_h - sess_c) * (sess_h - sess_o) + (sess_l - sess_c) * (sess_l - sess_o)
    kyz = 0.34 / (1.34 + 15 / 13)
    var_o = pd.Series(ret_o).shift(1).rolling(14, min_periods=14).var(ddof=1).to_numpy()
    var_c = pd.Series(ret_c).shift(1).rolling(14, min_periods=14).var(ddof=1).to_numpy()
    rs_m = pd.Series(rs_s).shift(1).rolling(14, min_periods=14).mean().to_numpy()
    with np.errstate(all="ignore"):
        yz = var_o + kyz * var_c + (1 - kyz) * rs_m
        out["yz_14s"] = np.where(yz >= 0, np.sqrt(np.maximum(yz, 0)), np.nan)[gruppo]
        gap = np.abs(np.r_[np.nan, sess_o_r[1:] - sess_c_r[:-1]]) / np.r_[np.nan, a1[fini[:-1]]]
        out["g_open"] = gap[gruppo]
    sess_date = np.unique(sess).astype("datetime64[D]")
    fine_prog = fine_programmata(inp.cal, inp.gruppo, sess_date)
    out["c_min_to_close"] = (fine_prog[gruppo] - (ts + NS_MIN)) / NS_MIN
    out["c_sessione_speciale"] = np.array([float(inp.speciale.get(int(s), False)) for s in np.unique(sess)])[gruppo]
    # ---- eventi dell'etichetta sul passato, con le funzioni congelate
    yq, ym = etichette_passate(inp, h, k)
    ev = yq == 1                                                     # NaN -> falso
    chiuso = np.r_[np.zeros(h, bool), ev[:-h]]                        # chiuso[t] = Q_past[t - h]
    idx_ev = np.where(chiuso, np.arange(n), -1)
    ultimo = np.maximum.accumulate(idx_ev)
    tsq = np.where(ultimo >= 0, np.arange(n) - ultimo + h, TAPPO).astype(float)
    out["t_since_q"] = np.minimum(tsq, TAPPO)
    out["n_q_1380"] = roll_sum(chiuso.astype(float), TAPPO - h, TAPPO - h) / (TAPPO - h)
    # ---- salti
    bv120 = (np.pi / 2) * roll_sum(np.abs(r1) * np.abs(np.r_[np.nan, r1[:-1]]), 120, 120)
    with np.errstate(all="ignore"):
        sig_loc = np.sqrt(bv120 / 120)
        salto = np.abs(r1) >= 4 * sig_loc
    uj = np.maximum.accumulate(np.where(salto, np.arange(n), -1))
    out["t_since_jump"] = np.minimum(np.where(uj >= 0, np.arange(n) - uj, TAPPO), TAPPO).astype(float)
    # ---- partner
    for p in BC.PARTNER[mercato]:
        tsp, cp = inp.partner[p]
        rvp = roll_std(np.r_[np.nan, np.diff(cp)], 1380, 690)
        pos = np.searchsorted(tsp, ts, side="right") - 1
        ok = (pos >= 0) & ((ts - tsp[np.maximum(pos, 0)]) <= 60 * NS_MIN)
        out[f"x_rv1380_{p}"] = np.where(ok, rvp[np.maximum(pos, 0)], np.nan)
    # ---- stagionalita' sul passato: 20 occorrenze precedenti dello stesso minuto ET sulle righe di griglia
    mod_et, _ = minuto_locale(ts, ET)
    with np.errstate(all="ignore"):
        past30 = np.log(roll_max(hh, 30, 30) - roll_min(ll, 30, 30))
        fwd = np.log(ym)
    g = np.flatnonzero(((ts // NS_MIN) % 60) % 15 == 0)
    df = pd.DataFrame({"k": mod_et[g], "p": past30[g], "f": fwd[g]})
    sv_p = df.groupby("k")["p"].transform(lambda x: x.shift(1).rolling(20, min_periods=5).mean()).to_numpy()
    sv_f = df.groupby("k")["f"].transform(lambda x: x.shift(1).rolling(20, min_periods=5).mean()).to_numpy()
    full_p = np.full(n, np.nan)
    full_p[g] = sv_p
    full_f = np.full(n, np.nan)
    full_f[g] = sv_f
    out["sv_past30_tod20"] = full_p
    out[BC.nome_sv_fwd(h)] = full_f
    out["sv_surprise"] = past30 - full_p
    # ---- calendario deterministico (data ET della riga)
    _, giorno_et = minuto_locale(ts, ET)
    date_et = giorno_et.astype("datetime64[D]")
    dow = (giorno_et + 3) % 7
    dom = (date_et - date_et.astype("datetime64[M]")).astype(int) + 1
    out["c_first_friday"] = ((dow == 4) & (dom <= 7)).astype(float)
    out["c_third_friday"] = ((dow == 4) & (dom >= 15) & (dom <= 21)).astype(float)
    ordine = nomi_nuove(mercato, h)
    if set(out) != set(ordine) or len(out) != 32:
        raise BC.Bloccata(f"K7: le colonne calcolate non sono le 32 dichiarate: {sorted(set(out) ^ set(ordine))}")
    return {c_: out[c_] for c_ in ordine}


def righe_griglia_minuto(ts: np.ndarray) -> np.ndarray:
    """Righe a minuto con minuto UTC multiplo di 15 (la griglia delle decisioni; ``famiglie.righe_griglia`` ne prende il sottoinsieme
    presente nella tavola)."""
    return np.flatnonzero(((ts // NS_MIN) % 60) % 15 == 0)


def compone_base(base26: np.ndarray, atr60: np.ndarray, nuove: dict[str, np.ndarray], righe: np.ndarray, colonne: list[str]) -> np.ndarray:
    """Matrice (n_righe, 59) float32: le 26 colonne di R3 (alle righe di decisione), ``atr60_pct`` (= 100 x atr60), le 32 nuove alle
    ``righe`` a minuto. Infiniti -> NaN (nota di scelta: HGB tratta i NaN come mancanti)."""
    cols = [base26.astype(np.float64), (100.0 * atr60[righe])[:, None]] + [nuove[c][righe][:, None] for c in colonne[27:]]
    X = np.concatenate(cols, axis=1)
    X = np.where(np.isfinite(X), X, np.nan).astype(np.float32)
    if X.shape[1] != BC.N_BASE_RICCA:
        raise BC.Bloccata(f"K7: base ricca con {X.shape[1]} colonne, attese {BC.N_BASE_RICCA}")
    return X


def tabella_base(righe_dec: np.ndarray, ts: np.ndarray, X59: np.ndarray, colonne: list[str]) -> pa.Table:
    """Tabella ``base/<mercato>.parquet``: ``riga``, ``ts``, le 59 colonne float32."""
    cols = {"riga": righe_dec.astype(np.int64), "ts": ts.astype(np.int64)}
    cols.update({c: X59[:, j] for j, c in enumerate(colonne)})
    return pa.table(cols)
