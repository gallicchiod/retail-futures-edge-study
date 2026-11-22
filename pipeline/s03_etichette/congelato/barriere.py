"""Le famiglie di bersagli della delega V2 (fase C): T1-T6 e T8-T10. T7 (pivot vecchi) usa il codice storico ed è nel
livello di ricerca.

Convenzioni comuni (interfaccia dello step 3):

* decisione alla chiusura della riga t, ingresso all'open della riga t+1 (``e = lo[t+1]``), mai a un prezzo di t;
* prezzi in log sulla serie R; una finestra di H righe dopo t è valida solo se copre esattamente H minuti, stesso
  contratto di ricerca, nessun roll (``prep.colonne.finestra_valida``); altrimenti il bersaglio è NaN;
* ``atr60`` (orario) e ``atr1d`` (giornaliero, sessioni chiuse) sono noti a t; il giro stimato alla decisione è
  2 × costo per lato della riga t; i bersagli «costi inclusi» sono NaN dove manca il costo;
* barriere toccate con high e low della barra; due barriere nella stessa barra: nessuna delle due prima (classe 0 per
  il bersaglio) e, per l'esito in soldi, lo stop (prudenza); uno stop superato in apertura si esegue all'open.

Ogni famiglia offre: ``parametri()``, ``anticipo_righe``, ``tipo`` («binario», «classi» o «regressione»),
``calcola(D, righe)`` vettoriale, ``ingenua(D, i)`` riga per riga senza riusare il codice vettoriale (controllo 1),
``dipende_dall_ingresso`` (l'open di t+1 cambia il bersaglio: controllo 7) e, dove il bersaglio è l'esito di un trade,
``esito_lordo(D, righe, lato)`` e ``coerente(y, lordo, giro)`` per il controllo 7.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from pipeline.s03_etichette.congelato.barriere_dati import Dati
from pipeline.s01_dati.prep.colonne import finestra_valida

NS_MIN = 60_000_000_000


def _righe(D: Dati, righe: np.ndarray | None) -> np.ndarray:
    return np.arange(D.n) if righe is None else np.asarray(righe, dtype=np.int64)


def _valide(D: Dati, righe: np.ndarray, h: int) -> np.ndarray:
    return finestra_valida(D.M.ts, D.M.contratto, D.M.roll, righe, h)


def _finestra_ingenua(D: Dati, i: int, h: int) -> bool:
    """Le h righe dopo i: dentro i dati, minuti consecutivi, stesso contratto, nessun roll (scritta a mano)."""
    if i < 0 or i + h >= D.n:
        return False
    for k in range(1, h + 1):
        if D.M.ts[i + k] - D.M.ts[i + k - 1] != NS_MIN or D.M.contratto[i + k] != D.M.contratto[i] or D.M.roll[i + k]:
            return False
    return True


def _estremi(D: Dati, r: np.ndarray, h: int) -> tuple[np.ndarray, np.ndarray]:
    """Massimo high e minimo low delle righe t+1..t+h (righe con finestra valida)."""
    hi = np.full(r.size, -np.inf)
    lo = np.full(r.size, np.inf)
    for k in range(1, h + 1):
        hi = np.maximum(hi, D.M.lh[r + k])
        lo = np.minimum(lo, D.M.ll[r + k])
    return hi, lo


def _primi_tocchi(D: Dati, r: np.ndarray, su: np.ndarray, giu: np.ndarray, h: int) -> tuple[np.ndarray, np.ndarray]:
    """Prima k in 1..h con high ≥ su e prima k con low ≤ giu (0 se mai)."""
    k_su = np.zeros(r.size, np.int64)
    k_giu = np.zeros(r.size, np.int64)
    for k in range(1, h + 1):
        k_su[(k_su == 0) & (D.M.lh[r + k] >= su)] = k
        k_giu[(k_giu == 0) & (D.M.ll[r + k] <= giu)] = k
    return k_su, k_giu


def _prima(k_su: np.ndarray, k_giu: np.ndarray) -> np.ndarray:
    """+1 se la barriera alta viene prima, −1 se la bassa, 0 se nessuna o tutte e due nella stessa barra."""
    su = (k_su > 0) & ((k_giu == 0) | (k_su < k_giu))
    giu = (k_giu > 0) & ((k_su == 0) | (k_giu < k_su))
    return np.where(su, 1.0, np.where(giu, -1.0, 0.0))


# ------------------------------------------------------------------------------------------------ T1
@dataclass(frozen=True)
class Barriera:
    """T1 — barriera tripla direzionale, costi inclusi: dall'ingresso e, barriere a e ± (x·atr60 + giro); +1 se la
    alta è toccata prima, −1 se la bassa, 0 se nessuna entro t righe (o tutte e due nella stessa barra). Toccare una
    barriera vuol dire guadagnare x·atr60 al netto del giro stimato, nella direzione di quella barriera."""

    x: float
    t: int
    nome: str = "T1_barriera"
    tipo: str = "classi"
    dipende_dall_ingresso: bool = True

    def parametri(self) -> dict:
        return {"famiglia": self.nome, "x_atr60": self.x, "t_minuti": self.t,
                "barriere": "ingresso ± (x·atr60 + 2·costo per lato di t)"}

    @property
    def anticipo_righe(self) -> int:
        return self.t

    def _livelli(self, D: Dati, r: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        e = D.M.lo[r + 1]
        d = self.x * D.atr60[r] + 2.0 * D.costo[r]
        return e, e + d, e - d

    def _ok(self, D: Dati, righe: np.ndarray) -> np.ndarray:
        ok = _valide(D, righe, self.t)
        s = np.where(ok, righe, 0)
        return ok & np.isfinite(D.atr60[s]) & np.isfinite(D.costo[s]) & (D.atr60[s] > 0)

    def calcola(self, D: Dati, righe: np.ndarray | None = None) -> np.ndarray:
        righe = _righe(D, righe)
        y = np.full(righe.size, np.nan)
        ok = self._ok(D, righe)
        r = righe[ok]
        _e, su, giu = self._livelli(D, r)
        y[ok] = _prima(*_primi_tocchi(D, r, su, giu, self.t))
        return y

    def ingenua(self, D: Dati, i: int) -> float:
        if not _finestra_ingenua(D, i, self.t) or not (np.isfinite(D.atr60[i]) and np.isfinite(D.costo[i])
                                                       and D.atr60[i] > 0):
            return np.nan
        e = D.M.lo[i + 1]
        d = self.x * D.atr60[i] + 2.0 * D.costo[i]
        for k in range(1, self.t + 1):
            alto, basso = D.M.lh[i + k] >= e + d, D.M.ll[i + k] <= e - d
            if alto and basso:
                return 0.0
            if alto:
                return 1.0
            if basso:
                return -1.0
        return 0.0

    def esito_lordo(self, D: Dati, righe: np.ndarray, lato: float) -> tuple[np.ndarray, np.ndarray]:
        """Rendimento log del trade nel lato dato (+1 lungo, −1 corto) e riga d'uscita: presa di profitto alla
        barriera nel lato, stop alla barriera opposta (all'open se superata in apertura; stop se tutte e due nella
        stessa barra), altrimenti al close di t + t."""
        righe = np.asarray(righe, dtype=np.int64)
        out = np.full(righe.size, np.nan)
        uscita = np.full(righe.size, -1, np.int64)
        ok = self._ok(D, righe)
        r = righe[ok]
        e, su, giu = self._livelli(D, r)
        k_su, k_giu = _primi_tocchi(D, r, su, giu, self.t)
        tp_k, sl_k = (k_su, k_giu) if lato > 0 else (k_giu, k_su)
        tp_liv, sl_liv = (su, giu) if lato > 0 else (giu, su)
        tp = (tp_k > 0) & ((sl_k == 0) | (tp_k < sl_k))
        sl = (sl_k > 0) & ((tp_k == 0) | (sl_k <= tp_k))
        k = np.where(tp, tp_k, np.where(sl, sl_k, self.t))
        j = r + k
        apertura = D.M.lo[j]
        stop = np.where(lato > 0, np.minimum(sl_liv, apertura), np.maximum(sl_liv, apertura))
        prezzo = np.where(tp, tp_liv, np.where(sl, stop, D.M.lc[j]))
        out[ok] = lato * (prezzo - e)
        uscita[ok] = j
        return out, uscita

    def coerente(self, y: np.ndarray, lordo_lungo: np.ndarray, giro: np.ndarray) -> bool:
        """+1 ⇒ il lungo incassa più del giro; −1 ⇒ perde più del giro."""
        return bool(np.all(lordo_lungo[y == 1] > giro[y == 1]) and np.all(lordo_lungo[y == -1] < -giro[y == -1]))


# ------------------------------------------------------------------------------------------------ T2, T3
@dataclass(frozen=True)
class Meta:
    """T2 — meta-labeling della regola «sempre lungo»: 1 se il lungo dall'open di t+1 al close di t+h guadagna al
    netto del giro stimato, 0 altrimenti."""

    h: int
    nome: str = "T2_meta_lungo"
    tipo: str = "binario"
    dipende_dall_ingresso: bool = True

    def parametri(self) -> dict:
        return {"famiglia": self.nome, "h_minuti": self.h, "regola_primaria": "sempre lungo",
                "positivo": "lc[t+h] − lo[t+1] > 2·costo per lato di t"}

    @property
    def anticipo_righe(self) -> int:
        return self.h

    def calcola(self, D: Dati, righe: np.ndarray | None = None) -> np.ndarray:
        righe = _righe(D, righe)
        y = np.full(righe.size, np.nan)
        ok = _valide(D, righe, self.h)
        ok &= np.isfinite(D.costo[np.where(ok, righe, 0)])
        r = righe[ok]
        y[ok] = (D.M.lc[r + self.h] - D.M.lo[r + 1] > 2.0 * D.costo[r]).astype(float)
        return y

    def ingenua(self, D: Dati, i: int) -> float:
        if not _finestra_ingenua(D, i, self.h) or not np.isfinite(D.costo[i]):
            return np.nan
        return 1.0 if D.M.lc[i + self.h] - D.M.lo[i + 1] > 2.0 * D.costo[i] else 0.0

    def esito_lordo(self, D: Dati, righe: np.ndarray, lato: float) -> tuple[np.ndarray, np.ndarray]:
        righe = np.asarray(righe, dtype=np.int64)
        ok = _valide(D, righe, self.h)
        out = np.full(righe.size, np.nan)
        r = righe[ok]
        out[ok] = lato * (D.M.lc[r + self.h] - D.M.lo[r + 1])
        return out, np.where(ok, righe + self.h, -1)

    def coerente(self, y: np.ndarray, lordo_lungo: np.ndarray, giro: np.ndarray) -> bool:
        return bool(np.all((lordo_lungo > giro) == (y == 1)))


@dataclass(frozen=True)
class Rendimento:
    """T3 — rendimento log in avanti dall'open di t+1 al close di t+h (regressione; la regola lo confronta col giro)."""

    h: int
    nome: str = "T3_rendimento"
    tipo: str = "regressione"
    dipende_dall_ingresso: bool = True

    def parametri(self) -> dict:
        return {"famiglia": self.nome, "h_minuti": self.h, "valore": "lc[t+h] − lo[t+1]"}

    @property
    def anticipo_righe(self) -> int:
        return self.h

    def calcola(self, D: Dati, righe: np.ndarray | None = None) -> np.ndarray:
        righe = _righe(D, righe)
        y = np.full(righe.size, np.nan)
        ok = _valide(D, righe, self.h)
        r = righe[ok]
        y[ok] = D.M.lc[r + self.h] - D.M.lo[r + 1]
        return y

    def ingenua(self, D: Dati, i: int) -> float:
        if not _finestra_ingenua(D, i, self.h):
            return np.nan
        return float(D.M.lc[i + self.h] - D.M.lo[i + 1])

    def esito_lordo(self, D: Dati, righe: np.ndarray, lato: float) -> tuple[np.ndarray, np.ndarray]:
        righe = np.asarray(righe, dtype=np.int64)
        y = self.calcola(D, righe)
        return lato * y, np.where(np.isfinite(y), righe + self.h, -1)

    def coerente(self, y: np.ndarray, lordo_lungo: np.ndarray, giro: np.ndarray) -> bool:
        return bool(np.array_equal(y, lordo_lungo, equal_nan=True))


# ------------------------------------------------------------------------------------------------ T4, T5
@dataclass(frozen=True)
class Range:
    """T4 — 1 se il range delle righe t+1..t+h (massimo high − minimo low) supera k volte il giro stimato."""

    k: float
    h: int
    nome: str = "T4_range_su_costo"
    tipo: str = "binario"
    dipende_dall_ingresso: bool = False

    def parametri(self) -> dict:
        return {"famiglia": self.nome, "k_giri": self.k, "h_minuti": self.h,
                "positivo": "max lh − min ll di t+1..t+h > k · 2·costo per lato di t"}

    @property
    def anticipo_righe(self) -> int:
        return self.h

    def calcola(self, D: Dati, righe: np.ndarray | None = None) -> np.ndarray:
        righe = _righe(D, righe)
        y = np.full(righe.size, np.nan)
        ok = _valide(D, righe, self.h)
        ok &= np.isfinite(D.costo[np.where(ok, righe, 0)])
        r = righe[ok]
        hi, lo = _estremi(D, r, self.h)
        y[ok] = (hi - lo > self.k * 2.0 * D.costo[r]).astype(float)
        return y

    def ingenua(self, D: Dati, i: int) -> float:
        if not _finestra_ingenua(D, i, self.h) or not np.isfinite(D.costo[i]):
            return np.nan
        hi = max(D.M.lh[i + k] for k in range(1, self.h + 1))
        lo = min(D.M.ll[i + k] for k in range(1, self.h + 1))
        return 1.0 if hi - lo > self.k * 2.0 * D.costo[i] else 0.0


@dataclass(frozen=True)
class Drawdown:
    """T5 — 1 se il lungo dall'open di t+1 scende, entro t+h, sotto l'ingresso di più di s volte l'ATR giornaliero."""

    s: float
    h: int
    nome: str = "T5_drawdown"
    tipo: str = "binario"
    dipende_dall_ingresso: bool = True

    def parametri(self) -> dict:
        return {"famiglia": self.nome, "s_atr1d": self.s, "h_minuti": self.h,
                "positivo": "min ll di t+1..t+h − lo[t+1] < −s·atr1d"}

    @property
    def anticipo_righe(self) -> int:
        return self.h

    def calcola(self, D: Dati, righe: np.ndarray | None = None) -> np.ndarray:
        righe = _righe(D, righe)
        y = np.full(righe.size, np.nan)
        ok = _valide(D, righe, self.h)
        s = np.where(ok, righe, 0)
        ok &= np.isfinite(D.atr1d[s]) & (D.atr1d[s] > 0)
        r = righe[ok]
        _hi, lo = _estremi(D, r, self.h)
        y[ok] = (lo - D.M.lo[r + 1] < -self.s * D.atr1d[r]).astype(float)
        return y

    def ingenua(self, D: Dati, i: int) -> float:
        if not _finestra_ingenua(D, i, self.h) or not (np.isfinite(D.atr1d[i]) and D.atr1d[i] > 0):
            return np.nan
        lo = min(D.M.ll[i + k] for k in range(1, self.h + 1))
        return 1.0 if lo - D.M.lo[i + 1] < -self.s * D.atr1d[i] else 0.0


# ------------------------------------------------------------------------------------------------ T6
@dataclass(frozen=True)
class Regime:
    """T6 — efficienza del movimento in avanti su w righe, dall'open di t+1: |lc[t+w] − lo[t+1]| diviso la somma dei
    movimenti assoluti di close in close (il primo dall'open di t+1). Vicino a 1: tendenza; vicino a 0: inversione. Le
    classi (terzili) si fissano sull'addestramento del passo, non qui: il bersaglio è il valore."""

    w: int
    nome: str = "T6_regime_efficienza"
    tipo: str = "regressione"
    dipende_dall_ingresso: bool = True

    def parametri(self) -> dict:
        return {"famiglia": self.nome, "w_minuti": self.w, "classi": "terzili dell'addestramento del passo"}

    @property
    def anticipo_righe(self) -> int:
        return self.w

    def calcola(self, D: Dati, righe: np.ndarray | None = None) -> np.ndarray:
        righe = _righe(D, righe)
        y = np.full(righe.size, np.nan)
        ok = _valide(D, righe, self.w)
        r = righe[ok]
        e = D.M.lo[r + 1]
        cammino = np.abs(D.M.lc[r + 1] - e)
        for k in range(2, self.w + 1):
            cammino = cammino + np.abs(D.M.lc[r + k] - D.M.lc[r + k - 1])
        netto = np.abs(D.M.lc[r + self.w] - e)
        y[ok] = np.where(cammino > 0, netto / np.where(cammino > 0, cammino, 1.0), 0.0)
        return y

    def ingenua(self, D: Dati, i: int) -> float:
        if not _finestra_ingenua(D, i, self.w):
            return np.nan
        e = D.M.lo[i + 1]
        cammino = abs(D.M.lc[i + 1] - e)
        for k in range(2, self.w + 1):
            cammino += abs(D.M.lc[i + k] - D.M.lc[i + k - 1])
        return float(abs(D.M.lc[i + self.w] - e) / cammino) if cammino > 0 else 0.0


# ------------------------------------------------------------------------------------------------ T8
@dataclass(frozen=True)
class DopoPicco:
    """T8 — direzione dopo un picco di volatilità. Evento alla riga t: |lc[t] − lc[t−5]| sopra il percentile p dello
    stesso valore nelle 20 sessioni chiuse prima (noto alla chiusura di t). Sugli eventi: 1 se lc[t+h] > lo[t+1],
    0 altrimenti; NaN fuori dagli eventi. L'evento usa la barra del segnale (è un filtro causale, non il futuro)."""

    p: float
    h: int
    nome: str = "T8_dopo_picco"
    tipo: str = "binario"
    dipende_dall_ingresso: bool = True
    evento_sulla_barra_t: bool = True
    sessioni: int = 20
    passo: int = 5

    def parametri(self) -> dict:
        return {"famiglia": self.nome, "percentile": self.p, "h_minuti": self.h, "misura": "|lc[t] − lc[t−5]|",
                "soglia": "percentile delle 20 sessioni chiuse prima"}

    @property
    def anticipo_righe(self) -> int:
        return self.h

    def evento(self, D: Dati) -> np.ndarray:
        """Eventi su tutte le righe (causale: soglia dalle sessioni finite prima di quella della riga)."""
        v = np.full(D.n, np.nan)
        v[self.passo:] = np.abs(D.M.lc[self.passo:] - D.M.lc[:-self.passo])
        us, inv = np.unique(D.sessione, return_inverse=True)
        inizio = np.searchsorted(inv, np.arange(us.size), side="left")
        soglia = np.full(us.size, np.nan)
        for k in range(self.sessioni, us.size):
            x = v[inizio[k - self.sessioni]:inizio[k]]
            x = x[np.isfinite(x)]
            if x.size >= 1000:
                soglia[k] = np.quantile(x, self.p / 100.0)
        s = soglia[inv]
        return np.isfinite(v) & np.isfinite(s) & (v > s)

    def direzione(self, D: Dati, righe: np.ndarray) -> np.ndarray:
        """1 se lc[t+h] > lo[t+1] (finestra valida), senza il filtro degli eventi."""
        righe = np.asarray(righe, dtype=np.int64)
        y = np.full(righe.size, np.nan)
        ok = _valide(D, righe, self.h)
        r = righe[ok]
        y[ok] = (D.M.lc[r + self.h] > D.M.lo[r + 1]).astype(float)
        return y

    def calcola(self, D: Dati, righe: np.ndarray | None = None, evento: np.ndarray | None = None) -> np.ndarray:
        righe = _righe(D, righe)
        ev = self.evento(D) if evento is None else evento
        return np.where(ev[righe], self.direzione(D, righe), np.nan)

    def ingenua(self, D: Dati, i: int, evento: np.ndarray | None = None) -> float:
        ev = self.evento(D) if evento is None else evento
        if not ev[i] or not _finestra_ingenua(D, i, self.h):
            return np.nan
        return 1.0 if D.M.lc[i + self.h] > D.M.lo[i + 1] else 0.0

    def esito_lordo(self, D: Dati, righe: np.ndarray, lato: float) -> tuple[np.ndarray, np.ndarray]:
        righe = np.asarray(righe, dtype=np.int64)
        ok = _valide(D, righe, self.h)
        out = np.full(righe.size, np.nan)
        r = righe[ok]
        out[ok] = lato * (D.M.lc[r + self.h] - D.M.lo[r + 1])
        return out, np.where(ok, righe + self.h, -1)

    def coerente(self, y: np.ndarray, lordo_lungo: np.ndarray, giro: np.ndarray) -> bool:
        return bool(np.all((lordo_lungo > 0) == (y == 1)))


# ------------------------------------------------------------------------------------------------ T9, T10
@dataclass(frozen=True)
class TempoAlTocco:
    """T9 — tempo al primo tocco di ingresso ± x·atr60 (un lato qualunque) entro 240 righe, in classi:
    0 entro 15 minuti, 1 entro 60, 2 entro 240, 3 mai."""

    x: float
    nome: str = "T9_tempo_al_tocco"
    tipo: str = "classi"
    dipende_dall_ingresso: bool = True
    limiti: tuple[int, ...] = (15, 60, 240)

    def parametri(self) -> dict:
        return {"famiglia": self.nome, "x_atr60": self.x, "classi_minuti": list(self.limiti), "classe_mai": 3}

    @property
    def anticipo_righe(self) -> int:
        return self.limiti[-1]

    def calcola(self, D: Dati, righe: np.ndarray | None = None) -> np.ndarray:
        righe = _righe(D, righe)
        h = self.anticipo_righe
        y = np.full(righe.size, np.nan)
        ok = _valide(D, righe, h)
        s = np.where(ok, righe, 0)
        ok &= np.isfinite(D.atr60[s]) & (D.atr60[s] > 0)
        r = righe[ok]
        e = D.M.lo[r + 1]
        d = self.x * D.atr60[r]
        k_su, k_giu = _primi_tocchi(D, r, e + d, e - d, h)
        k = np.where((k_su > 0) & (k_giu > 0), np.minimum(k_su, k_giu), np.maximum(k_su, k_giu))
        y[ok] = np.where(k == 0, float(len(self.limiti)), np.searchsorted(np.array(self.limiti), k).astype(float))
        return y

    def ingenua(self, D: Dati, i: int) -> float:
        h = self.anticipo_righe
        if not _finestra_ingenua(D, i, h) or not (np.isfinite(D.atr60[i]) and D.atr60[i] > 0):
            return np.nan
        e, d = D.M.lo[i + 1], self.x * D.atr60[i]
        for k in range(1, h + 1):
            if D.M.lh[i + k] >= e + d or D.M.ll[i + k] <= e - d:
                for c, lim in enumerate(self.limiti):
                    if k <= lim:
                        return float(c)
        return float(len(self.limiti))


@dataclass(frozen=True)
class Asimmetria:
    """T10 — asimmetria fra massimo rialzo e massimo ribasso delle righe t+1..t+h dall'ingresso, in unità di atr60:
    ((max lh − e) − (e − min ll)) / atr60 (regressione)."""

    h: int
    nome: str = "T10_asimmetria"
    tipo: str = "regressione"
    dipende_dall_ingresso: bool = True

    def parametri(self) -> dict:
        return {"famiglia": self.nome, "h_minuti": self.h, "valore": "((max lh − e) − (e − min ll)) / atr60"}

    @property
    def anticipo_righe(self) -> int:
        return self.h

    def calcola(self, D: Dati, righe: np.ndarray | None = None) -> np.ndarray:
        righe = _righe(D, righe)
        y = np.full(righe.size, np.nan)
        ok = _valide(D, righe, self.h)
        s = np.where(ok, righe, 0)
        ok &= np.isfinite(D.atr60[s]) & (D.atr60[s] > 0)
        r = righe[ok]
        hi, lo = _estremi(D, r, self.h)
        e = D.M.lo[r + 1]
        y[ok] = ((hi - e) - (e - lo)) / D.atr60[r]
        return y

    def ingenua(self, D: Dati, i: int) -> float:
        if not _finestra_ingenua(D, i, self.h) or not (np.isfinite(D.atr60[i]) and D.atr60[i] > 0):
            return np.nan
        e = D.M.lo[i + 1]
        hi = max(D.M.lh[i + k] for k in range(1, self.h + 1))
        lo = min(D.M.ll[i + k] for k in range(1, self.h + 1))
        return float(((hi - e) - (e - lo)) / D.atr60[i])


# ------------------------------------------------------------------------------------------------ griglie
def griglia() -> dict[str, list]:
    """Le griglie della delega V2 (fase C), fissate qui una volta sola."""
    return {
        "T1": [Barriera(x, t) for x in (0.5, 1.0, 1.5, 2.0) for t in (15, 30, 60, 120, 240)],
        "T2": [Meta(h) for h in (60, 120, 240)],
        "T3": [Rendimento(h) for h in (15, 60, 240)],
        "T4": [Range(k, h) for k in (1.5, 2.0, 3.0) for h in (60, 240)],
        "T5": [Drawdown(s, h) for s in (0.5, 1.0, 1.5) for h in (120, 240)],
        "T6": [Regime(w) for w in (30, 60, 120)],
        "T8": [DopoPicco(p, h) for p in (85.0, 90.0, 95.0) for h in (15, 60)],
        "T9": [TempoAlTocco(x) for x in (0.5, 1.0)],
        "T10": [Asimmetria(h) for h in (60, 120, 240)],
    }
