"""Permutazione di sessioni dentro l'anno del null secondario di B3 (calendario, ``pi_{r,Y}``, sorgenti delle righe): estratta senza modifiche
da ``research/s03_etichette/r1_comune.py`` (classe F; il file di origine non cambia). ``sorgenti_replica`` usa ``ME.sorgenti_griglia``
(``permutazione_sessioni.py``)."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from pipeline.s04_quando.congelato import permutazione_sessioni as ME

SEME = 20261026
ORDINE_ANNI = (2019, 2020, 2021, 2022, 2023, 2017, 2018)


def anno_di(ts: np.ndarray) -> np.ndarray:
    return ts.astype("datetime64[ns]").astype("datetime64[Y]").astype(np.int64) + 1970


def date_per_anno(ts: np.ndarray, sessione: np.ndarray) -> dict[int, np.ndarray]:
    """Date di sessione (datetime64[D], ordinate, uniche) delle righe con ts nell'anno Y, per ogni anno presente."""
    a = anno_di(ts)
    return {int(y): np.unique(sessione[a == y]).astype("datetime64[D]") for y in np.unique(a)}


def permutazioni(cal: dict[int, np.ndarray], r: int) -> dict[int, np.ndarray]:
    """pi_{r,Y} per la replica r: ``rng = default_rng(SEME + r)``, una ``rng.permutation(m_Y)`` per anno nell'ordine
    2019..2023, poi 2017, 2018 (sezione 5.1). Gli anni di prova coincidono con le estrazioni b = r del null A della fase B."""
    rng = np.random.default_rng(SEME + r)
    return {y: rng.permutation(cal[y].size).astype(np.int32) for y in ORDINE_ANNI}


_BASE_ANNO = 1_000_000


def sorgenti_replica(ts: np.ndarray, sessione: np.ndarray, min_sess: np.ndarray, righe: np.ndarray,
                     cal: dict[int, np.ndarray], perm: dict[int, np.ndarray]) -> np.ndarray:
    """Per ogni riga di decisione ``righe`` la posizione della riga d'origine: stesso minuto di sessione nella sessione
    ``pi_{r,Y}(data)`` dello stesso anno Y del ts (unita' = (anno del ts, data di sessione)), -1 se la data d'origine non
    esiste nel mercato. Usa ``mescola.sorgenti_griglia`` (congelata)."""
    a = anno_di(ts)
    giorno = sessione.astype("datetime64[D]").astype(np.int64)
    prox = (a - 2017) * _BASE_ANNO + giorno
    us = np.unique(prox)
    src = np.full(us.size, -1, np.int64)
    ya, gd = us // _BASE_ANNO + 2017, us % _BASE_ANNO
    for y in np.unique(ya):
        if int(y) not in perm:
            raise ValueError(f"anno {y} fuori dal calendario del null")
        m = ya == y
        cd = cal[int(y)].astype("datetime64[D]").astype(np.int64)
        pos = np.searchsorted(cd, gd[m])
        if not np.array_equal(cd[np.minimum(pos, cd.size - 1)], gd[m]):
            raise RuntimeError(f"anno {y}: sessione del mercato assente dal calendario")
        orig = cd[perm[int(y)][pos]]
        target = (int(y) - 2017) * _BASE_ANNO + orig
        idx = np.minimum(np.searchsorted(us, target), us.size - 1)
        src[m] = np.where(us[idx] == target, idx, -1)
    proxy = SimpleNamespace(sessione=prox.astype("datetime64[D]"), min_sess=min_sess)
    return ME.sorgenti_griglia(proxy, righe, src)


def quota_senza_origine(ts: np.ndarray, righe: np.ndarray, sorg: np.ndarray) -> dict[int, float]:
    """Quota di righe senza origine per anno (avviso se > 2 %)."""
    a = anno_di(ts[righe])
    return {int(y): float(np.mean(sorg[a == y] < 0)) for y in np.unique(a)}
