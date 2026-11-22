"""Equivalenza con DEF, colonna per colonna, su un mese: misura e basta (la tabella di DEF si legge e non si tocca).

DEF tiene una riga ogni 5 minuti della sua griglia (riempita anche nei giorni speciali e attraverso le pause): il
confronto è sulle righe con lo stesso ts. Per ogni colonna: righe comuni, NaN solo da una parte, differenza assoluta
(massima, p99, mediana) anche in unità della deviazione standard di DEF, correlazione, quota di valori identici in
float32 e quota entro 10⁻⁴ deviazioni standard. Il catalogo dice quali colonne cambiano versione e perché.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from pipeline.comune.config import ConfigError, carica, sha256_file


def _stat(a: np.ndarray, b: np.ndarray) -> dict:
    fa, fb = np.isfinite(a), np.isfinite(b)
    both = fa & fb
    out = {"righe_comuni": int(a.size), "nan_solo_nostri": int((~fa & fb).sum()), "nan_solo_def": int((fa & ~fb).sum()),
           "entrambi_finiti": int(both.sum())}
    if both.sum() < 2:
        return out
    x, y = a[both].astype(np.float64), b[both].astype(np.float64)
    d = np.abs(x - y)
    scala = float(np.std(y))
    out.update({"diff_max": float(d.max()), "diff_p99": float(np.percentile(d, 99)), "diff_mediana": float(np.median(d)),
                "scala_def_std": scala, "diff_max_in_std": float(d.max() / scala) if scala > 0 else None,
                "diff_p99_in_std": float(np.percentile(d, 99) / scala) if scala > 0 else None,
                "correlazione": float(np.corrcoef(x, y)[0, 1]) if np.std(x) > 0 and scala > 0 else None,
                "quota_identiche_float32": float(np.mean(a[both] == b[both])),
                "quota_entro_1e-4_std": float(np.mean(d <= 1e-4 * scala)) if scala > 0 else None})
    return out


def confronta(asset: str, cartella: Path, da: str, a: str, escludi_sessioni: list[str]) -> dict:
    """Confronto delle righe con ts in [da, a) fra ``cartella/input.parquet`` e la tabella di DEF."""
    cfg = carica(asset)
    desc = cfg.attivo["input"]["confronto_def"]
    p_def, p_man = Path(desc["tabella"]), Path(desc["manifest"])
    try:
        atteso = json.loads(p_man.read_text(encoding="utf-8"))["file"][p_def.name]
    except (OSError, json.JSONDecodeError, KeyError) as e:
        raise ConfigError(f"manifesto di DEF non leggibile: {p_man} ({e})") from e
    sha_def = sha256_file(p_def)
    if sha_def != atteso:
        raise ConfigError(f"{p_def.name}: sha256 diverso dal manifesto di DEF")
    noi = pq.read_table(cartella / "input.parquet")
    cat = json.loads((cartella / "catalogo.json").read_text(encoding="utf-8"))
    t0, t1 = pd.Timestamp(da, tz="UTC").value, pd.Timestamp(a, tz="UTC").value
    ts_n = noi.column("ts").cast("int64").to_numpy()
    pf = pq.ParquetFile(p_def)
    ts_d = pf.read(columns=["ts"]).column("ts").cast("int64").to_numpy()
    sel_d = np.flatnonzero((ts_d >= t0) & (ts_d < t1))
    sel_n = np.flatnonzero((ts_n >= t0) & (ts_n < t1))
    comuni, i_n, i_d = np.intersect1d(ts_n[sel_n], ts_d[sel_d], return_indices=True)
    righe_n, righe_d = sel_n[i_n], sel_d[i_d]
    sess = noi.column("ts").to_pandas().iloc[righe_n].dt.tz_convert("America/Chicago")
    etichetta = (sess + pd.Timedelta(hours=7)).dt.date.astype(str).to_numpy()
    tieni = ~np.isin(etichetta, escludi_sessioni)
    colonne = [c for c in cat["colonne"] if c in pf.schema_arrow.names]
    voci = {}
    for c in colonne:
        a_n = noi.column(c).to_numpy()[righe_n]
        b_d = pf.read(columns=[c]).column(c).to_numpy()[righe_d]
        voci[c] = {"versione": cat["voci"][c]["versione"], "tutte": _stat(a_n, b_d),
                   "senza_sessioni_escluse": _stat(a_n[tieni], b_d[tieni])}
    mancanti = [c for c in cat["colonne"] if c not in pf.schema_arrow.names]
    return {"asset": asset, "intervallo_utc": [da, a], "tabella_def": str(p_def), "sha256_def": sha_def,
            "righe_def_nel_intervallo": int(sel_d.size), "righe_nostre_nel_intervallo": int(sel_n.size),
            "righe_comuni": int(comuni.size), "righe_def_senza_riga_nostra": int(sel_d.size - comuni.size),
            "sessioni_escluse_nel_secondo_confronto": escludi_sessioni, "righe_comuni_senza_escluse": int(tieni.sum()),
            "colonne_nostre_assenti_in_def": mancanti, "colonne": voci}
