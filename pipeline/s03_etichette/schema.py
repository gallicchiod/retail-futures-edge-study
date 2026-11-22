"""Controllo dello schema di uscita dello Stadio 3 (``pipeline/schemi/s03_etichette.json``): colonne e tipi dei file delle
etichette, chiave ``riga`` unica e crescente, valori nell'insieme dichiarato per la famiglia."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.comune.config import RADICE_PIPELINE, ConfigError

FILE_SCHEMA = RADICE_PIPELINE / "schemi" / "s03_etichette.json"
TIPI = {"int64": pa.int64(), "int8": pa.int8(), "double": pa.float64()}


def carica_schema(percorso: Path = FILE_SCHEMA) -> dict:
    try:
        d = json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError(f"{percorso}: schema illeggibile ({e})") from e
    if d.get("schema") != "schema_stadio_v1" or d.get("stadio") != "3":
        raise ConfigError(f"{percorso}: non è lo schema dello stadio 3")
    return d


def controlla_file_etichette(percorso: Path, famiglia: str, schema: dict | None = None) -> int:
    """Errore duro se colonne, tipi, chiave o valori non tornano. Restituisce il numero di righe."""
    s = schema if schema is not None else carica_schema()
    colonne = s["etichette"]["colonne"]
    sch = pq.read_schema(percorso)
    if list(sch.names) != list(colonne):
        raise ConfigError(f"{percorso.name}: colonne {sch.names} diverse da quelle dello schema {list(colonne)}")
    for nome, tipo in colonne.items():
        if sch.field(nome).type != TIPI[tipo]:
            raise ConfigError(f"{percorso.name}: la colonna {nome} è {sch.field(nome).type}, lo schema vuole {tipo}")
    t = pq.read_table(percorso, columns=["riga", "y"])
    riga = t.column("riga").to_numpy()
    if riga.size and not np.all(np.diff(riga) > 0):
        raise ConfigError(f"{percorso.name}: la chiave «riga» non è unica e strettamente crescente")
    y = t.column("y").to_numpy(zero_copy_only=False)
    valori = s["etichette"]["per_famiglia"][famiglia]["valori"]
    fin = np.isfinite(y)
    if np.isinf(y).any():
        raise ConfigError(f"{percorso.name}: etichette infinite")
    if isinstance(valori, list) and not np.isin(y[fin], np.array(valori, float)).all():
        raise ConfigError(f"{percorso.name}: valori fuori da {valori}")
    return int(riga.size)
