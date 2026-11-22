"""Quanto serve ai bersagli, dalle uscite dello step 3 dell'asset (``prep.parquet``).

* prezzi: log OHLC aggiustati sulla serie R (salto di roll tolto), contratto di ricerca (codice intero), roll, tempi;
* ``atr60``: ATR orario dello step 3 (atr60_pct / 100, già in unità di log);
* ``atr1d``: ATR giornaliero = media dei range log (massimo high − minimo low) delle 14 sessioni chiuse prima della
  sessione della riga, serie R; NaN finché non ci sono 14 sessioni. Usa solo sessioni finite: è noto alla decisione;
* ``costo``: costo per lato alla riga in frazione del nozionale = costo_lato + mezzo_spread dello step 3 (COSTI_IBKR,
  quote Databento del contratto negoziato); NaN dove lo step 3 non ha la quota, col suo motivo;
* ``sessione`` (datetime64[D]) e ``riempito``.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.comune.config import ConfigError
from pipeline.s01_dati.prep.piantato import Prezzi

COLONNE_PREP = ["ts", "sessione", "riempito", "roll", "contratto_ricerca", "lo", "lh", "ll", "lc", "atr60_pct",
                "costo_lato", "mezzo_spread"]
SESSIONI_ATR1D = 14


@dataclass(frozen=True)
class Dati:
    """Prezzi, scale, costo per lato, sessione e minuti riempiti delle righe dello step 3."""

    M: Prezzi
    atr60: np.ndarray
    atr1d: np.ndarray
    costo: np.ndarray
    sessione: np.ndarray
    riempito: np.ndarray

    @property
    def n(self) -> int:
        return int(self.M.ts.size)

    def copia(self) -> "Dati":
        """Copia profonda dei prezzi (i controlli perturbano il futuro senza toccare l'originale)."""
        return replace(self, M=self.M.copia())


def atr_giornaliero(lh: np.ndarray, ll: np.ndarray, sessione: np.ndarray, sessioni: int = SESSIONI_ATR1D) -> np.ndarray:
    """Media dei range log delle ``sessioni`` sessioni chiuse prima di quella della riga (NaN finché mancano)."""
    us, inv = np.unique(sessione, return_inverse=True)
    hi = np.full(us.size, -np.inf)
    lo = np.full(us.size, np.inf)
    np.maximum.at(hi, inv, lh)
    np.minimum.at(lo, inv, ll)
    rng = hi - lo
    media = np.full(us.size, np.nan)
    if us.size > sessioni:
        cs = np.lib.stride_tricks.sliding_window_view(rng[:-1], sessioni).sum(axis=1) / sessioni
        media[sessioni:] = cs
    return media[inv]


def da_tabella(tab: pa.Table) -> Dati:
    """Dati dei bersagli da una tabella con le colonne di ``prep.parquet``."""
    mancanti = sorted(set(COLONNE_PREP) - set(tab.column_names))
    if mancanti:
        raise ConfigError(f"colonne dello step 3 assenti: {mancanti}")
    ts = tab.column("ts").cast(pa.int64()).to_numpy()
    if not np.all(np.diff(ts) > 0):
        raise ConfigError("righe dello step 3 non ordinate o duplicate")
    contr = tab.column("contratto_ricerca").cast(pa.string()).combine_chunks().dictionary_encode()
    codice = contr.indices.to_numpy(zero_copy_only=False).astype(np.int64)

    def col(c: str) -> np.ndarray:
        return tab.column(c).to_numpy(zero_copy_only=False)
    M = Prezzi(ts=ts, contratto=codice, roll=col("roll").astype(bool), lo=col("lo").astype(np.float64),
               lh=col("lh").astype(np.float64), ll=col("ll").astype(np.float64), lc=col("lc").astype(np.float64))
    sess = tab.column("sessione").cast(pa.int32()).to_numpy(zero_copy_only=False).astype("datetime64[D]")
    return Dati(M=M, atr60=col("atr60_pct").astype(np.float64) / 100.0,
                atr1d=atr_giornaliero(M.lh, M.ll, sess),
                costo=col("costo_lato").astype(np.float64) + col("mezzo_spread").astype(np.float64),
                sessione=sess, riempito=col("riempito").astype(bool))


def da_file(p: Path) -> Dati:
    """Dati dei bersagli da ``prep.parquet`` (solo le colonne che servono)."""
    try:
        return da_tabella(pq.read_table(p, columns=COLONNE_PREP))
    except OSError as e:
        raise ConfigError(f"{p}: lettura fallita ({e})") from e
