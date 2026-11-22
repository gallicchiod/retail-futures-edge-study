"""Diagnostica del determinismo del training LSTM — dove nasce la divergenza?

Due esecuzioni identiche producono modelli diversi. Le cause possibili sono tre
e vanno separate, non indovinate:

  1. INIZIALIZZAZIONE  i pesi di partenza differiscono
  2. DATI              il generatore consegna batch in ordine/contenuto diverso
  3. CALCOLO           init e dati uguali, ma il fit diverge (kernel non
                       deterministici, dropout, riduzioni in virgola mobile)

Si attiva con `DIAG_DET=1` e stampa impronte confrontabili fra processi. Non
modifica nulla: intercetta `keras.Model.fit`, misura, e lascia passare.
"""
from __future__ import annotations

import hashlib
import os

_ATTIVA = False


def _impronta(arrays) -> str:
    """sha256 stabile di una sequenza di array numpy."""
    h = hashlib.sha256()
    for a in arrays:
        import numpy as np
        a = np.ascontiguousarray(a)
        h.update(str(a.shape).encode())
        h.update(a.tobytes())
    return h.hexdigest()[:16]


def _riassumi_batch(b) -> list:
    """Estrae gli array da un batch (tupla, dict o array) in ordine stabile."""
    import numpy as np
    fuori = []
    def espandi(x):
        if isinstance(x, dict):
            for k in sorted(x):
                espandi(x[k])
        elif isinstance(x, (list, tuple)):
            for y in x:
                espandi(y)
        elif hasattr(x, "shape"):
            fuori.append(np.asarray(x))
    espandi(b)
    return fuori


def attiva(ogni: int = 100) -> None:
    """Installa le sonde su `keras.Model.fit`. Idempotente.

    Impronta i primi tre batch e poi uno ogni `ogni`: se il flusso dei dati
    diverge a meta' corsa (i pool si rinfrescano solo quando si esauriscono)
    guardare i primi tre non lo vedrebbe. In piu' registra i pesi alla fine di
    ogni epoca: cosi' si distingue «i dati divergono» da «il calcolo diverge».

    Args:
        ogni: passo di campionamento dei batch dopo i primi tre.
    """
    global _ATTIVA
    if _ATTIVA:
        return
    import keras

    fit_vero = keras.Model.fit

    def fit_sondato(self, x=None, *a, **k):
        try:
            pesi = self.get_weights()
            print(f"[DIAG] pesi INIZIALI: {_impronta(pesi)}  "
                  f"({len(pesi)} tensori, {sum(p.size for p in pesi):,} parametri)",
                  flush=True)
        except Exception as e:
            print(f"[DIAG] pesi iniziali non leggibili: {e}", flush=True)

        # il generatore si attraversa una volta sola: lo si avvolge, non lo si
        # consuma, altrimenti al fit arriverebbero batch mancanti.
        if hasattr(x, "__next__") or hasattr(x, "__iter__") and not hasattr(x, "shape"):
            sorgente = x

            def tee():
                for i, b in enumerate(sorgente):
                    if i < 3 or i % ogni == 0:
                        try:
                            print(f"[DIAG] batch {i}: {_impronta(_riassumi_batch(b))}",
                                  flush=True)
                        except Exception as e:
                            print(f"[DIAG] batch {i} non impronta: {e}", flush=True)
                    yield b
            x = tee()

        # pesi a fine di OGNI epoca: se i batch coincidono e questi no, la
        # divergenza e' nel calcolo, non nei dati.
        try:
            import keras as _k

            class _SondaEpoca(_k.callbacks.Callback):
                def on_epoch_end(self, epoch, logs=None):
                    print(f"[DIAG] pesi fine epoca {epoch}: "
                          f"{_impronta(self.model.get_weights())}  "
                          f"loss={(logs or {}).get('loss')}", flush=True)

            cbs = list(k.get("callbacks") or [])
            cbs.append(_SondaEpoca())
            k["callbacks"] = cbs
        except Exception as e:
            print(f"[DIAG] callback epoca non installata: {e}", flush=True)

        esito = fit_vero(self, x, *a, **k)
        try:
            print(f"[DIAG] pesi FINALI: {_impronta(self.get_weights())}", flush=True)
        except Exception:
            pass
        return esito

    keras.Model.fit = fit_sondato
    _ATTIVA = True
    print("[DIAG] sonde attive su keras.Model.fit", flush=True)


def attiva_se_richiesto() -> None:
    """Attiva le sonde solo se `DIAG_DET=1` — inerte in produzione."""
    if os.environ.get("DIAG_DET") == "1":
        attiva()
