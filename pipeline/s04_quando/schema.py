"""Controllo dello schema di uscita dello Stadio 4 (``pipeline/schemi/s04_quando.json``): colonne e tipi di ``C1.parquet``, chiave ``riga``,
righe d'allenamento e di prova coerenti (``blocco_interno`` 1-5 sull'allenamento e 0 sulla prova) e nessun istante dell'esame."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.comune.config import RADICE_PIPELINE, ConfigError

FILE_SCHEMA = RADICE_PIPELINE / "schemi" / "s04_quando.json"
TIPI = {"int64": pa.int64(), "int16": pa.int16(), "int8": pa.int8(), "double": pa.float64(), "bool": pa.bool_(), "string": pa.string()}


def carica_schema(percorso: Path = FILE_SCHEMA) -> dict:
    try:
        d = json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError(f"{percorso}: schema illeggibile ({e})") from e
    if d.get("schema") != "schema_stadio_v1" or d.get("stadio") != "4":
        raise ConfigError(f"{percorso}: non è lo schema dello stadio 4")
    return d


def controlla_file_uscite(percorso: Path, esame_ns: int, schema: dict | None = None) -> int:
    """Errore duro se colonne, tipi, chiave o valori non tornano. Restituisce il numero di righe."""
    s = schema if schema is not None else carica_schema()
    colonne = s["uscite"]["per_piega"]["C1.parquet"]["colonne"]
    sch = pq.read_schema(percorso)
    if list(sch.names) != list(colonne):
        raise ConfigError(f"{percorso.parent.name}/{percorso.name}: colonne {sch.names} diverse da quelle dello schema {list(colonne)}")
    for nome, tipo in colonne.items():
        if sch.field(nome).type != TIPI[tipo]:
            raise ConfigError(f"{percorso.name}: la colonna {nome} è {sch.field(nome).type}, lo schema vuole {tipo}")
    t = pq.read_table(percorso)
    riga = t.column("riga").to_numpy()
    if riga.size == 0 or not np.all(np.diff(riga) > 0):
        raise ConfigError(f"{percorso.name}: la chiave «riga» è vuota o non unica e strettamente crescente")
    ts = t.column("ts").to_numpy()
    if int(ts.max()) >= esame_ns:
        raise ConfigError(f"{percorso.name}: istante >= esame_dal")
    is_test = t.column("is_test").to_numpy(zero_copy_only=False)
    blocco = t.column("blocco_interno").to_numpy()
    if not (np.all(blocco[is_test] == 0) and np.all((blocco[~is_test] >= 1) & (blocco[~is_test] <= 5)) and is_test.any() and (~is_test).any()):
        raise ConfigError(f"{percorso.name}: blocco_interno incoerente con is_test (prova = 0, allenamento = 1-5)")
    if set(t.column("candidato").to_pylist()) != {"C1"}:
        raise ConfigError(f"{percorso.name}: candidato diverso da C1")
    for c in ("score", "p_cal"):
        v = t.column(c).to_numpy(zero_copy_only=False)
        if np.isinf(v).any():
            raise ConfigError(f"{percorso.name}: {c} infinita")
    p = t.column("p_cal").to_numpy(zero_copy_only=False)
    if np.isfinite(p).any() and (np.nanmin(p) < 0 or np.nanmax(p) > 1):
        raise ConfigError(f"{percorso.name}: p_cal fuori da [0, 1]")
    return int(riga.size)
