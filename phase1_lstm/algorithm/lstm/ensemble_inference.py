"""Inferenza ENSEMBLE — media dichiarata di K modelli sullo stesso frame.

Design: docs/DESIGN_ENSEMBLE_E5_20260822.md. Regole:
  - le colonne di PROBABILITÀ si mediano (media semplice: scelta misurata sul
    pilota 22/08, stabilità 0,683 vs mediana 0,396);
  - le colonne DERIVATE per confronto/argmax si RICALCOLANO dalle medie,
    mai si mediano;
  - ogni colonna prodotta dall'inferenza che non appartiene al contratto è
    ERRORE DURO: si estende il contratto con decisione scritta, non si
    indovina.
Il percorso a modello singolo resta invariato: questo modulo entra solo se
l'overlay dell'asset dichiara il blocco `ensemble`.
"""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

import numpy as np
import pandas as pd

# Contratto colonne d'inferenza (gold_live._apply_lstm_inference).
COLONNE_MEDIA: tuple[str, ...] = (
    "lstm_pivot_prob", "lstm_score", "lstm_buy_prob", "lstm_sell_prob",
    "lstm_confidence_weight", "lstm_dir_prob_0", "lstm_dir_prob_1",
    "lstm_dir_prob_2",
)
COLONNE_DERIVATE: tuple[str, ...] = (
    "pivot_direction_binary", "lstm_direction_pred",
    # pivot_score := clip(lstm_pivot_prob) — ricalcolata dalla media con la
    # stessa funzione SSOT (algorithm/utils/pivot_score.py), mai mediata.
    "pivot_score",
)
# Colonne CATEGORICHE da probabilità non persistite: voto di maggioranza
# (22/08: verificato che il replay di catena NON le consuma — nessun
# riferimento in dual_engine_orchestrator / canonical_replay /
# unified_edge_policy; servono solo alla policy live opzionale v4).
COLONNE_VOTO: tuple[str, ...] = (
    "pivot_quality_tier_pred",
)


def apply_ensemble_inference(system, df: pd.DataFrame,
                             model_files: Sequence[str | Path]) -> pd.DataFrame:
    """Esegue `system._apply_lstm_inference` per ognuno dei K modelli
    dichiarati, media le probabilità e ricalcola le derivate.

    Args:
        system: GoldLiveSystem già inizializzato (fornisce cm e la mappatura
            head→colonne di `_apply_lstm_inference`, che NON si duplica qui).
        df: frame di mercato già passato da `_ensure_lstm_input_features`.
        model_files: percorsi ai `lstm_model.keras` dei K modelli, ordine
            dichiarato dall'overlay.

    Returns:
        Il frame annotato con le colonne d'ensemble.

    Raises:
        SystemExit: modello assente/non caricabile, colonna fuori contratto,
            o colonna presente solo in una parte dei modelli.
    """
    from algorithm.lstm.lstm_model import LSTMGoldPredictor

    if len(model_files) < 2:
        raise SystemExit("ensemble: servono almeno 2 modelli dichiarati")
    colonne_input = set(df.columns)
    modello_originale = system._lstm_model
    esiti: list[pd.DataFrame] = []
    try:
        for mf in model_files:
            mf = Path(mf)
            if not mf.exists():
                raise SystemExit(f"ensemble: modello assente: {mf}")
            candidato = LSTMGoldPredictor(system.cm, verbose=False)
            if not candidato.load_model(str(mf)):
                raise SystemExit(f"ensemble: load_model fallito: {mf}")
            system._lstm_model = candidato
            esiti.append(system._apply_lstm_inference(df.copy()))
    finally:
        system._lstm_model = modello_originale

    base = esiti[0].copy()
    nuove = set(base.columns) - colonne_input
    for e in esiti[1:]:
        if (set(e.columns) - colonne_input) != nuove:
            raise SystemExit("ensemble: i modelli producono insiemi di colonne "
                             "diversi — non mediabile senza decisione scritta")
    fuori = sorted(c for c in nuove
                   if c not in COLONNE_MEDIA and c not in COLONNE_DERIVATE
                   and c not in COLONNE_VOTO)
    if fuori:
        raise SystemExit(
            f"ensemble: colonne d'inferenza fuori contratto: {fuori} — "
            f"estendere COLONNE_MEDIA/COLONNE_DERIVATE/COLONNE_VOTO con "
            f"decisione scritta")

    for c in COLONNE_MEDIA:
        if c not in nuove:
            continue
        base[c] = pd.concat([pd.to_numeric(e[c], errors="coerce")
                             for e in esiti], axis=1).mean(axis=1)

    # Derivate dalle MEDIE (stessa semantica di gold_live:3822 / :3845).
    if "pivot_direction_binary" in nuove:
        base["pivot_direction_binary"] = np.where(
            pd.to_numeric(base["lstm_sell_prob"], errors="coerce").to_numpy(float)
            > pd.to_numeric(base["lstm_buy_prob"], errors="coerce").to_numpy(float),
            1, 0)
    if "lstm_direction_pred" in nuove:
        probs = base[["lstm_dir_prob_0", "lstm_dir_prob_1",
                      "lstm_dir_prob_2"]].to_numpy(float)
        base["lstm_direction_pred"] = np.argmax(probs, axis=1)
    if "pivot_score" in nuove:
        from algorithm.utils.pivot_score import standardize_pivot_score
        base = standardize_pivot_score(base, overwrite=True)
    for c in COLONNE_VOTO:
        if c not in nuove:
            continue
        mat = np.stack([pd.to_numeric(e[c], errors="coerce").to_numpy(float)
                        for e in esiti])
        voti = np.full(mat.shape[1], np.nan)
        for i in range(mat.shape[1]):
            col = mat[:, i]
            col = col[np.isfinite(col)]
            if len(col):
                vals, counts = np.unique(col.astype(int), return_counts=True)
                voti[i] = float(vals[np.argmax(counts)])  # pareggi: classe minore
        base[c] = voti
    return base


def resolve_ensemble_model_files(ens_cfg: dict, tid: str,
                                 root: Path) -> list[Path]:
    """Risolve i template `{tid}` dell'overlay in percorsi assoluti."""
    files = [root / t.format(tid=tid) for t in ens_cfg["model_files"]]
    return files
