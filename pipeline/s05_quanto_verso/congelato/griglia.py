"""Nomi delle celle delle griglie (parametri stessi) e lista del primo passo di un livello: nodi copiati byte per byte da ``research/s05_quanto_verso/sw_griglia.py``
(SWEEP_PIANO_v2.md 6.2, classe F; un test confronta i nodi AST con gli originali). Le celle sono quelle del codice congelato (``candidati.griglia_livello``)."""
from __future__ import annotations

from pipeline.s04_quando.congelato import candidati as CA


CHIAVI = ("max_leaf_nodes", "learning_rate", "max_iter", "min_samples_leaf", "l2_regularization", "max_bins")


SIGLE = ("f", "lr", "it", "ms", "l2", "b")


def celle(livello: str) -> list[dict]:
    """Celle del primo passo del livello, nell'ordine del codice congelato."""
    return CA.griglia_livello(livello)


def nome(par: dict) -> str:
    """Nome della cella = i suoi parametri: ``f31_lr0.05_it300_ms100_l21.0_b63``."""
    return "_".join(f"{s}{par[k]}" for s, k in zip(SIGLE, CHIAVI))
