"""Controllo dello schema di uscita dello Stadio 5 (``pipeline/schemi/s05_quanto_verso.json``): colonne e tipi di ``V_d2.parquet``, ``V_base.parquet`` e ``quanto.parquet``,
chiave ``riga`` unica e uguale nelle tabelle di una piega, ``blocco_interno`` 1-5 sull'allenamento e 0 sulla prova, probabilità in [0, 1] con somma 1 entro 1e-9, valori delle
etichette nei loro insiemi e nessun istante dell'esame."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.comune.config import RADICE_PIPELINE, ConfigError

FILE_SCHEMA = RADICE_PIPELINE / "schemi" / "s05_quanto_verso.json"
TIPI = {"int64": pa.int64(), "int16": pa.int16(), "int8": pa.int8(), "double": pa.float64(), "bool": pa.bool_(), "string": pa.string()}
TABELLE = {"V_d2.parquet": "V_d2", "V_base.parquet": "V_base", "quanto.parquet": "M59"}
SOMMA_1 = (("s_scende", "s_niente", "s_sale"), ("p_scende", "p_niente", "p_sale"))
INSIEMI = {"y_classi": (-1.0, 0.0, 1.0), "y_v": (-1.0, 1.0), "y_verso": (0.0, 1.0)}


def carica_schema(percorso: Path = FILE_SCHEMA) -> dict:
    try:
        d = json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ConfigError(f"{percorso}: schema illeggibile ({e})") from e
    if d.get("schema") != "schema_stadio_v1" or d.get("stadio") != "5":
        raise ConfigError(f"{percorso}: non è lo schema dello stadio 5")
    return d


def controlla_tabella(percorso: Path, esame_ns: int, schema: dict | None = None) -> int:
    """Errore duro se colonne, tipi, chiave o valori di una tabella non tornano. Restituisce il numero di righe."""
    s = schema if schema is not None else carica_schema()
    nome = percorso.name
    if nome not in TABELLE:
        raise ConfigError(f"{percorso}: tabella sconosciuta allo schema dello stadio 5")
    colonne = s["uscite"]["per_piega"][nome]["colonne"]
    sch = pq.read_schema(percorso)
    if list(sch.names) != list(colonne):
        raise ConfigError(f"{percorso.parent.name}/{nome}: colonne {sch.names} diverse da quelle dello schema {list(colonne)}")
    for c, tipo in colonne.items():
        if sch.field(c).type != TIPI[tipo]:
            raise ConfigError(f"{nome}: la colonna {c} è {sch.field(c).type}, lo schema vuole {tipo}")
    t = pq.read_table(percorso)
    riga = t.column("riga").to_numpy()
    if riga.size == 0 or not np.all(np.diff(riga) > 0):
        raise ConfigError(f"{nome}: la chiave «riga» è vuota o non unica e strettamente crescente")
    if int(t.column("ts").to_numpy().max()) >= esame_ns:
        raise ConfigError(f"{nome}: istante >= esame_dal")
    is_test = t.column("is_test").to_numpy(zero_copy_only=False)
    blocco = t.column("blocco_interno").to_numpy()
    if not (np.all(blocco[is_test] == 0) and np.all((blocco[~is_test] >= 1) & (blocco[~is_test] <= 5)) and is_test.any() and (~is_test).any()):
        raise ConfigError(f"{nome}: blocco_interno incoerente con is_test (prova = 0, allenamento = 1-5)")
    if set(t.column("candidato").to_pylist()) != {TABELLE[nome]}:
        raise ConfigError(f"{nome}: candidato diverso da {TABELLE[nome]}")
    for c in colonne:
        if sch.field(c).type == pa.float64() and np.isinf(t.column(c).to_numpy(zero_copy_only=False)).any():
            raise ConfigError(f"{nome}: {c} infinita")
    for gruppo in SOMMA_1:
        if all(c in colonne for c in gruppo):
            P = np.stack([t.column(c).to_numpy(zero_copy_only=False) for c in gruppo], axis=1)
            ok = np.isfinite(P).all(axis=1)
            if np.any(P[ok] < 0) or np.any(P[ok] > 1) or np.any(np.abs(P[ok].sum(axis=1) - 1.0) > 1e-9):
                raise ConfigError(f"{nome}: {gruppo} fuori da [0, 1] o con somma diversa da 1 (1e-9)")
    for c, ammessi in INSIEMI.items():
        if c in colonne:
            v = t.column(c).to_numpy(zero_copy_only=False)
            v = v[np.isfinite(v)]
            if not np.isin(v, ammessi).all():
                raise ConfigError(f"{nome}: {c} ha valori fuori da {ammessi}")
    for c in ("p_up", "p_up_cond"):
        if c in colonne:
            v = t.column(c).to_numpy(zero_copy_only=False)
            if np.isfinite(v).any() and (np.nanmin(v) < 0 or np.nanmax(v) > 1):
                raise ConfigError(f"{nome}: {c} fuori da [0, 1]")
    return int(riga.size)


def controlla_piega(cartella: Path, con_verso: bool, esame_ns: int, schema: dict | None = None) -> dict[str, int]:
    """Le tabelle di una piega (``cartella`` = ``uscite/F<anno>/``): ognuna passa ``controlla_tabella`` e tutte hanno la stessa chiave ``riga``."""
    s = schema if schema is not None else carica_schema()
    nomi = (["V_d2.parquet", "V_base.parquet"] if con_verso else []) + ["quanto.parquet"]
    righe = {n: controlla_tabella(cartella / n, esame_ns, s) for n in nomi}
    chiavi = [pq.read_table(cartella / n, columns=["riga"]).column("riga").to_numpy() for n in nomi]
    if any(not np.array_equal(chiavi[0], k) for k in chiavi[1:]):
        raise ConfigError(f"{cartella.name}: le tabelle {nomi} non hanno le stesse righe di decisione")
    return righe
