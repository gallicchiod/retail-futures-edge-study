"""Permutazione a sessioni intere (``sessioni``, ``sorgenti_griglia``): estratta senza modifiche da ``research/target_sistema/mescola.py``
(classe F, sezione «confronto col caso» dello Stadio 4; il file di origine non cambia)."""
from __future__ import annotations

import numpy as np

CHIAVE = 4096


def sessioni(mercato) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(sessioni uniche in ordine, indice di sessione di ogni riga dello step 3, anno di ogni sessione)."""
    us, inv = np.unique(mercato.sessione, return_inverse=True)
    anni = us.astype("datetime64[Y]").astype(int) + 1970
    return us, inv, anni


def sorgenti_griglia(mercato, righe: np.ndarray, src: np.ndarray) -> np.ndarray:
    """Per ogni riga di decisione a griglia, la posizione della riga d'origine (stesso min_sessione nella sessione
    permutata), -1 se non esiste."""
    _us, inv, _anni = sessioni(mercato)
    s = inv[righe].astype(np.int64)
    ms = mercato.min_sess[righe].astype(np.int64)
    chiavi = s * CHIAVE + ms
    ordine = np.argsort(chiavi, kind="mergesort")
    ordinate = chiavi[ordine]
    cerca = src[s] * CHIAVE + ms
    pos = np.minimum(np.searchsorted(ordinate, cerca), ordinate.size - 1)
    trovata = ordinate[pos] == cerca
    return np.where(trovata, ordine[pos], -1)
