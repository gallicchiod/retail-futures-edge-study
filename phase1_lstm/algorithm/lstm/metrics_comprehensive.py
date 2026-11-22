"""
Comprehensive Metrics Module for LSTM Training Evaluation

This module provides a complete set of metrics for evaluating LSTM model performance,
including:
- Balanced Accuracy
- Matthews Correlation Coefficient (MCC)
- PR-AUC (Precision-Recall AUC)
- ROC-AUC (with proper class handling)
- Confusion Matrix analysis
- Per-class metrics (precision, recall, F1)
- Masked metrics for multi-task models

Addresses the issues raised in the problem statement about inadequate metrics.
"""

import numpy as np
import pandas as pd
from typing import Dict, Optional, Tuple, List
import logging
from sklearn.metrics import (
    balanced_accuracy_score,
    matthews_corrcoef,
    average_precision_score,
    roc_auc_score,
    confusion_matrix,
    precision_recall_fscore_support,
    precision_score,
    recall_score,
    f1_score,
    accuracy_score
)

logger = logging.getLogger(__name__)


class ComprehensiveMetrics:
    """Calculates comprehensive metrics for LSTM model evaluation."""
    
    @staticmethod
    def calculate_all_metrics(
        y_true: np.ndarray,
        y_pred: np.ndarray,
        y_pred_proba: Optional[np.ndarray] = None,
        threshold: float = 0.5,
        mask: Optional[np.ndarray] = None,
        task_name: str = "binary"
    ) -> Dict[str, float]:
        """
        Calculate all available metrics for binary or multi-class classification.
        
        Args:
            y_true: True labels (binary: 0/1, multi-class: class indices)
            y_pred: Predicted labels (same format as y_true)
            y_pred_proba: Predicted probabilities (for AUC metrics)
            threshold: Classification threshold (default 0.5)
            mask: Boolean mask to filter samples (e.g., for masked metrics)
            task_name: Name of the task for logging
            
        Returns:
            Dictionary with all computed metrics
        """
        metrics = {}
        
        # Apply mask if provided
        if mask is not None:
            y_true = y_true[mask]
            y_pred = y_pred[mask]
            if y_pred_proba is not None:
                y_pred_proba = y_pred_proba[mask]
        
        # Skip if no samples after masking
        if len(y_true) == 0:
            logger.warning(f"{task_name}: No samples after masking")
            return metrics
        
        try:
            # Basic counts
            metrics['n_samples'] = int(len(y_true))
            metrics['n_positive'] = int(np.sum(y_true > 0.5))
            metrics['n_negative'] = int(np.sum(y_true <= 0.5))
            metrics['positive_rate'] = float(metrics['n_positive'] / metrics['n_samples']) if metrics['n_samples'] > 0 else 0.0
            
            # Basic accuracy
            metrics['accuracy'] = float(accuracy_score(y_true, y_pred))
            
            # Balanced accuracy (handles class imbalance better)
            try:
                metrics['balanced_accuracy'] = float(balanced_accuracy_score(y_true, y_pred))
            except Exception as e:
                logger.debug(f"Balanced accuracy failed: {e}")
                metrics['balanced_accuracy'] = float('nan')
            
            # Matthews Correlation Coefficient (best for imbalanced data)
            try:
                metrics['mcc'] = float(matthews_corrcoef(y_true, y_pred))
            except Exception as e:
                logger.debug(f"MCC failed: {e}")
                metrics['mcc'] = float('nan')
            
            # Confusion matrix
            try:
                cm = confusion_matrix(y_true, y_pred)
                if cm.shape == (2, 2):
                    tn, fp, fn, tp = cm.ravel()
                    metrics['true_negatives'] = int(tn)
                    metrics['false_positives'] = int(fp)
                    metrics['false_negatives'] = int(fn)
                    metrics['true_positives'] = int(tp)
                    
                    # Specificity and sensitivity
                    metrics['specificity'] = float(tn / (tn + fp)) if (tn + fp) > 0 else 0.0
                    metrics['sensitivity'] = float(tp / (tp + fn)) if (tp + fn) > 0 else 0.0
                    metrics['recall'] = metrics['sensitivity']  # Same as sensitivity
            except Exception as e:
                logger.debug(f"Confusion matrix failed: {e}")
            
            # Precision, Recall, F1
            try:
                precision, recall, f1, support = precision_recall_fscore_support(
                    y_true, y_pred, average='binary', zero_division=0
                )
                metrics['precision'] = float(precision)
                metrics['recall'] = float(recall)
                metrics['f1'] = float(f1)
            except Exception as e:
                logger.debug(f"Precision/Recall/F1 failed: {e}")
                metrics['precision'] = float('nan')
                metrics['recall'] = float('nan')
                metrics['f1'] = float('nan')
            
            # AUC metrics (require probabilities)
            if y_pred_proba is not None:
                try:
                    # ROC-AUC
                    # For binary, use positive class probability
                    if y_pred_proba.ndim == 1 or y_pred_proba.shape[1] == 1:
                        proba_pos = y_pred_proba.flatten()
                    else:
                        # Multi-class: use probability of positive class (class 1)
                        proba_pos = y_pred_proba[:, 1] if y_pred_proba.shape[1] > 1 else y_pred_proba.flatten()
                    
                    metrics['roc_auc'] = float(roc_auc_score(y_true, proba_pos))
                    
                    # Check if AUC < 0.5 (worse than random - potential bug)
                    if metrics['roc_auc'] < 0.5:
                        logger.warning(f"⚠️ ROC-AUC {metrics['roc_auc']:.3f} < 0.5 (worse than random) - possible class inversion or bug!")
                        # Try inverted scores
                        inverted_auc = float(roc_auc_score(y_true, 1 - proba_pos))
                        if inverted_auc > 0.5:
                            logger.warning(f"   Inverted scores give AUC {inverted_auc:.3f} - scores may be inverted!")
                            metrics['roc_auc_inverted'] = inverted_auc
                
                except Exception as e:
                    logger.debug(f"ROC-AUC failed: {e}")
                    metrics['roc_auc'] = float('nan')
                
                try:
                    # PR-AUC (better for imbalanced datasets)
                    if y_pred_proba.ndim == 1 or y_pred_proba.shape[1] == 1:
                        proba_pos = y_pred_proba.flatten()
                    else:
                        proba_pos = y_pred_proba[:, 1] if y_pred_proba.shape[1] > 1 else y_pred_proba.flatten()
                    
                    metrics['pr_auc'] = float(average_precision_score(y_true, proba_pos))
                except Exception as e:
                    logger.debug(f"PR-AUC failed: {e}")
                    metrics['pr_auc'] = float('nan')
        
        except Exception as e:
            logger.error(f"Error calculating metrics for {task_name}: {e}")
        
        return metrics
    
    @staticmethod
    def calculate_multiclass_metrics(
        y_true: np.ndarray,
        y_pred: np.ndarray,
        y_pred_proba: Optional[np.ndarray] = None,
        class_names: Optional[List[str]] = None,
        mask: Optional[np.ndarray] = None
    ) -> Dict[str, any]:
        """
        Calculate metrics for multi-class classification.
        
        Args:
            y_true: True class labels (integers)
            y_pred: Predicted class labels
            y_pred_proba: Predicted probabilities for each class
            class_names: Names of classes
            mask: Boolean mask to filter samples
            
        Returns:
            Dictionary with multi-class metrics
        """
        metrics = {}
        
        # Apply mask
        if mask is not None:
            y_true = y_true[mask]
            y_pred = y_pred[mask]
            if y_pred_proba is not None:
                y_pred_proba = y_pred_proba[mask]
        
        if len(y_true) == 0:
            return metrics
        
        try:
            # Overall accuracy
            metrics['accuracy'] = float(accuracy_score(y_true, y_pred))
            
            # Balanced accuracy
            metrics['balanced_accuracy'] = float(balanced_accuracy_score(y_true, y_pred))
            
            # MCC for multi-class
            try:
                metrics['mcc'] = float(matthews_corrcoef(y_true, y_pred))
            except Exception:
                metrics['mcc'] = float('nan')
            
            # Per-class metrics
            precision, recall, f1, support = precision_recall_fscore_support(
                y_true, y_pred, average=None, zero_division=0
            )
            
            if class_names is None:
                n_classes = max(len(precision), int(y_true.max()) + 1)
                class_names = [f"class_{i}" for i in range(n_classes)]
            
            per_class = {}
            for i, name in enumerate(class_names):
                if i < len(precision):
                    per_class[name] = {
                        'precision': float(precision[i]),
                        'recall': float(recall[i]),
                        'f1': float(f1[i]),
                        'support': int(support[i])
                    }
            
            metrics['per_class'] = per_class
            
            # Macro and weighted averages
            metrics['precision_macro'] = float(precision.mean())
            metrics['recall_macro'] = float(recall.mean())
            metrics['f1_macro'] = float(f1.mean())
            
            # Weighted by class frequency
            total_support = support.sum()
            if total_support > 0:
                metrics['precision_weighted'] = float((precision * support).sum() / total_support)
                metrics['recall_weighted'] = float((recall * support).sum() / total_support)
                metrics['f1_weighted'] = float((f1 * support).sum() / total_support)
            
            # Confusion matrix
            cm = confusion_matrix(y_true, y_pred)
            metrics['confusion_matrix'] = cm.tolist()
            
        except Exception as e:
            logger.error(f"Error calculating multi-class metrics: {e}")
        
        return metrics
    
    @staticmethod
    def calculate_masked_direction_accuracy(
        y_true_direction: np.ndarray,
        y_pred_direction: np.ndarray,
        y_true_pivot: np.ndarray,
        threshold: float = 0.5
    ) -> Dict[str, float]:
        """
        Calculate direction accuracy only on positive pivot cases (masked).
        
        This is for multi-task models where direction should only be evaluated
        when a pivot is actually present.
        
        Args:
            y_true_direction: True direction labels (one-hot or class indices)
            y_pred_direction: Predicted direction (one-hot or class indices)
            y_true_pivot: True pivot labels (binary: 0/1)
            threshold: Threshold for considering pivot positive
            
        Returns:
            Dictionary with masked direction metrics
        """
        metrics = {}
        
        try:
            # Convert one-hot to class indices if needed
            if y_true_direction.ndim > 1 and y_true_direction.shape[1] > 1:
                y_true_dir_classes = np.argmax(y_true_direction, axis=1)
            else:
                y_true_dir_classes = y_true_direction.flatten()
            
            if y_pred_direction.ndim > 1 and y_pred_direction.shape[1] > 1:
                y_pred_dir_classes = np.argmax(y_pred_direction, axis=1)
            else:
                y_pred_dir_classes = y_pred_direction.flatten()
            
            # Create mask for positive pivots
            pivot_mask = y_true_pivot.flatten() > threshold
            
            metrics['total_samples'] = int(len(y_true_dir_classes))
            metrics['pivot_positive_samples'] = int(pivot_mask.sum())
            metrics['pivot_positive_rate'] = float(pivot_mask.mean()) if len(pivot_mask) > 0 else 0.0
            
            if pivot_mask.sum() == 0:
                logger.warning("No positive pivots found for masked direction accuracy")
                metrics['masked_direction_accuracy'] = float('nan')
                return metrics
            
            # Calculate accuracy only on pivot-positive cases
            y_true_masked = y_true_dir_classes[pivot_mask]
            y_pred_masked = y_pred_dir_classes[pivot_mask]
            
            metrics['masked_direction_accuracy'] = float(accuracy_score(y_true_masked, y_pred_masked))
            
            # Also calculate for each direction class (if multi-class)
            unique_classes = np.unique(y_true_masked)
            for cls in unique_classes:
                cls_mask = y_true_masked == cls
                if cls_mask.sum() > 0:
                    cls_acc = float((y_true_masked[cls_mask] == y_pred_masked[cls_mask]).mean())
                    metrics[f'masked_direction_accuracy_class_{int(cls)}'] = cls_acc
            
        except Exception as e:
            logger.error(f"Error calculating masked direction accuracy: {e}")
            metrics['masked_direction_accuracy'] = float('nan')
        
        return metrics
    
    @staticmethod
    def format_metrics_report(metrics: Dict[str, any], title: str = "Metrics Report") -> str:
        """
        Format metrics dictionary into a readable report.
        
        Args:
            metrics: Dictionary of metrics
            title: Title for the report
            
        Returns:
            Formatted string report
        """
        lines = [
            "=" * 80,
            f" {title}",
            "=" * 80,
            ""
        ]
        
        # Group metrics by category
        basic_metrics = ['n_samples', 'n_positive', 'n_negative', 'positive_rate']
        core_metrics = ['accuracy', 'balanced_accuracy', 'mcc']
        classification_metrics = ['precision', 'recall', 'f1', 'specificity', 'sensitivity']
        auc_metrics = ['roc_auc', 'pr_auc', 'roc_auc_inverted']
        confusion_metrics = ['true_positives', 'false_positives', 'true_negatives', 'false_negatives']
        
        def format_value(v):
            if isinstance(v, float):
                if np.isnan(v):
                    return "N/A"
                elif v < 0.01:
                    return f"{v:.6f}"
                else:
                    return f"{v:.4f}"
            elif isinstance(v, int):
                return f"{v:,}"
            else:
                return str(v)
        
        # Basic info
        if any(k in metrics for k in basic_metrics):
            lines.append("Basic Information:")
            lines.append("-" * 80)
            for key in basic_metrics:
                if key in metrics:
                    lines.append(f"  {key:30s}: {format_value(metrics[key])}")
            lines.append("")
        
        # Core metrics
        if any(k in metrics for k in core_metrics):
            lines.append("Core Metrics:")
            lines.append("-" * 80)
            for key in core_metrics:
                if key in metrics:
                    value = format_value(metrics[key])
                    # Add warning for problematic values
                    warning = ""
                    if key == 'balanced_accuracy' and isinstance(metrics[key], float) and metrics[key] < 0.55:
                        warning = "  ⚠️  (Near/Below Random Baseline)"
                    elif key == 'mcc' and isinstance(metrics[key], float) and abs(metrics[key]) < 0.1:
                        warning = "  ⚠️  (Very Low Correlation)"
                    lines.append(f"  {key:30s}: {value}{warning}")
            lines.append("")
        
        # Classification metrics
        if any(k in metrics for k in classification_metrics):
            lines.append("Classification Metrics:")
            lines.append("-" * 80)
            for key in classification_metrics:
                if key in metrics:
                    lines.append(f"  {key:30s}: {format_value(metrics[key])}")
            lines.append("")
        
        # AUC metrics
        if any(k in metrics for k in auc_metrics):
            lines.append("AUC Metrics:")
            lines.append("-" * 80)
            for key in auc_metrics:
                if key in metrics:
                    value = format_value(metrics[key])
                    warning = ""
                    if key == 'roc_auc' and isinstance(metrics[key], float) and metrics[key] < 0.5:
                        warning = "  ⚠️  (WORSE THAN RANDOM - CRITICAL ISSUE)"
                    elif key == 'roc_auc' and isinstance(metrics[key], float) and metrics[key] < 0.6:
                        warning = "  ⚠️  (Below Acceptable Threshold)"
                    lines.append(f"  {key:30s}: {value}{warning}")
            lines.append("")
        
        # Confusion matrix
        if any(k in metrics for k in confusion_metrics):
            lines.append("Confusion Matrix:")
            lines.append("-" * 80)
            for key in confusion_metrics:
                if key in metrics:
                    lines.append(f"  {key:30s}: {format_value(metrics[key])}")
            lines.append("")
        
        # Any remaining metrics
        displayed_keys = set(basic_metrics + core_metrics + classification_metrics + auc_metrics + confusion_metrics)
        remaining = {k: v for k, v in metrics.items() if k not in displayed_keys and not isinstance(v, dict)}
        if remaining:
            lines.append("Additional Metrics:")
            lines.append("-" * 80)
            for key, value in sorted(remaining.items()):
                lines.append(f"  {key:30s}: {format_value(value)}")
            lines.append("")
        
        lines.append("=" * 80)
        
        return "\n".join(lines)
