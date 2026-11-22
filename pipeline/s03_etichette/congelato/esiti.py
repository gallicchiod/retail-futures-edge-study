"""Contenitore delle etichette e degli esiti di una configurazione su un insieme di righe di decisione.

Per ogni riga: etichetta ``y``, orientamento ``ref`` (+1 per le configurazioni a griglia, verso dell'evento per MR, FP,
RV), verso statico ``vstat`` (0 = nessuna operazione), lordo e riga d'uscita dell'operazione nel verso +1 (``Lp``,
``Up``) e nel verso -1 (``Lm``, ``Um``) rispetto al riferimento. Per le configurazioni a griglia il riferimento e'
assoluto (Lp = lungo, Lm = corto); per gli eventi e' relativo al verso dell'evento. I costi e il nozionale si leggono dal
mercato alle righe ``c_in``, ``c_p``, ``c_m``, ``c_mm``: per i dati veri sono la riga di decisione e le righe d'uscita;
per i mescolati sono le righe d'origine (FASE0_PROGETTO §4.6)."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq


@dataclass
class Esiti:
    riga: np.ndarray
    y: np.ndarray
    ref: np.ndarray
    vstat: np.ndarray
    Lp: np.ndarray
    Lm: np.ndarray
    Up: np.ndarray
    Um: np.ndarray
    c_in: np.ndarray = None
    c_p: np.ndarray = None
    c_m: np.ndarray = None
    c_mm: np.ndarray = None
    y_pieghe: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.c_in is None:
            self.c_in = self.riga
            self.c_p = self.Up
            self.c_m = self.Um
            self.c_mm = self.riga

    @property
    def n(self) -> int:
        return int(self.riga.size)

    def y_di(self, piega: int) -> np.ndarray:
        """Etichetta della piega (LS_sweep ha un'etichetta per piega, le altre una sola)."""
        return self.y_pieghe.get(piega, self.y)

    def costi(self, mercato) -> dict:
        """Costi taker e maker all'ingresso e all'uscita di entrambi i versi, e nozionale, letti dal mercato."""
        def prendi(a: np.ndarray, righe: np.ndarray) -> np.ndarray:
            out = np.full(righe.size, np.nan)
            ok = righe >= 0
            out[ok] = a[righe[ok]]
            return out
        return {"in_t": prendi(mercato.taker, self.c_in), "in_m": prendi(mercato.maker, self.c_in),
                "p_t": prendi(mercato.taker, self.c_p), "p_m": prendi(mercato.maker, self.c_p),
                "m_t": prendi(mercato.taker, self.c_m), "m_m": prendi(mercato.maker, self.c_m),
                "mm": prendi(mercato.mid, self.c_mm) * prendi(mercato.mult, self.c_mm)}

    def a_tabella(self) -> pa.Table:
        cols = {"riga": self.riga.astype(np.int64), "y": self.y, "ref": self.ref.astype(np.int8),
                "vstat": self.vstat.astype(np.int8), "Lp": self.Lp, "Lm": self.Lm, "Up": self.Up.astype(np.int64),
                "Um": self.Um.astype(np.int64), "c_in": self.c_in.astype(np.int64), "c_p": self.c_p.astype(np.int64),
                "c_m": self.c_m.astype(np.int64), "c_mm": self.c_mm.astype(np.int64)}
        for f, v in self.y_pieghe.items():
            cols[f"y_piega{f}"] = v
        return pa.table(cols)

    @staticmethod
    def da_tabella(t: pa.Table) -> "Esiti":
        g = lambda c: t.column(c).to_numpy(zero_copy_only=False)
        yp = {int(c.split("piega")[1]): g(c) for c in t.column_names if c.startswith("y_piega")}
        return Esiti(riga=g("riga"), y=g("y"), ref=g("ref").astype(np.int8), vstat=g("vstat").astype(np.int8),
                     Lp=g("Lp"), Lm=g("Lm"), Up=g("Up"), Um=g("Um"), c_in=g("c_in"), c_p=g("c_p"), c_m=g("c_m"),
                     c_mm=g("c_mm"), y_pieghe=yp)

    def salva(self, percorso) -> None:
        pq.write_table(self.a_tabella(), percorso, compression="zstd")

    @staticmethod
    def carica(percorso) -> "Esiti":
        return Esiti.da_tabella(pq.read_table(percorso))
