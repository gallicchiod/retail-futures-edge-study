"""Post-hoc pivot probability calibration and automatic threshold selection.

Provides two calibration strategies:
  1. **Temperature scaling** — learns a single temperature T that rescales
     logits so that ``sigmoid(logit / T)`` minimises NLL on a held-out split.
  2. **Isotonic regression** — non-parametric calibration via
     ``sklearn.isotonic.IsotonicRegression``.

Threshold selection picks the pivot-probability cut-off that achieves a
target false-positive-rate (FPR) or target precision, optionally broken
down by market regime (bull / bear / range).

Artifacts produced:
  - ``calibration.json``  — calibration method + parameters
  - ``thresholds_by_regime.json`` — per-regime threshold choices

Phase-2 / PR #6 deliverable.
"""

from __future__ import annotations

import json
import logging
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class CalibrationResult:
    """Stores the output of a calibration run."""
    method: str  # 'temperature' | 'isotonic'
    temperature: Optional[float] = None  # temperature scaling only
    ece_before: Optional[float] = None
    ece_after: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass
class ThresholdResult:
    """Threshold chosen for a single regime."""
    regime: str
    threshold: float
    metric_name: str  # e.g. 'target_fpr', 'target_precision'
    metric_value: float
    n_samples: int
    precision_at_thr: float = 0.0
    recall_at_thr: float = 0.0
    fpr_at_thr: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------------------
# ECE (Expected Calibration Error)
# ---------------------------------------------------------------------------

def expected_calibration_error(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    n_bins: int = 10,
) -> float:
    """Compute ECE with equal-width bins."""
    y_true = np.asarray(y_true, dtype=np.float64).ravel()
    y_prob = np.asarray(y_prob, dtype=np.float64).ravel()
    if y_true.size == 0:
        return 0.0

    bin_edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for i, (lo, hi) in enumerate(zip(bin_edges[:-1], bin_edges[1:])):
        if i == n_bins - 1:
            mask = (y_prob >= lo) & (y_prob <= hi)  # include 1.0 in last bin
        else:
            mask = (y_prob >= lo) & (y_prob < hi)
        if not mask.any():
            continue
        frac = mask.sum() / y_true.size
        avg_conf = y_prob[mask].mean()
        avg_acc = y_true[mask].mean()
        ece += frac * abs(avg_acc - avg_conf)
    return float(ece)


# ---------------------------------------------------------------------------
# PivotCalibrator
# ---------------------------------------------------------------------------

class PivotCalibrator:
    """Calibrate pivot probabilities and select optimal thresholds.

    Typical usage::

        cal = PivotCalibrator()
        cal_result = cal.fit(y_true_val, y_prob_val, method='temperature')
        y_prob_cal = cal.transform(y_prob_val)
        thr_results = cal.select_thresholds(
            y_true_val, y_prob_cal,
            target_fprs=[0.005, 0.01, 0.02],
        )
        cal.save(run_dir)
    """

    def __init__(self) -> None:
        self._temperature: float = 1.0
        self._isotonic: Any = None  # IsotonicRegression instance
        self._method: Optional[str] = None
        self._calibration_result: Optional[CalibrationResult] = None
        self._threshold_results: List[ThresholdResult] = []

    # ------------------------------------------------------------------
    # Fitting
    # ------------------------------------------------------------------

    def fit(
        self,
        y_true: np.ndarray,
        y_prob: np.ndarray,
        method: str = 'temperature',
        n_grid: int = 200,
    ) -> CalibrationResult:
        """Fit calibration on a held-out validation split.

        Args:
            y_true: Binary ground-truth labels (0/1).
            y_prob: Raw predicted probabilities in [0, 1].
            method: ``'temperature'`` or ``'isotonic'``.
            n_grid: Grid resolution for temperature search.

        Returns:
            A :class:`CalibrationResult` with method, parameters, and ECE.
        """
        y_true = np.asarray(y_true, dtype=np.float64).ravel()
        y_prob = np.asarray(y_prob, dtype=np.float64).ravel()

        ece_before = expected_calibration_error(y_true, y_prob)

        if method == 'isotonic':
            self._fit_isotonic(y_true, y_prob)
        else:
            self._fit_temperature(y_true, y_prob, n_grid=n_grid)

        y_cal = self.transform(y_prob)
        ece_after = expected_calibration_error(y_true, y_cal)

        self._method = method
        self._calibration_result = CalibrationResult(
            method=method,
            temperature=self._temperature if method == 'temperature' else None,
            ece_before=round(ece_before, 6),
            ece_after=round(ece_after, 6),
        )
        logger.info(
            "Calibration done (%s): ECE %.4f → %.4f%s",
            method, ece_before, ece_after,
            f" T={self._temperature:.4f}" if method == 'temperature' else '',
        )
        return self._calibration_result

    def _fit_temperature(
        self, y_true: np.ndarray, y_prob: np.ndarray, n_grid: int = 200,
    ) -> None:
        eps = 1e-7
        y_prob = np.clip(y_prob, eps, 1.0 - eps)
        logits = np.log(y_prob / (1.0 - y_prob))

        best_t = 1.0
        best_nll = float('inf')
        for t in np.linspace(0.1, 5.0, n_grid):
            probs = 1.0 / (1.0 + np.exp(-logits / t))
            probs = np.clip(probs, eps, 1.0 - eps)
            nll = -np.mean(y_true * np.log(probs) + (1.0 - y_true) * np.log(1.0 - probs))
            if nll < best_nll:
                best_nll = nll
                best_t = t

        self._temperature = float(best_t)

    def _fit_isotonic(self, y_true: np.ndarray, y_prob: np.ndarray) -> None:
        try:
            from sklearn.isotonic import IsotonicRegression
        except ImportError:
            logger.warning("sklearn not available; falling back to temperature scaling")
            self._fit_temperature(y_true, y_prob)
            self._method = 'temperature'
            return
        ir = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds='clip')
        ir.fit(y_prob, y_true)
        self._isotonic = ir

    # ------------------------------------------------------------------
    # Transform
    # ------------------------------------------------------------------

    def transform(self, y_prob: np.ndarray) -> np.ndarray:
        """Apply fitted calibration to raw probabilities."""
        y_prob = np.asarray(y_prob, dtype=np.float64).ravel()
        if self._method == 'isotonic' and self._isotonic is not None:
            return self._isotonic.transform(y_prob).astype(np.float64)
        # Temperature scaling
        eps = 1e-7
        y_prob = np.clip(y_prob, eps, 1.0 - eps)
        logits = np.log(y_prob / (1.0 - y_prob))
        return (1.0 / (1.0 + np.exp(-logits / self._temperature))).astype(np.float64)

    # ------------------------------------------------------------------
    # Threshold selection
    # ------------------------------------------------------------------

    def select_thresholds(
        self,
        y_true: np.ndarray,
        y_prob: np.ndarray,
        target_fprs: Optional[Sequence[float]] = None,
        target_precisions: Optional[Sequence[float]] = None,
        regimes: Optional[np.ndarray] = None,
    ) -> List[ThresholdResult]:
        """Select thresholds to achieve target FPR or target precision.

        If *regimes* is provided, thresholds are computed per-regime.
        Otherwise a single ``"all"`` regime is used.

        Args:
            y_true: Binary ground-truth (0/1).
            y_prob: Calibrated probabilities.
            target_fprs: List of target false-positive rates (e.g. [0.005, 0.01]).
            target_precisions: List of target precisions (e.g. [0.5, 0.7]).
            regimes: Optional array of regime labels (same length as y_true).

        Returns:
            List of :class:`ThresholdResult`.
        """
        y_true = np.asarray(y_true, dtype=np.float64).ravel()
        y_prob = np.asarray(y_prob, dtype=np.float64).ravel()

        if target_fprs is None and target_precisions is None:
            target_fprs = [0.005, 0.01, 0.02]

        if regimes is None:
            regime_labels = np.full(y_true.size, 'all')
        else:
            regime_labels = np.asarray(regimes).ravel()

        results: List[ThresholdResult] = []
        unique_regimes = np.unique(regime_labels)

        for reg in unique_regimes:
            mask = regime_labels == reg
            yt = y_true[mask]
            yp = y_prob[mask]
            n_samples = int(yt.size)

            if n_samples == 0:
                continue

            if target_fprs is not None:
                for fpr_target in target_fprs:
                    thr = self._threshold_for_fpr(yt, yp, fpr_target)
                    prec, rec, fpr = self._metrics_at_threshold(yt, yp, thr)
                    results.append(ThresholdResult(
                        regime=str(reg),
                        threshold=round(thr, 6),
                        metric_name='target_fpr',
                        metric_value=round(fpr_target, 6),
                        n_samples=n_samples,
                        precision_at_thr=round(prec, 4),
                        recall_at_thr=round(rec, 4),
                        fpr_at_thr=round(fpr, 6),
                    ))

            if target_precisions is not None:
                for prec_target in target_precisions:
                    thr = self._threshold_for_precision(yt, yp, prec_target)
                    prec, rec, fpr = self._metrics_at_threshold(yt, yp, thr)
                    results.append(ThresholdResult(
                        regime=str(reg),
                        threshold=round(thr, 6),
                        metric_name='target_precision',
                        metric_value=round(prec_target, 6),
                        n_samples=n_samples,
                        precision_at_thr=round(prec, 4),
                        recall_at_thr=round(rec, 4),
                        fpr_at_thr=round(fpr, 6),
                    ))

        self._threshold_results = results
        logger.info("Threshold selection: %d entries across %d regimes",
                     len(results), len(unique_regimes))
        return results

    @staticmethod
    def _threshold_for_fpr(
        y_true: np.ndarray, y_prob: np.ndarray, target_fpr: float,
    ) -> float:
        """Find lowest threshold that achieves FPR ≤ target_fpr."""
        negatives = y_prob[y_true < 0.5]
        if negatives.size == 0:
            return 0.5
        # Threshold = quantile of negative-class scores s.t. fraction above ≤ target_fpr
        thr = float(np.percentile(negatives, 100.0 * (1.0 - target_fpr)))
        return max(0.0, min(1.0, thr))

    @staticmethod
    def _threshold_for_precision(
        y_true: np.ndarray, y_prob: np.ndarray, target_precision: float,
    ) -> float:
        """Find lowest threshold that achieves precision ≥ target_precision."""
        thresholds = np.linspace(0.0, 1.0, 1001)
        for thr in thresholds:
            pred_pos = y_prob >= thr
            tp = ((pred_pos) & (y_true > 0.5)).sum()
            fp = ((pred_pos) & (y_true < 0.5)).sum()
            prec = tp / (tp + fp) if (tp + fp) > 0 else 1.0
            if prec >= target_precision:
                return float(thr)
        return 1.0  # unreachable precision

    @staticmethod
    def _metrics_at_threshold(
        y_true: np.ndarray, y_prob: np.ndarray, thr: float,
    ) -> tuple:
        """Return (precision, recall, fpr) at a given threshold."""
        pred_pos = y_prob >= thr
        tp = float(((pred_pos) & (y_true > 0.5)).sum())
        fp = float(((pred_pos) & (y_true < 0.5)).sum())
        fn = float(((~pred_pos) & (y_true > 0.5)).sum())
        tn = float(((~pred_pos) & (y_true < 0.5)).sum())

        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
        return precision, recall, fpr

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self, run_dir: str) -> None:
        """Save ``calibration.json`` and ``thresholds_by_regime.json``."""
        out = Path(run_dir)
        out.mkdir(parents=True, exist_ok=True)

        if self._calibration_result is not None:
            cal_path = out / 'calibration.json'
            with open(cal_path, 'w') as f:
                json.dump(self._calibration_result.to_dict(), f, indent=2)
            logger.info("Saved %s", cal_path)

        if self._threshold_results:
            thr_path = out / 'thresholds_by_regime.json'
            with open(thr_path, 'w') as f:
                json.dump([r.to_dict() for r in self._threshold_results], f, indent=2)
            logger.info("Saved %s", thr_path)

    @classmethod
    def load(cls, run_dir: str) -> 'PivotCalibrator':
        """Load calibration artifacts from *run_dir* (best-effort)."""
        obj = cls()
        cal_path = Path(run_dir) / 'calibration.json'
        if cal_path.exists():
            with open(cal_path) as f:
                d = json.load(f)
            obj._method = d.get('method', 'temperature')
            obj._temperature = float(d.get('temperature', 1.0))
            obj._calibration_result = CalibrationResult(**{
                k: v for k, v in d.items()
                if k in CalibrationResult.__dataclass_fields__
            })
        thr_path = Path(run_dir) / 'thresholds_by_regime.json'
        if thr_path.exists():
            with open(thr_path) as f:
                items = json.load(f)
            obj._threshold_results = [ThresholdResult(**r) for r in items]
        return obj

    def get_threshold_for_regime(
        self,
        regime: str,
        metric_name: str = 'target_fpr',
        metric_value: Optional[float] = None,
    ) -> Optional[float]:
        """Return the best threshold for a given regime.

        If *metric_value* is provided, returns the threshold whose
        ``metric_value`` matches exactly. Otherwise returns the threshold
        with the lowest ``fpr_at_thr`` for ``target_fpr`` metrics, or the
        highest ``precision_at_thr`` for ``target_precision`` metrics.

        Returns ``None`` if no matching entry is found.
        """
        candidates = [
            r for r in self._threshold_results
            if r.regime == regime and r.metric_name == metric_name
        ]
        if metric_value is not None:
            candidates = [r for r in candidates if abs(r.metric_value - metric_value) < 1e-9]

        if not candidates:
            return None

        if metric_name == 'target_fpr':
            best = min(candidates, key=lambda r: r.fpr_at_thr)
        else:
            best = max(candidates, key=lambda r: r.precision_at_thr)
        return best.threshold


# ---------------------------------------------------------------------------
# Standalone loader for downstream consumers (policy, OOS, etc.)
# ---------------------------------------------------------------------------

def load_calibrated_thresholds(
    run_dir: str,
    metric_name: str = 'target_fpr',
    metric_value: Optional[float] = None,
) -> Dict[str, float]:
    """Load regime-specific thresholds from ``thresholds_by_regime.json``.

    Returns a dict mapping regime label → threshold, e.g.::

        {'bull': 0.72, 'bear': 0.65, 'all': 0.68}

    If *metric_value* is provided, only entries matching that exact target are
    returned.  Otherwise the entry with the tightest FPR (or highest precision)
    per regime is selected.

    Returns an empty dict if the artifact is missing.
    """
    thr_path = Path(run_dir) / 'thresholds_by_regime.json'
    if not thr_path.exists():
        return {}

    try:
        with open(thr_path) as f:
            items = json.load(f)
    except Exception:
        return {}

    results = [ThresholdResult(**r) for r in items]
    candidates = [r for r in results if r.metric_name == metric_name]
    if metric_value is not None:
        candidates = [r for r in candidates if abs(r.metric_value - metric_value) < 1e-9]

    out: Dict[str, float] = {}
    for regime in {r.regime for r in candidates}:
        regime_entries = [r for r in candidates if r.regime == regime]
        if not regime_entries:
            continue
        if metric_name == 'target_fpr':
            best = min(regime_entries, key=lambda r: r.fpr_at_thr)
        else:
            best = max(regime_entries, key=lambda r: r.precision_at_thr)
        out[regime] = best.threshold

    return out
