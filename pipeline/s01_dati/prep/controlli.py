"""I sette controlli sui bersagli (PIANO §6), pronti per le label vere e provati su un bersaglio piantato.

Portati da ``TRI/ridotta/trr_controlli.py`` (versione dopo l'errata 1) e ``LVG/controlli.py``, per una famiglia
qualunque che offra ``parametri()``, ``anticipo_righe``, ``calcola(M, righe)``, ``ingenua(M, i)`` ed
``esito_lordo(M, righe, lato)`` (vedi ``piantato.RendimentoH``):

1. definizione unica: vettoriale = riga per riga su righe a caso; parametri usati = dichiarati; controllo negativo con
   un'implementazione volutamente sbagliata (ingresso all'open di t), che deve discordare;
2. anticipo misurato perturbando il futuro: la k massima che cambia l'etichetta della riga t vale l'anticipo
   dichiarato, k = 0 non cambia nulla, il purging in minuti è almeno l'anticipo misurato sulla griglia;
3. spostamento: sta negli step 2 e 3 (verifiche al bit);
4. controllo negativo: bersaglio a sessioni permutate o spostato di una sessione → AUC(ALL) − AUC(orologio) entro la
   banda max(0,02; 3 errori standard di Hanley-McNeil; 3 errori standard a blocchi di sessioni); righe permutate →
   AUC(ALL) entro 3 errori standard da 0,5;
5. controllo positivo: segnale piantato z = μ·y + N(0, 1) con AUC teorica 0,70 → AUC di z entro 3 errori standard da
   0,70 e AUC(ALL+z) − AUC(ALL) con IC95 (bootstrap a blocchi di sessioni) sopra zero;
6. minuti veri: ogni finestra valida copre esattamente l'anticipo in minuti; quota di finestre con minuti riempiti;
7. ingresso eseguibile: un picco nella barra del segnale non cambia l'etichetta, un cambio dell'open di t+1 sì; il
   costo d'ingresso è quello della riga t, quello d'uscita della riga t+h; ogni prezzo viene dopo la decisione; esito
   in soldi coerente con l'etichetta.
"""
from __future__ import annotations

from statistics import NormalDist

import numpy as np

from pipeline.comune.calendario import NS_MIN
from pipeline.s01_dati.prep.piantato import Prezzi


# ------------------------------------------------------------------------------------------------ statistiche
def auc_w(y: np.ndarray, s: np.ndarray, w: np.ndarray | None = None) -> float:
    """AUC (Mann-Whitney) con pesi interi di riga e pareggi (DEF/common.py:541-554)."""
    if w is None:
        w = np.ones(len(y))
    o = np.argsort(s, kind="mergesort")
    s, y, w = s[o], y[o], w[o]
    _, start = np.unique(s, return_index=True)
    grp = np.searchsorted(start, np.arange(len(s)), side="right") - 1
    wn = np.bincount(grp, weights=w * (y == 0))
    wp = np.bincount(grp, weights=w * (y == 1))
    below = np.cumsum(wn) - wn
    num = np.sum(wp * (below + 0.5 * wn))
    den = wp.sum() * wn.sum()
    return float(num / den) if den > 0 else np.nan


def hm_se(y: np.ndarray, a: float) -> float:
    """Errore standard di Hanley-McNeil di un'AUC a."""
    n1, n0 = float((y == 1).sum()), float((y == 0).sum())
    q1, q2 = a / (2 - a), 2 * a * a / (1 + a)
    return float(np.sqrt((a * (1 - a) + (n1 - 1) * (q1 - a * a) + (n0 - 1) * (q2 - a * a)) / (n1 * n0)))


def pesi_blocchi(giorni: np.ndarray, n: int, seme: int) -> list[np.ndarray]:
    """Pesi di ``n`` ricampionamenti bootstrap a blocchi di sessioni (le righe di una sessione non sono indipendenti)."""
    ud, inv = np.unique(giorni, return_inverse=True)
    rng = np.random.default_rng(seme)
    return [np.bincount(rng.integers(0, len(ud), len(ud)), minlength=len(ud))[inv].astype(float) for _ in range(n)]


def hgb(par):
    """HistGradientBoosting a parametri fissi (DEF/common.py:58-59)."""
    from sklearn.ensemble import HistGradientBoostingClassifier
    return HistGradientBoostingClassifier(**dict(par.dati if hasattr(par, "dati") else par))


def _prob(par, Xtr, ytr, Xte) -> np.ndarray:
    m = hgb(par).fit(Xtr, ytr.astype(int))
    return m.predict_proba(Xte)[:, 1]


# ------------------------------------------------------------------------------------------------ controlli
def c1(fam, M: Prezzi, dichiarati: dict, righe: int, seme: int) -> dict:
    """Definizione unica, parametri dichiarati = usati, controllo negativo con un'implementazione sbagliata."""
    rng = np.random.default_rng(seme)
    idx = rng.choice(M.ts.size, min(righe, M.ts.size), replace=False)
    v = fam.calcola(M, idx)
    discordi, sbagliata_discordi, valide = 0, 0, 0
    for j, i in enumerate(idx):
        a = fam.ingenua(M, int(i))
        if not ((np.isnan(a) and np.isnan(v[j])) or a == v[j]):
            discordi += 1
        if np.isfinite(v[j]):
            valide += 1
            # ingresso all'open di t invece che di t+1: un errore classico che il controllo deve vedere
            s = 1.0 if M.lc[i + fam.anticipo_righe] > M.lo[i] else 0.0
            sbagliata_discordi += int(s != v[j])
    coincidono = fam.parametri() == dichiarati
    ok = discordi == 0 and coincidono and sbagliata_discordi > 0 and valide >= min(1000, righe // 3)
    return {"passa": bool(ok), "confronti": int(idx.size), "valide": valide, "discordanze": discordi,
            "parametri_dichiarati": dichiarati, "parametri_usati": fam.parametri(), "parametri_coincidono": coincidono,
            "controllo_negativo_ingresso_all_open_di_t_discordanze": sbagliata_discordi}


def c2(fam, M: Prezzi, y: np.ndarray, per_classe: int, extra: int, delta: float, purging_minuti: float,
       seme: int) -> dict:
    """Anticipo massimo misurato perturbando il futuro (in righe e in minuti); purging ≥ anticipo."""
    rng = np.random.default_rng(seme)
    righe = np.r_[rng.choice(np.flatnonzero(y == 1), per_classe, replace=False),
                  rng.choice(np.flatnonzero(y == 0), per_classe, replace=False)]
    W = M.copia()
    maxk, k0 = 0, False
    for i in righe:
        base = fam.calcola(W, np.array([i]))
        for k in range(0, fam.anticipo_righe + extra + 1):
            j = i + k
            if j >= W.ts.size:
                break
            salvati = (W.lo[j], W.lh[j], W.ll[j], W.lc[j])
            W.lo[j], W.lh[j], W.ll[j], W.lc[j] = (x + delta for x in salvati)
            pert = fam.calcola(W, np.array([i]))
            W.lo[j], W.lh[j], W.ll[j], W.lc[j] = salvati
            if not np.array_equal(base, pert, equal_nan=True):
                maxk = max(maxk, k)
                k0 |= k == 0
    valide = np.flatnonzero(np.isfinite(y))
    valide = valide[valide + maxk < M.ts.size]     # una famiglia che guarda oltre il dichiarato non deve far crollare
    minuti = (M.ts[valide + maxk] - M.ts[valide]) / NS_MIN if valide.size else np.array([0.0])
    ok = maxk == fam.anticipo_righe and not k0 and purging_minuti >= float(minuti.max())
    return {"passa": bool(ok), "righe_perturbate": int(righe.size), "anticipo_dichiarato_righe": fam.anticipo_righe,
            "anticipo_misurato_righe": int(maxk), "anticipo_misurato_minuti_massimo": float(minuti.max()),
            "il_minuto_del_segnale_cambia": bool(k0), "purging_minuti": purging_minuti}


def _per_sessione(y: np.ndarray, sess_idx: np.ndarray, minuto: np.ndarray, nuova_sessione: np.ndarray) -> np.ndarray:
    """y della sessione ``nuova_sessione`` allo stesso minuto di sessione (NaN se quella riga non esiste)."""
    chiave = sess_idx.astype(np.int64) * 10_000 + minuto.astype(np.int64)
    o = np.argsort(chiave, kind="mergesort")
    cerca = nuova_sessione.astype(np.int64) * 10_000 + minuto.astype(np.int64)
    p = np.searchsorted(chiave[o], cerca)
    pc = np.clip(p, 0, chiave.size - 1)
    trovato = (p < chiave.size) & (chiave[o][pc] == cerca) & (nuova_sessione >= 0)
    return np.where(trovato, y[o][pc], np.nan)


def _due_modelli(par, XA, XC, yy, tr, te) -> tuple[float, float, np.ndarray, np.ndarray, np.ndarray]:
    tr = tr[np.isfinite(yy[tr])]
    te = te[np.isfinite(yy[te])]
    pa_, pc_ = _prob(par, XA[tr], yy[tr], XA[te]), _prob(par, XC[tr], yy[tr], XC[te])
    return auc_w(yy[te], pa_), auc_w(yy[te], pc_), pa_, pc_, te


def c4(XA: np.ndarray, XC: np.ndarray, y: np.ndarray, sess_idx: np.ndarray, minuto: np.ndarray, tr: np.ndarray,
       te: np.ndarray, par, pc) -> dict:
    """Controllo negativo: sessioni permutate, spostato di una sessione, righe permutate."""
    n_sess = int(sess_idx.max()) + 1
    perm = np.random.default_rng(int(pc["seme_permutazione_giorni"])).permutation(n_sess)
    risultati, ok = {}, True
    for nome, nuove in (("sessioni_permutate", perm[sess_idx]), ("spostato_di_una_sessione",
                                                                 np.where(sess_idx + 1 < n_sess, sess_idx + 1, -1))):
        yy = _per_sessione(y, sess_idx, minuto, nuove)
        a_all, a_clk, pa_, pc_, tt = _due_modelli(par, XA, XC, yy, tr, te)
        se_hm = hm_se(yy[tt], a_clk)
        diffs = [auc_w(yy[tt], pa_, w) - auc_w(yy[tt], pc_, w)
                 for w in pesi_blocchi(sess_idx[tt], int(pc["bootstrap"]), int(pc["seme_bootstrap"]))]
        se_b = float(np.nanstd(diffs, ddof=1))
        k = float(pc["errori_standard"])
        banda = max(float(pc["banda_minima_auc"]), k * se_hm, k * se_b)
        passa = bool(a_all - a_clk <= banda)
        risultati[nome] = {"auc_ALL": a_all, "auc_orologio": a_clk, "differenza": a_all - a_clk, "banda": banda,
                           "se_HM": se_hm, "se_blocchi": se_b, "righe_test": int(tt.size), "passa": passa}
        ok &= passa
    yr = y.copy()
    fin = np.isfinite(y)
    yr[fin] = np.random.default_rng(int(pc["seme_permutazione_righe"])).permutation(y[fin])
    trr, ter = tr[np.isfinite(yr[tr])], te[np.isfinite(yr[te])]
    a = auc_w(yr[ter], _prob(par, XA[trr], yr[trr], XA[ter]))
    se0 = hm_se(yr[ter], 0.5)
    passa = bool(abs(a - 0.5) <= float(pc["errori_standard"]) * se0)
    risultati["righe_permutate"] = {"auc_ALL": a, "banda": float(pc["errori_standard"]) * se0, "passa": passa}
    return {"passa": bool(ok and passa), **risultati}


def c5(XA: np.ndarray, y: np.ndarray, sess_idx: np.ndarray, tr: np.ndarray, te: np.ndarray, par, pc) -> dict:
    """Controllo positivo: segnale piantato con AUC teorica nota, ritrovato dal modello."""
    a_t = float(pc["auc_piantata"])
    mu = np.sqrt(2.0) * NormalDist().inv_cdf(a_t)
    rng = np.random.default_rng(int(pc["seme_piantato"]))
    z = (mu * np.nan_to_num(y) + rng.standard_normal(y.size)).astype(np.float32)
    tr = tr[np.isfinite(y[tr])]
    te = te[np.isfinite(y[te])]
    a_z = auc_w(y[te], z[te])
    se_z = hm_se(y[te], a_t)
    XZ = np.c_[XA, z]
    p1 = _prob(par, XA[tr], y[tr], XA[te])
    p2 = _prob(par, XZ[tr], y[tr], XZ[te])
    diffs = [auc_w(y[te], p2, w) - auc_w(y[te], p1, w)
             for w in pesi_blocchi(sess_idx[te], int(pc["bootstrap"]), int(pc["seme_bootstrap"]))]
    ic = [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))]
    k = float(pc["errori_standard"])
    passa = bool(abs(a_z - a_t) <= k * se_z and ic[0] > 0)
    return {"passa": passa, "auc_teorica": a_t, "auc_z": a_z, "banda": k * se_z, "auc_ALL": auc_w(y[te], p1),
            "auc_ALL_piu_z": auc_w(y[te], p2), "differenza_ic95": ic, "righe_test": int(te.size)}


def c6(fam, M: Prezzi, y: np.ndarray, riempito: np.ndarray, periodi: dict[str, np.ndarray]) -> dict:
    """Minuti veri: ogni finestra valida copre esattamente l'anticipo; quota di finestre con minuti riempiti."""
    h = fam.anticipo_righe
    valide = np.flatnonzero(np.isfinite(y))
    esatte = bool(np.all(M.ts[valide + h] - M.ts[valide] == h * NS_MIN))
    cf = np.r_[0, np.cumsum(riempito.astype(np.int64))]
    con_riempiti = (cf[np.minimum(np.arange(y.size) + h + 1, cf.size - 1)] - cf[np.arange(y.size) + 1]) > 0
    out = {"passa": esatte, "ogni_finestra_valida_copre_esattamente_l_anticipo": esatte}
    for nome, sel in periodi.items():
        v = np.isfinite(y[sel])
        out[nome] = {"righe": int(sel.size), "quota_righe_non_valide": float(1 - v.mean()) if sel.size else None,
                     "quota_finestre_valide_con_minuti_riempiti": float(con_riempiti[sel][v].mean()) if v.any() else None}
    return out


def c7(fam, M: Prezzi, y: np.ndarray, costo: np.ndarray) -> dict:
    """Ingresso eseguibile: picco nella barra del segnale ininfluente, open di t+1 decisivo, costi alle righe giuste,
    ogni prezzo dopo la decisione, esito in soldi coerente con l'etichetta."""
    h = fam.anticipo_righe
    n = 600
    rng = np.random.default_rng(7)
    lc = np.cumsum(rng.normal(0, 1e-4, n))
    S = Prezzi(ts=np.arange(n, dtype=np.int64) * NS_MIN, contratto=np.ones(n, np.int64), roll=np.zeros(n, bool),
               lo=lc - 2e-5, lh=lc + 1e-4, ll=lc - 1e-4, lc=lc)
    i = 100
    b0 = fam.calcola(S, np.array([i]))
    S2 = S.copia()
    S2.lh[i] += 1.0
    S2.ll[i] -= 1.0
    S2.lc[i] += 0.5
    ininfluente = np.array_equal(b0, fam.calcola(S2, np.array([i])), equal_nan=True)
    S3 = S.copia()
    S3.lo[i + 1] += -0.01 if b0[0] == 0 else 0.01      # abbassare l'ingresso porta y a 1, alzarlo a 0
    decisivo = not np.array_equal(b0, fam.calcola(S3, np.array([i])), equal_nan=True)
    # costi: ingresso alla riga t, uscita alla riga t+h (decisione alla chiusura della riga, esecuzione dopo)
    c = np.full(n, 1e-5)

    def netto(cc):
        return fam.esito_lordo(S, np.array([i]), 1.0)[0] - cc[i] - cc[i + h]
    base = netto(c)
    c_t = c.copy()
    c_t[i] += 7e-5
    c_t1 = c.copy()
    c_t1[i + 1] += 7e-5
    costi_giusti = abs(netto(c_t) - (base - 7e-5)) < 1e-15 and (h == 1 or netto(c_t1) == base)
    # ogni prezzo usato viene dopo la decisione: l'esito in soldi non cambia con l'open, il high, il low o il close
    # della riga del segnale, e cambia con l'open di t+1 (ingresso)
    e0 = fam.esito_lordo(S, np.array([i]), 1.0)[0]
    S4 = S.copia()
    S4.lo[i] += 0.3
    S4.lh[i] += 0.3
    S4.ll[i] -= 0.3
    S4.lc[i] += 0.3
    S5 = S.copia()
    S5.lo[i + 1] += 0.01
    dopo = bool(fam.esito_lordo(S4, np.array([i]), 1.0)[0] == e0 and fam.esito_lordo(S5, np.array([i]), 1.0)[0] != e0)
    righe = np.flatnonzero(np.isfinite(y))
    lordo = fam.esito_lordo(M, righe, 1.0)
    coerente = bool(np.all((lordo > 0) == (y[righe] == 1)))
    ok = ininfluente and decisivo and costi_giusti and dopo and coerente
    return {"passa": bool(ok), "barra_del_segnale_ininfluente": bool(ininfluente),
            "open_di_t_piu_1_decisivo": bool(decisivo), "costo_ingresso_riga_t_uscita_riga_t_piu_h": bool(costi_giusti),
            "prezzo_sempre_dopo_la_decisione": dopo, "esito_in_soldi_coerente_con_l_etichetta": coerente,
            "righe_valide": int(righe.size),
            "righe_valide_con_costo": int(np.isfinite(costo[righe]).sum() if costo.size else 0),
            "righe_valide_con_costo_all_ingresso_e_all_uscita":
                int((np.isfinite(costo[righe]) & np.isfinite(costo[np.minimum(righe + h, costo.size - 1)])).sum()
                    if costo.size else 0)}
