"""Pieghe, GBM della gara, proiezioni, sicurezza e verso, soglie dalla piega precedente e operazioni (FASE0_PROGETTO
§0.7, §0.8, §4.1, §4.4)."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from pipeline.s03_etichette.congelato import gbm as G
from pipeline.s01_dati.prep.controlli import auc_w
from pipeline.s03_etichette.congelato import nb as NB
from pipeline.s03_etichette.congelato.esiti import Esiti
from pipeline.s03_etichette.congelato.famiglie import Cfg

PIEGHE = [("A2018", 2018), ("F2019", 2019), ("F2020", 2020), ("F2021", 2021), ("F2022", 2022), ("F2023", 2023)]
CELLE = {"A": dict(G.BASE), "B": dict(G.BASE, min_samples_leaf=1000)}
LOG61 = float(np.log1p(60))
MINIMO_OPERAZIONI = 30
LIVELLI = (10, 20)
SOGLIA_FILTRO = 0.8


def ns(data: str) -> int:
    return int(np.datetime64(data, "ns").astype(np.int64))


def limiti(f: int) -> tuple[int, int, int, int]:
    """(inizio allenamento, fine allenamento escl., inizio test, fine test escl.) in ns. L'allenamento va dal 2017-01-01
    al 25 dicembre dell'anno prima del test (escluso); l'embargo e' di 7 giorni di calendario."""
    anno = PIEGHE[f][1]
    return ns("2017-01-01"), ns(f"{anno - 1}-12-25"), ns(f"{anno}-01-01"), ns(f"{anno + 1}-01-01")


@dataclass
class Piega:
    """Previsioni fuori campione di una piega: posizioni delle righe di test, previsione, cella scelta."""

    f: int
    ite: np.ndarray
    p: np.ndarray | None
    cella: str
    n_train: int
    mediana_train: float = np.nan
    media_train: float = np.nan
    freq_train: dict = field(default_factory=dict)


@dataclass
class Sig:
    """Sicurezza q, verso (relativo al riferimento) e ammissibilita' delle righe di test di una piega."""

    ite: np.ndarray
    q: np.ndarray
    v: np.ndarray
    elig: np.ndarray


def addestra_prevedi(cfg: Cfg, par: dict, Xtr: np.ndarray, ytr: np.ndarray, Xte: np.ndarray):
    """Previsione del GBM della gara: probabilita' di classe 1 (B), matrice (n, 3) nell'ordine delle classi (O: -1, 0, +1;
    N: 0, 1, 2) o valore (C). None se l'allenamento non e' possibile (meno di due classi)."""
    if cfg.tipo == "C":
        return G.addestra("regressione", par, Xtr, ytr).predict(Xte)
    if np.unique(ytr).size < 2:
        return None
    m = G.addestra("classi", par, Xtr, ytr)
    pr = m.predict_proba(Xte)
    cl = [int(c) for c in m.classes_]
    if cfg.tipo == "B":
        return pr[:, cl.index(1)]
    base = [-1, 0, 1] if cfg.tipo == "O" else [0, 1, 2]
    out = np.zeros((Xte.shape[0], 3))
    for j, c in enumerate(cl):
        out[:, base.index(c)] = pr[:, j]
    return out


def punteggio_o(cfg: Cfg, p: np.ndarray) -> np.ndarray:
    return p[:, 2] - p[:, 0] if cfg.tipo == "O" else p[:, 1] - p[:, 2]


def proiezione(cfg: Cfg, y: np.ndarray, p, mediana_train: float):
    """(righe incluse, etichetta 0/1, punteggio) della proiezione binaria dichiarata (§4.4), allineati a ``y``."""
    n = y.size
    if p is None:
        return np.zeros(n, bool), np.zeros(n), np.zeros(n)
    f, t = cfg.fam, cfg.tipo
    fin = np.isfinite(y)
    if t == "B":
        return fin, y, p
    if t in ("O", "N"):
        return fin & (y != 0), (y == 1).astype(float), punteggio_o(cfg, p)
    if f == "MM":
        return fin, (y < 0.5).astype(float), -p
    if f in ("MQ", "EXF", "EXA"):
        return fin, (y > mediana_train).astype(float), p
    if f == "RVF":
        return fin, (y > 0).astype(float), p
    if f == "TT":
        return fin, (y <= LOG61).astype(float), -p
    raise ValueError(cfg.nome)


def auc_proiezione(cfg: Cfg, y: np.ndarray, p, mediana_train: float) -> float:
    sel, lab, sc = proiezione(cfg, y, p, mediana_train)
    ok = sel & np.isfinite(sc)
    if ok.sum() < 2 or lab[ok].min() == lab[ok].max():
        return float("nan")
    return auc_w(lab[ok], sc[ok])


def sicurezza_verso(cfg: Cfg, p, vstat: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Sicurezza q e verso (relativo al riferimento; 0 = nessuna operazione) di ogni riga."""
    if p is None:
        return np.full(vstat.size, np.nan), np.zeros(vstat.size)
    t, f = cfg.tipo, cfg.fam
    if t == "B":
        return p, (np.ones(p.size) if cfg.verso == "evento" else vstat.astype(float))
    if t in ("O", "N"):
        s = punteggio_o(cfg, p)
        return np.abs(s), np.sign(s)
    if f == "MM":
        s = 0.5 - p
        return np.abs(s), np.sign(s)
    if f in ("MQ", "EXF", "EXA"):
        return p, vstat.astype(float)
    if f == "RVF":
        return np.abs(p), np.sign(p)
    if f == "TT":
        return -p, vstat.astype(float)
    raise ValueError(cfg.nome)


def esegui_config(M, cfg: Cfg, E: Esiti, X_pos: np.ndarray) -> list[Piega]:
    """Allena e prevede le 6 pieghe di una configurazione. A2018: celle A e B, vince la cella con l'AUC della proiezione
    piu' alta sul 2018 (a pari valore A); la cella resta fissa per F2019-F2023."""
    ts = M.ts[E.riga]
    out: list[Piega] = []
    cella = "A"
    for f in range(len(PIEGHE)):
        t0, t1, s0, s1 = limiti(f)
        y = E.y_di(f)
        itr = np.flatnonzero((ts >= t0) & (ts < t1) & np.isfinite(y))
        ite = np.flatnonzero((ts >= s0) & (ts < s1))
        Xtr, ytr = M.X[X_pos[itr]], y[itr]
        Xte = M.X[X_pos[ite]]
        med = float(np.median(ytr)) if itr.size else float("nan")
        freq = {}
        if cfg.tipo != "C" and itr.size:
            cl, c = np.unique(ytr, return_counts=True)
            freq = {int(a): float(b) / itr.size for a, b in zip(cl, c)}
        if itr.size < 10:
            out.append(Piega(f, ite, None, cella, int(itr.size), med, float(np.mean(ytr)) if itr.size else np.nan, freq))
            continue
        if f == 0:
            risultati = {}
            for nome, par in CELLE.items():
                p = addestra_prevedi(cfg, par, Xtr, ytr, Xte)
                risultati[nome] = (p, auc_proiezione(cfg, y[ite], p, med))
            cella = "B" if (np.isfinite(risultati["B"][1]) and (not np.isfinite(risultati["A"][1])
                                                                 or risultati["B"][1] > risultati["A"][1])) else "A"
            p = risultati[cella][0]
        else:
            p = addestra_prevedi(cfg, CELLE[cella], Xtr, ytr, Xte)
        out.append(Piega(f, ite, p, cella, int(itr.size), med, float(np.mean(ytr)), freq))
    return out


def firma(cfg: Cfg, E: Esiti, pg: Piega) -> Sig:
    """Sicurezza, verso e ammissibilita' (etichetta valida e previsione finita) delle righe di test di una piega."""
    y = E.y_di(pg.f)[pg.ite]
    q, v = sicurezza_verso(cfg, pg.p, E.vstat[pg.ite])
    elig = np.isfinite(y) & np.isfinite(q)
    return Sig(pg.ite, q, v, elig)


def soglie(S_prec: Sig | None) -> dict:
    """90° e 80° percentile di q sulle previsioni fuori campione della piega precedente (righe ammissibili)."""
    if S_prec is None:
        return {10: np.nan, 20: np.nan}
    qr = S_prec.q[S_prec.elig]
    if qr.size == 0:
        return {10: np.nan, 20: np.nan}
    return {10: float(np.quantile(qr, 0.90)), 20: float(np.quantile(qr, 0.80))}


class Uscita:
    """Esiti nel verso relativo scelto e costi corrispondenti, per le posizioni delle righe di un insieme di esiti."""

    def __init__(self, M, E: Esiti, E_corto: Esiti | None = None):
        self.E, self.Ec = E, (E_corto if E_corto is not None else E)
        self.c, self.cc = E.costi(M), self.Ec.costi(M)
        self.riga = E.riga

    def prendi(self, pos: np.ndarray, v: np.ndarray) -> dict:
        lungo = v > 0
        E, Ec, c, cc = self.E, self.Ec, self.c, self.cc
        return {"lordo": np.where(lungo, E.Lp[pos], Ec.Lm[pos]), "usc": np.where(lungo, E.Up[pos], Ec.Um[pos]),
                "cin_t": np.where(lungo, c["in_t"][pos], cc["in_t"][pos]),
                "cin_m": np.where(lungo, c["in_m"][pos], cc["in_m"][pos]),
                "cout_t": np.where(lungo, c["p_t"][pos], cc["m_t"][pos]),
                "cout_m": np.where(lungo, c["p_m"][pos], cc["m_m"][pos]),
                "mm": np.where(lungo, c["mm"][pos], cc["mm"][pos]),
                "ref": np.where(lungo, E.ref[pos], Ec.ref[pos])}


def operazioni(M, S: Sig, U: Uscita, soglia: float) -> dict:
    """Operazioni del livello: righe di test ammissibili con q >= soglia, in ordine di tempo, una posizione alla volta."""
    vuoto = {k: np.zeros(0) for k in ("pos", "v", "riga", "usc", "lordo", "cin_t", "cin_m", "cout_t", "cout_m", "mm",
                                      "net_t", "net_m", "dollari", "lato_abs")}
    if not np.isfinite(soglia):
        return vuoto
    sel = np.flatnonzero(S.elig & (S.q >= soglia) & (S.v != 0))
    if sel.size == 0:
        return vuoto
    pos, v = S.ite[sel], S.v[sel]
    o = U.prendi(pos, v)
    riga = U.riga[pos]
    keep = NB.sequenza(riga, o["usc"], o["lordo"], v, o["cin_t"], o["cout_t"])
    pos, v, riga = pos[keep], v[keep], riga[keep]
    o = {k: a[keep] for k, a in o.items()}
    net_t = o["lordo"] - o["cin_t"] - o["cout_t"]
    net_m = o["lordo"] - o["cin_m"] - o["cout_m"]
    return {"pos": pos, "v": v, "riga": riga, "usc": o["usc"], "lordo": o["lordo"], "cin_t": o["cin_t"],
            "cin_m": o["cin_m"], "cout_t": o["cout_t"], "cout_m": o["cout_m"], "mm": o["mm"], "net_t": net_t,
            "net_m": net_m, "dollari": net_t * o["mm"], "lato_abs": v * o["ref"]}


def riassunto_operazioni(o: dict, S: Sig) -> dict:
    n = int(o["pos"].size)
    nt = float(np.mean(o["net_t"]) * 1e4) if n else float("nan")
    nm = float(np.mean(o["net_m"]) * 1e4) if n else float("nan")
    return {"n": n, "nt_bps": nt, "nm_bps": nm}
