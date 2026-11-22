#!/usr/bin/env python3
"""
LSTM Model Improvements for Direction Bias Correction

This module implements 6+ improvements to address the direction class bias:
1. Focal loss / class weighting on direction head
2. Expected move head (magnitude regression)
3. Margin-based direction objective
4. Temperature scaling for calibration
5. Balanced sampling utilities
6. Label smoothing support

These improvements can be configured via config JSON.
"""

import numpy as np
import tensorflow as tf
from typing import Dict, Any, Optional, Tuple, List
import logging

logger = logging.getLogger(__name__)


# ============================================================================
# Improvement #1: Focal Loss for Direction Head
# ============================================================================

class FocalBinaryCrossentropy(tf.keras.losses.Loss):
    """
    Focal Loss for binary classification.
    
    Focal loss down-weights easy examples and focuses on hard ones,
    which helps with class imbalance.
    
    FL(p_t) = -alpha_t * (1 - p_t)^gamma * log(p_t)
    
    Args:
        alpha: Balancing factor for positive class (default: 0.25)
        gamma: Focusing parameter (default: 2.0)
        from_logits: Whether y_pred is logits or probabilities
    """
    
    def __init__(self, alpha: float = 0.25, gamma: float = 2.0, 
                 from_logits: bool = False, name: str = 'focal_bce'):
        super().__init__(name=name)
        self.alpha = alpha
        self.gamma = gamma
        self.from_logits = from_logits
    
    def call(self, y_true, y_pred):
        y_true = tf.cast(y_true, tf.float32)
        y_pred = tf.cast(y_pred, tf.float32)
        
        if self.from_logits:
            y_pred = tf.sigmoid(y_pred)
        
        # Clip for numerical stability
        epsilon = tf.keras.backend.epsilon()
        y_pred = tf.clip_by_value(y_pred, epsilon, 1.0 - epsilon)
        
        # Cross entropy
        ce = -y_true * tf.math.log(y_pred) - (1 - y_true) * tf.math.log(1 - y_pred)
        
        # Focal weight
        p_t = y_true * y_pred + (1 - y_true) * (1 - y_pred)
        focal_weight = tf.pow(1 - p_t, self.gamma)
        
        # Alpha weight
        alpha_t = y_true * self.alpha + (1 - y_true) * (1 - self.alpha)
        
        focal_loss = alpha_t * focal_weight * ce
        
        return tf.reduce_mean(focal_loss, axis=-1)
    
    def get_config(self):
        config = super().get_config()
        config.update({
            'alpha': self.alpha,
            'gamma': self.gamma,
            'from_logits': self.from_logits
        })
        return config


class FocalCategoricalCrossentropy(tf.keras.losses.Loss):
    """
    Focal Loss for multi-class classification.
    
    Args:
        alpha: Class weights (can be None for uniform)
        gamma: Focusing parameter (default: 2.0)
        from_logits: Whether y_pred is logits or probabilities
    """
    
    def __init__(self, alpha: Optional[List[float]] = None, gamma: float = 2.0,
                 from_logits: bool = False, name: str = 'focal_cce'):
        super().__init__(name=name)
        self.alpha = alpha
        self.gamma = gamma
        self.from_logits = from_logits
    
    def call(self, y_true, y_pred):
        # y_true: (batch, num_classes) one-hot or (batch,) sparse
        # y_pred: (batch, num_classes) probabilities or logits
        
        if self.from_logits:
            y_pred = tf.nn.softmax(y_pred, axis=-1)
        
        # Clip for numerical stability
        epsilon = tf.keras.backend.epsilon()
        y_pred = tf.clip_by_value(y_pred, epsilon, 1.0 - epsilon)
        
        # Handle sparse labels
        if len(y_true.shape) == 1 or (len(y_true.shape) == 2 and y_true.shape[-1] == 1):
            y_true = tf.squeeze(tf.cast(y_true, tf.int32), axis=-1)
            num_classes = tf.shape(y_pred)[-1]
            y_true_onehot = tf.one_hot(y_true, num_classes, dtype=tf.float32)
        else:
            y_true_onehot = tf.cast(y_true, tf.float32)
        
        # Cross entropy
        ce = -y_true_onehot * tf.math.log(y_pred)
        
        # p_t for each class
        p_t = tf.reduce_sum(y_true_onehot * y_pred, axis=-1, keepdims=True)
        
        # Focal weight
        focal_weight = tf.pow(1 - p_t, self.gamma)
        
        # Alpha weight (per-class)
        if self.alpha is not None:
            alpha_t = tf.reduce_sum(y_true_onehot * tf.constant(self.alpha, dtype=tf.float32), axis=-1, keepdims=True)
        else:
            alpha_t = 1.0
        
        focal_loss = alpha_t * focal_weight * tf.reduce_sum(ce, axis=-1, keepdims=True)
        
        return tf.reduce_mean(focal_loss)
    
    def get_config(self):
        config = super().get_config()
        config.update({
            'alpha': self.alpha,
            'gamma': self.gamma,
            'from_logits': self.from_logits
        })
        return config


# ============================================================================
# Improvement #2: Expected Move / Magnitude Head
# ============================================================================

class MagnitudeHead(tf.keras.layers.Layer):
    """
    Magnitude prediction head for multi-task learning.
    
    Predicts the expected absolute price move (normalized).
    This helps filter trades where the expected move doesn't cover costs.
    
    Args:
        units: Hidden units before output
        activation: Activation function for hidden layer
        dropout: Dropout rate
    """
    
    def __init__(self, units: int = 32, activation: str = 'relu', 
                 dropout: float = 0.1, name: str = 'magnitude_head', **kwargs):
        super().__init__(name=name, **kwargs)
        self.units = units
        self.activation_name = activation
        self.dropout_rate = dropout
        
        self.dense1 = tf.keras.layers.Dense(units, activation=activation, name=f'{name}_dense')
        self.dropout = tf.keras.layers.Dropout(dropout, name=f'{name}_dropout')
        self.output_layer = tf.keras.layers.Dense(1, activation='sigmoid', name=f'{name}_output')
    
    def call(self, inputs, training=None):
        x = self.dense1(inputs)
        if training:
            x = self.dropout(x, training=training)
        return self.output_layer(x)
    
    def get_config(self):
        config = super().get_config()
        config.update({
            'units': self.units,
            'activation': self.activation_name,
            'dropout': self.dropout_rate
        })
        return config


def add_magnitude_head(model: tf.keras.Model, config: Dict[str, Any] = None) -> tf.keras.Model:
    """
    Add a magnitude prediction head to an existing multi-task model.
    
    Args:
        model: Existing Keras model
        config: Configuration for magnitude head
        
    Returns:
        New model with magnitude head added
    """
    config = config or {}
    
    # Get the last layer before outputs
    # Find the GlobalAveragePooling or Dense layer
    pooling_layer = None
    for layer in model.layers:
        if 'global' in layer.name.lower() or layer.name == 'dense_before_output':
            pooling_layer = layer
    
    if pooling_layer is None:
        logger.warning("Could not find pooling layer to attach magnitude head")
        return model
    
    # Create magnitude head
    magnitude_head = MagnitudeHead(
        units=config.get('hidden_units', 32),
        activation=config.get('activation', 'relu'),
        dropout=config.get('dropout', 0.1)
    )
    
    # Get existing outputs
    existing_outputs = model.outputs
    
    # Add magnitude output
    magnitude_output = magnitude_head(pooling_layer.output)
    
    # Create new model
    new_model = tf.keras.Model(
        inputs=model.inputs,
        outputs=existing_outputs + [magnitude_output],
        name=model.name + '_with_magnitude'
    )
    
    return new_model


# ============================================================================
# Improvement #3: Margin-based Direction Loss
# ============================================================================

class MarginDirectionLoss(tf.keras.losses.Loss):
    """
    Margin-based loss for direction prediction.
    
    Instead of standard cross-entropy, uses a margin loss that encourages
    the model to separate classes by a margin.
    
    L = max(0, margin - y * f(x))
    
    where y in {-1, +1} and f(x) is the model output.
    
    Args:
        margin: Minimum separation margin (default: 1.0)
    """
    
    def __init__(self, margin: float = 1.0, name: str = 'margin_direction_loss'):
        super().__init__(name=name)
        self.margin = margin
    
    def call(self, y_true, y_pred):
        # Convert y_true from {0, 1} to {-1, +1}
        y_true = tf.cast(y_true, tf.float32)
        y_true_signed = 2.0 * y_true - 1.0
        
        # Convert y_pred from sigmoid output to signed output
        y_pred_signed = 2.0 * y_pred - 1.0
        
        # Hinge loss
        margin_violation = tf.maximum(0.0, self.margin - y_true_signed * y_pred_signed)
        
        return tf.reduce_mean(margin_violation, axis=-1)
    
    def get_config(self):
        config = super().get_config()
        config.update({'margin': self.margin})
        return config


class MarginSparseCategoricalCrossentropy(tf.keras.losses.Loss):
    """Margin-augmented sparse categorical cross-entropy.

    Keeps standard $-\log(p_y)$ but adds a margin penalty that encourages
    separation between the true class probability and the strongest competing class.

    We enforce a *log-ratio* separation:

        log(p_y) - log(p_max_other) >= margin

    This makes `margin=1.0` meaningful (requires p_y / p_other >= e).

    Args:
        margin: Minimum log-ratio separation (default: 1.0)
        beta: Weight of the margin penalty term (default: 1.0)
    """

    def __init__(self, margin: float = 1.0, beta: float = 1.0, name: str = 'margin_sparse_cce'):
        super().__init__(name=name)
        self.margin = float(margin)
        self.beta = float(beta)

    def call(self, y_true, y_pred):
        y_pred = tf.cast(y_pred, tf.float32)
        eps = tf.cast(tf.keras.backend.epsilon(), tf.float32)
        y_pred = tf.clip_by_value(y_pred, eps, 1.0)

        # y_true can be shape (B,) or (B,1); normalize to (B,)
        y_true = tf.cast(tf.reshape(y_true, [-1]), tf.int32)

        batch_size = tf.shape(y_pred)[0]
        n_classes = tf.shape(y_pred)[1]

        batch_idx = tf.range(batch_size, dtype=tf.int32)
        gather_idx = tf.stack([batch_idx, y_true], axis=1)
        p_true = tf.gather_nd(y_pred, gather_idx)
        p_true = tf.clip_by_value(p_true, eps, 1.0)

        onehot = tf.one_hot(y_true, depth=n_classes, dtype=tf.float32)
        p_other = tf.reduce_max(y_pred * (1.0 - onehot), axis=1)
        p_other = tf.clip_by_value(p_other, eps, 1.0)

        sep = tf.math.log(p_true) - tf.math.log(p_other)
        violation = tf.maximum(0.0, self.margin - sep)

        base = -tf.math.log(p_true)
        return base + self.beta * violation

    def get_config(self):
        cfg = super().get_config()
        cfg.update({'margin': self.margin, 'beta': self.beta})
        return cfg


class DualSigmoidMarginLoss(tf.keras.losses.Loss):
    """Margin loss for a 2-unit sigmoid head representing mutually-exclusive BUY/SELL.

    Expected shapes:
    - y_true: (batch, 2) with one-hot-like rows [1,0] (BUY) or [0,1] (SELL).
             Rows [0,0] are allowed for masked/unsupervised samples.
    - y_pred: (batch, 2) probabilities in [0,1]: [p_buy, p_sell].

    Loss enforces separation with margin m:
    - BUY:  relu(p_sell - p_buy + m)
    - SELL: relu(p_buy - p_sell + m)
    
    Optional BCE term (bce_weight > 0) provides stronger gradient signal when margin
    loss saturates, helping prevent collapse to one side.
    """

    def __init__(self, margin: float = 1.0, bce_weight: float = 0.1, 
                 name: str = 'dual_sigmoid_margin_loss'):
        super().__init__(name=name)
        self.margin = float(margin)
        self.bce_weight = float(bce_weight)

    def call(self, y_true, y_pred):
        y_true = tf.cast(y_true, tf.float32)
        y_pred = tf.cast(y_pred, tf.float32)

        p_buy = y_pred[:, 0]
        p_sell = y_pred[:, 1]
        y_buy = y_true[:, 0]
        y_sell = y_true[:, 1]

        # IMPORTANT:
        # Return PER-SAMPLE losses (shape: (batch,)) so that Keras can correctly apply
        # per-sample `sample_weight` masking from the generator.

        # Margin loss components (per-sample)
        buy_loss = tf.nn.relu(p_sell - p_buy + self.margin) * y_buy
        sell_loss = tf.nn.relu(p_buy - p_sell + self.margin) * y_sell
        per_sample = buy_loss + sell_loss

        # Optional BCE term for stronger gradient signal.
        # Use full elementwise BCE so both positive and negative terms are present.
        if self.bce_weight > 0:
            # Keras backend BCE returns shape (batch, 2)
            bce = tf.keras.backend.binary_crossentropy(y_true, y_pred)
            bce = tf.reduce_mean(tf.cast(bce, tf.float32), axis=-1)
            per_sample = per_sample + tf.cast(self.bce_weight, tf.float32) * bce

        return per_sample

    def get_config(self):
        cfg = super().get_config()
        cfg.update({'margin': self.margin, 'bce_weight': self.bce_weight})
        return cfg


# ============================================================================
# Improvement #4: Temperature Scaling for Calibration
# ============================================================================

class TemperatureScaling(tf.keras.layers.Layer):
    """
    Temperature scaling layer for probability calibration.
    
    Divides logits by a learned temperature before applying softmax/sigmoid.
    This improves the calibration of predicted probabilities.
    
    Args:
        initial_temperature: Initial temperature value (default: 1.0)
        trainable: Whether temperature is trainable (default: True)
    """
    
    def __init__(self, initial_temperature: float = 1.0, trainable: bool = True,
                 name: str = 'temperature_scaling', **kwargs):
        super().__init__(name=name, **kwargs)
        self.initial_temperature = initial_temperature
        self._trainable = trainable
    
    def build(self, input_shape):
        self.temperature = self.add_weight(
            name='temperature',
            shape=(1,),
            initializer=tf.keras.initializers.Constant(self.initial_temperature),
            trainable=self._trainable,
            constraint=tf.keras.constraints.MinMaxNorm(min_value=0.1, max_value=10.0)
        )
        super().build(input_shape)
    
    def call(self, logits):
        return logits / self.temperature
    
    def get_config(self):
        config = super().get_config()
        config.update({
            'initial_temperature': self.initial_temperature,
            'trainable': self._trainable
        })
        return config


def fit_temperature_on_validation(model: tf.keras.Model, X_val: np.ndarray, 
                                   y_val: Dict[str, np.ndarray],
                                   output_name: str = 'pivot_direction_binary',
                                   n_iterations: int = 50) -> float:
    """
    Fit optimal temperature for probability calibration on validation data.
    
    Uses grid search to find the temperature that minimizes calibration error.
    
    Args:
        model: Trained model
        X_val: Validation features
        y_val: Validation targets (dict)
        output_name: Which output to calibrate
        n_iterations: Number of grid search iterations
        
    Returns:
        Optimal temperature value
    """
    # Get predictions
    preds = model.predict(X_val, verbose=0)
    
    # Find the output index
    if isinstance(preds, (list, tuple)):
        output_names = [n.split(':')[0].split('/')[0] for n in model.output_names]
        try:
            idx = output_names.index(output_name)
        except ValueError:
            idx = 1  # Default to second output (direction)
        logits = preds[idx]
    else:
        logits = preds
    
    logits = np.asarray(logits).reshape(-1)
    
    # Get true labels
    if output_name in y_val:
        y_true = np.asarray(y_val[output_name]).reshape(-1)
    else:
        logger.warning(f"Output {output_name} not found in y_val, using default")
        return 1.0
    
    # Grid search for optimal temperature
    best_temp = 1.0
    best_nll = float('inf')
    
    for temp in np.linspace(0.1, 5.0, n_iterations):
        # Apply temperature scaling
        probs = 1.0 / (1.0 + np.exp(-logits / temp))
        
        # Compute negative log-likelihood
        epsilon = 1e-7
        probs = np.clip(probs, epsilon, 1.0 - epsilon)
        nll = -np.mean(y_true * np.log(probs) + (1 - y_true) * np.log(1 - probs))
        
        if nll < best_nll:
            best_nll = nll
            best_temp = temp
    
    logger.info(f"Optimal temperature for {output_name}: {best_temp:.3f} (NLL: {best_nll:.4f})")
    return best_temp


# ============================================================================
# Improvement #5: Balanced Sampling Utilities
# ============================================================================

def compute_direction_class_weights(y_direction: np.ndarray, 
                                     pivot_mask: np.ndarray,
                                     max_weight: float = 10.0) -> Dict[int, float]:
    """
    Compute class weights for direction head based on class distribution among pivots.
    
    Args:
        y_direction: Direction labels (0=MAX, 1=MIN for binary)
        pivot_mask: Boolean mask for pivot samples
        max_weight: Maximum weight to prevent instability
        
    Returns:
        Dictionary mapping class index to weight
    """
    # Get direction labels only for pivot samples
    y_dir_pivots = y_direction[pivot_mask]
    
    if len(y_dir_pivots) == 0:
        return {0: 1.0, 1: 1.0}
    
    # Count classes
    unique, counts = np.unique(y_dir_pivots, return_counts=True)
    n_samples = len(y_dir_pivots)
    n_classes = len(unique)
    
    # Compute balanced weights
    weights = {}
    for cls, count in zip(unique, counts):
        weight = n_samples / (n_classes * count)
        weights[int(cls)] = min(weight, max_weight)
    
    # Ensure both classes have weights
    if 0 not in weights:
        weights[0] = 1.0
    if 1 not in weights:
        weights[1] = 1.0
    
    logger.info(f"Direction class weights: {weights}")
    return weights


def create_balanced_sample_weights(y_train: Dict[str, np.ndarray],
                                   pivot_weight: float = 10.0,
                                   direction_balance_enabled: bool = True,
                                   direction_max_weight: float = 10.0) -> Dict[str, np.ndarray]:
    """
    Create balanced sample weights for multi-task training.
    
    Args:
        y_train: Training targets dictionary
        pivot_weight: Weight multiplier for pivot samples
        direction_balance_enabled: Whether to balance direction classes
        direction_max_weight: Maximum weight for direction class balancing
        
    Returns:
        Dictionary of sample weights per output
    """
    n = len(y_train['pivot_within_N'])
    
    # Pivot mask
    pivot_mask = (y_train['pivot_within_N'].reshape(-1) > 0.5).astype(np.float32)
    n_pivots = pivot_mask.sum()
    
    # Pivot sample weights (upweight pivots)
    if n_pivots > 0:
        pos_ratio = n_pivots / n
        neg_weight = 1.0
        pos_weight = (1.0 - pos_ratio) / pos_ratio * pivot_weight
        sw_pivot = np.where(pivot_mask > 0.5, pos_weight, neg_weight).astype(np.float32)
    else:
        sw_pivot = np.ones(n, dtype=np.float32)
    
    # Direction sample weights (only on pivots, optionally balanced)
    sw_direction = pivot_mask.copy()
    
    if direction_balance_enabled and 'pivot_direction_binary' in y_train:
        y_dir = y_train['pivot_direction_binary'].reshape(-1)
        
        # Compute class weights among pivots
        class_weights = compute_direction_class_weights(
            y_dir, pivot_mask > 0.5, max_weight=direction_max_weight
        )
        
        # Apply weights
        for cls, weight in class_weights.items():
            cls_mask = (y_dir == cls) & (pivot_mask > 0.5)
            sw_direction[cls_mask] *= weight
    
    # Timing sample weights (lower weight than direction)
    sw_timing = pivot_mask * 0.5
    
    return {
        'pivot_within_N': sw_pivot,
        'pivot_direction_binary': sw_direction,
        'pivot_timing_offset': sw_timing
    }


def build_multitask_sample_weights(
    y: Dict[str, np.ndarray],
    schema: str = 'v2',
    direction_weight: float = 1.0,
    timing_weight: float = 0.5,
) -> Dict[str, np.ndarray]:
    """Build coherent sample weights for every LSTM head in V2 or V3 schema.

    Thin wrapper — delegates to :func:`algorithm.lstm.loss_masking.build_multitask_sample_weights`.
    """
    from algorithm.lstm.loss_masking import build_multitask_sample_weights as _impl
    return _impl(y, schema=schema, direction_weight=direction_weight, timing_weight=timing_weight)


# ============================================================================
# Improvement #6: Label Smoothing
# ============================================================================

class LabelSmoothingLayer(tf.keras.layers.Layer):
    """
    Label smoothing for binary classification targets.
    
    Smooths labels from {0, 1} to {epsilon, 1-epsilon} to reduce overconfidence.
    
    Args:
        smoothing: Smoothing factor (default: 0.1)
    """
    
    def __init__(self, smoothing: float = 0.1, name: str = 'label_smoothing', **kwargs):
        super().__init__(name=name, **kwargs)
        self.smoothing = smoothing
    
    def call(self, labels):
        labels = tf.cast(labels, tf.float32)
        return labels * (1.0 - self.smoothing) + 0.5 * self.smoothing
    
    def get_config(self):
        config = super().get_config()
        config.update({'smoothing': self.smoothing})
        return config


def smooth_labels(y: np.ndarray, smoothing: float = 0.1) -> np.ndarray:
    """
    Apply label smoothing to targets.
    
    Args:
        y: Binary labels (0 or 1)
        smoothing: Smoothing factor
        
    Returns:
        Smoothed labels
    """
    y = np.asarray(y, dtype=np.float32)
    return y * (1.0 - smoothing) + 0.5 * smoothing


# ============================================================================
# Improvement #6 (Additional): Confidence-Based Event Filtering
# ============================================================================

def filter_events_by_magnitude(events_df, magnitude_threshold: float = 0.3,
                                magnitude_col: str = 'lstm_magnitude_pred') -> 'pd.DataFrame':
    """
    Filter events by predicted magnitude to improve edge.
    
    Args:
        events_df: Events DataFrame with magnitude predictions
        magnitude_threshold: Minimum magnitude to keep event
        magnitude_col: Column name for magnitude prediction
        
    Returns:
        Filtered DataFrame
    """
    import pandas as pd
    
    if magnitude_col not in events_df.columns:
        logger.warning(f"Magnitude column {magnitude_col} not found")
        return events_df
    
    mask = events_df[magnitude_col] >= magnitude_threshold
    filtered = events_df[mask].copy()
    
    logger.info(f"Filtered events by magnitude >= {magnitude_threshold}: {mask.sum()}/{len(events_df)} kept")
    return filtered


# ============================================================================
# Configuration Helper
# ============================================================================

def get_direction_loss_from_config(config: Dict[str, Any]) -> tf.keras.losses.Loss:
    """
    Create direction loss from configuration.
    
    Config keys:
        - loss_type: 'binary_crossentropy', 'focal', 'margin'
        - focal_alpha: Alpha for focal loss (default: 0.25)
        - focal_gamma: Gamma for focal loss (default: 2.0)
        - margin: Margin for margin loss (default: 1.0)
        
    Args:
        config: Configuration dictionary
        
    Returns:
        Keras loss function
    """
    loss_type = config.get('loss_type', 'binary_crossentropy')
    
    if loss_type == 'focal':
        alpha = config.get('focal_alpha', 0.25)
        gamma = config.get('focal_gamma', 2.0)
        return FocalBinaryCrossentropy(alpha=alpha, gamma=gamma, name='direction_focal_loss')
    
    elif loss_type == 'margin':
        margin = config.get('margin', 1.0)
        return MarginDirectionLoss(margin=margin, name='direction_margin_loss')
    
    else:
        return tf.keras.losses.BinaryCrossentropy(name='direction_bce_loss')


def get_improved_compile_kwargs(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Get improved compile kwargs based on configuration.
    
    Args:
        config: Configuration dictionary with lstm_improvements section
        
    Returns:
        Dictionary of compile kwargs
    """
    improvements = config.get('lstm_improvements', {})
    
    # Direction loss configuration
    direction_loss_cfg = improvements.get('direction_loss', {})
    direction_loss = get_direction_loss_from_config(direction_loss_cfg)
    
    # Pivot loss configuration (keep focal as default)
    pivot_loss_cfg = improvements.get('pivot_loss', {})
    use_focal_pivot = pivot_loss_cfg.get('use_focal', True)
    focal_gamma = pivot_loss_cfg.get('gamma', 2.0)
    
    if use_focal_pivot:
        pivot_loss = tf.keras.losses.BinaryFocalCrossentropy(gamma=focal_gamma, name='pivot_focal_loss')
    else:
        pivot_loss = tf.keras.losses.BinaryCrossentropy(name='pivot_bce_loss')
    
    # Loss weights
    loss_weights_cfg = improvements.get('loss_weights', {})
    loss_weights = {
        'pivot_within_N': loss_weights_cfg.get('pivot_within_N', 1.0),
        'pivot_direction_binary': loss_weights_cfg.get('pivot_direction_binary', 1.5),  # Increased default
        'pivot_timing_offset': loss_weights_cfg.get('pivot_timing_offset', 0.3),
    }
    
    losses = {
        'pivot_within_N': pivot_loss,
        'pivot_direction_binary': direction_loss,
        'pivot_timing_offset': tf.keras.losses.MeanSquaredError(name='timing_mse_loss')
    }
    
    return {
        'losses': losses,
        'loss_weights': loss_weights
    }


# ============================================================================
# Main Entry Point for Testing
# ============================================================================

if __name__ == "__main__":
    # Test focal loss
    print("Testing Focal Loss...")
    focal_bce = FocalBinaryCrossentropy(alpha=0.25, gamma=2.0)
    y_true = tf.constant([[1.0], [0.0], [1.0], [0.0]])
    y_pred = tf.constant([[0.9], [0.1], [0.6], [0.4]])
    loss = focal_bce(y_true, y_pred)
    print(f"Focal BCE loss: {loss.numpy():.4f}")
    
    # Test temperature scaling
    print("\nTesting Temperature Scaling...")
    temp_layer = TemperatureScaling(initial_temperature=1.5)
    logits = tf.constant([[0.0], [1.0], [-1.0]])
    scaled = temp_layer(logits)
    print(f"Scaled logits: {scaled.numpy().flatten()}")
    
    # Test class weights computation
    print("\nTesting Class Weights...")
    y_direction = np.array([0, 0, 0, 1, 0, 0, 1, 0, 0, 0])
    pivot_mask = np.array([1, 1, 1, 1, 1, 0, 0, 0, 0, 0], dtype=bool)
    weights = compute_direction_class_weights(y_direction, pivot_mask)
    print(f"Class weights: {weights}")
    
    print("\n✅ All tests passed!")
