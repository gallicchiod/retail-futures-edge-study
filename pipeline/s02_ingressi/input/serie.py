"""Serie dello step 2 costruite dal minuto dello step 1, più gli strumenti di calcolo comuni a tutte le famiglie.

Tre versioni dei prezzi, tutte ancorate alla prima riga (una correzione dopo t non cambia nulla prima di t):

* grezzi: OHLC non corretti dello step 1 (per le misure dentro una sola barra il fattore si cancella);
* R = prezzo × exp(agg_roll): tolto solo il salto di roll. Per rendimenti su più minuti, distanze da livelli e posizioni
  dentro un intervallo: il salto di riapertura è un movimento vero e resta;
* P = prezzo × exp(agg_pausa): tolti il salto di roll e il salto di riapertura dopo ogni buco non riempito. Per le
  misure di volatilità e per gli incrementi di 1 minuto: alla riga di riapertura il close precedente coincide con
  l'open, quindi true range = high − low e incremento = log(close/open), come al roll (regola unica delle pause, D3).

Le finestre contano righe della griglia, cioè minuti di sessione con dati: dopo una pausa riprendono senza NaN.
Ogni funzione usa solo righe ≤ t: il valore alla riga t non cambia se si aggiungono righe dopo (test dello spostamento).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import pyarrow as pa

from pipeline.comune.calendario import NS_MIN


@dataclass(frozen=True)
class Serie:
    """Colonne dello step 1 di un mercato, come array numpy, più le serie derivate."""

    ts: np.ndarray            # int64, ns UTC, inizio del minuto
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray             # noqa: E741 — low, come nello step 1
    c: np.ndarray
    volume: np.ndarray        # float64
    riempito: np.ndarray
    roll: np.ndarray
    dopo_pausa: np.ndarray
    agg_roll: np.ndarray
    agg_pausa: np.ndarray
    sessione: np.ndarray      # datetime64[D]
    contratto: np.ndarray     # object (codice del contratto di ricerca)

    @classmethod
    def da_tabella(cls, tab: pa.Table) -> "Serie":
        """Dal minuto dello step 1 (in memoria o letto dal parquet)."""
        def num(nome: str) -> np.ndarray:
            return tab.column(nome).to_numpy(zero_copy_only=False)
        return cls(ts=tab.column("ts").cast(pa.int64()).to_numpy(), o=num("open").astype(np.float64),
                   h=num("high").astype(np.float64), l=num("low").astype(np.float64),
                   c=num("close").astype(np.float64), volume=num("volume").astype(np.float64),
                   riempito=num("riempito").astype(bool), roll=num("roll").astype(bool),
                   dopo_pausa=num("dopo_pausa").astype(bool), agg_roll=num("agg_roll").astype(np.float64),
                   agg_pausa=num("agg_pausa").astype(np.float64),
                   sessione=tab.column("sessione").cast(pa.int32()).to_numpy().astype("datetime64[D]"),
                   contratto=np.array(tab.column("contratto").cast(pa.string()).to_pylist(), dtype=object))

    @property
    def n(self) -> int:
        return int(self.ts.size)

    # ---- serie R: salto di roll tolto
    @property
    def fattore_r(self) -> np.ndarray:
        return np.exp(self.agg_roll)

    @property
    def fattore_p(self) -> np.ndarray:
        return np.exp(self.agg_pausa)

    def prezzi(self, serie: str) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """(open, high, low, close) della serie «R» o «P»."""
        if serie == "R":
            f = self.fattore_r
        elif serie == "P":
            f = self.fattore_p
        else:
            raise ValueError(f"serie sconosciuta: {serie}")
        return self.o * f, self.h * f, self.l * f, self.c * f

    def log_prezzi(self, serie: str) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """(log open, log high, log low, log close) della serie «R» o «P»."""
        agg = {"R": self.agg_roll, "P": self.agg_pausa}[serie]
        return np.log(self.o) + agg, np.log(self.h) + agg, np.log(self.l) + agg, np.log(self.c) + agg

    def disponibile(self) -> np.ndarray:
        """Istante (ns UTC) in cui la riga esiste in tempo reale.

        Barra vera: alla sua chiusura (ts + 1 minuto). Minuto riempito: alla chiusura della prima barra vera dopo il
        buco, perché solo allora si sa che il buco è corto (allegato §5.2).
        """
        if self.n == 0:
            return np.zeros(0, np.int64)
        if self.riempito[-1]:
            raise ValueError("l'ultima riga è un minuto riempito: lo step 1 non lo produce mai")
        vere = np.flatnonzero(~self.riempito)
        prossima = vere[np.searchsorted(vere, np.arange(self.n), side="left")]
        return (self.ts[prossima] + NS_MIN).astype(np.int64)


# ------------------------------------------------------------------------------------------- strumenti comuni
def s_(x: np.ndarray) -> pd.Series:
    """Serie pandas su indice posizionale (le finestre contano righe)."""
    return pd.Series(np.asarray(x, dtype=np.float64))


def media_mobile(x: np.ndarray, n: int, minimo: int) -> np.ndarray:
    return s_(x).rolling(n, min_periods=minimo).mean().to_numpy()


def dev_std_mobile(x: np.ndarray, n: int, minimo: int) -> np.ndarray:
    return s_(x).rolling(n, min_periods=minimo).std(ddof=1).to_numpy()


def massimo_mobile(x: np.ndarray, n: int, minimo: int) -> np.ndarray:
    return s_(x).rolling(n, min_periods=minimo).max().to_numpy()


def minimo_mobile(x: np.ndarray, n: int, minimo: int) -> np.ndarray:
    return s_(x).rolling(n, min_periods=minimo).min().to_numpy()


def ritardo(x: np.ndarray, k: int) -> np.ndarray:
    """x[t − k], NaN nelle prime k righe (k ≥ 1: mai un valore dal futuro)."""
    if k < 1:
        raise ValueError("il ritardo deve essere ≥ 1")
    out = np.full(np.asarray(x).shape, np.nan)
    out[k:] = np.asarray(x, dtype=np.float64)[:-k]
    return out


def ewm_wilder(x: np.ndarray, periodo: int) -> np.ndarray:
    """Lisciatura di Wilder (alfa = 1/periodo, adjust False), che parte dal primo valore non NaN."""
    return s_(x).ewm(alpha=1.0 / periodo, adjust=False).mean().to_numpy()


def dividi(num: np.ndarray, den: np.ndarray, se_zero: float) -> np.ndarray:
    """num/den; ``se_zero`` dove den = 0 (convenzione dichiarata nel catalogo); NaN dove uno dei due è NaN."""
    num = np.asarray(num, dtype=np.float64)
    den = np.asarray(den, dtype=np.float64)
    out = np.full(np.broadcast(num, den).shape, np.nan)
    ok = np.isfinite(num) & np.isfinite(den)
    zero = ok & (den == 0)
    pieno = ok & (den != 0)
    out[pieno] = num[pieno] / den[pieno]
    out[zero] = se_zero
    return out
