"""Periodo dopo il taglio chiuso (delega, regola 9): ogni violazione ferma lo step, non si filtra in silenzio.

Due controlli distinti, perché in DEF il filtro veniva prima dell'asserzione e l'asserzione non poteva scattare
(``DEF/common.py:177-178``):

* sulla fonte, dal piè di pagina del parquet: se il file contiene anche una sola riga ≥ taglio, errore (le fonti
  Databento sono state scaricate con fine esclusa al 2025-09-28 e finiscono il 26/09);
* su ogni tabella che entra in un calcolo e su ogni uscita.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pyarrow.parquet as pq


class TaglioViolato(RuntimeError):
    """Un dato con istante ≥ taglio è entrato nel calcolo o sta in una fonte che si legge."""


def taglio_ns(testo: str) -> int:
    """Taglio della config («…+00:00») in nanosecondi UTC."""
    ts = pd.Timestamp(testo)
    if ts.tzinfo is None:
        raise TaglioViolato(f"taglio senza fuso: {testo}")
    return int(ts.tz_convert("UTC").value)


def massimo_dal_pie_di_pagina(fonte: pq.ParquetFile, colonna: str) -> int:
    """Istante massimo (ns UTC) di una colonna temporale dalle statistiche dei row group; errore se mancano."""
    md = fonte.metadata
    nomi = [md.schema.column(j).path for j in range(md.num_columns)]
    if colonna not in nomi:
        raise TaglioViolato(f"colonna {colonna} assente dalla fonte")
    j = nomi.index(colonna)
    massimo = None
    for i in range(md.num_row_groups):
        st = md.row_group(i).column(j).statistics
        if st is None or not st.has_min_max:
            raise TaglioViolato(f"row group {i}: statistiche di {colonna} assenti, taglio non verificabile")
        valore = pd.Timestamp(st.max)
        valore = valore.tz_localize("UTC") if valore.tzinfo is None else valore.tz_convert("UTC")
        massimo = valore.value if massimo is None else max(massimo, valore.value)
    if massimo is None:
        raise TaglioViolato("fonte vuota")
    return int(massimo)


def verifica_fonte(fonte: pq.ParquetFile, colonna: str, taglio: int, nome: str) -> int:
    """Errore se la fonte contiene righe ≥ taglio; restituisce il massimo trovato."""
    massimo = massimo_dal_pie_di_pagina(fonte, colonna)
    if massimo >= taglio:
        raise TaglioViolato(f"{nome}: la fonte arriva a {pd.Timestamp(massimo, tz='UTC')}, oltre il taglio "
                            f"{pd.Timestamp(taglio, tz='UTC')}: lo step non la legge")
    return massimo


def verifica(ts_ns: np.ndarray, taglio: int, cosa: str) -> None:
    """Errore se un istante ≥ taglio entra in un calcolo o in un'uscita."""
    if ts_ns.size and int(np.max(ts_ns)) >= taglio:
        raise TaglioViolato(f"{cosa}: istante {pd.Timestamp(int(np.max(ts_ns)), tz='UTC')} oltre il taglio")
