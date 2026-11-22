"""Inizializzatori deterministici per l'LSTM.

`keras.initializers.Orthogonal` — il recurrent_initializer di default dell'LSTM
— non e' deterministico nemmeno col seed: la QR e' definita a meno del segno
delle colonne. Era la causa del training non riproducibile.

Dettaglio e misure: docs/DIFETTO_DETERMINISMO_20260901.md
"""
from __future__ import annotations

from typing import Any

import keras
import numpy as np


@keras.saving.register_keras_serializable(package="gold")
class OrtogonaleDeterministico(keras.initializers.Initializer):
    """`Orthogonal` con la QR resa canonica: stessa matrice a ogni esecuzione.

    Args:
        gain: fattore di scala applicato alla matrice ortogonale.
        seed: seme dello stream dedicato che genera la matrice di partenza.
    """

    def __init__(self, gain: float = 1.0, seed: int = 42) -> None:
        self.gain = float(gain)
        self.seed = int(seed)

    def __call__(self, shape: Any, dtype: Any = None) -> Any:
        """Genera la matrice ortogonale per `shape`.

        Raises:
            ValueError: se la forma richiesta ha meno di due dimensioni.
        """
        if len(shape) < 2:
            raise ValueError(
                f"OrtogonaleDeterministico richiede almeno 2 dimensioni, ricevuto {shape}")
        righe = 1
        for d in shape[:-1]:
            righe *= int(d)
        colonne = int(shape[-1])

        rng = np.random.default_rng(self.seed)
        piatta = (righe, colonne) if righe >= colonne else (colonne, righe)
        a = rng.standard_normal(piatta)

        q, r = np.linalg.qr(a)
        # CONVENZIONE DI SEGNO: senza questa riga la QR e' definita a meno del
        # segno delle colonne e il risultato cambia col kernel che la calcola.
        # E' esattamente il difetto che questo inizializzatore chiude.
        d = np.diag(r)
        q = q * np.sign(np.where(d == 0, 1.0, d))

        if righe < colonne:
            q = q.T
        return keras.ops.cast(self.gain * q.reshape(shape), dtype or "float32")

    def get_config(self) -> dict:
        """Configurazione serializzabile (necessaria per ricaricare il modello)."""
        return {"gain": self.gain, "seed": self.seed}
