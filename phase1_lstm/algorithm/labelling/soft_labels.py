"""
Soft Labels Module - Etichette morbide per LSTM Training

Invece di hard mask (0/1), genera:
- Pesi continui basati su distanza temporale e di prezzo dai pivot
- Classi discrete multi-livello (0=neutro, 1=vicino_min, 2=min, 3=vicino_max, 4=max)
- Finestre dinamiche proporzionali all'ATR per adattarsi alla volatilità

🎯 Obiettivo:
Dare all'LSTM più contesto sui "quasi-pivot" e sulle zone di curvatura,
migliorando il timing e riducendo la sparsità dei target.

📐 Approcci disponibili:
1. **Continuous weights**: w(t) = exp(-|Δt|/τ) o w(t) = 1 - |price_t - price_pivot| / Δprice_swing
2. **Discrete classes**: 5 classi (neutro, vicino_min, min, vicino_max, max)
3. **ATR-based windows**: finestra di vicinanza proporzionale alla volatilità

API:
- compute_soft_labels_continuous() -> pesi [0,1]
- compute_soft_labels_discrete() -> classi {0,1,2,3,4}
- compute_atr_based_proximity() -> maschera binaria con finestra dinamica
"""
import numpy as np
import pandas as pd
from typing import Dict, Tuple, Optional


def compute_soft_labels_continuous(
    df: pd.DataFrame,
    temporal_decay: float = 5.0,
    price_weight: float = 0.5,
    atr_multiplier: float = 2.0
) -> pd.DataFrame:
    """
    Calcola pesi continui [0,1] per ogni timestep basati su vicinanza ai pivot.
    
    Formula:
    w(t) = temporal_weight * w_temporal + price_weight * w_price
    
    w_temporal = exp(-|Δt|/τ)
    w_price = 1 - min(|price_t - price_pivot| / (ATR * multiplier), 1.0)
    
    Args:
        df: DataFrame con colonne ['close', 'is_min', 'is_max', 'atr']
        temporal_decay: τ (tau) per il decay esponenziale temporale (in bars)
        price_weight: peso del componente di prezzo (0.0 = solo temporale, 1.0 = solo prezzo)
        atr_multiplier: moltiplicatore ATR per normalizzare la distanza di prezzo
    
    Returns:
        DataFrame con colonne aggiunte:
        - 'soft_weight_min': peso [0,1] per vicinanza a minimo
        - 'soft_weight_max': peso [0,1] per vicinanza a massimo
        - 'soft_weight_combined': max(min, max)
    """
    work = df.copy()
    
    # Identifica pivot
    min_pivots = work[work['is_min'] == 1].index
    max_pivots = work[work['is_max'] == 1].index
    
    # Inizializza pesi a zero
    work['soft_weight_min'] = 0.0
    work['soft_weight_max'] = 0.0
    
    # Calcola ATR medio per normalizzazione (se non esiste, usa stdev)
    if 'atr' not in work.columns:
        work['atr'] = work['close'].rolling(14).std().fillna(method='bfill')
    
    atr_values = work['atr'].values
    close_values = work['close'].values
    
    # Helper: calcola peso per ciascun pivot
    def compute_weight_for_pivot(pivot_idx: int, target_indices: np.ndarray) -> np.ndarray:
        """Calcola peso per tutti gli indici rispetto a un pivot."""
        try:
            pivot_price = close_values[pivot_idx]
            pivot_atr = atr_values[pivot_idx]
            
            # Proteggi da ATR zero/NaN
            if np.isnan(pivot_atr) or pivot_atr <= 0:
                pivot_atr = 1.0
            
            # Distanza temporale
            time_dist = np.abs(target_indices - pivot_idx)
            w_temporal = np.exp(-time_dist / max(temporal_decay, 0.1))
            
            # Distanza di prezzo normalizzata
            price_dist = np.abs(close_values[target_indices] - pivot_price)
            price_normalized = np.minimum(price_dist / (pivot_atr * max(atr_multiplier, 0.1)), 1.0)
            w_price = 1.0 - price_normalized
            
            # Combinazione pesata
            weight_param = np.clip(price_weight, 0.0, 1.0)
            combined = (1.0 - weight_param) * w_temporal + weight_param * w_price
            
            # Proteggi da NaN
            combined = np.nan_to_num(combined, nan=0.0, posinf=1.0, neginf=0.0)
            
            return combined
        except Exception as e:
            # Fallback sicuro: tutti pesi zero
            return np.zeros_like(target_indices, dtype=np.float64)
    
    # Calcola pesi per minimi
    all_indices = np.arange(len(work))
    for min_idx in work.index.get_indexer(min_pivots):
        if min_idx == -1:
            continue
        weights = compute_weight_for_pivot(min_idx, all_indices)
        work['soft_weight_min'] = np.maximum(work['soft_weight_min'].values, weights)
    
    # Calcola pesi per massimi
    for max_idx in work.index.get_indexer(max_pivots):
        if max_idx == -1:
            continue
        weights = compute_weight_for_pivot(max_idx, all_indices)
        work['soft_weight_max'] = np.maximum(work['soft_weight_max'].values, weights)
    
    # Peso combinato: massimo tra min e max
    work['soft_weight_combined'] = np.maximum(
        work['soft_weight_min'].values,
        work['soft_weight_max'].values
    )
    
    return work


def compute_soft_labels_discrete(
    df: pd.DataFrame,
    proximity_bars: int = 5,
    atr_based: bool = True,
    atr_multiplier: float = 1.5
) -> pd.DataFrame:
    """
    Calcola classi discrete multi-livello basate su vicinanza ai pivot.
    
    Classi:
    - 0: NEUTRO (nessun pivot vicino)
    - 1: VICINO_MIN (entro proximity_bars da un minimo)
    - 2: MIN (esattamente su un minimo)
    - 3: VICINO_MAX (entro proximity_bars da un massimo)
    - 4: MAX (esattamente su un massimo)
    
    Se atr_based=True, usa finestra dinamica = ATR * multiplier invece di proximity_bars fissi.
    
    Args:
        df: DataFrame con colonne ['close', 'is_min', 'is_max', 'atr']
        proximity_bars: numero di bars per definire "vicino" (se non atr_based)
        atr_based: se True, usa finestra proporzionale all'ATR
        atr_multiplier: moltiplicatore per calcolare finestra da ATR
    
    Returns:
        DataFrame con colonna aggiunta:
        - 'soft_class': {0,1,2,3,4}
    """
    work = df.copy()
    
    # Inizializza classe neutro
    work['soft_class'] = 0
    
    # Identifica pivot esatti
    work.loc[work['is_min'] == 1, 'soft_class'] = 2  # MIN
    work.loc[work['is_max'] == 1, 'soft_class'] = 4  # MAX
    
    # Calcola finestra di prossimità
    if atr_based and 'atr' in work.columns:
        # Finestra dinamica per ogni timestep
        proximity_window = (work['atr'] * atr_multiplier).fillna(proximity_bars).astype(int)
    else:
        proximity_window = pd.Series(proximity_bars, index=work.index)
    
    # Trova indici pivot
    min_indices = work[work['is_min'] == 1].index
    max_indices = work[work['is_max'] == 1].index
    
    # Marca vicinanze ai minimi (solo se non già pivot)
    for min_idx in min_indices:
        window = proximity_window.loc[min_idx]
        start = max(0, work.index.get_loc(min_idx) - window)
        end = min(len(work), work.index.get_loc(min_idx) + window + 1)
        nearby_mask = (work.index >= work.index[start]) & (work.index < work.index[end])
        # Assegna classe 1 (VICINO_MIN) solo a chi è neutro (classe 0)
        work.loc[nearby_mask & (work['soft_class'] == 0), 'soft_class'] = 1
    
    # Marca vicinanze ai massimi (priorità: massimi > minimi > neutro)
    for max_idx in max_indices:
        window = proximity_window.loc[max_idx]
        start = max(0, work.index.get_loc(max_idx) - window)
        end = min(len(work), work.index.get_loc(max_idx) + window + 1)
        nearby_mask = (work.index >= work.index[start]) & (work.index < work.index[end])
        # Assegna classe 3 (VICINO_MAX) solo a chi è neutro o vicino_min
        work.loc[nearby_mask & (work['soft_class'].isin([0, 1])), 'soft_class'] = 3
    
    return work


def compute_atr_based_proximity_mask(
    df: pd.DataFrame,
    atr_multiplier: float = 2.0,
    temporal_only: bool = False
) -> pd.DataFrame:
    """
    Calcola maschera binaria di vicinanza ai pivot con finestra proporzionale all'ATR.
    
    Invece di soglia fissa in bars, usa:
    - Finestra temporale: ATR_bars = ATR_dollars / avg_tick_movement
    - Finestra di prezzo: |price - pivot| < ATR * multiplier
    
    Args:
        df: DataFrame con colonne ['close', 'is_min', 'is_max', 'atr']
        atr_multiplier: moltiplicatore per soglia di prezzo
        temporal_only: se True, usa solo distanza temporale (ignora prezzo)
    
    Returns:
        DataFrame con colonne aggiunte:
        - 'near_pivot_atr': True se entro finestra ATR da qualche pivot
        - 'atr_window_bars': numero di bars calcolato dinamicamente
    """
    work = df.copy()
    
    # Calcola ATR se mancante
    if 'atr' not in work.columns:
        work['atr'] = work['close'].rolling(14).std().fillna(method='bfill')
    
    # Stima movimento medio per tick (approssimazione)
    avg_tick_movement = work['close'].diff().abs().rolling(50).mean().fillna(0.01)
    
    # Finestra temporale dinamica basata su ATR
    # Logica: se ATR è alto, estendi la finestra temporale
    work['atr_window_bars'] = (work['atr'] / avg_tick_movement).clip(5, 50).fillna(10).astype(int)
    
    # Inizializza maschera
    work['near_pivot_atr'] = False
    
    # Trova pivot
    pivot_indices = work[(work['is_min'] == 1) | (work['is_max'] == 1)].index
    
    for pivot_idx in pivot_indices:
        pivot_loc = work.index.get_loc(pivot_idx)
        pivot_price = work.loc[pivot_idx, 'close']
        pivot_atr = work.loc[pivot_idx, 'atr']
        window_bars = work.loc[pivot_idx, 'atr_window_bars']
        
        # Range temporale
        start = max(0, pivot_loc - window_bars)
        end = min(len(work), pivot_loc + window_bars + 1)
        
        # Maschera temporale
        temporal_mask = (work.index >= work.index[start]) & (work.index < work.index[end])
        
        if temporal_only:
            work.loc[temporal_mask, 'near_pivot_atr'] = True
        else:
            # Maschera di prezzo: |price - pivot| < ATR * multiplier
            price_mask = (work['close'] - pivot_price).abs() < (pivot_atr * atr_multiplier)
            combined_mask = temporal_mask & price_mask
            work.loc[combined_mask, 'near_pivot_atr'] = True
    
    return work


def add_soft_labels_to_dataframe(
    df: pd.DataFrame,
    mode: str = 'continuous',
    **kwargs
) -> pd.DataFrame:
    """
    Helper unificato per aggiungere soft labels al DataFrame.
    
    Args:
        df: DataFrame con pivot labels esistenti
        mode: 'continuous', 'discrete', o 'atr_mask'
        **kwargs: parametri specifici per ciascun mode
    
    Returns:
        DataFrame con soft labels aggiunti
    """
    if mode == 'continuous':
        return compute_soft_labels_continuous(df, **kwargs)
    elif mode == 'discrete':
        return compute_soft_labels_discrete(df, **kwargs)
    elif mode == 'atr_mask':
        return compute_atr_based_proximity_mask(df, **kwargs)
    else:
        raise ValueError(f"Mode '{mode}' non supportato. Usa: continuous, discrete, atr_mask")


# ===========================================================================
# CONFIGURABLE SOFT LABELS (Milestone 2 - explicit pre/post bars)
# ===========================================================================

def compute_soft_labels_configurable(
    df: pd.DataFrame,
    soft_pre_bars: int = 30,
    soft_post_bars: int = 0,
    decay_type: str = 'triangular',
    decay_tau: float = 10.0,
    is_min_col: str = 'is_min',
    is_max_col: str = 'is_max',
) -> pd.DataFrame:
    """
    Compute soft labels with EXPLICIT pre/post bar configuration.
    
    This is the SINGLE SOURCE OF TRUTH for soft label application.
    
    🎯 For LSTM timing prediction:
    - Use soft_post_bars=0 (pre-only) to teach "when pivot is coming"
    - Pre-only avoids confusion about timing
    
    Args:
        df: DataFrame with pivot columns (is_min, is_max)
        soft_pre_bars: Bars BEFORE pivot to apply soft label (default: 30)
        soft_post_bars: Bars AFTER pivot (default: 0 = pre-only for timing)
        decay_type: 'triangular', 'exponential', or 'flat'
        decay_tau: Decay rate for exponential (in bars)
        is_min_col: Column name for MIN pivot indicator
        is_max_col: Column name for MAX pivot indicator
        
    Returns:
        DataFrame with added columns:
        - soft_min: Soft label for MIN pivot [0, 1]
        - soft_max: Soft label for MAX pivot [0, 1]
        - soft_combined: max(soft_min, soft_max)
        - bars_to_next_min: Distance to next MIN (for debugging)
        - bars_to_next_max: Distance to next MAX (for debugging)
    
    Decay Types:
        - triangular: soft = 1 - d/soft_pre_bars (linear decay)
        - exponential: soft = exp(-d/tau)
        - flat: soft = 1.0 (constant within window)
    """
    work = df.copy()
    n = len(work)
    
    # Initialize soft label arrays
    soft_min = np.zeros(n, dtype=np.float32)
    soft_max = np.zeros(n, dtype=np.float32)
    bars_to_next_min = np.full(n, -1, dtype=np.int32)
    bars_to_next_max = np.full(n, -1, dtype=np.int32)
    
    # Find pivot indices
    min_indices = np.where(work[is_min_col] == 1)[0] if is_min_col in work.columns else np.array([])
    max_indices = np.where(work[is_max_col] == 1)[0] if is_max_col in work.columns else np.array([])
    
    def apply_decay(distance: int, max_distance: int, decay_type: str, tau: float) -> float:
        """Apply decay function based on type."""
        if distance > max_distance:
            return 0.0
        if max_distance <= 0:
            return 1.0
        
        if decay_type == 'triangular':
            return max(0.0, 1.0 - distance / max_distance)
        elif decay_type == 'exponential':
            return np.exp(-distance / max(tau, 0.1))
        elif decay_type == 'flat':
            return 1.0
        else:
            return max(0.0, 1.0 - distance / max_distance)  # Default to triangular
    
    # Apply soft labels for MIN pivots
    for pivot_idx in min_indices:
        # Pre-pivot (before the event - this teaches "it's coming")
        if soft_pre_bars > 0:
            for d in range(1, soft_pre_bars + 1):
                bar_idx = pivot_idx - d
                if bar_idx >= 0:
                    weight = apply_decay(d, soft_pre_bars, decay_type, decay_tau)
                    soft_min[bar_idx] = max(soft_min[bar_idx], weight)
        
        # At pivot
        soft_min[pivot_idx] = 1.0
        
        # Post-pivot (after the event)
        if soft_post_bars > 0:
            for d in range(1, soft_post_bars + 1):
                bar_idx = pivot_idx + d
                if bar_idx < n:
                    weight = apply_decay(d, soft_post_bars, decay_type, decay_tau)
                    soft_min[bar_idx] = max(soft_min[bar_idx], weight)
    
    # Apply soft labels for MAX pivots
    for pivot_idx in max_indices:
        # Pre-pivot
        if soft_pre_bars > 0:
            for d in range(1, soft_pre_bars + 1):
                bar_idx = pivot_idx - d
                if bar_idx >= 0:
                    weight = apply_decay(d, soft_pre_bars, decay_type, decay_tau)
                    soft_max[bar_idx] = max(soft_max[bar_idx], weight)
        
        # At pivot
        soft_max[pivot_idx] = 1.0
        
        # Post-pivot
        if soft_post_bars > 0:
            for d in range(1, soft_post_bars + 1):
                bar_idx = pivot_idx + d
                if bar_idx < n:
                    weight = apply_decay(d, soft_post_bars, decay_type, decay_tau)
                    soft_max[bar_idx] = max(soft_max[bar_idx], weight)
    
    # Calculate bars_to_next for debugging
    for i in range(n):
        # Find next MIN
        next_mins = min_indices[min_indices > i]
        if len(next_mins) > 0:
            bars_to_next_min[i] = next_mins[0] - i
        
        # Find next MAX
        next_maxs = max_indices[max_indices > i]
        if len(next_maxs) > 0:
            bars_to_next_max[i] = next_maxs[0] - i
    
    # Store results
    work['soft_min'] = soft_min
    work['soft_max'] = soft_max
    work['soft_combined'] = np.maximum(soft_min, soft_max)
    work['bars_to_next_min'] = bars_to_next_min
    work['bars_to_next_max'] = bars_to_next_max
    
    return work


def apply_soft_labels_from_profile(df: pd.DataFrame, profile) -> pd.DataFrame:
    """
    Apply soft labels using a LabelProfile configuration.
    
    This is a convenience wrapper that extracts soft label config from profile.
    
    Args:
        df: DataFrame with pivot columns
        profile: LabelProfile instance with soft label configuration
        
    Returns:
        DataFrame with soft labels applied
    """
    return compute_soft_labels_configurable(
        df=df,
        soft_pre_bars=profile.soft_pre_bars,
        soft_post_bars=profile.soft_post_bars,
        decay_type=profile.soft_decay_type,
        decay_tau=profile.soft_decay_tau,
    )


# ===========================================================================
# CONTINUOUS SEGMENT MAPPING SOFT LABELS (Milestone vNext)
# ===========================================================================

def compute_soft_labels_segment_mapping(
    df: pd.DataFrame,
    soft_pre_bars: int = 30,
    soft_post_bars: int = 0,
    decay_type: str = 'triangular',
    decay_tau: float = 10.0,
    floor: float = 0.0,
    p: float = 1.0,
    variant: str = 'standard',
    is_min_col: str = 'is_min',
    is_max_col: str = 'is_max',
) -> pd.DataFrame:
    """
    Compute soft labels with "continuous segment mapping" between hard pivots.
    
    This is an ENHANCED version with additional control parameters:
    - floor: Minimum soft label value (prevents zero weighting)
    - p (power): Controls decay curve shape (p>1 = steeper, p<1 = flatter)
    - variant: 'standard', 'symmetric', 'causal' (pre-only)
    
    🎯 Segment Mapping Logic:
    For each bar between two consecutive pivots, compute a continuous
    weight based on proximity to the nearest pivot, creating smooth
    transitions rather than binary labels.
    
    Args:
        df: DataFrame with pivot columns (is_min, is_max)
        soft_pre_bars: Bars BEFORE pivot to apply soft label (default: 30)
        soft_post_bars: Bars AFTER pivot (default: 0 = pre-only/causal)
        decay_type: 'triangular', 'exponential', 'cosine', or 'flat'
        decay_tau: Decay rate for exponential (in bars)
        floor: Minimum soft label value (default: 0.0)
            Valid range: [0.0, 0.5] - values outside this range are clipped
        p: Power/exponent for decay curve (default: 1.0)
            Valid range: [0.1, 3.0] - values outside this range are clipped
            p > 1.0 = steeper decay (more peaked at pivot)
            p < 1.0 = flatter decay (more gradual transition)
        variant: 
            - 'standard': Apply pre+post windows as configured
            - 'symmetric': Same window before and after
            - 'causal': Pre-only (soft_post_bars forced to 0)
        is_min_col: Column name for MIN pivot indicator
        is_max_col: Column name for MAX pivot indicator
        
    Returns:
        DataFrame with added columns:
        - soft_min: Soft label for MIN pivot [floor, 1]
        - soft_max: Soft label for MAX pivot [floor, 1]
        - soft_combined: max(soft_min, soft_max)
        - soft_segment_weight: Continuous weight based on segment position
        - bars_to_next_min: Distance to next MIN
        - bars_to_next_max: Distance to next MAX
        - bars_from_prev_min: Distance from previous MIN
        - bars_from_prev_max: Distance from previous MAX
        - segment_id: Segment identifier (sequential between pivots)
        - segment_dir: Segment direction (1=up-leg to HIGH, -1=down-leg to LOW)
        - dist_to_next_pivot: Distance to next pivot (any type)
        - dist_from_prev_pivot: Distance from previous pivot (any type)
    
    Decay Types:
        - triangular: soft = (1 - d/window)^p (linear with power)
        - exponential: soft = exp(-(d/tau)^p)
        - cosine: soft = 0.5 * (1 + cos(π * d/window))^p
        - flat: soft = 1.0 (constant within window)
    """
    work = df.copy()
    n = len(work)
    
    # Validate parameters
    floor = max(0.0, min(0.5, float(floor)))
    p = max(0.1, min(3.0, float(p)))
    
    # Constants for special values
    NO_PIVOT = -1  # Indicates no pivot found in that direction
    BEFORE_FIRST_SEGMENT = -1  # Segment ID for bars before first pivot
    
    # Force causal if variant is 'causal'
    if variant == 'causal':
        soft_post_bars = 0
    elif variant == 'symmetric':
        soft_post_bars = soft_pre_bars
    
    # Initialize arrays
    # Note: NO_PIVOT (-1) is used for bars_to_next_* and bars_from_prev_* when no pivot exists
    soft_min = np.full(n, floor, dtype=np.float32)
    soft_max = np.full(n, floor, dtype=np.float32)
    soft_segment = np.full(n, floor, dtype=np.float32)
    
    bars_to_next_min = np.full(n, NO_PIVOT, dtype=np.int32)
    bars_to_next_max = np.full(n, NO_PIVOT, dtype=np.int32)
    bars_from_prev_min = np.full(n, NO_PIVOT, dtype=np.int32)
    bars_from_prev_max = np.full(n, NO_PIVOT, dtype=np.int32)
    
    # Find pivot indices
    min_indices = np.where(work[is_min_col] == 1)[0] if is_min_col in work.columns else np.array([])
    max_indices = np.where(work[is_max_col] == 1)[0] if is_max_col in work.columns else np.array([])
    all_pivot_indices = np.sort(np.concatenate([min_indices, max_indices]))
    
    def apply_decay_with_params(
        distance: int, 
        max_distance: int, 
        decay_type: str, 
        tau: float,
        power: float,
        floor_val: float
    ) -> float:
        """Apply decay function with power and floor parameters."""
        if distance > max_distance:
            return floor_val
        if max_distance <= 0:
            return 1.0
        
        d_norm = distance / max_distance
        
        if decay_type == 'triangular':
            raw = max(0.0, 1.0 - d_norm)
        elif decay_type == 'exponential':
            raw = np.exp(-(distance / max(tau, 0.1)) ** power)
        elif decay_type == 'cosine':
            raw = 0.5 * (1.0 + np.cos(np.pi * d_norm))
        elif decay_type == 'flat':
            raw = 1.0
        else:
            raw = max(0.0, 1.0 - d_norm)  # Default to triangular
        
        # Apply power transformation (for non-exponential types)
        if decay_type not in ['exponential', 'flat']:
            raw = raw ** power
        
        # Scale to [floor, 1.0]
        return floor_val + raw * (1.0 - floor_val)
    
    # Apply soft labels for MIN pivots
    for pivot_idx in min_indices:
        # At pivot: always 1.0
        soft_min[pivot_idx] = 1.0
        
        # Pre-pivot
        if soft_pre_bars > 0:
            for d in range(1, soft_pre_bars + 1):
                bar_idx = pivot_idx - d
                if bar_idx >= 0:
                    weight = apply_decay_with_params(d, soft_pre_bars, decay_type, decay_tau, p, floor)
                    soft_min[bar_idx] = max(soft_min[bar_idx], weight)
        
        # Post-pivot
        if soft_post_bars > 0:
            for d in range(1, soft_post_bars + 1):
                bar_idx = pivot_idx + d
                if bar_idx < n:
                    weight = apply_decay_with_params(d, soft_post_bars, decay_type, decay_tau, p, floor)
                    soft_min[bar_idx] = max(soft_min[bar_idx], weight)
    
    # Apply soft labels for MAX pivots
    for pivot_idx in max_indices:
        soft_max[pivot_idx] = 1.0
        
        if soft_pre_bars > 0:
            for d in range(1, soft_pre_bars + 1):
                bar_idx = pivot_idx - d
                if bar_idx >= 0:
                    weight = apply_decay_with_params(d, soft_pre_bars, decay_type, decay_tau, p, floor)
                    soft_max[bar_idx] = max(soft_max[bar_idx], weight)
        
        if soft_post_bars > 0:
            for d in range(1, soft_post_bars + 1):
                bar_idx = pivot_idx + d
                if bar_idx < n:
                    weight = apply_decay_with_params(d, soft_post_bars, decay_type, decay_tau, p, floor)
                    soft_max[bar_idx] = max(soft_max[bar_idx], weight)
    
    # Compute segment-based weights (distance to nearest pivot)
    if len(all_pivot_indices) > 0:
        for i in range(n):
            # Find nearest pivot
            diffs = np.abs(all_pivot_indices - i)
            nearest_dist = diffs.min()
            
            # Segment weight: higher when closer to any pivot
            if nearest_dist == 0:
                soft_segment[i] = 1.0
            else:
                # Use a wider window for segment mapping
                segment_window = max(soft_pre_bars, soft_post_bars, 30)
                if nearest_dist <= segment_window:
                    soft_segment[i] = apply_decay_with_params(
                        nearest_dist, segment_window, decay_type, decay_tau, p, floor
                    )
    
    # Compute bars_to_next and bars_from_prev for debugging/analysis
    for i in range(n):
        # Next MIN
        next_mins = min_indices[min_indices > i]
        if len(next_mins) > 0:
            bars_to_next_min[i] = next_mins[0] - i
        
        # Next MAX
        next_maxs = max_indices[max_indices > i]
        if len(next_maxs) > 0:
            bars_to_next_max[i] = next_maxs[0] - i
        
        # Previous MIN
        prev_mins = min_indices[min_indices < i]
        if len(prev_mins) > 0:
            bars_from_prev_min[i] = i - prev_mins[-1]
        
        # Previous MAX
        prev_maxs = max_indices[max_indices < i]
        if len(prev_maxs) > 0:
            bars_from_prev_max[i] = i - prev_maxs[-1]
    
    # Compute segment info (segment_id, segment_dir, dist_to_next_pivot)
    # segment_id: Sequential segment number (0, 1, 2, ...); BEFORE_FIRST_SEGMENT (-1) for pre-first-pivot bars
    # segment_dir: 1 = up-leg (going to HIGH), -1 = down-leg (going to LOW), 0 = undefined
    segment_id = np.zeros(n, dtype=np.int32)
    segment_dir = np.zeros(n, dtype=np.int8)
    dist_to_next_pivot = np.full(n, NO_PIVOT, dtype=np.int32)
    dist_from_prev_pivot = np.full(n, NO_PIVOT, dtype=np.int32)
    
    if len(all_pivot_indices) >= 2:
        # Sort all pivots with their types
        pivot_info = []
        for idx in min_indices:
            pivot_info.append((idx, 'min'))
        for idx in max_indices:
            pivot_info.append((idx, 'max'))
        pivot_info.sort(key=lambda x: x[0])
        
        current_segment = 0
        for i in range(len(pivot_info) - 1):
            current_idx, current_type = pivot_info[i]
            next_idx, next_type = pivot_info[i + 1]
            
            # Segment direction: going from current to next
            # If next is max -> up-leg (1), if next is min -> down-leg (-1)
            seg_direction = 1 if next_type == 'max' else -1
            
            # Fill segment info for bars between current and next pivot
            for bar_idx in range(current_idx, next_idx + 1):
                segment_id[bar_idx] = current_segment
                segment_dir[bar_idx] = seg_direction
                dist_from_prev_pivot[bar_idx] = bar_idx - current_idx
                dist_to_next_pivot[bar_idx] = next_idx - bar_idx
            
            current_segment += 1
        
        # Handle bars after last pivot
        last_pivot_idx = pivot_info[-1][0]
        for bar_idx in range(last_pivot_idx, n):
            segment_id[bar_idx] = current_segment
            dist_from_prev_pivot[bar_idx] = bar_idx - last_pivot_idx
        
        # Handle bars before first pivot
        first_pivot_idx = pivot_info[0][0]
        first_next_type = pivot_info[0][1]
        seg_direction = 1 if first_next_type == 'max' else -1
        for bar_idx in range(0, first_pivot_idx):
            segment_id[bar_idx] = BEFORE_FIRST_SEGMENT  # Before first segment
            segment_dir[bar_idx] = seg_direction
            dist_to_next_pivot[bar_idx] = first_pivot_idx - bar_idx
    
    # Store results
    work['soft_min'] = soft_min
    work['soft_max'] = soft_max
    work['soft_combined'] = np.maximum(soft_min, soft_max)
    work['soft_segment_weight'] = soft_segment
    work['bars_to_next_min'] = bars_to_next_min
    work['bars_to_next_max'] = bars_to_next_max
    work['bars_from_prev_min'] = bars_from_prev_min
    work['bars_from_prev_max'] = bars_from_prev_max
    work['segment_id'] = segment_id
    work['segment_dir'] = segment_dir
    work['dist_to_next_pivot'] = dist_to_next_pivot
    work['dist_from_prev_pivot'] = dist_from_prev_pivot
    
    return work


def compute_soft_labels_from_config(
    df: pd.DataFrame,
    config: Dict,
) -> pd.DataFrame:
    """
    Compute soft labels using configuration dictionary.
    
    This is the recommended entry point for pipeline integration.
    
    Args:
        df: DataFrame with is_min, is_max columns
        config: Configuration dictionary with keys:
            - soft_pre_bars (int): Bars before pivot
            - soft_post_bars (int): Bars after pivot (0 for causal)
            - decay_type (str): 'triangular', 'exponential', 'cosine', 'flat'
            - decay_tau (float): Exponential decay rate
            - floor (float): Minimum soft label value
            - p (float): Power for decay curve
            - variant (str): 'standard', 'symmetric', 'causal'
            
    Returns:
        DataFrame with soft labels added
    """
    return compute_soft_labels_segment_mapping(
        df=df,
        soft_pre_bars=config.get('soft_pre_bars', 30),
        soft_post_bars=config.get('soft_post_bars', 0),
        decay_type=config.get('decay_type', 'triangular'),
        decay_tau=config.get('decay_tau', 10.0),
        floor=config.get('floor', 0.0),
        p=config.get('p', 1.0),
        variant=config.get('variant', 'causal'),
    )


def compute_soft_labels_causal_online(
    df: pd.DataFrame,
    soft_pre_bars: int = 30,
    soft_post_bars: int = 0,
    decay_type: str = 'triangular',
    decay_tau: float = 10.0,
    floor: float = 0.0,
    p: float = 1.0,
    variant: str = 'causal',
    confirmation_lag: int = 10,
    is_min_col: str = 'is_min',
    is_max_col: str = 'is_max',
) -> pd.DataFrame:
    """
    Compute CAUSAL ONLINE soft labels - pivots confirmed with lag.
    
    This is the STRICTLY CAUSAL alternative to teacher_hindsight mode.
    
    DIFFERENCE FROM TEACHER HINDSIGHT:
    - teacher_hindsight: Pivot at t is known immediately (uses future data)
    - causal_online: Pivot at t is only confirmed after confirmation_lag bars
    
    This means:
    - Soft labels are DELAYED by confirmation_lag bars
    - At time t, we only know about pivots that occurred at t - confirmation_lag
    - This mimics real-time trading where pivots are confirmed after the fact
    
    Args:
        df: DataFrame with pivot columns (is_min, is_max)
        soft_pre_bars: Bars BEFORE confirmed pivot
        soft_post_bars: Bars AFTER confirmed pivot (default: 0 for causal)
        decay_type: Decay function type
        decay_tau: Exponential decay rate
        floor: Minimum soft label value
        p: Power for decay curve
        variant: 'causal' (pre-only) recommended
        confirmation_lag: Bars to wait before confirming pivot (default: 10)
        is_min_col: Column name for MIN pivot
        is_max_col: Column name for MAX pivot
        
    Returns:
        DataFrame with soft labels added, shifted by confirmation_lag
        
    USAGE:
        # For comparing teacher_hindsight vs causal_online:
        df_teacher = compute_soft_labels_segment_mapping(df, ...)
        df_causal = compute_soft_labels_causal_online(df, confirmation_lag=10, ...)
        
        # Then compare PF OOS between the two
    """
    work = df.copy()
    n = len(work)
    
    # First, apply standard segment mapping
    work = compute_soft_labels_segment_mapping(
        df=work,
        soft_pre_bars=soft_pre_bars,
        soft_post_bars=soft_post_bars,
        decay_type=decay_type,
        decay_tau=decay_tau,
        floor=floor,
        p=p,
        variant=variant,
        is_min_col=is_min_col,
        is_max_col=is_max_col,
    )
    
    # Then, apply causal shift: delay soft labels by confirmation_lag
    # This simulates the delay in confirming a pivot in real-time
    soft_cols = ['soft_min', 'soft_max', 'soft_combined', 'soft_segment_weight']
    
    for col in soft_cols:
        if col in work.columns:
            # Shift forward by confirmation_lag (so value at t reflects info up to t-lag)
            work[col] = work[col].shift(confirmation_lag).fillna(floor)
    
    # Also shift distance columns
    dist_cols = ['dist_to_next_pivot', 'dist_from_prev_pivot', 
                 'bars_to_next_min', 'bars_to_next_max',
                 'bars_from_prev_min', 'bars_from_prev_max']
    
    for col in dist_cols:
        if col in work.columns:
            work[col] = work[col].shift(confirmation_lag).fillna(-1).astype(np.int32)
    
    # Mark the label mode
    work['label_mode'] = 'causal_online'
    work['confirmation_lag'] = confirmation_lag
    
    return work


# ============= ESEMPIO DI UTILIZZO =============
if __name__ == '__main__':
    # Test con dati sintetici
    np.random.seed(42)
    n = 500
    
    # Genera serie sintetica con trend e rumore
    t = np.arange(n)
    price = 2600 + 20 * np.sin(t / 50) + np.random.randn(n) * 2
    
    test_df = pd.DataFrame({
        'timestamp': pd.date_range('2025-01-01', periods=n, freq='1min'),
        'close': price,
        'is_min': 0,
        'is_max': 0
    })
    test_df = test_df.set_index('timestamp')
    
    # Aggiungi alcuni pivot manuali
    test_df.loc[test_df.index[50], 'is_min'] = 1
    test_df.loc[test_df.index[150], 'is_max'] = 1
    test_df.loc[test_df.index[250], 'is_min'] = 1
    test_df.loc[test_df.index[350], 'is_max'] = 1
    
    # Calcola ATR
    test_df['atr'] = test_df['close'].rolling(14).std()
    
    # Test continuous
    print("=== TEST CONTINUOUS WEIGHTS ===")
    result_cont = compute_soft_labels_continuous(test_df)
    print(f"Soft weight range: [{result_cont['soft_weight_combined'].min():.4f}, {result_cont['soft_weight_combined'].max():.4f}]")
    print(f"Non-zero weights: {(result_cont['soft_weight_combined'] > 0.01).sum()} / {len(result_cont)}")
    
    # Test discrete
    print("\n=== TEST DISCRETE CLASSES ===")
    result_disc = compute_soft_labels_discrete(test_df, atr_based=True)
    print("Class distribution:")
    print(result_disc['soft_class'].value_counts().sort_index())
    
    # Test ATR mask
    print("\n=== TEST ATR PROXIMITY MASK ===")
    result_mask = compute_atr_based_proximity_mask(test_df)
    print(f"Near pivot (ATR-based): {result_mask['near_pivot_atr'].sum()} / {len(result_mask)}")
    print(f"Avg window size: {result_mask['atr_window_bars'].mean():.1f} bars")


# ===========================================================================
# SWING SOFT LABELS (DELEGA 1 — Continuous Swing Distribution)
# ===========================================================================

def compute_swing_soft_labels(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute continuous swing-normalized soft labels between consecutive pivots.

    For each bar ``t`` between two consecutive pivot points ``pivot_i`` and
    ``pivot_j``, the label is:

        soft = np.clip((p_t - p_min) / (p_max - p_min), 0.0, 1.0)
        soft_swing_position = soft * 100

    where ``p_min = min(p_i, p_j)`` and ``p_max = max(p_i, p_j)``.

    For a MIN → MAX swing this naturally rises from 0 to 100.
    For a MAX → MIN swing it naturally falls from 100 to 0.

    Edge cases:
    - ``abs(p_max - p_min) < 1e-6`` (identical pivot prices): value = 50.
    - Bars before the first pivot or after the last pivot: NaN.
      These rows should be excluded from training.

    Args:
        df: DataFrame with columns ``['close']`` and at least one of:
            - ``['sequence_point']`` (values 'MIN'/'MAX'/'NEUTRAL') — preferred
            - ``['is_min', 'is_max']`` — fallback
            Optionally ``['high', 'low']`` for more accurate pivot prices.

    Returns:
        DataFrame with added column:
        - ``soft_swing_position``: float in [0, 100] or NaN outside pivot pairs.
    """
    work = df.copy()
    n = len(work)
    soft_swing_position = np.full(n, np.nan, dtype=np.float64)

    close_vals = work['close'].values
    high_vals = work['high'].values if 'high' in work.columns else close_vals
    low_vals = work['low'].values if 'low' in work.columns else close_vals

    # Build ordered list of (positional_index, type) pairs for pivots.
    if 'sequence_point' in work.columns:
        pivot_mask = work['sequence_point'].isin(['MIN', 'MAX']).values
        pivot_locs = np.where(pivot_mask)[0]
        pivot_types = work['sequence_point'].values[pivot_locs]
    elif 'is_min' in work.columns and 'is_max' in work.columns:
        min_locs = np.where(work['is_min'].values == 1)[0]
        max_locs = np.where(work['is_max'].values == 1)[0]
        all_locs = np.concatenate([min_locs, max_locs])
        all_types = np.concatenate([
            np.full(len(min_locs), 'MIN', dtype=object),
            np.full(len(max_locs), 'MAX', dtype=object),
        ])
        sort_order = np.argsort(all_locs, kind='stable')
        pivot_locs = all_locs[sort_order]
        pivot_types = all_types[sort_order]
    else:
        work['soft_swing_position'] = np.nan
        return work

    if len(pivot_locs) < 2:
        work['soft_swing_position'] = np.nan
        return work

    # Iterate through consecutive pivot pairs and fill each segment.
    for k in range(len(pivot_locs) - 1):
        i_pos = int(pivot_locs[k])
        j_pos = int(pivot_locs[k + 1])
        i_type = pivot_types[k]
        j_type = pivot_types[k + 1]

        # Use low/high for pivot prices when available, otherwise close.
        p_i = float(low_vals[i_pos]) if i_type == 'MIN' else float(high_vals[i_pos])
        p_j = float(low_vals[j_pos]) if j_type == 'MIN' else float(high_vals[j_pos])

        p_min = min(p_i, p_j)
        p_max = max(p_i, p_j)

        # Segment [i_pos, j_pos] inclusive.
        p_t = close_vals[i_pos: j_pos + 1]

        if abs(p_max - p_min) < 1e-6:
            soft_swing_position[i_pos: j_pos + 1] = 50.0
        else:
            soft = np.clip((p_t - p_min) / (p_max - p_min), 0.0, 1.0) * 100.0
            soft_swing_position[i_pos: j_pos + 1] = soft

    work['soft_swing_position'] = soft_swing_position
    return work


# ===========================================================================
# SWING WEIGHT (derived from soft_swing_position — high weight near pivots)
# ===========================================================================

def compute_swing_weight(df: pd.DataFrame, min_weight: float = 0.1) -> pd.DataFrame:
    """
    Derive ``soft_swing_weight`` from ``soft_swing_position``.

    Bars near the endpoints of a swing leg (near BUY or SELL pivots) carry
    high weight because they are closest to the actionable turning points.
    Bars at the midpoint of a leg are less informative and carry lower weight.

    Formula::

        dist_from_mid = abs(soft_swing_position - 50.0) / 50.0   # in [0, 1]
        soft_swing_weight = max(dist_from_mid, min_weight)

    Where ``min_weight`` ensures no sample is completely ignored.

    Args:
        df: DataFrame that already contains ``soft_swing_position``.
        min_weight: Minimum weight for any bar (default 0.1).

    Returns:
        DataFrame with added ``soft_swing_weight`` column.
        Rows where ``soft_swing_position`` is NaN receive ``min_weight``.
    """
    work = df.copy()
    if 'soft_swing_position' not in work.columns:
        work['soft_swing_weight'] = float(min_weight)
        return work

    pos = pd.to_numeric(work['soft_swing_position'], errors='coerce')
    dist_from_mid = (pos - 50.0).abs() / 50.0            # [0, 1], NaN where pos=NaN
    weight = dist_from_mid.clip(lower=float(min_weight))  # [min_weight, 1]
    weight = weight.fillna(float(min_weight))              # NaN bars → min_weight

    work['soft_swing_weight'] = weight.astype(np.float32)
    return work
