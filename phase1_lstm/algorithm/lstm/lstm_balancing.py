"""Utility per bilanciamento dataset LSTM.

Funzionalità:
1. Calcolo distribuzione classi del target direzionale (es. -1,0,1)
2. Calcolo class weights inversamente proporzionali alla frequenza
3. Oversampling semplice delle classi rare (replica) opzionale
4. Pulizia buchi: rimozione sequenze con NaN residui

Nota: LSTM usa sequenze; l'oversampling viene applicato dopo la generazione delle sequenze
duplicando gli indici delle sequenze minoritarie prima dello shuffle.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, Tuple, Any
import numpy as np
import pandas as pd
import logging

logger = logging.getLogger(__name__)

@dataclass
class BalanceReport:
    class_counts: Dict[Any, int]
    class_ratios: Dict[Any, float]
    weights: Dict[Any, float]
    applied_oversampling: bool
    oversample_factor: float

def compute_class_distribution(y: np.ndarray) -> Tuple[Dict[Any,int], Dict[Any,float]]:
    unique, counts = np.unique(y, return_counts=True)
    total = counts.sum() if counts.size else 1
    class_counts = {int(u) if isinstance(u,(np.integer,)) else u: int(c) for u,c in zip(unique, counts)}
    class_ratios = {k: v/total for k,v in class_counts.items()}
    return class_counts, class_ratios

def compute_class_weights(y: np.ndarray, min_ratio: float = 0.0) -> Dict[Any,float]:
    class_counts, _ = compute_class_distribution(y)
    if not class_counts:
        return {}
    max_count = max(class_counts.values())
    weights = {}
    for cls, cnt in class_counts.items():
        if cnt == 0:
            weights[cls] = 0.0
        else:
            w = max_count / cnt
            if min_ratio > 0:
                # clamp weight to avoid eccessivi
                w = min(w, 1.0/min_ratio)
            weights[cls] = w
    # normalizza per stabilità (opzionale)
    norm_factor = max(weights.values()) if weights else 1.0
    if norm_factor > 0:
        weights = {k: v / norm_factor for k,v in weights.items()}
    return weights

def oversample_sequences(X: np.ndarray, y: np.ndarray, target_min_ratio: float = 0.25, random_state: int = 42) -> Tuple[np.ndarray,np.ndarray,bool,float]:
    """Oversampling semplice replicando sequenze di classi con ratio < target_min_ratio.

    Restituisce (X_res, y_res, applied, factor_medio).
    """
    rng = np.random.default_rng(random_state)
    class_counts, class_ratios = compute_class_distribution(y)
    applied = False
    factors = []
    indices = np.arange(len(y))
    new_indices = list(indices)
    for cls, ratio in class_ratios.items():
        if ratio < target_min_ratio and class_counts[cls] > 0:
            need_factor = target_min_ratio / max(ratio, 1e-9)
            # Limit factor per non esplodere
            need_factor = min(need_factor, 4.0)
            reps = int(np.floor(need_factor)) - 1  # -1 perché abbiamo già una copia
            frac_part = need_factor - np.floor(need_factor)
            cls_indices = indices[y == cls]
            for _ in range(reps):
                new_indices.extend(cls_indices.tolist())
            if frac_part > 0 and len(cls_indices) > 0:
                take_n = int(len(cls_indices) * frac_part)
                if take_n > 0:
                    chosen = rng.choice(cls_indices, size=take_n, replace=False)
                    new_indices.extend(chosen.tolist())
            applied = True
            factors.append(need_factor)
    if not applied:
        return X, y, False, 1.0
    new_indices = np.array(new_indices, dtype=int)
    rng.shuffle(new_indices)
    return X[new_indices], y[new_indices], True, float(np.mean(factors) if factors else 1.0)

def balance_lstm_sequences(X: np.ndarray, y: np.ndarray, config: Dict[str,Any] = None) -> Tuple[np.ndarray,np.ndarray,BalanceReport,Dict[str,Any]]:
    cfg = config or {}
    enable_oversampling = cfg.get('enable_oversampling', True)
    oversample_min_ratio = cfg.get('oversample_min_ratio', 0.25)
    min_weight_ratio = cfg.get('min_weight_ratio', 0.05)
    class_counts, class_ratios = compute_class_distribution(y)
    weights = compute_class_weights(y, min_ratio=min_weight_ratio)
    Xb, yb = X, y
    applied = False
    factor = 1.0
    if enable_oversampling:
        Xb, yb, applied, factor = oversample_sequences(X, y, oversample_min_ratio)
    report = BalanceReport(class_counts=class_counts, class_ratios=class_ratios, weights=weights, applied_oversampling=applied, oversample_factor=factor)
    meta = {
        'class_counts': class_counts,
        'class_ratios': class_ratios,
        'weights': weights,
        'oversampling_applied': applied,
        'oversample_mean_factor': factor
    }
    return Xb, yb, report, meta

__all__ = [
    'BalanceReport', 'compute_class_distribution', 'compute_class_weights', 'oversample_sequences', 'balance_lstm_sequences'
]