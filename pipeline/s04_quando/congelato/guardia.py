"""``TestNellaSelezione``: l'errore che la guardia delle righe di selezione solleva (estratto senza modifiche da
``research/s04_quando/modello_v2/passi.py``, emendamento di percorso dello Stadio 4, classe E/F)."""
from __future__ import annotations


class TestNellaSelezione(RuntimeError):
    """Una funzione di selezione ha ricevuto righe che non sono di adattamento o di validazione."""
