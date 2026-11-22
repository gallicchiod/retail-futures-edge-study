"""Catalogo delle 50 configurazioni singole (FASE0_PROGETTO §2) e calcolo vettoriale di etichette ed esiti.

Convenzioni (§0.3-0.5): decisione al close della riga t, ingresso a lo[t+1]; finestre in avanti valide solo con
``finestra_valida``; ogni etichetta richiede atr60[t] finito e > 0; uscite a tempo, a barriera (stop se due barriere nella
stessa barra) e a inseguimento (condizione sul close di j, uscita all'open di j+1)."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from pipeline.s03_etichette.congelato import barriere as FM
from pipeline.s03_etichette.congelato import soldi as SO
from pipeline.s01_dati.prep.colonne import finestra_valida
from pipeline.s03_etichette.congelato import zigzag as T
from pipeline.s03_etichette.congelato.esiti import Esiti

NS_MIN = 60_000_000_000
PASSO_GRIGLIA = 15
RIFRATTARIO_MIN = 15
ORIZZONTE_INSEGUIMENTO = 120


@dataclass(frozen=True)
class Cfg:
    """Una configurazione: id, numero c (semi), famiglia, tipo (B binario, O tre classi ordinate, N nominali, C continuo),
    parametri, se e' a eventi e come si decide il verso (modello, statico, evento)."""

    nome: str
    c: int
    fam: str
    tipo: str
    par: dict = field(default_factory=dict)
    eventi: bool = False
    verso: str = "modello"


def catalogo() -> list[Cfg]:
    """Le 50 configurazioni singole nell'ordine del §2.4."""
    L: list[Cfg] = []

    def aggiungi(nome, fam, tipo, par, eventi=False, verso="modello"):
        L.append(Cfg(nome, len(L) + 1, fam, tipo, par, eventi, verso))
    for x in (1, 2, 3):
        for N in (15, 30):
            aggiungi(f"ZZ_x{x}_N{N}", "ZZ", "O", {"x": x, "N": N})
    for u in (1, 2):
        for H in (30, 60, 120):
            aggiungi(f"TB_u{u}_H{H}", "TB", "O", {"u": u, "H": H})
    for h in (30, 60, 120):
        aggiungi(f"MM_h{h}", "MM", "C", {"h": h})
    for k, h in ((1, 30), (1, 60), (2, 30), (2, 60)):
        aggiungi(f"MG_k{k}_h{h}", "MG", "B", {"k": k, "h": h}, verso="statico")
    for h in (60, 120):
        aggiungi(f"MQ_h{h}", "MQ", "C", {"h": h}, verso="statico")
    for nome, h in (("EXF", 60), ("EXF", 120), ("EXA", 60), ("EXA", 120)):
        aggiungi(f"{nome}_h{h}", nome, "C", {"h": h}, verso="statico")
    aggiungi("LS_fisso", "LS", "N", {"modo": "fisso"})
    aggiungi("LS_sweep", "LS", "N", {"modo": "sweep"})
    for h in (30, 60, 120):
        aggiungi(f"RVF_h{h}", "RVF", "C", {"h": h})
    for N, u in ((30, 1), (30, 2), (60, 1), (60, 2)):
        aggiungi(f"MR_N{N}_u{u}", "MR", "B", {"N": N, "u": u}, eventi=True, verso="evento")
    for lato, d in (("su", 1), ("su", 2), ("giu", 1), ("giu", 2)):
        aggiungi(f"TT{lato}_d{d}", "TT", "C", {"lato": lato, "d": d}, verso="statico")
    for k, h, c in ((1, 60, 1), (1.5, 60, 1), (1, 120, 2), (1.5, 120, 2)):
        aggiungi(f"FP_k{k:g}_h{h}_c{c}", "FP", "O", {"k": k, "h": h, "c": c}, eventi=True)
    for g, h in ((1, 15), (1, 60), (2, 15), (2, 60)):
        aggiungi(f"RV_g{g}_h{h}", "RV", "B", {"g": g, "h": h}, eventi=True, verso="evento")
    for lato, p, h in (("L", 1, 60), ("L", 2, 120), ("S", 1, 60), ("S", 2, 120)):
        aggiungi(f"EA{lato}_p{p}_h{h}", "EA", "B", {"lato": lato, "p": p, "h": h}, verso="statico")
    assert len(L) == 50
    return L


def per_nome() -> dict[str, Cfg]:
    return {c.nome: c for c in catalogo()}


# ------------------------------------------------------------------------------------------------ finestre
def avanti(M, r: np.ndarray, h: int) -> np.ndarray:
    """Finestra in avanti di h righe valida e atr60[t] finito > 0."""
    D = M.D
    ok = finestra_valida(D.M.ts, D.M.contratto, D.M.roll, r, h)
    s = np.where(ok, r, 0)
    return ok & np.isfinite(D.atr60[s]) & (D.atr60[s] > 0)


def indietro(M, r: np.ndarray, k: int) -> np.ndarray:
    """ts[t] - ts[t-k] = k minuti e nessun roll in (t-k, t]."""
    a = r - k
    aa = np.maximum(a, 0)
    cr = M.cumroll()
    return (a >= 0) & ((M.D.M.ts[r] - M.D.M.ts[aa]) == k * NS_MIN) & ((cr[r + 1] - cr[aa + 1]) == 0)


def momentum15(M, r: np.ndarray) -> np.ndarray:
    """Verso statico: segno di lc[t] - lc[t-15] (0 se la finestra all'indietro non e' valida o il segno e' nullo)."""
    ok = indietro(M, r, 15)
    d = M.D.M.lc[r] - M.D.M.lc[np.maximum(r - 15, 0)]
    return np.where(ok, np.sign(d), 0.0).astype(np.int8)


def _lati(n: int, v: float = 1.0) -> np.ndarray:
    return np.full(n, v)


def _tempo(M, r: np.ndarray, h: int):
    Lp, Up = SO.a_tempo(M.D, r, _lati(r.size, 1.0), h)
    Lm, Um = SO.a_tempo(M.D, r, _lati(r.size, -1.0), h)
    return Lp, Lm, Up, Um


def _barriere(M, r: np.ndarray, lp: np.ndarray, lm: np.ndarray, tp: np.ndarray, sl: np.ndarray, h: int):
    Lp, Up = SO.a_barriere(M.D, r, lp, tp, sl, h)
    Lm, Um = SO.a_barriere(M.D, r, lm, tp, sl, h)
    return Lp, Lm, Up, Um


def _estremi(M, r: np.ndarray, h: int):
    """Massimo high e minimo low di t+1..t+h, e l'ingresso e = lo[t+1] (solo righe con finestra valida)."""
    ok = finestra_valida(M.D.M.ts, M.D.M.contratto, M.D.M.roll, r, h)
    hi = np.full(r.size, np.nan)
    lo = np.full(r.size, np.nan)
    rr = r[ok]
    h_, l_ = FM._estremi(M.D, rr, h)
    hi[ok], lo[ok] = h_, l_
    e = np.full(r.size, np.nan)
    e[ok] = M.D.M.lo[rr + 1]
    return hi, lo, e


def _pacchetto(r, y, ref, vstat, esiti) -> Esiti:
    Lp, Lm, Up, Um = esiti
    return Esiti(riga=r.astype(np.int64), y=y, ref=np.asarray(ref).astype(np.int8),
                 vstat=np.asarray(vstat).astype(np.int8), Lp=Lp, Lm=Lm, Up=Up, Um=Um)


# ------------------------------------------------------------------------------------------------ ZZ
def zigzag(M, x: float) -> dict:
    """Zigzag corretto (errata 44) sui minuti 2017-01 -> 2023-12."""
    return T.pivot_zigzag(M.D, float(x))


def pivot_zz(M, x: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Pivot confermati dello zigzag a soglia x, con cache (si tengono solo i pivot, non le serie per riga)."""
    cache = M.__dict__.setdefault("_zz", {})
    if x not in cache:
        cache[x] = pivot_confermati(zigzag(M, x))
    return cache[x]


def pivot_confermati(piv: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(riga del pivot m, riga di conferma c, tipo) per ogni pivot: le righe di conferma sono dove piv_riga cambia."""
    pr, pt = piv["piv_riga"], piv["piv_tipo"]
    ch = np.flatnonzero((pr[1:] != pr[:-1]) & (pr[1:] >= 0)) + 1
    return pr[ch].astype(np.int64), ch.astype(np.int64), pt[ch].astype(np.int8)


def etichetta_zz(r: np.ndarray, m: np.ndarray, c: np.ndarray, tipo: np.ndarray, N: int) -> np.ndarray:
    """Y: +1 se il candidato piu' vicino e' un MIN, -1 se un MAX, 0 se non c'e' candidato (a pari distanza m <= t).
    Candidati: t - N < m <= t + N e c <= t + N + 120."""
    nm = m.size
    if nm == 0:
        return np.zeros(r.size)
    pos = np.searchsorted(m, r, side="right")
    K = np.searchsorted(c, r + N + 120, side="right") - 1
    k1 = np.minimum(pos - 1, K)
    k1c = np.maximum(k1, 0)
    c1 = (k1 >= 0) & (m[k1c] > r - N)
    k2c = np.minimum(pos, nm - 1)
    c2 = (pos <= K) & (pos < nm) & (m[k2c] <= r + N)
    d1 = r - m[k1c]
    d2 = m[k2c] - r
    sc1 = c1 & (~c2 | (d1 <= d2))
    sc2 = c2 & ~sc1
    tp = np.where(sc1, tipo[k1c], np.where(sc2, tipo[k2c], 0))
    return np.where(tp == -1, 1.0, np.where(tp == 1, -1.0, 0.0))


def inseguimento(M, r: np.ndarray, x: float, lato: float, T_: int = ORIZZONTE_INSEGUIMENTO):
    """Uscita a inseguimento: lungo, M_j = max(e, lc[t+1..j]); prima j in [t+1, t+T-1] con lc[j] <= M_j - x*a esce all'open
    di j+1; se non succede, al close di t+T. Il corto e' simmetrico. Restituisce (lordo, riga d'uscita)."""
    P = M.D.M
    ok = finestra_valida(P.ts, P.contratto, P.roll, r, T_) & np.isfinite(M.D.atr60[r]) & (M.D.atr60[r] > 0)
    out = np.full(r.size, np.nan)
    usc = np.full(r.size, -1, np.int64)
    rr = r[ok]
    a = M.D.atr60[rr]
    e = P.lo[rr + 1]
    ext = e.copy()
    fatto = np.zeros(rr.size, bool)
    uscita = rr + T_
    prezzo = P.lc[rr + T_].copy()
    for k in range(1, T_):
        cl = P.lc[rr + k]
        ext = np.maximum(ext, cl) if lato > 0 else np.minimum(ext, cl)
        hit = ~fatto & ((cl <= ext - x * a) if lato > 0 else (cl >= ext + x * a))
        j = rr + k + 1
        prezzo[hit] = P.lo[j[hit]]
        uscita[hit] = j[hit]
        fatto |= hit
    out[ok] = lato * (prezzo - e)
    usc[ok] = uscita
    return out, usc


def calcola_zz(M, r: np.ndarray, par: dict) -> Esiti:
    x, N = par["x"], par["N"]
    m, c, tipo = pivot_zz(M, x)
    ok = avanti(M, r, N + 120) & indietro(M, r, N)
    y = np.where(ok, etichetta_zz(r, m, c, tipo, N), np.nan)
    Lp, Up = inseguimento(M, r, x, 1.0)
    Lm, Um = inseguimento(M, r, x, -1.0)
    return _pacchetto(r, y, np.ones(r.size), np.zeros(r.size), (Lp, Lm, Up, Um))


# ------------------------------------------------------------------------------------------------ griglia
def calcola_tb(M, r: np.ndarray, par: dict) -> Esiti:
    fam = FM.Barriera(float(par["u"]), int(par["H"]))
    y = fam.calcola(M.D, r)
    Lp, Up = fam.esito_lordo(M.D, r, 1.0)
    Lm, Um = fam.esito_lordo(M.D, r, -1.0)
    return _pacchetto(r, y, np.ones(r.size), np.zeros(r.size), (Lp, Lm, Up, Um))


def calcola_mm(M, r: np.ndarray, par: dict) -> Esiti:
    h = par["h"]
    hi, lo, e = _estremi(M, r, h)
    ok = avanti(M, r, h) & (hi > lo)
    y = np.full(r.size, np.nan)
    y[ok] = (e[ok] - lo[ok]) / (hi[ok] - lo[ok])
    return _pacchetto(r, y, np.ones(r.size), np.zeros(r.size), _tempo(M, r, h))


def calcola_mg(M, r: np.ndarray, par: dict) -> Esiti:
    k, h = par["k"], par["h"]
    hi, lo, e = _estremi(M, r, h)
    ok = avanti(M, r, h)
    a = M.D.atr60[r]
    y = np.full(r.size, np.nan)
    y[ok] = (np.maximum(hi[ok] - e[ok], e[ok] - lo[ok]) >= k * a[ok]).astype(float)
    tp = k * a
    es = _barriere(M, r, _lati(r.size, 1.0), _lati(r.size, -1.0), tp, tp, h)
    return _pacchetto(r, y, np.ones(r.size), momentum15(M, r), es)


def calcola_mq(M, r: np.ndarray, par: dict) -> Esiti:
    h = par["h"]
    hi, lo, _e = _estremi(M, r, h)
    ok = avanti(M, r, h)
    y = np.full(r.size, np.nan)
    y[ok] = (hi[ok] - lo[ok]) / M.D.atr60[r][ok]
    return _pacchetto(r, y, np.ones(r.size), momentum15(M, r), _tempo(M, r, h))


def calcola_ex(M, r: np.ndarray, par: dict, favore: bool) -> Esiti:
    h = par["h"]
    hi, lo, e = _estremi(M, r, h)
    ok = avanti(M, r, h)
    y = np.full(r.size, np.nan)
    a = M.D.atr60[r][ok]
    y[ok] = ((hi[ok] - e[ok]) if favore else (e[ok] - lo[ok])) / a
    return _pacchetto(r, y, np.ones(r.size), np.full(r.size, 1 if favore else -1), _tempo(M, r, h))


def calcola_rvf(M, r: np.ndarray, par: dict) -> Esiti:
    h = par["h"]
    ok = avanti(M, r, h)
    P = M.D.M
    y = np.full(r.size, np.nan)
    rr = r[ok]
    e = P.lo[rr + 1]
    s2 = (P.lc[rr + 1] - e) ** 2
    for k in range(2, h + 1):
        s2 = s2 + (P.lc[rr + k] - P.lc[rr + k - 1]) ** 2
    sig = np.sqrt(s2)
    num = P.lc[rr + h] - e
    y[ok] = np.where(sig == 0, 0.0, num / np.where(sig == 0, 1.0, sig))
    return _pacchetto(r, y, np.ones(r.size), np.zeros(r.size), _tempo(M, r, h))


def calcola_tt(M, r: np.ndarray, par: dict) -> Esiti:
    d, su_ = par["d"], par["lato"] == "su"
    ok = avanti(M, r, 120)
    rr = r[ok]
    e = M.D.M.lo[rr + 1]
    a = M.D.atr60[rr]
    k_su, k_giu = FM._primi_tocchi(M.D, rr, e + d * a, e - d * a, 120)
    k = k_su if su_ else k_giu
    y = np.full(r.size, np.nan)
    y[ok] = np.log1p(np.where(k == 0, 121, k))
    tp = d * M.D.atr60[r]
    es = _barriere(M, r, _lati(r.size, 1.0), _lati(r.size, -1.0), tp, tp, 120)
    return _pacchetto(r, y, np.ones(r.size), np.full(r.size, 1 if su_ else -1), es)


def calcola_ea(M, r: np.ndarray, par: dict) -> Esiti:
    p, h, lungo = par["p"], par["h"], par["lato"] == "L"
    ok = avanti(M, r, h)
    rr = r[ok]
    e = M.D.M.lo[rr + 1]
    a = M.D.atr60[rr]
    k_su, k_giu = FM._primi_tocchi(M.D, rr, e + (p if lungo else p / 2) * a, e - (p / 2 if lungo else p) * a, h)
    if lungo:
        v = (k_su > 0) & ((k_giu == 0) | (k_su < k_giu))
    else:
        v = (k_giu > 0) & ((k_su == 0) | (k_giu < k_su))
    y = np.full(r.size, np.nan)
    y[ok] = v.astype(float)
    a_all = M.D.atr60[r]
    es = _barriere(M, r, _lati(r.size, 1.0), _lati(r.size, -1.0), p * a_all, (p / 2) * a_all, h)
    return _pacchetto(r, y, np.ones(r.size), np.full(r.size, 1 if lungo else -1), es)


# ------------------------------------------------------------------------------------------------ eventi
def rifrattario(ts: np.ndarray, candidati: np.ndarray, minuti: int | None = None) -> np.ndarray:
    """Un candidato e' evento solo se nessun evento accettato e' stato registrato nei ``minuti`` minuti di orologio
    precedenti (scansione in ordine di tempo; due eventi distano almeno ``minuti`` minuti)."""
    out = np.zeros(candidati.size, bool)
    ultimo = None
    soglia = (RIFRATTARIO_MIN if minuti is None else minuti) * NS_MIN
    for i in np.flatnonzero(candidati):
        if ultimo is None or ts[i] - ultimo >= soglia:
            out[i] = True
            ultimo = ts[i]
    return out


def grezzo_mr(M, N: int) -> np.ndarray:
    """Rottura del range degli ultimi N minuti alle righe di decisione a 5 minuti (prima del periodo refrattario):
    +1 in su, -1 in giu, 0 nessuna."""
    r = M.riga
    P = M.D.M
    ok = indietro(M, r, N)
    hmax = np.full(r.size, -np.inf)
    lmin = np.full(r.size, np.inf)
    for k in range(1, N + 1):
        j = np.maximum(r - k, 0)
        hmax = np.maximum(hmax, P.lh[j])
        lmin = np.minimum(lmin, P.ll[j])
    su = ok & (P.lc[r] > hmax)
    giu = ok & (P.lc[r] < lmin)
    return np.where(su, 1, np.where(giu, -1, 0)).astype(np.int8)


def eventi_mr(M, N: int) -> tuple[np.ndarray, np.ndarray]:
    """Righe ed orientamento b = +-1 delle rotture del range degli ultimi N minuti, con il periodo refrattario."""
    b = grezzo_mr(M, N)
    ev = rifrattario(M.D.M.ts[M.riga], b != 0)
    return M.riga[ev], b[ev]


def grezzo_fp(M, k: float) -> np.ndarray:
    """Movimento |lc[t] - lc[t-15]| >= k*atr60 alle righe a 5 minuti (prima del refrattario): segno del movimento o 0."""
    r = M.riga
    P = M.D.M
    a = M.D.atr60[r]
    ok = indietro(M, r, 15) & np.isfinite(a) & (a > 0)
    mov = P.lc[r] - P.lc[np.maximum(r - 15, 0)]
    cand = ok & (np.abs(mov) >= k * np.where(ok, a, 1.0)) & (mov != 0)
    return np.where(cand, np.sign(mov), 0).astype(np.int8)


def eventi_fp(M, k: float) -> tuple[np.ndarray, np.ndarray]:
    """Righe e verso s del movimento, con il periodo refrattario."""
    s = grezzo_fp(M, k)
    ev = rifrattario(M.D.M.ts[M.riga], s != 0)
    return M.riga[ev], s[ev]


def deviazione_60(M, r: np.ndarray) -> np.ndarray:
    """Deviazione standard (ddof=0) delle 60 variazioni di un minuto di lc che finiscono in t (NaN se la finestra non e'
    valida)."""
    lc = M.D.M.lc
    ok = indietro(M, r, 60)
    out = np.full(r.size, np.nan)
    idx = np.flatnonzero(ok)
    passo = 40_000
    for i in range(0, idx.size, passo):
        sel = idx[i:i + passo]
        rr = r[sel]
        j = rr[:, None] - 60 + np.arange(60)[None, :]
        d = lc[j + 1] - lc[j]
        out[sel] = np.std(d, axis=1)
    return out


def grezzo_rv(M, g: float) -> np.ndarray:
    """Rincorsa: d = z_B - z_A, evento se |d| >= g (prima del refrattario): segno di d o 0."""
    r = M.riga
    P = M.D.M
    xr, xv = M.extra[f"x_r15_{M.partner}"], M.extra[f"x_rv60_{M.partner}"]
    with np.errstate(all="ignore"):
        zB = xr / (xv * np.sqrt(15.0))
        sA = deviazione_60(M, r)
        zA = (P.lc[r] - P.lc[np.maximum(r - 15, 0)]) / (sA * np.sqrt(15.0))
        d = zB - zA
        cand = np.isfinite(d) & (xv > 0) & (sA > 0) & (np.abs(d) >= g) & (d != 0)
    return np.where(cand, np.sign(d), 0).astype(np.int8)


def eventi_rv(M, g: float) -> tuple[np.ndarray, np.ndarray]:
    """Righe e verso della rincorsa, con il periodo refrattario."""
    d = grezzo_rv(M, g)
    ev = rifrattario(M.D.M.ts[M.riga], d != 0)
    return M.riga[ev], d[ev]


def calcola_mr(M, par: dict) -> Esiti:
    N, u = par["N"], par["u"]
    r, b = eventi_mr(M, N)
    ok = avanti(M, r, 120)
    a = M.D.atr60[r]
    tp = u * a
    ref = b.astype(float)
    es = _barriere(M, r, ref, -ref, tp, tp, 120)
    Lp, Lm, Up, Um = es
    cin = M.taker[r]
    cout = np.where(Up >= 0, M.taker[np.maximum(Up, 0)], np.nan)
    v = ok & np.isfinite(Lp) & np.isfinite(cin) & np.isfinite(cout)
    y = np.full(r.size, np.nan)
    y[v] = (Lp[v] > cin[v] + cout[v]).astype(float)
    return _pacchetto(r, y, b, np.ones(r.size), es)


def calcola_fp(M, par: dict) -> Esiti:
    k, h, c = par["k"], par["h"], par["c"]
    r, s = eventi_fp(M, k)
    ok = avanti(M, r, h)
    rr = r[ok]
    e = M.D.M.lo[rr + 1]
    a = M.D.atr60[rr]
    k_su, k_giu = FM._primi_tocchi(M.D, rr, e + c * a, e - c * a, h)
    prima = FM._prima(k_su, k_giu)
    y = np.full(r.size, np.nan)
    y[ok] = prima * s[ok]
    tp = c * M.D.atr60[r]
    sf = s.astype(float)
    es = _barriere(M, r, sf, -sf, tp, tp, h)
    return _pacchetto(r, y, s, np.ones(r.size), es)


def calcola_rv(M, par: dict) -> Esiti:
    g, h = par["g"], par["h"]
    r, d = eventi_rv(M, g)
    ok = avanti(M, r, h)
    ref = d.astype(float)
    Lp, Up = SO.a_tempo(M.D, r, ref, h)
    Lm, Um = SO.a_tempo(M.D, r, -ref, h)
    cin = M.taker[r]
    cout = np.where(Up >= 0, M.taker[np.maximum(Up, 0)], np.nan)
    v = ok & np.isfinite(Lp) & np.isfinite(cin) & np.isfinite(cout)
    y = np.full(r.size, np.nan)
    y[v] = (Lp[v] > cin[v] + cout[v]).astype(float)
    return _pacchetto(r, y, d, np.ones(r.size), (Lp, Lm, Up, Um))


def righe_griglia(M) -> np.ndarray:
    """Righe di decisione a griglia (minuto UTC multiplo di PASSO_GRIGLIA)."""
    minuto = (M.D.M.ts[M.riga] // NS_MIN) % 60
    return M.riga[minuto % PASSO_GRIGLIA == 0]


def calcola(M, cfg: Cfg) -> Esiti:
    """Etichette ed esiti di una configurazione (LS sta in ``ls.py``)."""
    f, p = cfg.fam, cfg.par
    if cfg.eventi:
        return {"MR": calcola_mr, "FP": calcola_fp, "RV": calcola_rv}[f](M, p)
    r = righe_griglia(M)
    if f == "ZZ":
        return calcola_zz(M, r, p)
    if f == "TB":
        return calcola_tb(M, r, p)
    if f == "MM":
        return calcola_mm(M, r, p)
    if f == "MG":
        return calcola_mg(M, r, p)
    if f == "MQ":
        return calcola_mq(M, r, p)
    if f in ("EXF", "EXA"):
        return calcola_ex(M, r, p, f == "EXF")
    if f == "RVF":
        return calcola_rvf(M, r, p)
    if f == "TT":
        return calcola_tt(M, r, p)
    if f == "EA":
        return calcola_ea(M, r, p)
    raise ValueError(f"famiglia sconosciuta: {f}")
