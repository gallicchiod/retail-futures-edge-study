"""Ingressi dello Stadio 3: i prezzi di ``prep.parquet`` (uscita dello stadio 1.4) con la maschera dura dell'esame
(``esame_dal`` della config: nessuna riga ≥ quell'istante entra in memoria) e le righe di decisione a griglia.

Le funzioni congelate della ricerca vogliono un oggetto con ``D`` (prezzi, scala atr60, costo, sessione), ``riga`` (righe di
decisione), ``cumroll()``; ``Contesto`` è quell'oggetto, costruito qui dalle stesse colonne e con le stesse conversioni di
``research.target_sistema.dati.carica_prezzi`` (test di identità al bit su dati veri).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from pipeline.comune.config import ConfigError
from pipeline.comune.taglio import taglio_ns
from pipeline.s03_etichette.congelato.barriere_dati import COLONNE_PREP, Dati, da_tabella
from pipeline.s03_etichette.congelato.famiglie import PASSO_GRIGLIA as PASSO_GRIGLIA_RICERCA

NS_MIN = 60_000_000_000


class EsameAperto(RuntimeError):
    """Una riga con istante ≥ ``esame_dal`` è arrivata in memoria."""


def controlla_esame(ts_ns: np.ndarray, esame_ns: int, cosa: str) -> None:
    """Errore duro se un istante ≥ ``esame_dal`` è in ``ts_ns``."""
    if ts_ns.size and int(ts_ns.max()) >= esame_ns:
        raise EsameAperto(f"{cosa}: istante massimo {int(ts_ns.max())} >= esame_dal {esame_ns}")


def leggi_prep_mascherato(percorso: Path, esame_ns: int, colonne: list[str] | None = None) -> pa.Table:
    """Lettura di ``prep.parquet`` con filtro ``ts < esame_dal`` in lettura (mai lettura intera e filtro dopo), poi controllo
    del massimo."""
    cols = list(dict.fromkeys((colonne if colonne is not None else COLONNE_PREP) + ["ts"]))
    try:
        tipo = pq.read_schema(percorso).field("ts").type
        valore = pa.scalar(esame_ns, type=pa.int64()).cast(tipo) if pa.types.is_timestamp(tipo) else pa.scalar(esame_ns, type=tipo)
        tab = pq.read_table(percorso, columns=cols, filters=[("ts", "<", valore)])
    except OSError as e:
        raise ConfigError(f"{percorso}: lettura fallita ({e})") from e
    if tab.num_rows:
        controlla_esame(np.array([pc.max(tab.column("ts").cast(pa.int64())).as_py()], np.int64), esame_ns, percorso.name)
    return tab


@dataclass
class Contesto:
    """Quanto serve alle funzioni congelate delle etichette (e alla misura) per un mercato."""

    nome: str
    D: Dati
    ts: np.ndarray
    sessione: np.ndarray
    riempito: np.ndarray
    riga: np.ndarray
    esame_ns: int
    X: np.ndarray | None = None
    colonne: list[str] = field(default_factory=list)
    _cumroll: np.ndarray | None = field(default=None, repr=False)

    def cumroll(self) -> np.ndarray:
        """Somma cumulata dei roll con uno zero davanti (le funzioni congelate la usano per finestre senza roll)."""
        if self._cumroll is None:
            self._cumroll = np.r_[0, np.cumsum(self.D.M.roll.astype(np.int64))]
        return self._cumroll


def righe_di_decisione(ts: np.ndarray, riempito: np.ndarray, passo_minuti: int) -> np.ndarray:
    """Tavola delle righe: minuto UTC multiplo di ``passo_minuti`` e barra vera (riempito = falso)."""
    minuto = (ts // NS_MIN) % 60
    return np.flatnonzero((minuto % passo_minuti == 0) & ~riempito).astype(np.int64)


def carica_contesto(mercato: str, percorso_prep: Path, esame_dal: str, passo_tavola_minuti: int) -> Contesto:
    """Prezzi e tavola delle righe di un mercato dal ``prep.parquet`` dello stadio 1.4, fino a ``esame_dal`` escluso."""
    esame_ns = taglio_ns(esame_dal)
    tab = leggi_prep_mascherato(percorso_prep, esame_ns)
    D = da_tabella(tab)
    controlla_esame(D.M.ts, esame_ns, f"{mercato} prezzi")
    riga = righe_di_decisione(D.M.ts, D.riempito, passo_tavola_minuti)
    return Contesto(nome=mercato, D=D, ts=D.M.ts, sessione=D.sessione, riempito=D.riempito, riga=riga, esame_ns=esame_ns)
