#!/usr/bin/env python3
"""
Label Sweep V2 - Complete multi-scale intelligent pivot detection optimization.

Full V2 features integrated:
- Multi-scale Savitzky-Golay with intelligent concordance merge
- Advanced scoring: precision, distance, clean ratio, density penalty
- Convergence detection with top-5 variance monitoring
- Auto-save incremental results with fingerprinting
- Storage management with registry
- 4-tier intelligent modes (quick/auto/extended/full)

Usage:
    python3 -m algorithm.sweep.sweep_labels --mode full --trials 300 \\
        --csv storage/runs_gold_mgc/<tid>/2_features.csv \\
        --run-config storage/runs_gold_mgc/<tid>/config/global_config.json
"""
import sys
import os
import json
import hashlib
import argparse
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional
import warnings
warnings.filterwarnings('ignore')

import pandas as pd
import numpy as np
from scipy.signal import savgol_filter

try:
    import optuna
    optuna.logging.set_verbosity(optuna.logging.WARNING)
except ImportError:
    optuna = None

from config.config_manager import ConfigManager

# ============================================================================
# SWEEP MODES CONFIGURATION - Real-time optimized
# ============================================================================
# ── Righello dello STADIO 2 (2026-08-04) ────────────────────────────────────────
# Un pivot conta come UTILE se il movimento fino al successivo vale almeno
# REF_K volte l'ATR di riferimento del tratto. Il periodo e' FISSO e non e' quello
# sweepato: se si muovesse col parametro sotto esame, ogni configurazione verrebbe
# giudicata con un righello diverso e il confronto non varrebbe niente.
# La soglia nasce dai prezzi dell'asset, quindi gold_mgc e btc ricevono severita'
# confrontabile senza nessun modello di costo.
REF_ATR_PERIOD = 60  # conservato per diagnostica storica
REF_K = 1.0

# Severita' della soglia usata dall'OBIETTIVO dello sweep (stadio 3, 2026-08-05).
# REF_K=1 resta per la diagnostica `excess_pct`, che va confrontata con lo storico.
# Perche' 3 e non 1: con k=1 l'84,5% dei pivot batte la soglia — non seleziona — e
# la quota risultante resta legata al conteggio (|rho| 0,755). Alzando k la
# dipendenza cala: k=2 -> 0,497, k=3 -> 0,252. A k=3 la quota misura qualita' e
# non quantita', che e' l'unico modo perche' lo sweep smetta di premiare chi
# etichetta di piu'.
SCORE_REF_K = 3.0

SWEEP_MODES = {
    'quick': {
        'grid_trials': 2,
        'bayesian_trials': 15,
        'early_stop_patience': 10,
        'early_stop_min_delta': 1.0,
        'param_step_coarse': True,
        'description': 'Quick test (~15-20min, quality 65-75)'
    },
    'auto': {
        'grid_trials': 5,
        'bayesian_trials': 80,
        'early_stop_patience': 15,
        'early_stop_min_delta': 0.5,
        'adaptive_convergence': True,
        'convergence_variance_threshold': 1.0,
        'convergence_window': 5,
        'param_step_coarse': False,
        'description': 'Intelligent adaptive (~45min-1h, quality 92-96)'
    },
    'extended': {
        'grid_trials': 10,
        'bayesian_trials': 150,
        'early_stop_patience': 25,
        'early_stop_min_delta': 0.2,
        'adaptive_convergence': False,
        'param_step_coarse': False,
        'description': 'Thorough search (~1.5-2.5h, quality 96-98)'
    },
    'full': {
        'grid_trials': 20,
        'bayesian_trials': 280,
        'early_stop_patience': None,
        'early_stop_min_delta': 0.0,
        'adaptive_convergence': False,
        'param_step_fine': True,
        'param_ranges_full': True,
        'description': 'Exhaustive fine-grained (~4-6h, quality 98-100)'
    }
}


class LabelSweepManager:
    """Complete Label Sweep manager with all V2 features."""
    
    def __init__(self, csv_path: str, mode: str = 'auto', storage_dir: str = 'storage/label_sweep'):
        self.csv_path = csv_path
        self.mode = mode
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        
        self.config = SWEEP_MODES[mode]
        self.results_history = []
        self.fingerprints_seen = set()
        
        # Results file with timestamp + pid.
        # 2026-08-04 — il timestamp al secondo NON basta: due mesi lanciati nello stesso
        # secondo dalla ricostruzione parallela finivano nello stesso CSV (gold_mgc
        # 202508+202509, btc 202511+202512), rendendo inservibile la tracciabilità per
        # trial. I pick non erano corrotti (ogni processo tiene il proprio best in
        # memoria), ma un output condiviso fra processi è la stessa classe di difetto
        # del dataset di dimensionamento cross-asset. Il pid rende il file esclusivo.
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        self.results_file = self.storage_dir / f'sweep_{mode}_{timestamp}_{os.getpid()}.csv'
        
        # Best config tracking
        self.best_score = 0.0
        self.best_config = None
        self.best_metrics = {}

        # CSV schema stabilization (avoid malformed append when dict keys vary between trials)
        self._csv_columns: List[str] = []
        
    def fingerprint_config(self, config: Dict) -> str:
        """Generate fingerprint for config to avoid duplicates."""
        config_str = json.dumps(config, sort_keys=True)
        return hashlib.md5(config_str.encode()).hexdigest()[:8]
    
    def save_result(self, config: Dict, score: float, metrics: Dict, stage: str = 'grid'):
        """Save result incrementally to CSV."""
        result = {
            'timestamp': datetime.now().isoformat(),
            'stage': stage,
            'score': score,
            **config,
            **{f'metric_{k}': v for k, v in metrics.items()}
        }
        
        self.results_history.append(result)
        
        # Save to CSV with a stable column order.
        # If a new key appears mid-run (common when metrics dict evolves), rewrite the file
        # with an updated header so downstream parsing is always safe.
        cols = list(result.keys())
        if not self._csv_columns:
            self._csv_columns = cols
        else:
            new_cols = [c for c in cols if c not in self._csv_columns]
            if new_cols:
                self._csv_columns.extend(new_cols)
                # Rewrite current session history with the expanded header.
                df_all = pd.DataFrame(self.results_history)
                df_all = df_all.reindex(columns=self._csv_columns)
                df_all.to_csv(self.results_file, index=False)
                return

        df = pd.DataFrame([result]).reindex(columns=self._csv_columns)
        if self.results_file.exists():
            df.to_csv(self.results_file, mode='a', header=False, index=False)
        else:
            df.to_csv(self.results_file, index=False)
    
    def check_convergence(self) -> bool:
        """Check convergence with top-5 variance monitoring."""
        if not self.config.get('adaptive_convergence', False):
            return False
        
        if len(self.results_history) < 20:
            return False
        
        # Get last N scores
        recent_scores = [r['score'] for r in self.results_history[-20:]]
        top_5 = sorted(recent_scores, reverse=True)[:5]
        
        if len(top_5) < 5:
            return False
        
        variance = np.var(top_5)
        threshold = self.config.get('convergence_variance_threshold', 1.0)
        
        converged = variance < threshold
        
        if converged:
            print(f"\n   📊 Convergence detected: top-5 variance = {variance:.3f} < {threshold}")
        
        return converged


def split_temporal(df: pd.DataFrame, train_pct: float = 0.60, val_pct: float = 0.20, test_pct: float = 0.20) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split dataframe temporally (train/val/test)."""
    n = len(df)
    train_end = int(n * train_pct)
    val_end = train_end + int(n * val_pct)
    return df.iloc[:train_end].copy(), df.iloc[train_end:val_end].copy(), df.iloc[val_end:].copy()


def load_sweep_dataframe(csv_path: str) -> pd.DataFrame:
    """Load a sweep CSV and normalize timestamp handling.

    The label sweep only requires temporal ordering (iloc split), so a true DateTimeIndex is
    preferred but not mandatory. If no parseable timestamp exists, the sweep proceeds using
    row order.
    """
    # 2026-08-08 — RIMOSSO il ripiego sul `gold_data.csv` di root.
    # Era: file non trovato → `[WARN]` → si sweepa il file di root. Su un asset in
    # catena quel file contiene i dati di UN ALTRO asset (o di un mese a caso, se
    # una ricostruzione parallela lo stava riscrivendo): si sarebbero scelti i
    # parametri di labelling di gold_mgc misurando le barre di btc, con una riga
    # di WARN come unica traccia. Un ingresso mancante ferma lo sweep.
    if not os.path.exists(csv_path):
        raise FileNotFoundError(
            f"sweep label: {csv_path} non esiste. Nessun ripiego sul gold_data.csv "
            f"di root: conterrebbe i dati di un altro asset o di un altro mese.")

    df = pd.read_csv(csv_path, index_col=None)

    # If timestamp is in index, move to columns
    if df.index.name == 'timestamp':
        df = df.reset_index()

    # If first column is unnamed but looks like timestamp, rename
    if len(df.columns) > 0 and df.columns[0] == 'Unnamed: 0':
        first_col = df.iloc[:, 0]
        try:
            pd.to_datetime(first_col)
            df = df.rename(columns={df.columns[0]: 'timestamp'})
        except Exception:
            pass

    # If still missing, try to find a column that looks like timestamp
    if 'timestamp' not in df.columns:
        for col in df.columns:
            lc = str(col).lower()
            if lc in ('timestamp', 'datetime', 'date', 'time') or 'time' in lc:
                try:
                    pd.to_datetime(df[col])
                    df = df.rename(columns={col: 'timestamp'})
                    break
                except Exception:
                    continue

    # If we have a timestamp column, set a DateTimeIndex.
    # IMPORTANT: we normalize to UTC to avoid DST / mixed-offset issues that can break sorting.
    if 'timestamp' in df.columns:
        ts = pd.to_datetime(df['timestamp'], utc=True, errors='coerce')
        valid = ts.notna()
        if int(valid.sum()) == 0:
            raise ValueError(
                "Found 'timestamp' column but it could not be parsed (all NaT). "
                "Fix timestamp format in the CSV (expected ISO8601 / timezone-aware strings)."
            )

        # If we lose more than a tiny fraction, fail fast (row-order sweep silently breaks label semantics).
        frac_bad = float((~valid).mean())
        if frac_bad > 0.001:
            bad_examples = df.loc[~valid, 'timestamp'].head(3).tolist()
            raise ValueError(
                f"Failed to parse {frac_bad*100:.2f}% of timestamps. Examples: {bad_examples}. "
                "Fix CSV timestamp formatting; sweep requires a valid chronological index."
            )

        df = df.loc[valid].copy()
        df['timestamp'] = ts.loc[valid]
        df = df.set_index('timestamp').sort_index()
    else:
        raise ValueError(
            "CSV has no 'timestamp' column. The label sweep requires a timestamp for chronological splits."
        )

    return df


# RIMOSSO 2026-08-08 — `apply_multiscale_labels`: rilevatore di pivot semplificato,
# duplicato di `algorithm/labelling/pivots_sg_atr`. Nessun consumatore in tutto il
# repository (verificato: esisteva solo la sua definizione). Un secondo rilevatore
# accanto a quello di produzione e' la stessa classe di difetto che ha prodotto lo
# scarto fra cio' che lo sweep misura e cio' che la produzione esegue: si valuta e
# si etichetta con UN solo rilevatore, quello di `LabellingManager`.


def calculate_advanced_metrics(df_labeled: pd.DataFrame) -> Dict[str, float]:
    """
    Calculate comprehensive label quality metrics.
    
    Metrics:
    - n_min, n_max, n_total: Pivot counts
    - density: Pivots per bar
    - avg_distance: Mean spacing between pivots
    - distance_std: Spacing consistency
    - false_positive_est: Estimated noise (consecutive same-type pivots)
    - spacing_consistency: Coefficient of variation of distances
    """
    is_min = df_labeled['is_min'].values
    is_max = df_labeled['is_max'].values
    
    n_min = int((is_min == 1).sum())
    n_max = int((is_max == 1).sum())
    n_total = n_min + n_max
    
    density = float(n_total) / len(df_labeled) if len(df_labeled) > 0 else 0.0
    
    # Pivot distances
    pivot_idx = np.where((is_min == 1) | (is_max == 1))[0]
    
    if len(pivot_idx) < 2:
        return {
            'n_min': n_min,
            'n_max': n_max,
            'n_total': n_total,
            'density': density,
            'avg_distance': 0.0,
            'distance_std': 0.0,
            'false_positive_est': 0.0,
            'spacing_consistency': 0.0,
            'delta_total_pct': 0.0,
            'delta_median_pct': 0.0,
            'useful_threshold_pct': 0.0,
            'n_useful': 0,
            'excess_pct': 0.0,
        }
    
    distances = np.diff(pivot_idx)
    avg_distance = float(np.mean(distances))
    distance_std = float(np.std(distances))
    
    # False positive estimation: consecutive same-type pivots
    false_positives = 0
    for i in range(1, len(df_labeled)):
        if is_min[i] == 1 and is_min[i-1] == 1:
            false_positives += 1
        if is_max[i] == 1 and is_max[i-1] == 1:
            false_positives += 1
    
    false_positive_rate = float(false_positives) / n_total if n_total > 0 else 0.0
    
    # Spacing consistency (lower is better)
    spacing_consistency = distance_std / avg_distance if avg_distance > 0 else 1.0

    # ── STADIO 2 (2026-08-04): quanto movimento di prezzo marcano le etichette ──
    # Il punteggio storico non ordinava: i suoi due riferimenti (`ideal_distance`=45
    # barre, banda densita' 0,0023-0,0034) descrivono un regime che su MGC non esiste
    # (reale: ~110 barre, ~0,009), quindi ogni configurazione cadeva nella coda piatta e
    # il metro non distingueva un quarto di pivot in piu' o in meno.
    # Qui si misura la cosa che conta: il movimento fino al pivot successivo.
    # `delta_total` da solo NON puo' essere l'obiettivo — per disuguaglianza triangolare
    # cresce sempre col numero di pivot, quindi premierebbe la configurazione piu' densa
    # e basta. L'obiettivo e' `n_useful`: quanti pivot muovono almeno una soglia di
    # RIFERIMENTO, calcolata dai prezzi e non dalla configurazione, cosi' tutte le prove
    # dello stesso mese sono confrontate col medesimo righello.
    # L'ancora e' il CAMMINO CASUALE, non una soglia scelta a mano. Su un tratto di L
    # barre il prezzo si sposta in media come sigma*sqrt(L) anche senza alcuna
    # direzione: un pivot merita l'etichetta solo se il suo movimento batte quello.
    # Cosi' la soglia si adatta alla lunghezza di CIASCUN tratto — pivot fitti hanno
    # tratti corti e soglia piu' bassa, quindi la densita' non regala vantaggio e
    # l'obiettivo non degenera in un contatore. Nessun costo, nessun numero cablato:
    # sigma esce dai prezzi dell'asset, quindi gold_mgc e btc ricevono severita'
    # confrontabile per costruzione.
    close_v = df_labeled['close'].to_numpy(dtype=float)
    rets = np.abs(np.diff(close_v)) / close_v[:-1] * 100.0
    sigma_bar = float(np.nanmedian(rets)) if len(rets) else 0.0

    piv_close = close_v[pivot_idx]
    deltas_pct = np.abs(np.diff(piv_close)) / piv_close[:-1] * 100.0
    span_bars = np.diff(pivot_idx).astype(float)
    thresholds = REF_K * sigma_bar * np.sqrt(np.maximum(span_bars, 1.0))
    useful_mask = deltas_pct >= thresholds
    n_useful = int(useful_mask.sum())
    useful_threshold_pct = float(np.median(thresholds)) if len(thresholds) else 0.0
    # Il MARGINE NETTO sul cammino casuale: ogni tratto porta quanto batte la soglia,
    # e chi non la batte porta un contributo NEGATIVO. Serve: un obiettivo che conta e
    # basta e' massimizzato da chi filtra meno, perche' filtrare puo' solo togliere —
    # misurato, `sensitivity=0` vinceva sempre. Un'etichetta che marca un non-movimento
    # non e' neutra, insegna rumore: deve pesare meno di zero. Cosi' l'ottimo cade a un
    # livello di filtro intermedio invece che al minimo.
    excess = float(np.sum(deltas_pct - thresholds))

    return {
        'n_min': n_min,
        'n_max': n_max,
        'n_total': n_total,
        'density': density,
        'avg_distance': avg_distance,
        'distance_std': distance_std,
        'false_positive_est': false_positive_rate,
        'spacing_consistency': spacing_consistency,
        'delta_total_pct': float(deltas_pct.sum()),
        'delta_median_pct': float(np.median(deltas_pct)),
        'useful_threshold_pct': float(useful_threshold_pct),
        'n_useful': n_useful,
        'excess_pct': excess,
    }


def evaluate_config(df_eval: pd.DataFrame, config: Dict,
                    base_config: Dict) -> Tuple[float, Dict]:
    """
    Evaluate label configuration with advanced multi-component scoring.
    
    Uses REAL LabellingManager to ensure sweep results match production.
    
    Scoring formula:
    - pivot_precision: 60% (distance from ideal ~45 bars)
    - pivot_distance: 25% (consistency of spacing)
    - non_pivot_clean: 15% (low false positive rate)
    
    Penalties:
    - density > 0.12 → score *= 0.70 (too many pivots)
    - false_positive_rate > 0.10 → score *= 0.85 (noisy labels)
    - spacing_consistency > 0.50 → score *= 0.90 (irregular spacing)

    Soft-target QC (LSTM dense supervision):
    - % bars with pivot_within_N_soft > 0.1 must be within [3, 10]
    - % bars with pivot_within_N_soft > 0.3 must be within [1, 3]
    Configs outside these bands are heavily penalized to match production QC gates.
    """
    import copy as _copy

    from algorithm.labelling.labelling_manager import LabellingManager
    from algorithm.labelling.label_picks import apply_picks

    if not isinstance(base_config, dict) or not base_config:
        raise RuntimeError(
            "evaluate_config richiede il config DEL RUN come base. Nessun ripiego su "
            "ConfigManager(): quella e' la SSOT condivisa di gold spot, e le chiavi "
            "non sovrascritte (fra cui `strict_alternation`) verrebbero da li'. "
            "E' il difetto misurato il 2026-08-08: 248 pivot valutati contro 196 "
            "prodotti su gold_mgc 202512.")

    # I pick atterrano con la STESSA mappa che usa la produzione
    # (`algorithm/labelling/label_picks.PICK_MAP`): 13 chiavi, non 6. Ogni chiave
    # che non e' un parametro dello sweep resta quella del config del run — che e'
    # esattamente cio' che il labeller leggera' quando produrra' le label vere.
    base_config = _copy.deepcopy(base_config)
    apply_picks(base_config, config)

    lm = LabellingManager(base_config)
    df_val_labeled = lm.calculate_all_labels_and_sequences(df_eval.copy(), force_relabel=True)

    # NEW: derive dense soft target using the same params used by the LSTM training pipeline.
    try:
        models_cfg = (base_config.get('models', {}) or {})
        mt = (models_cfg.get('lstm_multitask', {}) or {})

        lookahead = int(mt.get('pivot_lookahead_bars', 30) or 30)
        within_mode = str(mt.get('pivot_within_mode', 'exp') or 'exp')
        within_tau = mt.get('pivot_within_tau_bars', None)
        within_tau = float(within_tau) if within_tau is not None else None
        df_val_labeled = lm.add_ml_direction_targets(
            df_val_labeled,
            lookahead_bars=lookahead,
            add_soft_probs=False,
            pivot_within_mode=within_mode,
            pivot_within_tau_bars=within_tau,
        )
    except Exception as _soft_err:
        # 2026-08-05 — ERA UN FALLBACK SILENZIOSO (`except: pass`).
        # Se la generazione del soft target falliva, lo sweep proseguiva senza dirlo e
        # il QC sui soft target non veniva applicato: le configurazioni venivano
        # promosse o scartate su un criterio diverso da quello dichiarato, e nessuno
        # poteva accorgersene. `.claude/rules/conventions.md` lo vieta esplicitamente.
        raise RuntimeError(
            f"generazione dei soft target fallita: {type(_soft_err).__name__}: {_soft_err}. "
            "Lo sweep NON prosegue con il punteggio legacy: il QC sui soft target fa "
            "parte del criterio di selezione, e saltarlo cambierebbe i pick in silenzio."
        ) from _soft_err

    # Calculate comprehensive metrics
    metrics = calculate_advanced_metrics(df_val_labeled)

    # Soft-target density diagnostics + penalty (align sweep with production QC gates).
    try:
        soft = pd.to_numeric(df_val_labeled.get('pivot_within_N_soft', 0.0), errors='coerce').fillna(0.0).astype(float).values
        pct_gt_01 = float((soft > 0.1).mean()) * 100.0 if len(soft) else 0.0
        pct_gt_03 = float((soft > 0.3).mean()) * 100.0 if len(soft) else 0.0
        metrics['soft_pct_gt_0p1'] = pct_gt_01
        metrics['soft_pct_gt_0p3'] = pct_gt_03

        # Read QC bands from config so sweep + training use the same gates.
        try:
            qc_cfg = (((base_config.get('training', {}) or {}).get('pipeline', {}) or {}).get('lstm_soft_label_qc', {}) or {})
            if not isinstance(qc_cfg, dict):
                qc_cfg = {}
        except Exception:
            qc_cfg = {}

        from algorithm.labelling.soft_label_qc import resolve_soft_label_qc_bands

        n_val = int(len(df_val_labeled))
        n_piv = int(pd.to_numeric(df_val_labeled.get('is_min', 0), errors='coerce').fillna(0).sum() + pd.to_numeric(df_val_labeled.get('is_max', 0), errors='coerce').fillna(0).sum())
        pivot_density_ratio = float(n_piv) / float(max(1, n_val))

        bands, bands_mode = resolve_soft_label_qc_bands(
            qc_cfg,
            pivot_density_ratio=pivot_density_ratio,
            lookahead_bars=lookahead,
            within_mode=within_mode,
            tau_bars=within_tau,
        )

        pct01_min = float(bands.pct01_min)
        pct01_max = float(bands.pct01_max)
        pct03_min = float(bands.pct03_min)
        pct03_max = float(bands.pct03_max)

        metrics['soft_pct_gt_0p1_min'] = pct01_min
        metrics['soft_pct_gt_0p1_max'] = pct01_max
        metrics['soft_pct_gt_0p3_min'] = pct03_min
        metrics['soft_pct_gt_0p3_max'] = pct03_max

        metrics['soft_qc_mode'] = str(bands_mode)
        metrics['soft_density_ok'] = (pct01_min <= pct_gt_01 <= pct01_max) and (pct03_min <= pct_gt_03 <= pct03_max)
    except Exception as _qc_err:
        # 2026-08-08 — era `metrics['soft_density_ok'] = True`: un QC non eseguito
        # veniva dichiarato superato, e il candidato passava su un criterio diverso
        # da quello annunciato. Vietato dalle convenzioni del progetto.
        raise RuntimeError(
            f"QC dei soft target non eseguito: {type(_qc_err).__name__}: {_qc_err}. "
            "Non lo dichiaro superato: e' un cancello del criterio di selezione."
        ) from _qc_err
    
    # Minimum pivot requirement
    if metrics['n_total'] < 10:
        return 0.0, metrics
    
    # Scoring components - ENHANCED for parameter sensitivity
    ideal_distance = 45.0
    distance_error = abs(metrics['avg_distance'] - ideal_distance)
    
    # Precision score: exponential penalty for distance from ideal
    # Range: 0-100, more sensitive to small changes
    precision_score = 100.0 * np.exp(-0.03 * distance_error)
    
    # Spacing consistency: reward uniform spacing (lower std is better)
    # Normalize by avg_distance to handle different scales
    spacing_norm = metrics['spacing_consistency'] / max(metrics['avg_distance'], 1.0)
    spacing_score = 100.0 * np.exp(-5.0 * spacing_norm)
    
    # Clean ratio score (inverse of false positives) - stronger penalty
    clean_score = 100.0 * (1.0 - metrics['false_positive_est']) ** 2
    
    # Density score: ABSOLUTE PRIORITY - must have 400-600 pivots
    # Target range: 0.0023-0.0034 density (400-600 pivots on 175k, scales to 80-120 on val set)
    # Acceptable: 0.0020-0.0040 (350-700 pivots)
    density = metrics['density']
    
    if 0.0023 <= density <= 0.0034:
        # Perfect range: 400-600 pivots on full dataset
        density_score = 100.0
    elif 0.0020 <= density < 0.0023:
        # Slightly low but acceptable (350-400 pivots)
        density_score = 85.0 + 15.0 * (density - 0.0020) / 0.0003
    elif 0.0034 < density <= 0.0040:
        # Slightly high but acceptable (600-700 pivots)
        density_score = 85.0 + 15.0 * (0.0040 - density) / 0.0006
    elif density < 0.0020:
        # Too few pivots - severely penalize
        density_score = max(0.0, 60.0 * (density / 0.0020))
    else:
        # Too many pivots (>700)
        density_score = max(20.0, 100.0 * np.exp(-3.0 * (density - 0.0040)))
    
    # I quattro componenti storici restano come DIAGNOSTICA, non come obiettivo.
    # Misurato il 2026-08-04 su 3.066 prove reali: erano tre inchiodati al massimo e
    # uno a zero, quindi il punteggio combinato valeva ~84,7 per qualunque
    # configurazione sana e l'unica variazione veniva dai moltiplicatori di penalita'.
    # Su 202507, 182 prove su 257 finivano entro 0,1 punti dalla migliore.
    metrics['diag_density_score'] = float(density_score)
    metrics['diag_spacing_score'] = float(spacing_score)
    metrics['diag_precision_score'] = float(precision_score)
    metrics['diag_clean_score'] = float(clean_score)

    # ── CANCELLI DURI: escludono i degeneri. Sono il lavoro dello STADIO 1 ──
    # Un config che li viola non e' "peggiore": e' inammissibile, e vale zero.
    if not bool(metrics.get('soft_density_ok', True)):
        metrics['penalty_soft_density'] = True
        return 0.0, metrics
    if metrics['density'] < 0.0020:
        metrics['penalty_too_sparse'] = True
        return 0.0, metrics
    if metrics['density'] > 0.08:
        metrics['penalty_density'] = True
        return 0.0, metrics
    if metrics['false_positive_est'] > 0.10:
        metrics['penalty_false_pos'] = True
        return 0.0, metrics

    # ── OBIETTIVO (STADIO 3, 2026-08-05): una QUOTA, non una somma ──
    # `excess_pct` e' una SOMMA sui tratti, quindi cresce col numero di pivot per
    # costruzione. Misurato sui 14 sweep del rebuild 2026-08-05:
    #     rho(excess, n_pivot) = 0,993 mediano  ->  era un CONTATORE, non un metro.
    # La correzione ovvia (media per pivot) NON risolve: misurata, rho = -0,852,
    # cioe' inverte il bias premiando i set radissimi. Ne' somma ne' media.
    #
    # Quello che NON dipende dal conteggio e' la QUOTA di pivot che batte la
    # soglia, e la dipendenza cala man mano che la soglia si fa severa:
    #     k=1 -> |rho| 0,755     k=2 -> 0,497     k=3 -> 0,252
    # Quindi: quota a k severo come obiettivo, densita' come VINCOLO (sopra, i
    # gate `penalty_too_sparse` / `penalty_density`) e non come premio. Cosi' un
    # set non guadagna etichettando di piu', e non guadagna etichettando di meno:
    # guadagna solo se i pivot che tiene marcano movimenti veri.
    #
    # Il punteggio storico resta esposto come `excess_pct` per confronto: e' la
    # colonna che mostra perche' tattiche buone venivano respinte (l'alternanza
    # stretta abbassa `excess` in 6 casi su 6 fra gold_mgc e btc, e migliora ogni
    # metrica di qualita').
    piv_idx = np.where((df_val_labeled['is_min'].values == 1)
                       | (df_val_labeled['is_max'].values == 1))[0]
    if len(piv_idx) < 3:
        metrics['penalty_too_sparse'] = True
        return 0.0, metrics
    _close = df_val_labeled['close'].to_numpy(dtype=float)
    _rets = np.abs(np.diff(_close)) / _close[:-1] * 100.0
    _sigma = float(np.nanmedian(_rets)) if len(_rets) else 0.0
    _pc = _close[piv_idx]
    _deltas = np.abs(np.diff(_pc)) / _pc[:-1] * 100.0
    _span = np.diff(piv_idx).astype(float)
    _thr = SCORE_REF_K * _sigma * np.sqrt(np.maximum(_span, 1.0))
    quota = float((_deltas >= _thr).mean())
    metrics['quota_batte_ref_k'] = quota
    metrics['score_ref_k'] = SCORE_REF_K
    score = 100.0 * quota
    return score, metrics


def generate_grid_configs(n_grid: int, mode: str) -> List[Dict]:
    """Generate strategic GRID configurations based on mode.
    
    FIX v3: Aligned with LabellingManager semantics:
    - sensitivity maps to min_swing_amplitude_atr (LOWER = more pivots)
    - Target: 400-600 pivots (density 0.0023-0.0034)
    - Use LOWER sensitivity values (1.0-2.0) to generate more pivots
    """
    
    # Base strategic configs - OPTIMIZED FOR HIGH PIVOT COUNT
    # LOWER sensitivity = more pivots (threshold less restrictive)
    # BALANCED VALUES: Target 400-600 pivots total (density 0.0023-0.0034)
    # min_bars_between: 20-30 (moderate spacing)
    # min_diff_ratio: 0.005-0.012 (0.5-1.2%) - CRITICAL TUNING PARAMETER
    base_configs = [
        {'sg_window_small': 12, 'sg_window_medium': 30, 'sg_window_large': 60, 'atr_period': 8, 'sensitivity': 0.8, 'min_bars_between': 22, 'min_diff_ratio': 0.007},
        {'sg_window_small': 15, 'sg_window_medium': 35, 'sg_window_large': 65, 'atr_period': 10, 'sensitivity': 1.0, 'min_bars_between': 25, 'min_diff_ratio': 0.009},
    ]
    
    if n_grid > 2:
        base_configs.extend([
            {'sg_window_small': 10, 'sg_window_medium': 28, 'sg_window_large': 58, 'atr_period': 7, 'sensitivity': 0.6, 'min_bars_between': 20, 'min_diff_ratio': 0.006},
            {'sg_window_small': 14, 'sg_window_medium': 32, 'sg_window_large': 62, 'atr_period': 9, 'sensitivity': 0.9, 'min_bars_between': 24, 'min_diff_ratio': 0.008},
            {'sg_window_small': 16, 'sg_window_medium': 36, 'sg_window_large': 66, 'atr_period': 10, 'sensitivity': 1.2, 'min_bars_between': 28, 'min_diff_ratio': 0.010},
        ])
    
    if n_grid > 5:
        base_configs.extend([
            {'sg_window_small': 11, 'sg_window_medium': 29, 'sg_window_large': 59, 'atr_period': 8, 'sensitivity': 0.7, 'min_bars_between': 21, 'min_diff_ratio': 0.0065},
            {'sg_window_small': 17, 'sg_window_medium': 37, 'sg_window_large': 67, 'atr_period': 11, 'sensitivity': 1.1, 'min_bars_between': 26, 'min_diff_ratio': 0.0095},
            {'sg_window_small': 13, 'sg_window_medium': 31, 'sg_window_large': 61, 'atr_period': 9, 'sensitivity': 0.85, 'min_bars_between': 23, 'min_diff_ratio': 0.0075},
            {'sg_window_small': 18, 'sg_window_medium': 38, 'sg_window_large': 68, 'atr_period': 11, 'sensitivity': 1.3, 'min_bars_between': 30, 'min_diff_ratio': 0.011},
            {'sg_window_small': 9, 'sg_window_medium': 27, 'sg_window_large': 57, 'atr_period': 7, 'sensitivity': 0.5, 'min_bars_between': 18, 'min_diff_ratio': 0.005},
        ])
    
    if n_grid > 10:
        # Extended configs with MORE variation in min_diff_ratio (CRITICAL PARAMETER)
        base_configs.extend([
            {'sg_window_small': 12, 'sg_window_medium': 30, 'sg_window_large': 60, 'atr_period': 8, 'sensitivity': 0.75, 'min_bars_between': 22, 'min_diff_ratio': 0.0055},
            {'sg_window_small': 14, 'sg_window_medium': 33, 'sg_window_large': 63, 'atr_period': 9, 'sensitivity': 0.85, 'min_bars_between': 24, 'min_diff_ratio': 0.0070},
            {'sg_window_small': 16, 'sg_window_medium': 35, 'sg_window_large': 65, 'atr_period': 10, 'sensitivity': 1.0, 'min_bars_between': 26, 'min_diff_ratio': 0.0085},
            {'sg_window_small': 8, 'sg_window_medium': 26, 'sg_window_large': 56, 'atr_period': 6, 'sensitivity': 0.6, 'min_bars_between': 19, 'min_diff_ratio': 0.0050},
            {'sg_window_small': 13, 'sg_window_medium': 32, 'sg_window_large': 62, 'atr_period': 9, 'sensitivity': 0.9, 'min_bars_between': 23, 'min_diff_ratio': 0.0078},
            {'sg_window_small': 15, 'sg_window_medium': 34, 'sg_window_large': 64, 'atr_period': 10, 'sensitivity': 1.1, 'min_bars_between': 25, 'min_diff_ratio': 0.0090},
            {'sg_window_small': 17, 'sg_window_medium': 36, 'sg_window_large': 66, 'atr_period': 11, 'sensitivity': 1.2, 'min_bars_between': 27, 'min_diff_ratio': 0.0100},
            {'sg_window_small': 11, 'sg_window_medium': 29, 'sg_window_large': 59, 'atr_period': 8, 'sensitivity': 0.7, 'min_bars_between': 21, 'min_diff_ratio': 0.0062},
            {'sg_window_small': 14, 'sg_window_medium': 31, 'sg_window_large': 61, 'atr_period': 9, 'sensitivity': 0.95, 'min_bars_between': 24, 'min_diff_ratio': 0.0080},
            {'sg_window_small': 19, 'sg_window_medium': 39, 'sg_window_large': 69, 'atr_period': 12, 'sensitivity': 1.3, 'min_bars_between': 29, 'min_diff_ratio': 0.0110},
        ])
    
    return base_configs[:n_grid]


def run_label_sweep(csv_path, mode='auto', iterations=None, max_iterations=None, auto_apply=False, auto_save=None, data_manager=None, base_config=None, **kwargs):
    """Backward-compatible wrapper for gold_train.py."""
    # Legacy params: data_manager (ignored), iterations/max_iterations -> n_trials, auto_save (ignored - always saves)
    n_trials = iterations or max_iterations or kwargs.get('n_trials')
    return run_label_sweep_main(csv_path=csv_path, sweep_mode=mode, n_trials=n_trials,
                                auto_apply=auto_apply, base_config=base_config)


def run_label_sweep_main(csv_path: str, sweep_mode: str = 'auto',
                        n_trials: Optional[int] = None, auto_apply: bool = False,
                        base_config: Optional[Dict] = None) -> Dict:
    """
    Run complete label sweep with all V2 features.
    
    Args:
        csv_path: Path to gold data CSV
        sweep_mode: Sweep mode ('quick', 'auto', 'extended', 'full')
        n_trials: Override Bayesian trials count
        auto_apply: Auto-apply best config to global_config.json
    
    Returns:
        Dict with best_config, best_score, test_score, test_metrics
    """
    if sweep_mode not in SWEEP_MODES:
        raise ValueError(f"Invalid sweep_mode. Choose from: {list(SWEEP_MODES.keys())}")

    if not isinstance(base_config, dict) or not base_config:
        raise RuntimeError(
            "run_label_sweep richiede `base_config`: il config DEL RUN. Il ripiego su "
            "ConfigManager() e' stato rimosso il 2026-08-08 — era la causa per cui lo "
            "sweep valutava con `strict_alternation` spenta mentre la produzione "
            "etichettava con quella accesa (248 pivot contro 196 su gold_mgc 202512, "
            "scarto sistematico su 14 mesi su 14).")
    
    # Initialize manager
    manager = LabelSweepManager(csv_path, sweep_mode)
    cfg = manager.config
    
    n_grid = cfg['grid_trials']
    n_bayes = n_trials if n_trials is not None else cfg['bayesian_trials']
    early_patience = cfg.get('early_stop_patience')
    early_delta = cfg.get('early_stop_min_delta', 0.0)
    
    print(f"\n🏷️  LABEL SWEEP V2 COMPLETE - {sweep_mode.upper()} MODE")
    print(f"   {cfg['description']}")
    print(f"   GRID trials: {n_grid} | Bayesian trials: {n_bayes}")
    if early_patience:
        print(f"   Early stop: patience={early_patience}, min_delta={early_delta}")
    else:
        print(f"   Early stop: DISABLED (exhaustive search)")
    
    if cfg.get('adaptive_convergence'):
        print(f"   Adaptive convergence: enabled (variance threshold={cfg.get('convergence_variance_threshold', 1.0)})")
    
    print(f"\n   Results will be saved to: {manager.results_file}")
    
    # Load and prepare data (timestamp optional; row-order split supported)
    df = load_sweep_dataframe(csv_path)
    
    # ── DOMINIO DI VALUTAZIONE: IL MESE INTERO (2026-08-08) ──────────────────
    # Ogni prova viene misurata sulle stesse barre che la produzione etichettera'.
    # Prima il punteggio nasceva su `df_val` (il 20% centrale di uno split
    # 60/20/20) e solo un cancello finale guardava il mese intero. Misurato sui 14
    # mesi di gold_mgc: il rapporto fra densita' sulla fetta e densita' sul mese
    # oscilla fra 0,26 e 4,14 — la fetta non predice il mese, in nessuno dei due
    # versi. Un bersaglio non e' un modello: non c'e' generalizzazione da stimare,
    # c'e' una definizione da misurare, e va misurata dove verra' usata.
    # `df_test` resta come DIAGNOSTICA (non entra nella scelta): e' la colonna
    # `test_score` che i documenti di preregistrazione leggono per la stabilita'.
    _, _, df_test = split_temporal(df)
    print(f"   Dominio di valutazione: mese INTERO ({len(df)} barre) · "
          f"fetta di sola diagnostica: {len(df_test)}")

    def _extract_config_from_result(result_row: Dict) -> Optional[Dict]:
        keys = [
            'sg_window_small',
            'sg_window_medium',
            'sg_window_large',
            'atr_period',
            'sensitivity',
            'min_bars_between',
            'min_diff_ratio',
        ]
        if not all(k in result_row for k in keys):
            return None
        return {
            'sg_window_small': int(result_row['sg_window_small']),
            'sg_window_medium': int(result_row['sg_window_medium']),
            'sg_window_large': int(result_row['sg_window_large']),
            'atr_period': int(result_row['atr_period']),
            'sensitivity': float(result_row['sensitivity']),
            'min_bars_between': int(result_row['min_bars_between']),
            'min_diff_ratio': float(result_row['min_diff_ratio']),
        }

    def _as_float(x, default: float = 0.0) -> float:
        try:
            return float(x)
        except Exception:
            return default

    def _as_bool(x, default: bool = True) -> bool:
        try:
            if isinstance(x, bool):
                return x
            if x is None:
                return default
            s = str(x).strip().lower()
            if s in ('true', '1', 'yes', 'y'):
                return True
            if s in ('false', '0', 'no', 'n'):
                return False
            return default
        except Exception:
            return default
    
    # ========== STAGE 1: GRID TRIALS ==========
    print(f"\n📍 STAGE 1: GRID Search ({n_grid} strategic configs)")
    
    grid_configs = generate_grid_configs(n_grid, sweep_mode)
    grid_results = []
    
    for i, config in enumerate(grid_configs):
        fingerprint = manager.fingerprint_config(config)
        
        if fingerprint in manager.fingerprints_seen:
            print(f"  GRID {i+1}/{n_grid}: SKIPPED (duplicate)")
            continue
        
        manager.fingerprints_seen.add(fingerprint)
        
        score, metrics = evaluate_config(df, config, base_config)
        grid_results.append((score, config))
        
        # Save result
        manager.save_result(config, score, metrics, stage='grid')
        
        # Update best
        if score > manager.best_score:
            manager.best_score = score
            manager.best_config = config.copy()
            manager.best_metrics = metrics.copy()
            marker = " ⭐ NEW BEST"
        else:
            marker = ""
        
        print(f"  GRID {i+1}/{n_grid}: Score={score:.2f}, Pivots={metrics['n_total']}, "
              f"Density={metrics['density']:.4f}, AvgDist={metrics['avg_distance']:.1f}{marker}")
    
    # ========== STAGE 2: BAYESIAN OPTIMIZATION ==========
    if n_bayes > 0 and optuna:
        print(f"\n🧠 STAGE 2: Bayesian Optimization ({n_bayes} max trials)")
        
        study = optuna.create_study(
            direction='maximize',
            sampler=optuna.samplers.TPESampler(seed=42, n_startup_trials=min(10, n_grid))
        )
        
        # Enqueue top GRID configs as warm-start
        top_grid = sorted(grid_results, key=lambda x: x[0], reverse=True)[:min(5, n_grid)]
        for score, config in top_grid:
            study.enqueue_trial(config)
        
        print(f"   Warm-started with top {min(5, n_grid)} GRID configs")
        
        trials_no_improve = 0
        
        def objective(trial):
            nonlocal trials_no_improve
            
            # Parameter ranges aligned with LabellingManager semantics
            # Target 400-600 pivots (density 0.0023-0.0034)
            # min_diff_ratio: 0.005-0.012 (0.5-1.2%) - CRITICAL TUNING PARAMETER
            if sweep_mode == 'full':
                config = {
                    'sg_window_small': trial.suggest_int('sg_window_small', 8, 20, step=1),
                    'sg_window_medium': trial.suggest_int('sg_window_medium', 25, 42, step=2),
                    'sg_window_large': trial.suggest_int('sg_window_large', 55, 72, step=2),
                    'atr_period': trial.suggest_int('atr_period', 5, 15, step=1),
                    'sensitivity': trial.suggest_float('sensitivity', 0.5, 1.5, step=0.1),
                    'min_bars_between': trial.suggest_int('min_bars_between', 18, 32, step=2),
                    # 2026-08-06 — ESTESO VERSO IL BASSO: era 0,005-0,012.
                    # Su gold_mgc 202512 (dicembre, mercato sottile per le festivita')
                    # NESSUNA configurazione reggeva sul mese INTERO: sul campione di
                    # validazione la densita' stava sopra la soglia, ma sul mese
                    # completo cadeva sotto. Con il limite inferiore a 0,005 la griglia
                    # non ha modo di produrre abbastanza pivot su un mese rado, e lo
                    # sweep non ha alcuna configurazione ammissibile da offrire.
                    # 0,002 e' il fondo utile misurato, non un numero scelto a caso.
                    'min_diff_ratio': trial.suggest_float('min_diff_ratio', 0.002, 0.012, step=0.001)
                }
            elif cfg.get('param_step_coarse'):
                config = {
                    'sg_window_small': trial.suggest_int('sg_window_small', 8, 19, step=6),
                    'sg_window_medium': trial.suggest_int('sg_window_medium', 26, 40, step=7),
                    'sg_window_large': trial.suggest_int('sg_window_large', 56, 70, step=7),
                    'atr_period': trial.suggest_int('atr_period', 6, 14, step=3),
                    'sensitivity': trial.suggest_float('sensitivity', 0.6, 1.2, step=0.3),
                    'min_bars_between': trial.suggest_int('min_bars_between', 20, 30, step=4),
                    'min_diff_ratio': trial.suggest_float('min_diff_ratio', 0.006, 0.011, step=0.002)
                }
            else:
                config = {
                    'sg_window_small': trial.suggest_int('sg_window_small', 8, 19, step=2),
                    'sg_window_medium': trial.suggest_int('sg_window_medium', 26, 40, step=3),
                    'sg_window_large': trial.suggest_int('sg_window_large', 56, 70, step=3),
                    'atr_period': trial.suggest_int('atr_period', 6, 14, step=2),
                    'sensitivity': trial.suggest_float('sensitivity', 0.6, 1.2, step=0.2),
                    'min_bars_between': trial.suggest_int('min_bars_between', 20, 30, step=3),
                    'min_diff_ratio': trial.suggest_float('min_diff_ratio', 0.006, 0.011, step=0.001)
                }
            
            # Check for duplicates
            fingerprint = manager.fingerprint_config(config)
            if fingerprint in manager.fingerprints_seen:
                return 0.0
            
            manager.fingerprints_seen.add(fingerprint)
            
            # Evaluate
            score, metrics = evaluate_config(df, config, base_config)
            
            # Save result
            manager.save_result(config, score, metrics, stage='bayesian')
            
            # Track improvement
            # NOTE: Use strict improvement so we don't spam 'NEW BEST' on ties when early_delta==0.
            if score > (manager.best_score + float(early_delta or 0.0)):
                manager.best_score = score
                manager.best_config = config.copy()
                manager.best_metrics = metrics.copy()
                trials_no_improve = 0
                print(f"  Trial {trial.number+1}: Score={score:.2f} ⭐ NEW BEST "
                      f"(pivots={metrics['n_total']}, density={metrics['density']:.4f}, "
                      f"avgdist={metrics['avg_distance']:.1f})")
            else:
                trials_no_improve += 1
                if trial.number % 10 == 0:
                    print(f"  Trial {trial.number+1}: Score={score:.2f} "
                          f"(no improve: {trials_no_improve}/{early_patience if early_patience else 'inf'})")
            
            # Check convergence
            if manager.check_convergence():
                print(f"   🎯 Adaptive convergence reached - stopping early")
                study.stop()
                return score
            
            # Early stopping
            if early_patience and trials_no_improve >= early_patience:
                print(f"\n   🛑 Early stop triggered at trial {trial.number+1} "
                      f"(no improvement for {early_patience} trials)")
                study.stop()
            
            return score
        
        # Run optimization
        study.optimize(objective, n_trials=n_bayes, show_progress_bar=False, catch=(Exception,))
        
        print(f"\n   Bayesian completed: {len(study.trials)} trials executed")
        
        # Update best from study if better
        if study.best_value > manager.best_score:
            manager.best_score = study.best_value
            manager.best_config = study.best_params.copy()
    
    # ========== SELEZIONE FINALE — UN SOLO SELETTORE (2026-08-08) ==========
    # Qui c'erano DUE selettori con due bande diverse:
    #   1. "robust selection": rivalutava i primi 25 candidati e pretendeva una
    #      densita' dentro la banda di Gate A letta dal config ROOT (0,65%-1,2%,
    #      cioe' 6,5-12 per mille). Misurato sui 14 mesi di gold_mgc: solo 3 mesi
    #      avevano candidati dentro quella banda, quindi per 11 mesi su 14 decideva
    #      il suo ramo di RIPIEGO, che promuove "chi viola di meno" — un fallback
    #      silenzioso travestito da criterio;
    #   2. il cancello full-month, che pretende la banda vera [2, 80] per mille.
    # Due criteri incoerenti sullo stesso oggetto: il primo e' stato RIMOSSO.
    #
    # Ora il punteggio di ogni prova nasce gia' sul mese intero, col config del run
    # (vedi `evaluate_config`), quindi la classifica e' ordinata sulla cosa vera e
    # la densita' di ciascun candidato e' gia' stata misurata: il cancello non
    # ricalcola nulla, legge `metric_density` dalla storia delle prove.
    #
    # La banda e' quella della sentinella (`scripts/sentinella_label.py`): sotto 2
    # per mille la supervisione e' troppo rada per allenare, sopra 80 il bersaglio
    # degenera. Un solo metro, dallo sweep al cancello finale.
    DENSITA_MIN, DENSITA_MAX = 0.0020, 0.08
    _CHIAVI = ('sg_window_small', 'sg_window_medium', 'sg_window_large',
               'atr_period', 'sensitivity', 'min_bars_between', 'min_diff_ratio')

    _cands = sorted(
        [r for r in manager.results_history
         if isinstance(r.get('score'), (int, float)) and r['score'] > 0],
        key=lambda r: -float(r['score']),
    )
    _scelto, _scartati = None, []
    for _r in _cands:
        _cfg = _extract_config_from_result(_r)
        if _cfg is None:
            continue
        _dens = float(_r.get('metric_density', 0.0) or 0.0)
        if DENSITA_MIN <= _dens <= DENSITA_MAX:
            _scelto = (_cfg, _dens, float(_r['score']), _r)
            break
        _scartati.append((round(_dens, 5), round(float(_r['score']), 2)))

    if _scelto is None:
        raise RuntimeError(
            f"NESSUNA delle {len(_cands)} configurazioni con punteggio positivo ha una "
            f"densita' dentro [{DENSITA_MIN}, {DENSITA_MAX}] sul mese INTERO. "
            f"Scartate (densita', punteggio): {_scartati[:20]}"
            f"{' ...' if len(_scartati) > 20 else ''}. "
            "Il mese non e' etichettabile con questa griglia: non promuovo una "
            "configurazione che la produzione applicherebbe fuori banda, e non "
            "ripiego sul 'meno peggio'.")

    if _scelto[0] != manager.best_config:
        print(f"\n⚠️  CANCELLO DENSITA': la prima in classifica e' fuori banda sul mese "
              f"intero. Scartate {len(_scartati)}: {_scartati[:10]}")
        print(f"   Promossa la prima ammissibile: densita' {_scelto[1]:.5f}, "
              f"punteggio {_scelto[2]:.2f}")
    else:
        print(f"\n✅ CANCELLO DENSITA': la prima in classifica e' ammissibile "
              f"(densita' {_scelto[1]:.5f})")

    manager.best_config = _scelto[0]
    manager.best_score = _scelto[2]
    manager.best_metrics = {k.replace('metric_', ''): v for k, v in _scelto[3].items()
                            if isinstance(k, str) and k.startswith('metric_')}

    print(f"\n{'='*70}")
    print(f"📊 BEST CONFIGURATION (validation score: {manager.best_score:.2f})")
    print(f"{'='*70}")
    for key, value in manager.best_config.items():
        print(f"   {key}: {value}")
    
    print(f"\n   Best metrics on validation set:")
    for key, value in manager.best_metrics.items():
        if isinstance(value, float):
            print(f"   {key}: {value:.4f}")
        else:
            print(f"   {key}: {value}")
    
    # Evaluate on test set
    print(f"\n🎯 TEST SET EVALUATION:")
    test_score, test_metrics = evaluate_config(df_test, manager.best_config, base_config)
    print(f"   Score: {test_score:.2f}")
    print(f"   Pivots: {test_metrics['n_total']} (min={test_metrics['n_min']}, max={test_metrics['n_max']})")
    print(f"   Density: {test_metrics['density']:.4f}")
    print(f"   Avg distance: {test_metrics['avg_distance']:.1f} bars (std={test_metrics['distance_std']:.1f})")
    print(f"   False positive rate: {test_metrics['false_positive_est']:.2%}")
    print(f"   Spacing consistency: {test_metrics['spacing_consistency']:.3f}")
    
    # Save best config to JSON with REAL values (fix None bug)
    best_config_file = manager.storage_dir / f'best_config_{sweep_mode}.json'
    
    # Serialize config with explicit type conversion
    serializable_config = {}
    for key, value in manager.best_config.items():
        if isinstance(value, (int, float, str, bool)):
            serializable_config[key] = value
        elif hasattr(value, 'item'):  # numpy types
            serializable_config[key] = value.item()
        else:
            serializable_config[key] = str(value)
    
    # Serialize metrics
    serializable_metrics = {}
    for key, value in test_metrics.items():
        if isinstance(value, (int, float, str, bool)):
            serializable_metrics[key] = value
        elif hasattr(value, 'item'):  # numpy types
            serializable_metrics[key] = value.item()
        else:
            serializable_metrics[key] = str(value)
    
    with open(best_config_file, 'w') as f:
        json.dump({
            'sweep_mode': sweep_mode,
            'timestamp': datetime.now().isoformat(),
            'config': serializable_config,
            'validation_score': float(manager.best_score),
            'test_score': float(test_score),
            'test_metrics': serializable_metrics
        }, f, indent=2)
    
    print(f"\n💾 Best config saved to: {best_config_file}")
    print(f"   Full results saved to: {manager.results_file}")
    
    # ── auto_apply RIMOSSO (2026-08-08) ──────────────────────────────────────
    # Scriveva i pick nella `config/global_config.json` CONDIVISA costruendo un
    # `ConfigManager()` senza percorso, e lo faceva con una TERZA copia scritta a
    # mano della mappa dei pick (incompleta: niente `min_pivot_strength_atr`,
    # niente `window_list`). Era gia' forzato a False per ogni asset diverso da
    # gold (`gold_train.py`), e gold spot e' deprecato dal 2026-08-03: sugli asset
    # in catena non ha mai girato. I pick li applica `gold_train` al config DEL RUN
    # con `algorithm.labelling.label_picks.apply_picks`, che e' l'unica mappa viva.
    if auto_apply:
        raise RuntimeError(
            "auto_apply e' stato rimosso: scriveva la SSOT condivisa di gold spot con "
            "una copia incompleta della mappa dei pick. I pick si applicano al config "
            "DEL RUN con algorithm.labelling.label_picks.apply_picks.")

    return {
        'best_config': manager.best_config,
        'best_score': manager.best_score,
        'test_score': test_score,
        'test_metrics': test_metrics,
        # 2026-08-08 — le metriche del promosso misurate sul MESE INTERO, cioe' la
        # PREVISIONE dello sweep su cosa la produzione consegnera'. Servono al
        # cancello di coerenza in `gold_train.step_generate_labels`: la produzione
        # deve restituire ESATTAMENTE questi pivot. Senza questo campo il cancello
        # non ha un termine di paragone, ed e' il cancello che mancava nei tre giri
        # di correzioni del labelling (5, 7 e 8 agosto).
        'best_metrics_full_month': manager.best_metrics,
        'results_file': str(manager.results_file),
        'total_trials': len(manager.results_history)
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description='Label Sweep V2 Complete - Multi-scale pivot detection optimization',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Quick test
  python3 -m algorithm.sweep.sweep_labels --mode quick
  
  # Auto mode with convergence detection
  python3 -m algorithm.sweep.sweep_labels --mode auto --run-config <run>/config/global_config.json
  
  # Full exhaustive search
  python3 -m algorithm.sweep.sweep_labels --mode full --trials 300
  
  # Extended with custom CSV
  python3 -m algorithm.sweep.sweep_labels --mode extended --csv custom_data.csv
        """
    )
    
    parser.add_argument('--csv', required=True,
                       help='2_features.csv DEL RUN. Obbligatorio: un default che punta '
                            'al gold_data.csv di root fa sweepare i dati di un altro asset.')
    parser.add_argument('--mode', default='auto', 
                       choices=['quick', 'auto', 'extended', 'full'],
                       help='Sweep mode (default: auto)')
    parser.add_argument('--trials', type=int, default=None,
                       help='Override Bayesian trials count')
    # --auto-apply RIMOSSO (2026-08-08): il writer che alimentava non esiste piu'.
    parser.add_argument('--run-config', required=True,
                       help='config DEL RUN su cui valutare (storage/runs_<asset>/<tid>/'
                            'config/global_config.json). Obbligatorio: e\' la base che la '
                            'produzione usa per etichettare, e valutare con un\'altra base '
                            'e\' il difetto corretto il 2026-08-08.')
    parser.add_argument('--storage-dir', default='storage/label_sweep',
                       help='Storage directory for results (default: storage/label_sweep)')
    
    args = parser.parse_args()
    
    try:
        result = run_label_sweep_main(
            csv_path=args.csv,
            sweep_mode=args.mode,  # Fixed: use sweep_mode not mode
            n_trials=args.trials,
            base_config=json.loads(Path(args.run_config).read_text()),
        )
        
        print(f"\n{'='*70}")
        print(f"✅ SWEEP COMPLETE!")
        print(f"{'='*70}")
        print(f"   Total trials executed: {result['total_trials']}")
        print(f"   Best validation score: {result['best_score']:.2f}")
        print(f"   Test score: {result['test_score']:.2f}")
        print(f"   Results saved to: {result['results_file']}")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
