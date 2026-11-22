"""Un thread di calcolo, davvero (ERRATA 60).

``gbm.un_thread()`` (``pipeline/s03_etichette/congelato/gbm.py``, congelato per sha) chiama ``threadpool_limits(1)``, che limita solo le librerie native GIA' CARICATE: scikit-learn
carica il suo OpenMP al primo import di ``sklearn.ensemble`` (``gbm.addestra`` lo importa dentro la funzione, dopo il limite) e un fit usa allora tutti i core (misurato l'08/11/2026:
14 thread, 13,7 s di CPU contro 1,4 s). Qui si importa prima, si limita dopo e si CONTROLLA a runtime con ``threadpool_info()``: se una libreria nativa resta a piu' di un thread
l'errore e' duro (nessun fallback). ``gbm.py`` non si tocca: l'import sta in questo modulo.
"""
from __future__ import annotations


class UnThreadNonEfficace(RuntimeError):
    """Dopo il limite una libreria nativa risulta ancora a piu' di un thread."""


def un_thread() -> None:
    """Importa scikit-learn (carica il suo OpenMP), limita ogni libreria nativa a un thread e verifica con ``threadpool_info()``; ``UnThreadNonEfficace`` se non e' vero."""
    import sklearn.ensemble  # noqa: F401  (carica l'OpenMP: il limite vale solo per le librerie gia' caricate)
    from threadpoolctl import threadpool_info, threadpool_limits
    threadpool_limits(1)
    troppe = [(i.get("internal_api"), i.get("filepath"), i.get("num_threads")) for i in threadpool_info() if int(i.get("num_threads", 1)) > 1]
    if troppe:
        raise UnThreadNonEfficace(f"un thread richiesto, ma risultano a piu' di un thread: {troppe}")
