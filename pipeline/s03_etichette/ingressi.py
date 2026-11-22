"""Colonne d'ingresso della misura dello Stadio 3: dalle 93 di ``input.parquet`` (stadio 2) le 23 della base di volatilità e
orologio, tre di calendario noto in anticipo e le 42 rappresentanti di ``cluster.json`` (quattro delle quali, le colonne dello
zigzag corretto, si calcolano dai prezzi). Stesso ordine e stesse conversioni di ``research.target_sistema.dati`` e di
``research.s03_etichette.r1_comune.con_calendario`` (test di identità al bit su dati veri).

Il modello di base prende le prime ``n_base`` = 26 colonne, il pieno tutte le 68. **Nessuna colonna di etichetta può stare qui**
(``controlla_nessuna_etichetta``): né fra le 93 di ``input.parquet`` né fra le colonne della misura.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from pipeline.comune.config import RADICE_REPO, ConfigError, sha256_file
from pipeline.s03_etichette.dati import Contesto, controlla_esame, leggi_prep_mascherato
from pipeline.s03_etichette.parametri import FAMIGLIE, Parametri
from pipeline.s03_etichette.congelato import zigzag as T
from pipeline.s03_etichette.congelato import ingressi_misura as RC


def rappresentanti(p: Parametri) -> list[str]:
    """Le 42 rappresentanti di ``cluster.json`` (file con sha256 dichiarato in config)."""
    cl = p.sezione("ingressi")["cluster"]
    percorso = RADICE_REPO / cl["file"]
    if sha256_file(percorso) != cl["sha256"]:
        raise ConfigError(f"{percorso}: sha256 diverso da quello dichiarato in s03_etichette.json")
    rapp = json.loads(percorso.read_text(encoding="utf-8"))[cl["campo"]]
    if len(rapp) != int(cl["attese"]) or len(set(rapp)) != len(rapp):
        raise ConfigError(f"cluster.json: {len(rapp)} rappresentanti, attese {cl['attese']} distinte")
    return list(rapp)


def colonne_base_23(p: Parametri, mercato: str) -> list[str]:
    ing = p.sezione("ingressi")
    partner = ing["partner_rv60"][mercato]
    return list(ing["base_comune"]) + [f"x_rv60_{x}" for x in partner] + list(ing["base_orologio"])


def colonne_pieno(p: Parametri, mercato: str) -> list[str]:
    """Le 68 colonne: base 23, calendario 3, le 42 rappresentanti."""
    ing = p.sezione("ingressi")
    cols = colonne_base_23(p, mercato) + list(ing["calendario"]) + rappresentanti(p)
    if len(cols) != int(ing["n_pieno"]) or len(set(cols)) != len(cols):
        raise ConfigError(f"{mercato}: {len(cols)} colonne d'ingresso, attese {ing['n_pieno']} distinte")
    return cols


def controlla_nessuna_etichetta(colonne_ingresso: list[str], colonne_input_step2: list[str], p: Parametri) -> None:
    """Errore duro se il nome di una colonna d'ingresso (le 93 dello stadio 2 o quelle della misura) coincide con un'etichetta,
    una sua cella o un'uscita gemella dell'etichetta (Lp, Lm, Up, Um, ref, vstat, conc, impl, esito)."""
    nomi = {c.nome for f in FAMIGLIE for c in p.celle_etichetta(f, "esteso")} | set(FAMIGLIE)
    vietati = nomi | {"y", "Lp", "Lm", "Up", "Um", "ref", "vstat", "conc", "impl", "esito", "c_in", "c_p", "c_m", "c_mm"}
    for nome, cols in (("colonne d'ingresso della misura", colonne_ingresso), ("colonne di input.parquet (stadio 2)", colonne_input_step2)):
        trovate = sorted(set(cols) & vietati)
        if trovate:
            raise ConfigError(f"{nome}: colonne di etichetta fra gli ingressi: {trovate}")
        derivate = [c for c in cols if any(c.startswith(f"{n}_") for n in nomi)]
        if derivate:
            raise ConfigError(f"{nome}: colonne con il nome di un'etichetta: {derivate}")


def carica_X(p: Parametri, ctx: Contesto, percorso_input: Path) -> Contesto:
    """Riempie ``ctx.X`` (float32, righe della tavola × 68) e ``ctx.colonne``. Legge ``input.parquet`` con la maschera dell'esame;
    le quattro colonne dello zigzag corretto si calcolano dai prezzi con le funzioni congelate della ricerca."""
    ing = p.sezione("ingressi")
    cols = colonne_pieno(p, ctx.nome)
    pivot = list(ing["colonne_pivot"])
    cal = list(ing["calendario"])
    controlla_nessuna_etichetta(cols, _nomi_input(percorso_input), p)
    rapp = rappresentanti(p)
    da_leggere = [c for c in colonne_base_23(p, ctx.nome) + rapp if c not in pivot]
    tab = leggi_prep_mascherato(percorso_input, ctx.esame_ns, da_leggere)
    ts_in = tab.column("ts").cast("int64").to_numpy()
    if ts_in.size != ctx.ts.size or not np.array_equal(ts_in, ctx.ts):
        raise ConfigError(f"{ctx.nome}: la griglia di input.parquet non coincide con quella di prep.parquet")
    controlla_esame(ts_in, ctx.esame_ns, f"{ctx.nome} input")
    base = colonne_base_23(p, ctx.nome)
    X = np.full((ctx.riga.size, len(cols)), np.nan, np.float32)
    for c in da_leggere:
        j = cols.index(c)
        X[:, j] = tab.column(c).to_numpy(zero_copy_only=False)[ctx.riga]
    del tab
    if len(base) != RC.N_BASE_R2:
        raise ConfigError(f"base di {len(base)} colonne, attese {RC.N_BASE_R2}")
    pf = colonne_zigzag(ctx.D, ctx.riga, float(ing["zigzag_x"]))
    for c in pivot:
        X[:, cols.index(c)] = pf[c]
    del pf
    cal_vals = RC.colonne_calendario(ctx.ts[ctx.riga])
    for k, c in enumerate(cal):
        X[:, cols.index(c)] = cal_vals[:, k]
    if cols[: int(ing["n_base"])] != base + cal:
        raise ConfigError(f"{ctx.nome}: le prime {ing['n_base']} colonne non sono base + calendario")
    ctx.X, ctx.colonne = np.ascontiguousarray(X), cols
    return ctx


def colonne_zigzag(D, riga: np.ndarray, x: float) -> dict[str, np.ndarray]:
    """Le quattro colonne dello zigzag corretto (``piv_tipo``, ``piv_dist``, ``piv_minuti``, ``piv_ritr``) alle righe ``riga``,
    float32 con NaN dove non finite: le funzioni congelate ``tecniche.pivot_zigzag`` e ``pivot_feature``. Causali: un pivot si
    conferma solo dopo che il prezzo si è mosso di x·atr60 nel verso opposto (test per troncamento)."""
    piv = T.pivot_zigzag(D, x)
    with np.errstate(all="ignore"):
        pf = T.pivot_feature(SimpleNamespace(piv=piv, D=D), riga)
    return {c: np.where(np.isfinite(pf[c]), pf[c], np.nan).astype(np.float32) for c in ("piv_tipo", "piv_dist", "piv_minuti", "piv_ritr")}


def gruppi_per_shap(asset: str, colonne: list[str]) -> dict[str, list[str]]:
    """{"VOL": [...], "OROLOGIO": [...]} per lo SHAP: i gruppi di ``comune.json → input.gruppi`` (VOL: nomi e prefisso x_rv60_;
    CLOCK = OROLOGIO della tavola) applicati alle colonne della misura. Uguali ai gruppi del manifest della tavola della ricerca
    (test sui tre mercati)."""
    from pipeline.comune.config import carica
    g = carica(asset).comune["input"]["gruppi"]
    vol = [c for c in colonne if c in g["VOL"]["nomi"] or any(c.startswith(x) for x in g["VOL"]["prefissi"])]
    return {"VOL": vol, "OROLOGIO": [c for c in colonne if c in g["CLOCK"]["nomi"]]}


def _nomi_input(percorso_input: Path) -> list[str]:
    import pyarrow.parquet as pq
    return list(pq.read_schema(percorso_input).names)
