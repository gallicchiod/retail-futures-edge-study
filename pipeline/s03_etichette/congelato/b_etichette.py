"""Le 25 etichette nuove della fase B (B_PIANO §3.3), versione vettoriale. Decisione al close della riga t, ingresso a
``lo[t+1]``, unita' (emendamento 2, sezione 1) ``a1[t] = atr60[t]/sqrt(60)``, ``U_h = a1[t]*sqrt(h)``. Per ogni etichetta si restituisce un ``Esiti`` (etichetta e uscita gemella) e
le colonne di coerenza/uscite in ``extra`` (nessuna uscita usa un prezzo di riga <= t)."""
from __future__ import annotations

import numpy as np

from pipeline.s03_etichette.congelato import catalogo_b2 as BC
from pipeline.s03_etichette.congelato import barriere as FM
from pipeline.s03_etichette.congelato import famiglie as FA
from pipeline.s03_etichette.congelato.esiti import Esiti
from pipeline.s03_etichette.congelato.famiglie import Cfg

TOL = 1e-9
L_TS = (15, 30, 45, 60, 75, 90, 105, 120)
T_MAX_E1C = 480
RITARDO_MAX_MIN = 4
N_ZZ = 30


# ------------------------------------------------------------------------------------------------ utilita'
def a_uno(M, r: np.ndarray) -> np.ndarray:
    """Unita' di B2: ATR per minuto a1 = atr60 / sqrt(60) (atr60 e' l'ATR orario; emendamento 2, sezione 1)."""
    return M.D.atr60[r] / np.sqrt(60.0)


def u_h(M, r: np.ndarray, h: int) -> np.ndarray:
    """Unita' di volatilita' all'orizzonte h: U_h = a1[t]*sqrt(h) = atr60[t]*sqrt(h/60)."""
    return a_uno(M, r) * np.sqrt(h)


def fine_corsa(M) -> np.ndarray:
    """Per ogni riga, l'ultima riga della stessa sessione e dello stesso tratto senza roll."""
    s = M.D.sessione
    n = s.size
    cambi = np.flatnonzero(s[1:] != s[:-1]) + 1
    inizi = np.r_[0, cambi]
    fini = np.r_[cambi, n] - 1
    if np.unique(s).size != inizi.size:
        raise RuntimeError("sessioni non contigue")
    fine_sess = np.repeat(fini, np.diff(np.r_[inizi, n]))
    rolls = np.flatnonzero(M.D.M.roll)
    if rolls.size:
        k = np.searchsorted(rolls, np.arange(n), side="right")
        prossimo = np.where(k < rolls.size, rolls[np.minimum(k, rolls.size - 1)], n)
    else:
        prossimo = np.full(n, n)
    return np.minimum(fine_sess, prossimo - 1)


def finestra_variabile(M, r: np.ndarray, T: np.ndarray) -> np.ndarray:
    """Finestra di T[i] righe dopo r[i] valida (come ``finestra_valida``, con T per riga)."""
    P = M.D.M
    n = P.ts.size
    ok = (r >= 0) & (T >= 1) & (r + T < n)
    e = np.where(ok, r + T, 0)
    s = np.where(ok, r, 0)
    ok &= (P.ts[e] - P.ts[s]) == T * BC.NS_MIN
    ok &= P.contratto[e] == P.contratto[s]
    cr = M.cumroll()
    ok &= (cr[e + 1] - cr[s + 1]) == 0
    return ok


def _oco(M, r, tp, h):
    """Uscita gemella a due barriere simmetriche e ± tp con tempo h: (Lp, Lm, Up, Um)."""
    uno = np.ones(r.size)
    return FA._barriere(M, r, uno, -uno, tp, tp, h)


def _toccata(L: np.ndarray, tp: np.ndarray) -> np.ndarray:
    """1 se l'uscita a barriere e' uscita da una barriera (|lordo| >= tp), 0 se a tempo; NaN se non valida."""
    return np.where(np.isfinite(L), (np.abs(L) >= tp * (1 - TOL)).astype(float), np.nan)


def conc_classi(y: np.ndarray, Lp: np.ndarray, Lm: np.ndarray):
    """(concordanza per riga, uscita implicita +-1) per etichette +-1: lordo > 0 nel verso dell'etichetta."""
    with np.errstate(invalid="ignore"):
        conc = np.where(y == 1, (Lp > 0).astype(float), np.where(y == -1, (Lm > 0).astype(float), np.nan))
        conc = np.where(np.isfinite(Lp) & np.isfinite(Lm), conc, np.nan)
        d = Lp - Lm
        impl = np.where(np.isfinite(d) & (d != 0), np.sign(d), np.nan)
    return conc, impl


def conc_binaria(y: np.ndarray, impl: np.ndarray):
    """Concordanza di un'etichetta 0/1 con l'indicatore 0/1 dell'uscita gemella."""
    with np.errstate(invalid="ignore"):
        conc = np.where(np.isfinite(y) & np.isfinite(impl), (y == impl).astype(float), np.nan)
    return conc, impl


# ------------------------------------------------------------------------------------------------ Q, V, M (E7)
def calcola_q(M, r: np.ndarray, par: dict):
    h, k = par["h"], par["k"]
    hi, lo, e = FA._estremi(M, r, h)
    ok = FA.avanti(M, r, h)
    U = u_h(M, r, h)
    y = np.full(r.size, np.nan)
    y[ok] = (np.maximum(hi[ok] - e[ok], e[ok] - lo[ok]) >= k * U[ok]).astype(float)
    Lp, Lm, Up, Um = _oco(M, r, k * U, h)
    E = FA._pacchetto(r, y, np.ones(r.size), np.zeros(r.size), (Lp, Lm, Up, Um))
    conc, impl = conc_binaria(y, _toccata(Lp, k * U))
    return E, {"conc": conc, "impl": impl}


def calcola_v(M, r: np.ndarray, par: dict):
    h, k = par["h"], par["k"]
    ok = FA.avanti(M, r, h)
    U = u_h(M, r, h)
    y = np.full(r.size, np.nan)
    rr = r[ok]
    e = M.D.M.lo[rr + 1]
    k_su, k_giu = FM._primi_tocchi(M.D, rr, e + k * U[ok], e - k * U[ok], h)
    prima = FM._prima(k_su, k_giu)
    y[ok] = np.where(prima == 0, np.nan, prima)
    Lp, Lm, Up, Um = _oco(M, r, k * U, h)
    E = FA._pacchetto(r, y, np.ones(r.size), np.zeros(r.size), (Lp, Lm, Up, Um))
    conc, impl = conc_classi(y, Lp, Lm)
    return E, {"conc": conc, "impl": impl}


def conteggi_q(M, r: np.ndarray, par: dict) -> dict:
    """Doppi tocchi (due barriere nella stessa barra) e salti (apertura oltre la barriera) per Q/V."""
    h, k = par["h"], par["k"]
    ok = FA.avanti(M, r, h)
    rr = r[ok]
    U = u_h(M, rr, h)
    e = M.D.M.lo[rr + 1]
    k_su, k_giu = FM._primi_tocchi(M.D, rr, e + k * U, e - k * U, h)
    doppi = (k_su > 0) & (k_su == k_giu)
    j_su = rr + np.where(k_su > 0, k_su, 1)
    j_giu = rr + np.where(k_giu > 0, k_giu, 1)
    salto_su = (k_su > 0) & (M.D.M.lo[j_su] >= e + k * U)
    salto_giu = (k_giu > 0) & (M.D.M.lo[j_giu] <= e - k * U)
    return {"righe_valide": int(ok.sum()), "toccata_su": int((k_su > 0).sum()), "toccata_giu": int((k_giu > 0).sum()),
            "doppi_tocchi": int(doppi.sum()), "salti_su": int(salto_su.sum()), "salti_giu": int(salto_giu.sum())}


def calcola_m(M, r: np.ndarray, par: dict):
    h = par["h"]
    hi, lo, e = FA._estremi(M, r, h)
    ok = FA.avanti(M, r, h)
    a = a_uno(M, r)
    y = np.full(r.size, np.nan)
    y[ok] = np.maximum(hi[ok] - e[ok], e[ok] - lo[ok]) / a[ok]
    tp = 0.75 * u_h(M, r, h)
    Lp, Lm, Up, Um = _oco(M, r, tp, h)
    # escursione massima realizzata nel verso dell'esito: verso = prima barriera toccata, altrimenti segno di lc[t+h]-e
    esito = np.full(r.size, np.nan)
    rr = r[ok]
    k_su, k_giu = FM._primi_tocchi(M.D, rr, e[ok] + tp[ok], e[ok] - tp[ok], h)
    prima = FM._prima(k_su, k_giu)
    fine = np.sign(M.D.M.lc[rr + h] - e[ok])
    verso = np.where(prima != 0, prima, fine)
    exc = np.where(verso > 0, hi[ok] - e[ok], e[ok] - lo[ok]) / a[ok]
    esito[ok] = np.where(verso != 0, exc, np.nan)
    E = FA._pacchetto(r, y, np.ones(r.size), np.zeros(r.size), (Lp, Lm, Up, Um))
    return E, {"esito": esito}


# ------------------------------------------------------------------------------------------------ E1c
def inseguimento_var(M, r: np.ndarray, T: np.ndarray, x: float, lato: np.ndarray):
    """Uscita a inseguimento con orizzonte T per riga e soglia x*atr60[j] sulla riga j del close: lungo,
    M_j = max(e, lc[t+1..j]); la prima j in [t+1, t+T-1] con lc[j] <= M_j - x*atr60[j] esce all'open di j+1; altrimenti al close
    di t+T. Il corto e' simmetrico. ``x`` e' l'argomento effettivo x_eff = x_nominale/sqrt(60) (soglia = x_nominale*a1).
    Restituisce (lordo, riga d'uscita)."""
    P = M.D.M
    atr = M.D.atr60
    ok = finestra_variabile(M, r, T) & np.isfinite(atr[r]) & (atr[r] > 0) & (T >= 2)
    out = np.full(r.size, np.nan)
    usc = np.full(r.size, -1, np.int64)
    rr, TT, ll = r[ok], T[ok], lato[ok]
    e = P.lo[rr + 1]
    ext = e.copy()
    fatto = np.zeros(rr.size, bool)
    uscita = rr + TT
    prezzo = P.lc[rr + TT].copy()
    for k in range(1, int(TT.max()) if TT.size else 1):
        attivo = k < TT
        j = np.where(attivo, rr + k, rr)
        cl = P.lc[j]
        ext = np.where(attivo, np.where(ll > 0, np.maximum(ext, cl), np.minimum(ext, cl)), ext)
        with np.errstate(invalid="ignore"):
            hit = attivo & ~fatto & np.where(ll > 0, cl <= ext - x * atr[j], cl >= ext + x * atr[j])
        j1 = j + 1
        prezzo[hit] = P.lo[j1[hit]]
        uscita[hit] = j1[hit]
        fatto |= hit
    out[ok] = ll * (prezzo - e)
    usc[ok] = uscita
    return out, usc


def eventi_e1c(M, x: float):
    """Eventi di conferma dello zigzag (B_PIANO §3.3, E1c): riga di decisione j* = prima riga della tavola >= conferma,
    verso d, overshoot omega, fine dell'etichetta, censura. Restituisce un dizionario di array, un elemento per evento."""
    m, c, tipo = FA.pivot_zz(M, BC.x_eff(x))
    tab, P = M.riga, M.D.M
    lc, atr = P.lc, M.D.atr60
    fine = fine_corsa(M)
    cr = M.cumroll()
    nc = c.size
    pos = np.searchsorted(tab, c, side="left")
    ok0 = pos < tab.size
    j = tab[np.where(ok0, pos, 0)]
    valido = (ok0 & (M.D.sessione[j] == M.D.sessione[c]) & ((cr[j + 1] - cr[c + 1]) == 0)
              & ((P.ts[j] - P.ts[c]) <= RITARDO_MAX_MIN * BC.NS_MIN) & np.isfinite(atr[j]) & (atr[j] > 0))
    n_dup = 0
    idx = np.flatnonzero(valido)
    _, prima_occ = np.unique(j[idx], return_index=True)
    tenere = np.zeros(nc, bool)
    tenere[idx[prima_occ]] = True
    n_dup = int(valido.sum() - tenere.sum())
    sel = np.flatnonzero(tenere)
    d = (-tipo[sel]).astype(np.int8)
    js, cs = j[sel], c[sel]
    ha_next = sel + 1 < nc
    nxt = np.minimum(sel + 1, nc - 1)
    unc = ha_next & (c[nxt] <= fine[js]) & (tipo[nxt] == -tipo[sel])
    estremo = np.where(unc, lc[m[nxt]], np.nan)
    t1 = np.where(unc, c[nxt], fine[js]).astype(np.int64)
    for i in np.flatnonzero(~unc):
        seg = lc[js[i]:fine[js[i]] + 1]
        estremo[i] = seg.max() if d[i] > 0 else seg.min()
    omega = d * (estremo - lc[js])
    a = atr[js]
    scaduto = unc & (c[nxt] <= js)
    return {"riga": js.astype(np.int64), "c": cs.astype(np.int64), "d": d, "omega": omega, "atr": a, "t1": t1,
            "censurato": ~unc, "scaduto": scaduto, "duplicati": n_dup, "pivot_confermati": int(nc),
            "senza_riga": int(nc - valido.sum())}


def calcola_o(M, par: dict, continua: bool):
    x = par["x"]
    ev = eventi_e1c(M, x)
    r, d = ev["riga"], ev["d"]
    fine = fine_corsa(M)
    T = np.minimum(T_MAX_E1C, fine[r] - r).astype(np.int64)
    xe = BC.x_eff(x)
    Lp, Up = inseguimento_var(M, r, T, xe, d.astype(float))
    Lm, Um = inseguimento_var(M, r, T, xe, -d.astype(float))
    valida = np.isfinite(Lp) & np.isfinite(ev["omega"])
    om = np.where(valida, ev["omega"], np.nan)
    if continua:
        y = om / ev["atr"]                      # omega / U_60 = omega / (a1*sqrt(60)) = omega / atr60
        esito = np.where(np.isfinite(y), Lp, np.nan)
        extra = {"esito": esito}
    else:
        y = np.where(np.isfinite(om), (om >= xe * ev["atr"]).astype(float), np.nan)
        impl = np.where(np.isfinite(Lp), (Lp > 0).astype(float), np.nan)
        conc, impl = conc_binaria(y, impl)
        extra = {"conc": conc, "impl": impl}
    extra.update({"omega": ev["omega"], "t1": ev["t1"], "censurato": ev["censurato"], "scaduto": ev["scaduto"],
                  "c_conferma": ev["c"], "T": T})
    E = FA._pacchetto(r, y, d, np.ones(r.size), (Lp, Lm, Up, Um))
    stat = {"eventi": int(r.size), "pivot_confermati": ev["pivot_confermati"], "duplicati_scartati": ev["duplicati"],
            "senza_riga_valida": ev["senza_riga"], "censurati": int(ev["censurato"].sum()),
            "scaduti": int(ev["scaduto"].sum()), "omega_negativi": int((ev["omega"] < 0).sum()),
            "etichette_valide": int(np.isfinite(y).sum())}
    return E, extra, stat


# ------------------------------------------------------------------------------------------------ Z (E2c)
def calcola_z(M, r: np.ndarray, x_fold: dict, N: int = N_ZZ):
    """Z_dir (3 classi) e Z_within (binaria) con soglia x per piega: ``x_fold[f]`` e' la x della piega f o None (piega non
    misurabile: etichetta tutta NaN). Restituisce (E_dir, extra_dir, E_within, extra_within)."""
    ok_d = FA.avanti(M, r, N + 120) & FA.indietro(M, r, N)
    ok_w = FA.avanti(M, r, N + 120)
    nan = np.full(r.size, np.nan)
    yd, yw = {}, {}
    ex_d: dict = {}
    ex_w: dict = {}
    a = M.D.atr60[r]
    for f, x in x_fold.items():
        if x is None:
            yd[f], yw[f] = nan.copy(), nan.copy()
            for ex in (ex_d, ex_w):
                for k_ in ("Lp", "Lm"):
                    ex[f"{k_}_f{f}"] = nan.copy()
                for k_ in ("Up", "Um"):
                    ex[f"{k_}_f{f}"] = np.full(r.size, -1, np.int64)
                ex[f"conc_f{f}"] = nan.copy()
                ex[f"impl_f{f}"] = nan.copy()
            continue
        xe = BC.x_eff(x)
        m, c, tipo = FA.pivot_zz(M, xe)
        if m.size > 1 and not (np.all(np.diff(m) > 0) and np.all(np.diff(c) > 0)):
            raise RuntimeError("pivot non monotoni")
        yd[f] = np.where(ok_d, FA.etichetta_zz(r, m, c, tipo, N), np.nan)
        if m.size:
            lo_ = np.searchsorted(m, r, side="right")
            hi_ = np.searchsorted(m, r + N, side="right")
            esiste = (lo_ < hi_) & (c[np.minimum(lo_, m.size - 1)] <= r + N + 120)
        else:
            esiste = np.zeros(r.size, bool)
        yw[f] = np.where(ok_w, esiste.astype(float), np.nan)
        Lp, Up = FA.inseguimento(M, r, xe, 1.0)
        Lm, Um = FA.inseguimento(M, r, xe, -1.0)
        ex_d[f"Lp_f{f}"], ex_d[f"Lm_f{f}"], ex_d[f"Up_f{f}"], ex_d[f"Um_f{f}"] = Lp, Lm, Up, Um
        conc, impl = conc_classi(yd[f], Lp, Lm)
        ex_d[f"conc_f{f}"], ex_d[f"impl_f{f}"] = conc, impl
        tp = xe * a                              # = x * a1
        Lp2, Lm2, Up2, Um2 = _oco(M, r, tp, N)
        ex_w[f"Lp_f{f}"], ex_w[f"Lm_f{f}"], ex_w[f"Up_f{f}"], ex_w[f"Um_f{f}"] = Lp2, Lm2, Up2, Um2
        conc, impl = conc_binaria(yw[f], _toccata(Lp2, tp))
        ex_w[f"conc_f{f}"], ex_w[f"impl_f{f}"] = conc, impl
    vuoti = (np.full(r.size, np.nan), np.full(r.size, np.nan), np.full(r.size, -1, np.int64),
             np.full(r.size, -1, np.int64))
    Ed = FA._pacchetto(r, nan.copy(), np.ones(r.size), np.zeros(r.size), vuoti)
    Ed.y_pieghe = yd
    Ew = FA._pacchetto(r, nan.copy(), np.ones(r.size), np.zeros(r.size), vuoti)
    Ew.y_pieghe = yw
    return Ed, ex_d, Ew, ex_w


# ------------------------------------------------------------------------------------------------ TS (E5)
def calcola_ts(M, r: np.ndarray, par: dict):
    Lmax = par["Lmax"]
    ok = FA.avanti(M, r, Lmax)
    rr = r[ok]
    lc = M.D.M.lc
    base = lc[rr]
    S1 = np.zeros(rr.size)
    S2 = np.zeros(rr.size)
    S3 = np.zeros(rr.size)
    best = np.full(rr.size, -1.0)
    segno = np.zeros(rr.size)
    for i in range(0, Lmax + 1):
        yv = lc[rr + i] - base
        S1 += yv
        S2 += i * yv
        S3 += yv * yv
        if i in L_TS:
            n = i + 1
            sxx = i * (i + 1) * (i + 2) / 12.0
            sxy = S2 - (i / 2.0) * S1
            beta = sxy / sxx
            sse = (S3 - S1 * S1 / n) - beta * sxy
            with np.errstate(divide="ignore", invalid="ignore"):
                se = np.sqrt(np.maximum(sse, 0.0) / (n - 2) / sxx)
                t = np.where(se > 0, beta / se, np.where(beta != 0, np.sign(beta) * np.inf, 0.0))
            at = np.abs(t)
            mig = at > best
            best = np.where(mig, at, best)
            segno = np.where(mig, np.sign(t), segno)
    y = np.full(r.size, np.nan)
    y[ok] = np.where(segno == 0, np.nan, segno)
    Lp, Up = FA.SO.a_tempo(M.D, r, FA._lati(r.size, 1.0), Lmax)
    Lm, Um = FA.SO.a_tempo(M.D, r, FA._lati(r.size, -1.0), Lmax)
    E = FA._pacchetto(r, y, np.ones(r.size), np.zeros(r.size), (Lp, Lm, Up, Um))
    with np.errstate(invalid="ignore"):
        impl = np.where(np.isfinite(Lp) & (Lp != 0), np.sign(Lp), np.nan)
        conc = np.where(np.isfinite(y) & np.isfinite(impl), (y == impl).astype(float), np.nan)
    return E, {"conc": conc, "impl": impl}


# ------------------------------------------------------------------------------------------------ Z_h (E6)
def calcola_zh(M, r: np.ndarray, par: dict):
    h = par["h"]
    ok = FA.avanti(M, r, h)
    e = M.D.M.lo[np.where(ok, r + 1, 0)]
    U = u_h(M, r, h)
    y = np.full(r.size, np.nan)
    y[ok] = (M.D.M.lc[r[ok] + h] - e[ok]) / U[ok]
    Lp, Lm, Up, Um = FA._tempo(M, r, h)
    E = FA._pacchetto(r, y, np.ones(r.size), np.zeros(r.size), (Lp, Lm, Up, Um))
    return E, {"esito": np.where(np.isfinite(y), Lp, np.nan)}


def calcola_b2(M, cfg: Cfg, x_fold: dict | None = None):
    """Etichette di una configurazione B2: (E, extra, statistiche). Per Z_dir/Z_within servono le x per piega."""
    r = FA.righe_griglia(M)
    f, p = cfg.fam, cfg.par
    if f == "Q":
        E, ex = calcola_q(M, r, p)
        return E, ex, conteggi_q(M, r, p)
    if f == "V":
        E, ex = calcola_v(M, r, p)
        return E, ex, conteggi_q(M, r, p)
    if f == "M":
        E, ex = calcola_m(M, r, p)
        return E, ex, {}
    if f == "OB":
        return calcola_o(M, p, False)
    if f == "OC":
        return calcola_o(M, p, True)
    if f == "TS":
        E, ex = calcola_ts(M, r, p)
        return E, ex, {}
    if f == "ZH":
        E, ex = calcola_zh(M, r, p)
        return E, ex, {}
    raise ValueError(f"{cfg.nome}: Z_dir e Z_within si calcolano insieme con calcola_z")
