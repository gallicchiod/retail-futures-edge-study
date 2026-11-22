"""4.4 Uscite dello Stadio 4 per lo Stadio 5 (schema fisso, B3_PIANO.md 3.8): per ogni piega ``uscite/F<anno>/C1.parquet`` con una riga per
riga di decisione dell'allenamento intero e della prova, più ``soglie.json``, ``calibratori.json``, ``selezione.json`` e ``shap_top.json``.

Il layout dei nomi e delle colonne è quello delle uscite della ricerca (``research/s04_quando/b_lavori.tabella_uscite`` e
``scrivi_uscite``, solo C1): il confronto al bit con la corsa B3 sta in ``verifica.py``."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.comune.manifesto import scrivi_json
from pipeline.s04_quando.congelato import candidati as CA
from pipeline.s04_quando.congelato import costanti as BC
from pipeline.s04_quando.calcolo import CANDIDATO
from pipeline.s04_quando.parametri import Parametri4

FILE_PIEGA = ("C1.parquet", "soglie.json", "calibratori.json", "selezione.json", "shap_top.json")


def nativo(o):
    """Python puro (numpy -> int/float/list) per i JSON di uscita; i non finiti diventano ``None``."""
    if isinstance(o, dict):
        return {str(k): nativo(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [nativo(v) for v in o]
    if isinstance(o, np.ndarray):
        return [nativo(v) for v in o.tolist()]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    return o


def cartella_piega(radice: Path, anno: int) -> Path:
    return radice / "uscite" / f"F{anno}"


def uscite_attese(p4: Parametri4, livello: str, repliche: bool) -> list[str]:
    """Nomi (relativi alla cartella di uscita) dei file che lo stadio scrive, per livello e repliche; ``manifest.json`` non ne fa parte."""
    return ["misure.json"] + [f"uscite/F{anno}/{n}" for anno in p4.anni for n in FILE_PIEGA] + (["caso.json"] if repliche else [])


def tabella_uscite(mondo: CA.Mondo, ris: dict) -> pa.Table:
    """``uscite/F<Y>/C1.parquet``: una riga per riga di decisione dell'allenamento intero e della prova."""
    rp: CA.RighePiega = ris["rp"]
    righe = np.union1d(rp.tutte_train, rp.test_tutte)
    blocco = np.zeros(mondo.n, np.int8)
    for b, idx in enumerate(rp.blocchi):
        blocco[idx] = b + 1
    is_test = np.zeros(mondo.n, bool)
    is_test[rp.test_tutte] = True
    c = ris["cand"]
    cella = str(ris["selezione"]["indice"])
    n = righe.size
    return pa.table({"ts": mondo.ts[righe].astype(np.int64), "riga": mondo.riga[righe].astype(np.int64),
                     "piega": np.full(n, BC.ANNO_FOLD[ris["f"]], np.int16), "candidato": np.full(n, CANDIDATO), "cella": np.full(n, cella),
                     "is_test": is_test[righe], "blocco_interno": blocco[righe], "score": c["score"][righe], "p_cal": c["p_cal"][righe],
                     "y_q": mondo.yq[righe], "y_m": mondo.ym[righe], "calibratore": np.full(n, c["calibrazione"]["tipo"])})


def scrivi_piega(mondo: CA.Mondo, ris: dict, cart: Path) -> None:
    """I cinque file di una piega."""
    cart.mkdir(parents=True, exist_ok=True)
    c = ris["cand"]
    pq.write_table(tabella_uscite(mondo, ris), cart / "C1.parquet", compression="zstd")
    scrivi_json(nativo({CANDIDATO: ris["soglie"]}), cart / "soglie.json")
    scrivi_json(nativo({CANDIDATO: {**c["calibrazione"], "parametri": CA.parametri_calibratore(c["calibratore"])}}), cart / "calibratori.json")
    scrivi_json(nativo({CANDIDATO: {**ris["selezione"], "auc_val_interna": ris["auc_val_interna"], "auc_prova": ris["auc_test"],
                                    "righe": ris["righe"], "misurabilita": ris["misurabilita"], "blocchi": ris["blocchi"]}}),
                cart / "selezione.json")
    scrivi_json(nativo({"quando": ris["shap"]}), cart / "shap_top.json")
