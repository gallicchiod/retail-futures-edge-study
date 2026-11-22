"""5.4 Uscite dello Stadio 5 per lo Stadio 6 (schema fisso, SWEEP_PIANO_v2.md sezione 4): per ogni piega ``uscite/F<anno>/`` con ``V_d2.parquet``, ``V_base.parquet`` (solo MNQ,
MGC), ``quanto.parquet`` e i JSON di soglie, calibratori, selezione e SHAP; alla radice ``verso.json``, ``misure.json`` e ``manifest.json``.

Le tabelle (``tabella_v_d2``, ``tabella_v_base``, ``tabella_quanto``) sono copiate byte per byte da ``research/s05_quanto_verso/sw_lavori.py`` (classe F; un test confronta i nodi
AST con gli originali): il confronto al bit con lo sweep sta in ``verifica.py``."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pyarrow as pa

from pipeline.comune.manifesto import scrivi_json
from pipeline.s04_quando.congelato import candidati as CA
from pipeline.s04_quando.uscite import nativo
from pipeline.s05_quanto_verso.congelato import costanti as BC
from pipeline.s05_quanto_verso.congelato import verso as BV

NOME_D2, NOME_BASE, NOME_QUANTO = "V_d2", "V_base", "M59"


def _righe_comuni(mondo: "CA.Mondo", rp: "CA.RighePiega", blocco: np.ndarray, f: int, candidato: str, cella: str, calibratore: str) -> dict:
    righe = np.union1d(rp.tutte_train, rp.test_tutte)
    is_test = np.zeros(mondo.n, bool)
    is_test[rp.test_tutte] = True
    n = righe.size
    return {"_righe": righe, "ts": mondo.ts[righe].astype(np.int64), "riga": mondo.riga[righe].astype(np.int64), "piega": np.full(n, BC.ANNO_FOLD[f], np.int16),
            "candidato": np.full(n, candidato), "cella": np.full(n, cella), "is_test": is_test[righe], "blocco_interno": blocco[righe], "calibratore": np.full(n, calibratore)}


def tabella_v_d2(mondo: "CA.Mondo", rp3: "CA.RighePiega", y3: np.ndarray, yv: np.ndarray, cl: dict, blocco: np.ndarray, f: int) -> pa.Table:
    """``V_d2.parquet``: ``s_*`` grezze (OOF del blocco sull'allenamento, modello finale sulla prova), ``p_*`` calibrate, ``p_up_cond``, ``y_classi`` (-1/0/+1, NaN dove manca),
    ``y_q``, ``y_v``."""
    c = _righe_comuni(mondo, rp3, blocco, f, NOME_D2, str(cl["indice"]), cl["calibrazione"]["tipo"])
    r = c.pop("_righe")
    s, p = cl["p_raw"], cl["p_cal"]
    return pa.table({"ts": c["ts"], "riga": c["riga"], "piega": c["piega"], "candidato": c["candidato"], "cella": c["cella"], "is_test": c["is_test"], "blocco_interno": c["blocco_interno"],
                     "s_scende": s[r, 0], "s_niente": s[r, 1], "s_sale": s[r, 2], "p_scende": p[r, 0], "p_niente": p[r, 1], "p_sale": p[r, 2], "p_up_cond": BV.p_sale_condizionata(p[r]),
                     "y_classi": np.where(np.isfinite(y3[r]), y3[r] - 1.0, np.nan), "y_q": mondo.yq[r], "y_v": yv[r], "calibratore": c["calibratore"]})


def tabella_v_base(mondo: "CA.Mondo", rp: "CA.RighePiega", y: np.ndarray, base: dict, blocco: np.ndarray, f: int) -> pa.Table:
    """``V_base.parquet``: ``score_verso`` grezzo, ``p_up`` calibrata, ``y_verso`` (1 su, 0 giu')."""
    c = _righe_comuni(mondo, rp, blocco, f, NOME_BASE, str(base["indice"]), base["calibrazione"]["tipo"])
    r = c.pop("_righe")
    return pa.table({"ts": c["ts"], "riga": c["riga"], "piega": c["piega"], "candidato": c["candidato"], "cella": c["cella"], "is_test": c["is_test"], "blocco_interno": c["blocco_interno"],
                     "score_verso": base["score"][r], "p_up": base["p_cal"][r], "y_verso": y[r], "y_q": mondo.yq[r], "calibratore": c["calibratore"]})


def tabella_quanto(mondo: "CA.Mondo", rpm: "CA.RighePiega", q: dict, qq: dict, blocco: np.ndarray, f: int) -> pa.Table:
    """``quanto.parquet``: ``yhat_m`` (OOF sull'allenamento, finale sulla prova), ``q10`` / ``q50`` / ``q90`` (finali sulla prova; NaN sull'allenamento: nessuna previsione fuori piega
    dei quantili), ``y_m``."""
    c = _righe_comuni(mondo, rpm, blocco, f, NOME_QUANTO, str(q["indice"]), "nessuno")
    r = c.pop("_righe")
    qv = np.full((mondo.n, 3), np.nan)
    qv[rpm.test_tutte] = qq["q"]
    return pa.table({"ts": c["ts"], "riga": c["riga"], "piega": c["piega"], "candidato": c["candidato"], "cella": c["cella"], "is_test": c["is_test"], "blocco_interno": c["blocco_interno"],
                     "yhat_m": q["yhat"][r], "q10": qv[r, 0], "q50": qv[r, 1], "q90": qv[r, 2], "y_m": mondo.ym[r]})


# ------------------------------------------------------------------------------------------------ nuovo codice dell'integrazione
FILE_VERSO = ("V_d2.parquet", "V_base.parquet", "soglie_s.json")
FILE_COMUNI = ("quanto.parquet", "calibratori.json", "selezione.json", "shap_top.json")


def cartella_piega(radice: Path, anno: int) -> Path:
    return radice / "uscite" / f"F{anno}"


def uscite_attese(anni: list[int], con_verso: bool) -> list[str]:
    """Nomi (relativi alla cartella di uscita) dei file che lo stadio scrive per un mercato; ``manifest.json`` non ne fa parte. I mercati senza verso (MES) non hanno ``V_*``."""
    per_piega = (FILE_VERSO if con_verso else ()) + FILE_COMUNI
    return ["misure.json", "verso.json"] + [f"uscite/F{anno}/{n}" for anno in anni for n in per_piega]


def scrivi_tabella(tab: pa.Table, percorso: Path) -> None:
    """Scrive un parquet (zstd) creando la cartella."""
    import pyarrow.parquet as pq
    percorso.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(tab, percorso, compression="zstd")


def scrivi_json_nativo(obj: dict, percorso: Path) -> None:
    """JSON di uscita in Python puro (numpy -> int/float/list, non finiti -> null), scrittura atomica."""
    scrivi_json(nativo(obj), percorso)
