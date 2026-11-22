#!/usr/bin/env python3
"""Schema-v3 LSTM PRE sweep (preflight).

This module replaces the deprecated V2-only `algorithm.sweep.sweep_lstm` PRE sweep
when the training pipeline is running the schema-v3 multitask LSTM.

Goals:
- Run a small number of fast training trials on a capped dataset.
- Score trials using schema-v3 masked/weighted validation metrics.
- Emit a "calibration preset" JSON under the current run directory.
- Optionally auto-apply best hyperparameters to the active ConfigManager.

Design constraints:
- Must not overwrite production artifacts under `models/lstm/`.
- Must be runnable from within `gold_train.py` without extra deps.
"""

from __future__ import annotations

import copy
import json
import os
import random
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd

from config.config_manager import ConfigManager


def _write_json_atomic(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(_json_safe(payload), f, indent=2)
    tmp.replace(path)


def _write_leaderboard(out_dir: Path, *, sweep_mode: str, results: List[Dict[str, Any]]) -> None:
    leaderboard = sorted(results, key=lambda r: float(r.get('score', float('-inf'))), reverse=True)
    _write_json_atomic(out_dir / 'results.json', {'sweep_mode': sweep_mode, 'results': leaderboard})


@dataclass(frozen=True)
class TrialConfig:
    direction_max_dist: Optional[float]
    learning_rate: float


def _deep_merge(target: Dict[str, Any], source: Dict[str, Any]) -> Dict[str, Any]:
    for key, value in (source or {}).items():
        if (
            key in target
            and isinstance(target.get(key), dict)
            and isinstance(value, dict)
        ):
            _deep_merge(target[key], value)
        else:
            target[key] = value
    return target


def _json_safe(obj: Any) -> Any:
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    return str(obj)


def _history_last(history: Dict[str, Any], key: str) -> Optional[float]:
    try:
        v = history.get(key)
        if isinstance(v, list) and v:
            vv = v[-1]
        else:
            vv = v
        if vv is None:
            return None
        return float(vv)
    except Exception:
        return None


def _pick_metric(history: Dict[str, Any], candidates: Iterable[str]) -> Tuple[Optional[str], Optional[float]]:
    for k in candidates:
        val = _history_last(history, k)
        if val is not None and np.isfinite(val):
            return k, float(val)
    return None, None


class TimingMetricsMissing(RuntimeError):
    """timing_first scoring requested but the pivot validation metrics are absent.

    Deliberately BLOCKING (no silent fallback to direction_first): silently
    selecting trials with the wrong metric would mask a misconfiguration and
    ship a model chosen by direction accuracy — the metric proven (~0.006
    outcome correlation) NOT to drive PnL."""


def _trial_score(history: Dict[str, Any], scoring_mode: str = 'direction_first') -> Tuple[float, Dict[str, Any]]:
    """Compute the selection score for a schema-v3 trial.

    scoring_mode:
      - 'direction_first' (default, legacy): validation weighted accuracy of the
        direction head, with a soft balance penalty.
      - 'timing_first' (L8 fix, 2026-06-10): PnL-aligned score. De-trended OOS
        analysis showed the edge comes from pivot TIMING + event QUALITY, while
        direction accuracy barely correlates with outcome, so selecting trials
        on direction accuracy optimizes the wrong head.
        Score = 0.5*val_pivot_quality_tier_w_acc + 0.3*val_pivot_time_bucket_w_acc
              + 0.2*val_direction_dual_w_acc, same balance penalty.
        BLOCKING: raises TimingMetricsMissing when pivot metrics are absent.

    Returns:
      (score, diagnostics)
    """
    _sm = (scoring_mode or '').strip().lower()

    # 'pivot_prob' (2026-06-15, POLICY-ALIGNED): maximize the AUC of pivot_within_N —
    # i.e. the quality of lstm_pivot_prob, the exact head the production policy consumes
    # (it gates on lstm_pivot_prob + buy/sell). The earlier 'pivot_time' proxy correlated
    # with net but the policy never reads time_bucket; this selects on what is actually used.
    if _sm == 'pivot_prob':
        _, a_pr = _pick_metric(history, ('val_pivot_within_N_aucpr',))
        _, a_roc = _pick_metric(history, ('val_pivot_within_N_auc_roc',))
        if a_pr is None and a_roc is None:
            raise TimingMetricsMissing(
                "pivot_prob scoring requires val_pivot_within_N_aucpr/auc_roc in history — got None.")
        # prefer AUCPR (pivots are rare → PR-AUC is the honest measure), fall back to ROC
        _v = a_pr if a_pr is not None else a_roc
        return float(_v), {'primary_metric': 'pivot_within_N_aucpr' if a_pr is not None else 'pivot_within_N_auc_roc',
                           'aucpr': a_pr, 'auc_roc': a_roc}

    # 'pivot_time' (2026-06-15): pure timing-bucket accuracy. RETRO-VALIDATED on all
    # 11 frozen months: corr(val_pivot_time_bucket_w_acc, net_OOS) = +0.523, the ONLY
    # candidate metric with a positive (and strong) correlation. The legacy dir_acc
    # scored -0.80 (it systematically picked the worst months); quality -0.28; the
    # combo q+t -0.02. So the selector should maximize timing accuracy alone.
    if _sm == 'pivot_time':
        _, t_acc = _pick_metric(history, ('val_pivot_time_bucket_w_acc',))
        if t_acc is None:
            raise TimingMetricsMissing(
                "pivot_time scoring requires val_pivot_time_bucket_w_acc in the "
                f"training history — got None. Refusing to fall back."
            )
        return float(t_acc), {
            'primary_metric': 'pivot_time_bucket_w_acc',
            'pivot_time_bucket_w_acc': float(t_acc),
        }

    if _sm == 'timing_first':
        _, q_acc = _pick_metric(history, ('val_pivot_quality_tier_w_acc',))
        _, t_acc = _pick_metric(history, ('val_pivot_time_bucket_w_acc',))
        _, d_acc = _pick_metric(history, (
            'val_direction_dual_w_acc', 'val_direction_softmax_w_acc', 'val_direction_class_w_acc'))
        if q_acc is None or t_acc is None:
            raise TimingMetricsMissing(
                "timing_first scoring requires val_pivot_quality_tier_w_acc and "
                "val_pivot_time_bucket_w_acc in the training history — got "
                f"q={q_acc} t={t_acc}. Refusing to fall back to direction_first."
            )
        _bf = _history_last(history, 'val_direction_dual_buy_frac')
        _pen = 0.0
        if _bf is not None and np.isfinite(_bf):
            _pen += float(min(1.0, abs(_bf - 0.5) * 2.0))
        _score = 0.5 * float(q_acc) + 0.3 * float(t_acc) + 0.2 * float(d_acc or 0.0) - 0.05 * _pen
        return float(_score), {
            'primary_metric': 'timing_first(q0.5,t0.3,d0.2)',
            'pivot_quality_w_acc': float(q_acc),
            'pivot_time_bucket_w_acc': float(t_acc),
            'direction_w_acc': float(d_acc) if d_acc is not None else None,
            'balance_penalty': float(_pen),
        }

    metric_key, dir_w_acc = _pick_metric(
        history,
        (
            'val_direction_dual_w_acc',
            'val_direction_softmax_w_acc',
            'val_direction_class_w_acc',
        ),
    )

    # Fallback: use negative validation loss
    if dir_w_acc is None:
        _, val_loss = _pick_metric(history, ('val_loss',))
        if val_loss is None:
            return float('-inf'), {'reason': 'missing_metrics'}
        return float(-val_loss), {'metric': 'val_loss', 'val_loss': float(val_loss)}

    buy_frac = _history_last(history, 'val_direction_dual_buy_frac')
    sell_frac = _history_last(history, 'val_direction_dual_sell_frac')

    penalty = 0.0
    if buy_frac is not None and np.isfinite(buy_frac):
        # 0 at 0.5; 1 at {0,1}
        penalty += float(min(1.0, abs(buy_frac - 0.5) * 2.0))

    # Prefer stable-ish balance but do not over-constrain; keep penalty small.
    score = float(dir_w_acc) - 0.05 * penalty

    return score, {
        'primary_metric': metric_key,
        'primary_value': float(dir_w_acc),
        'buy_frac': buy_frac,
        'sell_frac': sell_frac,
        'balance_penalty': float(penalty),
    }


def _build_trial_grid(sweep_mode: str, *, max_trials: Optional[int] = None) -> List[TrialConfig]:
    mode = (sweep_mode or 'quick').strip().lower()

    if mode == 'quick':
        dists = [2.0, 3.0, 4.0]
        lrs = [3e-4, 1e-3]
    elif mode in ('focused', 'focus'):
        # Fast, high-signal sweep: concentrate around empirically strong region.
        # Keeps trial count small while preserving the ability to match best-so-far configs.
        dists = [4.5, 5.0, 5.5, 5.75]
        lrs = [1.0e-4, 1.2e-4, 1.4e-4, 1.6e-4]
    elif mode in ('auto', 'extended'):
        dists = [2.0, 3.0, 4.0, 5.0]
        lrs = [2e-4, 5e-4, 1e-3]
    elif mode in ('full', 'long'):
        dists = [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0]
        lrs = [1e-4, 2e-4, 4e-4, 7e-4, 1e-3]
    else:
        dists = [2.0, 3.0, 4.0]
        lrs = [3e-4, 1e-3]

    grid: List[TrialConfig] = []
    for dist in dists:
        for lr in lrs:
            grid.append(TrialConfig(direction_max_dist=float(dist), learning_rate=float(lr)))

    # Optional expansion: if the caller requests more trials than the base grid,
    # add deterministic random samples (unique pairs) to reach the cap.
    if isinstance(max_trials, int) and max_trials > 0:
        if len(grid) >= max_trials:
            return grid[: max_trials]

        # Deterministic seed: keeps runs reproducible across machines.
        rng = random.Random(42)

        # Sample space (kept conservative; only two knobs for presweep).
        if mode in ('focused', 'focus'):
            # Narrower expansion around the focused region.
            dist_choices = [round(x, 2) for x in np.arange(4.0, 6.0001, 0.25).tolist()]
            lr_min, lr_max = 8e-5, 2e-4
        else:
            # Default expansion.
            # - dist: 1.5..6.0 in 0.25 steps
            # - lr: log-uniform 1e-4..2e-3
            dist_choices = [round(x, 2) for x in np.arange(1.5, 6.0001, 0.25).tolist()]
            lr_min, lr_max = 1e-4, 2e-3

        seen = {(t.direction_max_dist, t.learning_rate) for t in grid}
        safety = 0
        while len(grid) < max_trials and safety < (max_trials * 50):
            safety += 1
            dist = float(rng.choice(dist_choices))
            # log-uniform
            u = rng.random()
            lr = float(lr_min * ((lr_max / lr_min) ** u))
            # stabilize json/uniqueness
            lr = float(round(lr, 8))

            key = (dist, lr)
            if key in seen:
                continue
            seen.add(key)
            grid.append(TrialConfig(direction_max_dist=dist, learning_rate=lr))

        return grid

    return grid


def run_lstm_pre_sweep_v3(
    *,
    csv_path: str,
    config_manager: ConfigManager,
    sweep_mode: str = 'quick',
    auto_apply: bool = False,
    train_id: Optional[str] = None,
    run_dir: Optional[str] = None,
    max_trials: Optional[int] = None,
) -> Dict[str, Any]:
    """Run schema-v3 LSTM preflight sweep.

    Args:
      csv_path: path to run-local `3_labels.csv`.
      config_manager: active ConfigManager instance (will be mutated in-memory; may be persisted if auto_apply).
      sweep_mode: quick/auto/extended/full
      auto_apply: persist best hyperparams to config/global_config.json via update_config_safe
      train_id: used for metadata only
      run_dir: where to write sweep artifacts; defaults to `storage/runs/<train_id>` if provided
      max_trials: cap number of trials (applies after grid build)
    """

    sweep_mode = (sweep_mode or 'quick').strip().lower()
    run_root = Path(run_dir) if run_dir else (Path('storage/runs') / str(train_id)) if train_id else Path('storage/runs/unknown')
    # Keep sweep artifacts run-scoped to avoid clobbering global/prod models.
    out_dir = run_root / 'pre_sweep_lstm_v3'
    out_dir.mkdir(parents=True, exist_ok=True)

    # Resolve dataset cap for fast preflight
    pipeline_cfg = (config_manager.get('training', {}) or {}).get('pipeline', {}) if hasattr(config_manager, 'get') else {}
    # Trial-selection scoring mode.
    #
    # CORRETTO 2026-07-29. Il commento precedente dichiarava 'pivot_time' DEFINITIVO e
    # 'direction_first' DEPRECATO, sulla base di una correlazione retro (+0,523 contro
    # -0,80 sul net OOS, n=11 mesi, `scripts/archive/analyze_sweep_metrics.py`). Quella
    # nota e' del 2026-07-09 ed e' stata **smentita il giorno dopo dalla misura diretta**:
    # `docs/FREEZE_LSTM_DEFINITIVE.md:20` e `docs/archive/DEFINITIVE_LSTM_SWEEP.md:130-133`
    # — testati sulle label corrette, i due scorer scelgono **lo stesso trial** (feb-26,
    # entrambi +12,96): «Nessun cheap win», «Both scorers pick the SAME trial».
    # Lo scorer del sistema congelato e' `direction_first`, elencato fra le costanti SSOT
    # (`FREEZE_LSTM_DEFINITIVE.md:26`) e imposto come cancello duro da
    # `scripts/preflight_definitivo.py:86`. Nessuno dei ~60 artefatti
    # `lstm_pre_best_config.json` mai prodotti usa `pivot_time`.
    #
    # DEFAULT CAMBIATO: era 'pivot_time'. Un config che avesse omesso la chiave avrebbe
    # cambiato scorer **in silenzio**, contro `.claude/rules/conventions.md`. Oggi il
    # default e' la ricetta congelata, e resta comunque esplicito in tutti i 26 config.
    scoring_mode = str(pipeline_cfg.get('sweep_lstm_pre_score', 'direction_first')
                       or 'direction_first')
    max_rows = pipeline_cfg.get('lstm_pre_sweep_max_rows', None)
    if max_rows is None:
        max_rows = pipeline_cfg.get('lstm_max_rows', None)
    try:
        max_rows_int = int(max_rows) if max_rows is not None else 50000
        if max_rows_int <= 0:
            max_rows_int = 50000
    except Exception:
        max_rows_int = 50000

    # Resolve epochs/patience for preflight
    lstm_cfg = (config_manager.get('models', {}) or {}).get('lstm', {}) if hasattr(config_manager, 'get') else {}
    default_epochs = int(lstm_cfg.get('epochs', 12) or 12)
    if sweep_mode in ('quick', 'focused', 'focus'):
        trial_epochs = min(default_epochs, 3)
        patience = 2
    elif sweep_mode in ('auto', 'extended'):
        trial_epochs = min(default_epochs, 4)
        patience = 2
    else:
        trial_epochs = min(default_epochs, 5)
        patience = 3

    # Load data once
    csvp = Path(csv_path)
    if not csvp.exists():
        raise FileNotFoundError(f"Missing labeled CSV for v3 pre-sweep: {csv_path!r}")

    df = pd.read_csv(str(csvp), low_memory=False)

    base_cfg = copy.deepcopy(getattr(config_manager, 'config', {}) if hasattr(config_manager, 'config') else {})

    old_env_max_rows = os.environ.get('LSTM_MAX_ROWS')
    os.environ['LSTM_MAX_ROWS'] = str(max_rows_int)

    trials = _build_trial_grid(sweep_mode, max_trials=max_trials)

    results: List[Dict[str, Any]] = []
    best_score = float('-inf')
    best_trial: Optional[TrialConfig] = None
    best_history: Dict[str, Any] = {}
    best_diag: Dict[str, Any] = {}
    # Tutti i trial riusciti, per la selezione alternativa a centroide.
    _tutti_trial: List[Dict[str, Any]] = []

    try:
        from algorithm.lstm.train_lstm import train_lstm_from_df

        for i, trial in enumerate(trials):
            trial_name = f"trial_{i:03d}"
            trial_dir = out_dir / trial_name
            trial_dir.mkdir(parents=True, exist_ok=True)

            # Reset config to base for each trial, then override
            if hasattr(config_manager, 'config'):
                config_manager.config = copy.deepcopy(base_cfg)

            overrides: Dict[str, Any] = {
                'models': {
                    'lstm': {
                        # Preflight-specific speed knobs
                        'epochs': int(trial_epochs),
                        'early_stopping': {
                            'enabled': True,
                            'patience': int(patience),
                        },
                        # IMPORTANT: do not let training checkpoints sync into `models/lstm/`.
                        # Presweep trials must be fully run-scoped.
                        'checkpoint': {
                            'enabled': False,
                            'sync_standard_artifacts': False,
                        },
                        # Trial vars
                        'learning_rate': float(trial.learning_rate),
                        # Do not overwrite production artifacts
                        'artifact_base_path': str(trial_dir / 'lstm_model'),
                    },
                    'lstm_multitask': {
                        'schema_version': 'v3',
                        'v3_direction_max_dist': float(trial.direction_max_dist) if trial.direction_max_dist is not None else None,
                    },
                }
            }

            if hasattr(config_manager, 'config') and isinstance(config_manager.config, dict):
                _deep_merge(config_manager.config, overrides)

            started = datetime.utcnow()
            result = train_lstm_from_df(df=df, config_manager=config_manager, verbose=False)
            elapsed_s = (datetime.utcnow() - started).total_seconds()

            history = result.get('history', {}) if isinstance(result, dict) else {}
            score, diag = _trial_score(history if isinstance(history, dict) else {}, scoring_mode=scoring_mode)

            rec = {
                'trial': trial_name,
                'direction_max_dist': trial.direction_max_dist,
                'learning_rate': trial.learning_rate,
                'score': score,
                'elapsed_s': float(elapsed_s),
                'success': bool(result.get('success')),
                'diag': diag,
                'history_last': {
                    # Keep a compact set of last-epoch metrics for leaderboard
                    'val_direction_dual_w_acc': _history_last(history, 'val_direction_dual_w_acc'),
                    'val_direction_softmax_w_acc': _history_last(history, 'val_direction_softmax_w_acc'),
                    'val_direction_class_w_acc': _history_last(history, 'val_direction_class_w_acc'),
                    'val_pivot_quality_tier_w_acc': _history_last(history, 'val_pivot_quality_tier_w_acc'),
                    'val_pivot_time_bucket_w_acc': _history_last(history, 'val_pivot_time_bucket_w_acc'),
                    # 2026-06-15: quality of lstm_pivot_prob (the head the POLICY actually
                    # consumes). Was computed by training but never persisted here, so the
                    # sweep could not select on it. Now logged for the policy-aligned scorer.
                    'val_pivot_within_N_aucpr': _history_last(history, 'val_pivot_within_N_aucpr'),
                    'val_pivot_within_N_auc_roc': _history_last(history, 'val_pivot_within_N_auc_roc'),
                    'val_loss': _history_last(history, 'val_loss'),
                    'val_direction_dual_buy_frac': _history_last(history, 'val_direction_dual_buy_frac'),
                    'val_direction_dual_sell_frac': _history_last(history, 'val_direction_dual_sell_frac'),
                },
            }
            results.append(rec)

            # Incremental checkpoints: make partial sweeps usable/inspectable.
            try:
                _write_leaderboard(out_dir, sweep_mode=sweep_mode, results=results)
            except Exception:
                pass

            # Persist per-trial summary for easy debugging
            with open(trial_dir / 'trial_result.json', 'w', encoding='utf-8') as f:
                json.dump(_json_safe(rec), f, indent=2)

            # 2026-08-05 — raccolta per la selezione a CENTROIDE (vedi sotto).
            if bool(result.get('success')) and np.isfinite(score):
                _tutti_trial.append({
                    'trial': trial,
                    'score': float(score),
                    'history': history if isinstance(history, dict) else {},
                    'diag': diag,
                })

            if bool(result.get('success')) and np.isfinite(score) and score > best_score:
                best_score = float(score)
                best_trial = trial
                best_history = history if isinstance(history, dict) else {}
                best_diag = diag

                # Persist best-so-far configs so users can stop early without losing progress.
                try:
                    best_payload_so_far = {
                        'created_at': datetime.utcnow().isoformat() + 'Z',
                        'train_id': train_id,
                        'sweep_mode': sweep_mode,
                        'max_rows': int(max_rows_int),
                        'trial_epochs': int(trial_epochs),
                        'best_score': float(best_score) if np.isfinite(best_score) else None,
                        'best': {
                            'direction_max_dist': (best_trial.direction_max_dist if best_trial else None),
                            'learning_rate': (best_trial.learning_rate if best_trial else None),
                            'score': float(best_score) if np.isfinite(best_score) else None,
                            'diag': best_diag,
                        },
                    }
                    _write_json_atomic(out_dir / 'best_config.json', best_payload_so_far)
                    _write_json_atomic(run_root / 'lstm_pre_best_config.json', best_payload_so_far)
                except Exception:
                    pass

        # ── SELEZIONE A CENTROIDE (2026-08-05) — DEFAULT SPENTA, serve un cancello ──
        #
        # Perche' esiste. La superficie del pre-sweep ha struttura REALE, misurata sui
        # 24 trial di 27 mesi: rho(distanza fra iperparametri, |differenza punteggio|)
        # = +0,237 su gold_mgc e +0,310 su btc, con p<0,001 nella maggioranza dei mesi,
        # e i vicini del vincitore stanno a +0,70 / +0,51 sigma sopra la mediana. Il
        # vincitore siede quindi su una CRESTA, non su un picco isolato.
        #
        # Ma il suo livello non prova nulla: z = +1,75 / +1,95 sigma e' esattamente il
        # massimo atteso di 24 estrazioni CASUALI (statistica dell'ordine). Il pick
        # puntuale raccoglie quindi cresta vera PIU' fortuna, e la fortuna non si
        # ripete: e' una delle sorgenti della banda di 10,31 punti fra estrazioni
        # identiche della stessa ricetta.
        #
        # Il centroide della regione migliore tiene la cresta e scarta la fortuna, e
        # come effetto secondario rende il pick piu' stabile fra riesecuzioni.
        #
        # PERCHE' E' SPENTA. Misurato: sceglie un trial DIVERSO nel 50% dei mesi su
        # gold_mgc e nel 69% su btc. Cambia il sistema, quindi non si adotta per
        # plausibilita' — e' esattamente l'errore che ha prodotto `excess_pct` nello
        # sweep delle label. Cancello richiesto: allenare i trial scelti dalle due
        # regole sugli stessi mesi, replay canonico, confronto sul NET, e superamento
        # del null. Finche' non passa, resta spenta.
        #
        #   accendere con  training.pipeline.lstm_pre_select = "centroid"
        _sel_mode = str(pipeline_cfg.get('lstm_pre_select', 'max') or 'max').strip().lower()
        if _sel_mode == 'centroid' and len(_tutti_trial) >= 8:
            try:
                _y = np.array([t['score'] for t in _tutti_trial], dtype=float)
                _lr = np.array([float(t['trial'].learning_rate) for t in _tutti_trial])
                _dm = np.array([float(t['trial'].direction_max_dist or 0.0) for t in _tutti_trial])
                _k = max(3, int(round(len(_tutti_trial) * 0.25)))
                _top = np.argsort(_y)[-_k:]
                _X = np.column_stack([np.log10(np.maximum(_lr, 1e-12)), _dm])
                _sd = np.where(_X.std(0) > 0, _X.std(0), 1.0)
                _Z = (_X - _X.mean(0)) / _sd
                _w = _y[_top] - _y[_top].min()
                _w = _w / _w.sum() if _w.sum() > 0 else np.ones(len(_top)) / len(_top)
                _c = (_Z[_top] * _w[:, None]).sum(0)
                _pick = int(np.argmin(np.linalg.norm(_Z - _c, axis=1)))
                if _tutti_trial[_pick]['trial'] is not best_trial:
                    logger.warning(
                        "[pre-sweep] selezione CENTROIDE attiva: scelgo lr=%s dmax=%s "
                        "(score %.4f) invece del massimo lr=%s dmax=%s (score %.4f)",
                        _tutti_trial[_pick]['trial'].learning_rate,
                        _tutti_trial[_pick]['trial'].direction_max_dist,
                        _tutti_trial[_pick]['score'],
                        best_trial.learning_rate if best_trial else None,
                        best_trial.direction_max_dist if best_trial else None,
                        best_score)
                best_trial = _tutti_trial[_pick]['trial']
                best_score = float(_tutti_trial[_pick]['score'])
                best_history = _tutti_trial[_pick]['history']
                best_diag = dict(_tutti_trial[_pick]['diag'] or {})
                best_diag['selection'] = 'centroid'
            except Exception as _sel_err:
                raise RuntimeError(
                    f"selezione a centroide fallita: {type(_sel_err).__name__}: {_sel_err}. "
                    "Non ricado sul massimo in silenzio: sarebbe un cambio di regola "
                    "invisibile nel risultato."
                ) from _sel_err

        # Write sweep report (final)
        try:
            _write_leaderboard(out_dir, sweep_mode=sweep_mode, results=results)
        except Exception:
            pass

        best_payload = {
            'created_at': datetime.utcnow().isoformat() + 'Z',
            'train_id': train_id,
            'sweep_mode': sweep_mode,
            'max_rows': int(max_rows_int),
            'trial_epochs': int(trial_epochs),
            'best_score': float(best_score) if np.isfinite(best_score) else None,
            'best': {
                'direction_max_dist': (best_trial.direction_max_dist if best_trial else None),
                'learning_rate': (best_trial.learning_rate if best_trial else None),
                'score': float(best_score) if np.isfinite(best_score) else None,
                'diag': best_diag,
            },
            'apply': {
                'auto_apply': bool(auto_apply),
                'updates': {
                    'models': {
                        'lstm': {
                            'learning_rate': (best_trial.learning_rate if best_trial else None),
                        },
                        'lstm_multitask': {
                            'v3_direction_max_dist': (best_trial.direction_max_dist if best_trial else None),
                        },
                    }
                },
            },
        }

        # Save "calibration preset" into run_dir root for easy discovery
        preset_path = run_root / 'lstm_pre_best_config.json'
        _write_json_atomic(preset_path, best_payload)

        # Also write under sweep folder
        _write_json_atomic(out_dir / 'best_config.json', best_payload)

        applied = False
        if auto_apply and best_trial is not None and np.isfinite(best_score):
            updates = {
                'models': {
                    'lstm': {
                        'learning_rate': float(best_trial.learning_rate),
                    },
                    'lstm_multitask': {
                        'v3_direction_max_dist': float(best_trial.direction_max_dist) if best_trial.direction_max_dist is not None else None,
                    },
                }
            }
            applied = bool(config_manager.update_config_safe(updates, source='lstm_pre_sweep_v3'))

        # Restore base config in-memory, then re-apply best updates in-memory for downstream steps
        if hasattr(config_manager, 'config'):
            config_manager.config = copy.deepcopy(base_cfg)
            if best_trial is not None and np.isfinite(best_score):
                _deep_merge(
                    config_manager.config,
                    {
                        'models': {
                            'lstm': {
                                'learning_rate': float(best_trial.learning_rate),
                            },
                            'lstm_multitask': {
                                'v3_direction_max_dist': float(best_trial.direction_max_dist) if best_trial.direction_max_dist is not None else None,
                            },
                        }
                    },
                )

        return {
            'success': True,
            'schema': 'v3',
            'sweep_mode': sweep_mode,
            'n_trials': int(len(trials)),
            # Compatibility alias: some callers expect `num_trials`.
            'num_trials': int(len(trials)),
            'best_score': float(best_score) if np.isfinite(best_score) else None,
            'best_config': {
                'v3_direction_max_dist': (best_trial.direction_max_dist if best_trial else None),
                'learning_rate': (best_trial.learning_rate if best_trial else None),
            },
            'applied': bool(applied),
            'out_dir': str(out_dir),
            'preset_path': str(preset_path),
        }

    finally:
        # Restore env
        if old_env_max_rows is None:
            os.environ.pop('LSTM_MAX_ROWS', None)
        else:
            os.environ['LSTM_MAX_ROWS'] = old_env_max_rows
