#!/usr/bin/env python3
"""
Gold Training System - Main Script Modulare
Pipeline completa automatizzata: Fetch → Features → Labels → LSTM Training

ARCHITETTURA:
- Gestione centralizzata di tutti i file CSV e checkpoint
- Sistema TRAIN_ID univoco per ogni run
- Manifest completo con fingerprint configurazione
"""

# ---------------------------------------------------------------------------
# TRAINING DETERMINISM (A1, 2026-06-11) — must run BEFORE TensorFlow is imported.
# oneDNN reorders float computations run-to-run ("slightly different numerical
# results"), which made pre-sweep trial scores noisy → different hyperparam
# winners → different labels/models on retrain. Disabling oneDNN + requesting
# deterministic ops makes CPU training bit-reproducible (with seeds set).
# ---------------------------------------------------------------------------
import sys as _sys_root
from pathlib import Path as _Path_root
_sys_root.path.insert(0, str(_Path_root(__file__).resolve().parent.parent))  # repo root: this file lives in legacy_lstm/
import os as _os_det
_os_det.environ.__setitem__("TF_ENABLE_ONEDNN_OPTS", "0")
_os_det.environ.__setitem__("TF_DETERMINISTIC_OPS", "1")
_os_det.environ.setdefault("PYTHONHASHSEED", "0")
# 2026-07-09: single-thread -> training TF bit-esatto run-to-run. oneDNN off + deterministic_ops
# NON bastavano (Nov/Dec/Apr divergevano su input identici = non-determinismo da multi-threading).
# Costo: training piu lento, ma pipeline replicabile al 100% (requisito utente).
# 2026-08-18: UNA SOLA VERITÀ SUI THREAD. Prima queste env dicevano 1 mentre
# `train_lstm.py` forzava 2 via API (che vince): il codice si contraddiceva, e
# il numero EFFETTIVO dipendeva da chi inizializzava TF per primo.
# 2026-08-20: la verità unica è DET_THREADS (default 2, l'aritmetica delle
# catene +36,2278 e +32,9820) — env e API leggono la STESSA variabile e
# `train_lstm.py` la VERIFICA (errore duro se diversa). A 2 thread il training
# NON è bit-riproducibile (scheduling); a 1 lo è (misura 2026-07-09): il
# passaggio definitivo a 1 avverrà con verbale, flippando questo default.
# 2026-08-31 — FLIP FATTO, una sola strada. Il default passa a 1: il commento
# sopra («il passaggio definitivo a 1 avverrà con verbale») era rimasto indietro
# rispetto ai fatti. Il verbale ESISTE: docs/VALUTAZIONE_SISTEMA_20260823.md
# dichiara le catene definitive gold (+15,82) e btc (+22,31) costruite a 1
# thread con «da-zero = identico, provato», e l'archivio 2-thread (+30,25) come
# «training irripetibile». La farm ensemble (56 modelli, seed 43-46) è a 1
# thread per costruzione (DESIGN_ENSEMBLE_E5_20260822.md).
# A 2 thread il training NON è bit-riproducibile: non è più un default ammesso.
# Resta sovrascrivibile via env SOLO per esperimenti dichiarati.
_det_threads = _os_det.environ.setdefault("DET_THREADS", "1")
_os_det.environ.__setitem__("TF_NUM_INTEROP_THREADS", _det_threads)
_os_det.environ.__setitem__("TF_NUM_INTRAOP_THREADS", _det_threads)
_os_det.environ["OMP_NUM_THREADS"] = "1"

# DETERMINISMO (2026-08-17): PYTHONHASHSEED lo legge SOLO l'interprete
# all'avvio -> scriverlo qui non ha mai avuto effetto (misurato:
# sys.flags.hash_randomization == 1). Ci si ri-esegue una volta sola con
# l'ambiente giusto: cosi' la garanzia non dipende da chi lancia il comando.
import sys as _sys_det
if _sys_det.flags.hash_randomization:
    _os_det.environ["PYTHONHASHSEED"] = "0"
    _os_det.execv(_sys_det.executable, [_sys_det.executable] + _sys_det.argv)

# ---------------------------------------------------------------------------
# CPU-only TensorFlow guard (must run BEFORE importing modules that may import TF)
# ---------------------------------------------------------------------------
def _early_force_cpu_if_configured() -> None:
    import os
    import json
    from pathlib import Path

    # Highest priority: explicit env from shell
    env = os.environ.get("GOLD_FORCE_CPU")
    if env == "1":
        os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
        os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")
        return

    # Next priority: config/global_config.json -> system.force_cpu
    try:
        cfg_path = Path("config/global_config.json")
        if cfg_path.exists():
            with open(cfg_path, "r") as f:
                cfg = json.load(f)
            if bool(cfg.get("system", {}).get("force_cpu", False)):
                os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
                os.environ.setdefault("CUDA_VISIBLE_DEVICES", "-1")
    except Exception:
        # Never block startup due to a config parsing issue.
        return


_early_force_cpu_if_configured()

import os
import sys
import json
import re
import hashlib
import numpy as np
import pandas as pd
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple

from config.config_manager import ConfigManager
from data.data_manager import GoldDataManager
from algorithm.utils.run_paths import resolve_run_paths_from_config, resolve_run_paths
from algorithm.storage.artifact_resolver import active_runs_root  # per-asset run namespace (gold → storage/runs)

# Import baseline snapshot creator for automatic snapshot after training
try:
    import importlib.util
    _snapshot_spec = importlib.util.spec_from_file_location(
        "create_baseline_snapshot",
        Path("scripts/create_baseline_snapshot.py")
    )
    _snapshot_module = importlib.util.module_from_spec(_snapshot_spec)
    _snapshot_spec.loader.exec_module(_snapshot_module)
    BaselineSnapshotCreator = _snapshot_module.BaselineSnapshotCreator
    BASELINE_SNAPSHOT_AVAILABLE = True
except Exception as e:
    BaselineSnapshotCreator = None
    BASELINE_SNAPSHOT_AVAILABLE = False


# When stdout/stderr are redirected to a file (e.g., unattended runs), Python
# defaults to block buffering. Line buffering makes progress visible in logs.
try:
    sys.stdout.reconfigure(line_buffering=True)
    sys.stderr.reconfigure(line_buffering=True)
except Exception:
    pass


class GoldTrainingPipeline:
    """
    Pipeline di training modulare per sistema predittivo oro.
    
    Gestisce:
    - Lettura dati storici da file locale (IBKR)
    - Calcolo features e labels
    - Salvataggio checkpoint e manifest
    - Training modelli LSTM
    """
    
    def __init__(self, config_path: Optional[str] = None, verbose: bool = True, output_dir: Optional[str] = None,
                 asset: str = "gold"):
        """
        Inizializza pipeline di training.

        Args:
            config_path: Path al file global_config.json (default: config/global_config.json)
            verbose: Abilita output dettagliato
            output_dir: Custom output directory (default: storage/runs/<train_id>)
            asset: Asset overlay id (config/assets/<asset>.json). Default 'gold' is an
                identity no-op (injected values equal the live config → bit-identical).
        """
        # 2026-08-08 — CANCELLO, non piu' solo una regola scritta.
        # CLAUDE.md vieta da sempre di lanciare un asset in catena senza `--config`
        # run-scoped (il run finirebbe nel namespace di gold spot e leggerebbe la sua
        # SSOT), ma nulla lo impediva. Senza percorso, `ConfigManager()` carica
        # `config/global_config.json`: e' la stessa sorgente che ha fatto valutare
        # allo sweep un `strict_alternation` diverso da quello di produzione.
        if config_path is None and str(asset) != 'gold':
            raise RuntimeError(
                f"asset '{asset}' senza --config run-scoped: il run leggerebbe la "
                f"config/global_config.json CONDIVISA di gold spot e scriverebbe nel "
                f"suo namespace. Rilanciare con --config <config del run>.")
        self.config = ConfigManager(config_path) if config_path else ConfigManager()
        # Unified multi-asset engine: inject the asset overlay into the (run-scoped,
        # in-memory) config BEFORE any consumer reads it (DataManager below, engine,
        # market-hours). For gold this is an identity no-op; a non-gold asset gets its
        # own symbol / interval / market-hours / bad-hours. Never writes to disk.
        from algorithm.assets.asset_config import (
            load_asset_config, apply_asset_overlay, install_asset_cost_from_config,
        )
        self.asset = asset
        self.asset_cfg = load_asset_config(asset)
        apply_asset_overlay(self.config.config, self.asset_cfg)
        install_asset_cost_from_config(self.config.config)  # no-op for gold (MGC)
        # Isolate the run namespace so the artifact resolver (storage/runs/<train_id>)
        # lands in storage/runs_<asset>/ — a non-gold train_id can NEVER resolve into a
        # gold run of the same name. Gold leaves it unset (storage/runs) → identity.
        if asset != "gold":
            from algorithm.storage.artifact_resolver import set_active_runs_root
            set_active_runs_root((self.asset_cfg.get("paths") or {}).get("runs_root"))
        self.verbose = verbose
        self.custom_output_dir = Path(output_dir) if output_dir else None

        # Whether sweeps should auto-apply best configs to global_config.json.
        # Default is True (sweeps are generally useless if results aren't applied).
        # Can be disabled via CLI (--no-auto-apply).
        # ATTENZIONE (2026-08-08): i consumatori lo leggono con
        # `getattr(self, 'auto_apply', True)` — righe 4866, 4922, 5462. Togliere
        # l'attributo NON e' neutro: farebbe ricadere quei tre punti sul default
        # True, cioe' riaprirebbe le scritture sulla SSOT condivisa proprio per gli
        # asset che la riga sotto vuole proteggere.
        self.auto_apply = True
        # A non-gold run must NEVER write the SHARED config/global_config.json: its
        # in-memory config carries the asset overlay (market_hours, symbol, sweep_signals,
        # active_train_id…) and save_config() would leak those into gold's SSOT (observed:
        # SP500 RTH overwriting gold 06:00-22:00). auto_apply gates the only save_config()
        # call; force it OFF for non-gold. Run-scoped config snapshots are unaffected.
        if getattr(self, 'asset', 'gold') != 'gold':
            self.auto_apply = False

        # Auto-disable safety: queue step disables and apply them only if the FULL
        # pipeline completes successfully. This prevents leaving the config in a
        # half-disabled state when a later fail-fast gate triggers.
        self._queued_step_disables: List[str] = []
        
        # DataManager modulare (RAM-only)
        self.dm = GoldDataManager(self.config, verbose=verbose)

        # Storage base is always the canonical `storage/` folder.
        # `--output-dir` overrides ONLY the run directory.
        self.storage_base = Path("storage")

        # Per-asset run namespace: gold → storage/runs (unchanged); a non-gold asset →
        # its own runs_root (e.g. storage/runs_btc), OUTSIDE the backend train_* glob so
        # it can never pollute the gold SSOT (VINCOLO #2). gold.json runs_root='storage/runs'.
        self._runs_root = Path(str((self.asset_cfg.get("paths") or {}).get("runs_root") or "storage/runs"))
        if self.asset != "gold" and self._runs_root == Path("storage/runs") and not self.custom_output_dir:
            raise ValueError(
                f"asset '{self.asset}' must not train into storage/runs (live gold SSOT). "
                f"Set paths.runs_root in config/assets/{self.asset}.json to e.g. storage/runs_{self.asset}."
            )
        if self.custom_output_dir:
            self.run_dir = self.custom_output_dir
            # Use the run folder name as identifier (can be train_* or any custom label).
            self.train_id = self.run_dir.name
        else:
            # TRAIN_ID univoco per questa run
            self.train_id = self._generate_train_id()
            self.run_dir = self._runs_root / self.train_id
        
        self.paths = {
            'root': self.storage_base,
            'runs': self._runs_root,
            'run_dir': self.run_dir,
            'data': self.run_dir / "data",           # CSV step-by-step
            'models': self.run_dir / "models",       # Modelli trainati
            'logs': self.run_dir / "logs",           # Log specifici run
            'manifest': self.run_dir / "manifest.json",  # Manifest completo run
            'train_manifest': self.run_dir / "train_manifest.json",
            'latest': self.storage_base / "latest",  # Symlink a run più recente
            # Registro per-asset (2026-07-28). Era `storage/registry.json` per tutti:
            # `_update_registry` cerca la voce per solo `train_id`, e i train_id di un
            # asset portato coincidono con quelli di gold — ogni step di ogni mese
            # avrebbe mutato la voce del run GOLD omonimo e spostato `latest`. Stessa
            # classe di collisione del disastro sp500, su un file sotto storage/ che
            # git non puo' ripristinare. gold resta su storage/registry.json.
            'registry': (self.storage_base / "registry.json" if self.asset == "gold"
                         else self._runs_root / "registry.json"),
        }

        # Canonical per-run model directory (SSOT for training/prediction within this train_id)
        self.paths['run_model_dir'] = self.run_dir / 'model'

        # Crea struttura cartelle
        self._init_storage()

        # Redirige stdout+stderr su logs/train.log per questo train_id (tee: console + file).
        self._tee_stream = None
        self._setup_run_log()

        # Configurazione pipeline da global_config.json (annidato in training.pipeline)
        pipeline_cfg = self.config.get("training", {}).get("pipeline", {})

        # Runtime: force label regeneration even if 3_labels.csv exists in run_dir.
        # Default is False to allow fast resume on an existing train_id folder.
        self.force_relabel = bool(pipeline_cfg.get("force_relabel", False))

        # ------------------------------------------------------------------
        # Legacy pointer semantics
        # ------------------------------------------------------------------
        # Historically the pipeline updated global pointers during training:
        #   - storage/latest symlink
        #   - root gold_data.csv
        # This is confusing (and dangerous) when training is running a derived train_id
        # while training.active_train_id points elsewhere.
        #
        # We now default to updating legacy pointers ONLY after successful promotion.
        # Modes:
        #   - promote_only (default): update only after promote_run_to_active
        #   - always:        keep legacy behavior (update during steps)
        #   - never:         never touch legacy pointers
        try:
            self.legacy_pointers_mode = str(pipeline_cfg.get('legacy_pointers_mode', 'promote_only') or 'promote_only').strip().lower()
        except Exception:
            self.legacy_pointers_mode = 'promote_only'
        if self.legacy_pointers_mode not in ('promote_only', 'always', 'never'):
            self.legacy_pointers_mode = 'promote_only'

        try:
            tr_cfg = (self.config.get('training', {}) or {})
            self.active_train_id_configured = str(tr_cfg.get('active_train_id', '') or '').strip() or None
        except Exception:
            self.active_train_id_configured = None

        # Direction-GBM (BUY/SELL/FLAT classifier): DEPRECATA 2026-06-21 (coin-flip,
        # AUC ~0.5), codice rimosso 2026-07-21. Restano solo gbm_confidence (UI) e
        # sizing S1d (algorithm/sizing/), entrambi estranei a questa pipeline di step.
        self.enable_fetch = pipeline_cfg.get("fetch_data", False)
        self.enable_features = pipeline_cfg.get("calculate_features", False)
        self.enable_labels = pipeline_cfg.get("generate_labels", False)
        # Sweep configuration (pre/post training optimization)
        self.enable_sweep_lstm_pre = pipeline_cfg.get("sweep_lstm_pre", False)
        self.sweep_lstm_pre_mode = pipeline_cfg.get("sweep_lstm_pre_mode", "full")
        # LSTM POST-sweep is permanently disabled by design (LSTM is a sensor; policy is downstream).
        self.enable_sweep_lstm_post = False
        self.sweep_lstm_post_mode = pipeline_cfg.get("sweep_lstm_post_mode", "full")
        self.enable_sweep_labeling = pipeline_cfg.get("sweep_labeling", False)
        self.sweep_labeling_mode = pipeline_cfg.get("sweep_labeling_mode", "full")

        # Bridge TOP-level sweep switches into the pipeline (non-breaking).
        # The repo historically had BOTH:
        #   - training.pipeline.sweep_lstm_pre (step-level)
        #   - sweep.lstm_pre_sweep_enabled (TOP-only sweep section)
        # If either is true, enable the PRE sweep.
        try:
            sweep_cfg = self.config.get('sweep', {}) or {}
            if not bool(self.enable_sweep_lstm_pre) and bool(sweep_cfg.get('lstm_pre_sweep_enabled', False)):
                self.enable_sweep_lstm_pre = True
        except Exception:
            pass

        # Training and predictions
        self.enable_lstm = pipeline_cfg.get("train_lstm", False)
        self.enable_lstm_predictions = pipeline_cfg.get("generate_lstm_predictions", False)
        # DEPRECATED: sweep_lstm_threshold removed - use pre_sweep + sweep_signals instead
        # self.enable_sweep_lstm_threshold = pipeline_cfg.get("sweep_lstm_threshold", False)
        # self.sweep_lstm_threshold_mode = pipeline_cfg.get("sweep_lstm_threshold_mode", "quick")
        self.enable_backtest = pipeline_cfg.get("run_backtest", False)
        self.enable_audit = pipeline_cfg.get("run_audit", True)

        # ========================================================================
        # POST-LSTM PIPELINE V3.0 (LSTM-only, GBM disabled)
        # ========================================================================
        # Clean Sequence:
        # 4_lstm_predictions.csv → sweep_signals → 5_signals.csv → 6_backtest_results.json

        self.enable_sweep_signals = pipeline_cfg.get("sweep_signals", False)
        self.sweep_signals_mode = pipeline_cfg.get("sweep_signals_mode", "quick")
        # Optional architecture control:
        # - defer sweep_signals out of training (to run pre-live-simulator on OOS artifacts)
        # - select sweep input scope: 'is' (default) or 'oos'
        self.defer_sweep_signals_to_pre_live_simulator = bool(
            pipeline_cfg.get("defer_sweep_signals_to_pre_live_simulator", False)
        )
        self.sweep_signals_input_scope = str(
            pipeline_cfg.get("sweep_signals_input_scope", "is") or "is"
        ).strip().lower()
        if self.sweep_signals_input_scope not in {"is", "oos"}:
            self.sweep_signals_input_scope = "is"
        # Production engine: dual_engine only.
        self.unified_policy_engine = 'dual_engine'

        # Practical sweep controls (prevents massive full grids from running forever)
        self.sweep_signals_max_evals = pipeline_cfg.get("sweep_signals_max_evals", None)
        self.sweep_signals_seed = pipeline_cfg.get("sweep_signals_seed", 1337)
        self.sweep_signals_min_trades = pipeline_cfg.get("sweep_signals_min_trades", 300)
        self.sweep_signals_max_trades = pipeline_cfg.get("sweep_signals_max_trades", 1500)
        self.enable_generate_signals = pipeline_cfg.get("generate_signals", False)
        self.backtest_profile = pipeline_cfg.get("backtest_profile", "realistic")

        # Fail-fast: stop the run when a hard gate or post-LSTM step fails.
        # Default True to avoid silently producing unusable artifacts.
        self.fail_fast = bool(pipeline_cfg.get("fail_fast", True))

        # Production cost — UNIFIED with gold_live (single source of truth).
        # Priority: live.simulator (MGC futures real cost, 0.0055+0.0020=0.0075%) →
        # production_policy.cost_pct → 0.0264% legacy spot default.
        # This keeps IS backtest, OOS simulator and live on the SAME instrument cost
        # (MGC Micro Gold futures), which is what makes the frozen edge consistent.
        try:
            _sim = ((self.config.get("live") or {}).get("simulator") or {}) if self.config else {}
            _pp = (self.config.get("production_policy") or {}) if self.config else {}
            _sim_cpt = _sim.get("cost_per_trade_pct")
            _sim_slp = _sim.get("slippage_pct")
            if _sim_cpt is not None and _sim_slp is not None:
                self.cost_per_trade_pct = float(_sim_cpt)
                self.slippage_pct = float(_sim_slp)
                self.production_cost_pct = float(_sim_cpt) + float(_sim_slp)
            else:
                self.production_cost_pct = float(_pp.get("cost_pct", 0.0264))
                self.cost_per_trade_pct = self.production_cost_pct
                self.slippage_pct = 0.0
        except Exception:
            self.production_cost_pct = 0.0264
            self.cost_per_trade_pct = self.production_cost_pct
            self.slippage_pct = 0.0

        # Risk-managed backtest: apply same risk controls as live trading
        # Reads from config.risk_manager section for parity with gold_live.py
        self.risk_managed_backtest = bool(pipeline_cfg.get("risk_managed_backtest", False))
        self._risk_manager_config = None
        if self.risk_managed_backtest:
            try:
                rm_raw = self.config.config.get('risk_manager', {})
                if isinstance(rm_raw, dict) and rm_raw.get('enabled', True):
                    self._risk_manager_config = {k: v for k, v in rm_raw.items() if not k.startswith('_')}
            except Exception:
                pass

        # ========================================================================
        # TRADING ENGINE FLAG (SAFETY: default OFF)
        # ========================================================================
        # When False: Legacy pipeline runs unchanged (default, safe)
        # When True: Run A/B backtest comparing:
        #   - Legacy: run_backtest_with_costs
        #   - Engine: run_backtest_with_engine (new unified engine)
        # This allows validating the new engine against existing behavior.
        self.use_trading_engine = bool(pipeline_cfg.get("use_trading_engine", False))

        # Dual-engine sweep (opt-in via training.dual_engine.run_sweep)
        self.enable_dual_engine_sweep = bool(
            self.config.get('training', {}).get('dual_engine', {}).get('run_sweep', False)
        )

        # Auto-disable completati
        self.auto_disable_on_completion = pipeline_cfg.get("auto_disable_on_completion", True)

        # Config fetch
        self.fetch_days = self.config.get("training.fetch_days", 120)

        if self.verbose:
            _W = 64
            _use_end = self.config.get("training.use_end_date", False)
            _end_dt  = self.config.get("training.end_date", None) if _use_end else None

            def _yn(v): return "✅ yes" if v else "⬜ no"

            print(f"\n╔{'═'*(_W-2)}╗")
            print(f"║  🏆  Gold Training Pipeline v2.0{'':>{_W-36}}║")
            print(f"║  🎯  TRAIN_ID : {self.train_id:<{_W-20}}║")
            print(f"╠{'═'*(_W-2)}╣")
            print(f"║  📊  DATA                                                  ║")
            print(f"║     Fetch data      : {_yn(self.enable_fetch):<40}║")
            print(f"║     Fetch days      : {self.fetch_days:<40}║")
            if _use_end:
                print(f"║     End date        : {str(_end_dt):<40}║")
            print(f"║     Features        : {_yn(self.enable_features):<40}║")
            print(f"║     Labels          : {_yn(self.enable_labels):<40}║")
            print(f"╠{'═'*(_W-2)}╣")
            print(f"║  🔍  SWEEPS                                                ║")
            print(f"║     Labeling sweep  : {_yn(self.enable_sweep_labeling)+' ('+self.sweep_labeling_mode+')':<40}║")
            print(f"║     LSTM pre-sweep  : {_yn(self.enable_sweep_lstm_pre)+' ('+self.sweep_lstm_pre_mode+')':<40}║")
            print(f"║     Signal sweep    : {_yn(self.enable_sweep_signals)+' ('+self.sweep_signals_mode+')':<40}║")
            print(f"╠{'═'*(_W-2)}╣")
            print(f"║  🤖  MODEL                                                 ║")
            print(f"║     Train LSTM      : {_yn(self.enable_lstm):<40}║")
            print(f"║     LSTM predictions: {_yn(self.enable_lstm_predictions):<40}║")
            print(f"╠{'═'*(_W-2)}╣")
            print(f"║  📡  POLICY / BACKTEST                                     ║")
            print(f"║     Engine          : {getattr(self,'unified_policy_engine','dual_engine'):<40}║")
            print(f"║     Gen signals (5_): {_yn(self.enable_generate_signals):<40}║")
            print(f"║     Backtest (6_)   : {_yn(self.enable_backtest):<40}║")
            print(f"║     Costs           : {str(self.production_cost_pct)+'% (production, parity OOS)':<40}║")
            print(f"║     Fail-fast       : {_yn(self.fail_fast):<40}║")
            print(f"╚{'═'*(_W-2)}╝\n")

    # ------------------------------------------
    # LSTM artifact SSOT (per train_id / run_dir)
    # ------------------------------------------
    def _find_latest_lstm_model_keras_in_run(self) -> Optional[Path]:
        """Return the most recent lstm_model.keras found under the current run_dir.

        This is the SSOT for "latest model created in this train_id".
        """
        try:
            run_dir = Path(self.paths['run_dir'])
            if not run_dir.exists():
                return None
            # DETERMINISMO (2026-08-17): il glob includeva i modelli dei TRIAL
            # del pre-sweep, e su mtime pari il vincitore lo decideva l'ordine
            # di inode del filesystem — non riproducibile, e nel caso peggiore
            # promuoveva un modello da 3 epoche al posto di quello vero.
            candidates = [p for p in run_dir.glob('**/lstm_model.keras')
                          if p.is_file() and 'pre_sweep_lstm_v3' not in p.parts]
            if not candidates:
                return None
            candidates.sort(key=lambda p: (p.stat().st_mtime, str(p)), reverse=True)
            return candidates[0]
        except Exception:
            return None

    def _promote_lstm_artifacts_to_run_model_dir(self, src_model_keras: Path) -> Optional[Path]:
        """Copy the resolved latest LSTM artifacts into run_dir/model/.

        Writes:
          - run_dir/model/lstm_model.keras
          - run_dir/model/lstm_model_scaler.pkl
          - run_dir/model/lstm_model_metadata.pkl
          - run_dir/model/promoted_from.json

        Returns the promoted model path, or None on failure.
        """
        try:
            if src_model_keras is None or (not src_model_keras.exists()):
                return None

            import shutil
            dst_dir = Path(self.paths.get('run_model_dir') or (Path(self.paths['run_dir']) / 'model'))
            dst_dir.mkdir(parents=True, exist_ok=True)

            src_base = src_model_keras.with_suffix('')
            src_scaler = src_base.parent / f"{src_base.name}_scaler.pkl"
            src_meta = src_base.parent / f"{src_base.name}_metadata.pkl"

            dst_model = dst_dir / 'lstm_model.keras'
            dst_scaler = dst_dir / 'lstm_model_scaler.pkl'
            dst_meta = dst_dir / 'lstm_model_metadata.pkl'

            def _is_newer(src: Path, dst: Path) -> bool:
                try:
                    if not dst.exists():
                        return True
                    return src.stat().st_mtime > dst.stat().st_mtime
                except Exception:
                    return True

            if _is_newer(src_model_keras, dst_model):
                shutil.copy2(src_model_keras, dst_model)
            if src_scaler.exists() and _is_newer(src_scaler, dst_scaler):
                shutil.copy2(src_scaler, dst_scaler)
            if src_meta.exists() and _is_newer(src_meta, dst_meta):
                shutil.copy2(src_meta, dst_meta)

            # Write provenance (non-blocking)
            try:
                prov = {
                    'promoted_from': str(src_model_keras),
                    'promoted_at_utc': datetime.utcnow().isoformat(timespec='seconds'),
                    'src_mtime': float(src_model_keras.stat().st_mtime),
                    'dst_mtime': float(dst_model.stat().st_mtime) if dst_model.exists() else None,
                }
                with open(dst_dir / 'promoted_from.json', 'w') as f:
                    json.dump(prov, f, indent=2)
            except Exception:
                pass

            if self.verbose:
                print(f"   📌 LSTM SSOT: promoted latest artifacts -> {dst_dir}")
                print(f"      model: {dst_model} ({'OK' if dst_model.exists() else 'MISSING'})")
                print(f"      scaler: {dst_scaler} ({'OK' if dst_scaler.exists() else 'MISSING'})")
                print(f"      meta: {dst_meta} ({'OK' if dst_meta.exists() else 'MISSING'})")

            return dst_model if dst_model.exists() else None
        except Exception:
            return None

    def _resolve_lstm_model_for_this_run(self) -> tuple[Path, Path, list[Path]]:
        """Resolve the LSTM artifact to load for this pipeline run.

        Priority:
          1) Latest artifact under run_dir (newest mtime), promoted into run_dir/model/ (SSOT)
          2) Explicit config model_path (ONLY if it resolves inside this run_dir)
        """
        # 1) per-train_id SSOT
        latest = self._find_latest_lstm_model_keras_in_run()
        promoted = self._promote_lstm_artifacts_to_run_model_dir(latest) if latest else None
        model_keras = promoted or latest

        # 2) explicit config path (fallback)
        if model_keras is None:
            try:
                lstm_cfg = (self.config.get('models', {}) or {}).get('lstm', {}) or {}
                cfg_model_path = lstm_cfg.get('model_path')
            except Exception:
                cfg_model_path = None
            if isinstance(cfg_model_path, str) and cfg_model_path.strip():
                p = Path(cfg_model_path.strip())
                if not p.is_absolute():
                    p = (Path(self.paths['run_dir']) / p).resolve()
                else:
                    p = p.resolve()
                run_dir = Path(self.paths['run_dir']).resolve()
                if p.exists() and p.is_file() and (p == run_dir or run_dir in p.parents):
                    model_keras = p

        if model_keras is None:
            raise FileNotFoundError(
                "No run-scoped LSTM model could be resolved for this train_id.\n"
                f"Run dir: {self.paths['run_dir']}\n"
                "Expected a model under storage/runs/<train_id>/model/ or another path inside the same run directory."
            )

        base = model_keras.with_suffix('')
        sidecars = [
            model_keras,
            base.parent / f"{base.name}_scaler.pkl",
            base.parent / f"{base.name}_metadata.pkl",
        ]
        return model_keras, base, sidecars

    def _export_lstm_artifacts_to_legacy_models_dir(self, src_model_keras: Optional[Path]) -> None:
        """Legacy export removed: production must stay fully run-scoped."""
        if self.verbose and src_model_keras is not None:
            print("   🔒 Skipping legacy models/lstm export (SSOT hard mode)")

    def print_effective_runtime_summary(self):
        """Print the effective runtime configuration after presets/CLI overrides."""
        if not getattr(self, 'verbose', False):
            return
        _yn = lambda v: '✅' if v else '⬜'
        print("\n┌─────────────────────────────────────────────────────────────┐")
        print("│  [CONFIG]  Effective runtime pipeline (after presets/CLI)   │")
        print("├─────────────────────────────────────────────────────────────┤")
        print(f"│  {_yn(self.enable_fetch)} fetch_data      {_yn(self.enable_features)} features      {_yn(self.enable_labels)} labels              │")
        print(f"│  {_yn(self.enable_lstm)} train_lstm     {_yn(self.enable_lstm_predictions)} lstm_pred     {_yn(self.enable_sweep_signals)} sweep_signals       │")
        print(f"│  {_yn(self.enable_generate_signals)} gen_signals    {_yn(self.enable_backtest)} backtest                                  │")
        print(f"│  engine : {getattr(self,'unified_policy_engine','dual_engine'):<52}│")
        print(f"│  costs  : {str(self.production_cost_pct)+'% production (parity OOS/freeze_audit)':<52}│")
        print(f"│  fail-fast : {'ON' if self.fail_fast else 'OFF':<50}│")
        print("└─────────────────────────────────────────────────────────────┘\n")
    
    def _generate_train_id(self) -> str:
        """
        Create / select a train_id directory for this run.

        Resolution order (first match wins):

          1. **active_train_id is set** (SSOT)
              Always use ``training.active_train_id`` as the run folder name.
              This keeps *one* explicit train id as the source of truth across
              training + live/simulator.

              Note: ``training.use_end_date`` still affects *data range* (fetch/
              cutoff), but it must not silently rename the run directory.

          2. **use_end_date = true**
              When ``active_train_id`` is not set, the train_id is derived
              deterministically from ``training.end_date`` (with optional
              month-cutoff). If the folder already exists it is reused; if it does
              not exist it will be created by ``_init_storage``.

          3. **Fallback — newest existing ``train_*`` folder**
              Only when neither ``active_train_id`` nor ``use_end_date`` are set.

          4. **fetch_data = true** (no reuse)
              A brand-new run dir is created from the current UTC timestamp.
        """
        runs_dir = Path(active_runs_root())
        runs_dir.mkdir(parents=True, exist_ok=True)

        # -----------------------------------------------------------------
        # Priority 1: explicit active_train_id (SSOT)
        # -----------------------------------------------------------------
        configured_active = None
        try:
            configured_active = str(self.config.get('training.active_train_id', '') or '').strip() or None
        except Exception:
            configured_active = None

        if configured_active:
            candidate_dir = runs_dir / configured_active
            if self.verbose:
                if candidate_dir.exists():
                    existing_files = list(candidate_dir.glob("*.csv"))
                    print(f"[TRAIN_ID] ♻️  RIUSO cartella active_train_id: {configured_active}")
                    if existing_files:
                        print(f"[TRAIN_ID] File presenti: {len(existing_files)} (verranno sovrascritti se necessario)")
                else:
                    print(f"[TRAIN_ID] ✨ NUOVA cartella active_train_id: {configured_active}")
            return configured_active

        def _unique_train_id(base_id: str) -> str:
            # Guarantee a new folder even if base_id collides.
            candidate = str(base_id)
            if not (runs_dir / candidate).exists():
                return candidate
            i = 2
            while (runs_dir / f"{base_id}_v{i}").exists():
                i += 1
            return f"{base_id}_v{i}"

        def _end_of_prev_month_utc() -> datetime:
            # End of previous month at minute resolution (UTC):
            # month_start(current) - 1 minute.
            now_utc = datetime.now(timezone.utc)
            month_start = now_utc.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            return month_start - timedelta(minutes=1)

        def _compute_naming_end_utc() -> datetime:
            """Return the effective end timestamp for naming (UTC)."""
            # Base end timestamp: either configured end_date or now.
            use_end_date = False
            try:
                use_end_date = bool(self.config.get('training.use_end_date', False))
            except Exception:
                use_end_date = False

            if use_end_date:
                end_date_str = None
                try:
                    end_date_str = self.config.get('training.end_date', None)
                except Exception:
                    end_date_str = None
                if not end_date_str:
                    raise ValueError(
                        "training.use_end_date is true but training.end_date is null/empty. "
                        "Set training.end_date to an ISO date (e.g. '2026-01-31') or disable use_end_date."
                    )
                try:
                    end_utc = pd.to_datetime(end_date_str, utc=True).to_pydatetime()
                except Exception:
                    raise ValueError(
                        f"Invalid date format in training.end_date: '{end_date_str}'. "
                        "Expected ISO format (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ)."
                    )
            else:
                end_utc = datetime.now(timezone.utc)

            # Optional month cutoff: cap to end-of-previous-month relative to base end.
            use_month_cutoff = False
            try:
                use_month_cutoff = bool(self.config.get('training.pipeline.get_gold_data_month_start', False))
            except Exception:
                use_month_cutoff = False

            if use_month_cutoff:
                # Naming convention: when month-cutoff is enabled, the *dataset* ends at
                # end-of-previous-month (23:59). However, the run directory name should
                # represent the OOS boundary (month start at 00:00). This keeps SSOT train_ids
                # stable and aligns with configs like train_YYYYMMDD_000000.
                month_start = end_utc.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
                end_utc = month_start

            return end_utc

        # -----------------------------------------------------------------
        # Priority 2: use_end_date = true → derive train_id from end_date
        # -----------------------------------------------------------------
        use_end_date = False
        try:
            use_end_date = bool(self.config.get('training.use_end_date', False))
        except Exception:
            use_end_date = False

        if use_end_date:
            end_utc = _compute_naming_end_utc().astimezone(timezone.utc)
            base_id = f"train_{pd.to_datetime(end_utc).strftime('%Y%m%d_%H%M%S')}"
            candidate_dir = runs_dir / base_id

            if candidate_dir.exists():
                if self.verbose:
                    existing_files = list(candidate_dir.glob("*.csv"))
                    print(f"[TRAIN_ID] ♻️  RIUSO cartella end_date-derived: {base_id}")
                    if existing_files:
                        print(f"[TRAIN_ID] File presenti: {len(existing_files)} (verranno sovrascritti se necessario)")
            else:
                if self.verbose:
                    print(f"[TRAIN_ID] ✨ NUOVA cartella end_date-derived: {base_id}")

            return base_id

        try:
            fetch_data_enabled = bool(self.config.get('training.pipeline.fetch_data', True))
        except Exception:
            fetch_data_enabled = True

        strict_run_artifacts = True

        try:
            reuse_latest_cfg = bool(self.config.get('training.pipeline.reuse_latest_run_dir', False))
        except Exception:
            reuse_latest_cfg = False

        # Effective behavior:
        # - fetch_data on -> reuse ONLY if explicitly enabled via reuse_latest_run_dir
        # - fetch_data off -> reuse when strict artifacts (unless explicitly disabled)
        if fetch_data_enabled:
            reuse_latest = bool(reuse_latest_cfg)
        else:
            reuse_latest = bool(reuse_latest_cfg or strict_run_artifacts)
        
        # Cerca cartelle train esistenti (solo directory, ignora eventuali archivi .zip)
        existing_trains = [p for p in runs_dir.glob('train_*') if p.is_dir()]
        existing_trains = sorted(existing_trains, key=lambda p: p.name, reverse=True)

        if reuse_latest and existing_trains:
            def _has_csv_artifacts(run_dir: Path) -> bool:
                try:
                    if any(run_dir.glob('*.csv')):
                        return True
                except Exception:
                    pass
                try:
                    data_dir = run_dir / 'data'
                    if data_dir.exists() and any(data_dir.glob('*.csv')):
                        return True
                except Exception:
                    pass

                # Treat zipped CSV artifacts as resumable (they can be restored on startup).
                try:
                    import zipfile

                    zip_paths = []
                    try:
                        zip_paths = list(run_dir.glob('*.zip'))
                    except Exception:
                        zip_paths = []

                    for zp in sorted(zip_paths)[:5]:
                        try:
                            with zipfile.ZipFile(zp, 'r') as z:
                                for name in z.namelist():
                                    if isinstance(name, str) and name.lower().endswith('.csv'):
                                        return True
                        except Exception:
                            continue
                except Exception:
                    pass
                return False

            # Prefer the explicitly configured active_train_id if it exists.
            # This makes reuse_latest_run_dir apply coherently to the FULL pipeline,
            # not just to whatever happens to be the newest folder on disk.
            configured_active = None
            try:
                configured_active = str(self.config.get('training.active_train_id', '') or '').strip()
            except Exception:
                configured_active = None

            candidate_dir = None
            if configured_active:
                active_dir = runs_dir / configured_active
                if active_dir.exists() and active_dir.is_dir():
                    # If we're resuming (fetch disabled) and strict artifacts are enabled,
                    # require that the selected run dir actually contains artifacts.
                    if (not fetch_data_enabled) and strict_run_artifacts and (not _has_csv_artifacts(active_dir)):
                        zip_files = []
                        try:
                            zip_files = [p.name for p in sorted(active_dir.glob('*.zip'))[:5]]
                        except Exception:
                            zip_files = []
                        raise RuntimeError(
                            "[TRAIN_ID] active_train_id points to an existing run directory, but it contains no CSV artifacts to resume from.\n"
                            f"  - training.active_train_id: {configured_active!r}\n"
                            f"  - run dir: {str(active_dir)}\n"
                            f"  - zip files found: {zip_files if zip_files else '[]'}\n\n"
                            "With training.pipeline.fetch_data=false and strict_run_artifacts=true, the pipeline requires existing CSVs "
                            "(e.g., 1_raw.csv / 2_features.csv / 3_labels.csv / 4_lstm_events.csv).\n\n"
                            "Fix one of:\n"
                            "  1) Point training.active_train_id to a run that already has CSV artifacts\n"
                            "  2) Set training.pipeline.fetch_data=true to regenerate artifacts into a NEW run dir\n"
                            "  3) Set training.pipeline.strict_run_artifacts=false (will allow starting later stages without resume artifacts)\n"
                        )
                    candidate_dir = active_dir
                else:
                    raise RuntimeError(
                        "[TRAIN_ID] active_train_id is set but the run directory does not exist.\n"
                        f"  - training.active_train_id: {configured_active!r}\n"
                        f"  - expected dir: {str(active_dir)}\n\n"
                        "Fix one of:\n"
                        "  1) Set training.active_train_id to an existing storage/runs/train_* folder\n"
                        "  2) Create the missing run directory (e.g., by running training once to generate it)\n"
                        "  3) Unset training.active_train_id if you really want 'latest' selection\n"
                    )

            # Fallback: reuse newest train_* folder (only when active_train_id is not set)
            if candidate_dir is None:
                # When strict artifacts are required, skip empty run dirs.
                # This avoids selecting "stubs" that exist but have no artifacts.
                if (not fetch_data_enabled) and strict_run_artifacts:
                    non_empty = [p for p in existing_trains if _has_csv_artifacts(p)]
                    if not non_empty:
                        raise RuntimeError(
                            "[TRAIN_ID] No existing run directories contain CSV artifacts to resume from, but strict_run_artifacts=true.\n"
                            f"  - runs scanned: {len(existing_trains)}\n"
                            "Fix: enable training.pipeline.fetch_data=true to generate a fresh run, or disable strict_run_artifacts."
                        )
                    candidate_dir = non_empty[0]
                else:
                    candidate_dir = existing_trains[0]

            train_id = candidate_dir.name

            if self.verbose:
                print(f"[TRAIN_ID] ♻️  RIUSO cartella esistente: {train_id}")
                existing_files = list(candidate_dir.glob("*.csv"))
                if existing_files:
                    print(f"[TRAIN_ID] File presenti: {len(existing_files)} (verranno sovrascritti se necessario)")

            return train_id
        
        # Default: NEW run dir each run (unless reuse_latest_run_dir=true)
        # train_id MUST be derived from actual data timestamps – never wall-clock.

        # Month-cutoff mode is special: when fetch is enabled, the training dataset is
        # explicitly truncated at end-of-previous-month (UTC). In that case, the run
        # directory name should be derived from the month-start OOS boundary (UTC), not
        # from any pre-existing CSV that may be stale.
        try:
            use_month_cutoff = bool(self.config.get('training.pipeline.get_gold_data_month_start', False))
        except Exception:
            use_month_cutoff = False

        if fetch_data_enabled:
            end_utc = _compute_naming_end_utc().astimezone(timezone.utc)
            base_id = f"train_{pd.to_datetime(end_utc).strftime('%Y%m%d_%H%M%S')}"
            if reuse_latest_cfg:
                if self.verbose:
                    print(f"[TRAIN_ID] ♻️  RIUSO (overwrite) cartella per end timestamp: {end_utc}")
                    print(f"[TRAIN_ID] ID: {base_id}")
                return base_id

            train_id = _unique_train_id(base_id)
            if self.verbose:
                print(f"[TRAIN_ID] ✨ NUOVA cartella per end timestamp: {end_utc}")
                print(f"[TRAIN_ID] ID: {train_id}")
            return train_id

        csv_path = self.config.get('data', {}).get('csv_file', 'gold_data.csv')
        if not os.path.exists(csv_path):
            raise FileNotFoundError(
                f"❌ Cannot generate data-derived train_id: CSV not found at '{csv_path}'.\n"
                "   The train_id must be derived from the actual training data.\n"
                "   Enable training.pipeline.fetch_data=true to download data first."
            )

        df = pd.read_csv(csv_path, usecols=['timestamp'], nrows=None)
        df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')
        last_date = df['timestamp'].max()
        if pd.isna(last_date):
            raise ValueError(
                f"❌ Cannot generate data-derived train_id: no valid timestamps in '{csv_path}'.\n"
                "   The train_id must be derived from the actual training data."
            )

        # If month cutoff is enabled, the pipeline will truncate data at end of
        # previous month.  Cap the train_id timestamp accordingly so it still
        # reflects the data that will actually be used for training.
        # If month-cutoff is enabled (and fetch is disabled), cap train_id to the
        # boundary so it still reflects the data actually used.
        if use_month_cutoff:
            month_boundary = _end_of_prev_month_utc().replace(tzinfo=None)  # naive UTC
            last_naive = last_date.to_pydatetime()
            if hasattr(last_naive, 'tzinfo') and last_naive.tzinfo is not None:
                last_naive = last_naive.replace(tzinfo=None)
            if last_naive > month_boundary:
                last_date = pd.Timestamp(month_boundary)

        base_id = f"train_{pd.to_datetime(last_date).strftime('%Y%m%d_%H%M%S')}"
        train_id = _unique_train_id(base_id)

        if self.verbose:
            print(f"[TRAIN_ID] ✨ NUOVA cartella da ultima data CSV: {last_date}")
            if use_month_cutoff:
                print(f"[TRAIN_ID]    (capped to end-of-prev-month cutoff)")
            print(f"[TRAIN_ID] ID: {train_id}")

        return train_id

    def _training_end_from_active_train_id(self) -> Optional[pd.Timestamp]:
        """Resolve a deterministic UTC cutoff from training.active_train_id when possible."""
        try:
            configured_active = str(self.config.get('training.active_train_id', '') or '').strip()
        except Exception:
            configured_active = ''
        if not configured_active:
            return None

        m = re.fullmatch(r"train_(\d{8})_(\d{6})(?:_v\d+)?", configured_active)
        if not m:
            return None

        try:
            boundary_utc = pd.to_datetime(f"{m.group(1)}_{m.group(2)}", format="%Y%m%d_%H%M%S", utc=True)
        except Exception:
            return None

        # Month-cutoff train_ids are usually month-start OOS boundaries
        # (e.g. train_20260301_000000). In that case the training data ends at
        # the last minute before the boundary. Otherwise fall back to the exact
        # explicit train_id timestamp.
        if (
            boundary_utc.day == 1
            and boundary_utc.hour == 0
            and boundary_utc.minute == 0
            and boundary_utc.second == 0
        ):
            return boundary_utc - pd.Timedelta(minutes=1)

        return boundary_utc
    
    def _init_storage(self):
        """
        Inizializza storage/runs/<TRAIN_ID>/ (riusa se esiste).
        I file degli step vengono sovrascritti se presenti.
        """
        run_dir = self.paths['run_dir']
        run_dir.mkdir(parents=True, exist_ok=True)

        # If fetch_data is enabled and reuse_latest_run_dir=true, treat the run dir as
        # an overwrite target: remove previous artifacts so stale files can't leak.
        try:
            fetch_data_enabled = bool(self.config.get('training.pipeline.fetch_data', False))
        except Exception:
            fetch_data_enabled = False
        try:
            reuse_latest_cfg = bool(self.config.get('training.pipeline.reuse_latest_run_dir', False))
        except Exception:
            reuse_latest_cfg = False

        # SAFETY: if the operator explicitly selected an output directory
        # (e.g. via --train-id or --output-dir), NEVER purge it automatically.
        # The purge behavior is only meant for auto-generated deterministic run dirs.
        if fetch_data_enabled and reuse_latest_cfg and (not self.custom_output_dir):
            try:
                entries = list(run_dir.iterdir()) if run_dir.exists() else []
            except Exception:
                entries = []
            if entries:
                import shutil

                for p in entries:
                    try:
                        if p.is_dir() and not p.is_symlink():
                            shutil.rmtree(p)
                        else:
                            p.unlink(missing_ok=True)
                    except Exception:
                        # Best-effort cleanup; writers will overwrite most files anyway.
                        pass
                if getattr(self, 'verbose', False):
                    print(f"[STORAGE] 🧹 reuse_latest_run_dir enabled: cleared existing run dir contents: {run_dir}")
        elif fetch_data_enabled and reuse_latest_cfg and self.custom_output_dir:
            if getattr(self, 'verbose', False):
                print(
                    f"[STORAGE] 🛡️  Safety: explicit --output-dir in use; skipping purge even though reuse_latest_run_dir=true: {run_dir}"
                )

        # Ensure logs subdir exists (created here; _setup_run_log will write into it).
        try:
            self.paths['logs'].mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        
        print(f"[STORAGE] 📂 Directory: {run_dir}")
        
        # Conta file esistenti (saranno sovrascritti)
        existing_files = list(run_dir.glob("*.csv"))
        if existing_files:
            print(f"[STORAGE] File esistenti: {len(existing_files)} (saranno sovrascritti se necessario)")
            for f in sorted(existing_files)[:5]:
                print(f"[STORAGE]   - {f.name}")
        else:
            print(f"[STORAGE] Cartella vuota - primo run")

    def _setup_run_log(self) -> None:
        """Redirige stdout e stderr su logs/train.log (tee: console + file).

        Il log viene aperto in append mode così i resume su stesso train_id
        accodano senza perdere la storia precedente.
        """
        import io

        log_dir: Path = self.paths['logs']
        log_dir.mkdir(parents=True, exist_ok=True)
        log_path = log_dir / "train.log"

        try:
            log_file = open(log_path, "a", encoding="utf-8", buffering=1)
        except Exception as e:
            print(f"[LOG] ⚠️  Impossibile aprire log file {log_path}: {e}", flush=True)
            return

        class _TeeStream(io.TextIOBase):
            """Scrive su console originale E su file di log."""
            def __init__(self, original, logfile):
                self._orig = original
                self._logfile = logfile

            def write(self, s: str) -> int:
                try:
                    self._orig.write(s)
                    self._orig.flush()
                except Exception:
                    pass
                try:
                    self._logfile.write(s)
                    self._logfile.flush()
                except Exception:
                    pass
                return len(s)

            def flush(self):
                try:
                    self._orig.flush()
                except Exception:
                    pass
                try:
                    self._logfile.flush()
                except Exception:
                    pass

            def fileno(self):
                return self._orig.fileno()

        tee = _TeeStream(sys.stdout, log_file)
        sys.stdout = tee  # type: ignore[assignment]
        sys.stderr = _TeeStream(sys.stderr, log_file)  # type: ignore[assignment]
        self._tee_stream = log_file

        print(f"[LOG] 📝 Train log: {log_path}", flush=True)

    def _rebind_run_dir(self, new_run_dir: Path) -> None:
        """Update run_dir/train_id and all derived paths after a rename."""
        self.run_dir = Path(new_run_dir)
        self.train_id = self.run_dir.name
        self.paths = {
            'root': self.storage_base,
            'runs': self.storage_base / "runs",
            'run_dir': self.run_dir,
            'data': self.run_dir / "data",
            'models': self.run_dir / "models",
            'logs': self.run_dir / "logs",
            'manifest': self.run_dir / "manifest.json",
            'latest': self.storage_base / "latest",
            'registry': self.storage_base / "registry.json"
        }

        # Ensure base directory exists (individual step writers also mkdir).
        try:
            self.paths['run_dir'].mkdir(parents=True, exist_ok=True)
            self.paths['logs'].mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
    
    def _disable_step_in_config(self, step_name: str):
        """
        Auto-disable step nel config dopo completamento.
        
        Args:
            step_name: Nome flag in config (es: 'fetch_data', 'train_lstm')
        """
        if not self.auto_disable_on_completion:
            if self.verbose:
                print(f"   ⏭️  Auto-disable skipped (disabled): {step_name}")
            return
        
        try:
            # Il config da disabilitare è QUELLO DEL RUN, cioè quello che
            # ConfigManager ha caricato da --config. Il path hardcoded scriveva
            # sempre sulla SSOT condivisa di gold spot: con --config run-scoped
            # un asset in catena avrebbe spento gli step nel config di gold.
            config_path = Path(getattr(self.config, 'config_path', None)
                               or "config/global_config.json")
            if not config_path.exists():
                if self.verbose:
                    print(f"   ⚠️  Config file not found: {config_path}")
                return
            
            # Leggi config corrente
            with open(config_path, 'r') as f:
                config_data = json.load(f)
            
            # Aggiorna flag
            if 'training' in config_data and 'pipeline' in config_data['training']:
                if step_name in config_data['training']['pipeline']:
                    old_value = config_data['training']['pipeline'][step_name]
                    
                    # 🔧 FIX: Solo se era TRUE, disabilitalo e logga
                    if old_value:
                        config_data['training']['pipeline'][step_name] = False
                        
                        # Salva config aggiornato con indentazione corretta
                        with open(config_path, 'w') as f:
                            json.dump(config_data, f, indent=2, ensure_ascii=False)
                        
                        print(f"   🔄 Auto-disabled '{step_name}' in config (completato)")
                    else:
                        if self.verbose:
                            print(f"   ℹ️  Step '{step_name}' già disabilitato")
                else:
                    if self.verbose:
                        print(f"   ⚠️  Step '{step_name}' non trovato in pipeline config")
            else:
                if self.verbose:
                    print(f"   ⚠️  Config structure mancante: training.pipeline")
        except Exception as e:
            # Non bloccare pipeline se fallisce auto-disable
            print(f"   ⚠️  Warning: Could not auto-disable {step_name}: {e}")
            import traceback
            if self.verbose:
                traceback.print_exc()
    
    def _compute_manifest(self, df: pd.DataFrame, step: str) -> Dict[str, Any]:
        """
        Genera manifest per dataset.
        
        Args:
            df: DataFrame da documentare
            step: Nome step pipeline (raw, features, labels, complete)
            
        Returns:
            Dict con metadata completo
        """
        # Fingerprint dati
        data_hash = hashlib.sha256(
            pd.util.hash_pandas_object(df, index=True).values
        ).hexdigest()[:16]
        
        # Fingerprint configurazione
        config_dict = self.config.get_config() if hasattr(self.config, 'get_config') else {}
        config_str = json.dumps(config_dict, sort_keys=True)
        config_hash = hashlib.sha256(config_str.encode()).hexdigest()[:16]
        
        manifest = {
            'timestamp': datetime.now().isoformat(),
            'train_id': self.train_id,
            'step': step,
            'dataset': {
                'rows': len(df),
                'columns': len(df.columns),
                'column_names': list(df.columns),
                'hash': data_hash,
                'date_range': {
                    'start': str(df['timestamp'].min()) if 'timestamp' in df.columns else None,
                    'end': str(df['timestamp'].max()) if 'timestamp' in df.columns else None
                }
            },
            'config': {
                'hash': config_hash,
                'symbol': self.dm.symbol,
                'interval': self.dm.interval,
                'timezone': self.dm.timezone,
                'fetch_days': self.fetch_days
            },
            'pipeline': {
                'fetch_enabled': self.enable_fetch,
                'features_enabled': self.enable_features,
                'labels_enabled': self.enable_labels,
                'lstm_enabled': self.enable_lstm
            }
        }

        # Persist canonical data-range timestamps so the run can be
        # semantically identified by its actual training window.
        if 'timestamp' in df.columns:
            ts_min = df['timestamp'].min()
            ts_max = df['timestamp'].max()
            if pd.notna(ts_min):
                manifest['first_train_bar_ts'] = str(ts_min)
            if pd.notna(ts_max):
                manifest['last_train_bar_ts'] = str(ts_max)

        if step == 'lstm_predictions':
            manifest['schema_version'] = 2
        
        return manifest
    
    def _apply_lstm_signal_schema(self, df_pred: pd.DataFrame) -> pd.DataFrame:
        """Add unified event signal + causal state features to the LSTM predictions dataset.

        This is intentionally NOT PnL-optimized; it's only event detection.
        """
        from algorithm.lstm.event_pipeline import apply_lstm_event_schema

        try:
            det = self.config.get('lstm_signal_detection', {})
        except Exception:
            det = {}

        # Inject lstm_event_mode into detection config (strict/relaxed)
        lstm_event_mode = self.config.get('lstm_event_mode', 'strict')
        if isinstance(det, dict):
            det = dict(det)
            det.setdefault('lstm_event_mode', lstm_event_mode)

        calib = {}
        try:
            calib = dict(getattr(self, '_lstm_calibrated_thresholds', None) or {})
        except Exception:
            calib = {}

        df_out = apply_lstm_event_schema(df_pred, det=det, calibrated_thresholds=calib)
        # Standardize pivot_score so IS artifacts match OOS/live semantics.
        try:
            from algorithm.utils.pivot_score import standardize_pivot_score

            df_out = standardize_pivot_score(df_out, overwrite=True)
        except Exception:
            pass

        # UNIFIED EDGE POLICY: apply the same structural edge filters (bad-hours +
        # mean-reversion RSI gate) that gold_live applies, so the IS signal universe
        # matches OOS/live. Shared module = single source of truth (no divergence).
        try:
            from algorithm.policy.unified_edge_policy import (
                edge_filter_enabled, resolve_params, apply_edge_filters,
            )
            if edge_filter_enabled(self.config) and 'signal' in df_out.columns:
                params = resolve_params(self.config)
                df_out, n_blocked = apply_edge_filters(df_out, params)
                if n_blocked > 0 and getattr(self, 'verbose', False):
                    print(f"   ✅ [edge_filters] IS blocked {n_blocked} low-edge entries")
        except Exception:
            pass
        return df_out

    def _is_canonical_replay(self, signals_df):
        """IS backtest using the EXACT OOS engine (canonical_replay) + unified params.

        This is the IS↔OOS parity path: same detection→edge_filters→side-thresholds→
        canonical_replay (trailing + per-hour MGC cost) the live simulator uses, so the
        IS metrics reflect the real production logic. Returns a list of trade dicts in
        the same shape as the legacy replay (net_pnl_pct / side / entry_time / ...).
        """
        import pandas as pd
        from algorithm.policy.unified_edge_policy import (
            resolve_params, compute_block_mask, compute_side_thresholds,
            select_side_event_probs,
        )
        from algorithm.engine.dual_engine_config import (
            BuyProductionConfig, SellProductionConfig,
        )
        from algorithm.engine.canonical_replay import run_canonical_replay

        df = signals_df.copy()
        params = resolve_params(self.config)

        # 1) edge filters (bad-hours + mean-reversion + volatility gate)
        if 'signal' in df.columns:
            mask = compute_block_mask(df, params)
            df.loc[mask, 'signal'] = 0

        # 2) per-side orchestrator thresholds (unblock low-event sides).
        # SSOT: same event population + threshold rule as gold_live, derived from
        # immutable LSTM probs (not the ``signal`` column) so IS==OOS and runs are
        # deterministic.
        bpos, spos = select_side_event_probs(df)
        thr = compute_side_thresholds(bpos, spos, quantile=0.02)

        # 3) build configs identical to the OOS path
        bcfg, scfg = BuyProductionConfig(), SellProductionConfig()
        for c in (bcfg, scfg):
            setattr(c, 'tp_atr_mult', float(params['tp_atr_mult']))
            setattr(c, 'sl_atr_mult', float(params['sl_atr_mult']))
            setattr(c, 'time_stop_bars', int(params['time_stop_bars']))
            # RIMOSSO 2026-07-29: `hourly_cost=True` accendeva qui, e SOLO qui, la
            # curva oraria 0,0075-0,018 (escursione 2,40x). L'OOS dello stesso run
            # pagava invece 0,0075 piatto: IS e OOS erano prezzati in due modi diversi,
            # quindi il training ottimizzava contro un'economia che l'OOS non paga.
            # Il costo ora viene dal libro unico (algorithm/costs/cost_book), identico
            # per IS, OOS, live e automate.
            setattr(c, 'min_lstm_score', 0.0)
            if params.get('trail_atr_mult'):
                setattr(c, 'trail_atr_mult', float(params['trail_atr_mult']))
                setattr(c, 'trail_arm_atr', float(params.get('trail_arm_atr', 2.0)))
        setattr(bcfg, 'min_gap_bars', int(params['min_gap_bars_buy']))
        setattr(scfg, 'min_gap_bars', int(params['min_gap_bars_sell']))
        setattr(bcfg, 'conf_buy', float(thr['buy_conf']))
        setattr(scfg, 'conf_sell', float(thr['sell_conf']))
        setattr(bcfg, 'quality_filter_enabled', False)
        setattr(scfg, 'min_volatility_regime', 0.0)

        # 4) ATR for replay (recompute if needed)
        if 'use_atr' not in df.columns:
            _atr = pd.to_numeric(df.get('atr'), errors='coerce') if 'atr' in df.columns else None
            if _atr is None or float(_atr.notna().mean()) < 0.5:
                h = pd.to_numeric(df['high'], errors='coerce')
                l = pd.to_numeric(df['low'], errors='coerce')
                cl = pd.to_numeric(df['close'], errors='coerce')
                pc = cl.shift(1)
                tr_ = pd.concat([(h - l), (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
                _atr = tr_.ewm(alpha=1 / 14, adjust=False).mean()
            df['use_atr'] = _atr.ffill().bfill()

        buy_tr, sell_tr = run_canonical_replay(df, bcfg, scfg)
        # normalize keys to the legacy shape expected downstream. canonical_replay
        # returns net_pnl/gross_pnl as FRACTIONS and pnl_pct_net as the % form.
        out = []
        for t in (buy_tr + sell_tr):
            t = dict(t)
            t['net_pnl_pct'] = float(t.get('pnl_pct_net', t.get('net_pnl', 0.0) * 100.0))
            t['gross_pnl_pct'] = float(t.get('gross_pnl', 0.0) * 100.0)
            out.append(t)
        return out

    def _update_registry(self, step_completed: str):
        """Aggiorna registry.json globale con info run corrente.

        2026-08-10 — REGISTRY CONDIVISO FRA PROCESSI. Con 12 mesi in parallelo
        questo file veniva scritto con open('w') diretto: una lettura durante
        la scrittura vedeva un JSON troncato e il mese moriva («Expecting
        value: char 0», btc 202604, subito dopo aver salvato le features).
        Lock esclusivo sull'intero read-modify-write + scrittura atomica
        (tmp → fsync → rename): un lettore vede sempre un file completo e
        nessun aggiornamento concorrente va perso.
        """
        import fcntl

        registry_path = self.paths['registry']
        lock_path = registry_path.with_name(registry_path.name + ".lock")
        with open(lock_path, 'w') as lock_f:
            fcntl.flock(lock_f, fcntl.LOCK_EX)

            # Carica registry esistente o crea nuovo
            if registry_path.exists():
                with open(registry_path, 'r') as f:
                    registry = json.load(f)
            else:
                registry = {"runs": [], "latest": None}

            # Cerca run corrente
            run_entry = next((r for r in registry['runs'] if r.get('train_id') == self.train_id), None)

            if run_entry is None:
                # Nuova run
                try:
                    manifest_rel = os.path.relpath(self.paths['manifest'], self.storage_base)
                except Exception:
                    manifest_rel = str(self.paths['manifest'])

                try:
                    run_dir_rel = os.path.relpath(self.run_dir, self.storage_base)
                except Exception:
                    run_dir_rel = str(self.run_dir)

                run_entry = {
                    "train_id": self.train_id,
                    "timestamp": datetime.now().isoformat(),
                    "steps": [],
                    "status": "in_progress",
                    "run_dir": run_dir_rel,
                    "manifest_path": manifest_rel,
                }
                registry['runs'].append(run_entry)

            # Aggiungi step completato se non già presente
            if step_completed not in run_entry['steps']:
                run_entry['steps'].append(step_completed)

            # Aggiorna latest
            registry['latest'] = self.train_id

            # Salva registry — atomico: mai un file parziale visibile ai lettori
            tmp = registry_path.with_name(registry_path.name + ".tmp")
            with open(tmp, 'w') as f:
                json.dump(registry, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, registry_path)

        if self.verbose:
            print(f"   📋 Registry aggiornato: {step_completed} completato")

    def _should_touch_legacy_pointers(self, stage: str) -> bool:
        stage = str(stage or '').strip().lower()
        mode = str(getattr(self, 'legacy_pointers_mode', 'promote_only') or 'promote_only').strip().lower()
        if mode == 'never':
            return False
        if mode == 'always':
            return True
        # promote_only
        return stage in ('promote', 'promotion', 'after_promotion')

    def _update_legacy_pointers_after_promotion(self) -> None:
        """Best-effort legacy compatibility: update storage/latest and root gold_data.csv.

        This must only be called once the run is successfully promoted to active.
        """
        if not self._should_touch_legacy_pointers('promotion'):
            return
        try:
            # Point storage/latest -> the (now active) promoted run.
            self._update_latest_symlink(stage='promotion')
        except Exception:
            pass
        try:
            # Prefer the most complete bar-space dataset.
            self._copy_to_root_csv('lstm_predictions', stage='promotion')
        except Exception:
            pass
    
    def _update_latest_symlink(self, *, stage: str = 'training'):
        """
        Crea/aggiorna symlink storage/latest → storage/runs/<TRAIN_ID>
        """
        if not self._should_touch_legacy_pointers(stage):
            if self.verbose:
                print(f"   ⏭️  Skip legacy pointer update (storage/latest) [mode={self.legacy_pointers_mode}]")
            return
        symlink_path = self.paths['latest']
        
        # Rimuovi symlink esistente
        if symlink_path.exists() or symlink_path.is_symlink():
            symlink_path.unlink()
        
        # Point latest -> current run_dir (relative when possible).
        try:
            target = Path(os.path.relpath(self.run_dir, self.storage_base))
        except Exception:
            target = self.run_dir
        symlink_path.symlink_to(target)
        
        if self.verbose:
            print(f"   🔗 Symlink latest aggiornato → {self.train_id}")
    
    def _copy_to_root_csv(self, step_name: str, *, stage: str = 'training'):
        """
        Copia dataset completato più recente a gold_data.csv nel root.
        
        Strategia (Pipeline v2.0):
        - Step 1 (fetch): copia 1_raw.csv
        - Step 2 (features): copia 2_features.csv
        - Step 3 (labels): copia 3_labels.csv
        - Step 4 (lstm_predictions): copia 4_lstm_predictions.csv
        - Step 4 (raw_signals): NON copia (signals-only file)
        - Step 5 (filtered_signals): NON copia (signals-only file)
        - Step 6 (backtest): NON copia (trade blotter)
        """
        if not self._should_touch_legacy_pointers(stage):
            if self.verbose:
                print(f"   ⏭️  Skip legacy pointer update (gold_data.csv) [mode={self.legacy_pointers_mode}]")
            return
        # Skip copy for signal-only and backtest files
        skip_steps = {'raw_signals', 'filtered_signals', 'backtest'}
        if step_name in skip_steps:
            if self.verbose:
                print(f"   ⏭️  Skip copy to root for {step_name}")
            return

        # Mappa step → file (Pipeline v2.0)
        step_to_file = {
            "fetch": "1_raw.csv",
            "features": "2_features.csv",
            "labels": "3_labels.csv",
            "lstm_predictions": "4_lstm_predictions.csv",
        }
        
        # Cerca nel run directory (non /data/)
        filename = step_to_file.get(step_name)
        source_file = (self.paths['run_dir'] / filename) if filename else (self.paths['run_dir'] / "1_raw.csv")

        # Fallback robusto: se il file atteso non esiste (es. step rimossi/renumerati),
        # usa il dataset più "avanzato" disponibile nella run.
        if not source_file.exists():
            fallback_order = [
                "4_lstm_predictions.csv",
                "3_labels.csv",
                "2_features.csv",
                "1_raw.csv",
            ]
            for fn in fallback_order:
                candidate = self.paths['run_dir'] / fn
                if candidate.exists():
                    source_file = candidate
                    break
        
        root_csv = Path("gold_data.csv")
        
        if source_file.exists():
            # Leggi e risalva (per assicurare formato pulito)
            df = pd.read_csv(source_file)
            df.to_csv(root_csv, index=False)
            
            if self.verbose:
                print(f"   📄 Root gold_data.csv aggiornato da {source_file.name}")
        else:
            print(f"   ⚠️  Warning: {source_file} non trovato, skip copy to root")
    
    def _save_csv(self, df: pd.DataFrame, filename: str, step_number: int = None) -> Path:
        """
        Salva DataFrame come CSV con prefix numerico. Sovrascrive se esiste.

        Args:
            df: DataFrame da salvare
            filename: Nome file base (es. 'raw_data.csv', 'features.csv', 'labels.csv')
            step_number: Numero step (1, 2, 3...) per prefix, opzionale

        Returns:
            Path completo file salvato
        """
        # Aggiungi prefix numerico se fornito
        if step_number is not None:
            filename = f"{step_number}_{filename}"

        path = self.paths['run_dir'] / filename

        # Salva nuovo CSV (preserva timestamp se presente come colonna)
        # Se df ha 'timestamp' come colonna, salva tutto
        # Se df ha DatetimeIndex, reset_index prima di salvare
        if 'timestamp' not in df.columns and isinstance(df.index, pd.DatetimeIndex):
            df = df.reset_index()
            if df.columns[0] != 'timestamp':
                df = df.rename(columns={df.columns[0]: 'timestamp'})

        df.to_csv(path, index=False)

        if self.verbose:
            print(f"   💾 Salvato: {filename} ({len(df)} rows, {len(df.columns)} cols)")

        return path

    def _merge_cumulative_by_timestamp(
        self,
        base_df: pd.DataFrame,
        augment_df: pd.DataFrame,
        *,
        timestamp_col: str = 'timestamp',
        overwrite_cols: Optional[List[str]] = None,
        overwrite_prefixes: Optional[Tuple[str, ...]] = None,
    ) -> pd.DataFrame:
        """Cumulative CSV merge: keep all base columns, append new columns, and optionally overwrite
        selected columns with non-null values from augment_df.

        This enforces the invariant:
        next_step.csv contains (prev_step.csv columns) + (new step columns).
        """
        import pandas as pd

        if base_df is None or len(base_df) == 0:
            return augment_df
        if augment_df is None or len(augment_df) == 0:
            return base_df

        base = base_df.copy()
        aug = augment_df.copy()

        def _ensure_ts_col(df_in: pd.DataFrame) -> pd.DataFrame:
            if timestamp_col in df_in.columns:
                return df_in
            if isinstance(df_in.index, pd.DatetimeIndex):
                out = df_in.reset_index()
                if out.columns[0] != timestamp_col:
                    out = out.rename(columns={out.columns[0]: timestamp_col})
                return out
            return df_in

        base = _ensure_ts_col(base)
        aug = _ensure_ts_col(aug)
        if timestamp_col not in base.columns or timestamp_col not in aug.columns:
            # No reliable join key; best effort: prefer base to preserve previous-step invariant.
            return base

        # Normalize timestamps
        base[timestamp_col] = pd.to_datetime(base[timestamp_col], errors='coerce', utc=True)
        aug[timestamp_col] = pd.to_datetime(aug[timestamp_col], errors='coerce', utc=True)

        # Prevent row explosion on merge
        try:
            aug = aug.dropna(subset=[timestamp_col])
            aug = aug.drop_duplicates(subset=[timestamp_col], keep='last')
        except Exception:
            pass

        overwrite_cols = list(overwrite_cols or [])
        overwrite_prefixes = tuple(overwrite_prefixes or ())

        def _should_overwrite(col: str) -> bool:
            if col in overwrite_cols:
                return True
            return any(col.startswith(p) for p in overwrite_prefixes)

        aug_cols_in_order = [c for c in aug.columns if c != timestamp_col]
        cols_to_merge: List[str] = []
        for c in aug_cols_in_order:
            if c not in base.columns:
                cols_to_merge.append(c)
            elif _should_overwrite(c):
                cols_to_merge.append(c)

        if not cols_to_merge:
            return base

        aug2 = aug[[timestamp_col] + cols_to_merge].copy()
        merged = pd.merge(base, aug2, on=timestamp_col, how='left', suffixes=('', '__aug'))

        # Apply overwrites for existing columns
        for c in cols_to_merge:
            if c in base.columns:
                c_aug = f"{c}__aug"
                if c_aug in merged.columns:
                    merged[c] = merged[c_aug].combine_first(merged[c])
                    merged = merged.drop(columns=[c_aug])

        # Preserve base order + append truly new columns at the end
        base_cols = list(base.columns)
        new_cols = [c for c in cols_to_merge if c not in base_cols]
        final_cols = base_cols + new_cols
        # Guard: keep any unexpected columns (shouldn't happen, but avoid KeyError)
        extra = [c for c in merged.columns if c not in final_cols]
        return merged[final_cols + extra]

    def _archive_legacy_run_file(self, filename: str, note: str = "") -> None:
        path = self.paths['run_dir'] / filename
        if not path.exists():
            return

        try:
            path.unlink()
        except Exception:
            pass

        if self.verbose:
            extra = f" ({note})" if note else ""
            print(f"   🧹 Legacy file rimosso: {filename}{extra}")
    
    
    def _freeze_model(self, model_type: str = "lstm") -> bool:
        """
        DEPRECATED: freeze has been removed.
        
        Args:
            model_type: "lstm" o "gbm"
            
        Returns:
            Always False
        """
        print("🧊 FREEZE DEPRECATED: run-scoped SSOT only (skip)")
        return False
    
    def _save_manifest(self, manifest: Dict[str, Any], step: str) -> Path:
        """
        Salva manifest JSON (unico file manifest.json per run, viene sovrascritto/aggiornato).
        
        Args:
            manifest: Dict manifest
            step: Nome step per tracking
            
        Returns:
            Path file manifest
        """
        manifest_path = self.paths['manifest']
        
        # Carica manifest esistente se presente
        if manifest_path.exists():
            with open(manifest_path, 'r') as f:
                existing = json.load(f)
        else:
            existing = {}
        
        # Aggiorna con nuovo step
        existing[step] = manifest
        existing['last_updated'] = datetime.now().isoformat()
        
        # Salva manifest aggiornato
        with open(manifest_path, 'w') as f:
            json.dump(existing, f, indent=2)
        
        if self.verbose:
            print(f"   📄 Manifest aggiornato: {manifest_path}")
        
        return manifest_path

    def _write_train_manifest(self, policy_path: Optional[Path] = None) -> Optional[Path]:
        """Write additive train_manifest.json with policy compatibility metadata."""
        try:
            from algorithm.utils.train_manifest import write_train_manifest

            out = write_train_manifest(
                project_root=Path('.').resolve(),
                run_dir=self.run_dir,
                train_id=self.train_id,
                policy_path=policy_path,
            )
            if self.verbose:
                print(f"   📘 train_manifest.json updated: {out}")
            return out
        except Exception as exc:
            print(f"   ⚠️  Could not write train_manifest.json: {exc}")
            return None
         
        if self.verbose:
            print(f"   📋 Manifest: {path}")
        
        return path
    
    # ==========================================
    # PIPELINE STEPS
    # ==========================================
    
    def _filter_trading_session(self, df: pd.DataFrame) -> pd.DataFrame:
        """Keep only real trading-session bars for an asset that trades a window.

        Reads the active asset overlay ``data_trading_hours``: when present, drops bars
        outside [session_open,session_close) EXCHANGE-LOCAL time and outside
        trading_days. This removes the gap-filled synthetic 24/7 bars the data source
        produces for a session-only asset (e.g. SPY RTH) so labels / LSTM / backtest
        never see them. Gold has no ``data_trading_hours`` → identity no-op
        (byte-identical).

        DST-aware (fixed 2026-07-23): the window is defined in the exchange's own local
        time (``data_trading_hours.timezone``, e.g. "America/New_York") and converted
        per-bar via zoneinfo — a fixed UTC window is only correct for half the year (SPY
        RTH 13:30-20:00 UTC matches only during EDT; during EST it silently drops the
        entire last hour of real trading, 20:00-21:00 UTC).
        """
        th = (getattr(self, 'asset_cfg', {}) or {}).get('data_trading_hours') or {}
        if not th or 'timestamp' not in getattr(df, 'columns', []):
            return df
        # NIENTE FALLBACK SILENZIOSI: legacy fixed-UTC schema would silently disable
        # the filter under the new parser (permissive defaults = 00:00-24:00 no-op).
        if 'start_h' in th or 'session_open' not in th:
            raise ValueError(
                "data_trading_hours uses the LEGACY fixed-UTC schema (start_h/end_h) or "
                "is missing session_open. Migrate to the DST-aware schema "
                '({"timezone", "session_open", "session_close", "trading_days"}).'
            )
        from zoneinfo import ZoneInfo
        tz_name = th.get('timezone', 'UTC')
        ts_utc = pd.to_datetime(df['timestamp'], utc=True, errors='coerce')
        ts = ts_utc.dt.tz_convert(ZoneInfo(tz_name)) if tz_name != 'UTC' else ts_utc
        minutes = ts.dt.hour * 60 + ts.dt.minute
        start_h, start_m = (int(x) for x in str(th.get('session_open', '00:00')).split(':'))
        end_h, end_m = (int(x) for x in str(th.get('session_close', '24:00')).split(':'))
        start = start_h * 60 + start_m
        end = end_h * 60 + end_m
        days = th.get('trading_days', [0, 1, 2, 3, 4])
        keep = ts.dt.dayofweek.isin(days) & (minutes >= start) & (minutes < end)
        n0 = len(df)
        out = df.loc[keep.fillna(False)].reset_index(drop=True)
        print(f"   🗓️  [{getattr(self, 'asset', '?')}] session filter: kept {len(out)}/{n0} bars "
              f"(session {th.get('session_open')}-{th.get('session_close')} {tz_name})")
        return out

    def _validate_fetch_data(self, df: pd.DataFrame) -> None:
        """
        Validazione rigorosa dati fetch.
        Solleva eccezione se validazione fallisce.
        
        Controlla:
        - Periodicità (deve essere 1min)
        - Range temporale (deve coprire circa fetch_days giorni)
        - Completezza dati (nessun gap > 5min)
        """
        print(f"\n🔍 VALIDAZIONE FETCH:")
        
        # 1. Verifica numero minimo record
        # XAU/USD è 24/5 (non 24/7): 120 giorni ≈ 86 trading days ≈ 123K minuti.
        # Con festività US/EU si scende a ~118K. Soglia al 57% (0.70 era per asset 24/7).
        # Asset-aware: un asset session-only (SPY RTH) ha molte meno barre/giorno → scala
        # la soglia sui minuti di sessione × giorni-di-mercato. Gold (no data_trading_hours)
        # usa la formula 24h originale invariata (identità).
        _th = (getattr(self, 'asset_cfg', {}) or {}).get('data_trading_hours')
        if _th:
            _open_h, _open_m = (int(x) for x in str(_th.get('session_open', '00:00')).split(':'))
            _close_h, _close_m = (int(x) for x in str(_th.get('session_close', '24:00')).split(':'))
            _sess_min = (_close_h * 60 + _close_m) - (_open_h * 60 + _open_m)
            _ndays = len(_th.get('trading_days', [0, 1, 2, 3, 4]))
            expected_min = self.fetch_days * _sess_min * (_ndays / 7.0) * 0.70
        else:
            expected_min = self.fetch_days * 24 * 60 * 0.57  # Almeno 57% dei record attesi (24/5 asset)
        if len(df) < expected_min:
            raise ValueError(
                f"❌ Dati insufficienti: {len(df)} record (minimo {int(expected_min)})\n"
                f"   Richiesti {self.fetch_days} giorni, ricevuti solo {len(df)/1440:.1f} giorni"
            )
        print(f"   ✅ Numero record OK: {len(df)} (minimo {int(expected_min)})")
        
        # 2. Verifica periodicità (deve essere ~1min)
        df_sorted = df.sort_values('timestamp')
        time_diffs = df_sorted['timestamp'].diff()
        median_interval = time_diffs.median()
        
        if median_interval != pd.Timedelta(minutes=1):
            raise ValueError(
                f"❌ Periodicità errata: mediana {median_interval} (atteso 1min)\n"
                f"   Possibile problema con interval={self.dm.interval}"
            )
        print(f"   ✅ Periodicità OK: {median_interval} (1min)")
        
        # 3. Verifica range temporale
        date_range = (df_sorted['timestamp'].max() - df_sorted['timestamp'].min())
        expected_range = pd.Timedelta(days=self.fetch_days)
        
        if date_range < expected_range * 0.7:
            raise ValueError(
                f"❌ Range temporale insufficiente: {date_range.days} giorni (atteso ~{self.fetch_days})\n"
                f"   Start: {df_sorted['timestamp'].min()}\n"
                f"   End: {df_sorted['timestamp'].max()}"
            )
        print(f"   ✅ Range temporale OK: {date_range.days} giorni")
        print(f"      Start: {df_sorted['timestamp'].min()}")
        print(f"      End: {df_sorted['timestamp'].max()}")
        
        # 4. Verifica gap grandi (> 5min)
        large_gaps = time_diffs[time_diffs > pd.Timedelta(minutes=5)]
        if len(large_gaps) > 10:
            print(f"   ⚠️  Warning: {len(large_gaps)} gap > 5min rilevati (accettabile per weekend)")
        else:
            print(f"   ✅ Gap OK: {len(large_gaps)} gap > 5min (accettabile)")
        
        # 5. Verifica OHLCV integrity
        for col in ['open', 'high', 'low', 'close']:
            if df[col].isna().sum() > 0:
                raise ValueError(f"❌ Colonna {col} contiene NaN")
            if (df[col] <= 0).any():
                raise ValueError(f"❌ Colonna {col} contiene valori <= 0")
        print(f"   ✅ OHLCV integrity OK: nessun NaN, tutti valori positivi")
        
        # 6. Verifica High >= Low
        if (df['high'] < df['low']).any():
            raise ValueError(f"❌ OHLCV invalido: High < Low rilevato")
        print(f"   ✅ High >= Low OK")
        
        print(f"✅ VALIDAZIONE FETCH SUPERATA\n")
    
    def step_fetch_data(self) -> pd.DataFrame:
        """
        Step 1: Lettura dati raw dallo storico locale (IBKR).
        
        Returns:
            DataFrame raw OHLCV con TUTTE le colonne dello schema dati v1.0
        """
        if not self.enable_fetch:
            if self.verbose:
                print("⏭️  Step FETCH skipped (disabled in config)")
            return pd.DataFrame()
        
        _t0_fetch = datetime.now()
        print(f"\n╔{'═'*62}╗")
        print(f"║  📡  STEP 1 — Fetch Raw Data  ({self.fetch_days} giorni){'':<19}║")
        print(f"╚{'═'*62}╝")
        
        try:
            use_month_cutoff = False
            try:
                use_month_cutoff = bool(self.config.get('training.pipeline.get_gold_data_month_start', False))
            except Exception:
                use_month_cutoff = False

            # --- use_end_date: fetch fetch_days backwards from a fixed end date ---
            use_end_date = False
            try:
                use_end_date = bool(self.config.get('training.use_end_date', False))
            except Exception:
                use_end_date = False

            if use_end_date:
                end_date_str = self.config.get('training.end_date', None)
                if not end_date_str:
                    raise ValueError(
                        "training.use_end_date is true but training.end_date is null/empty. "
                        "Set training.end_date to an ISO date (e.g. '2026-01-31') or disable use_end_date."
                    )
                try:
                    end_utc = pd.to_datetime(end_date_str, utc=True)
                except Exception:
                    raise ValueError(
                        f"Invalid date format in training.end_date: '{end_date_str}'. "
                        "Expected ISO format (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ)."
                    )

                # Keep semantics consistent with resume-mode trimming:
                # when month-cutoff is enabled, cap the effective end to the last minute
                # of the previous month (UTC), even if end_date points into the month.
                if use_month_cutoff:
                    try:
                        month_start_utc = end_utc.to_pydatetime().replace(
                            day=1, hour=0, minute=0, second=0, microsecond=0
                        )
                        end_utc = pd.to_datetime(month_start_utc, utc=True) - pd.Timedelta(minutes=1)
                    except Exception:
                        pass
                start_utc = end_utc - timedelta(days=int(self.fetch_days))
                print(f"📅 use_end_date enabled: fetching {self.fetch_days} days up to {end_utc.isoformat()}")
                print(f"   Range UTC: {start_utc} → {end_utc}")

                df_raw = self.dm.get_raw_data_range(start_utc, end_utc)

                # Hard-enforce cutoff
                try:
                    ts = pd.to_datetime(df_raw['timestamp'], utc=True, errors='coerce')
                    df_raw = df_raw.loc[ts.notna() & (ts <= end_utc)].copy()
                    df_raw = df_raw.sort_values('timestamp').drop_duplicates(subset=['timestamp']).reset_index(drop=True)
                except Exception:
                    pass
            elif use_month_cutoff:
                # Fetch only up to the configured month boundary. When an
                # explicit active_train_id is set, derive the cutoff from that
                # train_id instead of from wall-clock time.
                end_utc = self._training_end_from_active_train_id()
                if end_utc is None:
                    now_utc = datetime.now(timezone.utc)
                    month_start_utc = now_utc.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
                    end_utc = month_start_utc - timedelta(minutes=1)
                start_utc = end_utc - timedelta(days=int(self.fetch_days))
                print(f"📅 Month-cutoff enabled: fetching range UTC {start_utc} → {end_utc}")

                df_raw = self.dm.get_raw_data_range(start_utc, end_utc)

                # Hard-enforce cutoff in UTC even after timezone conversions.
                try:
                    ts = pd.to_datetime(df_raw['timestamp'], utc=True, errors='coerce')
                    df_raw = df_raw.loc[ts.notna() & (ts <= pd.to_datetime(end_utc, utc=True))].copy()
                    df_raw = df_raw.sort_values('timestamp').drop_duplicates(subset=['timestamp']).reset_index(drop=True)
                except Exception:
                    pass
            else:
                # Sorgente unica: file storico locale (IBKR). Non esiste più un fetch
                # remoto "ultimi N giorni", quindi la finestra si esprime comunque come
                # range esplicito e il DataManager fallisce forte se non è coperta.
                end_utc = pd.Timestamp.now(tz='UTC')
                start_utc = end_utc - timedelta(days=int(self.fetch_days))
                df_raw = self.dm.get_raw_data_range(start_utc, end_utc)
            
            # Asset session filter: drop out-of-session bars for a non-gold asset that
            # only trades a window (e.g. SPY RTH). Without this the data source gap-fills
            # a continuous 24/7 grid → labels/LSTM/backtest train & trade on synthetic flat
            # bars. Gold has no data_trading_hours → no-op (identity).
            df_raw = self._filter_trading_session(df_raw)

            # VALIDAZIONE RIGOROSA - Si ferma se fallisce
            self._validate_fetch_data(df_raw)
            
            # IMPORTANTE: Inizializza TUTTE le colonne dello schema dati v1.0
            # in modo che CSV abbia header completo fin dalla prima riga
            schema_columns = [
                # Raw OHLCV + microstruttura reale (IBKR/MGC, schema esteso 2026-07-26).
                # `bar_count` (n. transazioni nella barra) e `wap` (prezzo medio ponderato
                # intrabar) esistono solo su uno strumento con un registro scambi: sullo
                # spot XAU/USD, OTC, non esistono — ed è lo stesso motivo per cui lì
                # `volume` valeva 0 costante. Senza questa riga il riordino sotto le
                # scartava silenziosamente e M4 non avrebbe avuto gli input da validare.
                # `contract`/`expiry` restano per TRACCIABILITÀ: dicono da quale
                # contratto viene ogni barra, quindi un roll sbagliato o una giunzione
                # sospetta si individuano direttamente nel raw invece che risalendo
                # allo stitch_report.
                'timestamp', 'open', 'high', 'low', 'close', 'volume',
                'bar_count', 'wap', 'contract', 'expiry',
                # Features tecniche (23)
                'ma_5', 'ma_10', 'ma_20', 'ma_50',
                'rsi', 'macd', 'macd_signal', 'macd_histogram',
                'bb_upper', 'bb_middle', 'bb_lower', 'bb_width',
                'atr', 'volatility',
                'stoch_k', 'stoch_d',
                'adx', 'cci', 'williams_r',
                'roc', 'momentum',
                'obv', 'vwap',
                # Labels (28)
                'is_min', 'is_max', 'label_hard',
                'soft_weight_min', 'soft_weight_max',
                'pivot_strength', 'pivot_confidence',
                'swing_high', 'swing_low',
                'trend_direction', 'trend_strength',
                'support_level', 'resistance_level',
                'breakout_signal', 'reversal_signal',
                # LSTM predictions (all 4 heads)
                'lstm_pivot_prob', 'lstm_confidence_weight',
                'lstm_direction_pred', 'lstm_dir_prob_0', 'lstm_dir_prob_1', 'lstm_dir_prob_2',
                'lstm_type_minmax_pred', 'lstm_timing_offset_pred',
                # GBM predictions  
                'gbm_signal', 'gbm_confidence',
                # Backtest
                'position', 'pnl_cumulative'
            ]
            
            # Inizializza colonne mancanti con NaN
            for col in schema_columns:
                if col not in df_raw.columns:
                    df_raw[col] = pd.NA
            
            # Riordina colonne secondo schema
            df_raw = df_raw[schema_columns]

            # --------------------------------------------------------------------
            # Keep the configured / derived run folder stable.
            #
            # If the operator selected a specific train_id explicitly
            # (training.active_train_id) or implicitly via training.use_end_date,
            # that train_id is the SSOT and must not be silently changed after
            # fetch. We still keep the actual fetched range in the saved artifacts
            # and manifest, but we do not rename the run directory at runtime.
            #
            # Only fully automatic runs (no active_train_id, no use_end_date)
            # retain the legacy "rename to fetched last timestamp" behavior.
            # --------------------------------------------------------------------
            try:
                preserve_train_id = False
                try:
                    preserve_train_id = bool(self.config.get('training.use_end_date', False))
                except Exception:
                    preserve_train_id = False
                try:
                    configured_active = str(self.config.get('training.active_train_id', '') or '').strip()
                    preserve_train_id = preserve_train_id or bool(configured_active)
                except Exception:
                    pass

                if not preserve_train_id:
                    ts_utc = pd.to_datetime(df_raw['timestamp'], utc=True, errors='coerce')
                    last_ts_utc = ts_utc.max()
                    if pd.notna(last_ts_utc):
                        base_id = f"train_{pd.to_datetime(last_ts_utc).strftime('%Y%m%d_%H%M%S')}"
                        # Namespace dell'asset (2026-07-28): qui sotto c'e' un
                        # `shutil.rmtree` sulla cartella di destinazione. Con
                        # `storage/runs` cablato, un asset portato avrebbe potuto
                        # cancellare il run GOLD omonimo. Il ramo e' disarmato quando
                        # il train_id e' dichiarato (use_end_date / active_train_id),
                        # cioe' sempre nella ricostruzione — ma un percorso che puo'
                        # distruggere il certificato non si lascia aperto.
                        runs_dir = Path(self._runs_root)
                        runs_dir.mkdir(parents=True, exist_ok=True)

                        reuse_latest_cfg = False
                        try:
                            reuse_latest_cfg = bool(self.config.get('training.pipeline.reuse_latest_run_dir', False))
                        except Exception:
                            reuse_latest_cfg = False

                        # Ensure uniqueness
                        candidate = base_id
                        if (runs_dir / candidate).exists() and (runs_dir / candidate).resolve() != self.run_dir.resolve():
                            if reuse_latest_cfg:
                                # Overwrite semantics: reuse the deterministic folder and replace its contents.
                                pass
                            else:
                                i = 2
                                while (runs_dir / f"{base_id}_v{i}").exists():
                                    i += 1
                                candidate = f"{base_id}_v{i}"

                        if str(candidate) != str(self.train_id):
                            old_dir = self.run_dir
                            new_dir = runs_dir / candidate
                            try:
                                if reuse_latest_cfg and new_dir.exists() and new_dir.resolve() != old_dir.resolve():
                                    import shutil

                                    shutil.rmtree(new_dir)
                                if old_dir.exists():
                                    old_dir.rename(new_dir)
                                else:
                                    new_dir.mkdir(parents=True, exist_ok=True)
                            except Exception:
                                import shutil
                                shutil.move(str(old_dir), str(new_dir))

                            self._rebind_run_dir(new_dir)
                            print(f"[TRAIN_ID] ✅ Run dir renamed to match fetched data: {candidate}")
            except Exception:
                # Never block the pipeline if rename logic fails; artifacts will still
                # be written to the originally-created run_dir.
                pass
            
            _dt_fetch = (datetime.now() - _t0_fetch).total_seconds()
            print(f"\n✅ Fetch completato  ({_dt_fetch:.1f}s)")
            print(f"   Barre : {len(df_raw):>7,}")
            print(f"   Range : {df_raw['timestamp'].min()}  →  {df_raw['timestamp'].max()}")
            print(f"   Cols  : {len(df_raw.columns)}")
            
            # Salva in storage/runs/<TRAIN_ID>/data/1_raw.csv
            self._save_csv(df_raw, "1_raw.csv")
            
            # Aggiorna registry e symlink
            self._update_registry("fetch")
            self._update_latest_symlink()
            
            # Copia a root gold_data.csv
            self._copy_to_root_csv("fetch")
            
            # Genera e salva manifest
            manifest = self._compute_manifest(df_raw, "raw")
            self._save_manifest(manifest, "raw")
            
            return df_raw
            
        except Exception as e:
            print(f"❌ Errore fetch: {e}")
            raise
    
    def _validate_features(self, df: pd.DataFrame) -> None:
        """
        Validazione rigorosa features calcolate.
        Solleva eccezione se validazione fallisce.
        
        Controlla:
        - Tutte le 23 feature tecniche popolate
        - Nessun NaN nelle colonne critiche
        - Range valori sensati
        """
        print(f"\n🔍 VALIDAZIONE FEATURES:")
        
        # Lista completa feature tecniche attese
        expected_features = [
            'ma_5', 'ma_10', 'ma_20', 'ma_50',
            'rsi',
            'macd', 'macd_signal', 'macd_histogram',
            'bb_upper', 'bb_middle', 'bb_lower', 'bb_width',
            'atr', 'volatility',
            'stoch_k', 'stoch_d',
            'adx', 'cci', 'williams_r',
            'roc', 'momentum',
            'obv', 'vwap'
        ]
        
        # 1. Verifica presenza colonne
        missing = [f for f in expected_features if f not in df.columns]
        if missing:
            raise ValueError(f"❌ Feature mancanti: {missing}")
        print(f"   ✅ Tutte le {len(expected_features)} feature presenti")
        
        # 2. Verifica NaN su feature critiche (tolleranza su prime righe per window)
        critical_features = ['ma_20', 'rsi', 'macd', 'bb_middle', 'volatility']
        for feat in critical_features:
            # Controlla solo dopo le prime 100 righe (warmup periodo)
            nan_count = df[feat].iloc[100:].isna().sum()
            if nan_count > len(df) * 0.05:  # Max 5% NaN
                raise ValueError(
                    f"❌ Feature {feat} ha troppi NaN: {nan_count}/{len(df)} "
                    f"({nan_count/len(df)*100:.1f}%)"
                )
        print(f"   ✅ Feature critiche OK: NaN < 5% (escluso warmup)")

        # 2b. Verifica che alcune feature LEGACY non siano completamente vuote (all-NaN)
        legacy_features = ['bb_width', 'stoch_k', 'stoch_d', 'cci', 'williams_r', 'roc', 'momentum', 'obv', 'vwap']
        legacy_all_nan = [c for c in legacy_features if c in df.columns and df[c].iloc[100:].isna().all()]
        if legacy_all_nan:
            raise ValueError(
                f"❌ Feature legacy completamente NaN (dopo warmup): {legacy_all_nan}. "
                f"Di solito indica che il calcolo features è stato saltato o non implementato correttamente."
            )
        
        # 3. Verifica range RSI (deve essere 0-100)
        rsi_valid = df['rsi'].dropna()
        if (rsi_valid < 0).any() or (rsi_valid > 100).any():
            raise ValueError(f"❌ RSI fuori range: min={rsi_valid.min()}, max={rsi_valid.max()}")
        print(f"   ✅ RSI range OK: [{rsi_valid.min():.1f}, {rsi_valid.max():.1f}]")
        
        # 4. Verifica Bollinger Bands order
        bb_check = df[['bb_lower', 'bb_middle', 'bb_upper']].dropna()
        if (bb_check['bb_lower'] > bb_check['bb_middle']).any():
            raise ValueError(f"❌ Bollinger Bands invalide: lower > middle")
        if (bb_check['bb_middle'] > bb_check['bb_upper']).any():
            raise ValueError(f"❌ Bollinger Bands invalide: middle > upper")
        print(f"   ✅ Bollinger Bands order OK: lower <= middle <= upper")
        
        # 5. Verifica Moving Averages order
        ma_check = df[['ma_5', 'ma_10', 'ma_20']].dropna()
        # Non forziamo ordine strict (può crossare) ma verifichiamo valori sensati
        if (ma_check['ma_5'] <= 0).any() or (ma_check['ma_20'] <= 0).any():
            raise ValueError(f"❌ Moving Averages invalide: valori <= 0")
        print(f"   ✅ Moving Averages OK: tutti valori positivi")
        
        print(f"✅ VALIDAZIONE FEATURES SUPERATA\n")

    def step_calculate_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Step 2: Calcola features tecniche.
        
        Args:
            df: DataFrame raw OHLCV
            
        Returns:
            DataFrame con features aggiunte
        """
        if not self.enable_features:
            if self.verbose:
                print("⏭️  Step FEATURES skipped (disabled in config)")
            # Se lo step è disabilitato, assicurati che le feature siano già presenti e valide.
            try:
                self._validate_features(df)
                print("✅ Features già presenti: skip OK")
                return df
            except Exception as e:
                raise ValueError(
                    "❌ Step FEATURES è disabilitato ma l'input non contiene feature valide. "
                    "Imposta training.pipeline.calculate_features=true oppure fornisci un CSV già arricchito."
                ) from e
        
        _t0_feat = datetime.now()
        print(f"\n╔{'═'*62}╗")
        print(f"║  🔧  STEP 2 — Technical Features{'':<30}║")
        print(f"╚{'═'*62}╝")

        # ── PURE-INPUT (2026-08-09) ──────────────────────────────────────────
        # Senza fetch il df arriva dal frame arricchito della run-dir riusata
        # (difetto determinismo #1), e FeatureEngineer ha guardie
        # compute-if-absent: le colonne gia' presenti NON vengono ricalcolate.
        # Misurato su gold_mgc 202512: `volatility_regime` restava quella del
        # build precedente (67k valori diversi dal ricalcolo, ed e' una delle
        # 41 feature del GBM) e 57 colonne di label rientravano in
        # 2_features.csv, da dove `build_mgc_oos_frames` le avrebbe copiate
        # nei frame OOS. Lo step deve essere una funzione pura del raw: si
        # tengono SOLO le colonne del 1_raw del run, tutto il resto si
        # ricalcola. Il 1_raw deve esserci e coprire il df: niente ripieghi.
        _raw_path = self.paths['run_dir'] / "1_raw.csv"
        _canary = {"label", "pivot_type_minmax", "volatility_regime", "lstm_score"}
        if _raw_path.exists():
            _raw_cols = set(pd.read_csv(_raw_path, nrows=0).columns)
            # Il timestamp puo' legittimamente vivere come DatetimeIndex invece
            # che come colonna (e' il percorso normale della pipeline; _save_csv
            # fa reset_index allo stesso modo): non e' una colonna mancante.
            _missing_raw = [c for c in _raw_cols
                            if c not in df.columns
                            and not (c == "timestamp"
                                     and isinstance(df.index, pd.DatetimeIndex))]
            if _missing_raw:
                raise ValueError(
                    f"❌ PURE-INPUT: l'input dello step features non contiene "
                    f"{len(_missing_raw)} colonne del 1_raw ({_missing_raw[:5]}): "
                    f"il frame riusato e' incompleto, non si ricostruisce sopra.")
            _extra = [c for c in df.columns if c not in _raw_cols]
            if _extra:
                print(f"🧹 PURE-INPUT: scarto {len(_extra)} colonne non-raw "
                      f"ereditate dal riuso della run-dir (ricalcolate da zero)")
                df = df[[c for c in df.columns if c in _raw_cols]].copy()
        elif _canary & set(df.columns):
            raise ValueError(
                "❌ PURE-INPUT: 1_raw.csv assente nella run-dir ma l'input dello "
                "step features porta colonne derivate "
                f"({sorted(_canary & set(df.columns))}): impossibile purificare "
                "senza lo schema del raw. Niente ripieghi silenziosi.")

        try:
            # Calcola via DataManager modulare
            df_features = self.dm.compute_features(df)
            
            # VALIDAZIONE RIGOROSA - Si ferma se fallisce
            self._validate_features(df_features)
            
            _dt_feat = (datetime.now() - _t0_feat).total_seconds()
            print(f"\n✅ Features calcolate  ({_dt_feat:.1f}s) — {len(df_features.columns)} colonne totali")
            
            # Salva in storage/runs/<TRAIN_ID>/data/2_features.csv
            self._save_csv(df_features, "2_features.csv")
            
            # Aggiorna registry e symlink
            self._update_registry("features")
            self._update_latest_symlink()
            
            # Copia a root gold_data.csv
            self._copy_to_root_csv("features")
            
            # Genera e salva manifest
            manifest = self._compute_manifest(df_features, "features")
            self._save_manifest(manifest, "features")
            
            return df_features
            
        except Exception as e:
            print(f"❌ Errore features: {e}")
            raise
    
    def _cleanup_duplicate_pivots(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Rimuove pivot duplicati (stesso bar con is_min=1 e is_max=1).
        Mantiene solo il pivot più forte secondo ATR distance.
        
        Args:
            df: DataFrame con labels
            
        Returns:
            DataFrame con pivot puliti
        """
        # Trova righe con entrambi min e max
        duplicates_mask = (df['is_min'] == 1) & (df['is_max'] == 1)
        n_duplicates = duplicates_mask.sum()
        
        if n_duplicates == 0:
            return df
        
        print(f"🧹 Cleanup: {n_duplicates} pivot duplicati trovati (stesso bar)")
        
        # Per ogni duplicato, mantieni solo il tipo più forte
        # Usa ATR distance se disponibile, altrimenti rimuovi entrambi
        df_clean = df.copy()
        
        for idx in df[duplicates_mask].index:
            # Rimuovi entrambi per sicurezza (collision irrisolvibile)
            df_clean.at[idx, 'is_min'] = 0
            df_clean.at[idx, 'is_max'] = 0
        
        print(f"   ✅ Rimossi {n_duplicates} pivot in collisione")
        
        return df_clean
    
    def _validate_labels(self, df: pd.DataFrame) -> None:
        """
        Validazione rigorosa labels generate.
        Solleva eccezione se validazione fallisce.
        
        Controlla:
        - Presenza is_min, is_max
        - Density minima (deve rilevare pivot sufficienti)
        - Qualità pivot (distanza minima tra pivot)
        """
        print(f"\n🔍 VALIDAZIONE LABELS:")
        
        # 1. Verifica presenza colonne
        required_labels = ['is_min', 'is_max']
        missing = [col for col in required_labels if col not in df.columns]
        if missing:
            raise ValueError(f"❌ Labels mancanti: {missing}")
        print(f"   ✅ Colonne labels presenti: {required_labels}")
        
        # 2. Conta pivot
        n_min = df['is_min'].sum()
        n_max = df['is_max'].sum()
        total_pivots = n_min + n_max
        
        if total_pivots == 0:
            raise ValueError(f"❌ Nessun pivot rilevato! Controllare parametri labelling.")
        
        print(f"   ✅ Pivot rilevati: MIN={n_min}, MAX={n_max}, TOT={total_pivots}")
        
        # 3. Verifica density minima (almeno 0.05% = 1 pivot ogni 2000 bar)
        density_pct = (total_pivots / len(df)) * 100
        min_density = 0.05  # 0.05%
        
        if density_pct < min_density:
            raise ValueError(
                f"❌ Density troppo bassa: {density_pct:.3f}% (minimo {min_density}%)\n"
                f"   Solo {total_pivots} pivot su {len(df)} bar.\n"
                f"   Suggerimento: ridurre window/threshold nei parametri labelling"
            )
        print(f"   ✅ Density OK: {density_pct:.3f}% (minimo {min_density}%)")
        
        # 4. Verifica distanza media pivot (non troppo ravvicinati)
        min_indices = df[df['is_min'] == 1].index.tolist()
        max_indices = df[df['is_max'] == 1].index.tolist()
        all_pivot_indices = sorted(min_indices + max_indices)
        
        if len(all_pivot_indices) > 1:
            # Usa posizioni numeriche invece di timestamp per evitare errori Timedelta
            pivot_positions = [df.index.get_loc(idx) for idx in all_pivot_indices]
            distances = [pivot_positions[i+1] - pivot_positions[i] 
                        for i in range(len(pivot_positions)-1)]
            avg_distance = sum(distances) / len(distances)
            min_distance = min(distances)
            
            # Distanza minima accettabile: almeno 1 bar (permissivo per test)
            # Idealmente >=5, ma l'algoritmo multiscale può generare pivot ravvicinati
            if min_distance < 1:
                raise ValueError(
                    f"❌ Pivot troppo ravvicinati: distanza minima={min_distance} bar\n"
                    f"   Minimo accettabile: 1 bar\n"
                    f"   Suggerimento: aumentare window nei parametri labelling"
                )
            
            if min_distance < 5:
                print(f"   ⚠️  Warning: Distanza minima pivot = {min_distance} bar (ideale >=5)")
            else:
                print(f"   ✅ Distanza pivot OK: avg={avg_distance:.1f} bar, min={min_distance} bar")
            
            # Summary per decisione
            if min_distance >= 1:
                print(f"   ✅ Distanza accettabile per test: avg={avg_distance:.1f} bar, min={min_distance} bar")
        
        # 5. Verifica alternanza min/max (non troppi consecutivi dello stesso tipo)
        prev_type = None
        consecutive_count = 0
        max_consecutive = 0
        
        for idx in all_pivot_indices:
            curr_type = 'min' if idx in min_indices else 'max'
            if curr_type == prev_type:
                consecutive_count += 1
                max_consecutive = max(max_consecutive, consecutive_count)
            else:
                consecutive_count = 1
            prev_type = curr_type
        
        # Warn se troppi consecutivi (non fail - può essere normale in trend forte)
        if max_consecutive > 3:
            print(f"   ⚠️  Warning: max {max_consecutive} pivot consecutivi dello stesso tipo (accettabile in trend)")
        else:
            print(f"   ✅ Alternanza pivot OK: max {max_consecutive} consecutivi")
        
        print(f"✅ VALIDAZIONE LABELS SUPERATA\n")

    def _validate_lstm_soft_label_targets(self, df: pd.DataFrame) -> None:
        """Fail-fast QC for the dense LSTM pivot timeline target.

        Hard requirements (requested):
        - % bars with pivot_within_N_soft > 0.1 must be 3%–10%
        - % bars with pivot_within_N_soft > 0.3 must be 1%–3%
        - true pivots (is_min/is_max) must remain "hundreds" (>=200)

        This runs AFTER hard pivot labeling validation and Gate A.
        """
        print("\n🔎 LSTM SOFT LABEL QC:")

        if 'pivot_within_N_soft' not in df.columns:
            raise ValueError("❌ Missing required column 'pivot_within_N_soft' (dense LSTM target)")
        if 'is_min' not in df.columns or 'is_max' not in df.columns:
            raise ValueError("❌ Missing is_min/is_max needed for soft label QC")

        s = pd.to_numeric(df['pivot_within_N_soft'], errors='coerce').fillna(0.0).astype(float)
        n = int(len(s))
        if n <= 0:
            raise ValueError("❌ Empty dataframe for soft label QC")

        # Stats
        s_min = float(np.min(s))
        s_max = float(np.max(s))
        s_mean = float(np.mean(s))
        s_std = float(np.std(s))

        pct_01 = float(np.mean(s > 0.1)) * 100.0
        pct_03 = float(np.mean(s > 0.3)) * 100.0
        pct_05 = float(np.mean(s > 0.5)) * 100.0

        # Non-binarity sanity (do not allow a trivial {0,1} target)
        uniq_nonzero = int(pd.Series(np.round(s[s > 0.0], 6)).nunique())

        n_pivots = int(df['is_min'].fillna(0).sum() + df['is_max'].fillna(0).sum())

        print(f"   pivot_within_N_soft: min={s_min:.6f} max={s_max:.6f} mean={s_mean:.6f} std={s_std:.6f}")
        print(f"   pivot_within_N_soft thresholds: %>0.1={pct_01:.3f}%  %>0.3={pct_03:.3f}%  %>0.5={pct_05:.3f}%")
        print(f"   pivot_within_N_soft unique(nonzero, rounded 1e-6): {uniq_nonzero}")
        print(f"   true pivots: {n_pivots} (is_min+is_max)")

        # Explainability: expected concentration depends on pivot density and the chosen soft shape.
        try:
            # Pivot density per bar (as a ratio, not percent)
            pivot_density_ratio = float(n_pivots) / float(max(n, 1))
            mt = ((self.config.get('models', {}) or {}).get('lstm_multitask', {}) or {})
            lookahead = int(mt.get('pivot_lookahead_bars', 30) or 30)
            within_mode = str(mt.get('pivot_within_mode', 'gaussian') or 'gaussian').strip().lower()
            tau = mt.get('pivot_within_tau_bars', None)
            tau = float(tau) if tau is not None else None

            def _k_for_threshold(thr: float) -> int:
                # k := max distance (in bars ahead) such that w(dist) > thr.
                thr = float(thr)
                if thr <= 0.0:
                    return int(max(1, lookahead))
                if within_mode in ('binary',):
                    return int(max(1, lookahead))
                if within_mode in ('linear', 'triangular', 'triangle'):
                    # w = 1 - (x/(L-1)), x=dist-1
                    # w>thr => dist < 1 + (1-thr)*(L-1)
                    L = int(max(1, lookahead))
                    return int(max(1, np.floor(1.0 + (1.0 - thr) * float(max(1, L - 1)))))
                if within_mode in ('exp', 'exponential'):
                    # w = exp(-x/tau), x=dist-1
                    _tau = tau if (tau is not None and tau > 0) else max(1.0, float(lookahead) / 4.0)
                    return int(max(1, np.floor(1.0 + _tau * float(np.log(1.0 / thr)))))
                # gaussian (default)
                _sigma = tau if (tau is not None and tau > 0) else max(1.0, float(lookahead) / 6.0)
                return int(max(1, np.floor(1.0 + _sigma * float(np.sqrt(2.0 * np.log(1.0 / thr))))))

            k03 = _k_for_threshold(0.3)
            k01 = _k_for_threshold(0.1)
            # Bernoulli approximation: P(next pivot within k bars) ~= 1-(1-p)^k
            exp03 = 100.0 * (1.0 - (1.0 - pivot_density_ratio) ** float(k03))
            exp01 = 100.0 * (1.0 - (1.0 - pivot_density_ratio) ** float(k01))
            print(f"   expected (approx): pivot_density={pivot_density_ratio*100:.3f}%  mode={within_mode} tau={tau} lookahead={lookahead}")
            print(f"   expected (approx): %>0.3~{exp03:.3f}% (k={k03})  %>0.1~{exp01:.3f}% (k={k01})")
        except Exception:
            pass

        # Configurable bounds.
        # Default is historically "fixed" (3–10 / 1–4), but that can false-fail when hard pivot density shifts.
        # Support an explicit auto mode that derives expected bounds from pivot density + (lookahead, mode, tau).
        try:
            qc_cfg = self.config.get('training', {}).get('pipeline', {}).get('lstm_soft_label_qc', {})
            if not isinstance(qc_cfg, dict):
                qc_cfg = {}
        except Exception:
            qc_cfg = {}

        from algorithm.labelling.soft_label_qc import resolve_soft_label_qc_bands

        # Pivot density per bar (ratio, not percent)
        pivot_density_ratio = float(n_pivots) / float(max(n, 1))
        mt = ((self.config.get('models', {}) or {}).get('lstm_multitask', {}) or {})
        lookahead = int(mt.get('pivot_lookahead_bars', 30) or 30)
        within_mode = str(mt.get('pivot_within_mode', 'gaussian') or 'gaussian').strip().lower()
        tau = mt.get('pivot_within_tau_bars', None)
        tau = float(tau) if tau is not None else None

        bands, bands_mode = resolve_soft_label_qc_bands(
            qc_cfg,
            pivot_density_ratio=pivot_density_ratio,
            lookahead_bars=lookahead,
            within_mode=within_mode,
            tau_bars=tau,
        )

        pct01_min = float(bands.pct01_min)
        pct01_max = float(bands.pct01_max)
        pct03_min = float(bands.pct03_min)
        pct03_max = float(bands.pct03_max)

        if bands_mode != 'fixed':
            try:
                print(
                    f"   qc_mode={bands_mode} => %>0.1 required {pct01_min:.3f}%–{pct01_max:.3f}%, %>0.3 required {pct03_min:.3f}%–{pct03_max:.3f}%"
                )
                if bands.exp01 is not None and bands.exp03 is not None:
                    print(
                        f"   expected (approx): %>0.1~{bands.exp01:.3f}% (k={bands.k01})  %>0.3~{bands.exp03:.3f}% (k={bands.k03})"
                    )
            except Exception:
                pass

        # Hard gates
        if not (pct01_min <= pct_01 <= pct01_max):
            raise RuntimeError(
                "❌ LABEL QUALITY CHECK FAILED: pivot_within_N_soft density out of range\n"
                f"   % bars with pivot_within_N_soft>0.1 = {pct_01:.3f}% (required {pct01_min:.1f}%–{pct01_max:.1f}%)"
            )
        if not (pct03_min <= pct_03 <= pct03_max):
            raise RuntimeError(
                "❌ LABEL QUALITY CHECK FAILED: pivot_within_N_soft concentration out of range\n"
                f"   % bars with pivot_within_N_soft>0.3 = {pct_03:.3f}% (required {pct03_min:.1f}%–{pct03_max:.1f}%)"
            )
        # Soglia FATALE solo per il degenere vero, avviso forte sotto il range di
        # riferimento. La vecchia soglia unica a 200 era un conteggio assoluto che
        # buttava via TUTTI gli artefatti del mese — 1_raw e 2_features inclusi, gia'
        # calcolati — per 16 pivot mancanti (MGC ott-2025: 184). Perdere il dato non
        # aiuta a capire: meglio produrlo e marcarlo.
        #
        # Il range e' misurato sui 13 run certificati, non scelto: 506 (minimo, ott-2025
        # su spot) -> 2118 (massimo, mag-2026), mediana 1248. Nessun run gold e' mai
        # sceso sotto 506, quindi 500 come soglia d'avviso e' l'inviluppo osservato e
        # 50 come soglia fatale isola solo il caso degenere. Per gold e' un NO-OP:
        # il suo minimo storico e' 2,5x sopra la vecchia soglia.
        _PIVOTS_FATAL, _PIVOTS_WARN = 50, 500
        if n_pivots < _PIVOTS_FATAL:
            raise RuntimeError(
                "❌ LABEL QUALITY CHECK FAILED: pivot count degenerate\n"
                f"   is_min+is_max = {n_pivots} (fatale sotto {_PIVOTS_FATAL})"
            )
        if n_pivots < _PIVOTS_WARN:
            print(
                f"   ⚠️  POCHI PIVOT: {n_pivots} (i 13 run certificati vanno da 506 a 2118). "
                f"Gli artefatti vengono prodotti lo stesso, ma questo mese ha meno segnale "
                f"di qualunque riferimento storico: valutarlo prima di usarlo per addestrare."
            )
        if uniq_nonzero <= 2:
            raise RuntimeError(
                "❌ LABEL QUALITY CHECK FAILED: pivot_within_N_soft looks binary/trivial\n"
                f"   unique non-zero values = {uniq_nonzero} (expected dense/continuous)"
            )

        print("   ✅ LSTM soft label QC PASS")

    def _generate_frozen_multiscale_labels(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Genera labels multiscala usando LabellingManager con pivots_sg_atr.
        
        NOTE: The old "freeze" label pack logic has been deprecated. This function now
        only returns the generated labels; persistence is handled run-scoped by Step 3.
        
        Returns:
            DataFrame con labels corretti
        """
        try:
            from algorithm.labelling.labelling_manager import LabellingManager
            
            print("   📊 Generazione labels con LabellingManager (pivots_sg_atr)...")
            labeler = LabellingManager(self.config)
            df_final = labeler.calculate_all_labels_and_sequences(df, force_relabel=True)
            
            # Verifica che i labels siano stati generati
            if 'is_min' not in df_final.columns or 'is_max' not in df_final.columns:
                raise ValueError("LabellingManager non ha generato colonne is_min/is_max")
            
            min_count = int(df_final['is_min'].sum())
            max_count = int(df_final['is_max'].sum())
            print(f"   ✅ Labels generati: {min_count} MIN + {max_count} MAX = {min_count+max_count} totali")

            # ✅ CRITICO: Genera target multitask per LSTM (pivot_within_N, pivot_direction_*, etc)
            print("   🎯 Generazione ML direction targets per LSTM multitask...")
            lookahead_bars = self.config.get('models.lstm_multitask.pivot_lookahead_bars', 30)
            pivot_within_mode = self.config.get('models.lstm_multitask.pivot_within_mode', 'exp')
            pivot_within_tau_bars = self.config.get('models.lstm_multitask.pivot_within_tau_bars', None)
            df_final = labeler.add_ml_direction_targets(
                df_final,
                lookahead_bars=lookahead_bars,
                add_soft_probs=False,  # V2.0: Binary direction
                pivot_within_mode=pivot_within_mode,
                pivot_within_tau_bars=pivot_within_tau_bars
            )
            
            # Verifica colonne target (V2.0: 3-head)
            required_cols = ['pivot_within_N', 'pivot_direction_binary']
            missing = [c for c in required_cols if c not in df_final.columns]
            if missing:
                raise ValueError(f"ML targets mancanti: {missing}")
            print(f"   ✅ ML targets V2.0 (binary direction) generati correttamente")
            
            n_pivots = min_count + max_count
            density = (n_pivots / len(df_final)) * 100
            print(f"   📊 Pivots: {min_count} min + {max_count} max = {n_pivots} totali")
            print(f"   📈 Density: {density:.3f}%")
            
            return df_final
            
        except ImportError as e:
            print(f"   ⚠️  Moduli labelling non trovati: {e}")
            raise
        except Exception as e:
            # Niente fallback silenzioso (2026-07-28): ripiegare su `compute_labels`
            # generava i target con un ALTRO algoritmo, il run veniva marcato
            # riuscito e a valle nessuno lo segnalava — si allenava su un problema
            # diverso da quello del riferimento. Verificato: il ramo non e' mai
            # scattato in nessun log presente. Un labeling che fallisce ferma il run.
            print(f"   ❌ Generazione multiscale fallita: {e}")
            raise

    def _write_labels_fingerprint(self) -> None:
        """Registra la configurazione con cui 3_labels.csv è stato prodotto.

        Serve al guard di invalidazione: alla corsa successiva il fingerprint viene
        confrontato con la configurazione corrente e, se differisce, le label vengono
        rigenerate invece di essere riusate. Senza questo file la cache non sa da quali
        parametri proviene, e un cambio di configurazione passa inosservato.
        """
        try:
            import hashlib as _hl
            lc = self.config.get('labelling', {}) or {}
            rel = {k: v for k, v in lc.items()
                   # DETERMINISMO (2026-08-17): il filtro isinstance escludeva blocchi
        # annidati (labelling.multiscale, liste come window_list): una loro
        # modifica non marcava stale le label. Ora l'impronta e' ricorsiva.
        if not k.startswith('_')}
            fp = _hl.sha256(json.dumps(rel, sort_keys=True, default=str).encode()).hexdigest()[:16]
            (self.paths['run_dir'] / '.labels_config_fingerprint').write_text(fp)
        except Exception as exc:
            print(f"   ⚠️  fingerprint labels non scritto: {exc}")


    def step_generate_labels(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Step 3: Genera labels min/max/pivot.
        
        Args:
            df: DataFrame con OHLCV + features
            
        Returns:
            DataFrame con labels aggiunte
        """
        if not self.enable_labels:
            if self.verbose:
                print("⏭️  Step LABELS skipped (disabled in config)")
            return df
        
        _t0_lbl = datetime.now()
        print(f"\n╔{'═'*62}╗")
        print(f"║  🏷️   STEP 3 — Generate Labels (Min/Max/Pivot){'':<16}║")
        print(f"╚{'═'*62}╝")
        
        try:
            # Fast resume: if this run folder already has 3_labels.csv, reuse it unless
            # the user explicitly requests a relabel.
            existing_labels_path = self.paths['run_dir'] / '3_labels.csv'
            # Guard (2026-07-23): stale-labels detection. If the upstream raw/features
            # frame was regenerated with a different row count (e.g. the SPY DST session
            # fix recovered the missing last trading hour), silently reusing the old
            # 3_labels.csv would discard the fix — labels must be derived from the SAME
            # bars the rest of the pipeline sees. Row-count mismatch → force relabel.
            _labels_stale = False
            if existing_labels_path.exists() and df is not None and len(df) > 0:
                try:
                    import csv as _csv
                    with open(existing_labels_path, newline='') as _lf:
                        _n_labels = sum(1 for _ in _lf) - 1
                    if _n_labels != len(df):
                        _labels_stale = True
                        print(
                            f"⚠️  3_labels.csv is STALE ({_n_labels} rows vs {len(df)} in the "
                            "current frame) → forcing relabel (fast-resume disabled)"
                        )
                except Exception:
                    _labels_stale = False

            # Guard (2026-07-27): invalidazione su CONFIGURAZIONE, non solo su righe.
            # Il controllo sopra rileva solo un conteggio righe diverso: con lo stesso
            # numero di barre ma parametri di labeling cambiati, la cache veniva riusata
            # e i nuovi parametri ignorati in silenzio. Misurato applicando i risultati
            # di uno sweep: 10 mesi su 10 con pivot IDENTICI prima e dopo, nonostante il
            # config portasse valori diversi — l'unico segnale era una riga di log.
            #
            # Rende anche CONGRUENTE il passo 3 con i passi 1 e 2, che con il loro flag
            # attivo riscrivono sempre il proprio artefatto. Una cache che ignora i propri
            # input non è una cache: è un risultato sbagliato che sembra giusto.
            _label_fp_path = self.paths['run_dir'] / '.labels_config_fingerprint'
            _label_fp = None
            try:
                import hashlib as _hl
                _lc = self.config.get('labelling', {}) or {}
                _rel = {k: v for k, v in _lc.items()
                        # DETERMINISMO (2026-08-17): il filtro isinstance escludeva blocchi
        # annidati (labelling.multiscale, liste come window_list): una loro
        # modifica non marcava stale le label. Ora l'impronta e' ricorsiva.
        if not k.startswith('_')}
                _label_fp = _hl.sha256(
                    json.dumps(_rel, sort_keys=True, default=str).encode()
                ).hexdigest()[:16]
            except Exception:
                _label_fp = None
            if _label_fp and existing_labels_path.exists():
                _prev = _label_fp_path.read_text().strip() if _label_fp_path.exists() else None
                if _prev != _label_fp:
                    _labels_stale = True
                    print(
                        f"⚠️  3_labels.csv è STALE: la configurazione di labeling è cambiata "
                        f"({_prev or 'nessun fingerprint'} → {_label_fp}) → rigenerazione forzata"
                    )

            # ── 2026-08-08: LE LABEL ESISTENTI NON SI RISCRIVONO IN FASE MODELLO ──
            # Difetto costato due notti. La fase modello (`sweep_labeling=False`) non
            # rifa' lo sweep, ma se il suo config porta parametri di labelling diversi
            # da quelli che hanno prodotto `3_labels.csv` il fingerprint risulta STALE
            # e le label venivano RIGENERATE in silenzio, con parametri peggiori.
            # Misurato: gold_mgc delta mediano 0,666 -> 0,423 su 14 mesi; btc 202608
            # con alternanza 0,756 invece di 1,000 mentre gli altri 13 restavano sani.
            # I modelli finivano allenati su label diverse da quelle validate dalla
            # sentinella, e nulla lo segnalava.
            #
            # Se le label ci sono e il config non le descrive, il difetto e' NEL
            # CONFIG: va corretto a monte, non aggirato riscrivendo i dati.
            # `--force-relabel` resta la via esplicita per rifarle apposta.
            if (
                existing_labels_path.exists()
                and _labels_stale
                and (not self.force_relabel)
                and (not bool(getattr(self, 'enable_sweep_labeling', False)))
            ):
                raise RuntimeError(
                    f"3_labels.csv esiste ma il config di labelling non lo descrive "
                    f"(fingerprint {_prev or 'assente'} -> {_label_fp}). "
                    "Siamo in FASE MODELLO (sweep_labeling=false): qui le label non si "
                    "riscrivono. Il config del run non e' coerente con le label gia' "
                    "prodotte e validate — si corregge il config, non si rigenerano i "
                    "dati. Per rifarle di proposito serve --force-relabel."
                )

            if (
                existing_labels_path.exists()
                and (not self.force_relabel)
                and (not _labels_stale)
                and (not bool(getattr(self, 'enable_sweep_labeling', False)))
            ):
                print(f"⚡ Reuse existing labels: {existing_labels_path}")
                df_labels = pd.read_csv(existing_labels_path, low_memory=False)
                if 'timestamp' in df_labels.columns:
                    df_labels['timestamp'] = pd.to_datetime(df_labels['timestamp'], errors='coerce', utc=True)
                # Always regenerate dense ML targets to keep them consistent with current config
                # (older runs may have different pivot_within_mode/tau or even degenerate binary soft targets).
                try:
                    from algorithm.labelling.labelling_manager import LabellingManager

                    labeler = LabellingManager(self.config)
                    lookahead_bars = int(self.config.get('models.lstm_multitask.pivot_lookahead_bars', 30) or 30)
                    pivot_within_mode = str(self.config.get('models.lstm_multitask.pivot_within_mode', 'exp') or 'exp')
                    pivot_within_tau_bars = self.config.get('models.lstm_multitask.pivot_within_tau_bars', None)
                    pivot_within_tau_bars = float(pivot_within_tau_bars) if pivot_within_tau_bars is not None else None
                    df_labels = labeler.add_ml_direction_targets(
                        df_labels,
                        lookahead_bars=lookahead_bars,
                        add_soft_probs=False,
                        pivot_within_mode=pivot_within_mode,
                        pivot_within_tau_bars=pivot_within_tau_bars,
                    )
                except Exception as e:
                    raise RuntimeError(f"Failed to derive ML targets from existing 3_labels.csv: {e}")

                df_labels = self._cleanup_duplicate_pivots(df_labels)
                self._validate_labels(df_labels)

                # ✅ Schema v2 enrichment (DERIVATIVO): ensure derived columns are present/up-to-date.
                try:
                    from algorithm.labelling.labels_enrichment_v2 import add_labels_schema_v2_columns
                    cfg_dict = None
                    try:
                        if hasattr(self.config, 'get_config'):
                            cfg_dict = self.config.get_config()
                    except Exception:
                        cfg_dict = None
                    df_labels = add_labels_schema_v2_columns(df_labels, config=cfg_dict, overwrite=True)
                except Exception as _enrich_err:
                    print(f"⚠️  Labels schema v2 enrichment skipped: {_enrich_err}")

                # ✅ Soft-target QC (hard fail)
                self._validate_lstm_soft_label_targets(df_labels)

                n_min = int(df_labels['is_min'].fillna(0).sum())
                n_max = int(df_labels['is_max'].fillna(0).sum())
                density = float((n_min + n_max) / max(len(df_labels), 1) * 100.0)
                print(f"\n✅ Labels riusati (da 3_labels.csv)")
                print(f"   MIN {n_min:>5}  |  MAX {n_max:>5}  |  density {density:.3f}%")

                # Persist (keeps run_dir consistent for downstream steps)
                self._archive_legacy_run_file("2_labels.csv", note="migrated to 3_labels.csv")
                self._save_csv(df_labels, "3_labels.csv")
                self._write_labels_fingerprint()
                self._update_registry("labels")
                self._update_latest_symlink()
                self._copy_to_root_csv("labels")
                manifest = self._compute_manifest(df_labels, "labels")
                manifest['labels_stats'] = {
                    'n_min': int(n_min),
                    'n_max': int(n_max),
                    'density_pct': float(density),
                }
                self._save_manifest(manifest, "labels")

                return df_labels

            labelling_cfg = self.config.get('labelling', {})
            # SE SWEEP LABELING ABILITATO: usa sweep invece di generazione standard
            if self.enable_sweep_labeling:
                print("🔍 SWEEP LABELING ABILITATO - Ottimizzazione parametri...")
                print(f"   Mode: {self.sweep_labeling_mode}")
                
                # 2026-08-08 — RIMOSSA la scrittura del `gold_data.csv` di ROOT.
                # Ogni mese ci riversava il proprio dataframe prima di sweepare. Con
                # la ricostruzione parallela (12 mesi insieme, due asset) dodici
                # processi scrivevano LO STESSO file a turno: uno stato condiviso fra
                # processi che non ha proprietario. Nessuno lo rilegge — lo sweep
                # prende `run_dir/2_features.csv`, e da oggi e' l'unico ingresso
                # ammesso (errore duro se manca). Restava solo il rischio: un
                # componente che leggesse quel file otterrebbe i dati di un mese a
                # caso, o di un altro asset.
                #
                # Esegui sweep che genererà labels ottimizzati
                sweep_result = self._run_labeling_sweep(mode=self.sweep_labeling_mode)
                
                # Check se sweep ha completato (ritorna 'best_score' se successo, 'error' se fallito)
                if 'error' in sweep_result or 'best_score' not in sweep_result:
                    # 2026-08-06 — ERA UN FALLBACK SILENZIOSO: «uso generazione standard»
                    # significava proseguire coi parametri gia' nel config, cioe' i PICK
                    # CONGELATI DI UNA PASSATA PRECEDENTE. Osservato su gold_mgc 202512:
                    # lo sweep fallisce (nessuna delle 12 config regge sul mese intero),
                    # il training prosegue, e il mese esce etichettato con i pick del
                    # 2026-08-05 — metro vecchio, alternanza spenta — mentre gli altri 13
                    # usano il metro nuovo. Un mese su quattordici con un criterio
                    # diverso, e l'unica traccia era una riga di log.
                    #
                    # Lo sweep e' ACCESO di proposito nella fase dati: se fallisce, il
                    # mese NON e' etichettabile e la pipeline si ferma. Chi vuole le
                    # label senza sweep spegne `sweep_labeling` e lo dichiara nel config.
                    raise RuntimeError(
                        "label sweep FALLITO e `sweep_labeling` e' attivo: "
                        f"{sweep_result.get('error', 'nessun best_score restituito')}. "
                        "Non ricado sulla generazione standard: userebbe i pick congelati "
                        "di una passata precedente, producendo un mese etichettato con un "
                        "criterio diverso dagli altri senza che nulla lo segnali. "
                        "Se il mese non e' etichettabile con questa griglia, va esteso il "
                        "range dello sweep — non aggirato il cancello."
                    )
                else:
                    # Config applicato, ora genera labels con parametri ottimizzati
                    print(f"✅ Sweep completato con score {sweep_result['best_score']:.2f}")
                    print("🔄 Generazione labels con parametri ottimizzati...")
                    
                    # Ricarica config dal file (sweep ha già applicato i parametri)
                    self.config.config = self.config._load_config()
                    
                    # Ricrea DataManager con config aggiornato
                    self.dm = GoldDataManager(self.config, verbose=self.verbose)
                    
                    # Genera labels con nuovi parametri
                    df_labels = self.dm.compute_labels(df, force_relabel=True)
            else:
                # Generazione standard (multiscale o standard)
                print("ℹ️  Sweep labeling disabilitato - uso generazione standard")
                multiscale_enabled = bool((labelling_cfg.get('multiscale', {}) or {}).get('enabled', False))
                if multiscale_enabled:
                    print("🔄 Generazione labels MULTISCALA...")
                    df_labels = self._generate_frozen_multiscale_labels(df)
                else:
                    print("📊 Generazione labels standard...")
                    df_labels = self.dm.compute_labels(df, force_relabel=True)
            
            # ── CANCELLO DI COERENZA SWEEP ↔ PRODUZIONE (2026-08-08) ──────────
            # IL cancello che mancava. Tre giri di correzioni al labelling (5, 7 e
            # 8 agosto) hanno avuto la stessa causa: lo sweep sceglieva misurando
            # una ricetta, la produzione ne eseguiva un'altra. Il 5 agosto la
            # divergenza fu perfino DIAGNOSTICATA e corretta a meta' (acceso
            # `strict_alternation` nei template dei run, ma lo sweep continuava a
            # leggere il config root): stesso difetto, ribaltato, per tre giorni.
            #
            # Sta QUI, dopo il ramo con sweep e quello senza, perche' e' il punto in
            # cui i due convergono: cosi' misura l'esito qualunque labeller sia stato
            # usato — compreso `dm.compute_labels`, che gira da bytecode senza
            # sorgente e non e' ispezionabile. Ed e' PRIMA della pulizia dei
            # duplicati, per confrontare esattamente cio' che lo sweep ha misurato.
            _prev = getattr(self, '_label_sweep_expected_pivots', None)
            if _prev is not None:
                _pm = int(pd.to_numeric(df_labels.get('is_min', 0), errors='coerce').fillna(0).sum())
                _px = int(pd.to_numeric(df_labels.get('is_max', 0), errors='coerce').fillna(0).sum())
                _prodotti = _pm + _px
                if int(_prev) != _prodotti:
                    raise RuntimeError(
                        f"COERENZA SWEEP↔PRODUZIONE VIOLATA: lo sweep ha promosso una "
                        f"configurazione prevedendo {int(_prev)} pivot sul mese intero, "
                        f"la produzione ne ha generati {_prodotti} "
                        f"({_prodotti - int(_prev):+d}). Chi sceglie e chi esegue stanno "
                        f"leggendo configurazioni diverse, oppure usano due labeller "
                        f"diversi: e' il difetto del 5-8 agosto (`strict_alternation` dal "
                        f"config root invece che dal run). Il run si ferma: le label "
                        f"prodotte non sono quelle scelte.")
                print(f"   ✅ coerenza sweep↔produzione: {_prodotti} pivot, esattamente "
                      f"quelli previsti dallo sweep")

            # POST-PROCESSING: Rimuovi pivot duplicati (stesso bar)
            df_labels = self._cleanup_duplicate_pivots(df_labels)
            
            # VALIDAZIONE RIGOROSA - Si ferma se fallisce
            self._validate_labels(df_labels)

            # ✅ Schema v2 enrichment (DERIVATIVO): aggiunge solo colonne target categoriali
            # senza toccare la logica pivot (min/max, swing, ATR, reversal_strength, profit_potential).
            try:
                from algorithm.labelling.labels_enrichment_v2 import add_labels_schema_v2_columns
                cfg_dict = None
                try:
                    if hasattr(self.config, 'get_config'):
                        cfg_dict = self.config.get_config()
                except Exception:
                    cfg_dict = None
                # Always overwrite: these columns are purely-derivative and should reflect current thresholds/formulas.
                df_labels = add_labels_schema_v2_columns(df_labels, config=cfg_dict, overwrite=True)
            except Exception as _enrich_err:
                print(f"⚠️  Labels schema v2 enrichment skipped: {_enrich_err}")

            # ✅ Gate A (Label QC) — optional hard gate before freezing/saving
            gate_a_result = None
            gate_enabled = False
            gate_strict = False
            try:
                cfg_dict = None
                try:
                    if hasattr(self.config, 'get_config'):
                        cfg_dict = self.config.get_config()
                except Exception:
                    cfg_dict = None

                lab_root = ((cfg_dict or {}).get('labelling') or {})
                gate_cfg = (lab_root.get('gate_a') or {})
                if not gate_cfg:
                    gate_cfg = ((lab_root.get('multiscale') or {}).get('gate_a') or {})
                gate_enabled = bool(gate_cfg.get('enabled', False))
                gate_strict = bool(gate_cfg.get('strict', True))
                if gate_enabled:
                    from algorithm.labelling.gate_a import gate_a

                    print("\n🔒 GATE A — Label QC (enabled)")
                    result = gate_a(
                        df_labels,
                        horizon=int(gate_cfg.get('horizon', 60)),
                        density_lo=float(gate_cfg.get('density_lo', 0.8)),
                        density_hi=float(gate_cfg.get('density_hi', 1.2)),
                        strong_min_rate=float(gate_cfg.get('strong_min_rate', 0.70)),
                        max_same_direction_run=int(gate_cfg.get('max_same_direction_run', 4)),
                    )
                    gate_a_result = {
                        'ok': bool(result.ok),
                        'details': dict(result.details),
                    }

                    print(f"   Pivot density: {result.details.get('pivot_density_pct', float('nan')):.3f}%   (pass={result.details.get('PASS_density')})")
                    print(f"   Strong pivots ok_rate: {result.details.get('strong_pivots_ok_rate', float('nan')):.3f}   (pass={result.details.get('PASS_strong_move_rate')})")
                    print(f"   Max same-direction run: {result.details.get('max_same_direction_pivot_run', 'n/a')}   (pass={result.details.get('PASS_run_length')})")
                    print("   RESULT:", "✅ PASS" if result.ok else "❌ FAIL")

                    if (not result.ok) and gate_strict:
                        raise RuntimeError("Gate A failed (strict=true). Aborting before saving/freezing labels.")
            except Exception as _gate_err:
                if gate_enabled and gate_strict:
                    raise
                print(f"⚠️  Gate A skipped/soft-failed: {_gate_err}")

            # ✅ New: Dense soft-target QC (hard fail)
            # NOTE: does not touch policy/sweeps/threshold logic; only validates labels.
            self._validate_lstm_soft_label_targets(df_labels)
            
            n_min = df_labels['is_min'].sum()
            n_max = df_labels['is_max'].sum()
            density = (n_min + n_max) / len(df_labels) * 100
            
            _dt_lbl = (datetime.now() - _t0_lbl).total_seconds()
            print(f"\n✅ Labels generati  ({_dt_lbl:.1f}s)")
            print(f"   MIN {int(n_min):>5}  |  MAX {int(n_max):>5}  |  density {density:.3f}%")

            # Se stiamo riusando una cartella train_* vecchia, può esistere ancora 2_labels.csv.
            # Archivialo per evitare confusione: lo standard v2.0 è 3_labels.csv.
            self._archive_legacy_run_file("2_labels.csv", note="migrated to 3_labels.csv")
            
            # Salva in storage/runs/<TRAIN_ID>/3_labels.csv (NOTA: attualmente non usiamo /data/)
            self._save_csv(df_labels, "3_labels.csv")
            self._write_labels_fingerprint()
            
            # Aggiorna registry e symlink
            self._update_registry("labels")
            self._update_latest_symlink()
            
            # Copia a root gold_data.csv
            self._copy_to_root_csv("labels")
            
            # Genera e salva manifest
            manifest = self._compute_manifest(df_labels, "labels")
            manifest['labels_stats'] = {
                'n_min': int(n_min),
                'n_max': int(n_max),
                'density_pct': float(density)
            }
            if gate_a_result is not None:
                manifest['labels_gate_a'] = gate_a_result
            self._save_manifest(manifest, "labels")
            
            return df_labels
            
        except Exception as e:
            print(f"❌ Errore labels: {e}")
            raise
    
    def _validate_lstm_predictions(self, df: pd.DataFrame, require_signal: bool = True) -> None:
        """
        Validazione rigorosa predictions LSTM.
        Solleva eccezione se validazione fallisce.
        
        Controlla:
        - Presenza colonne LSTM minime
        - Range valori (confidence 0-1, signal -1/0/1)
        - Coverage (almeno 80% righe con pivot/conf)
        """
        print(f"\n🔍 VALIDAZIONE LSTM PREDICTIONS:")
        
        # 1. Verifica presenza colonne
        required_cols = ['lstm_pivot_prob', 'lstm_confidence_weight']
        if require_signal:
            required_cols.append('signal')
        missing = [col for col in required_cols if col not in df.columns]
        if missing:
            raise ValueError(f"❌ Colonne LSTM mancanti: {missing}")
        print(f"   ✅ Colonne LSTM presenti: {required_cols}")
        
        # 2. Verifica coverage (almeno 80% righe non-NaN)
        for col in required_cols:
            valid_count = df[col].notna().sum()
            coverage_pct = (valid_count / len(df)) * 100
            
            if coverage_pct < 80:
                raise ValueError(
                    f"❌ Coverage LSTM insufficiente per {col}: {coverage_pct:.1f}% (minimo 80%)"
                )
        print(f"   ✅ Coverage OK: >80% righe con predictions")
        
        # 3. Verifica range lstm_pivot_prob (0-1)
        pivot_valid = df['lstm_pivot_prob'].dropna()
        if (pivot_valid < 0).any() or (pivot_valid > 1).any():
            raise ValueError(
                f"❌ lstm_pivot_prob fuori range [0,1]: "
                f"min={pivot_valid.min():.3f}, max={pivot_valid.max():.3f}"
            )
        print(f"   ✅ lstm_pivot_prob range OK: [{pivot_valid.min():.3f}, {pivot_valid.max():.3f}]")

        # 4. Verifica range lstm_confidence_weight (0-1)
        conf_valid = df['lstm_confidence_weight'].dropna()
        if (conf_valid < 0).any() or (conf_valid > 1).any():
            raise ValueError(
                f"❌ lstm_confidence_weight fuori range [0,1]: "
                f"min={conf_valid.min():.3f}, max={conf_valid.max():.3f}"
            )
        print(f"   ✅ lstm_confidence_weight range OK: [{conf_valid.min():.3f}, {conf_valid.max():.3f}]")

        # 5. Sanity: evita output degeneri (collasso LSTM)
        # Pivot prob e confidence non devono essere quasi-costanti.
        # Nota: conf può essere derivata da pivot_prob, quindi controlliamo entrambe con soglie "pratiche".
        pivot_std = float(pivot_valid.std()) if len(pivot_valid) else float('nan')
        pivot_span = float(pivot_valid.max() - pivot_valid.min()) if len(pivot_valid) else 0.0
        conf_std = float(conf_valid.std()) if len(conf_valid) else float('nan')
        conf_span = float(conf_valid.max() - conf_valid.min()) if len(conf_valid) else 0.0

        if len(pivot_valid) > 0:
            if (not np.isfinite(pivot_std)) or (pivot_std < 5e-3) or (pivot_span < 2e-2):
                raise ValueError(
                    "❌ LSTM degenerate: lstm_pivot_prob quasi-costante "
                    f"(min={pivot_valid.min():.4f}, max={pivot_valid.max():.4f}, "
                    f"std={pivot_std:.6f}, span={pivot_span:.6f}). "
                    "Probabile collasso/bug labels/scaler."
                )

        if len(conf_valid) > 0:
            if (not np.isfinite(conf_std)) or (conf_std < 5e-3) or (conf_span < 2e-2):
                raise ValueError(
                    "❌ LSTM degenerate: lstm_confidence_weight quasi-costante "
                    f"(min={conf_valid.min():.4f}, max={conf_valid.max():.4f}, "
                    f"std={conf_std:.6f}, span={conf_span:.6f})."
                )

        # 6. Sanity: direction head non deve essere one-sided (MIN=0 o MAX=0)
        # IMPORTANT for schema-v3 dual head:
        # - lstm_direction_pred is a *conditional* MIN/MAX (never NONE), so it can look one-sided even when
        #   the effective post-threshold events are balanced.
        # Prefer the post-schema direction if available, and evaluate on events only when possible.
        dir_col = 'lstm_direction_pred_effective' if 'lstm_direction_pred_effective' in df.columns else 'lstm_direction_pred'
        if dir_col in df.columns:
            dir_num = pd.to_numeric(df[dir_col], errors='coerce')
            if 'is_event' in df.columns:
                try:
                    ev_mask = pd.to_numeric(df['is_event'], errors='coerce').fillna(0).astype(int) == 1
                    dir_num = dir_num.where(ev_mask, other=np.nan)
                except Exception:
                    pass
            dir_valid = dir_num.dropna()
            if len(dir_valid) > 0:
                dir_int = dir_valid.astype(int)
                n_min = int((dir_int == 1).sum())
                n_max = int((dir_int == 2).sum())
                n_total_minmax = n_min + n_max

                # Require a minimum number of MIN/MAX samples before enforcing balance.
                # With sparse pivots (common in v3 labels), small counts can be one-sided by chance.
                min_balance_samples = 200
                try:
                    mt_cfg = (self.config.get('models', {}) or {}).get('lstm_multitask', {}) or {}
                    min_balance_samples = int(mt_cfg.get('min_direction_balance_samples', 200) or 200)
                except Exception:
                    min_balance_samples = 200

                # Only enforce if we actually have MIN/MAX predictions (ignore NONE/0 rows)
                if n_total_minmax > 0:
                    if (n_min == 0) or (n_max == 0):
                        if n_total_minmax >= min_balance_samples:
                            # If downstream policy/sweep/backtest steps are enabled, one-sided direction makes the run unusable.
                            # Otherwise, keep going so we still persist 4_lstm_predictions/events + diagnostics for debugging.
                            downstream_enabled = bool(getattr(self, 'enable_sweep_signals', False) or getattr(self, 'enable_generate_signals', False) or getattr(self, 'enable_backtest', False))
                            if bool(getattr(self, 'fail_fast', True)) and downstream_enabled:
                                raise ValueError(
                                    f"❌ LSTM degenerate: direction one-sided (col={dir_col}, MIN={n_min}, MAX={n_max}, total={n_total_minmax}). "
                                    f"Sweep/signals impossibili."
                                )
                            print(
                                f"   ⚠️  Direction one-sided (col={dir_col}, MIN={n_min}, MAX={n_max}, total={n_total_minmax}); continuing because downstream steps are disabled (or fail_fast=False)."
                            )
                        else:
                            print(
                                f"   ⚠️  Direction appears one-sided (col={dir_col}, MIN={n_min}, MAX={n_max}, total={n_total_minmax}) "
                                f"but below min_balance_samples={min_balance_samples}; not failing."
                            )
                    # Enforce imbalance only when we have enough samples to make it meaningful.
                    if n_total_minmax >= 1000:
                        min_frac = min(n_min, n_max) / max(1, n_total_minmax)
                        if min_frac < 0.01:
                            downstream_enabled = bool(getattr(self, 'enable_sweep_signals', False) or getattr(self, 'enable_generate_signals', False) or getattr(self, 'enable_backtest', False))
                            if bool(getattr(self, 'fail_fast', True)) and downstream_enabled:
                                raise ValueError(
                                    f"❌ LSTM degenerate: direction sbilanciata (MIN={n_min}, MAX={n_max}, min_frac={min_frac:.3f})."
                                )
                            print(
                                f"   ⚠️  Direction extremely imbalanced (MIN={n_min}, MAX={n_max}, min_frac={min_frac:.3f}); continuing because downstream steps are disabled (or fail_fast=False)."
                            )
        
        if require_signal:
            # 7. Verifica signal valori (-1, 0, 1)
            signal_valid = df['signal'].dropna()
            unique_signals = signal_valid.unique()
            if not set(unique_signals).issubset({-1, 0, 1}):
                raise ValueError(
                    f"❌ signal valori invalidi: {unique_signals}\n"
                    f"   Attesi solo: -1 (SELL), 0 (NEUTRAL), 1 (BUY)"
                )
            print(f"   ✅ signal valori OK: {sorted(unique_signals)}")
        
        print(f"✅ VALIDAZIONE LSTM PREDICTIONS SUPERATA\n")

    def _run_timeline_sniper_acceptance_checks(self, df: pd.DataFrame) -> None:
        """Mandatory post-run acceptance checks for the high-density timeline sniper mode.

        This is stricter than _validate_lstm_predictions(): it enforces density + basic quality
        invariants so we do not silently ship a sparse/dead dataset.
        """
        try:
            cfg = self.config.get('training.pipeline.timeline_sniper_acceptance', {}) or {}
        except Exception:
            cfg = {}
        enabled = bool(cfg.get('enabled', False))
        if not enabled:
            return

        blocking = bool(cfg.get('blocking', True))

        # Skip hard acceptance checks on short smoke datasets.
        try:
            min_span_days = float(cfg.get('min_span_days', 0) or 0)
        except Exception:
            min_span_days = 0.0
        if min_span_days > 0 and 'timestamp' in df.columns:
            try:
                ts = pd.to_datetime(df['timestamp'], errors='coerce', utc=True)
                span_days = float((ts.max() - ts.min()).total_seconds() / 86400.0) if ts.notna().any() else 0.0
                if 0.0 < span_days < min_span_days:
                    if self.verbose:
                        print(
                            f"⏭️  Timeline-sniper acceptance skipped (span_days={span_days:.1f} < min_span_days={min_span_days:.1f})"
                        )
                    return
            except Exception:
                pass

        min_signals = int(cfg.get('min_signals_predictions', 1500) or 1500)
        min_events_thr = int(cfg.get('min_events_thresholded', 1000) or 1000)
        # R&D default: keep gate enabled but relax sep threshold to 0.095.
        min_side_frac = float(cfg.get('min_side_frac', 0.05) or 0.05)
        min_sep = float(cfg.get('min_prob_separation', 0.095) or 0.095)
        strict_min_sep = 0.10
        within_col = str(cfg.get('within_col', 'pivot_within_N_binary') or 'pivot_within_N_binary')
        within_thr = cfg.get('within_threshold', None)
        try:
            within_thr = float(within_thr) if within_thr is not None else None
        except Exception:
            within_thr = None

        if df is None or len(df) == 0:
            raise RuntimeError("Timeline-sniper acceptance failed: empty predictions dataframe")

        if 'signal' not in df.columns:
            raise RuntimeError("Timeline-sniper acceptance failed: missing 'signal' column")
        if 'lstm_pivot_prob' not in df.columns:
            raise RuntimeError("Timeline-sniper acceptance failed: missing 'lstm_pivot_prob' column")

        s = pd.to_numeric(df['signal'], errors='coerce').fillna(0).astype(int)
        n_sig = int((s != 0).sum())
        if n_sig <= 0:
            raise RuntimeError("Timeline-sniper acceptance failed: no non-zero signals")

        n_buy = int((s == 1).sum())
        n_sell = int((s == -1).sum())
        buy_frac = float(n_buy / max(1, n_sig))
        sell_frac = float(n_sell / max(1, n_sig))

        # Event-thresholded artifact check (prefer the file if present)
        n_events_thresholded = None
        try:
            ev_path = self.run_dir / '4_lstm_events_thresholded.csv'
            if ev_path.exists():
                df_ev = pd.read_csv(str(ev_path), low_memory=False)
                n_events_thresholded = int(len(df_ev))
        except Exception:
            n_events_thresholded = None
        if n_events_thresholded is None:
            n_events_thresholded = n_sig

        # Pivot-prob separation by within-N label
        within = None
        if within_col in df.columns:
            within = pd.to_numeric(df[within_col], errors='coerce')
        elif 'pivot_within_N_binary' in df.columns:
            within = pd.to_numeric(df['pivot_within_N_binary'], errors='coerce')
        elif 'pivot_within_N' in df.columns:
            within = (pd.to_numeric(df['pivot_within_N'], errors='coerce') > 0.5).astype(float)

        if within is None:
            raise RuntimeError(
                f"Timeline-sniper acceptance failed: missing within-N label column '{within_col}' "
                "(and no fallback pivot_within_N[_binary])"
            )

        pp = pd.to_numeric(df['lstm_pivot_prob'], errors='coerce')
        mask = pp.notna() & within.notna()
        thr = float(within_thr) if within_thr is not None else 0.5
        pp1 = pp[mask & (within > thr)]
        pp0 = pp[mask & (within <= thr)]
        if len(pp1) < 100 or len(pp0) < 100:
            raise RuntimeError(
                "Timeline-sniper acceptance failed: insufficient samples for separation check "
                f"(within1={len(pp1)}, within0={len(pp0)})"
            )
        sep = float(pp1.mean() - pp0.mean())
        pass_relaxed = bool(sep >= min_sep)
        pass_strict = bool(sep >= strict_min_sep)

        # Hard criteria
        errors = []
        if n_sig < min_signals:
            errors.append(f"signals_in_predictions={n_sig} < {min_signals}")
        if n_events_thresholded < min_events_thr:
            errors.append(f"events_thresholded={n_events_thresholded} < {min_events_thr}")
        if buy_frac < min_side_frac or sell_frac < min_side_frac:
            errors.append(
                f"BUY/SELL imbalance (buy_frac={buy_frac:.3f}, sell_frac={sell_frac:.3f}) < {min_side_frac:.2f}"
            )
        if sep < min_sep:
            errors.append(f"pivot_prob_separation={sep:.4f} < {min_sep:.3f}")

        pass_label = (
            f"PASS strict sep({strict_min_sep:.2f})" if (not errors and pass_strict)
            else ("PASS with relaxed sep" if not errors else "FAIL")
        )

        # Persist acceptance metrics for debugging/scorecard comparisons
        try:
            from pathlib import Path
            import json

            out_dir = Path(self.run_dir) / 'scorecard'
            out_dir.mkdir(exist_ok=True)
            payload = {
                'enabled': True,
                'min_signals_predictions': min_signals,
                'min_events_thresholded': min_events_thr,
                'min_side_frac': min_side_frac,
                'min_prob_separation': min_sep,
                'strict_min_prob_separation': strict_min_sep,
                'within_col': within_col,
                'within_threshold': within_thr,
                'observed': {
                    'signals_in_predictions': n_sig,
                    'events_thresholded': n_events_thresholded,
                    'n_buy': n_buy,
                    'n_sell': n_sell,
                    'buy_frac': buy_frac,
                    'sell_frac': sell_frac,
                    'pivot_prob_separation': sep,
                    'within_thr_effective': thr,
                    'within1_n': int(len(pp1)),
                    'within0_n': int(len(pp0)),
                },
                'status': 'FAIL' if errors else 'PASS',
                'pass_relaxed': bool(not errors and pass_relaxed),
                'pass_strict': bool(not errors and pass_strict),
                'pass_label': pass_label,
                'errors': errors,
            }
            (out_dir / 'timeline_sniper_acceptance.json').write_text(
                json.dumps(payload, indent=2, sort_keys=True), encoding='utf-8'
            )
        except Exception:
            pass

        # Always report which separation regime passed.
        # If blocking=false, treat this as a WARNING gate (still saved to JSON), not a hard error.
        borderline = False
        try:
            sig_ratio = float(n_sig) / float(max(1, min_signals))
            ev_ratio = float(n_events_thresholded) / float(max(1, min_events_thr))
            # Borderline = only density-related misses and within ~10% of targets.
            density_errors = [e for e in errors if e.startswith('signals_in_predictions=') or e.startswith('events_thresholded=')]
            non_density_errors = [e for e in errors if e not in density_errors]
            borderline = (not blocking) and bool(errors) and (not non_density_errors) and (sig_ratio >= 0.90) and (ev_ratio >= 0.90)
        except Exception:
            borderline = False

        if not errors:
            status_msg = f"✅ Timeline-sniper acceptance PASSED ({pass_label})"
        else:
            if blocking:
                status_msg = "❌ Timeline-sniper acceptance FAILED"
            else:
                status_msg = "⚠️  Timeline-sniper acceptance BELOW TARGET" + (" (borderline)" if borderline else "")
        print(
            f"{status_msg}: signals={n_sig}, events_thresholded={n_events_thresholded}, "
            f"buy_frac={buy_frac:.3f}, sell_frac={sell_frac:.3f}, "
            f"sep={sep:.4f} (min={min_sep:.3f}, strict={strict_min_sep:.2f})"
        )

        if errors:
            hint = (
                "Tip: per completare la pipeline (nightly/debug) usa --skip-timeline-sniper-acceptance. "
                "Per validare con label dense/soft prova: --timeline-sniper-within-col pivot_within_N_soft "
                "(opzionale: --timeline-sniper-within-threshold 0.5)."
            )
            msg = "Timeline-sniper acceptance FAILED: " + "; ".join(errors) + f"\n   {hint}"

            if blocking:
                raise RuntimeError(msg)

            print(f"⚠️  {msg}")
            return

    def _run_lstm_edge_analysis(self, df_timeline: pd.DataFrame, df_events: pd.DataFrame) -> None:
        """
        Run integrated edge analysis on LSTM predictions (STEP 2 of upgrade).
        
        Computes forward returns and signed edge at multiple horizons for both
        timeline and events, saves results to standard output directories.
        
        Args:
            df_timeline: Full timeline DataFrame (4_lstm_predictions.csv)
            df_events: Events DataFrame (4_lstm_events.csv)
        """
        try:
            from algorithm.lstm.edge_analyzer import LSTMEdgeAnalyzer, verify_direction_mapping
            from algorithm.lstm.scorecard import ScorecardGenerator
        except ImportError as e:
            if self.verbose:
                print(f"   ⚠️  Edge analysis modules not available: {e}")
            return
        
        print("\n" + "─"*60)
        print("📊 LSTM Edge Analysis (Integrated)")
        print("─"*60)
        
        # Create output directories
        edge_timeline_dir = self.run_dir / "lstm_edge_analysis_timeline"
        edge_events_dir = self.run_dir / "lstm_edge_analysis_events"
        scorecard_dir = self.run_dir / "scorecard"
        
        edge_timeline_dir.mkdir(exist_ok=True)
        edge_events_dir.mkdir(exist_ok=True)
        scorecard_dir.mkdir(exist_ok=True)

        try:
            action_mode = str((self.config.get('lstm_signal_detection', {}) or {}).get('action_mode', 'label') or 'label')
        except Exception:
            action_mode = 'label'
        
        # STEP 1: Verify direction mapping
        print("\n🔍 Step 1: Verifying direction → signal mapping...")
        verification = verify_direction_mapping(df_timeline, output_dir=str(scorecard_dir), action_mode=action_mode)
        
        if verification['status'] == 'FAIL':
            print(f"   ❌ Direction mapping verification FAILED:")
            for issue in verification['issues']:
                print(f"      - {issue}")
        elif verification['status'] == 'PASS':
            print(f"   ✅ Direction mapping verified correctly")
        else:
            print(f"   ⏭️  Direction mapping verification skipped: {verification.get('issues', [])}")
        
        # STEP 2: Timeline edge analysis
        print("\n📈 Step 2: Analyzing edge on full timeline...")
        analyzer = LSTMEdgeAnalyzer(horizons=[10, 60, 120, 240])
        
        timeline_results = analyzer.analyze_timeline(
            df=df_timeline,
            close_col='close',
            direction_pred_col='direction_dual_pred',
            action_mode=action_mode,
            output_dir=str(edge_timeline_dir)
        )
        
        if 'overall_metrics' in timeline_results:
            print(f"   ✅ Timeline analysis complete ({len(timeline_results['overall_metrics'])} horizons)")
            for metric in timeline_results['overall_metrics']:
                print(f"      H={metric['horizon']:3d}: mean_fwd_ret={metric['mean_fwd_return']:7.4f}, hit_rate={metric['hit_rate']:.3f}")
        
        # STEP 3: Events edge analysis
        print("\n🎯 Step 3: Analyzing edge on events...")
        events_results = analyzer.analyze_events(
            df=df_events,
            close_col='close',
            signal_col='signal',
            direction_pred_col='direction_dual_pred',
            output_dir=str(edge_events_dir)
        )
        
        if 'signal_metrics' in events_results:
            print(f"   ✅ Events analysis complete ({events_results['n_events']} events)")
            for metric in events_results['signal_metrics']:
                sig_name = 'BUY' if metric['signal'] == 1 else 'SELL'
                print(f"      H={metric['horizon']:3d} {sig_name:4s}: signed_edge={metric['mean_signed_edge']:7.4f}, hit_rate={metric['hit_rate']:.3f}")
        
        # STEP 4: Generate cost-aware metrics
        if 'signal_metrics' in events_results:
            cost_pct = self.config.get('training.pipeline.costs.per_trade_pct', 0.0164)
            cost_aware = analyzer.compute_cost_aware_metrics(
                events_results['signal_metrics'],
                cost_per_trade_pct=cost_pct
            )
            
            # Save cost-aware metrics
            import json
            with open(edge_events_dir / 'cost_aware_metrics.json', 'w') as f:
                json.dump(cost_aware, f, indent=2)
            
            print(f"\n💰 Cost-aware metrics (per_trade={cost_pct}%):")
            for metric in cost_aware['cost_aware_metrics']:
                sig_name = 'BUY' if metric['signal'] == 1 else 'SELL'
                print(f"      H={metric['horizon']:3d} {sig_name:4s}: gross={metric['gross_edge']:7.4f}, net={metric['net_edge']:7.4f}")
        
        # STEP 5: Generate scorecard
        print("\n📋 Step 5: Generating run scorecard...")
        try:
            scorecard_gen = ScorecardGenerator(cost_per_trade_pct=cost_pct)
            scorecard = scorecard_gen.generate(
                run_id=self.train_id,
                predictions_csv=str(self.run_dir / "4_lstm_predictions.csv"),
                events_csv=str(self.run_dir / "4_lstm_events.csv"),
                edge_analysis_dir=str(edge_events_dir),
                config=self.config.config if hasattr(self.config, 'config') else {},
                output_dir=str(scorecard_dir)
            )
            
            print(f"   ✅ Scorecard generated: {scorecard.run_id}")
            print(f"      Events: {scorecard.n_events} (BUY:{scorecard.event_signal_balance.get('BUY', 0)}, SELL:{scorecard.event_signal_balance.get('SELL', 0)})")
            print(f"      Elite: {'YES ⭐' if scorecard.is_elite else 'NO'}")
            print(f"      Net edge @ H=120: {scorecard.net_edge_by_horizon.get(120, float('nan')):.4f}")
        except Exception as e:
            print(f"   ⚠️  Scorecard generation failed: {e}")
            if self.verbose:
                import traceback
                traceback.print_exc()
        
        print(f"\n✅ Edge analysis complete. Results saved to:")
        print(f"   - Timeline: {edge_timeline_dir}")
        print(f"   - Events: {edge_events_dir}")
        print(f"   - Scorecard: {scorecard_dir}")

    def _run_direction_diagnostics(self, df_predictions: pd.DataFrame) -> None:
        """
        Run comprehensive direction diagnostics on labels→targets→outputs alignment.
        
        Implements DirectionDiagnostics end-to-end requirements:
        - Labels analysis from 3_labels.csv
        - Targets analysis (if available)
        - Outputs analysis from predictions
        - Validation gates (buy_frac>=0.05, sell_frac>=0.05, buy>sell > 5%)
        - Feature schema validation
        - Outputs sampling (200-500 rows)
        
        Args:
            df_predictions: Full predictions DataFrame (4_lstm_predictions.csv)
        """
        try:
            from algorithm.lstm.direction_diagnostics import (
                run_full_diagnostics,
                save_comprehensive_report,
            )
        except ImportError as e:
            if self.verbose:
                print(f"   ⚠️  Direction diagnostics module not available: {e}")
            return
        
        print("\n" + "─"*60)
        print("🔍 Direction Diagnostics (End-to-End)")
        print("─"*60)
        
        # Create output directory
        diagnostics_dir = self.run_dir / "direction_diagnostics"
        diagnostics_dir.mkdir(exist_ok=True)
        
        # Load labels if available
        df_labels = None
        labels_path = self.run_dir / "3_labels.csv"
        if labels_path.exists():
            try:
                df_labels = pd.read_csv(labels_path, low_memory=False)
                print(f"   📊 Loaded labels from: {labels_path}")
            except Exception as e:
                print(f"   ⚠️  Could not load labels: {e}")
        
        # Determine action_mode from config
        try:
            lstm_signal_cfg = self.config.get('lstm_signal_detection', {})
            action_mode = str(lstm_signal_cfg.get('action_mode', 'contrarian'))
        except Exception:
            action_mode = 'contrarian'
        
        print(f"   Action mode: {action_mode}")
        
        # Run diagnostics
        try:
            report = run_full_diagnostics(df_predictions, action_mode=action_mode)
            
            # Save comprehensive report with all required outputs
            saved_files = save_comprehensive_report(
                report,
                str(diagnostics_dir),
                df_predictions=df_predictions,
                df_labels=df_labels,
                training_feature_cols=None,  # Could be extracted from model metadata if needed
            )
            
            print(f"\n   📁 Saved {len(saved_files)} diagnostic files:")
            for name, path in saved_files.items():
                print(f"      - {name}: {Path(path).name}")
            
            # Validation gates
            print(f"\n   🚦 Validation Gates:")
            
            outputs = report.get('outputs', {})
            signals = report.get('signals', {})
            
            # Gate 1: buy_frac >= 0.05 and sell_frac >= 0.05
            buy_frac = signals.get('buy_frac', 0)
            sell_frac = signals.get('sell_frac', 0)
            gate1_pass = buy_frac >= 0.05 and sell_frac >= 0.05
            print(f"      Balance gate: buy_frac={buy_frac:.4f}, sell_frac={sell_frac:.4f} {'✅' if gate1_pass else '❌'}")
            
            # Gate 2: buy > sell percentage > 5% (overall)
            buy_gt_sell_pct = outputs.get('buy_gt_sell_pct', 0)
            gate2_pass = buy_gt_sell_pct > 5.0
            print(f"      Separation gate: buy>sell={buy_gt_sell_pct:.2f}% {'✅' if gate2_pass else '❌'}")
            
            # Gate 3: pivot_prob_separation >= 0.095
            gate3_pass = False
            if 'pivot_prob_separation' in report:
                sep = report['pivot_prob_separation']
                gate3_pass = sep['fraction_above_0095'] >= 0.5
                print(f"      Pivot separation: fraction>=0.095: {100*sep['fraction_above_0095']:.1f}% (@ 0.10: {100*sep['fraction_above_0100']:.1f}%) {'✅' if gate3_pass else '❌'}")
            
            # Overall status
            all_gates_pass = gate1_pass and gate2_pass
            if 'pivot_prob_separation' in report:
                all_gates_pass = all_gates_pass and gate3_pass
            if all_gates_pass:
                print(f"      Overall: ✅ PASS")
            else:
                print(f"      Overall: ❌ FAIL")
                
                # Log issues
                issues = report.get('issues', [])
                if issues:
                    print(f"\n   ⚠️  Issues found:")
                    for issue in issues[:5]:
                        print(f"      - {issue}")
            
        except Exception as e:
            print(f"   ❌ Direction diagnostics failed: {e}")
            if self.verbose:
                import traceback
                traceback.print_exc()
        
        print("─"*60)

    def step_train_lstm(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Step 4: Training LSTM on prepared dataset.
        
        Args:
            df: DataFrame with features and pivot labels
            
        Returns:
            DataFrame unchanged (LSTM saves model separately)
        """
        if not self.enable_lstm:
            if self.verbose:
                print("⏭️  Step LSTM TRAINING skipped (disabled in config)")
            return df
        
        print(f"\n╔{'═'*62}╗")
        print(f"║  🧠  STEP 4 — LSTM Training{'':<36}║")
        print(f"╚{'═'*62}╝")
        
        # Rimuovi scaler/model vecchi se incompatibili con nuove features
        # (supporta naming legacy e naming corrente)
        run_model_dir = Path(self.paths['run_model_dir'])
        run_checkpoint_dir = run_model_dir / 'checkpoints'
        lstm_scaler_paths = [
            run_model_dir / "lstm_model_scaler.pkl",
            run_model_dir / "lstm_scaler.pkl",
        ]
        lstm_metadata_paths = [
            run_model_dir / "lstm_model_metadata.pkl",
            run_model_dir / "lstm_metadata.pkl",
            run_checkpoint_dir / "best_metadata.pkl",
        ]
        lstm_model_paths = [
            run_model_dir / "lstm_model.keras",
            run_checkpoint_dir / "best.keras",
        ]
        
        # ALWAYS reset scaler to ensure it matches current feature set
        # (Feature names/order can change between runs even if count is same)
        print(f"🔄 Forcing fresh LSTM scaler fit with current feature set...")
        
        # Reset in-memory scaler
        if hasattr(self.dm, 'lstm_model') and self.dm.lstm_model is not None:
            if hasattr(self.dm.lstm_model, 'scaler'):
                self.dm.lstm_model.scaler = None
        
        # Delete saved scalers/metadata to force refit
        for p in lstm_scaler_paths:
            if p.exists():
                p.unlink()
                print(f"   ✅ Deleted old scaler: {p}")
        for p in lstm_metadata_paths:
            if p.exists():
                p.unlink()
                print(f"   ✅ Deleted old metadata: {p}")
        
        # Also delete model/checkpoint since they depend on scaler features
        for p in lstm_model_paths:
            if p.exists():
                p.unlink()
                print(f"   ✅ Deleted old model: {p}")
        
        print(f"   ✅ Ready for training with {len([c for c in df.columns if not c.startswith(('pivot_', 'is_min', 'is_max', 'label_', 'sequence_', 'gbm_', 'lstm_'))])} base features")
        
        try:
            self._maybe_force_cpu_for_tf()

            artifact_base = (run_model_dir / 'lstm_model').resolve()
            checkpoint_path = (run_checkpoint_dir / 'best.keras').resolve()
            self.config.set('models.lstm.artifact_base_path', str(artifact_base), save=False)
            self.config.set('models.lstm.model_path', str((run_model_dir / 'lstm_model.keras').resolve()), save=False)
            self.config.set('models.lstm.checkpoint.path', str(checkpoint_path), save=False)
            self.config.set('models.lstm.checkpoint.final_model_path', str((run_model_dir / 'lstm_model.keras').resolve()), save=False)
            self.config.set('models.lstm.checkpoint.sync_standard_artifacts', False, save=False)
            
            # ✅ Force reload LSTM modules to ensure latest code is used (no cached old versions)
            import sys
            for mod_name in list(sys.modules.keys()):
                if 'lstm_orchestrator' in mod_name or 'lstm_model' in mod_name or 'train_lstm' in mod_name:
                    del sys.modules[mod_name]
            
            # Usa modulo algorithm/lstm/train_lstm.py ufficiale
            from algorithm.lstm.train_lstm import train_lstm_from_df

            # Use self.train_id as the SSOT for the run directory — the pipeline has
            # already resolved the correct train_id (from active_train_id or end_date).
            # resolve_run_paths_from_config only reads active_train_id and would fail
            # when use_end_date=true derives a different run dir.
            resolved_paths = resolve_run_paths(self.train_id)

            run_labeled_path = resolved_paths['labels_csv']
            train_df = pd.read_csv(run_labeled_path, low_memory=False)
            used_source = str(run_labeled_path)
            if self.verbose:
                print(f"[TRAIN] Using labels: {run_labeled_path}")

            if self.verbose:
                try:
                    mn = int(pd.to_numeric(train_df.get('is_min'), errors='coerce').fillna(0).sum()) if 'is_min' in train_df.columns else None
                    mx = int(pd.to_numeric(train_df.get('is_max'), errors='coerce').fillna(0).sum()) if 'is_max' in train_df.columns else None
                    if mn is not None and mx is not None:
                        print(f"   📍 Pivot labels source={used_source} | MIN={mn} MAX={mx} TOT={mn+mx}")
                    else:
                        print(f"   📍 Pivot labels source={used_source}")
                except Exception:
                    print(f"   📍 Pivot labels source={used_source}")

            
            # ✅ Training CSV hygiene:
            # - For schema-v2, we may drop legacy one-hot / old target columns.
            # - For schema-v3, DO NOT drop `pivot_direction` because it is used to derive
            #   official dual-head targets (direction_buy / direction_sell).
            try:
                mt_cfg = (self.config.get('models', {}) or {}).get('lstm_multitask', {}) or {}
                mt_schema = str(mt_cfg.get('schema_version', mt_cfg.get('schema', 'v2')) or 'v2').strip().lower()
            except Exception:
                mt_schema = 'v2'

            if mt_schema in ('v3', 'schema_v3', 'labels_v2', 'labels_schema_v2'):
                old_target_cols = ['pivot_direction_0', 'pivot_direction_1', 'pivot_direction_2', 'pivot_type_minmax']
            else:
                old_target_cols = ['pivot_direction', 'pivot_direction_0', 'pivot_direction_1', 'pivot_direction_2', 'pivot_type_minmax']

            df_clean = train_df.drop(columns=[c for c in old_target_cols if c in train_df.columns], errors='ignore')

            # Train LSTM directly from the in-memory DataFrame to avoid expensive
            # CSV serialization (175k×100+ cols can be slow and interrupt-prone).
            result = train_lstm_from_df(
                df=df_clean,
                config_manager=self.config,
                verbose=self.verbose
            )
            
            if result.get('success'):
                print(f"✅ LSTM training completato!")
                print(f"   Train samples: {result.get('train_samples', 'N/A')}")
                print(f"   Val samples: {result.get('val_samples', 'N/A')}")
                print(f"   Epochs run: {result.get('epochs_run', 'N/A')}")
                print(f"   Features used: {result.get('features_count', 'N/A')}")
                print(f"💾 Model saved")

                # SSOT: always pick the newest artifact produced within this train_id/run
                # and promote it into run_dir/model/.
                try:
                    latest = self._find_latest_lstm_model_keras_in_run()
                    promoted = self._promote_lstm_artifacts_to_run_model_dir(latest) if latest else None
                    if promoted is None and latest is None:
                        raise FileNotFoundError(
                            f"LSTM training completed but no run-scoped artifacts were found under {self.paths['run_dir']}"
                        )
                except Exception as e_export:
                    print(f"   ⚠️  LSTM promote/export failed: {e_export}")
                return df
            else:
                error = result.get('error', 'Unknown error')
                print(f"❌ Training fallito: {error}")
                raise RuntimeError(f"LSTM training failed: {error}")
                
        except Exception as e:
            print(f"❌ Errore durante LSTM training: {e}")
            import traceback
            traceback.print_exc()
            # Rilancia per far fallire pipeline
            raise
        
    def step_generate_lstm_predictions(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Step 4B: Genera predictions LSTM.
        
        Args:
            df: DataFrame con labels
            
        Returns:
            DataFrame con LSTM predictions
        """
        if not self.enable_lstm_predictions:
            if self.verbose:
                print("⏭️  Step LSTM PREDICTIONS skipped (disabled in config)")
            return df
        
        # Run-scoped SSOT: inference always runs on this train_id's labeled dataset.
        infer_df = df
        labels_path = self.paths['run_dir'] / '3_labels.csv'
        if labels_path.exists():
            if self.verbose:
                print(f"📦 Using run-local labels for LSTM inference: {labels_path}")
            infer_df = pd.read_csv(labels_path, low_memory=False)
        else:
            # If strict_run_artifacts is enabled, refuse to infer on ad-hoc/global datasets.
            try:
                pipeline_cfg = (self.config.get('training', {}) or {}).get('pipeline', {}) or {}
                strict_run_artifacts = bool(pipeline_cfg.get('strict_run_artifacts', False))
            except Exception:
                strict_run_artifacts = False
            if strict_run_artifacts:
                raise FileNotFoundError(
                    f"Missing run-local labels for inference: {labels_path}. "
                    "Re-enable training.pipeline.generate_labels and rerun."
                )

        # Ensure timestamp is parsed for downstream schema helpers
        if 'timestamp' in infer_df.columns:
            try:
                infer_df['timestamp'] = pd.to_datetime(infer_df['timestamp'], utc=True)
            except Exception:
                pass

        def _lstm_target_mode() -> str:
            try:
                lstm_cfg = (self.config.get('models', {}) or {}).get('lstm', {}) or {}
            except Exception:
                lstm_cfg = {}
            mode = str(lstm_cfg.get('target_mode', 'legacy') or 'legacy').strip().lower()
            return mode

        # Drop training-only columns before inference (safe even if not present)
        drop_training_prefixes = ('pivot_', 'label_', 'sequence_', 'soft_weight_')
        drop_training_exact = {
            'is_min', 'is_max',
            'pivot_label', 'next_min_label', 'next_max_label',
        }
        infer_df = infer_df.drop(
            columns=[
                c for c in infer_df.columns
                if c in drop_training_exact or c.startswith(drop_training_prefixes)
            ],
            errors='ignore'
        )

        # Resolve model for this train_id/run (SSOT is run_dir/model/ promoted from newest trial).
        resolved_model_keras, resolved_model_base, resolved_sidecars = self._resolve_lstm_model_for_this_run()
        if self.verbose:
            try:
                print(f"   🔎 LSTM model resolved for inference: {resolved_model_keras}")
            except Exception:
                pass

        def _resolve_full_base_df(df_state: pd.DataFrame, df_infer: pd.DataFrame) -> pd.DataFrame:
            """Pick a base DataFrame suitable for exporting FULL 4_lstm_predictions.csv.

            If the pipeline accidentally loaded an events-only state (e.g. 4_lstm_events.csv),
            `df_state` can be ~1k rows while inference runs on ~175k rows.
            Merging onto that small base collapses the output CSV, which then destroys
            trade counts and can even create inf PF in sweeps.

            Priority:
              1) Use df_state if it looks full-length
              2) Else load 3_labels.csv from run_dir (preferred full base)
              3) Else fall back to df_infer (full length but may miss label columns)
            """
            import pandas as pd

            try:
                n_infer = int(len(df_infer)) if df_infer is not None else 0
            except Exception:
                n_infer = 0

            try:
                n_state = int(len(df_state)) if df_state is not None else 0
            except Exception:
                n_state = 0

            # If state is reasonably close in size to inference DF, keep it.
            if n_state > 0 and (n_infer == 0 or n_state >= int(0.90 * n_infer)):
                return df_state

            # Try to restore a full base from labels.
            try:
                labels_path = self.paths['run_dir'] / '3_labels.csv'
                if labels_path.exists():
                    base = pd.read_csv(labels_path, low_memory=False)
                    if 'timestamp' in base.columns:
                        try:
                            base['timestamp'] = pd.to_datetime(base['timestamp'], utc=True)
                        except Exception:
                            pass
                    if len(base) > 0:
                        if self.verbose:
                            print(f"   🧩 Base full-length restored from {labels_path} ({len(base)} rows)")
                        return base
            except Exception:
                pass

            # Fall back to inference DF (full length, minimal columns).
            if self.verbose and n_state > 0 and n_infer > 0 and n_state < int(0.90 * n_infer):
                print(f"   ⚠️  Detected partial state ({n_state} rows) vs inference ({n_infer}); using inference DF as base")
            return df_infer

        def _ensure_pivot_event_cols(df_in: pd.DataFrame) -> pd.DataFrame:
            """Ensure v4_pivot_event required columns exist for sweeps.

            In some pipeline modes we may not have label-derived pivot columns available
            (e.g., inference from reduced state). In that case, derive:
              - pivot_direction_binary: 0=BUY (MIN), 1=SELL (MAX)
              - pivot_score: fallback from lstm_pivot_prob
            """
            import pandas as pd
            import numpy as np

            if df_in is None or len(df_in) == 0:
                return df_in

            df_fix = df_in

            # Standardize pivot_score (single definition across IS + OOS/live):
            # pivot_score := clip(lstm_pivot_prob, [0,1]).
            try:
                from algorithm.utils.pivot_score import standardize_pivot_score

                df_fix = standardize_pivot_score(df_fix, overwrite=True)
            except Exception:
                if 'pivot_score' not in df_fix.columns:
                    df_fix['pivot_score'] = np.zeros(len(df_fix), dtype=float)

            # Direction: 0=BUY (MIN pivot), 1=SELL (MAX pivot)
            # Many historical artifacts contain the column but it's entirely NaN; treat that as missing.
            need_dir = False
            if 'pivot_direction_binary' not in df_fix.columns:
                need_dir = True
            else:
                try:
                    pdb0 = pd.to_numeric(df_fix['pivot_direction_binary'], errors='coerce')
                    # If mostly missing, derive deterministically.
                    if pdb0.isna().mean() >= 0.80:
                        need_dir = True
                except Exception:
                    need_dir = True

            if need_dir:
                dir_bin = None

                # Prefer using the already-built discrete signal direction if available.
                # signal: +1 BUY, -1 SELL.
                if 'signal' in df_fix.columns:
                    s = pd.to_numeric(df_fix['signal'], errors='coerce')
                    # Map BUY(+1)->0, SELL(-1)->1
                    dir_bin = np.where(s == 1, 0, np.where(s == -1, 1, np.nan)).astype(float)

                if 'lstm_type_minmax_pred' in df_fix.columns:
                    # 0=MIN, 1=MAX
                    t = pd.to_numeric(df_fix['lstm_type_minmax_pred'], errors='coerce')
                    if dir_bin is None or (np.isfinite(dir_bin).sum() == 0):
                        dir_bin = np.where(t == 0, 0, np.where(t == 1, 1, np.nan))
                elif 'lstm_direction_pred' in df_fix.columns:
                    # 1=MIN, 2=MAX
                    d = pd.to_numeric(df_fix['lstm_direction_pred'], errors='coerce')
                    if dir_bin is None or (np.isfinite(dir_bin).sum() == 0):
                        dir_bin = np.where(d == 1, 0, np.where(d == 2, 1, np.nan))
                elif 'lstm_dir_prob_1' in df_fix.columns and 'lstm_dir_prob_2' in df_fix.columns:
                    # MIN vs MAX probability
                    p_min = pd.to_numeric(df_fix['lstm_dir_prob_1'], errors='coerce').fillna(0.0).to_numpy(dtype=float)
                    p_max = pd.to_numeric(df_fix['lstm_dir_prob_2'], errors='coerce').fillna(0.0).to_numpy(dtype=float)
                    if dir_bin is None or (np.isfinite(dir_bin).sum() == 0):
                        dir_bin = np.where(p_max > p_min, 1, 0).astype(float)
                else:
                    if dir_bin is None:
                        dir_bin = np.full(len(df_fix), np.nan)

                try:
                    out = pd.Series(dir_bin, index=df_fix.index)
                    out = pd.to_numeric(out, errors='coerce')
                    # If still missing, default to BUY (0) to match policy fallback semantics.
                    out = out.fillna(0.0).round()
                    df_fix['pivot_direction_binary'] = out.astype('Int64')
                except Exception:
                    df_fix['pivot_direction_binary'] = np.where(np.isfinite(dir_bin), dir_bin, 0.0)

            return df_fix

        # Check se predictions esistono già (riuso SOLO se sono più recenti del modello)
        pred_csv_name = "4_lstm_predictions.csv"
        pred_csv = self.paths['run_dir'] / pred_csv_name
        model_path = resolved_model_keras
        model_sidecars = resolved_sidecars

        def _preds_are_fresh() -> bool:
            if not pred_csv.exists():
                return False
            existing = [p for p in model_sidecars if p.exists()]
            if not existing:
                # No model available to compare; best effort reuse.
                return True
            newest_model_mtime = max(p.stat().st_mtime for p in existing)
            return pred_csv.stat().st_mtime >= newest_model_mtime

        if pred_csv.exists() and _preds_are_fresh():
            print(f"\n⏭️  LSTM Predictions già esistenti e aggiornate: {pred_csv}")
            print(f"   Carico dal CSV invece di rigenerare...")
            try:
                df_pred = pd.read_csv(pred_csv, low_memory=False)
                if 'timestamp' in df_pred.columns:
                    df_pred['timestamp'] = pd.to_datetime(df_pred['timestamp'], utc=True)
                print(f"   ✅ Caricati {len(df_pred)} predictions da CSV")

                # Guard: a previously-collapsed predictions CSV (e.g. loaded from events-only state)
                # can have ~1k rows instead of full length. Never reuse it.
                try:
                    n_infer = int(len(infer_df)) if infer_df is not None else 0
                    if n_infer > 0 and int(len(df_pred)) < int(0.90 * n_infer):
                        print(f"   ♻️  Cached predictions look PARTIAL ({len(df_pred)} rows vs infer {n_infer}); rigenero...")
                        raise RuntimeError("Cached predictions partial-length")
                except RuntimeError:
                    raise
                except Exception:
                    pass

                # If cached predictions predate schema-v3 exports, force regeneration once.
                required_schema_v3_cols = ['pivot_quality_tier_pred', 'pivot_time_bucket_pred', 'direction_class_pred']
                if any(c not in df_pred.columns for c in required_schema_v3_cols):
                    print("   ♻️  Cached predictions missing tier/bucket columns; rigenero per abilitarli...")
                    raise RuntimeError("Cached predictions missing schema-v3 tier/time columns")

                # If schema-v3 is active, ensure cached confidence computation matches current semantics.
                # Older cached files used abs(p-0.5)*2 which effectively adds an unintended extra pivot_prob threshold.
                try:
                    mt_cfg = (self.config.get('models', {}) or {}).get('lstm_multitask', {}) or {}
                    schema_ver = str(mt_cfg.get('schema_version', mt_cfg.get('schema', 'v2')) or 'v2').lower()
                except Exception:
                    schema_ver = 'v2'

                if schema_ver in ('v3', 'schema_v3', 'labels_v2', 'labels_schema_v2'):
                    try:
                        pp = pd.to_numeric(df_pred.get('lstm_pivot_prob'), errors='coerce')
                        cf = pd.to_numeric(df_pred.get('lstm_confidence_weight'), errors='coerce')
                        if pp is not None and cf is not None:
                            diff = (pp - cf).abs()
                            mad = float(diff.dropna().mean()) if diff is not None else 0.0
                            # Heuristic: schema-v3 confidence should be close to pivot_prob.
                            if mad > 0.25:
                                print(f"   ♻️  Cached predictions have stale schema-v3 confidence (mean|p-conf|={mad:.3f}); rigenero...")
                                raise RuntimeError("Cached predictions stale schema-v3 confidence")
                    except RuntimeError:
                        raise
                    except Exception:
                        pass

                # Ensure schema v2 columns exist even when reusing cached predictions.
                if 'signal' not in df_pred.columns:
                    df_pred = self._apply_lstm_signal_schema(df_pred)

                # Always validate reused predictions (fail-fast on degenerate cached artifacts).
                self._validate_lstm_predictions(df_pred, require_signal=True)

                # Re-save main CSV as CUMULATIVE (prev_step cols + LSTM cols)
                signal_schema_cols = [
                    'signal', 'signal_source', 'event_type',
                    'prev_signal', 'bars_since_prev_signal', 'minutes_since_prev_signal',
                    'price_at_prev_signal', 'price_delta_from_prev_signal', 'prev_signal_strength',
                    'normalized_move_from_prev_signal',
                    'lstm_direction', 'lstm_timing_offset',
                ]
                # If df is events-only, do NOT collapse the export.
                base_for_export = _resolve_full_base_df(df, df_pred)
                df_full = self._merge_cumulative_by_timestamp(
                    base_for_export,
                    df_pred,
                    overwrite_prefixes=('lstm_',),
                    overwrite_cols=signal_schema_cols,
                )

                # Ensure pivot-event columns exist even when reusing cached predictions.
                df_full = _ensure_pivot_event_cols(df_full)

                self._save_csv(df_full, "4_lstm_predictions.csv")
                self._update_registry("lstm_predictions")

                # Export: events-only view (legacy alias)
                try:
                    s = pd.to_numeric(df_full.get('signal'), errors='coerce').fillna(0)
                    df_events = df_full[s != 0].copy()
                    self._save_csv(df_events, "4_lstm_events.csv")
                    if self.verbose:
                        print(f"   💾 Salvato: 4_lstm_events.csv ({len(df_events)} events)")

                    # Always persist the thresholded events artifact (even when threshold sweep is disabled).
                    # This keeps v4_pivot_event sweeps consistent and enables acceptance checks.
                    try:
                        # Ensure event_score column is populated from lstm_event_score so that
                        # downstream signal extraction filters can rank events by quality.
                        if 'event_score' not in df_events.columns and 'lstm_event_score' in df_events.columns:
                            df_thr = df_events.copy()
                            df_thr['event_score'] = df_thr['lstm_event_score']
                        else:
                            df_thr = df_events
                        self._save_csv(df_thr, "4_lstm_events_thresholded.csv")
                        if self.verbose:
                            print(f"   💾 Salvato: 4_lstm_events_thresholded.csv ({len(df_thr)} events)")
                    except Exception as e:
                        print(f"   ⚠️  Export 4_lstm_events_thresholded.csv fallito: {e}")
                except Exception as e:
                    print(f"   ⚠️  Export 4_lstm_events.csv fallito: {e}")

                # Mandatory acceptance checks (high-density mode)
                self._run_timeline_sniper_acceptance_checks(df_full)

                return df_full
            except Exception as e:
                print(f"   ⚠️  Errore caricamento: {e}. Rigenero...")
        elif pred_csv.exists():
            print(f"\n♻️  LSTM Predictions cache trovate ma non aggiornate rispetto al modello: {pred_csv}")
            print(f"   Rigenero predictions per allinearle al modello corrente...")
        
        print(f"\n╔{'═'*62}╗")
        print(f"║  🔮  STEP 4B — Generate LSTM Predictions{'':<25}║")
        print(f"╚{'═'*62}╝")
        
        try:
            self._maybe_force_cpu_for_tf()
            from algorithm.lstm.lstm_model import LSTMGoldPredictor
            
            # Carica modello trainato
            lstm = LSTMGoldPredictor(self.config, verbose=self.verbose)
            model_path = resolved_model_keras

            if self.verbose:
                try:
                    src_scaler = resolved_model_base.parent / f"{resolved_model_base.name}_scaler.pkl"
                    src_meta = resolved_model_base.parent / f"{resolved_model_base.name}_metadata.pkl"
                    print(f"   🧠 Using LSTM artifact: {model_path}")
                    print(f"      scaler: {src_scaler} ({'OK' if src_scaler.exists() else 'MISSING'})")
                    print(f"      meta  : {src_meta} ({'OK' if src_meta.exists() else 'MISSING'})")
                except Exception:
                    pass

            if not model_path.exists():
                raise FileNotFoundError(
                    f"Model LSTM non trovato: {model_path}. Esegui prima train_lstm=true"
                )

            ok = lstm.load_model(str(resolved_model_base))
            if not ok:
                raise RuntimeError(
                    "LSTM load_model() fallito (metadata/scaler/feature_columns mancanti). "
                    "Re-train LSTM per rigenerare artifacts run-scoped in storage/runs/<train_id>/model/."
                )

            # Cache calibrated thresholds (if present) for downstream event schema.
            try:
                self._lstm_calibrated_thresholds = dict(getattr(lstm, 'calibrated_thresholds', None) or {})
            except Exception:
                self._lstm_calibrated_thresholds = {}
            
            # ✅ Genera predictions usando predict_dataframe con TUTTI i 4 heads
            # Questo risolve il problema: direction-head ora viene salvato nel CSV
            lstm_preds = lstm.predict_dataframe(infer_df, return_all_heads=True)
            
            # Aggiungi colonne al DataFrame originale
            df_pred = infer_df.copy()
            
            if isinstance(lstm_preds, dict):
                # Multi-head model: support both legacy 4-head and V2.0 3-head outputs
                df_pred['lstm_pivot_prob'] = lstm_preds['pivot_within_N']

                if 'pivot_direction' in lstm_preds:
                    # Legacy 4-head
                    df_pred['lstm_direction_pred'] = lstm_preds['pivot_direction']  # 0=NONE, 1=MIN, 2=MAX
                    df_pred['lstm_dir_prob_0'] = lstm_preds['pivot_direction_probs'][:, 0]  # NONE probability
                    df_pred['lstm_dir_prob_1'] = lstm_preds['pivot_direction_probs'][:, 1]  # MIN probability
                    df_pred['lstm_dir_prob_2'] = lstm_preds['pivot_direction_probs'][:, 2]  # MAX probability

                    # Optional heads (may be absent in schema-v3 derived outputs)
                    if 'pivot_type_minmax' in lstm_preds:
                        df_pred['lstm_type_minmax_pred'] = lstm_preds['pivot_type_minmax']  # 0=MIN, 1=MAX
                    else:
                        df_pred['lstm_type_minmax_pred'] = np.full(len(df_pred), np.nan)

                    if 'pivot_timing_offset' in lstm_preds:
                        df_pred['lstm_timing_offset_pred'] = lstm_preds['pivot_timing_offset']  # Timing regression
                    else:
                        df_pred['lstm_timing_offset_pred'] = np.full(len(df_pred), np.nan)
                elif 'pivot_direction_binary' in lstm_preds:
                    # V2.0 3-head: pivot_direction_binary is sigmoid prob in [0..1] where 1=MIN, 0=MAX
                    pivot_prob = np.asarray(lstm_preds.get('pivot_within_N'))
                    dir_bin = np.asarray(lstm_preds.get('pivot_direction_binary'))

                    # Use calibrated threshold if available (stored in LSTM metadata)
                    try:
                        thr_dir = float((getattr(lstm, 'calibrated_thresholds', None) or {}).get('pivot_direction_binary', 0.5))
                    except Exception:
                        thr_dir = 0.5

                    # Convert to 3-class probs (NONE/MIN/MAX) for backward compatibility.
                    # p_none + p_min + p_max = 1 (where pivot_prob is valid)
                    pivot_prob_clip = np.clip(pivot_prob, 0.0, 1.0)
                    dir_bin_clip = np.clip(dir_bin, 0.0, 1.0)
                    p_none = 1.0 - pivot_prob_clip
                    p_min = pivot_prob_clip * dir_bin_clip
                    p_max = pivot_prob_clip * (1.0 - dir_bin_clip)

                    probs3 = np.stack([p_none, p_min, p_max], axis=1)
                    # Discrete direction: thresholded on binary head (calibrated), NONE kept only for NaN padding
                    dir_pred = np.where(dir_bin_clip >= thr_dir, 1.0, 2.0).astype(float)
                    # Preserve NaNs from initial sequence padding
                    try:
                        dir_pred[np.isnan(pivot_prob)] = np.nan
                    except Exception:
                        pass

                    df_pred['lstm_direction_pred'] = dir_pred
                    df_pred['lstm_dir_prob_0'] = p_none
                    df_pred['lstm_dir_prob_1'] = p_min
                    df_pred['lstm_dir_prob_2'] = p_max
                    # Derive legacy type_minmax where available: 0=MIN, 1=MAX
                    df_pred['lstm_type_minmax_pred'] = np.where(
                        df_pred['lstm_direction_pred'] == 1, 0,
                        np.where(df_pred['lstm_direction_pred'] == 2, 1, np.nan)
                    )
                    df_pred['lstm_timing_offset_pred'] = lstm_preds.get('pivot_timing_offset', np.full(len(df_pred), np.nan))
                else:
                    raise KeyError(
                        f"LSTM predictions dict missing direction head. Keys={sorted(list(lstm_preds.keys()))}"
                    )

                # ---- Schema-v3 helpers: coerce prob-like outputs to a stable (N,K) float matrix ----
                # This needs to handle real-world predictor outputs:
                # - tf.Tensor / numpy arrays
                # - (N,) sigmoid probs for binary heads
                # - (N,1) binary probs
                # - (K,N) transposed matrices
                # - 1D object arrays containing per-row vectors
                def _coerce_prob_matrix(
                    prob_like,
                    *,
                    expected_n: int,
                    expected_k: int | None = None,
                    allow_binary: bool = True,
                ):
                    if prob_like is None:
                        return None

                    # TensorFlow tensors/variables: convert to numpy if present.
                    try:
                        import tensorflow as _tf  # local import to avoid hard dependency at import-time
                        if isinstance(prob_like, (_tf.Tensor, _tf.Variable)):
                            prob_like = prob_like.numpy()
                    except Exception:
                        pass

                    arr = np.asarray(prob_like)
                    try:
                        arr = np.squeeze(arr)
                    except Exception:
                        pass

                    # (N,) binary head exported as a single probability p(class1)
                    if getattr(arr, 'ndim', 0) == 1 and int(len(arr)) == int(expected_n) and allow_binary:
                        # Try numeric cast even for object arrays.
                        try:
                            p1 = np.asarray(arr, dtype=float).reshape(-1)
                            p0 = 1.0 - p1
                            arr = np.stack([p0, p1], axis=1)
                        except Exception:
                            # Might be a 1D object array of per-row vectors; handled below.
                            pass

                    # 1D object array of vectors (e.g. each row is a list/np.array)
                    if getattr(arr, 'ndim', 0) == 1 and int(len(arr)) == int(expected_n):
                        if getattr(arr, 'dtype', None) == object:
                            kk = expected_k
                            if kk is None:
                                for _x in arr:
                                    if _x is None:
                                        continue
                                    try:
                                        kk = int(len(np.asarray(_x).reshape(-1)))
                                        break
                                    except Exception:
                                        continue
                            if kk is not None and kk > 0:
                                try:
                                    rows = []
                                    for _x in arr:
                                        if _x is None:
                                            rows.append(np.full(kk, np.nan, dtype=float))
                                        else:
                                            v = np.asarray(_x, dtype=float).reshape(-1)
                                            if len(v) != kk:
                                                tmp = np.full(kk, np.nan, dtype=float)
                                                tmp[: min(kk, len(v))] = v[: min(kk, len(v))]
                                                v = tmp
                                            rows.append(v)
                                    arr = np.stack(rows, axis=0)
                                except Exception:
                                    return None

                    # (N,1) binary head
                    if getattr(arr, 'ndim', 0) == 2 and int(arr.shape[1]) == 1 and allow_binary:
                        try:
                            p1 = np.asarray(arr[:, 0], dtype=float).reshape(-1)
                            p0 = 1.0 - p1
                            arr = np.stack([p0, p1], axis=1)
                        except Exception:
                            return None

                    # Higher-rank arrays: try to reshape keeping the expected_n axis.
                    if getattr(arr, 'ndim', 0) > 2:
                        try:
                            shape = list(arr.shape)
                            if expected_n in shape:
                                ax = shape.index(expected_n)
                                arr = np.moveaxis(arr, ax, 0)
                                arr = np.asarray(arr).reshape(expected_n, -1)
                            else:
                                return None
                        except Exception:
                            return None

                    if getattr(arr, 'ndim', 0) != 2:
                        return None

                    # Handle transposed outputs (K,N).
                    try:
                        if int(arr.shape[0]) != int(expected_n) and int(arr.shape[1]) == int(expected_n):
                            arr = arr.T
                    except Exception:
                        pass

                    # Align first dimension to expected_n.
                    try:
                        if int(arr.shape[0]) != int(expected_n):
                            out = np.full((expected_n, int(arr.shape[1])), np.nan, dtype=float)
                            m = min(expected_n, int(arr.shape[0]))
                            out[:m, :] = np.asarray(arr[:m, :], dtype=float)
                            arr = out
                    except Exception:
                        return None

                    # If expected_k is specified, keep matrix but allow mismatch; downstream will decide.
                    try:
                        return np.asarray(arr, dtype=float)
                    except Exception:
                        return None

                # ===== Schema-v3 optional heads: pivot_quality_tier + pivot_time_bucket =====
                # When present, persist them so UnifiedPolicy can gate on tier/bucket.
                # Cache coerced matrices so the fail-fast contract is based on the SAME
                # normalization logic used by serializers/recovery.
                _v3_mat_cache: Dict[tuple, Any] = {}

                def _get_v3_prob_mat(
                    key: str,
                    *,
                    expected_k: int | None,
                    allow_binary: bool,
                ):
                    ck = (key, expected_k, bool(allow_binary))
                    if ck in _v3_mat_cache:
                        return _v3_mat_cache[ck]
                    raw = None
                    try:
                        raw = lstm_preds.get(key, None) if isinstance(lstm_preds, dict) else None
                    except Exception:
                        raw = None
                    mat = _coerce_prob_matrix(
                        raw,
                        expected_n=len(df_pred),
                        expected_k=expected_k,
                        allow_binary=allow_binary,
                    )
                    # Validate shape contract here so downstream checks are consistent.
                    if mat is None or getattr(mat, 'ndim', 0) != 2:
                        mat = None
                    else:
                        try:
                            if expected_k is not None and int(mat.shape[1]) != int(expected_k):
                                mat = None
                            if expected_k is None and int(mat.shape[1]) < 2:
                                mat = None
                        except Exception:
                            mat = None
                    _v3_mat_cache[ck] = mat
                    return mat

                try:
                    q_probs = lstm_preds.get('pivot_quality_tier_probs', None)
                    if q_probs is not None:
                        q_probs2 = _get_v3_prob_mat('pivot_quality_tier_probs', expected_k=4, allow_binary=False)
                        if q_probs2 is not None and getattr(q_probs2, 'ndim', 0) == 2 and q_probs2.shape[1] == 4:
                            row_all_nan = np.all(~np.isfinite(q_probs2), axis=1)
                            q_pred = np.argmax(np.where(np.isfinite(q_probs2), q_probs2, -1e9), axis=1).astype(float)
                            q_pred[row_all_nan] = np.nan
                            df_pred['pivot_quality_tier_pred'] = q_pred
                            # Flat prob columns (best for sweeps/policy filters)
                            df_pred['pivot_quality_tier_prob_0'] = q_probs2[:, 0]
                            df_pred['pivot_quality_tier_prob_1'] = q_probs2[:, 1]
                            df_pred['pivot_quality_tier_prob_2'] = q_probs2[:, 2]
                            df_pred['pivot_quality_tier_prob_3'] = q_probs2[:, 3]
                            # Optional: keep full probs (CSV-friendly as string)
                            df_pred['pivot_quality_tier_probs'] = [
                                (None if row_all_nan[i] else tuple(float(x) for x in q_probs2[i].tolist()))
                                for i in range(len(df_pred))
                            ]
                except Exception as e:
                    if self.verbose:
                        print(f"   ⚠️  Serialize pivot_quality_tier_probs fallito: {e}")

                try:
                    t_probs = lstm_preds.get('pivot_time_bucket_probs', None)
                    if t_probs is not None:
                        t_probs2 = _get_v3_prob_mat('pivot_time_bucket_probs', expected_k=None, allow_binary=True)
                        if t_probs2 is not None and getattr(t_probs2, 'ndim', 0) == 2 and t_probs2.shape[1] >= 2:
                            # Supports both legacy 4-bucket (K=4) and current 2-bucket (K=2).
                            # Always emit `pivot_time_bucket_pred` for downstream schema-v3 consumers.
                            k = int(t_probs2.shape[1])
                            row_all_nan = np.all(~np.isfinite(t_probs2), axis=1)
                            t_pred = np.argmax(np.where(np.isfinite(t_probs2), t_probs2, -1e9), axis=1).astype(float)
                            t_pred[row_all_nan] = np.nan
                            df_pred['pivot_time_bucket_pred'] = t_pred

                            # Flat prob columns for compatibility with older artifacts/sweeps.
                            # Export up to 4; if K<4, pad missing with NaN.
                            max_export = 4
                            for j in range(min(k, max_export)):
                                df_pred[f'pivot_time_bucket_prob_{j}'] = t_probs2[:, j]
                            for j in range(k, max_export):
                                df_pred[f'pivot_time_bucket_prob_{j}'] = np.full(len(df_pred), np.nan)

                            # Optional: keep full probs (CSV-friendly as string)
                            df_pred['pivot_time_bucket_probs'] = [
                                (None if row_all_nan[i] else tuple(float(x) for x in t_probs2[i].tolist()))
                                for i in range(len(df_pred))
                            ]
                except Exception as e:
                    if self.verbose:
                        print(f"   ⚠️  Serialize pivot_time_bucket_probs fallito: {e}")

                # ===== Schema-v3 optional head: direction_class (3-way probs) =====
                # Persist argmax and probs so downstream can debug/gate timing/direction behavior.
                try:
                    dc_probs = lstm_preds.get('direction_class_probs', None)
                    if dc_probs is not None:
                        dc_probs2 = _get_v3_prob_mat('direction_class_probs', expected_k=3, allow_binary=False)
                        if dc_probs2 is not None and getattr(dc_probs2, 'ndim', 0) == 2 and dc_probs2.shape[1] == 3:
                            row_all_nan = np.all(~np.isfinite(dc_probs2), axis=1)
                            dc_pred = np.argmax(np.where(np.isfinite(dc_probs2), dc_probs2, -1e9), axis=1).astype(float)
                            dc_pred[row_all_nan] = np.nan
                            df_pred['direction_class_pred'] = dc_pred
                            df_pred['direction_class_probs'] = [
                                (None if row_all_nan[i] else tuple(float(x) for x in dc_probs2[i].tolist()))
                                for i in range(len(df_pred))
                            ]
                            # Also export flat prob columns for easy filtering
                            df_pred['direction_class_prob_0'] = dc_probs2[:, 0]
                            df_pred['direction_class_prob_1'] = dc_probs2[:, 1]
                            df_pred['direction_class_prob_2'] = dc_probs2[:, 2]
                except Exception as e:
                    if self.verbose:
                        print(f"   ⚠️  Serialize direction_class_probs fallito: {e}")

                # ===== Schema-v3 OFFICIAL head: direction_dual (BUY/SELL scores) =====
                # If present, export explicit BUY/SELL probabilities and the merged score.
                try:
                    dual = lstm_preds.get('direction_dual_probs', None)
                    if dual is not None:
                        dual = np.asarray(dual)
                        if getattr(dual, 'ndim', 0) == 2 and dual.shape[1] == 2:
                            _buy = dual[:, 0]
                            _sell = dual[:, 1]
                            # DIRECTION AUTO-FLIP GUARD (2026-06-15). Which dual channel
                            # maps to BUY is arbitrary at init; with deterministic seeding
                            # the head sometimes converges "mirrored" (buy channel predicts
                            # DOWN). Verified empirically: new models had buy_prob anti-
                            # correlated with forward return. We measure, ON THE TRAINING
                            # FRAME ONLY (causal — no OOS), whether the buy channel predicts
                            # up; if it predicts down we swap the two channels so buy_prob
                            # always means "price goes up". Pure label-orientation fix.
                            try:
                                _cl = pd.to_numeric(df_pred.get('close'), errors='coerce').to_numpy(dtype=float)
                                _H = 60
                                _n = len(_cl)
                                if _n > _H + 500:
                                    _fwd = np.full(_n, np.nan)
                                    _fwd[:_n - _H] = (_cl[_H:] - _cl[:_n - _H]) / _cl[:_n - _H]
                                    _m = np.isfinite(_fwd) & np.isfinite(_buy) & np.isfinite(_sell)
                                    if _m.sum() > 500:
                                        _conf = _buy[_m] - _sell[_m]
                                        _ff = _fwd[_m] - np.nanmean(_fwd[_m])
                                        # corr(buy-lean, forward): negative => buy predicts DOWN => inverted
                                        _c = float(np.corrcoef(_conf, _ff)[0, 1]) if np.std(_conf) > 0 else 0.0
                                        if _c < 0:
                                            _buy, _sell = _sell, _buy
                                            print(f"   🔁 [AUTO-FLIP] direction channels swapped "
                                                  f"(buy was anti-correlated, corr={_c:+.3f}) → buy_prob now means UP")
                            except Exception as _fe:
                                if getattr(self, 'verbose', False):
                                    print(f"   ⚠️  auto-flip skipped: {_fe}")
                            df_pred['lstm_buy_prob'] = _buy
                            df_pred['lstm_sell_prob'] = _sell
                            df_pred['lstm_direction_score'] = np.maximum(_buy, _sell)
                except Exception:
                    pass

                # Optional: conditional BUY/SELL probs (sum to 1 on pivot slice)
                try:
                    dualc = lstm_preds.get('direction_dual_cond_probs', None)
                    if dualc is not None:
                        dualc = np.asarray(dualc)
                        if getattr(dualc, 'ndim', 0) == 2 and dualc.shape[1] == 2:
                            df_pred['lstm_buy_cond_prob'] = dualc[:, 0]
                            df_pred['lstm_sell_cond_prob'] = dualc[:, 1]
                except Exception:
                    pass

                # Fail-fast: if schema-v3 heads are present but not serialized, error out.
                # NOTE: some predictors may include keys with value None when a head is not available
                # (e.g., pivot_time_bucket_probs=None for non-4-bucket models). Treat those as absent.
                def _has_v3_head(k: str) -> bool:
                    try:
                        return bool(isinstance(lstm_preds, dict) and (lstm_preds.get(k, None) is not None))
                    except Exception:
                        return False

                required_v3 = []
                # Require derived *_pred columns only if the corresponding probs are actually usable.
                if _get_v3_prob_mat('pivot_quality_tier_probs', expected_k=4, allow_binary=False) is not None:
                    required_v3.append('pivot_quality_tier_pred')
                if _get_v3_prob_mat('pivot_time_bucket_probs', expected_k=None, allow_binary=True) is not None:
                    required_v3.append('pivot_time_bucket_pred')
                if _get_v3_prob_mat('direction_class_probs', expected_k=3, allow_binary=False) is not None:
                    required_v3.append('direction_class_pred')

                is_schema_v3_preds = bool(required_v3)
                if is_schema_v3_preds:
                    missing_v3 = [c for c in required_v3 if c not in df_pred.columns]

                    # Last-resort recovery: if schema-v3 probs exist but earlier serialization failed
                    # (often due to dtype/shape edge cases), derive the *_pred columns here.
                    if missing_v3:
                        try:
                            if ('pivot_time_bucket_pred' in missing_v3) and (lstm_preds.get('pivot_time_bucket_probs', None) is not None):
                                t_probs2 = _coerce_prob_matrix(
                                    lstm_preds.get('pivot_time_bucket_probs'),
                                    expected_n=len(df_pred),
                                    expected_k=None,
                                    allow_binary=True,
                                )
                                if t_probs2 is not None and getattr(t_probs2, 'ndim', 0) == 2 and t_probs2.shape[1] >= 2:
                                    row_all_nan = np.all(~np.isfinite(t_probs2), axis=1)
                                    t_pred2 = np.argmax(np.where(np.isfinite(t_probs2), t_probs2, -1e9), axis=1).astype(float)
                                    t_pred2[row_all_nan] = np.nan
                                    df_pred['pivot_time_bucket_pred'] = t_pred2

                                    # Export flat prob columns (up to 4) for compatibility.
                                    k = int(t_probs2.shape[1])
                                    max_export = 4
                                    for j in range(min(k, max_export)):
                                        df_pred[f'pivot_time_bucket_prob_{j}'] = t_probs2[:, j]
                                    for j in range(k, max_export):
                                        df_pred[f'pivot_time_bucket_prob_{j}'] = np.full(len(df_pred), np.nan)
                        except Exception as _e:
                            if self.verbose:
                                print(f"   ⚠️  Recovery pivot_time_bucket_pred fallita: {_e}")

                        try:
                            if ('pivot_quality_tier_pred' in missing_v3) and (lstm_preds.get('pivot_quality_tier_probs', None) is not None):
                                q_probs2 = _coerce_prob_matrix(
                                    lstm_preds.get('pivot_quality_tier_probs'),
                                    expected_n=len(df_pred),
                                    expected_k=4,
                                    allow_binary=False,
                                )
                                if q_probs2 is not None and getattr(q_probs2, 'ndim', 0) == 2 and q_probs2.shape[1] == 4:
                                    row_all_nan = np.all(~np.isfinite(q_probs2), axis=1)
                                    q_pred2 = np.argmax(np.where(np.isfinite(q_probs2), q_probs2, -1e9), axis=1).astype(float)
                                    q_pred2[row_all_nan] = np.nan
                                    df_pred['pivot_quality_tier_pred'] = q_pred2
                                    df_pred['pivot_quality_tier_prob_0'] = q_probs2[:, 0]
                                    df_pred['pivot_quality_tier_prob_1'] = q_probs2[:, 1]
                                    df_pred['pivot_quality_tier_prob_2'] = q_probs2[:, 2]
                                    df_pred['pivot_quality_tier_prob_3'] = q_probs2[:, 3]
                        except Exception as _e:
                            if self.verbose:
                                print(f"   ⚠️  Recovery pivot_quality_tier_pred fallita: {_e}")

                        try:
                            if ('direction_class_pred' in missing_v3) and (lstm_preds.get('direction_class_probs', None) is not None):
                                dc_probs2 = _coerce_prob_matrix(
                                    lstm_preds.get('direction_class_probs'),
                                    expected_n=len(df_pred),
                                    expected_k=3,
                                    allow_binary=False,
                                )
                                if dc_probs2 is not None and getattr(dc_probs2, 'ndim', 0) == 2 and dc_probs2.shape[1] == 3:
                                    row_all_nan = np.all(~np.isfinite(dc_probs2), axis=1)
                                    dc_pred2 = np.argmax(np.where(np.isfinite(dc_probs2), dc_probs2, -1e9), axis=1).astype(float)
                                    dc_pred2[row_all_nan] = np.nan
                                    df_pred['direction_class_pred'] = dc_pred2
                                    df_pred['direction_class_prob_0'] = dc_probs2[:, 0]
                                    df_pred['direction_class_prob_1'] = dc_probs2[:, 1]
                                    df_pred['direction_class_prob_2'] = dc_probs2[:, 2]
                        except Exception as _e:
                            if self.verbose:
                                print(f"   ⚠️  Recovery direction_class_pred fallita: {_e}")

                        missing_v3 = [c for c in required_v3 if c not in df_pred.columns]
                    if missing_v3:
                        raise RuntimeError(
                            f"Schema-v3 model produced multi-head outputs but required columns are missing: {missing_v3}. "
                            f"Available keys={sorted(list(lstm_preds.keys()))}"
                        )
                else:
                    # Keep schema stable even for non-v3 models
                    for c in ['pivot_quality_tier_pred', 'pivot_time_bucket_pred', 'direction_class_pred']:
                        if c not in df_pred.columns:
                            df_pred[c] = np.full(len(df_pred), np.nan)

                # Always keep stable schema-v3 pred columns present (even if a head was not usable)
                for c in ['pivot_quality_tier_pred', 'pivot_time_bucket_pred', 'direction_class_pred']:
                    if c not in df_pred.columns:
                        df_pred[c] = np.full(len(df_pred), np.nan)
                
                # Confidence weight
                # - V2 sigmoid heads: abs(p-0.5)*2 is a sensible "distance from uncertainty" proxy.
                # - Schema-v3: pivot_prob is derived from quality tier softmax and is NOT centered at 0.5.
                #   Using abs(p-0.5)*2 turns min_confidence into an unintended extra pivot_prob threshold
                #   (e.g., min_conf=0.15 implies pivot_prob>=0.575), which can wipe out MAX/SELL events.
                # - V1 FIX: Use tiered classification so confidence is a discrete quality signal,
                #   not an alias of lstm_pivot_prob. Tiers: none(0) / weak(0.5) / medium(0.75) / strong(1.0).
                is_schema_v3 = bool(
                    (isinstance(lstm_preds, dict) and (
                        ('pivot_quality_tier_probs' in lstm_preds)
                        or ('direction_class_probs' in lstm_preds)
                        or ('pivot_time_bucket_probs' in lstm_preds)
                    ))
                )
                if is_schema_v3:
                    _pp = np.clip(df_pred['lstm_pivot_prob'].to_numpy(dtype=float), 0.0, 1.0)
                    _cw = np.zeros(len(_pp), dtype=float)
                    _cw[(_pp >= 0.30) & (_pp < 0.50)] = 0.50   # weak
                    _cw[(_pp >= 0.50) & (_pp < 0.70)] = 0.75   # medium
                    _cw[_pp >= 0.70] = 1.0                       # strong
                    df_pred['lstm_confidence_weight'] = _cw
                else:
                    df_pred['lstm_confidence_weight'] = np.abs(lstm_preds['pivot_within_N'] - 0.5) * 2  # Scala 0-1
                
                print(f"✅ LSTM multi-head predictions generate:")
                print(f"   Valid pivot predictions: {(~np.isnan(df_pred['lstm_pivot_prob'])).sum()}/{len(df_pred)}")
                print(f"   lstm_pivot_prob: mean={df_pred['lstm_pivot_prob'].mean():.3f}")
                print(f"   lstm_direction_pred distribution:")
                print(f"      NONE (0): {(df_pred['lstm_direction_pred'] == 0).sum()}")
                print(f"      MIN  (1): {(df_pred['lstm_direction_pred'] == 1).sum()}")
                print(f"      MAX  (2): {(df_pred['lstm_direction_pred'] == 2).sum()}")
                print(f"   lstm_type_minmax_pred: mean={df_pred['lstm_type_minmax_pred'].mean():.3f}")
                print(f"   lstm_timing_offset_pred: mean={df_pred['lstm_timing_offset_pred'].mean():.3f}")
            else:
                # Backward compatible: single-head model (old format)
                df_pred['lstm_pivot_prob'] = lstm_preds
                df_pred['lstm_confidence_weight'] = np.abs(lstm_preds - 0.5) * 2
                print(f"⚠️  Single-head LSTM model detected (backward compatible)")
                print(f"   Valid predictions: {(~np.isnan(df_pred['lstm_pivot_prob'])).sum()}/{len(df_pred)}")
            
            # Verifica colonne generate
            expected_cols = ['lstm_pivot_prob', 'lstm_confidence_weight']
            if isinstance(lstm_preds, dict):
                expected_cols.extend([
                    'lstm_direction_pred', 'lstm_dir_prob_0', 'lstm_dir_prob_1', 'lstm_dir_prob_2',
                    'lstm_type_minmax_pred', 'lstm_timing_offset_pred'
                ])
            
            missing = [c for c in expected_cols if c not in df_pred.columns]
            if missing:
                print(f"⚠️  Colonne LSTM mancanti: {missing}")
            else:
                print(f"✅ Tutte le colonne LSTM generate correttamente")

            # Build unified event signal + causal state features (schema v2)
            df_pred = self._apply_lstm_signal_schema(df_pred)
            self._validate_lstm_predictions(df_pred, require_signal=True)

            # Export as CUMULATIVE dataset: keep all previous-step columns + add LSTM outputs.
            # This matches the invariant: 4_lstm_predictions.csv ⊇ 3_labels.csv.
            signal_schema_cols = [
                'is_event',
                'signal', 'signal_source', 'event_type',
                'event_version',
                'prev_signal', 'bars_since_prev_signal', 'minutes_since_prev_signal',
                'price_at_prev_signal', 'price_delta_from_prev_signal', 'prev_signal_strength',
                'normalized_move_from_prev_signal',
                'lstm_direction', 'lstm_timing_offset',
                # Schema-v3 optional heads (must overwrite cached values when model updates)
                'pivot_quality_tier_pred', 'pivot_quality_tier_probs',
                'pivot_quality_tier_prob_0', 'pivot_quality_tier_prob_1', 'pivot_quality_tier_prob_2', 'pivot_quality_tier_prob_3',
                'pivot_time_bucket_pred', 'pivot_time_bucket_probs',
                'pivot_time_bucket_prob_0', 'pivot_time_bucket_prob_1', 'pivot_time_bucket_prob_2', 'pivot_time_bucket_prob_3',
                'direction_class_pred', 'direction_class_probs',
                'direction_class_prob_0', 'direction_class_prob_1', 'direction_class_prob_2',
                'direction_class_pred_effective',
            ]
            # If df is events-only (e.g. loaded from 4_lstm_events.csv), restore a full base.
            base_for_export = _resolve_full_base_df(df, infer_df)
            df_out = self._merge_cumulative_by_timestamp(
                base_for_export,
                df_pred,
                overwrite_prefixes=('lstm_',),
                overwrite_cols=signal_schema_cols,
            )

            # Ensure pivot-event columns exist for v4_pivot_event sweeps even when labels aren't present.
            df_out = _ensure_pivot_event_cols(df_out)

            # === Semantics SSOT helpers (report/debug only; zero impact on model) ===
            # Distinguish explicitly between:
            # - pivot_type_current: MIN/MAX of the *current hard pivot bar* (is_min/is_max)
            # - pivot_type_next:    MIN/MAX of the *next/nearest pivot in lookahead* (pivot_direction)
            # - action_from_next_pivot: {-1,0,+1} derived from pivot_type_next and action_mode
            try:
                if 'pivot_type_current' not in df_out.columns:
                    _is_min = pd.to_numeric(df_out.get('is_min', 0), errors='coerce').fillna(0).to_numpy(dtype=int)
                    _is_max = pd.to_numeric(df_out.get('is_max', 0), errors='coerce').fillna(0).to_numpy(dtype=int)
                    df_out['pivot_type_current'] = np.where(_is_min == 1, 1, np.where(_is_max == 1, 2, 0)).astype(np.int32)

                if 'pivot_type_next' not in df_out.columns:
                    # NOTE: In this codebase, `pivot_direction` is the *next/nearest pivot type within lookahead*:
                    # 0=NONE, 1=NEXT_MIN, 2=NEXT_MAX.
                    df_out['pivot_type_next'] = pd.to_numeric(df_out.get('pivot_direction', 0), errors='coerce').fillna(0).astype(np.int32)

                if 'action_from_next_pivot' not in df_out.columns:
                    _mode = 'label'
                    try:
                        _mode = str(self.config.get('lstm_signal_detection', {}).get('action_mode', _mode) or _mode).strip().lower()
                    except Exception:
                        _mode = 'label'

                    _pv = pd.to_numeric(df_out.get('pivot_type_next', 0), errors='coerce').fillna(0).to_numpy(dtype=int)
                    if _mode in ('contrarian', 'contra'):
                        # CONTRARIAN: NEXT_MIN -> SELL(-1), NEXT_MAX -> BUY(+1)
                        df_out['action_from_next_pivot'] = np.where(_pv == 1, -1, np.where(_pv == 2, 1, 0)).astype(np.int32)
                    else:
                        # LABEL: NEXT_MIN -> BUY(+1), NEXT_MAX -> SELL(-1)
                        df_out['action_from_next_pivot'] = np.where(_pv == 1, 1, np.where(_pv == 2, -1, 0)).astype(np.int32)
            except Exception:
                pass
            
            # 💾 SALVATAGGIO CSV:
            # 1. 4_lstm_predictions.csv = CSV COMPLETO (175k righe) - main pipeline CSV
            # 2. 4_lstm_events.csv = CSV FILTRATO (solo eventi, ~600 righe) - per backward compatibility
            
            # Salva CSV principale COMPLETO (tutte le predizioni)
            self._save_csv(df_out, "4_lstm_predictions.csv")
            self._update_registry("lstm_predictions")
            
            # Copia a root gold_data.csv (CSV completo)
            self._copy_to_root_csv("lstm_predictions")
            
            # 🎯 CSV eventi filtrati (solo signal != 0)
            s = pd.to_numeric(df_out.get('signal'), errors='coerce').fillna(0)
            df_events = df_out[s != 0].copy()
            
            if len(df_events) == 0:
                print(f"   ⚠️  WARNING: Nessun evento LSTM generato! Check threshold config.")
                print(f"   Config: pivot_prob_threshold={self.config.get('lstm_signal_detection', {}).get('pivot_prob_threshold', 0.6)}")
            else:
                print(f"   ✅ Eventi LSTM: {len(df_events)} (da {len(df_pred)} predizioni)")
                print(f"      BUY signals: {(df_events['signal'] == 1).sum()}")
                print(f"      SELL signals: {(df_events['signal'] == -1).sum()}")

            # V1 FIX: Recompute confidence_score as real composite for all events.
            # Old behaviour: confidence_score came from labelling (mostly zeros).
            # New: weighted combination of pivot_prob + quality_tier + direction_confidence.
            try:
                _pp = pd.to_numeric(df_events.get('lstm_pivot_prob'), errors='coerce').fillna(0.0).to_numpy(dtype=float)
                _cw = df_events['lstm_confidence_weight'].to_numpy(dtype=float) if 'lstm_confidence_weight' in df_events.columns else np.zeros(len(df_events))
                _ds = pd.to_numeric(df_events.get('lstm_direction_score'), errors='coerce').fillna(0.0).to_numpy(dtype=float) if 'lstm_direction_score' in df_events.columns else np.zeros(len(df_events))
                df_events['confidence_score'] = np.clip(0.50 * _pp + 0.30 * _cw + 0.20 * _ds, 0.0, 1.0)
                # Also apply to full predictions CSV
                _pp_full = pd.to_numeric(df_out.get('lstm_pivot_prob'), errors='coerce').fillna(0.0).to_numpy(dtype=float)
                _cw_full = df_out['lstm_confidence_weight'].to_numpy(dtype=float) if 'lstm_confidence_weight' in df_out.columns else np.zeros(len(df_out))
                _ds_full = pd.to_numeric(df_out.get('lstm_direction_score'), errors='coerce').fillna(0.0).to_numpy(dtype=float) if 'lstm_direction_score' in df_out.columns else np.zeros(len(df_out))
                df_out['confidence_score'] = np.clip(0.50 * _pp_full + 0.30 * _cw_full + 0.20 * _ds_full, 0.0, 1.0)
                if self.verbose:
                    cs = df_events['confidence_score']
                    print(f"   🔑 confidence_score (V1 composite): mean={cs.mean():.3f}, non-zero={int((cs > 0).sum())}/{len(cs)}")
            except Exception as e:
                print(f"   ⚠️  confidence_score V1 composite fallito: {e}")
            
            # Salva CSV eventi filtrati (sovrascrive se esiste)
            self._save_csv(df_events, "4_lstm_events.csv")
            if self.verbose:
                print(f"   💾 Salvato: 4_lstm_events.csv ({len(df_events)} events, filtrato da main CSV)")

            # Also write thresholded events artifact (same content unless a threshold sweep overwrites it later).
            try:
                # Ensure event_score column is populated from lstm_event_score so that
                # downstream signal extraction filters can rank events by quality.
                if 'event_score' not in df_events.columns and 'lstm_event_score' in df_events.columns:
                    df_thr = df_events.copy()
                    df_thr['event_score'] = df_thr['lstm_event_score']
                else:
                    df_thr = df_events
                self._save_csv(df_thr, "4_lstm_events_thresholded.csv")
                if self.verbose:
                    print(f"   💾 Salvato: 4_lstm_events_thresholded.csv ({len(df_thr)} events)")
            except Exception as e:
                print(f"   ⚠️  Export 4_lstm_events_thresholded.csv fallito: {e}")

            # ===== LSTM Edge Upgrade: Integrated Edge Analysis =====
            # This runs the full edge analysis suite from the LSTM Edge Upgrade (PR #71):
            # - Step 1: Direction mapping verification
            # - Step 2: Timeline and events edge analysis
            # - Step 5: Automatic scorecard generation
            try:
                self._run_direction_diagnostics(df_out)
            except Exception as e:
                print(f"   ⚠️  Direction diagnostics failed: {e}")
                if self.verbose:
                    import traceback
                    traceback.print_exc()

            try:
                self._run_lstm_edge_analysis(df_out, df_events)
            except Exception as e:
                print(f"   ⚠️  Edge analysis failed: {e}")
                if self.verbose:
                    import traceback
                    traceback.print_exc()

            # Mandatory acceptance checks (high-density mode)
            # DEPRECATED: Threshold sweep logic removed from blessed pipeline
            # Acceptance checks now run immediately after predictions
            # (no need to defer for threshold sweep)
            
            # Run AFTER analysis so we still get scorecards/edge artifacts when the gate fails.
            self._run_timeline_sniper_acceptance_checks(df_out)

            return df_out
            
        except Exception as e:
            print(f"❌ Errore LSTM predictions: {e}")
            import traceback
            traceback.print_exc()
            raise
    
    
    # Multi-profile helpers removed: single top config only.
    
    
    # ==========================================
    # SWEEP HYPERPARAMETER OPTIMIZATION
    # ==========================================
    
    def _run_lstm_sweep(self, mode: str = "quick") -> Dict[str, Any]:
        """
        Esegue sweep LSTM hyperparameters PRE-training.
        
        Args:
            mode: 'quick' (default, ~10 trials) or 'extended' (~50+ trials)
            
        Returns:
            Dict con risultati sweep
        """
        print(f"\n{'='*60}")
        print(f"🔍 LSTM HYPERPARAMETER SWEEP PRE-TRAINING ({mode.upper()})")
        print(f"{'='*60}\n")
        
        try:
            # Avoid TF trying to initialize CUDA on machines without a working GPU stack.
            # Users can override by setting env `GOLD_FORCE_CPU=0` and/or `CUDA_VISIBLE_DEVICES`.
            self._maybe_force_cpu_for_tf()

            # NOTE:
            # - `algorithm.sweep.sweep_lstm` is a legacy V2 sweep (binary pivot/direction/timing heads).
            # - When running schema-v3 multitask (quality_tier/time_bucket/direction_*), we run a
            #   dedicated v3-aware *preflight presweep* instead (see branch below).
            try:
                mt_cfg = (self.config.get('models', {}) or {}).get('lstm_multitask', {}) or {}
                schema_version = str(mt_cfg.get('schema_version', mt_cfg.get('schema', 'v2')) or 'v2').lower()
            except Exception:
                schema_version = 'v2'

            # ==========================
            # Schema-V3 PRE sweep (preflight)
            # ==========================
            if schema_version in ('v3', 'schema_v3', 'labels_v2', 'labels_schema_v2'):
                pipeline_cfg = self.config.get("training", {}).get("pipeline", {})
                max_trials: Optional[int] = None
                try:
                    # Under schema-v3, accept an explicit cap for any mode.
                    # This enables fast focused sweeps without requiring 'full' semantics.
                    max_trials = int(pipeline_cfg.get("sweep_lstm_pre_trials", 0) or 0)
                    if max_trials <= 0:
                        max_trials = None
                except Exception:
                    max_trials = None

                preferred_csv = self.paths['run_dir'] / '3_labels.csv'
                if not preferred_csv.exists():
                    raise FileNotFoundError(
                        "❌ Missing labeled CSV for LSTM PRE sweep (v3).\n"
                        f"   Expected: {str(preferred_csv)!r}\n"
                        "   Run the labeling phase first to generate '3_labels.csv' for this run."
                    )

                msg = f"🧪 Schema-v3 LSTM PRE sweep (preflight): mode={mode}"
                if isinstance(max_trials, int) and max_trials > 0:
                    msg += f" | max_trials={max_trials}"
                print(msg)

                from algorithm.sweep.sweep_lstm_pre_v3 import run_lstm_pre_sweep_v3

                sweep_result = run_lstm_pre_sweep_v3(
                    csv_path=str(preferred_csv),
                    config_manager=self.config,
                    sweep_mode=str(mode or 'quick'),
                    auto_apply=bool(getattr(self, 'auto_apply', True)),
                    train_id=str(self.train_id),
                    run_dir=str(self.run_dir),
                    max_trials=max_trials,
                )

                best_cfg = (sweep_result.get('best_config') or {}) if isinstance(sweep_result, dict) else {}
                result = {
                    'success': bool(sweep_result.get('success', True)) if isinstance(sweep_result, dict) else True,
                    'best_params': best_cfg,
                    'num_trials': int(sweep_result.get('n_trials', 0) or 0) if isinstance(sweep_result, dict) else 0,
                    'best_score': sweep_result.get('best_score') if isinstance(sweep_result, dict) else None,
                    'schema': 'v3',
                    'preset_path': sweep_result.get('preset_path') if isinstance(sweep_result, dict) else None,
                }

                print(f"\n✅ LSTM PRE sweep (v3) completato!")
                print(f"   Trials eseguiti: {result['num_trials']}")
                print(f"   Best params: {result['best_params']}")
                if result.get('preset_path'):
                    print(f"   Preset: {result['preset_path']}")

                return result

            from algorithm.sweep.sweep_lstm import run_lstm_sweep_sync

            # For PRE sweep, do NOT accidentally reuse POST trial counts.
            # Only `full` mode uses an explicit iteration cap from config; other modes rely on defaults.
            pipeline_cfg = self.config.get("training", {}).get("pipeline", {})
            max_iterations: Optional[int] = None
            if mode == "full":
                max_iterations = int(pipeline_cfg.get("sweep_lstm_pre_trials", 222) or 222)

            if isinstance(max_iterations, int) and max_iterations > 0:
                print(f"Eseguo sweep PRE con max_iterations={max_iterations}...")
            else:
                print(f"Eseguo sweep PRE con mode={mode} (trials predefiniti)...")
            
            # run_lstm_sweep_sync returns dict with keys: best_config, best_score, test_score
            # mode parameter determines pre/post routing, sweep_mode determines intensity
            # Prefer the current run's labeled dataset as canonical sweep input.
            # This prevents accidental use of an older `storage/latest` symlink.
            preferred_csv = self.paths['run_dir'] / '3_labels.csv'
            if not preferred_csv.exists():
                raise FileNotFoundError(
                    "❌ Missing labeled CSV for LSTM PRE sweep.\n"
                    f"   Expected: {str(preferred_csv)!r}\n"
                    "   Run the labeling phase first to generate '3_labels.csv' for this run."
                )
            sweep_csv = str(preferred_csv)

            sweep_result = run_lstm_sweep_sync(
                mode='pre',  # Always 'pre' for this function
                sweep_mode=mode,  # 'quick', 'auto', 'extended', 'full'
                data_manager=self.dm,
                max_iterations=max_iterations,
                apply_best=bool(getattr(self, 'auto_apply', True)),
                csv_path=sweep_csv,
            )

            # Pin sweep artifacts into THIS run directory (no freeze-pack; just run-local reproducibility).
            try:
                from shutil import copy2

                sweep_dir = self.run_dir / 'sweep'
                sweep_dir.mkdir(parents=True, exist_ok=True)

                # Best config is written to a global storage location by the sweep code.
                # Copy it into the run_dir so this run stays reproducible even if storage/latest moves.
                sweep_mode = str(mode or 'quick').strip().lower()
                best_cfg_global = Path('storage/lstm_sweep/pre') / f"best_config_{sweep_mode}.json"
                if best_cfg_global.exists():
                    copy2(best_cfg_global, sweep_dir / 'lstm_pre_best_config.json')
                else:
                    # Fallback: if sweep returned an in-memory best_config, persist it run-locally.
                    try:
                        best_cfg = sweep_result.get('best_config') if isinstance(sweep_result, dict) else None
                        if isinstance(best_cfg, dict) and best_cfg:
                            out_path = sweep_dir / 'lstm_pre_best_config.json'
                            if not out_path.exists():
                                with open(out_path, 'w') as f:
                                    json.dump(best_cfg, f, indent=2, default=str)
                    except Exception:
                        pass

                # Copy the concrete sweep results CSV used for this run.
                rf = sweep_result.get('results_file') if isinstance(sweep_result, dict) else None
                if rf:
                    rf_path = Path(str(rf))
                    if rf_path.exists():
                        copy2(rf_path, sweep_dir / 'lstm_pre_sweep_results.csv')

                # Small summary snapshot.
                try:
                    summary = {
                        'mode': 'pre',
                        'sweep_mode': sweep_mode,
                        'created_at': datetime.now().isoformat(),
                        'n_trials': int(sweep_result.get('n_trials', 0) or 0) if isinstance(sweep_result, dict) else 0,
                        'best_score': sweep_result.get('best_score') if isinstance(sweep_result, dict) else None,
                        'best_config': sweep_result.get('best_config', {}) if isinstance(sweep_result, dict) else {},
                    }
                    with open(sweep_dir / 'lstm_pre_sweep_summary.json', 'w') as f:
                        json.dump(summary, f, indent=2, default=str)
                except Exception:
                    pass
            except Exception:
                pass
            
            result = {
                'success': True,
                'best_params': sweep_result.get('best_config', {}),
                'num_trials': sweep_result.get('n_trials', 0),
                'best_score': sweep_result.get('best_score')
            }
            
            print(f"\n✅ LSTM Sweep completato!")
            print(f"   Trials eseguiti: {result['num_trials']}")
            print(f"   Best params: {result['best_params']}")
            
            return result
            
        except ImportError as e:
            print(f"⚠️  Sweep LSTM non disponibile: {e}")
            return {'success': False, 'error': str(e)}
        except Exception as e:
            print(f"❌ Errore durante LSTM sweep: {e}")
            import traceback
            traceback.print_exc()
            return {'success': False, 'error': str(e)}

    def _maybe_force_cpu_for_tf(self) -> None:
        """Optionally force TensorFlow CPU-only to avoid CUDA init errors."""
        try:
            force_cpu_cfg = bool(self.config.get("system", {}).get("force_cpu", False))
        except Exception:
            force_cpu_cfg = False

        force_cpu_env = os.environ.get("GOLD_FORCE_CPU")
        force_cpu = (force_cpu_env == "1") or (force_cpu_env is None and force_cpu_cfg)

        if not force_cpu:
            return

        os.environ.setdefault("GOLD_FORCE_CPU", "1")
        os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
        # Only set if user hasn't explicitly chosen a GPU mask.
        if "CUDA_VISIBLE_DEVICES" not in os.environ:
            os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    
    
    def _run_lstm_post_sweep(self, mode: str = "quick") -> Dict[str, Any]:
        """LSTM POST-sweep is permanently disabled by design (no profit-oriented LSTM post optimization)."""
        if self.verbose:
            print(f"[POLICY] LSTM POST-sweep disabled by design (requested mode={mode})")
        return {'success': False, 'disabled': True, 'reason': 'DISABLED_BY_DESIGN', 'mode': mode}
    
    def _step_fit_pivot_calibrator(self) -> None:
        """Fit PivotCalibrator on validation-split pivot probs and save artifacts.

        Reads ``4_lstm_predictions.csv`` (or ``4_lstm_events_thresholded.csv``),
        extracts ``lstm_pivot_prob`` and binary pivot labels, fits temperature
        scaling, and saves ``calibration.json`` + ``thresholds_by_regime.json``
        into ``run_dir``.

        This step is non-blocking — failures are logged but do not halt the
        pipeline.
        """
        import pandas as pd
        import numpy as np

        print(f"\n╔{'═'*62}╗")
        print(f"║  🎯  Pivot Calibration — Phase 2B{'':<31}║")
        print(f"╚{'═'*62}╝")

        # Locate predictions CSV
        pred_csv = self.paths['run_dir'] / '4_lstm_predictions.csv'
        if not pred_csv.exists():
            pred_csv = Path('storage/latest/4_lstm_predictions.csv')
        if not pred_csv.exists():
            print(f"   ⏭️  No 4_lstm_predictions.csv found — skipping calibration")
            return

        df_pred = pd.read_csv(str(pred_csv), low_memory=False)
        if 'lstm_pivot_prob' not in df_pred.columns:
            print(f"   ⏭️  lstm_pivot_prob column not found — skipping calibration")
            return

        # Build binary ground-truth: 1 if bar has a hard pivot, 0 otherwise.
        y_prob = pd.to_numeric(df_pred['lstm_pivot_prob'], errors='coerce').fillna(0).to_numpy(dtype=np.float64)
        y_true = np.zeros(len(df_pred), dtype=np.float64)
        for col in ('is_min', 'is_max'):
            if col in df_pred.columns:
                y_true = np.maximum(y_true, pd.to_numeric(df_pred[col], errors='coerce').fillna(0).to_numpy(dtype=np.float64))
        y_true = (y_true > 0.5).astype(np.float64)

        n_pos = int(y_true.sum())
        n_total = len(y_true)
        if n_pos < 10:
            print(f"   ⏭️  Too few positive labels ({n_pos}/{n_total}) — skipping calibration")
            return

        # Use last 20% as validation split for calibration fitting.
        split_idx = int(n_total * 0.8)
        y_true_val = y_true[split_idx:]
        y_prob_val = y_prob[split_idx:]

        if y_true_val.sum() < 5:
            # Fallback: use entire dataset if val split has too few positives
            y_true_val = y_true
            y_prob_val = y_prob

        # Fit calibrator
        from algorithm.optimization.pivot_calibrator import PivotCalibrator
        calibrator = PivotCalibrator()

        cal_method = 'temperature'
        try:
            pipeline_cfg = (self.config.get('training', {}) or {}).get('pipeline', {}) or {}
            cal_method = str(pipeline_cfg.get('calibration_method', 'temperature') or 'temperature').strip().lower()
        except Exception:
            pass

        cal_result = calibrator.fit(y_true_val, y_prob_val, method=cal_method)
        print(f"   ✅ Calibration: ECE {cal_result.ece_before:.4f} → {cal_result.ece_after:.4f} "
              f"(method={cal_result.method}"
              + (f", T={cal_result.temperature:.3f}" if cal_result.temperature else "")
              + ")")

        # Apply calibration and select thresholds
        y_prob_cal = calibrator.transform(y_prob_val)

        # Determine regimes from close prices (bull/bear via SMA)
        regimes = None
        if 'close' in df_pred.columns:
            close = pd.to_numeric(df_pred['close'], errors='coerce').to_numpy(dtype=np.float64)
            close_val = close[split_idx:] if len(close) > split_idx else close
            sma_period = 50
            if len(close_val) >= sma_period:
                sma = pd.Series(close_val).rolling(sma_period, min_periods=sma_period).mean().to_numpy()
                regimes = np.where(close_val > sma, 'bull', 'bear')
                regimes = np.where(np.isfinite(sma), regimes, 'all')

        # Target FPR values for threshold selection
        target_fprs = [0.005, 0.01, 0.02]
        try:
            pipeline_cfg = (self.config.get('training', {}) or {}).get('pipeline', {}) or {}
            custom_fprs = pipeline_cfg.get('calibration_target_fprs', None)
            if custom_fprs and isinstance(custom_fprs, list):
                target_fprs = [float(f) for f in custom_fprs]
        except Exception:
            pass

        thr_results = calibrator.select_thresholds(
            y_true_val, y_prob_cal,
            target_fprs=target_fprs,
            regimes=regimes,
        )

        # Save artifacts to run_dir
        calibrator.save(str(self.paths['run_dir']))

        # Log summary
        for r in thr_results:
            print(f"   📊 Regime={r.regime} thr={r.threshold:.4f} "
                  f"(FPR={r.fpr_at_thr:.4f}, prec={r.precision_at_thr:.3f}, "
                  f"recall={r.recall_at_thr:.3f}, n={r.n_samples})")

        print(f"   💾 Saved calibration.json + thresholds_by_regime.json → {self.paths['run_dir']}")

    def _run_lstm_threshold_sweep(self, mode: str = "quick") -> Dict[str, Any]:
        """
        DEPRECATED: Sweep LSTM event detection threshold (pivot_prob_threshold).
        
        ⚠️ This method is DEPRECATED as of 2026-02-18.
        
        Use the blessed pipeline instead:
          1. algorithm/lstm/pre_sweep.py (label/event quality optimization)
          2. algorithm/lstm/train_lstm.py (LSTM training with frozen config)
          3. algorithm/sweep/sweep_signals.py (policy layer optimization)
        
        This method now returns immediately to prevent use in production.
        """
        print(f"\n⚠️  WARNING: _run_lstm_threshold_sweep() is DEPRECATED")
        print("="*60)
        print("   This method is no longer part of the blessed pipeline.")
        print("   Use pre_sweep + train_lstm + sweep_signals instead.")
        print("   Returning early with no-op result.")
        print("="*60)
        
        return {
            "success": False, 
            "reason": "deprecated",
            "message": "sweep_lstm_threshold is deprecated - use pre_sweep + sweep_signals"
        }
    
    # DEPRECATED: Old implementation kept for reference only
    # Original implementation moved to algorithm/sweep/sweep_lstm_threshold.py.DEPRECATED
    def _run_lstm_threshold_sweep_DEPRECATED_REFERENCE(self, mode: str = "quick") -> Dict[str, Any]:
        """
        [DEPRECATED] Original threshold sweep implementation.
        Kept for reference only - DO NOT CALL.
        Ottimizza la soglia per generare eventi discreti bilanciando:
        - Density: numero di eventi generati (troppi → noise, pochi → miss)
        - Quality: precisione delle predizioni (backtest metrics)
        
        Modalità:
        - quick: 15 trials, grid [0.5, 0.55, 0.6, 0.65, 0.7] + 10 Bayesian (5-10min)
        - extended: 45 trials, grid + 40 Bayesian (20-30min)
        - full: 100 trials, grid + 95 Bayesian (45-60min)
        - auto: adaptive Bayesian con early stopping
        """
        print(f"\n🔍 LSTM THRESHOLD SWEEP ({mode.upper()})")
        print("="*60)
        
        try:
            import json
            import numpy as np
            import pandas as pd
            from pathlib import Path

            pipeline_cfg = self.config.get('training', {}).get('pipeline', {})

            # Resolve a full predictions CSV (no retrain required)
            full_csv = self.run_dir / '4_lstm_predictions.csv'
            if not full_csv.exists():
                full_csv = Path('storage/latest/4_lstm_predictions.csv')
            if not full_csv.exists():
                print(f"\n❌ Missing required CSV: 4_lstm_predictions.csv")
                print(f"   Checked: {self.run_dir / '4_lstm_predictions.csv'}")
                print(f"   Checked: storage/latest/4_lstm_predictions.csv")
                return {"success": False, "reason": "missing_predictions"}

            # Threshold grids (wider range than legacy optuna sweep)
            # NOTE: LSTM pivot-prob outputs are often not centered around 0.5.
            # If the model is "high-confidence" (e.g. median ~0.8), scanning only <=0.6
            # makes the sweep degenerate (event density barely changes). Always include
            # 0.65–0.95 to actually control event counts.
            m = str(mode or 'quick').strip().lower()
            if m == 'quick':
                thr_grid = [
                    0.15, 0.20, 0.25, 0.30, 0.35,
                    0.40, 0.45, 0.50,
                    0.55, 0.60, 0.65, 0.70, 0.75,
                    0.80, 0.85, 0.90,
                ]
            elif m in {'extended', 'diagnostic', 'auto'}:
                thr_grid = [
                    0.20, 0.25, 0.30, 0.35, 0.40,
                    0.45, 0.50, 0.55, 0.60, 0.65,
                    0.70, 0.72, 0.75, 0.78, 0.80,
                    0.82, 0.85, 0.88, 0.90, 0.92,
                    0.95,
                ]
            else:  # full
                thr_grid = [
                    0.01, 0.02, 0.03, 0.04, 0.05,
                    0.06, 0.07, 0.08, 0.09, 0.10,
                    0.11, 0.12, 0.13, 0.14, 0.15,
                    0.16, 0.17, 0.18, 0.19, 0.20,
                    0.21, 0.22, 0.23, 0.24, 0.25,
                    0.26, 0.27, 0.28, 0.29, 0.30,
                    0.32, 0.34, 0.36, 0.38, 0.40,
                    0.42, 0.44, 0.46, 0.48, 0.50,
                    0.55, 0.60, 0.65, 0.70, 0.72,
                    0.75, 0.78, 0.80, 0.82, 0.85,
                    0.88, 0.90, 0.92, 0.95,
                ]

            print(f"   Mode: {m}")
            print(f"   Grid size: {len(thr_grid)}")
            print(f"   Source predictions: {full_csv}")

            # Target event density: tie to fetch_days where available
            try:
                fetch_days = int(self.fetch_days or pipeline_cfg.get('fetch_days', 120) or 120)
            except Exception:
                fetch_days = 120
            # Heuristic: for ~120d, 400-1200 events is a useful band for pivot-event.
            target_min_events = int(pipeline_cfg.get('lstm_threshold_target_min_events', 400) or 400)
            target_max_events = int(pipeline_cfg.get('lstm_threshold_target_max_events', 1200) or 1200)
            optimal_events = int(pipeline_cfg.get('lstm_threshold_target_optimal_events', 700) or 700)

            # If timeline-sniper acceptance is enabled, align sweep density targets with the gate.
            # This prevents a catch-22 where the sweep chooses a sparse threshold that then fails acceptance.
            try:
                acc_cfg = (pipeline_cfg.get('timeline_sniper_acceptance', {}) or {})
                if bool(acc_cfg.get('enabled', False)):
                    acc_min_events = int(acc_cfg.get('min_events_thresholded', 0) or 0)
                    acc_min_signals = int(acc_cfg.get('min_signals_predictions', 0) or 0)
                    acc_min_side_frac = float(acc_cfg.get('min_side_frac', 0.0) or 0.0)
                    gate_min = max(acc_min_events, int(0.95 * acc_min_signals) if acc_min_signals > 0 else 0)
                    if gate_min > 0:
                        target_min_events = max(target_min_events, gate_min)
                        target_max_events = max(target_max_events, int(max(target_min_events + 300, target_min_events * 1.6)))
                        optimal_events = max(optimal_events, int((target_min_events + min(target_max_events, int(target_min_events * 2.0))) / 2))
                else:
                    acc_min_side_frac = 0.0
            except Exception:
                acc_min_side_frac = 0.0

            # Load only needed columns for speed (but keep required pivot-event columns if present)
            df_full = pd.read_csv(str(full_csv), low_memory=False)
            if 'timestamp' in df_full.columns:
                df_full['timestamp'] = pd.to_datetime(df_full['timestamp'], errors='coerce', utc=True)

            # Load a baseline pivot-event config for evaluation (no retrain)
            sig_cfg = None
            exec_cfg = None
            try:
                from algorithm.policy.unified_policy_v4_pivot_event import (
                    UnifiedPolicyV4PivotEvent,
                    V4PivotEventSignalConfig,
                    V4PivotEventExecutionConfig,
                    run_backtest_with_costs,
                )
                best_cfg_candidates = [
                    self.run_dir / 'sweep' / 'best_config.json',
                ]
                best_path = next((p for p in best_cfg_candidates if p.exists()), None)
                if best_path is not None:
                    payload = json.load(open(best_path, 'r'))
                    if isinstance(payload, dict) and str(payload.get('engine', '')).strip().lower() == 'v4_pivot_event':
                        sig_cfg = V4PivotEventSignalConfig.from_dict(payload.get('signal_config') or {})
                        exec_cfg = V4PivotEventExecutionConfig.from_dict(payload.get('execution_config') or {})
            except Exception:
                sig_cfg = None
                exec_cfg = None

            if sig_cfg is None:
                try:
                    from algorithm.policy.unified_policy_v4_pivot_event import V4PivotEventSignalConfig

                    sig_cfg = V4PivotEventSignalConfig()
                except Exception:
                    sig_cfg = None
            if exec_cfg is None:
                try:
                    from algorithm.policy.unified_policy_v4_pivot_event import V4PivotEventExecutionConfig

                    exec_cfg = V4PivotEventExecutionConfig()
                except Exception:
                    exec_cfg = None

            det = dict((self.config.get('lstm_signal_detection', {}) or {}))

            rows = []
            best_score = -1e18
            best_thr = None
            best_event_count = 0
            best_metrics: Dict[str, Any] = {}

            for thr in thr_grid:
                try:
                    det_local = dict(det)
                    det_local['pivot_prob_threshold'] = float(thr)

                    # Apply detection schema (recompute signal) on a copy.
                    # This is fast and does NOT run the LSTM.
                    self.config.config.setdefault('lstm_signal_detection', {})
                    self.config.config['lstm_signal_detection'].update(det_local)

                    df_tmp = df_full.copy()
                    df_tmp = self._apply_lstm_signal_schema(df_tmp)
                    df_events = df_tmp[df_tmp['signal'] != 0].copy()
                    event_count = int(len(df_events))

                    # Side balance term (avoid one-sided collapse)
                    n_buy = int((pd.to_numeric(df_events.get('signal'), errors='coerce').fillna(0).astype(int) == 1).sum()) if event_count > 0 else 0
                    n_sell = int((pd.to_numeric(df_events.get('signal'), errors='coerce').fillna(0).astype(int) == -1).sum()) if event_count > 0 else 0
                    min_side_frac_obs = (min(n_buy, n_sell) / max(1, n_buy + n_sell)) if event_count > 0 else 0.0
                    # Score: 0 when fully one-sided, 1 when >= gate (or >=0.5 if no gate)
                    try:
                        side_target = float(acc_min_side_frac) if float(acc_min_side_frac) > 0 else 0.20
                    except Exception:
                        side_target = 0.20
                    side_balance_score = float(np.clip(min_side_frac_obs / max(1e-9, side_target), 0.0, 1.0)) if event_count > 0 else 0.0

                    # Density term
                    if event_count <= 0:
                        density_score = 0.0
                    elif event_count < target_min_events:
                        density_score = max(0.0, 1.0 - (target_min_events - event_count) / max(1, target_min_events))
                    elif event_count > target_max_events:
                        density_score = max(0.0, 1.0 - (event_count - target_max_events) / max(1, target_max_events))
                    else:
                        density_score = 1.0 - abs(event_count - optimal_events) / max(1, (target_max_events - target_min_events))
                        density_score = float(np.clip(density_score, 0.0, 1.0))

                    # Optional pivot-event evaluation term (only if required cols exist)
                    bt_metrics: Dict[str, Any] = {}
                    bt_score = 0.0
                    try:
                        from algorithm.policy.unified_policy_v4_pivot_event import (
                            UnifiedPolicyV4PivotEvent,
                            run_backtest_with_costs,
                        )

                        if sig_cfg is not None and exec_cfg is not None and event_count > 0:
                            policy = UnifiedPolicyV4PivotEvent(signal_config=sig_cfg, execution_config=exec_cfg)
                            sig_df = policy.generate_signals(df_events, verbose=False)
                            bt_metrics = run_backtest_with_costs(
                                sig_df,
                                signal_col='signal',
                                execution_config=exec_cfg,
                                cost_per_trade_pct=float(self.cost_per_trade_pct),
                                slippage_pct=float(self.slippage_pct),
                            )
                            trades = int(bt_metrics.get('trades', 0) or 0)
                            net_pf = float(bt_metrics.get('net_pf', 0.0) or 0.0)
                            pf = float(bt_metrics.get('pf', 0.0) or 0.0)
                            # Trade term is relative to pipeline trade gates
                            try:
                                min_tr = int(getattr(self, 'sweep_signals_min_trades', 200) or 200)
                                max_tr = int(getattr(self, 'sweep_signals_max_trades', 1500) or 1500)
                            except Exception:
                                min_tr, max_tr = 200, 1500
                            trades_clip = float(min(max_tr, max(min_tr, trades)))
                            trades_term = (trades_clip - float(min_tr)) / max(1.0, float(max_tr - min_tr))
                            bt_score = 0.55 * net_pf + 0.25 * pf + 0.20 * trades_term
                    except Exception:
                        bt_metrics = {}
                        bt_score = 0.0

                    # Final score: prefer thresholds that (a) increase events, (b) maintain side balance,
                    # and (c) don’t kill pivot-event PF.
                    # If bt_score is unavailable, fall back to density+balance only.
                    if bt_score > 0:
                        score = (0.50 * bt_score + 0.35 * density_score + 0.15 * side_balance_score)
                    else:
                        score = (0.70 * density_score + 0.30 * side_balance_score)

                    rows.append({
                        'pivot_prob_threshold': float(thr),
                        'events': int(event_count),
                        'density_score': float(density_score),
                        'side_balance_score': float(side_balance_score),
                        'min_side_frac': float(min_side_frac_obs),
                        'n_buy': int(n_buy),
                        'n_sell': int(n_sell),
                        'bt_score': float(bt_score),
                        'score': float(score),
                        'trades': int(bt_metrics.get('trades', 0) or 0),
                        'net_pf': float(bt_metrics.get('net_pf', 0.0) or 0.0),
                        'net_pnl': float(bt_metrics.get('net_pnl', 0.0) or 0.0),
                        'pf': float(bt_metrics.get('pf', 0.0) or 0.0),
                    })

                    if score > best_score:
                        best_score = float(score)
                        best_thr = float(thr)
                        best_event_count = int(event_count)
                        best_metrics = dict(bt_metrics or {})

                    if self.verbose:
                        print(
                            f"   thr={thr:.3f} | events={event_count} | dens={density_score:.2f} | "
                            f"trades={int(bt_metrics.get('trades', 0) or 0)} net_pf={float(bt_metrics.get('net_pf', 0.0) or 0.0):.2f} | score={score:.3f}",
                            flush=True,
                        )
                except Exception as e:
                    if self.verbose:
                        print(f"   ⚠️  thr={thr:.3f} failed: {e}")
                    continue

            if best_thr is None:
                return {"success": False, "reason": "no_valid_thresholds"}

            out_dir = self.run_dir / 'sweep_lstm_threshold'
            out_dir.mkdir(parents=True, exist_ok=True)
            lb = pd.DataFrame(rows).sort_values(['score', 'events'], ascending=[False, False]).reset_index(drop=True)
            lb.to_csv(out_dir / 'leaderboard.csv', index=False)

            best_payload = {
                'best_threshold': float(best_thr),
                'best_score': float(best_score),
                'event_count': int(best_event_count),
                'mode': m,
                'fetch_days': int(fetch_days),
                'source_predictions_csv': str(full_csv),
                'target_events': {
                    'min': int(target_min_events),
                    'max': int(target_max_events),
                    'optimal': int(optimal_events),
                },
                'pivot_event_eval': {
                    'engine': 'v4_pivot_event',
                    'metrics': best_metrics,
                },
            }
            with open(out_dir / 'best_threshold.json', 'w') as f:
                json.dump(best_payload, f, indent=2)

            # Update config in-memory (do not force-save unless auto_apply)
            self.config.config.setdefault('lstm_signal_detection', {})
            self.config.config['lstm_signal_detection']['pivot_prob_threshold'] = float(best_thr)
            if bool(getattr(self, 'auto_apply', False)):
                try:
                    self.config.save_config()
                    print(f"   ✅ Config updated with best threshold (auto_apply)")
                except Exception as e:
                    print(f"   ⚠️  Config save failed: {e}")

            print(f"\n✅ LSTM Threshold Sweep completato!")
            print(f"   Best threshold: {best_thr:.3f}")
            print(f"   Events (after schema): {best_event_count}")
            if best_metrics:
                print(f"   Pivot-event eval: trades={best_metrics.get('trades', 0)} net_pf={best_metrics.get('net_pf', 0.0):.2f}")

            return {"success": True, **best_payload}

        except Exception as e:
            print(f"\n❌ Errore durante LSTM threshold sweep: {e}")
            import traceback
            traceback.print_exc()
            return {"success": False, "reason": "error", "error": str(e)}
    
    
    def _run_labeling_sweep(self, mode: str = "quick") -> Dict[str, Any]:
        """
        Esegue sweep labeling parameters.
        
        Args:
            mode: 'quick' or 'extended'
            
        Returns:
            Dict con risultati sweep
        """
        print(f"\n{'='*60}")
        print(f"🔍 LABELING PARAMETER SWEEP ({mode.upper()})")
        print(f"{'='*60}\n")
        
        try:
            from algorithm.sweep.sweep_labels import run_label_sweep

            # 2026-08-08 — UNA SOLA SORGENTE, e se manca si esce.
            # Prima c'era una catena di ripieghi: 2_features → 1_raw → il
            # `gold_data.csv` di ROOT → `return {'success': False}` e la pipeline
            # proseguiva. Tre difetti in cinque righe:
            #   * il ripiego su 1_raw fa girare lo sweep su un frame SENZA feature,
            #     mentre la produzione etichetta quello CON: si sceglierebbero i
            #     parametri misurando un'altra cosa;
            #   * il ripiego sul `gold_data.csv` di root fa etichettare un asset con
            #     i dati di un ALTRO asset — la stessa classe di contaminazione che
            #     ha fatto pagare a BTC il costo dell'oro per mesi;
            #   * il ritorno `success: False` non ferma nulla: il run prosegue senza
            #     sweep e nessuno se ne accorge.
            # Il file che serve e' uno solo, ed e' quello che la produzione etichetta.
            csv_path = self.paths['run_dir'] / '2_features.csv'
            # Serie su cui lo sweep MISURA, quando un config ne dichiara una diversa
            # da quella che la produzione etichetta. Assente per gli asset nativi:
            # lo sweep misura sul frame nativo e l'atteso vale com'e'. Senza questa
            # riga il blocco piu' sotto sollevava NameError DOPO uno sweep completo:
            # 17 mesi d'oro persi cosi' il 02/09/2026, sweep riusciti e zero label.
            _sweep_src = (self.config.config.get('labelling_data') or {}).get('source_csv')
            if not csv_path.exists():
                raise FileNotFoundError(
                    f"label sweep: manca {csv_path}. E' l'unico ingresso ammesso — "
                    f"e' il frame che la produzione etichetta. Nessun ripiego su "
                    f"1_raw.csv (senza feature) ne' sul gold_data.csv di root (di un "
                    f"altro asset). Eseguire prima lo step delle feature.")
            
            # Optional override: if not explicitly set, let sweep_labels.py use per-mode defaults
            # (e.g., full=280 bayesian trials, extended=150, auto=80, quick=15).
            pipeline_cfg = self.config.get("training", {}).get("pipeline", {})
            n_trials = None
            if isinstance(pipeline_cfg, dict) and 'sweep_labeling_trials' in pipeline_cfg:
                n_trials = pipeline_cfg.get('sweep_labeling_trials')
            
            result = run_label_sweep(
                csv_path=str(csv_path),
                mode=mode,
                auto_save=True,
                # auto_apply e' stato RIMOSSO dallo sweep il 2026-08-08 (scriveva la
                # SSOT condivisa di gold spot con una copia incompleta della mappa).
                # I pick si applicano qui sotto, al config DEL RUN.
                auto_apply=False,
                n_trials=n_trials,
                # 2026-08-08 — il config DEL RUN e' la base su cui lo sweep valuta.
                # Senza, lo sweep misurava col config root: `strict_alternation`
                # spenta li' e accesa qui, quindi contava 248 pivot dove la
                # produzione ne consegnava 196 (gold_mgc 202512), e lo scarto era
                # sistematico su 14 mesi su 14. Ora chi valuta e chi esegue
                # costruiscono il config con la stessa mappa, sopra la stessa base.
                base_config=self.config.config,
            )

            # Il risultato viene preso dal VALORE DI RITORNO, non dai file in
            # storage/label_sweep/: quelli hanno nomi fissi (best_config_<mode>.json)
            # e due asset che sweepano insieme si sovrascriverebbero. Leggendo il
            # ritorno in-processo, due sweep in parallelo restano indipendenti.
            # Previsione dello sweep sul mese intero: quanti pivot produrra' la
            # configurazione promossa. La legge il cancello di coerenza in
            # `_generate_frozen_multiscale_labels`, che si assicura che la
            # produzione ne generi ESATTAMENTE quel numero.
            _bm = (result or {}).get('best_metrics_full_month') or {}
            _att = _bm.get('n_total')
            if _att is None:
                raise RuntimeError(
                    "label sweep: manca `best_metrics_full_month.n_total` nel risultato. "
                    "E' il termine di paragone del cancello di coerenza sweep↔produzione: "
                    "senza, le label verrebbero prodotte senza che nessuno verifichi che "
                    "siano quelle scelte. Aggiornare algorithm/sweep/sweep_labels.py.")
            self._label_sweep_expected_pivots = int(_att)
            print(f"   📐 lo sweep prevede {int(_att)} pivot sul mese intero — il cancello "
                  f"di coerenza verifichera' che la produzione ne generi esattamente questi")

            best = (result or {}).get('best_config') or {}
            if not best:
                # 2026-08-08 — era `if best:` e basta: senza vincitore non si
                # scriveva nulla, il run proseguiva e allenava con le label del
                # config base. Uno sweep che non produce un pick non e' uno sweep
                # riuscito senza risultato: e' uno sweep fallito.
                raise RuntimeError(
                    "label sweep: nessuna configurazione promossa. Il run si ferma: "
                    "proseguire significherebbe etichettare con i parametri del "
                    "template invece che con quelli scelti per questo mese.")
            if True:
                run_sweep_dir = self.paths['run_dir'] / 'label_sweep'
                run_sweep_dir.mkdir(parents=True, exist_ok=True)
                payload = {
                    'train_id': str(self.train_id),
                    'asset': str(getattr(self, 'asset', 'gold')),
                    'mode': mode,
                    'csv': str(csv_path),
                    'swept_at': datetime.now(timezone.utc).isoformat(),
                    'result': result,
                }
                tmp = run_sweep_dir / 'result.json.tmp'
                tmp.write_text(json.dumps(payload, indent=1, default=str))
                tmp.replace(run_sweep_dir / 'result.json')

                # Applicazione dei pick al config DEL RUN, con la stessa mappa che
                # usa il valutatore dello sweep: le chiavi che il labeller legge
                # davvero. 2026-08-08: la mappa e' un modulo (`label_picks`), non
                # piu' un simbolo dentro uno script — le copie a mano che erano
                # nate accanto ad essa sono la causa dello scarto sweep/produzione.
                from algorithm.labelling.label_picks import apply_picks
                applied = apply_picks(self.config.config, best)

                # Guardia: il config del run si scrive, la SSOT condivisa di gold
                # spot mai. Un run lanciato senza --config userebbe quel path.
                _cfg_p = Path(getattr(self.config, 'config_path', '') or '').resolve()
                _shared = (Path(__file__).resolve().parent.parent
                           / 'config' / 'global_config.json').resolve()
                if _cfg_p == _shared:
                    raise RuntimeError(
                        "label sweep: i pick andrebbero scritti nella "
                        "config/global_config.json CONDIVISA. Rilanciare con "
                        "--config run-scoped.")
                self.config.save_config()
                print(f"   ✅ {len(applied)} chiavi di labelling applicate al config "
                      f"del run ({_cfg_p})")
                for k, v in sorted(applied.items()):
                    print(f"      {k} = {v!r}")

                # SERIE-LABEL (31/08/2026): quando lo sweep misura su una serie
                # DIVERSA da quella che la produzione etichetta, il suo `n_total`
                # non è più un termine di paragone valido — conta i pivot
                # dell'altra serie. Misurato su 202606 con lo STESSO identico
                # config: 579 pivot sulla serie-label (spot, liscia) contro 727
                # sul nativo (MGC, rumoroso). Il cancello di coerenza fermava
                # tutti e 14 i mesi su un falso positivo (29/08).
                # Il cancello NON si indebolisce: si rimisura l'atteso qui, col
                # config appena scritto (pick già applicati) e col detector
                # canonico, sul frame NATIVO — la serie che la produzione
                # etichetta davvero. Restano coperti entrambi i casi che il
                # cancello esiste per prendere: config divergente (il ricalcolo
                # darebbe un numero diverso da quello prodotto) e labeller
                # diverso (il detector canonico non riprodurrebbe il conteggio).
                if _sweep_src:
                    from algorithm.labelling.pivots_sg_atr import detect_pivots_sg_atr
                    _nat_p = self.paths['run_dir'] / '2_features.csv'
                    _piv = detect_pivots_sg_atr(
                        pd.read_csv(_nat_p, low_memory=False), self.config.config)
                    _n_nat = int(pd.to_numeric(_piv.get('is_min', 0), errors='coerce').fillna(0).sum()
                                 + pd.to_numeric(_piv.get('is_max', 0), errors='coerce').fillna(0).sum())
                    self._label_sweep_expected_pivots = _n_nat
                    print(f"   📐 serie-label: atteso RIMISURATO sul frame nativo col config "
                          f"promosso → {_n_nat} pivot (lo sweep ne prevedeva {int(_att)} sulla "
                          f"serie-label: serie diverse, conteggi diversi per costruzione)")

            print(f"\n✅ Labeling Sweep completato!")

            return result
            
        except Exception:
            # 2026-08-08 — i due rami che c'erano qui (`ImportError` e `Exception`)
            # stampavano e ritornavano `{'success': False}`. Il chiamante non lo
            # guarda: il run proseguiva e allenava con le label del template, cioe'
            # su un problema diverso da quello scelto per il mese, senza che nulla
            # lo segnalasse. Un ingresso mancante o uno sweep fallito devono
            # fermare il run — e' la regola «niente fallback silenziosi».
            print("❌ label sweep fallito — il run si ferma (nessun ripiego).")
            raise
    
    def _load_latest_complete_state(self) -> pd.DataFrame:
        """
        Carica lo stato più completo disponibile da storage.
        
        Priorità:
        1. CSV run corrente (storage/runs/TRAIN_20250530/6_meta_predictions.csv)
        2. CSV run corrente step precedenti (5_gbm, 4_lstm, 3_labels, etc)
        3. CSV root (gold_data.csv)
        
        Returns:
            DataFrame con tutte le colonne disponibili fino all'ultimo step completato
        """
        # Strict mode: forbid fallbacks outside the current run dir.
        # This prevents accidentally resuming from root gold_data.csv or other external artifacts.
        pipeline_cfg = self.config.get('training', {}).get('pipeline', {})
        strict_run_artifacts = bool(pipeline_cfg.get('strict_run_artifacts', False))

        # When fetch is disabled and strict artifacts are enabled, an empty run dir
        # is a common footgun (especially with use_end_date-derived train_id folders).
        # To keep strict semantics (only read from the current run dir), we *bootstrap*
        # by copying the minimal required CSV artifact into this run dir.
        try:
            fetch_data_enabled = bool(pipeline_cfg.get('fetch_data', False))
        except Exception:
            fetch_data_enabled = False

        try:
            eng_norm = str(getattr(self, 'unified_policy_engine', '') or '').strip().lower()
        except Exception:
            eng_norm = ''

        # Determine whether we need bar-space artifacts (raw/features/labels) or can start from event-space.
        needs_bar_space = bool(
            getattr(self, 'enable_features', False)
            or getattr(self, 'enable_labels', False)
            or getattr(self, 'enable_lstm', False)
            or getattr(self, 'enable_lstm_predictions', False)
        )

        def _run_dir_has_any_csv(run_dir: Path) -> bool:
            try:
                if any(run_dir.glob('*.csv')):
                    return True
            except Exception:
                pass
            try:
                data_dir = run_dir / 'data'
                if data_dir.exists() and any(data_dir.glob('*.csv')):
                    return True
            except Exception:
                pass
            return False

        if strict_run_artifacts and (not fetch_data_enabled):
            try:
                run_dir = Path(self.paths['run_dir'])
                if not _run_dir_has_any_csv(run_dir):
                    print(
                        "🔒 Strict run artifacts enabled: empty run dir will NOT be bootstrapped "
                        "from storage/latest, active runs, or other train_ids."
                    )
            except Exception:
                pass

        # Restore artifacts from ZIP archives in the run dir (and its
        # subdirectories such as scorecard/).  Each missing CSV/JSON file is
        # extracted individually so that partially-extracted runs are completed
        # without overwriting files that already exist.
        if strict_run_artifacts:
            try:
                run_dir = Path(self.paths['run_dir'])
                import zipfile

                _RESTORABLE_EXTS = {'.csv', '.json'}

                def _restore_zips_in(directory: Path, target_dir: Path) -> list[str]:
                    """Extract missing CSV/JSON files from ZIPs in *directory* into *target_dir*."""
                    restored: list[str] = []
                    try:
                        zip_paths = sorted(directory.glob('*.zip'))
                    except Exception:
                        return restored
                    for zp in zip_paths:
                        try:
                            with zipfile.ZipFile(zp, 'r') as z:
                                for member in z.namelist():
                                    if not isinstance(member, str):
                                        continue
                                    if Path(member).suffix.lower() not in _RESTORABLE_EXTS:
                                        continue
                                    out_name = Path(member).name
                                    out_path = target_dir / out_name
                                    if out_path.exists():
                                        continue
                                    out_path.parent.mkdir(parents=True, exist_ok=True)
                                    with z.open(member) as src, open(out_path, 'wb') as dst:
                                        dst.write(src.read())
                                    restored.append(str(out_path.relative_to(run_dir)))
                        except Exception:
                            continue
                    return restored

                all_restored: list[str] = []
                # Root-level ZIPs (1_raw.zip, 3_labels.zip, etc.)
                all_restored.extend(_restore_zips_in(run_dir, run_dir))
                # Subdirectory ZIPs (scorecard/scorecard.zip, etc.)
                try:
                    for sub in sorted(run_dir.iterdir()):
                        if sub.is_dir() and not sub.name.startswith('.'):
                            all_restored.extend(_restore_zips_in(sub, sub))
                except Exception:
                    pass

                if all_restored:
                    display = all_restored[:15]
                    print(f"📦 Restored {len(all_restored)} artifact(s) from zip: {', '.join(display)}")
            except Exception:
                pass

        def _resolve_latest_lstm_predictions_csv() -> Optional[Path]:
            """Resolve the best available 4_lstm_predictions.csv.

            Order:
            1) Current run_dir (if present)
            """
            try:
                p = self.paths['run_dir'] / '4_lstm_predictions.csv'
                if p.exists():
                    return p
            except Exception:
                pass

            return None

        csv_candidates = []

        # Sweep-only presets should start from the correct artifact:
        # - v4_pivot_event: 4_lstm_events.csv (event rows)
        # - legacy: 4_lstm_predictions.csv
        def _resolve_latest_lstm_events_csv() -> Optional[Path]:
            """Resolve the best available 4_lstm_events.csv.

            Order:
            1) Current run_dir thresholded (4_lstm_events_thresholded.csv)
            2) Current run_dir canonical (4_lstm_events.csv)
            """
            try:
                p = self.paths['run_dir'] / '4_lstm_events_thresholded.csv'
                if p.exists():
                    return p
                p = self.paths['run_dir'] / '4_lstm_events.csv'
                if p.exists():
                    return p
            except Exception:
                pass

            return None

        try:
            if (
                (bool(getattr(self, 'enable_sweep_signals', False)) or bool(getattr(self, 'enable_generate_signals', False)))
                and not bool(getattr(self, 'enable_lstm_predictions', False))
            ):
                if eng_norm == 'v4_pivot_event':
                    ev = _resolve_latest_lstm_events_csv()
                    if ev is not None:
                        csv_candidates.append(ev)
                else:
                    lstm_pred = _resolve_latest_lstm_predictions_csv()
                    if lstm_pred is not None:
                        csv_candidates.append(lstm_pred)
        except Exception:
            pass

        # Lista CSV in ordine di completezza (dal più completo al meno)
        # IMPORTANT:
        # - 4_lstm_events.csv is an *events-only* dataset.
        # - When generating labels or training LSTM, we must operate on the full bar-space timeline
        #   (2_features.csv / 3_labels.csv), not on events-only rows.
        # needs_bar_space already computed above

        if eng_norm == 'v4_pivot_event':
            if needs_bar_space:
                # Prefer the latest bar-space artifact.
                csv_candidates.extend([
                    self.paths['run_dir'] / '3_labels.csv',
                    self.paths['run_dir'] / '2_features.csv',
                    self.paths['run_dir'] / '1_raw.csv',
                    # As a last resort, allow loading later-stage artifacts.
                    self.paths['run_dir'] / '5_signals.csv',
                    self.paths['run_dir'] / '6_meta_predictions.csv',
                    self.paths['run_dir'] / '5_gbm_predictions.csv',
                    self.paths['run_dir'] / '4_lstm_events.csv',
                ])
            else:
                # Post-LSTM / sweep-only runs can start from event-space.
                # Prefer thresholded events (used by generate_signals and backtest)
                # over the unthresholded version.
                csv_candidates.extend([
                    self.paths['run_dir'] / '6_meta_predictions.csv',
                    self.paths['run_dir'] / '5_gbm_predictions.csv',
                    self.paths['run_dir'] / '4_lstm_events_thresholded.csv',
                    self.paths['run_dir'] / '4_lstm_events.csv',
                    self.paths['run_dir'] / '5_signals.csv',
                    self.paths['run_dir'] / '3_labels.csv',
                    self.paths['run_dir'] / '2_features.csv',
                    self.paths['run_dir'] / '1_raw.csv',
                ])
        else:
            csv_candidates.extend([
                self.paths['run_dir'] / '6_meta_predictions.csv',
                self.paths['run_dir'] / '5_gbm_predictions.csv',
                self.paths['run_dir'] / '4_lstm_predictions.csv',
                self.paths['run_dir'] / '3_labels.csv',
                self.paths['run_dir'] / '2_features.csv',
                self.paths['run_dir'] / '1_raw.csv',
            ])

        for csv_path in csv_candidates:
            if csv_path.exists():
                print(f"📂 Carico stato da: {csv_path}")
                df = pd.read_csv(csv_path, low_memory=False)
                if 'timestamp' in df.columns:
                    df['timestamp'] = pd.to_datetime(df['timestamp'], utc=True)
                    df = df.set_index('timestamp')
                print(f"✅ Caricati {len(df)} record con {len(df.columns)} colonne")

                # Enforce configured end bounds even when fetch_data is disabled.
                # This keeps use_end_date/month-cutoff semantics consistent across fresh fetch and resume.
                try:
                    use_end_date = bool(self.config.get('training.use_end_date', False))
                except Exception:
                    use_end_date = False
                try:
                    use_month_cutoff = bool(self.config.get('training.pipeline.get_gold_data_month_start', False))
                except Exception:
                    use_month_cutoff = False

                end_utc = None
                if use_end_date:
                    try:
                        end_date_str = self.config.get('training.end_date', None)
                        if end_date_str:
                            end_utc = pd.to_datetime(end_date_str, utc=True)
                    except Exception:
                        end_utc = None
                elif use_month_cutoff:
                    end_utc = self._training_end_from_active_train_id()
                    if end_utc is None:
                        try:
                            now_utc = datetime.now(timezone.utc)
                            month_start = now_utc.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
                            end_utc = pd.to_datetime(month_start, utc=True) - pd.Timedelta(minutes=1)
                        except Exception:
                            end_utc = None

                if end_utc is not None and use_month_cutoff:
                    try:
                        derived_from_train_id = self._training_end_from_active_train_id()
                        if derived_from_train_id is not None:
                            end_utc = derived_from_train_id
                        else:
                            month_start = end_utc.to_pydatetime().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
                            end_utc = pd.to_datetime(month_start, utc=True) - pd.Timedelta(minutes=1)
                    except Exception:
                        pass

                if end_utc is not None and isinstance(df.index, pd.DatetimeIndex):
                    try:
                        before_n = len(df)
                        df = df.loc[df.index <= end_utc].copy()
                        after_n = len(df)
                        if after_n < before_n:
                            print(f"⏱️  Applied training end cutoff: kept {after_n}/{before_n} rows (end_utc={end_utc})")
                    except Exception:
                        pass
                
                # Log colonne chiave presenti
                key_cols = ['lstm_pivot_prob', 'lstm_confidence_weight', 'gbm_signal', 'gbm_confidence', 'meta_signal']
                present = [c for c in key_cols if c in df.columns]
                if present:
                    print(f"   🔑 Colonne chiave presenti: {', '.join(present)}")

                # If we're loading an early-stage artifact but it already contains later-stage columns,
                # warn about potential schema drift from a previous run.
                if csv_path.name in {'1_raw.csv', '2_features.csv'} and present:
                    # Only warn when these columns are materially populated.
                    populated = []
                    try:
                        for c in present:
                            try:
                                s = pd.to_numeric(df[c], errors='coerce')
                                nn = float(s.notna().mean()) if len(s) else 0.0
                            except Exception:
                                nn = float(df[c].notna().mean()) if c in df.columns and len(df) else 0.0
                            if nn >= 0.01:
                                populated.append(c)
                    except Exception:
                        populated = []

                    if populated:
                        print(
                            "   ⚠️  Warning: stai riusando un artifact early-stage ("
                            f"{csv_path.name}) che contiene colonne downstream POPOLATE ({', '.join(populated)}).\n"
                            "      Questo di solito indica riuso di una run precedente con schema drift.\n"
                            "      Consiglio: rigenera features (training.pipeline.calculate_features=true) "
                            "oppure elimina 2_features.csv nella run e rilancia."
                        )

                        # ✅ Safety: drop downstream prediction columns from early-stage artifacts.
                        # This prevents accidental leakage and makes the pipeline resumable without requiring a refetch.
                        try:
                            downstream_prefixes = ('lstm_', 'gbm_', 'meta_')
                            extra_downstream = {
                                'signal', 'confidence',
                                'final_signal', 'final_confidence',
                            }
                            to_drop = [
                                c for c in df.columns
                                if (isinstance(c, str) and (c.startswith(downstream_prefixes) or c in extra_downstream))
                            ]
                            if to_drop:
                                df = df.drop(columns=to_drop, errors='ignore')
                                print(
                                    "   🧹 Sanitized early-stage artifact: removed downstream columns: "
                                    + ", ".join(sorted(to_drop))
                                )
                        except Exception as _e:
                            # Non-blocking: keep the warning only
                            pass
                
                return df
        
        # Nessun CSV trovato
        if strict_run_artifacts:
            existing = sorted([p.name for p in self.paths['run_dir'].glob('*.csv')])
            raise FileNotFoundError(
                "No run artifacts found to resume from (strict_run_artifacts=true). "
                f"Run dir: {self.paths['run_dir']} | Existing CSVs: {existing}"
            )

        print(f"⚠️  Nessun CSV trovato in storage o root")
        return pd.DataFrame()
    
    def _save_incremental_state(self, df: pd.DataFrame, step_name: str, step_number: int) -> None:
        """
        Salva stato incrementale dopo ogni step completato.
        
        Args:
            df: DataFrame corrente con tutte le colonne fino a questo step
            step_name: Nome step (es: 'raw', 'features', 'labels', 'lstm_predictions', etc)
            step_number: Numero progressivo (1, 2, 3, ...)
        """
        # Salva in run_dir con numero progressivo
        csv_path = self.paths['run_dir'] / f"{step_number}_{step_name}.csv"
        df_save = df.copy()
        
        # Reset index se è timestamp
        if isinstance(df_save.index, pd.DatetimeIndex):
            df_save = df_save.reset_index()
        
        df_save.to_csv(csv_path, index=False)
        print(f"   💾 Salvato: {csv_path.name} ({len(df_save)} rows, {len(df_save.columns)} cols)")
        
        # Aggiorna registry (passa solo step_name, non status)
        self._update_registry(step_name)
    
    # ==========================================
    # PIPELINE COMPLETA
    # ==========================================

    def run(self) -> Dict[str, Any]:
        """
        Esegue pipeline completa.
        
        Returns:
            Dict con risultati pipeline
        """
        import time as _time
        _t0_pipeline = datetime.now()

        results = {
            'train_id': self.train_id,
            'success': False,
            'steps_completed': [],
            'errors': []
        }
        
        try:
            # Caricamento stato più completo disponibile.
            # IMPORTANT: when starting from scratch with fetch enabled, do not require
            # any prior run artifacts (strict_run_artifacts may be true).
            df = pd.DataFrame()
            if not self.enable_fetch:
                df = self._load_latest_complete_state()
                if df.empty:
                    # ERRORE: CSV mancante e fetch disabilitato
                    raise FileNotFoundError(
                        f"❌ Nessun CSV trovato e fetch disabilitato\n"
                        f"   Abilita training.pipeline.fetch_data=true in config per scaricare dati."
                    )
            else:
                # Optional: try to resume if artifacts exist, but never fail here.
                try:
                    df = self._load_latest_complete_state()
                except Exception:
                    df = pd.DataFrame()

            # Step 1: Fetch (se abilitato, sovrascrive df)
            if self.enable_fetch:
                df = self.step_fetch_data()
                if not df.empty:
                    self._save_incremental_state(df, 'raw', 1)
                    results['steps_completed'].append('fetch')
                    self._queued_step_disables.append('fetch_data')
            
            # Step 1: Fetch + Features (combined into raw data preparation)
            if not df.empty and self.enable_features:
                df = self.step_calculate_features(df)
                # Features are now part of step 2 output
                results['steps_completed'].append('features')
                self._queued_step_disables.append('calculate_features')
            
            # Step 2: Labels (for LSTM training)
            if not df.empty and self.enable_labels:
                df = self.step_generate_labels(df)
                results['steps_completed'].append('labels')
                self._queued_step_disables.append('generate_labels')
            
            # Step 3A: LSTM Sweep PRE (before training)
            if not df.empty and self.enable_sweep_lstm_pre:
                sweep_result = self._run_lstm_sweep(mode=self.sweep_lstm_pre_mode)
                if sweep_result.get('success', False):
                    results['steps_completed'].append('sweep_lstm_pre')
                    self._queued_step_disables.append('sweep_lstm_pre')
                else:
                    print(f"   ⚠️  LSTM PRE sweep non completato - flag NON disabilitato")
            
            # Step 3: LSTM Training
            if not df.empty and self.enable_lstm:
                try:
                    df = self.step_train_lstm(df)
                    results['steps_completed'].append('lstm')
                    self._queued_step_disables.append('train_lstm')
                except Exception as e:
                    print(f"\n❌ LSTM training fallito: {e}")
                    print(f"   ⚠️  Flag 'train_lstm' NON disabilitato - correggi errori e riprova")
                    # Non continuare con predictions se training fallito
                    raise
            
            # Step 3B: LSTM Predictions → 4_lstm_predictions.csv
            if not df.empty and self.enable_lstm_predictions:
                df = self.step_generate_lstm_predictions(df)
                results['steps_completed'].append('lstm_predictions')
                self._queued_step_disables.append('generate_lstm_predictions')
            
            # Step 3B.1: Cross-artifact semantic audit (BLOCKING)
            # Validates SSOT contract across 4_lstm_predictions.csv and
            # 4_lstm_events_thresholded.csv before proceeding.
            if 'lstm_predictions' in results['steps_completed']:
                try:
                    from tools.audit_semantics import audit_semantics
                    # Default: NON-blocking (pipeline should complete so we can inspect artifacts).
                    # Users can opt-in to strict behavior via:
                    #   training.pipeline.semantics_audit.blocking=true
                    try:
                        _pipe_cfg = (self.config.get('training', {}) or {}).get('pipeline', {}) or {}
                        _audit_cfg = (_pipe_cfg.get('semantics_audit', {}) or {}) if isinstance(_pipe_cfg, dict) else {}
                        _sem_blocking = bool(_audit_cfg.get('blocking', False))
                    except Exception:
                        _sem_blocking = False
                    # IMPORTANT: this audit must use the same action_mode used by the
                    # LSTM event schema / signal generation, otherwise contrarian runs
                    # will fail despite being internally consistent.
                    try:
                        from algorithm.utils.pivot_semantics import ActionMode
                        det_cfg = self.config.get('lstm_signal_detection', {})
                        action_mode = str((det_cfg or {}).get('action_mode', 'label') or 'label').strip().lower()
                        audit_mode = ActionMode(action_mode)
                    except Exception:
                        audit_mode = 'label'
                    audit_semantics(self.run_dir, raise_on_fail=_sem_blocking, mode=audit_mode)
                    results['steps_completed'].append('audit_semantics')
                except RuntimeError as e:
                    results['errors'].append(f"audit_semantics failed: {e}")
                    if _sem_blocking:
                        raise
                    print(f"\n⚠️  audit_semantics failed (non-blocking): {e}")
            
            # DEPRECATED: LSTM Threshold Sweep removed from blessed pipeline
            # The blessed pipeline is: pre_sweep → train_lstm → sweep_signals
            # Threshold sweep is now integrated into pre_sweep (event quality)
            # and sweep_signals (policy optimization).
            # The old sweep_lstm_threshold logic has been deprecated.
            
            # Step 3C: LSTM Threshold Sweep (DEPRECATED - commented out)
            # if not df.empty and self.enable_sweep_lstm_threshold:
            #     sweep_result = self._run_lstm_threshold_sweep(mode=self.sweep_lstm_threshold_mode)
            #     ... (implementation removed - see git history if needed)

            # Step 3D: Pivot Calibration (Phase 2B)
            # Fit PivotCalibrator on validation-split pivot probabilities and save
            # calibration.json + thresholds_by_regime.json into run_dir.
            if 'lstm_predictions' in results['steps_completed']:
                try:
                    self._step_fit_pivot_calibrator()
                    results['steps_completed'].append('pivot_calibration')
                except Exception as _cal_err:
                    print(f"\n⚠️  Pivot calibration failed (non-blocking): {_cal_err}")
                    results['errors'].append(f"pivot_calibration: {_cal_err}")
            
            # Step 3E: Dual-Engine Sweep (opt-in, non-blocking)
            if 'lstm_predictions' in results['steps_completed'] and self.enable_dual_engine_sweep:
                try:
                    self._step_dual_engine_sweep()
                    results['steps_completed'].append('dual_engine_sweep')
                except Exception as _de_err:
                    print(f"\n⚠️  Dual-engine sweep failed (non-blocking): {_de_err}")
                    results['errors'].append(f"dual_engine_sweep: {_de_err}")

            # ========================================================================
            # POST-LSTM PIPELINE V3.0 (LSTM-only, GBM disabled)
            # Sequence: 4_lstm_predictions.csv → sweep → 5_signals.csv → backtest
            # ========================================================================
            
            # V3.0 Step 1: GSO sweep (Gold Sweep Optimizer — replaces sweep_signals)
            # Finds optimal (buy_min_prob, sell_min_prob, forbidden_hours) via IS sweep
            # gated by OOS stability. Writes sweep/BEST_CONFIG.json (GSO schema).
            if not df.empty and self.enable_sweep_signals:
                if bool(getattr(self, 'defer_sweep_signals_to_pre_live_simulator', False)):
                    print("   ⏭️  gso deferred (training.pipeline.defer_sweep_signals_to_pre_live_simulator=true)")
                    results['steps_completed'].append('gso_deferred')
                else:
                    gso_result = self._step_gso()
                    if gso_result.get('success', False):
                        results['steps_completed'].append('sweep_signals')
                        self._queued_step_disables.append('sweep_signals')
                    else:
                        err = gso_result.get('error', 'unknown error')
                        results['errors'].append(f"gso failed: {err}")
                        print(f"   ⚠️  GSO non completato — flag NON disabilitato")
                        if self.fail_fast:
                            raise RuntimeError(f"gso failed: {err}")
            
            # V3.0 Step 2: Generate Signals → 5_signals.csv
            # Uses best config from sweep (or defaults if no sweep)
            if not df.empty and self.enable_generate_signals:
                gen_result = self._step_generate_signals_v3()
                if gen_result.get('success', False):
                    results['steps_completed'].append('generate_signals')
                    self._queued_step_disables.append('generate_signals')
                else:
                    err = gen_result.get('error', 'unknown error')
                    results['errors'].append(f"generate_signals failed: {err}")
                    print(f"   ⚠️  Generate signals non completato - backtest verrà skip")
                    # Avoid running backtest on missing/invalid signals.
                    self.enable_backtest = False
                    if self.fail_fast:
                        raise RuntimeError(f"generate_signals failed: {err}")

            # V3.0 Step 3: Run Backtest → 6_backtest_results.json
            if not df.empty and self.enable_backtest:
                bt_result = self._step_run_backtest_v3()
                if bt_result.get('success', False):
                    results['steps_completed'].append('backtest')
                    self._queued_step_disables.append('run_backtest')
                else:
                    err = bt_result.get('error', 'unknown error')
                    results['errors'].append(f"backtest failed: {err}")
            
            # V3.0 Step 6b — DEPRECATO 2026-07-29 (decisione esplicita: UN SOLO GBM,
            # quello di SIZING in algorithm/sizing/). Il signal-confidence GBM
            # (gbm_prob, win-probability, solo display UI) e' rimosso dalla pipeline:
            #   * misurato col protocollo congela-poi-misura: AUC causale 0,522 su gold
            #     (dentro il null circolare 6/7 mesi) e 0,491 su MGC (dentro 6/6) —
            #     l'apparente abilita' era un peek di 1-4 minuti sulla barra d'ingresso
            #     (agganciava feature note solo alla chiusura, con ingresso all'apertura);
            #   * su MGC lo scoring non e' comunque mai atterrato (nessun gbm_prob nei
            #     trade, nessun file di soglie).
            # Il backend legge pos.get('gbm_prob') e degrada a None senza errori.
            # Storia: Direction-GBM rimossa 2026-07-21 (coin-flip); confidence-GBM
            # deprecata oggi; resta SOLO il sizing S1d (net-GBM), che va ricostruito
            # su dati MGC (oggi il suo dataset e' gold spot).

            # V3.0 Step 4: Run Audit → 7_audit_result.json
            # Non-blocking: audit is observability only, never fails the pipeline.
            if self.enable_audit:
                audit_out = self._step_run_audit()
                results['steps_completed'].append('audit')
                self._queued_step_disables.append('run_audit')
                if audit_out.get('audit'):
                    results['audit'] = audit_out['audit']
            
            # Salva risultati training nel TRAIN_ID
            if not df.empty and len(results['steps_completed']) > 0:
                print(f"\n╔{'═'*62}╗")
                print(f"║  💾  Salvataggio risultati training{'':<28}║")
                print(f"╚{'═'*62}╝")

                completed_steps = set(results.get('steps_completed', []) or [])
                dataset_changing_steps = {
                    'fetch',
                    'features',
                    'labels',
                    'lstm',
                    'lstm_predictions',
                }
                should_update_root_csv = bool(completed_steps & dataset_changing_steps)
                
                # Salva il dataset finale con il nome coerente col target mode attivo.
                if 'lstm' in results['steps_completed']:
                    final_pred_name = "lstm_predictions.csv"
                    self._save_csv(df, final_pred_name, step_number=4)
                
                # Aggiorna registry
                self._update_registry("lstm_training")
                
                # Manifest finale
                manifest_final = self._compute_manifest(df, "complete")
                manifest_final['steps_completed'] = results['steps_completed']
                self._save_manifest(manifest_final, "complete")

                print(f"✅ Dataset finale: {len(df)} rows, {len(df.columns)} columns")

                # ── PRODUCTION PIPELINE HOOK (winner path GW_ELITE_PRO_V2) ──
                # If `pipeline.run_production_pipeline_after_train` is true in
                # config (or env var GOLD_TRAIN_RUN_PRODUCTION_PIPELINE=1),
                # automatically execute scripts/production_pipeline.sh on the
                # current train_id. This produces the same canonical output as
                # GW_ELITE_PRO_V2 / 320 trade pipeline. See docs/PRODUCTION_V1_CANONICAL.md.
                try:
                    _run_prod = bool(
                        self.config.get('training', {}).get('pipeline', {}).get(
                            'run_production_pipeline_after_train', False
                        )
                        or str(os.environ.get('GOLD_TRAIN_RUN_PRODUCTION_PIPELINE', '')
                               ).strip().lower() in ('1', 'true', 'yes')
                    )
                except Exception:
                    _run_prod = False
                if _run_prod:
                    try:
                        import subprocess as _sub
                        _root = Path(__file__).resolve().parent.parent
                        _script = _root / 'scripts' / 'production_pipeline.sh'
                        if _script.exists():
                            print(f"\n🚀 Auto-running production_pipeline.sh on {self.train_id}...")
                            _sub.run(
                                ['bash', str(_script), str(self.train_id)],
                                cwd=str(_root), check=False
                            )
                        else:
                            print(f"⚠️  production_pipeline.sh not found at {_script}")
                    except Exception as _e:
                        print(f"⚠️  production_pipeline.sh invocation failed: {_e}")
                
                # Legacy convenience: update root gold_data.csv only in legacy "always" mode.
                if should_update_root_csv and self._should_touch_legacy_pointers('training'):
                    root_csv = Path('gold_data.csv')
                    df_save = df.copy()
                    if isinstance(df_save.index, pd.DatetimeIndex):
                        df_save = df_save.reset_index()
                    df_save.to_csv(root_csv, index=False)
                    print(f"   📄 Aggiornato {root_csv} (legacy) ({len(df_save)} rows, {len(df_save.columns)} cols)")
                elif should_update_root_csv:
                    print(f"   ⏭️  Root CSV non aggiornato (legacy_pointers_mode={self.legacy_pointers_mode})")
                else:
                    print(f"   ⏭️  Root CSV non aggiornato (nessun passo che modifica il dataset)")
            
            results['success'] = (len(results.get('errors', [])) == 0)
            # Keep returned results consistent with any runtime train_id updates.
            results['train_id'] = self.train_id
            
            # NOTE: Root CSV saving handled above (and skipped for sweep/backtest-only runs)
            
            _dt_total = (datetime.now() - _t0_pipeline).total_seconds()
            _elapsed_str = (f"{int(_dt_total//60)}m {int(_dt_total%60)}s" if _dt_total >= 60 else f"{_dt_total:.1f}s")
            _W = 64
            _ok = results['success']
            _sep = f"║  {'─'*(_W-6)}  ║"
            print(f"\n╔{'═'*(_W-2)}╗")
            if _ok:
                print(f"║  🏆  PIPELINE COMPLETATA CON SUCCESSO{'':<25}║")
            else:
                print(f"║  ⚠️   PIPELINE COMPLETATA CON ERRORI{'':<26}║")
            print(f"╠{'═'*(_W-2)}╣")
            print(f"║  🎯  {self.train_id:<57}║")
            print(f"║  ⏱️   Elapsed : {_elapsed_str:<46}║")
            _steps_str = ', '.join(results['steps_completed']) or '(none)'
            # Wrap steps at ~57 chars
            _words = _steps_str.split(', ')
            _line = ''
            _lines = []
            for _w in _words:
                if _line and len(_line) + len(_w) + 2 > 55:
                    _lines.append(_line.rstrip(', '))
                    _line = _w + ', '
                else:
                    _line += _w + ', '
            if _line: _lines.append(_line.rstrip(', '))
            print(f"╠{'═'*(_W-2)}╣")
            print(f"║  📋  Steps{'':<52}║")
            for _l in _lines:
                print(f"║       {_l:<56}║")
            print(f"╠{'═'*(_W-2)}╣")
            if not df.empty:
                print(f"║  📊  Dataset  {len(df):>7,} rows × {len(df.columns):>3} cols{'':<22}║")
            print(f"║  💾  {str(self.run_dir)[:57]:<57}║")
            if _ok:
                print(f"╠{'═'*(_W-2)}╣")
                print(f"║  ✅  Validazioni superate{'':<38}║")
                _checks = [
                    ('fetch',            '  fetch_data  — periodicità, range, OHLCV'),
                    ('features',         '  features    — indicatori tecnici'),
                    ('labels',           '  labels      — density, pivot, alternation'),
                    ('lstm',             '  lstm_train  — modello addestrato e salvato'),
                    ('lstm_predictions', '  lstm_pred   — pivot_prob + confidence'),
                    ('sweep_signals',    '  sweep_sig   — parametri policy ottimizzati'),
                    ('generate_signals', '  signals_5_  — 5_signals.csv generato'),
                    ('backtest',         '  backtest_6_ — metriche calcolate'),
                    ('audit',            '  audit_7_    — PF/WR/DD diagnostica'),
                ]
                for _key, _msg in _checks:
                    if _key in results['steps_completed']:
                        print(f"║  ✓{_msg:<60}║")
            else:
                errs = results.get('errors', [])
                if errs:
                    print(f"╠{'═'*(_W-2)}╣")
                    print(f"║  ❌  Errori{'':<52}║")
                    for _msg in errs:
                        print(f"║     {_msg[:57]:<57}║")
            if self.verbose and getattr(self, 'active_train_id_configured', None):
                print(f"╠{'═'*(_W-2)}╣")
                print(f"║  🎛️   active_train_id : {self.active_train_id_configured:<39}║")
            print(f"╚{'═'*(_W-2)}╝\n")

            # =================================================================
            # CONFIG SNAPSHOT: save global config in run directory for reproducibility
            # =================================================================
            if results['success']:
                try:
                    # Snapshot the IN-MEMORY config (self.config.config), not the file on disk.
                    # For a non-gold asset the on-disk config/global_config.json never carries the
                    # asset overlay (apply_asset_overlay only mutates self.config.config; auto_apply
                    # is forced False so it's never persisted back to the shared file — the leak-fix
                    # 2026-07-21). Copying the disk file here silently dropped cost_model/market_hours/
                    # symbol/data_manager.symbol for every non-gold run. Gold is unaffected
                    # (its overlay is an identity no-op, so in-memory == on-disk).
                    snapshot_cfg = self.config.config
                    config_snap_dest = self.run_dir / 'config_snapshot.json'
                    config_snap_dest.write_text(json.dumps(snapshot_cfg, indent=2, ensure_ascii=False), encoding='utf-8')
                    print(f"🧾 Config snapshot saved: {config_snap_dest}")
                    # Also save as run-scoped config so gold_live_run.py --simulator can find it
                    run_config_dir = self.run_dir / 'config'
                    run_config_dir.mkdir(parents=True, exist_ok=True)
                    (run_config_dir / 'global_config.json').write_text(
                        json.dumps(snapshot_cfg, indent=2, ensure_ascii=False), encoding='utf-8'
                    )
                    print(f"🧾 Run-scoped config saved: {run_config_dir / 'global_config.json'}")
                except Exception as e:
                    print(f"⚠️  Failed to save config snapshot: {e}")
            
            # =================================================================
            # BASELINE SNAPSHOT: MANDATORY - Fail run if snapshot fails
            # =================================================================
            if results['success']:
                if not BASELINE_SNAPSHOT_AVAILABLE:
                    # The repo can run without baseline snapshot support (e.g. older checkouts).
                    # In that case, do NOT fail an otherwise-successful run.
                    warn_msg = (
                        "Baseline snapshot creator not available (scripts/create_baseline_snapshot.py missing); "
                        "skipping baseline snapshot."
                    )
                    print(f"\n⚠️  WARNING: {warn_msg}")
                    results['baseline_snapshot'] = {
                        'skipped': True,
                        'reason': warn_msg,
                    }
                else:
                
                    try:
                        print(f"\n📸 Creating baseline snapshot (MANDATORY)...")
                        creator = BaselineSnapshotCreator(
                            train_id=self.train_id,
                            verbose=False
                        )
                        snapshot = creator.create_snapshot()
                        
                        # MANDATORY: Validate snapshot against manifest
                        try:
                            creator.validate_snapshot(snapshot)
                        except ValueError as e:
                            error_msg = f"Snapshot validation failed: {e}"
                            results['errors'].append(error_msg)
                            results['success'] = False
                            print(f"   ❌ VALIDATION FAILED: {error_msg}")
                            raise RuntimeError(error_msg)
                        
                        # Check git hygiene (warning only, not failure)
                        if snapshot['git']['has_uncommitted_changes']:
                            print(f"   ⚠️  WARNING: Uncommitted git changes detected!")
                            print(f"   Snapshot will reflect dirty working tree state.")
                        
                        # Verify backtest results exist for runs with backtest step
                        if 'backtest' in results['steps_completed']:
                            if snapshot['backtest_metrics'] is None:
                                error_msg = "Backtest step completed but 6_backtest_results.json missing"
                                results['errors'].append(error_msg)
                                results['success'] = False
                                print(f"   ❌ CRITICAL: {error_msg}")
                                raise RuntimeError(error_msg)
                        
                        # Save snapshot
                        snapshot_path = creator.save_snapshot(snapshot)
                        print(f"   ✅ Baseline snapshot saved: {snapshot_path}")
                        print(f"      Git: {snapshot['git']['commit_short']} ({snapshot['git']['branch']})")
                        print(f"      Config hash: {snapshot['config_hash']} (validated)")
                        print(f"      Dataset hash: {snapshot['dataset_hash']}")
                        
                        # Add snapshot info to results
                        results['baseline_snapshot'] = {
                            'path': str(snapshot_path),
                            'git_commit': snapshot['git']['commit_full'],
                            'config_hash': snapshot['config_hash'],
                            'validated': True
                        }
                        
                    except Exception as e:
                        error_msg = f"Baseline snapshot creation failed: {e}"
                        results['errors'].append(error_msg)
                        results['success'] = False
                        print(f"\n❌ CRITICAL: {error_msg}")
                        raise RuntimeError(error_msg)

            # =================================================================
            # SSOT FREEZE: build universe + parity check for this train_id
            # Gated by training.pipeline.run_ssot_freeze_after_train=true
            # Non-blocking: errors are logged but never fail the training run.
            # =================================================================
            if results.get('success', False):
                try:
                    _pipe_cfg = (self.config.get('training', {}) or {}).get('pipeline', {}) or {}
                    if bool(_pipe_cfg.get('run_ssot_freeze_after_train', False)):
                        ssot_result = self.step_ssot_freeze(self.train_id)
                        results['ssot_freeze'] = ssot_result
                except Exception as _ssot_exc:
                    print(f"\n⚠️  SSOT freeze failed (non-blocking): {_ssot_exc}")
                    results['ssot_freeze'] = {'status': 'error', 'error': str(_ssot_exc)}

            # =================================================================
            # CHAIN PROMOTION (P-ROLL + X3) — asset della catena, post-training
            # Gated da training.pipeline.chain_promotion=true (default false →
            # gold produzione NO-OP assoluto). Sequenza SSOT documentata in
            # docs/PROCEDURA_TRAIN_E_NUOVO_ASSET.md §2: freeze_proll →
            # freeze_x3 --mode train → enable_signal_chain →
            # regenerate_chain_certificates → preflight_chain (gate finale).
            # Un fallimento NON è assorbito in silenzio: finisce in
            # results['errors'] e la promozione risulta NON completata.
            # =================================================================
            if results.get('success', False):
                _pipe_cfg2 = (self.config.get('training', {}) or {}).get('pipeline', {}) or {}
                if bool(_pipe_cfg2.get('chain_bootstrap', False)):
                    results['chain_bootstrap'] = self.step_chain_bootstrap()
                    if results['chain_bootstrap'].get('status') not in ('ok', 'noop'):
                        results['errors'].append(
                            f"chain_bootstrap NON completato: {results['chain_bootstrap']}")
                        print("\n⛔ CHAIN BOOTSTRAP NON COMPLETATO (vedi sopra).")
                if bool(_pipe_cfg2.get('chain_promotion', False)):
                    results['chain_promotion'] = self.step_chain_promotion()
                    if results['chain_promotion'].get('status') != 'ok':
                        results['errors'].append(
                            f"chain_promotion FALLITA: {results['chain_promotion']}")
                        print("\n❌ CHAIN PROMOTION NON COMPLETATA — la catena "
                              "di questo run NON è promossa (vedi errori sopra).")

            # =================================================================
            # AUTO-DISABLE COMPLETED STEPS (POST-SUCCESS ONLY)
            # =================================================================
            # IMPORTANT: apply step disables only after the run is fully successful,
            # including mandatory baseline snapshot creation.
            if results.get('success', False) and self.auto_disable_on_completion:
                try:
                    # De-duplicate while preserving order.
                    steps_to_disable = list(dict.fromkeys(self._queued_step_disables))
                    if steps_to_disable:
                        print(f"\n🧩 Auto-disable steps (post-success): {', '.join(steps_to_disable)}")
                    for step_name in steps_to_disable:
                        try:
                            self._disable_step_in_config(step_name)
                        except Exception as e:
                            # Never fail a successful training run due to config bookkeeping.
                            print(f"⚠️  Failed to auto-disable '{step_name}': {e}")
                except Exception as e:
                    print(f"⚠️  Auto-disable post-success failed: {e}")
            
        except Exception as e:
            results['errors'].append(str(e))
            print(f"\n❌ Pipeline fallita: {e}")
            raise
        
        return results

    # ========================================================================
    # CHAIN PROMOTION (post-training — asset della catena P-ROLL + X3)
    # ========================================================================

    def step_chain_promotion(self) -> dict:
        """Promozione della catena per il run appena addestrato (per-asset).

        Esegue in sequenza gli script SSOT della catena (ognuno fail-loud):
          1. freeze_proll_state       — seed finestra P-ROLL per-run
          2. freeze_x3_state --mode train — 5 boosters + soglia q30 del run
          3. enable_signal_chain      — flag catena nei config (idempotente)
          4. regenerate_chain_certificates — certificato del mese chiuso
          5. preflight_chain --full   — gate finale: exit != 0 = promozione KO

        Gated da ``training.pipeline.chain_promotion`` (default false: gold
        produzione non entra mai qui). Vietato per asset='gold'.

        Returns:
            dict con status ('ok'|'error'), step eseguiti ed eventuale step
            fallito con l'output di coda.
        """
        import subprocess

        if self.asset == "gold":
            return {"status": "error",
                    "error": "chain_promotion non si applica a gold produzione"}
        py = str(Path("venv/bin/python").resolve())
        seq = [
            # 0) audit mensile dei parametri strutturali con isteresi (M.9):
            #    conferma l'incumbent salvo evidenza schiacciante; scrive il
            #    config del run PRIMA che seed/soglie lo leggano.
            ("monthly_policy", [py, "scripts/derive_monthly_policy.py",
                                "--asset", self.asset,
                                "--train-id", self.train_id]),
            ("freeze_proll", [py, "scripts/freeze_proll_state.py",
                              "--asset", self.asset]),
            ("freeze_x3", [py, "scripts/freeze_x3_state.py", "--asset",
                           self.asset, "--mode", "train",
                           "--train-id", self.train_id]),
            ("enable_chain", [py, "scripts/enable_signal_chain.py",
                              "--asset", self.asset]),
            ("certificates", [py, "scripts/regenerate_chain_certificates.py",
                              "--asset", self.asset]),
            ("catastrophe_stop", [py, "scripts/freeze_catastrophe_stop.py",
                                  "--asset", self.asset]),
            ("preflight", [py, "scripts/preflight_chain.py",
                           "--asset", self.asset, "--full"]),
        ]
        done = []
        print("\n" + "=" * 70)
        print(f"🔗 CHAIN PROMOTION — {self.asset} / {self.train_id}")
        print("=" * 70)
        for name, cmd in seq:
            print(f"  → {name}: {' '.join(cmd[1:])}", flush=True)
            r = subprocess.run(cmd, capture_output=True, text=True)
            tail = "\n".join(((r.stdout or "") + (r.stderr or ""))
                             .strip().splitlines()[-5:])
            if r.returncode != 0:
                print(f"  ❌ {name} FALLITO (exit {r.returncode}):\n{tail}")
                return {"status": "error", "failed_step": name,
                        "exit_code": r.returncode, "tail": tail,
                        "completed": done}
            done.append(name)
            print(f"  ✅ {name}")
        return {"status": "ok", "completed": done}

    def step_chain_bootstrap(self) -> dict:
        """Bootstrap PRIMA-VOLTA della catena per un asset (config-gated).

        La «prima volta» si riconosce DA SOLA: se i run dell'asset hanno già
        `edge_filters.score_roll_keep_frac` attivo la catena esiste → no-op
        (la strada mensile è ``step_chain_promotion``). Altrimenti esegue la
        sequenza collaudata (BTC, 2026-07-31 — docs/PROCEDURA_TRAIN_E_NUOVO_ASSET.md):

          1. build_mgc_oos_frames        — CSV di mercato puliti per-run
          2. freeze_orchestrator_thresholds (bootstrap IS)
          3. annotate_oos_frames         — inferenza → zip (punto fisso per-run)
          4. freeze_orchestrator --force — soglie sui frame veri
          5. annotate --force            — ri-annotazione (convergenza)
          6. policy_sweep (keep/W)       — se BORDO griglia: STOP con messaggio
             (l'estensione è una decisione consapevole, regola 4)
          7. freeze_proll_state --w <adottato>
          8. enable_signal_chain --no-x3 (X3 si decide DOPO, con lo stadio
             exit + null di assegnazione — mai adottata di default)
          9. regenerate_chain_certificates + verify_fixed_point + preflight_chain

        Stampa i comandi degli stadi successivi (hours/exit/null) che decidono
        ore e X3 coi loro cancelli. Gated da training.pipeline.chain_bootstrap.
        """
        import subprocess

        if self.asset == "gold":
            return {"status": "error",
                    "error": "chain_bootstrap non si applica a gold produzione"}
        # prima-volta auto-rilevata dai config dei run
        try:
            cfgs = sorted(self._runs_root.glob("train_*/config/global_config.json"))
            for cp in cfgs:
                _c = json.loads(cp.read_text())
                _keep = float(((_c.get("edge_filters") or {})
                               .get("score_roll_keep_frac")) or 0.0)
                if 0.0 < _keep < 1.0:
                    print(f"🔗 chain_bootstrap: catena già attiva ({cp.parent.parent.name}, "
                          f"keep={_keep}) → no-op (usare chain_promotion)")
                    return {"status": "noop", "reason": "catena già attiva"}
        except Exception as e:
            return {"status": "error", "error": f"rilevamento prima-volta: {e}"}

        py = str(Path("venv/bin/python").resolve())
        rr = str(self._runs_root)
        seq = [
            ("frames", [py, "scripts/build_mgc_oos_frames.py", "--asset", self.asset]),
            ("thresholds_bootstrap", [py, "scripts/freeze_orchestrator_thresholds.py",
                                      "--runs-root", rr]),
            ("annotate", [py, "scripts/annotate_oos_frames.py", "--asset", self.asset]),
            ("thresholds_final", [py, "scripts/freeze_orchestrator_thresholds.py",
                                  "--runs-root", rr, "--force"]),
            ("annotate_final", [py, "scripts/annotate_oos_frames.py",
                                "--asset", self.asset, "--force"]),
            ("sweep", [py, "scripts/policy_sweep.py", "--asset", self.asset]),
        ]
        print("\n" + "=" * 70)
        print(f"🔗 CHAIN BOOTSTRAP (prima volta) — {self.asset}")
        print("=" * 70)
        done = []
        for name, cmd in seq:
            print(f"  → {name}", flush=True)
            r = subprocess.run(cmd, capture_output=True, text=True)
            tail = "\n".join(((r.stdout or "") + (r.stderr or ""))
                             .strip().splitlines()[-5:])
            # thresholds: l'ultimo run (mese live) non ha frame → fail atteso
            # DOPO aver processato gli altri; non è un errore del bootstrap.
            benign = name.startswith("thresholds") and "manca il frame OOS" in tail
            if r.returncode != 0 and not benign:
                print(f"  ❌ {name} FALLITO:\n{tail}")
                return {"status": "error", "failed_step": name, "tail": tail,
                        "completed": done}
            done.append(name)
        sweep_json = Path(f"storage/research/policy_sweep/{self.asset}/policy_sweep.json")
        verdict = json.loads(sweep_json.read_text()).get("verdict", {})
        if not verdict.get("adoptable"):
            print("  ⛔ sweep: nessuna cella interna adottabile (o bordo griglia) "
                  "— estendere la griglia CONSAPEVOLMENTE (regola 4) con "
                  f"policy_sweep --asset {self.asset} --keeps … --ws … e "
                  "rilanciare il bootstrap. Anche 'niente adozione' è un esito.")
            return {"status": "stopped_at_sweep", "verdict": verdict,
                    "completed": done}
        keep, w = verdict["keep"], verdict["w"]
        seq2 = [
            ("proll_seed", [py, "scripts/freeze_proll_state.py",
                            "--asset", self.asset, "--w", str(w)]),
            ("enable", [py, "scripts/enable_signal_chain.py", "--asset",
                        self.asset, "--keep", str(keep), "--w", str(w), "--no-x3"]),
            ("certificates", [py, "scripts/regenerate_chain_certificates.py",
                              "--asset", self.asset]),
            ("catastrophe_stop", [py, "scripts/freeze_catastrophe_stop.py",
                                  "--asset", self.asset]),
            ("fixed_point", [py, "scripts/verify_fixed_point.py",
                             "--asset", self.asset]),
            ("preflight", [py, "scripts/preflight_chain.py",
                           "--asset", self.asset]),
        ]
        for name, cmd in seq2:
            print(f"  → {name}", flush=True)
            r = subprocess.run(cmd, capture_output=True, text=True)
            tail = "\n".join(((r.stdout or "") + (r.stderr or ""))
                             .strip().splitlines()[-5:])
            if r.returncode != 0:
                print(f"  ❌ {name} FALLITO:\n{tail}")
                return {"status": "error", "failed_step": name, "tail": tail,
                        "completed": done}
            done.append(name)
        print(f"  ✅ bootstrap selezione completo (keep={keep} W={w}).\n"
              f"     STADI SUCCESSIVI (decidono ore e X3 coi loro cancelli):\n"
              f"     venv/bin/python scripts/policy_sweep.py --asset {self.asset} "
              f"--stage hours --keep-frozen {keep} --w-frozen {w}\n"
              f"     venv/bin/python scripts/policy_sweep.py --asset {self.asset} "
              f"--stage exit --keep-frozen {keep} --w-frozen {w}\n"
              f"     (X3 si adotta SOLO col null di assegnazione battuto)")
        return {"status": "ok", "keep": keep, "w": w, "completed": done}

    # ========================================================================
    # SSOT FREEZE (post-training — builds universe, verifies parity)
    # ========================================================================

    def step_ssot_freeze(self, train_id: str) -> dict:
        """Post-training SSOT freeze.

        Sub-steps (all individually non-blocking):
          a. Build raw_signal_universe.csv for this train_id
          b. Upsert universe_index.json
          c. [Optional] Re-run elite sweep  (run_ssot_sweep_after_universe_build)
          d. [Optional] Promote BEST_CONFIG atomically
          e. Canonical parity replay → log trade_hash (observation only)
          f. Write ssot_freeze_manifest.json to storage/runs/<train_id>/oos/

        Never raises. Returns a status dict.
        """
        import importlib.util as _ilu

        print(f"\n{'='*68}")
        print(f"SSOT FREEZE — {train_id}")
        print(f"{'='*68}")

        manifest: dict = {
            'train_id':     train_id,
            'generated_at': datetime.now(timezone.utc).isoformat(),
            'status':       'started',
            'sub_steps':    {},
        }

        pipeline_cfg = (self.config.get('training', {}) or {}).get('pipeline', {}) or {}

        # ── a. Check OOS candidates exist ────────────────────────────────────
        oos_dir = Path(active_runs_root()) / train_id / 'oos'
        _candidate_names = [
            '4_lstm_events_oos_candidates.zip',
            '4_lstm_events_oos.zip',
            '4_lstm_events_oos_candidates.csv',
            '4_lstm_events_oos.csv',
        ]
        candidates_exist = any((oos_dir / n).exists() for n in _candidate_names)
        if not candidates_exist:
            msg = f"OOS candidates not found in {oos_dir} — skipping universe build"
            print(f"  ⏭️  {msg}")
            manifest['sub_steps']['universe_build'] = {'status': 'skipped', 'reason': msg}
            manifest['status'] = 'skipped_no_oos'
            self._write_ssot_manifest(train_id, manifest)
            return manifest

        # ── b. Load signal_universe_builder_v1 and build universe ─────────────
        try:
            _spec = _ilu.spec_from_file_location(
                'signal_universe_builder_v1',
                Path('scripts/signal_universe_builder_v1.py'),
            )
            _builder = _ilu.module_from_spec(_spec)
            _spec.loader.exec_module(_builder)

            label = self._ssot_derive_label(train_id, _builder)

            # If a frozen universe already exists, load its metadata WITHOUT
            # rebuilding. Rebuilding from live candidates (which may be overwritten
            # by a subsequent live inference run) would corrupt the frozen SSOT.
            _univ_csv  = Path('storage/signal_universe') / train_id / 'raw_signal_universe.csv'
            _univ_meta = Path('storage/signal_universe') / train_id / 'universe_meta.json'
            if _univ_csv.exists():
                print(f"  Universe already frozen — loading existing: {_univ_csv}")
                if _univ_meta.exists():
                    universe_meta = json.loads(_univ_meta.read_text(encoding='utf-8'))
                else:
                    # Reconstruct minimal meta from CSV
                    import pandas as _pd
                    _u = _pd.read_csv(_univ_csv)
                    _n = int((_u['signal'].astype(str).isin(['1', '-1'])).sum())
                    universe_meta = {
                        'month': label, 'train_id': train_id, 'status': 'ok',
                        'n_signals': _n,
                        'n_buy':  int((_u['signal'] == 1).sum()),
                        'n_sell': int((_u['signal'] == -1).sum()),
                    }
                # Ensure status is 'ok'
                universe_meta.setdefault('status', 'ok')
                universe_meta.setdefault('n_signals', 0)
                print(f"  Loaded frozen universe: n={universe_meta['n_signals']}  hash={universe_meta.get('universe_hash', 'unknown')}")
            else:
                print(f"  Building universe: label={label}  tid={train_id}")
                universe_meta = _builder.build_month(label, train_id, verbose=True)

            if universe_meta.get('status') != 'ok':
                msg = f"build_month returned status={universe_meta.get('status')}: {universe_meta.get('error', '')}"
                print(f"  ⚠️  {msg}")
                manifest['sub_steps']['universe_build'] = {
                    'status': universe_meta.get('status', 'error'), 'error': msg,
                }
                manifest['status'] = 'partial'
                self._write_ssot_manifest(train_id, manifest)
                return manifest

            print(f"  ✅ Universe built: n={universe_meta['n_signals']}  hash={universe_meta['universe_hash']}")
            manifest['sub_steps']['universe_build'] = {
                'status':        'ok',
                'label':         label,
                'n_signals':     universe_meta['n_signals'],
                'universe_hash': universe_meta['universe_hash'],
            }

            # Update universe_index.json
            try:
                self._ssot_upsert_index(train_id, universe_meta)
                manifest['sub_steps']['universe_build']['index_updated'] = True
            except Exception as _ie:
                print(f"  ⚠️  universe_index update failed (non-blocking): {_ie}")
                manifest['sub_steps']['universe_build']['index_updated'] = False
                manifest['sub_steps']['universe_build']['index_error']   = str(_ie)

        except Exception as exc:
            print(f"  ⚠️  Universe build failed (non-blocking): {exc}")
            manifest['sub_steps']['universe_build'] = {'status': 'error', 'error': str(exc)}
            manifest['status'] = 'partial'
            self._write_ssot_manifest(train_id, manifest)
            return manifest

        # ── c. [Optional] Elite sweep ─────────────────────────────────────────
        if bool(pipeline_cfg.get('run_ssot_sweep_after_universe_build', False)):
            try:
                self._ssot_run_sweep(train_id, label, universe_meta, manifest, pipeline_cfg)
            except Exception as exc:
                print(f"  ⚠️  Sweep step failed (non-blocking): {exc}")
                manifest['sub_steps']['sweep'] = {'status': 'error', 'error': str(exc)}
        else:
            manifest['sub_steps']['sweep'] = {
                'status': 'skipped',
                'reason': 'run_ssot_sweep_after_universe_build=false',
            }

        # ── d. Canonical parity replay ────────────────────────────────────────
        try:
            self._ssot_parity_check(train_id, label, manifest)
        except Exception as exc:
            print(f"  ⚠️  Parity replay failed (non-blocking): {exc}")
            manifest['sub_steps']['parity'] = {'status': 'error', 'error': str(exc)}

        manifest['status'] = 'ok'
        mpath = self._write_ssot_manifest(train_id, manifest)
        print(f"  ✅ SSOT freeze manifest: {mpath}")
        return manifest

    # ── SSOT helpers (all private, all non-blocking internally) ──────────────

    @staticmethod
    def _ssot_derive_label(train_id: str, builder_mod) -> str:
        """Resolve a month label for train_id from builder MONTHS list or the train_id date."""
        import calendar
        for lbl, tid in getattr(builder_mod, 'MONTHS', []):
            if tid == train_id:
                return lbl
        try:
            month_int = int(train_id[6:8])
            return calendar.month_abbr[month_int].upper()
        except Exception:
            return train_id

    @staticmethod
    def _ssot_upsert_index(train_id: str, universe_meta: dict) -> None:
        """Atomically upsert storage/signal_universe/universe_index.json."""
        index_path = Path('storage/signal_universe/universe_index.json')
        index_path.parent.mkdir(parents=True, exist_ok=True)
        existing = {}
        if index_path.exists():
            try:
                existing = json.loads(index_path.read_text(encoding='utf-8'))
            except Exception:
                existing = {}
        months = [m for m in existing.get('months', []) if m.get('train_id') != train_id]
        months.append(universe_meta)
        new_index = {
            'generated_at':  datetime.now(timezone.utc).isoformat(),
            'n_months':      sum(1 for m in months if m.get('status') == 'ok'),
            'total_signals': sum(m.get('n_signals', 0) for m in months if m.get('status') == 'ok'),
            'months':        months,
        }
        tmp = index_path.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(new_index, indent=2, ensure_ascii=False), encoding='utf-8')
        tmp.replace(index_path)

    def _ssot_run_sweep(
        self,
        train_id: str,
        label: str,
        universe_meta: dict,
        manifest: dict,
        pipeline_cfg: dict,
    ) -> None:
        """Run elite_sweep_engine_v1 (non-blocking). Promotes BEST_CONFIG if a winner is found."""
        import importlib.util as _ilu, shutil

        _spec = _ilu.spec_from_file_location(
            'elite_sweep_engine_v1',
            Path('scripts/elite_sweep_engine_v1.py'),
        )
        _sweep_mod = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_sweep_mod)

        # Extend MONTHS_ORDERED in the loaded canonical_replay_engine so load_all_months
        # picks up the new label/train_id if it isn't already there.
        try:
            import importlib.util as _ilu2
            _cre_spec = _ilu2.spec_from_file_location(
                'canonical_replay_engine',
                Path('scripts/canonical_replay_engine.py'),
            )
            _cre = _ilu2.module_from_spec(_cre_spec)
            _cre_spec.loader.exec_module(_cre)
            if (label, train_id) not in _cre.MONTHS_ORDERED:
                _cre.MONTHS_ORDERED = list(_cre.MONTHS_ORDERED) + [(label, train_id)]
            # Patch the sweep module's canonical_replay_engine reference so it sees the updated list
            import sys as _sys
            _sys.modules.setdefault('scripts.canonical_replay_engine', _cre)
        except Exception as _patch_exc:
            print(f"  ⚠️  MONTHS_ORDERED patch failed (non-blocking): {_patch_exc}")

        sweep_mode = str(pipeline_cfg.get('ssot_sweep_mode', 'quick') or 'quick').strip()
        print(f"  Running elite sweep (mode={sweep_mode}) across all loaded months...")
        sweep_result = _sweep_mod.run_sweep(mode=sweep_mode, verbose=False)

        if not sweep_result:
            manifest['sub_steps']['sweep'] = {'status': 'no_months_loaded'}
            return

        winner = sweep_result.get('winner')
        manifest['sub_steps']['sweep'] = {
            'status':        'ok',
            'n_configs':     sweep_result.get('n_configs', 0),
            'n_winners':     sweep_result.get('n_winners', 0),
            'months_loaded': sweep_result.get('months_loaded', []),
            'winner_found':  winner is not None,
        }

        if not winner:
            print('  ⚠️  Sweep found no winner passing gates — BEST_CONFIG unchanged')
            manifest['sub_steps']['sweep']['promotion'] = 'skipped_no_winner'
            return

        manifest['sub_steps']['sweep']['winner_elite_score'] = winner.get('elite_score')
        manifest['sub_steps']['sweep']['winner_pf']          = winner.get('overall_pf')

        # Atomic promotion of BEST_CONFIG
        try:
            sweep_dir = _sweep_mod.save_results(sweep_result)
            new_bc_src = sweep_dir / 'BEST_CONFIG.json'
            if not new_bc_src.exists():
                manifest['sub_steps']['sweep']['promotion'] = 'no_best_config_in_sweep_dir'
                return

            bc_path = Path('reports/elite/archive/v3/sweep_promoted/BEST_CONFIG.json')
            bc_path.parent.mkdir(parents=True, exist_ok=True)
            if bc_path.exists():
                ts = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
                bak = bc_path.with_name(f'BEST_CONFIG.json.bak_pre_ssot_{ts}')
                shutil.copy2(bc_path, bak)
                print(f"  Backed up prior BEST_CONFIG → {bak.name}")

            tmp = bc_path.with_suffix('.json.tmp')
            shutil.copy2(new_bc_src, tmp)
            tmp.replace(bc_path)
            print(f"  ✅ BEST_CONFIG promoted: {bc_path}")
            manifest['sub_steps']['sweep']['promotion']          = 'ok'
            manifest['sub_steps']['sweep']['new_best_config_src'] = str(sweep_dir)
        except Exception as prom_exc:
            print(f"  ⚠️  BEST_CONFIG promotion failed (non-blocking): {prom_exc}")
            manifest['sub_steps']['sweep']['promotion']       = 'error'
            manifest['sub_steps']['sweep']['promotion_error'] = str(prom_exc)

    def _ssot_parity_check(self, train_id: str, label: str, manifest: dict) -> None:
        # DEAD_CODE_20260531: canonical_replay_engine archived to scripts/archive/legacy_sweep_20260531/.
        # _ssot_parity_check is only called when run_ssot_sweep_after_universe_build=true (default false).
        # Parity now guaranteed by freeze_audit.py as SSOT.
        import sys as _sys
        _sys.path.insert(0, str(Path(__file__).parent.parent))
        try:
            from scripts.canonical_replay_engine import (
                REPLAY_ENGINE_VERSION,
                load_best_config,
                load_universe_month,
                replay_month,
            )
        except ImportError:
            manifest['sub_steps']['parity'] = {
                'status': 'skipped',
                'reason': 'canonical_replay_engine archived — parity guaranteed by freeze_audit.py',
            }
            return

        month = load_universe_month(label, train_id)
        if month is None:
            manifest['sub_steps']['parity'] = {
                'status': 'skipped',
                'reason': 'universe not loadable (bars or CSV missing)',
            }
            return

        bc     = load_best_config()
        result = replay_month(month, bc)
        th     = result.trade_hash() if result.n_trades > 0 else 'no_trades'

        pf_str  = f'{result.pf:.4f}' if result.pf < 1e9 else 'inf'
        print(
            f"  Parity: engine={REPLAY_ENGINE_VERSION}  bc_hash={bc.config_hash}"
            f"  n_trades={result.n_trades}  pf={pf_str}  trade_hash={th}"
        )
        print(f"  [OBSERVE ONLY — parity not required to pass]")

        manifest['sub_steps']['parity'] = {
            'status':             'ok',
            'replay_engine':      REPLAY_ENGINE_VERSION,
            'bc_config_hash':     bc.config_hash,
            'universe_hash':      month.universe_hash,
            'n_signals_raw':      result.n_signals_raw,
            'n_signals_filtered': result.n_signals_filt,
            'n_trades':           result.n_trades,
            'pf':                 round(result.pf, 4) if result.pf < 1e9 else 9999.0,
            'win_rate':           round(result.win_rate, 4),
            'total_net':          round(result.total_net, 6),
            'trade_hash':         th,
        }

    @staticmethod
    def _write_ssot_manifest(train_id: str, manifest: dict) -> Path:
        """Atomically write ssot_freeze_manifest.json to the run's oos/ directory."""
        oos_dir = Path(active_runs_root()) / train_id / 'oos'
        oos_dir.mkdir(parents=True, exist_ok=True)
        mpath = oos_dir / 'ssot_freeze_manifest.json'
        tmp   = mpath.with_suffix('.json.tmp')
        tmp.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False, default=str),
            encoding='utf-8',
        )
        tmp.replace(mpath)
        return mpath

    # ========================================================================
    # POST-LSTM SIGNAL GENERATION (NEW: Pipeline v2.0 Architecture)
    # ========================================================================

    def step_generate_raw_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Step 4 (v2): Generate raw trading signals from features + LSTM.
        
        This step generates HIGH-FREQUENCY raw signals combining:
        - V1 feature-based scores (RSI, MACD, MA, etc.)
        - LSTM predictions (direction, strength)
        
        Output: 4_signals_raw.csv
        
        No filtering, no strategy, maximum signal frequency.
        
        Args:
            df: DataFrame with features and LSTM predictions
            
        Returns:
            DataFrame with raw signal columns added
        """
        if not self.enable_raw_signals:
            if self.verbose:
                print("⏭️  Step RAW SIGNALS skipped (disabled in config)")
            return df
        
        print(f"\n╔{'═'*62}╗")
        print(f"║  🎯  STEP 4v2 — Generate Raw Signals{'':<27}║")
        print(f"╚{'═'*62}╝")
        
        try:
            from algorithm.signals.raw_signals import generate_raw_signals, RawSignalConfig, save_raw_signals
            
            # Get config from global_config
            raw_cfg = self.config.get("raw_signals", {})
            config = RawSignalConfig.from_config(raw_cfg)

            use_lstm = bool(getattr(config, 'lstm_weight', 0.0) and float(getattr(config, 'lstm_weight', 0.0)) > 0.0)
            
            # Check for LSTM predictions
            lstm_cols = ['lstm_direction', 'lstm_strength']
            lstm_pred_cols = ['lstm_direction_pred', 'lstm_pivot_prob']
            
            # Map LSTM columns if needed
            df_work = df.copy()
            if not use_lstm:
                # Ensure V1-only behavior even if df already contains LSTM columns from prior steps.
                drop_cols = [
                    'lstm_direction', 'lstm_strength', 'lstm_pivot_prob', 'lstm_direction_pred',
                    'lstm_confidence_weight', 'lstm_signal', 'signal'
                ]
                present = [c for c in drop_cols if c in df_work.columns]
                if present:
                    df_work = df_work.drop(columns=present)
                if self.verbose:
                    print("   🧱 V1-only raw_signals: ignoring LSTM inputs")
            else:
                if 'lstm_direction' not in df_work.columns and 'lstm_direction_pred' in df_work.columns:
                    # Map LSTM direction: 0=NONE, 1=MIN(BUY), 2=MAX(SELL) → -1
                    dir_pred = df_work['lstm_direction_pred'].fillna(0).astype(int)
                    df_work['lstm_direction'] = dir_pred.map({0: 0, 1: 1, 2: -1}).fillna(0).astype(int)
                elif 'lstm_direction' in df_work.columns:
                    # Ensure existing lstm_direction is correctly mapped (2→-1 for SELL)
                    df_work['lstm_direction'] = df_work['lstm_direction'].map({0: 0, 1: 1, 2: -1}).fillna(0).astype(int)

                if 'lstm_strength' not in df_work.columns and 'lstm_pivot_prob' in df_work.columns:
                    df_work['lstm_strength'] = df_work['lstm_pivot_prob'].fillna(0)
            
            # Generate raw signals
            df_raw_signals = generate_raw_signals(df_work, config=config)
            
            # Save to CSV
            raw_csv_path = self.paths['run_dir'] / '4_signals_raw.csv'
            save_raw_signals(df_raw_signals, str(raw_csv_path))
            
            # Also save to storage/latest
            if self._should_touch_legacy_pointers('training'):
                latest_path = Path('storage/latest/4_signals_raw.csv')
                latest_path.parent.mkdir(parents=True, exist_ok=True)
                save_raw_signals(df_raw_signals, str(latest_path))
            
            print(f"\n   💾 Raw Signals CSV: {raw_csv_path}")
            print(f"      Rows: {len(df_raw_signals)}")
            
            # Statistics
            n_buy = (df_raw_signals['raw_signal'] == 1).sum()
            n_sell = (df_raw_signals['raw_signal'] == -1).sum()
            n_hold = (df_raw_signals['raw_signal'] == 0).sum()
            
            print(f"   📈 Signal Distribution:")
            print(f"      BUY: {n_buy} ({100*n_buy/len(df_raw_signals):.2f}%)")
            print(f"      SELL: {n_sell} ({100*n_sell/len(df_raw_signals):.2f}%)")
            print(f"      HOLD: {n_hold} ({100*n_hold/len(df_raw_signals):.2f}%)")
            
            # Merge back to main DataFrame
            if 'raw_signal' not in df.columns:
                for col in ['raw_signal', 'raw_score', 'score_v1', 'score_lstm', 'reason_mask']:
                    if col in df_raw_signals.columns:
                        df[col] = df_raw_signals[col].values
            
            # Update registry
            self._update_registry("raw_signals")
            self._update_latest_symlink()
            
            print(f"\n✅ Raw Signal Generation complete!")
            
            return df
            
        except Exception as e:
            print(f"❌ Error generating raw signals: {e}")
            import traceback
            traceback.print_exc()
            raise
    
    def step_generate_filtered_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Step 5 (v2): Apply strategy filters to produce tradable signals.
        
        This step applies trading strategy logic:
        - Entry/exit decisions
        - BUY→SELL alternation
        - Cooldown management
        - Time-stop
        - Regime filtering
        
        Output: 5_signals_filtered.csv
        
        Should produce PF ~1.4 stable WITHOUT GBM.
        
        Args:
            df: DataFrame with raw signals
            
        Returns:
            DataFrame with filtered signal columns added
        """
        if not self.enable_filtered_signals:
            if self.verbose:
                print("⏭️  Step FILTERED SIGNALS skipped (disabled in config)")
            return df
        
        print(f"\n╔{'═'*62}╗")
        print(f"║  🎯  STEP 5v2 — Generate Filtered Signals{'':<24}║")
        print(f"╚{'═'*62}╝")
        
        try:
            from algorithm.signals.filtered_signals import apply_signal_filters, FilteredSignalConfig, save_filtered_signals
            from algorithm.signals.raw_signals import load_raw_signals
            
            # Load raw signals if needed
            raw_csv_path = self.paths['run_dir'] / '4_signals_raw.csv'
            if not raw_csv_path.exists():
                raw_csv_path = Path('storage/latest/4_signals_raw.csv')
            
            if raw_csv_path.exists():
                df_raw = load_raw_signals(str(raw_csv_path))
            else:
                # Try to use in-memory data
                if 'raw_signal' in df.columns:
                    # Determine timestamp column name safely
                    ts_col = 'timestamp' if 'timestamp' in df.columns else None
                    if ts_col is None and df.index.name is not None:
                        ts_col = df.index.name
                    
                    # Build column list for raw signals
                    cols_to_keep = [c for c in ['raw_signal', 'raw_score', 'close'] if c in df.columns]
                    if ts_col and ts_col in df.columns:
                        cols_to_keep = [ts_col] + cols_to_keep
                    
                    df_raw = df[cols_to_keep].copy()
                    if isinstance(df.index, pd.DatetimeIndex):
                        df_raw = df_raw.reset_index()
                    df_raw = df_raw.rename(columns={'timestamp': 'ts'} if 'timestamp' in df_raw.columns else {})
                else:
                    raise FileNotFoundError(
                        f"Raw signals not found. Run with generate_raw_signals=true first or ensure 4_signals_raw.csv exists."
                    )
            
            # Get config from global_config
            filter_cfg = self.config.get("filtered_signals", {})
            if not filter_cfg:
                # Use backtest config as fallback for strategy parameters
                backtest_cfg = self.config.get("backtest", {})
                filter_cfg = {
                    'entry_confirm_bars': backtest_cfg.get('entry_confirm_bars', 1),
                    'cooldown_bars': backtest_cfg.get('cooldown_bars', 5),
                    'time_stop_bars': backtest_cfg.get('time_stop_bars', 90),
                }
            
            config = FilteredSignalConfig.from_config(filter_cfg)
            
            print(f"   📊 Strategy Config:")
            print(f"      Entry confirm bars: {config.entry_confirm_bars}")
            print(f"      Cooldown bars: {config.cooldown_bars}")
            print(f"      Time stop bars: {config.time_stop_bars}")
            print(f"      Enforce alternation: {config.enforce_alternation}")
            
            # Apply filters
            df_filtered = apply_signal_filters(df_raw, config=config)
            
            # Save to CSV
            filtered_csv_path = self.paths['run_dir'] / '5_signals_filtered.csv'
            save_filtered_signals(df_filtered, str(filtered_csv_path))
            
            # Also save to storage/latest
            if self._should_touch_legacy_pointers('training'):
                latest_path = Path('storage/latest/5_signals_filtered.csv')
                latest_path.parent.mkdir(parents=True, exist_ok=True)
                save_filtered_signals(df_filtered, str(latest_path))
            
            print(f"\n   💾 Filtered Signals CSV: {filtered_csv_path}")
            print(f"      Rows: {len(df_filtered)}")
            
            # Statistics
            n_entries = df_filtered['entry_flag'].sum() if 'entry_flag' in df_filtered.columns else 0
            n_exits = df_filtered['exit_flag'].sum() if 'exit_flag' in df_filtered.columns else 0
            n_buy = (df_filtered['signal'] == 1).sum()
            n_sell = (df_filtered['signal'] == -1).sum()
            
            print(f"   📈 Strategy Statistics:")
            print(f"      Entries: {n_entries}")
            print(f"      Exits: {n_exits}")
            print(f"      BUY signals: {n_buy}")
            print(f"      SELL signals: {n_sell}")
            
            # Merge back to main DataFrame
            for col in ['signal', 'position_state', 'entry_flag', 'exit_flag', 'cooldown_state', 'strategy_state']:
                if col in df_filtered.columns and col not in df.columns:
                    # Need to align by timestamp
                    pass  # Keep columns in filtered CSV, don't merge to main df
            
            # Update registry
            self._update_registry("filtered_signals")
            self._update_latest_symlink()
            
            print(f"\n✅ Filtered Signal Generation complete!")
            print(f"   👉 Use 5_signals_filtered.csv as input to backtest")
            
            return df
            
        except Exception as e:
            print(f"❌ Error generating filtered signals: {e}")
            import traceback
            traceback.print_exc()
            raise

    def _step_sweep_signals(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        .. deprecated::
            Use ``_step_sweep_signals_v3()`` directly.  This wrapper exists only
            for backward compatibility with older external scripts.
        """
        _ = df  # unused
        return self._step_sweep_signals_v3()

    def _step_dual_engine_sweep(self) -> None:
        """
        Mini-sweep over BUY x SELL parameter candidates using OOS events.

        Reads ``4_lstm_events_oos.csv`` from ``<run_dir>/oos/``, runs a grid over
        BUY and SELL candidates, selects the best config for each side, and saves:
          - <run_dir>/buy_config.json
          - <run_dir>/sell_config.json
          - <run_dir>/orchestrator_config.json
          - config/buy_best_production_v2.json
          - config/sell_best_production_v2.json

        Only activated when ``training.dual_engine.run_sweep = true``.
        """
        import json
        import warnings
        import numpy as np
        import pandas as pd
        from pathlib import Path

        warnings.filterwarnings("ignore")

        print(f"\n╔{'═'*62}╗")
        print(f"║  ⚙️   Dual-Engine Sweep (mini-sweep on OOS events){'':<16}║")
        print(f"╚{'═'*62}╝")

        ATR_FALLBACK_ = 0.5
        # COSTO DELLO SWEEP — allineato alla produzione il 2026-07-29.
        # Era 0,0264% cablato, cioe' 3,5 volte quello che si addebita davvero (misurato
        # 0,0088% col libro dei costi). Uno sweep che crede i trade piu' cari del vero
        # sceglie una policy TROPPO SELETTIVA: scarta ingressi brevi e a piccolo
        # movimento che nella realta' pagherebbero. Ora prende il costo mediano dal
        # libro dell'asset — la stessa sorgente che poi lo addebitera'.
        try:
            from algorithm.costs import load_cost_book as _lcb
            _bk = _lcb(self.asset if self.asset != "gold" else "gold_mgc")
            _med_hs = sorted(_bk.half_spread_pct_by_hour)[12]
            _px = float(self.config.get("data.reference_price", 0) or 0) or 3300.0
            COST_ = (2 * _med_hs + 2 * 100.0 * _bk.commission_per_side_usd
                     / (_px * _bk.multiplier)) / 100.0
        except Exception as _e:
            raise RuntimeError(
                f"sweep senza libro dei costi per '{self.asset}': {_e}. "
                f"Sceglierebbe la policy con un costo inventato — vietato."
            ) from _e
        TIME_STOP_    = 240
        DELAY_WIN_    = 3
        TP_ATR_       = 5.98
        SL_ATR_       = 1.21

        run_dir = Path(self.paths["run_dir"])
        oos_dir = run_dir / "oos"

        # ── load OOS data ─────────────────────────────────────────────────────
        def _load_csv_zip(p: Path) -> pd.DataFrame:
            if p.exists():
                return pd.read_csv(str(p))
            zp = Path(str(p) + ".zip")
            if zp.exists():
                import zipfile
                with zipfile.ZipFile(str(zp)) as zf:
                    with zf.open(zf.namelist()[0]) as f:
                        return pd.read_csv(f)
            raise FileNotFoundError(f"Not found: {p} or {p}.zip")

        events_path = oos_dir / "4_lstm_events_oos.csv"
        bars_path   = oos_dir / "gold_data_oos_upto_now.csv"

        if not events_path.exists() and not Path(str(events_path) + ".zip").exists():
            print(f"   ⏭️  No OOS events found at {events_path} — skipping sweep")
            return

        events = _load_csv_zip(events_path)
        events["timestamp"] = pd.to_datetime(events["timestamp"])

        bars = _load_csv_zip(bars_path)
        bars["timestamp"] = pd.to_datetime(bars["timestamp"])
        bars = bars.sort_values("timestamp").reset_index(drop=True)
        bars["bar_idx"] = np.arange(len(bars))

        sig_cols = ["timestamp", "lstm_buy_prob", "lstm_sell_prob", "lstm_score", "atr"]
        for c in sig_cols:
            if c not in events.columns:
                events[c] = np.nan

        bars = bars.merge(
            events[sig_cols].rename(columns={
                "lstm_buy_prob":  "ev_buy_prob",
                "lstm_sell_prob": "ev_sell_prob",
                "lstm_score":     "ev_score",
                "atr":            "ev_atr",
            }),
            on="timestamp", how="left",
        )
        if "atr" not in bars.columns:
            bars["atr"] = np.nan
        bars["use_atr"] = bars["ev_atr"].fillna(bars["atr"])
        bars["date"] = bars["timestamp"].dt.date
        day_atr = bars.groupby("date")["use_atr"].transform(
            lambda x: x.median() if x.notna().any() else ATR_FALLBACK_
        )
        bars["use_atr"] = bars["use_atr"].fillna(day_atr).fillna(ATR_FALLBACK_)
        bars["use_atr"] = bars["use_atr"].replace(0, ATR_FALLBACK_)

        print(f"   Loaded {len(bars):,} OOS bars")

        # ── inner replay ──────────────────────────────────────────────────────
        def _replay(side: str, conf: float, score_thr: float, gap: int) -> list:
            n    = len(bars)
            op_  = bars["open"].values
            hi_  = bars["high"].values
            lo_  = bars["low"].values
            cl_  = bars["close"].values
            atr_ = bars["use_atr"].values
            ts_  = bars["timestamp"].values

            prob_arr_ = (bars["ev_buy_prob"].values if side == "BUY"
                         else bars["ev_sell_prob"].values)
            score_arr_ = bars["ev_score"].values
            direction_ = 1 if side == "BUY" else -1
            last_sig   = -9999
            trades_    = []

            for ii in range(n - 1):
                p_ = prob_arr_[ii]
                sc_ = score_arr_[ii]
                if (np.isnan(p_) or np.isnan(sc_) or
                        p_ < conf or sc_ < score_thr or
                        (ii - last_sig) < gap):
                    continue
                last_sig = ii

                # delay_window entry
                sig_cl = cl_[ii]
                entry_bar_ = ii + DELAY_WIN_ + 1
                if side == "BUY":
                    thr_ = sig_cl * 0.9995
                    for jj in range(ii + 1, min(ii + DELAY_WIN_ + 1, n)):
                        if cl_[jj] > thr_:
                            entry_bar_ = jj
                            break
                else:
                    thr_ = sig_cl * 1.0005
                    for jj in range(ii + 1, min(ii + DELAY_WIN_ + 1, n)):
                        if cl_[jj] < thr_:
                            entry_bar_ = jj
                            break
                entry_bar_ = min(entry_bar_, n - 1)

                ep_  = op_[entry_bar_]
                ea_  = atr_[ii]
                tp_p = ep_ + direction_ * TP_ATR_ * ea_
                sl_p = ep_ - direction_ * SL_ATR_ * ea_

                exit_b_ = None
                exit_p_ = None
                exit_r_ = None
                for jj in range(entry_bar_, min(entry_bar_ + TIME_STOP_, n)):
                    hh_, ll_ = hi_[jj], lo_[jj]
                    if direction_ == 1:
                        if hh_ >= tp_p and ll_ <= sl_p:
                            exit_p_ = tp_p; exit_r_ = "tp_gap"; exit_b_ = jj; break
                        elif hh_ >= tp_p:
                            exit_p_ = tp_p; exit_r_ = "tp"; exit_b_ = jj; break
                        elif ll_ <= sl_p:
                            exit_p_ = sl_p; exit_r_ = "sl"; exit_b_ = jj; break
                    else:
                        if ll_ <= tp_p and hh_ >= sl_p:
                            exit_p_ = tp_p; exit_r_ = "tp_gap"; exit_b_ = jj; break
                        elif ll_ <= tp_p:
                            exit_p_ = tp_p; exit_r_ = "tp"; exit_b_ = jj; break
                        elif hh_ >= sl_p:
                            exit_p_ = sl_p; exit_r_ = "sl"; exit_b_ = jj; break

                if exit_b_ is None:
                    exit_b_ = min(entry_bar_ + TIME_STOP_ - 1, n - 1)
                    exit_p_ = cl_[exit_b_]
                    exit_r_ = "time_stop"

                gross_ = direction_ * (exit_p_ - ep_) / ep_
                net_   = gross_ - COST_
                trades_.append({"gross_pnl": gross_, "net_pnl": net_})

            return trades_

        def _pf(trades: list) -> float:
            g = pd.Series([t["gross_pnl"] for t in trades])
            wins = g[g > 0].sum()
            loss = abs(g[g <= 0].sum())
            return wins / loss if loss > 0 else (float("inf") if wins > 0 else 0.0)

        # ── sweep grid ────────────────────────────────────────────────────────
        BUY_SWEEP = [
            dict(conf=0.45, score=0.45, gap=60),
            dict(conf=0.45, score=0.45, gap=90),
            dict(conf=0.45, score=0.50, gap=60),
            dict(conf=0.45, score=0.50, gap=90),
            dict(conf=0.50, score=0.45, gap=60),
            dict(conf=0.50, score=0.45, gap=90),
        ]
        SELL_SWEEP = [
            dict(conf=0.60, score=0.45, gap=60),
            dict(conf=0.60, score=0.45, gap=90),
            dict(conf=0.60, score=0.50, gap=60),
            dict(conf=0.68, score=0.45, gap=60),
            dict(conf=0.68, score=0.45, gap=90),
            dict(conf=0.68, score=0.50, gap=60),
            dict(conf=0.68, score=0.50, gap=90),
        ]

        def _rank_key(trades: list) -> tuple:
            if not trades:
                return (0.0, 0.0, 0)
            df_ = pd.DataFrame(trades)
            net_pct = df_["net_pnl"].sum() * 100
            pf_     = _pf(trades)
            months_pass = 1  # single month here
            return (net_pct, pf_, months_pass)

        print("   BUY sweep:")
        best_buy_key = None
        best_buy_cfg = None
        for cfg_ in BUY_SWEEP:
            trades_ = _replay("BUY", cfg_["conf"], cfg_["score"], cfg_["gap"])
            key_ = _rank_key(trades_)
            print(f"     conf={cfg_['conf']} score={cfg_['score']} gap={cfg_['gap']} "
                  f"→ {len(trades_)}t PF={key_[1]:.3f} net={key_[0]:.3f}%")
            if best_buy_key is None or key_ > best_buy_key:
                best_buy_key = key_
                best_buy_cfg = cfg_

        print("   SELL sweep:")
        best_sell_key = None
        best_sell_cfg = None
        for cfg_ in SELL_SWEEP:
            trades_ = _replay("SELL", cfg_["conf"], cfg_["score"], cfg_["gap"])
            key_ = _rank_key(trades_)
            print(f"     conf={cfg_['conf']} score={cfg_['score']} gap={cfg_['gap']} "
                  f"→ {len(trades_)}t PF={key_[1]:.3f} net={key_[0]:.3f}%")
            if best_sell_key is None or key_ > best_sell_key:
                best_sell_key = key_
                best_sell_cfg = cfg_

        print(f"\n   ✅ Best BUY:  conf={best_buy_cfg['conf']}, score={best_buy_cfg['score']}, "
              f"gap={best_buy_cfg['gap']} | PF={best_buy_key[1]:.3f} net={best_buy_key[0]:.3f}%")
        print(f"   ✅ Best SELL: conf={best_sell_cfg['conf']}, score={best_sell_cfg['score']}, "
              f"gap={best_sell_cfg['gap']} | PF={best_sell_key[1]:.3f} net={best_sell_key[0]:.3f}%")

        # ── build config dicts ────────────────────────────────────────────────
        # Load production filter overlay from canonical production spec
        _prod_filter_overlay: dict = {}
        try:
            _prod_spec_path = Path("config/unified_policy_RF009_TG_CB_SUNDAY_PRODUCTION.json")
            if _prod_spec_path.exists():
                with open(str(_prod_spec_path)) as _f:
                    _prod_spec = json.load(_f)
                # Inject production time_gate and CB metadata from canonical spec
                if "time_gate" in _prod_spec:
                    _prod_filter_overlay["time_gate"] = _prod_spec["time_gate"]
                elif "filters" in _prod_spec:
                    _tg = _prod_spec["filters"].get("time_gate", {})
                    if _tg:
                        _prod_filter_overlay["time_gate"] = {
                            "forbidden_hours_utc": _tg.get("forbidden_hours_utc", [4, 10, 13, 16, 19, 20]),
                            "forbidden_days_of_week": [6],
                        }
        except Exception:
            # Fallback to hardcoded canonical production filters (RF009_TG_CB_SUNDAY)
            _prod_filter_overlay = {
                "time_gate": {
                    "forbidden_hours_utc": [4, 10, 13, 16, 19, 20],
                    "forbidden_days_of_week": [6],
                }
            }

        buy_config = {
            "engine": "buy",
            "version": "5.6-tg-cb",
            "schema_version": "dual_engine_v1",
            "candidate_id": "RF_009_TG_CB_SUNDAY",
            "required_input_columns": ["lstm_buy_prob", "lstm_score"],
            "signal": {
                "conf_buy": best_buy_cfg["conf"],
                "min_lstm_score": best_buy_cfg["score"],
                "score_mode": "real",
            },
            "replay": {
                "entry_mode": "delay_window",
                "min_gap_bars": best_buy_cfg["gap"],
                "sl_atr_mult": SL_ATR_,
                "tp_atr_mult": TP_ATR_,
                "time_stop_bars": TIME_STOP_,
                "cost_pct": 0.0264,
            },
            **_prod_filter_overlay,
            "sweep_source": str(run_dir),
        }
        sell_config = {
            "engine": "sell",
            "version": "3.5-tg-cb",
            "schema_version": "dual_engine_v1",
            "candidate_id": "RF_009_TG_CB_SUNDAY",
            "required_input_columns": ["lstm_sell_prob", "lstm_score"],
            "signal": {
                "conf_sell": best_sell_cfg["conf"],
                "min_lstm_score": best_sell_cfg["score"],
                "score_mode": "real",
            },
            "replay": {
                "entry_mode": "sell_delay_window",
                "min_gap_bars": best_sell_cfg["gap"],
                "sl_atr_mult": SL_ATR_,
                "tp_atr_mult": TP_ATR_,
                "time_stop_bars": TIME_STOP_,
                "cost_pct": 0.0264,
            },
            **_prod_filter_overlay,
            "sweep_source": str(run_dir),
        }
        orch_config = {
            "mode": "isolation",
            "conflict_resolution": "sell_wins",
            "max_positions": 1,
            "buy_engine": buy_config,
            "sell_engine": sell_config,
        }

        # ── save run-scoped artifacts ─────────────────────────────────────────
        for fname, obj in [
            ("buy_config.json", buy_config),
            ("sell_config.json", sell_config),
            ("orchestrator_config.json", orch_config),
        ]:
            out_path = run_dir / fname
            with open(str(out_path), "w") as f:
                json.dump(obj, f, indent=2)
            print(f"   Saved {out_path}")

        # ── save canonical production configs ─────────────────────────────────
        config_dir = Path("config")
        config_dir.mkdir(exist_ok=True)
        for fname, obj in [
            ("buy_best_production_v2.json", buy_config),
            ("sell_best_production_v2.json", sell_config),
        ]:
            out_path = config_dir / fname
            with open(str(out_path), "w") as f:
                json.dump(obj, f, indent=2)
            print(f"   Saved {out_path}")

        print(f"\n✅ Dual-engine sweep complete")


    # ========================================================================
    # V3.0 PIPELINE STEPS (LSTM-only, cost-aware)
    # ========================================================================
    
    # DEAD_CODE_20260531: _step_sweep_signals_v3 replaced by _step_gso (gold_sweep_optimizer.py).
    # sweep_signals=false in global_config.json — this method is never reached in production.
    # Kept for reference; do not re-enable without updating to GSO schema.
    def _step_sweep_signals_v3(self) -> Dict[str, Any]:
        """
        V3.0 Signal Parameter Sweep — SUPERSEDED by _step_gso() / GSO v1 (2026-05-31).
        """
        print(f"\n╔{'═'*62}╗")
        print(f"║  🔍  Unified Policy Signal Sweep{'':<30}║")
        print(f"╠{'═'*62}╣")
        print(f"║     mode   : {self.sweep_signals_mode:<49}║")
        print(f"║     engine : {str(getattr(self, 'unified_policy_engine', 'dual_engine') or 'dual_engine').strip().lower():<49}║")
        print(f"║     costs  : {str(self.production_cost_pct)+'% production (parity OOS)':<49}║")
        print(f"╚{'═'*62}╝")
        
        try:
            from algorithm.sweep.sweep_signals import sweep_signals
            
            engine_norm = str(getattr(self, 'unified_policy_engine', 'dual_engine') or 'dual_engine').strip().lower()

            # Event-space engines sweep over sparse event CSVs, not the full bar timeline.
            if engine_norm in {'v4_pivot_event', 'dual_engine'}:
                # Prefer thresholded events when available (this is the artifact the threshold sweep produces).
                # This prevents resuming from an old/stale tiny 4_lstm_events.csv (e.g., 86 rows).
                lstm_csv = self.paths['run_dir'] / '4_lstm_events_thresholded.csv'
                if not lstm_csv.exists():
                    lstm_csv = self.paths['run_dir'] / '4_lstm_events.csv'
                if not lstm_csv.exists():
                    lstm_csv = Path('storage/latest/4_lstm_events_thresholded.csv')
                if not lstm_csv.exists():
                    lstm_csv = Path('storage/latest/4_lstm_events.csv')
                if not lstm_csv.exists():
                    for p in Path(active_runs_root()).glob('*/4_lstm_events_thresholded.csv'):
                        lstm_csv = p
                        break
                if not lstm_csv.exists():
                    for p in Path(active_runs_root()).glob('*/4_lstm_events.csv'):
                        lstm_csv = p
                        break
            else:
                # Legacy engines sweep over full predictions CSV
                lstm_csv = self.paths['run_dir'] / '4_lstm_predictions.csv'
                if not lstm_csv.exists():
                    lstm_csv = Path('storage/latest/4_lstm_predictions.csv')
                if not lstm_csv.exists():
                    for p in Path(active_runs_root()).glob('*/4_lstm_predictions.csv'):
                        lstm_csv = p
                        break
            
            # Optional scope override: allow pre-live sweep on OOS artifacts.
            sweep_input_scope = str(getattr(self, 'sweep_signals_input_scope', 'is') or 'is').strip().lower()
            if sweep_input_scope not in {'is', 'oos'}:
                sweep_input_scope = 'is'
            if sweep_input_scope == 'oos':
                run_oos_dir = self.paths['run_dir'] / 'oos'
                if engine_norm in {'v4_pivot_event', 'dual_engine'}:
                    for cand in [
                        run_oos_dir / '4_lstm_events_oos_thresholded.csv',
                        run_oos_dir / '4_lstm_events_oos.csv',
                        run_oos_dir / '4_lstm_events_thresholded.csv',
                        run_oos_dir / '4_lstm_events.csv',
                    ]:
                        if cand.exists():
                            lstm_csv = cand
                            break
                else:
                    for cand in [
                        run_oos_dir / '4_lstm_predictions_oos.csv',
                        run_oos_dir / '4_lstm_predictions.csv',
                    ]:
                        if cand.exists():
                            lstm_csv = cand
                            break
            if not lstm_csv.exists():
                if engine_norm in {'v4_pivot_event', 'dual_engine'}:
                    print(f"❌ 4_lstm_events.csv not found (required for v4_pivot_event)!")
                    print(f"   Ensure step 4 exported 4_lstm_events.csv.")
                    return {'success': False, 'error': '4_lstm_events.csv not found'}
                print(f"❌ 4_lstm_predictions.csv not found!")
                print(f"   Run generate_lstm_predictions first.")
                return {'success': False, 'error': '4_lstm_predictions.csv not found'}

            # Make the run directory self-contained: ensure the chosen input CSV exists under run_dir.
            try:
                if engine_norm in {'v4_pivot_event', 'dual_engine'}:
                    # Keep the exact filename (thresholded vs canonical) to avoid ambiguity.
                    run_lstm_csv = self.paths['run_dir'] / Path(lstm_csv).name
                else:
                    run_lstm_csv = self.paths['run_dir'] / '4_lstm_predictions.csv'
                if run_lstm_csv.exists():
                    lstm_csv = run_lstm_csv
                else:
                    target = lstm_csv
                    # Prefer symlink to avoid copying large files.
                    try:
                        target_resolved = target.resolve()
                        os.symlink(str(target_resolved), str(run_lstm_csv))
                        lstm_csv = run_lstm_csv
                    except Exception:
                        from shutil import copy2

                        copy2(str(target), str(run_lstm_csv))
                        lstm_csv = run_lstm_csv
            except Exception:
                # Non-fatal: continue using the discovered lstm_csv.
                pass
            
            print(f"   Input: {lstm_csv}")
            print(f"   Input scope: {sweep_input_scope}")

            # If v4_pivot_event is about to sweep on a tiny/stale event file, rebuild a thresholded
            # event set from the full predictions CSV (fast, no LSTM inference).
            try:
                if engine_norm in {'v4_pivot_event', 'dual_engine'} and str(Path(lstm_csv).name) == '4_lstm_events.csv':
                    import pandas as pd
                    import numpy as np

                    df_chk = pd.read_csv(str(lstm_csv), low_memory=False)
                    n_events = int(len(df_chk))
                    # Heuristic: <200 events usually indicates stale thresholds and breaks the sweep.
                    if n_events > 0 and n_events < 200:
                        preds_csv = self.paths['run_dir'] / '4_lstm_predictions.csv'
                        if not preds_csv.exists():
                            preds_csv = Path('storage/latest/4_lstm_predictions.csv')
                        if preds_csv.exists():
                            print(f"   ♻️  Detected tiny 4_lstm_events.csv ({n_events} rows): rebuilding thresholded events from {preds_csv}")
                            df_full = pd.read_csv(str(preds_csv), low_memory=False)
                            if 'timestamp' in df_full.columns:
                                df_full['timestamp'] = pd.to_datetime(df_full['timestamp'], errors='coerce', utc=True)

                            df_full = self._apply_lstm_signal_schema(df_full)
                            df_events = df_full[df_full.get('signal', 0) != 0].copy()

                            # Standardize pivot_score for v4_pivot_event sweeps.
                            try:
                                from algorithm.utils.pivot_score import standardize_pivot_score

                                df_events = standardize_pivot_score(df_events, overwrite=True)
                            except Exception:
                                if 'pivot_score' not in df_events.columns:
                                    df_events['pivot_score'] = np.zeros(len(df_events), dtype=float)

                            if 'pivot_direction_binary' not in df_events.columns or pd.to_numeric(df_events.get('pivot_direction_binary'), errors='coerce').isna().mean() >= 0.80:
                                if 'signal' in df_events.columns:
                                    s = pd.to_numeric(df_events['signal'], errors='coerce')
                                    df_events['pivot_direction_binary'] = np.where(s == 1, 0, np.where(s == -1, 1, 0)).astype(int)
                                else:
                                    df_events['pivot_direction_binary'] = np.zeros(len(df_events), dtype=int)

                            out_ev = self.paths['run_dir'] / '4_lstm_events_thresholded.csv'
                            self._save_csv(df_events, out_ev.name)
                            lstm_csv = out_ev
                            print(f"   ✅ Using rebuilt thresholded events: {lstm_csv} ({len(df_events)} rows)")
            except Exception:
                pass
            
            # Run sweep
            sweep_dir = self.paths['run_dir'] / 'sweep'
            max_evals = None
            try:
                if self.sweep_signals_max_evals is not None and int(self.sweep_signals_max_evals) > 0:
                    max_evals = int(self.sweep_signals_max_evals)
            except Exception:
                max_evals = None
            try:
                pipeline_cfg = (self.config.get('training', {}) or {}).get('pipeline', {}) or {}
                _ranking_weights = dict(pipeline_cfg.get('sweep_signals_ranking_weights') or {})
            except Exception:
                _ranking_weights = {}
            if not _ranking_weights:
                _ranking_weights = {'pf': 0.20, 'trades': 0.20, 'pnl': 0.60}

            best_config, best_results, leaderboard = sweep_signals(
                input_csv=str(lstm_csv),
                output_dir=str(sweep_dir),
                mode=self.sweep_signals_mode,
                engine=str(getattr(self, 'unified_policy_engine', 'dual_engine')),
                cost_per_trade_pct=self.cost_per_trade_pct,
                slippage_pct=self.slippage_pct,
                min_trades=int(self.sweep_signals_min_trades),
                max_trades=int(self.sweep_signals_max_trades),
                verbose=self.verbose,
                max_evals=max_evals,
                seed=int(self.sweep_signals_seed),
                ranking_weights=_ranking_weights,
                v4_pivot_event_direction_source=getattr(self, 'v4_pivot_event_direction_source', None),
            )

            # For v4_pivot_event: always hydrate configs from the sweep artifact so
            # generate_signals/backtest use the same execution_config selected in the sweep.
            try:
                eng_norm = str(getattr(self, 'unified_policy_engine', 'dual_engine') or 'dual_engine').strip().lower()
                if eng_norm == 'v4_pivot_event':
                    import json
                    from algorithm.policy.unified_policy_v4_pivot_event import (
                        V4PivotEventSignalConfig,
                        V4PivotEventExecutionConfig,
                    )

                    best_path = Path(sweep_dir) / 'best_config.json'
                    if best_path.exists():
                        with open(best_path, 'r') as f:
                            payload = json.load(f)
                        if isinstance(payload, dict):
                            self._signals_engine = 'v4_pivot_event'
                            hydrated_sig = V4PivotEventSignalConfig.from_dict(payload.get('signal_config') or {})
                            hydrated_exec = V4PivotEventExecutionConfig.from_dict(payload.get('execution_config') or {})

                            # Overlay OOS-validated execution config onto the IS sweep result.
                            # IS sweep optimizes SIGNAL params (piv_prob, quality_tier, confidence).
                            # EXECUTION params (min_gap, SL, TP) must come from OOS validation because
                            # IS sweep always picks min_gap=4 (min_trades=300 forces small gaps) and
                            # never enables TP/SL. This merge ensures fresh signal params + correct
                            # execution params land in one file → storage/runs/<train_id>/policy.json.
                            try:
                                prod_path = Path('config') / 'production_unified_policy.json'
                                if prod_path.exists():
                                    with open(prod_path) as f_prod:
                                        prod = json.load(f_prod)
                                    oos_exec = prod.get('execution_config') or {}
                                    if oos_exec and oos_exec.get('min_gap_bars') is not None:
                                        payload['execution_config'] = oos_exec
                                        hydrated_exec = V4PivotEventExecutionConfig.from_dict(oos_exec)
                                        with open(best_path, 'w') as f_out:
                                            json.dump(payload, f_out, indent=2)
                                        print(
                                            f"   ✅ Execution config merged from production_unified_policy.json: "
                                            f"min_gap={oos_exec.get('min_gap_bars')}, "
                                            f"SL={oos_exec.get('stop_loss_atr_mult')}x, "
                                            f"TP={oos_exec.get('take_profit_atr_mult')}x"
                                        )
                                        # Write merged policy to the current run directory.
                                        try:
                                            # Primary: run directory
                                            run_policy = self.run_dir / 'policy.json'
                                            run_policy.parent.mkdir(parents=True, exist_ok=True)
                                            with open(run_policy, 'w') as f_rp:
                                                json.dump(payload, f_rp, indent=2)
                                            print(
                                                f"   ✅ policy.json updated in {self.run_dir.name} "
                                                f"(min_gap={oos_exec.get('min_gap_bars')}, "
                                                f"SL={oos_exec.get('stop_loss_atr_mult')}x, "
                                                f"TP={oos_exec.get('take_profit_atr_mult')}x)"
                                            )
                                            self._write_train_manifest(policy_path=run_policy)
                                        except Exception as ap_err:
                                            print(f"   ⚠️  Could not write policy.json: {ap_err}")
                                        # Also keep config snapshot in run dir
                                        try:
                                            from shutil import copy2 as _copy2
                                            src_gc = Path('config') / 'global_config.json'
                                            if src_gc.exists():
                                                # Run dir snapshot
                                                dst_run = self.run_dir / 'config' / 'global_config.json'
                                                dst_run.parent.mkdir(parents=True, exist_ok=True)
                                                _copy2(str(src_gc), str(dst_run))
                                        except Exception:
                                            pass
                            except Exception as merge_err:
                                # Non-fatal: if merge fails, IS sweep exec config is used.
                                # This is safe — OOS params just won't be applied this run.
                                print(f"   ⚠️  OOS execution config merge skipped: {merge_err}")
                            self._v4_pivot_exec_config = hydrated_exec
                            # Override the local return value too (so printing + return payload are correct)
                            best_config = hydrated_sig
                elif eng_norm == 'dual_engine':
                    import json

                    best_path = Path(sweep_dir) / 'best_config.json'
                    if best_path.exists():
                        with open(best_path, 'r') as f:
                            payload = json.load(f)
                        if isinstance(payload, dict):
                            self._signals_engine = 'dual_engine'
                            self._v2_exec_config = payload.get('execution_config') or {}
                            self._signals_best_config = payload
                            best_config = payload
            except Exception:
                pass

            # Compare against incumbent (policy.sweep_config_path) so we don't silently regress.
            try:
                if engine_norm == 'v4_pivot_event':
                    inc_path = None
                    try:
                        inc_path = (self.config.get('policy', {}) or {}).get('sweep_config_path')
                    except Exception:
                        inc_path = None
                    if inc_path:
                        p_inc = Path(str(inc_path))
                        if not p_inc.is_absolute():
                            p_inc = Path(os.getcwd()) / p_inc
                        if p_inc.exists():
                            import json
                            import pandas as pd
                            from algorithm.policy.unified_policy_v4_pivot_event import (
                                UnifiedPolicyV4PivotEvent,
                                V4PivotEventSignalConfig,
                                V4PivotEventExecutionConfig,
                                run_backtest_with_costs,
                            )

                            df_eval = pd.read_csv(str(lstm_csv), low_memory=False)
                            if 'timestamp' in df_eval.columns:
                                df_eval['timestamp'] = pd.to_datetime(df_eval['timestamp'], errors='coerce', utc=True)

                            inc_payload = json.load(open(str(p_inc), 'r'))
                            inc_sig = V4PivotEventSignalConfig.from_dict(inc_payload.get('signal_config') or {})
                            inc_exec = V4PivotEventExecutionConfig.from_dict(inc_payload.get('execution_config') or {})
                            inc_policy = UnifiedPolicyV4PivotEvent(signal_config=inc_sig, execution_config=inc_exec)
                            inc_sig_df = inc_policy.generate_signals(df_eval, verbose=False)
                            inc_metrics = run_backtest_with_costs(
                                inc_sig_df,
                                signal_col='signal',
                                execution_config=inc_exec,
                                cost_per_trade_pct=float(self.cost_per_trade_pct),
                                slippage_pct=float(self.slippage_pct),
                            )

                            def _fmt(m):
                                return (
                                    f"net_pnl={float(m.get('net_pnl', 0.0) or 0.0):.2f}% "
                                    f"net_pf={float(m.get('net_pf', 0.0) or 0.0):.2f} "
                                    f"trades={int(m.get('trades', 0) or 0)} "
                                    f"L/S={int(m.get('long_trades', 0) or 0)}/{int(m.get('short_trades', 0) or 0)}"
                                )

                            print("\n🔎 Sweep comparison (new vs incumbent)")
                            print(f"   New:       {_fmt(best_results)}")
                            print(f"   Incumbent: {_fmt(inc_metrics)}  ({p_inc})")

                            # Prefer higher net_pnl; tie-breaker net_pf.
                            new_net_pnl = float(best_results.get('net_pnl', 0.0) or 0.0)
                            inc_net_pnl = float(inc_metrics.get('net_pnl', 0.0) or 0.0)
                            new_net_pf = float(best_results.get('net_pf', 0.0) or 0.0)
                            inc_net_pf = float(inc_metrics.get('net_pf', 0.0) or 0.0)
                            if (inc_net_pnl, inc_net_pf) > (new_net_pnl, new_net_pf):
                                print("   ✅ Keeping incumbent (better)")
                                # Override in-memory selection for subsequent steps.
                                self._signals_engine = 'v4_pivot_event'
                                self._signals_best_config = inc_sig
                                self._v4_pivot_exec_config = inc_exec
                                best_config = inc_sig
                                best_results = inc_metrics
                                # Also refresh run_dir sweep artifact for reproducibility of this run.
                                try:
                                    from shutil import copy2
                                    copy2(str(p_inc), str(Path(sweep_dir) / 'best_config.json'))
                                except Exception:
                                    pass
                            else:
                                print("   ✅ Keeping new sweep result")
            except Exception:
                pass
            
            # Store for later steps
            # NOTE: for v4_pivot_event this may already be hydrated above.
            self._signals_best_config = getattr(self, '_signals_best_config', None) or best_config
            self._signals_engine = str(getattr(self, '_signals_engine', getattr(self, 'unified_policy_engine', 'dual_engine')) or 'dual_engine').strip().lower()
            if self._signals_engine in {'v4_pivot_event', 'dual_engine'}:
                self._v4_events_csv = lstm_csv
            else:
                self._v3_lstm_csv = lstm_csv

            try:
                from shutil import copy2

                src_best = Path(sweep_dir) / 'best_config.json'
                if src_best.exists():
                    run_policy = self.paths['run_dir'] / 'policy.json'
                    copy2(src_best, run_policy)
                    self._write_train_manifest(policy_path=run_policy)
            except Exception:
                pass
            
            print(f"\n✅ Sweep completed!")
            try:
                eng = str(getattr(self, '_signals_engine', getattr(self, 'unified_policy_engine', 'dual_engine')) or 'dual_engine').strip().lower()
            except Exception:
                eng = 'dual_engine'

            if eng == 'v4_pivot_event':
                # V4 Pivot-Event config display
                if hasattr(best_config, 'to_dict'):
                    cfgd = best_config.to_dict()
                else:
                    cfgd = {}
                print(
                    "   Best (v4_pivot_event): "
                    f"piv_prob_min={cfgd.get('piv_prob_min', 'N/A')}, min_quality_tier={cfgd.get('min_quality_tier', 'N/A')}, "
                    f"min_quality_tier_sell={cfgd.get('min_quality_tier_sell', 'N/A')}"
                )
            elif eng == 'dual_engine':
                cfgd = dict(best_config.get('signal_config') or {}) if isinstance(best_config, dict) else {}
                print(
                    "   Best (dual_engine): "
                    f"family={cfgd.get('family', 'N/A')}, variant={cfgd.get('variant', 'N/A')}, "
                    f"spacing={cfgd.get('spacing_mode', 'none')}, spacing_bars={cfgd.get('spacing_bars', 'N/A')}"
                )
            elif eng == 'v4_event':
                cfgd = best_config.to_dict() if hasattr(best_config, 'to_dict') else {}
                print(
                    "   Best (v4_event): "
                    f"piv_thr={cfgd.get('piv_thr')}, min_emit={cfgd.get('min_emit_score')}, "
                    f"replace_within={cfgd.get('replace_within_bars')}, opp_margin={cfgd.get('opp_margin')}"
                )
            else:
                if float(best_config.lstm_prob_buy_threshold) != float(best_config.lstm_prob_sell_threshold) or float(best_config.buy_threshold) != float(best_config.sell_threshold):
                    print(
                        f"   Best: prob(buy/sell)={best_config.lstm_prob_buy_threshold:.2f}/{best_config.lstm_prob_sell_threshold:.2f}, "
                        f"score(buy/sell)={best_config.buy_threshold:.2f}/{best_config.sell_threshold:.2f}, "
                        f"ts={best_config.time_stop_bars}, gap={best_config.min_gap_bars}"
                    )
                else:
                    print(f"   Best: prob={best_config.lstm_prob_buy_threshold}, score={best_config.buy_threshold}, ts={best_config.time_stop_bars}, gap={best_config.min_gap_bars}")
            print(f"   Net PnL: {best_results.get('net_pnl', 0):.2f}%")
            print(f"   Trades: {best_results.get('trades', 0)}")
            
            # V4-aware report: print long_pf / short_pf
            if eng == 'v4_pivot_event':
                long_pf = best_results.get('long_pf', 0)
                short_pf = best_results.get('short_pf', 0)
                long_trades = best_results.get('long_trades', 0)
                short_trades = best_results.get('short_trades', 0)
                print(f"   Long: {long_trades} trades, PF={long_pf:.2f}")
                print(f"   Short: {short_trades} trades, PF={short_pf:.2f}")
                if short_trades == 0 or (short_pf < 1.0 and long_pf >= 1.0):
                    print(f"   ⚠️  Short side gated or underperforming")
            
            return {'success': True, 'best_config': best_config, 'results': best_results}
            
        except Exception as e:
            print(f"❌ Sweep error: {e}")
            import traceback
            traceback.print_exc()
            return {'success': False, 'error': str(e)}
    
    def _step_gso(self) -> Dict[str, Any]:
        """DEPRECATED (2026-06-10): Gold Sweep Optimizer removed.

        The GSO optimized (buy_min_prob, sell_min_prob, forbidden_hours) on the
        IS training window via a fast vectorized engine. Those parameters do NOT
        transfer to OOS (verified: gap 45/20 won in IS, was identical in the real
        OOS simulator) and are now obsolete: the live/OOS path calibrates side
        thresholds from immutable LSTM probs (FIX F) and takes hour gating ONLY
        from the de-trended ABC bad_hours_utc (SSOT). The optimizer was moved to
        scripts/archive/deprecated_gso_20260610/. The policy is ABC, not a per-run
        IS sweep. sweep_signals defaults to False; this is a guarded no-op.
        """
        self._log("⏭️  GSO deprecated (2026-06-10): policy is ABC SSOT, no IS param sweep. Skipping.") \
            if hasattr(self, '_log') else print("⏭️  GSO deprecated — skipping (policy is ABC).")
        return {'success': True, 'skipped': True, 'reason': 'gso_deprecated_abc_policy'}

    def _step_generate_signals_v3(self) -> Dict[str, Any]:
        """
        V3.0 Generate Signals.

        Uses best config from sweep (or defaults) to generate 5_signals.csv.

        Output:
        - run_dir/5_signals.csv
        """
        print(f"\n{'═'*60}")
        print(f"📡 GENERATE SIGNALS (Unified Policy)")
        print(f"{'═'*60}")

        try:
            print(f"   Engine: {str(getattr(self, 'unified_policy_engine', 'dual_engine') or 'dual_engine').strip().lower()}")
        except Exception:
            pass
        
        try:
            from algorithm.policy.unified_policy import UnifiedPolicy, UnifiedPolicyConfig
            import json
            import pandas as pd

            engine = str(getattr(self, 'unified_policy_engine', 'dual_engine') or 'dual_engine').strip().lower()
            current_engine = str(getattr(self, '_signals_engine', engine) or engine).strip().lower()
            
            # Get config:
            # - If we just swept in this run, `_signals_best_config` is set.
            # - Otherwise:
            #   - Always allow loading sweep artifacts from THIS run_dir (safe + reproducible)
            #   - Only load global sweep artifacts when sweep_signals is enabled
            #     (avoids accidentally reusing stale configs on "no-sweep" nightly runs).
            config = getattr(self, '_signals_best_config', None)
            enable_sweep_signals = bool(getattr(self, 'enable_sweep_signals', False))

            # When using V4 engine, config can be a V4 signal-config; trade-config is loaded from the artifact.
            if config is None:
                # 1) Prefer the exact run's sweep config (even if sweep_signals is currently disabled)
                run_best_cfg = self.paths['run_dir'] / 'sweep' / 'best_config.json'
                try:
                    if run_best_cfg.exists():
                        with open(run_best_cfg, 'r') as f:
                            payload = json.load(f)
                        if isinstance(payload, dict):
                            payload_engine = str(payload.get('engine', engine) or engine).strip().lower()

                            if 'signal_config' in payload:
                                config = payload
                                self._v2_exec_config = payload.get('execution_config') or {}
                                self._signals_engine = 'dual_engine'
                                print(f"   Loaded dual_engine config from run_dir: {run_best_cfg}")
                            elif 'config' in payload:
                                config = payload['config']
                                self._signals_engine = 'dual_engine'

                            # Compatibility: older sweep artifacts persisted only a subset of swept knobs
                            # inside payload['config'], while the full set lived in payload['results'].
                            # If the config still has defaults but results show non-default swept values,
                            # merge them in so generate_signals matches sweep evaluation.
                            try:
                                results = payload.get('results') if isinstance(payload, dict) else None
                                if isinstance(results, dict):
                                    mg = results.get('margin_gate', None)
                                    if mg is not None:
                                        mgf = float(mg)
                                        if mgf != 0.0:
                                            if float(getattr(config, 'lstm_margin_buy_threshold', 0.0) or 0.0) == 0.0:
                                                config.lstm_margin_buy_threshold = mgf
                                            if float(getattr(config, 'lstm_margin_sell_threshold', 0.0) or 0.0) == 0.0:
                                                config.lstm_margin_sell_threshold = mgf

                                    mq = results.get('min_quality_tier', None)
                                    if mq is not None:
                                        mqi = int(mq)
                                        if mqi > 0 and int(getattr(config, 'min_quality_tier', 0) or 0) == 0:
                                            config.min_quality_tier = mqi

                                    tb = results.get('allowed_time_buckets', None)
                                    if tb is not None and getattr(config, 'allowed_time_buckets', None) is None:
                                        if isinstance(tb, (list, tuple)) and len(tb) > 0:
                                            config.allowed_time_buckets = tuple(int(x) for x in tb)
                                        elif isinstance(tb, str):
                                            s = tb.strip()
                                            if s and s.lower() not in {"none", "null", "nan"}:
                                                try:
                                                    parsed = json.loads(s)
                                                except Exception:
                                                    parsed = None
                                                if isinstance(parsed, (list, tuple)) and len(parsed) > 0:
                                                    config.allowed_time_buckets = tuple(int(x) for x in parsed)
                            except Exception:
                                pass

                            if isinstance(config, UnifiedPolicyConfig):
                                print(
                                    f"   Loaded swept config from run_dir: {run_best_cfg} "
                                    f"(prob_buy={config.lstm_prob_buy_threshold}, prob_sell={config.lstm_prob_sell_threshold}, ts={config.time_stop_bars})"
                                )
                except Exception:
                    # Keep going; will fall back to defaults if nothing else works
                    pass

            if config is None and enable_sweep_signals:
                # 2) Prefer the exact run policy as the sweep seed for post-LSTM reruns.
                run_policy = self.paths['run_dir'] / 'policy.json'
                try:
                    if run_policy.exists():
                        with open(run_policy, 'r') as f:
                            payload = json.load(f)
                        if isinstance(payload, dict):
                            payload_engine = str(payload.get('engine', engine) or engine).strip().lower()
                            if 'signal_config' in payload:
                                config = payload
                                self._v2_exec_config = payload.get('execution_config') or {}
                                self._signals_engine = 'dual_engine'
                                print(f"   Loaded dual_engine seed policy from run_dir: {run_policy}")
                except Exception:
                    pass

            if config is None and (not enable_sweep_signals):
                run_policy = self.paths['run_dir'] / 'policy.json'
                try:
                    if run_policy.exists():
                        with open(run_policy, 'r') as f:
                            payload = json.load(f)
                        if isinstance(payload, dict):
                            payload_engine = str(payload.get('engine', engine) or engine).strip().lower()
                            if 'signal_config' in payload:
                                config = payload
                                self._v2_exec_config = payload.get('execution_config') or {}
                                self._signals_engine = 'dual_engine'
                                print(f"   [CSV-ONLY] Loaded policy.json from run_dir: {run_policy}")
                except Exception:
                    pass

            if config is None and (not enable_sweep_signals):
                raise FileNotFoundError(
                    "Sweep is disabled and no run-scoped policy was found.\n"
                    f"Checked: {self.paths['run_dir'] / 'policy.json'}\n"
                    f"Checked: {self.paths['run_dir'] / 'sweep' / 'best_config.json'}\n"
                    "SSOT hard mode forbids falling back to shared/global policy defaults."
                )

            if config is None:
                raise FileNotFoundError(
                    "No run-scoped production policy could be resolved for generate_signals.\n"
                    f"Run dir: {self.paths['run_dir']}\n"
                    "Expected run_dir/policy.json or run_dir/sweep/best_config.json."
                )
            # Cache for later steps
            self._signals_best_config = config

            # Resolve effective engine for downstream input selection
            current_engine = str(getattr(self, '_signals_engine', engine) or engine).strip().lower()

            from algorithm.lstm.score_loader import resolve_lstm_target_mode
            if hasattr(self, '_v4_events_csv'):
                lstm_csv = self._v4_events_csv
            else:
                # Prefer the thresholded event dataset when present.
                # dual_engine sweeps evaluate configs on
                # 4_lstm_events_thresholded.csv; using unthresholded events here inflates
                # density and breaks sweep↔generate↔backtest parity.
                lstm_csv = self.paths['run_dir'] / '4_lstm_events_thresholded.csv'
                if not lstm_csv.exists():
                    lstm_csv = self.paths['run_dir'] / '4_lstm_events.csv'
                if not lstm_csv.exists():
                    lstm_csv = Path('storage/latest/4_lstm_events_thresholded.csv')
                if not lstm_csv.exists():
                    lstm_csv = Path('storage/latest/4_lstm_events.csv')
                if not lstm_csv.exists():
                    for p in Path(active_runs_root()).glob('*/4_lstm_events_thresholded.csv'):
                        lstm_csv = p
                        break
                if not lstm_csv.exists():
                    for p in Path(active_runs_root()).glob('*/4_lstm_events.csv'):
                        lstm_csv = p
                        break
            if not Path(lstm_csv).exists():
                print(f"❌ 4_lstm_events.csv not found (required for {current_engine})!")
                return {'success': False, 'error': '4_lstm_events.csv not found'}
            
            print(f"   Input: {lstm_csv}")
            
            # Generate signals
            output_csv = self.paths['run_dir'] / '5_signals.csv'
            current_engine = str(current_engine or engine).strip().lower()

            # dual_engine: signal classes moved to archive (unified_policy_v1_0 superseded).
            # Import from archive for backward-compat with stored policy.json artifacts.
            try:
                from algorithm.policy.archive_legacy_20260602.unified_policy_v4_pivot_event import (
                    V4PivotEventExecutionConfig,
                )
                import sys as _sys
                _sys.modules.setdefault(
                    'algorithm.policy.unified_policy_v4_pivot_event',
                    _sys.modules['algorithm.policy.archive_legacy_20260602.unified_policy_v4_pivot_event'],
                )
                from algorithm.policy.archive_legacy_20260602.unified_policy_v1_0 import (
                    UnifiedPolicyV1_0,
                    UnifiedPolicyV1_0SignalConfig,
                )
            except Exception as _imp_err:
                raise ImportError(
                    f"Could not load signal-generation classes from archive: {_imp_err}. "
                    "dual_engine is the production engine; this path only runs for legacy policy.json artifacts."
                ) from _imp_err
            from algorithm.lstm.score_loader import (
                apply_lstm_score_filter,
                attach_lstm_scores,
                prepare_score_only_signal_input,
                resolve_lstm_score_filter_config,
            )

            sig_cfg = None
            exec_cfg = None

            if isinstance(config, dict):
                if isinstance(config.get('signal_config'), dict):
                    sig_cfg = UnifiedPolicyV1_0SignalConfig.from_dict(config.get('signal_config') or {})
                if isinstance(config.get('execution_config'), dict):
                    exec_cfg = V4PivotEventExecutionConfig.from_dict(config.get('execution_config') or {})

            if sig_cfg is None:
                sig_cfg = getattr(self, '_signals_best_config', None)
                if isinstance(sig_cfg, dict) and isinstance(sig_cfg.get('signal_config'), dict):
                    sig_cfg = UnifiedPolicyV1_0SignalConfig.from_dict(sig_cfg.get('signal_config') or {})
                if not isinstance(sig_cfg, UnifiedPolicyV1_0SignalConfig):
                    sig_cfg = UnifiedPolicyV1_0SignalConfig()

            if exec_cfg is None:
                exec_cfg = getattr(self, '_v2_exec_config', None)
                if isinstance(exec_cfg, dict):
                    exec_cfg = V4PivotEventExecutionConfig.from_dict(exec_cfg)
                if exec_cfg is None:
                    exec_cfg = V4PivotEventExecutionConfig()

            self._signals_best_config = {
                'engine': 'dual_engine',
                'signal_config': sig_cfg.to_dict(),
                'execution_config': exec_cfg.to_dict(),
            }
            self._v2_exec_config = exec_cfg

            # NOTE: Do NOT auto-inject calibration artifacts.
            # Calibration (thresholds_by_regime.json) must be explicitly enabled by setting
            # signal_config.calibrated_thresholds_path in the chosen policy config.
            # Auto-injecting can silently collapse signal density and break sweep↔backtest parity.
            policy = UnifiedPolicyV1_0(signal_config=sig_cfg, execution_config=exec_cfg)

            df_events = pd.read_csv(str(lstm_csv), low_memory=False)
            if 'timestamp' in df_events.columns:
                df_events['timestamp'] = pd.to_datetime(df_events['timestamp'], errors='coerce', utc=True)
            if 'event_score' not in df_events.columns and 'lstm_event_score' in df_events.columns:
                df_events['event_score'] = df_events['lstm_event_score']

            event_signals_df = policy.generate_signals(df_events, verbose=self.verbose)
            score_filter_cfg = resolve_lstm_score_filter_config(self.config)
            score_filter_stats = {}
            if score_filter_cfg.get('enabled', False):
                event_signals_df, score_filter_stats = apply_lstm_score_filter(
                    event_signals_df,
                    train_id=self.train_id,
                    config_obj=self.config,
                )
                if self.verbose:
                    thr = score_filter_stats.get('threshold_applied')
                    kept = int(score_filter_stats.get('rows_kept', len(event_signals_df)))
                    dropped = int(score_filter_stats.get('rows_dropped', 0))
                    mode = str(score_filter_cfg.get('mode', 'percentile'))
                    print(
                        f"   🎯 LSTM score filter: mode={mode} "
                        f"threshold={thr:.6f} kept={kept} dropped={dropped}"
                    )
                if len(event_signals_df) == 0:
                    print("   ⚠️  WARNING: no signals after LSTM filter")
            events_csv = self.paths['run_dir'] / '5_signals_events.csv'
            event_signals_df.to_csv(str(events_csv), index=False)

            from algorithm.policy.unified_policy_v4_pivot_event import (
                _apply_min_gap_per_side,
                _load_bar_timeline_csv,
                _project_event_signals_to_bars,
            )

            bars_csv = self.paths['run_dir'] / '4_lstm_predictions.csv'
            df_bars = _load_bar_timeline_csv(str(bars_csv))
            if 'signal' in df_bars.columns:
                df_bars = df_bars.rename(columns={'signal': 'lstm_signal'})

            full = _project_event_signals_to_bars(
                df_bars,
                event_signals_df,
                event_signal_col='signal',
                event_score_col='event_score',
            )
            if score_filter_cfg.get('enabled', False):
                full, _ = attach_lstm_scores(full, train_id=self.train_id)

            try:
                import numpy as np

                mg = int(getattr(exec_cfg, 'min_gap_bars', 0) or 0)
                if mg > 0 and 'signal' in full.columns:
                    sig = pd.to_numeric(full['signal'], errors='coerce').fillna(0).to_numpy(dtype=np.int8)
                    gated = _apply_min_gap_per_side(sig, mg)
                    full['signal'] = gated.astype(int)
            except Exception:
                pass

            full_csv = self.paths['run_dir'] / '5_signals_full.csv'
            full.to_csv(str(output_csv), index=False)
            full.to_csv(str(full_csv), index=False)
            self._v4_pivot_signals_full_csv = output_csv

            signals_df = full
            total_signals = int((signals_df['signal'] != 0).sum()) if 'signal' in signals_df.columns else 0
            buy_signals = int((signals_df['signal'] == 1).sum()) if 'signal' in signals_df.columns else 0
            sell_signals = int((signals_df['signal'] == -1).sum()) if 'signal' in signals_df.columns else 0
            density_pct = 100.0 * total_signals / len(signals_df) if len(signals_df) > 0 else 0.0
            diagnostics = {
                'total_signals': total_signals,
                'buy_signals': buy_signals,
                'sell_signals': sell_signals,
                'density_pct': density_pct,
            }
            if score_filter_stats:
                diagnostics.update({
                    'lstm_score_filter_enabled': bool(score_filter_cfg.get('enabled', False)),
                    'lstm_score_filter_mode': str(score_filter_cfg.get('mode', 'percentile')),
                    'lstm_score_threshold_applied': float(score_filter_stats.get('threshold_applied', float('nan'))),
                    'lstm_score_rows_kept': int(score_filter_stats.get('rows_kept', len(event_signals_df))),
                    'lstm_score_rows_dropped': int(score_filter_stats.get('rows_dropped', 0)),
                })
            try:
                stats = event_signals_df.attrs.get('dual_engine_stats', event_signals_df.attrs.get('unified_policy_v1_0_stats', {}))
                diagnostics.update(stats)
            except Exception:
                pass

            # Re-write 5_signals.csv as a CUMULATIVE dataset (event-space engines only):
            # 5_signals.csv ⊇ 4_lstm_predictions.csv (plus policy signal fields)
            #
            # For dual_engine and V4, generate_signals already produces complete output.
            if current_engine in {'dual_engine', 'v4_pivot_event', 'v4_event'}:
                try:
                    df_base = pd.read_csv(lstm_csv, low_memory=False)
                    if 'timestamp' in df_base.columns:
                        df_base['timestamp'] = pd.to_datetime(df_base['timestamp'], errors='coerce', utc=True)

                    sig = signals_df.copy()
                    if 'timestamp' in sig.columns:
                        sig['timestamp'] = pd.to_datetime(sig['timestamp'], errors='coerce', utc=True)

                    # Avoid clobbering the LSTM event signal column from step 4.
                    if 'signal' in df_base.columns and 'signal' in sig.columns:
                        df_base = df_base.rename(columns={'signal': 'lstm_signal'})

                    policy_cols = ['signal', 'score', 'raw_signal', 'raw_score', 'reason_flags', 'params_hash']
                    df_full = self._merge_cumulative_by_timestamp(
                        df_base,
                        sig,
                        overwrite_cols=policy_cols,
                        overwrite_prefixes=(),
                    )

                    # Persist cumulative output (backs up the signals-only file written by UnifiedPolicy)
                    self._save_csv(df_full, '5_signals.csv')
                except Exception as e:
                    print(f"   ⚠️  Could not build cumulative 5_signals.csv (keeping signals-only output): {e}")

            # Always mark step complete + refresh latest symlink
            self._update_registry('generate_signals')
            self._update_latest_symlink()
            
            # Store for backtest
            self._v3_signals_df = signals_df
            self._v3_signals_csv = output_csv
            
            print(f"\n✅ Signals generated!")
            print(f"   Total: {diagnostics['total_signals']} ({diagnostics['density_pct']:.2f}%)")
            print(f"   BUY: {diagnostics['buy_signals']}, SELL: {diagnostics['sell_signals']}")
            print(f"   Output: {output_csv}")
            
            return {'success': True, 'diagnostics': diagnostics}
            
        except Exception as e:
            print(f"❌ Generate signals error: {e}")
            import traceback
            traceback.print_exc()
            return {'success': False, 'error': str(e)}
    
    def _step_run_backtest_v3(self) -> Dict[str, Any]:
        """
        IS backtest — identical engine to OOS/freeze_audit.

        Uses run_causal_replay_v2 + apply_cb_elite_v2 (shared with
        scripts/freeze_audit.py and scripts/gold_sweep_optimizer.py) so
        IS and OOS metrics are directly comparable.

        Cost: production_policy.cost_pct (0.0264%) — same as OOS live.

        Output:
        - run_dir/6_backtest_trades.csv / .json
        - run_dir/6_backtest_equity.csv
        - run_dir/6_backtest_results.json
        """
        import json as _json
        import numpy as np
        import pandas as pd
        from datetime import datetime as _dt
        from scripts.freeze_audit import (
            _run_replay,
            apply_cb_elite_v2,
            EXEC_CFG_BASE,
            COST_CFG,
            PRODUCTION_COST_PCT,
        )

        print(f"\n{'═'*60}")
        print(f"📊 RUN BACKTEST IS — unified engine (causal_replay_v2 + CB_ELITE_V2)")
        print(f"   cost={PRODUCTION_COST_PCT}%  [parity OOS/freeze_audit]")
        print(f"{'═'*60}")

        try:
            # ── Load signals ──────────────────────────────────────────────────
            if hasattr(self, '_v3_signals_df'):
                signals_df = self._v3_signals_df
            else:
                signals_csv = self.paths['run_dir'] / '5_signals.csv'
                if not signals_csv.exists():
                    signals_csv = Path('storage/latest/5_signals.csv')
                if not signals_csv.exists():
                    print(f"❌ 5_signals.csv not found!")
                    return {'success': False, 'error': '5_signals.csv not found'}
                signals_df = pd.read_csv(signals_csv, low_memory=False)

            # ── Run replay ────────────────────────────────────────────────────
            # IS↔OOS PARITY: when training.use_canonical_replay_is is set (default),
            # the IS backtest uses the EXACT same engine the OOS simulator uses
            # (algorithm.engine.canonical_replay with trailing + per-hour cost +
            # unified_edge_policy params), instead of the legacy freeze_audit replay.
            # This makes IS and OOS results directly comparable / identical logic.
            _use_canon_is = True
            try:
                _use_canon_is = bool(
                    (self.config.get('training', {}) or {}).get('use_canonical_replay_is', True)
                )
            except Exception:
                _use_canon_is = True
            if _use_canon_is:
                try:
                    cb_trades = self._is_canonical_replay(signals_df)
                    raw_trades = cb_trades  # CB already inside canonical path / not applied here
                    print(f"   [IS=OOS] canonical_replay → {len(cb_trades)} trades")
                except Exception as _ce:
                    print(f"   ⚠️  canonical IS replay failed ({_ce}); falling back to legacy replay")
                    raw_trades = _run_replay(signals_df)
                    cb_trades  = apply_cb_elite_v2(raw_trades)
                    print(f"   raw={len(raw_trades)} trades → CB_ELITE_V2 → {len(cb_trades)} trades")
            else:
                raw_trades = _run_replay(signals_df)
                cb_trades  = apply_cb_elite_v2(raw_trades)
                print(f"   raw={len(raw_trades)} trades → CB_ELITE_V2 → {len(cb_trades)} trades")

            # ── Metrics ───────────────────────────────────────────────────────
            def _max_dd(arr: np.ndarray) -> float:
                if len(arr) == 0:
                    return 0.0
                cum = np.cumsum(arr)
                return float(-(cum - np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]).min())

            net_arr = np.array([float(t.get("net_pnl_pct", t.get("net_pnl", t.get("pnl_pct", 0.0))) or 0.0)
                                for t in cb_trades], dtype=float)
            gross_arr = np.array([float(t.get("gross_pnl_pct", t.get("gross_pnl", 0.0)) or 0.0)
                                  for t in cb_trades], dtype=float)
            sides = [str(t.get("side", "")).upper() for t in cb_trades]

            wins_g = gross_arr[gross_arr > 0];  loss_g = gross_arr[gross_arr < 0]
            pf  = float(wins_g.sum() / abs(loss_g.sum())) if len(loss_g) and wins_g.sum() > 0 else (float('inf') if wins_g.sum() > 0 else 0.0)
            wr  = float((net_arr > 0).mean() * 100.0) if len(net_arr) else 0.0

            is_long  = np.array([s == "BUY"  or s == "LONG"  for s in sides], dtype=bool)
            is_short = np.array([s == "SELL" or s == "SHORT" for s in sides], dtype=bool)

            def _side_m(mask):
                if not mask.any():
                    return {'trades': 0, 'pf': 0.0, 'wr': 0.0, 'pnl': 0.0}
                p = net_arr[mask]; g = gross_arr[mask]
                w = g[g > 0]; l = g[g < 0]
                _pf = float(w.sum() / abs(l.sum())) if len(l) and w.sum() > 0 else (float('inf') if w.sum() > 0 else 0.0)
                return {'trades': int(len(p)), 'pf': round(_pf, 2) if np.isfinite(_pf) else float('inf'),
                        'wr': round(float((p > 0).mean() * 100), 1), 'pnl': round(float(p.sum()), 4)}

            long_m  = _side_m(is_long)
            short_m = _side_m(is_short)

            results = {
                'trades':      len(cb_trades),
                'net_pnl':     round(float(net_arr.sum()), 4),
                'gross_pnl':   round(float(gross_arr.sum()), 4),
                'pf':          round(pf, 4) if np.isfinite(pf) else float('inf'),
                'wr':          round(wr, 2),
                'avg_pnl':     round(float(net_arr.mean()), 4) if len(net_arr) else 0.0,
                'max_dd_pct':  round(_max_dd(net_arr), 4),
                'long_trades': long_m['trades'],  'long_pf': long_m['pf'],
                'long_wr':     long_m['wr'],       'long_pnl': long_m['pnl'],
                'short_trades':short_m['trades'],  'short_pf': short_m['pf'],
                'short_wr':    short_m['wr'],       'short_pnl': short_m['pnl'],
                'cost_pct':    PRODUCTION_COST_PCT,
                'raw_trades':  len(raw_trades),
                'cb_blocked':  len(raw_trades) - len(cb_trades),
            }

            # ── Save trades CSV + JSON ────────────────────────────────────────
            trades_json_path = self.paths['run_dir'] / '6_backtest_trades.json'
            trades_csv_path  = self.paths['run_dir'] / '6_backtest_trades.csv'
            equity_csv_path  = self.paths['run_dir'] / '6_backtest_equity.csv'

            with open(trades_json_path, 'w') as f:
                _json.dump(cb_trades, f, indent=2, default=str)

            if cb_trades:
                pd.DataFrame(cb_trades).to_csv(str(trades_csv_path), index=False)
            else:
                pd.DataFrame().to_csv(str(trades_csv_path), index=False)

            exits = [t.get('exit_time', '') for t in cb_trades]
            eq_curve = np.cumsum(net_arr) if len(net_arr) else np.array([], dtype=float)
            df_eq = pd.DataFrame({
                'trade_index':    np.arange(1, len(net_arr) + 1, dtype=int),
                'exit_time':      exits,
                'net_pnl_pct':    net_arr,
                'equity_net_pct': eq_curve,
            })
            df_eq.to_csv(str(equity_csv_path), index=False)

            results['artifacts'] = {
                'trades_csv':  str(trades_csv_path),
                'trades_json': str(trades_json_path),
                'equity_csv':  str(equity_csv_path),
            }

            # ── Signal diagnostics ────────────────────────────────────────────
            sig_col = 'signal' if 'signal' in signals_df.columns else None
            n_buy  = int((signals_df[sig_col] == 1).sum())  if sig_col else 0
            n_sell = int((signals_df[sig_col] == -1).sum()) if sig_col else 0

            # ── Save 6_backtest_results.json ──────────────────────────────────
            output_json = self.paths['run_dir'] / '6_backtest_results.json'
            sig_cfg  = getattr(self, '_signals_best_config', None)
            config_dict = {
                'engine': 'dual_engine',
                'replay': 'run_causal_replay_v2 + apply_cb_elite_v2',
                'exec_cfg': EXEC_CFG_BASE,
                'cost_cfg': COST_CFG,
            }
            with open(output_json, 'w') as f:
                _json.dump({
                    'config':    config_dict,
                    'results':   results,
                    'timestamp': _dt.now().isoformat(),
                    'train_id':  self.train_id,
                    'costs':     {'cost_pct': PRODUCTION_COST_PCT},
                    'signals':   {'n_buy': n_buy, 'n_sell': n_sell},
                }, f, indent=2, default=str)

            # ── Persist applied artifacts ─────────────────────────────────────
            try:
                from shutil import copy2
                # Multi-asset: this dir is keyed ONLY by train_id, no asset namespace.
                # A non-gold train_id that happens to match a gold one (e.g. both named
                # train_20260601_000000) would silently overwrite gold's tracked applied/
                # snapshot — confirmed 2026-07-22 (SP500 --post-sweep-only clobbered gold's
                # real June sweep + backtest snapshot; restored via git checkout). Gold
                # keeps the identity path; non-gold gets its own namespaced subdir.
                applied_dir = Path('applied') if self.asset == 'gold' else Path('applied') / self.asset
                applied_dir.mkdir(parents=True, exist_ok=True)
                src_cfg = self.paths['run_dir'] / 'sweep' / 'best_config.json'
                if src_cfg.exists():
                    copy2(src_cfg, applied_dir / f'applied_dual_engine_best_{self.train_id}.json')
                copy2(output_json, applied_dir / f'applied_dual_engine_backtest_{self.train_id}.json')
            except Exception:
                pass

            # ── Print summary ─────────────────────────────────────────────────
            print(f"\n╔{'═'*62}╗")
            print(f"║  📈  IS Backtest Results (causal_replay_v2 + CB_ELITE_V2){'':<5}║")
            print(f"╠{'═'*62}╣")
            print(f"║     Trades : {results['trades']:<5}  CB blocked : {results['cb_blocked']:<5}  WR : {results['wr']:.1f}%{'':<9}║")
            print(f"║     PF     : {results['pf']:<8.3f}  Net PnL  : {results['net_pnl']:+.3f}%{'':<17}║")
            print(f"║     MaxDD  : {results['max_dd_pct']:.4f}%{'':<45}║")
            print(f"╠{'═'*62}╣")
            print(f"║     BUY  : {results['long_trades']:<4} trades  PF={results['long_pf']:.2f}  PnL={results['long_pnl']:+.3f}%{'':<11}║")
            print(f"║     SELL : {results['short_trades']:<4} trades  PF={results['short_pf']:.2f}  PnL={results['short_pnl']:+.3f}%{'':<11}║")
            print(f"╚{'═'*62}╝")
            print(f"   💾 {output_json}")

            return {'success': True, 'results': results}

        except Exception as e:
            print(f"❌ Backtest error: {e}")
            import traceback
            traceback.print_exc()
            return {'success': False, 'error': str(e)}
    
    def _step_run_audit(self) -> Dict[str, Any]:
        """
        Run pipeline audit on backtest trades.

        Uses ``algorithm.audit_core.run_audit_safe`` (non-blocking) and saves
        the result under ``storage/runs/<train_id>/7_audit_result.json``.

        Returns:
            Dict with 'success' and optional 'audit' payload.
        """
        print(f"\n╔{'═'*62}╗")
        print(f"║  🔍  Run Audit — Post-Backtest Quality Check{'':<18}║")
        print(f"╚{'═'*62}╝")

        try:
            from algorithm.audit_core import run_audit_safe, save_audit_result

            # Load backtest trades (CSV written by _step_run_backtest_v3)
            trades_csv = self.paths['run_dir'] / '6_backtest_trades.csv'
            trades_df = None
            if trades_csv.exists():
                trades_df = pd.read_csv(trades_csv, low_memory=False)
                print(f"   Loaded trades: {len(trades_df)} rows from {trades_csv.name}")
            else:
                print(f"   ⚠️  No 6_backtest_trades.csv found – audit will report zero trades")

            # Load signals (optional, for signal-level stats)
            signals_csv = self.paths['run_dir'] / '5_signals.csv'
            signals_df = None
            if signals_csv.exists():
                signals_df = pd.read_csv(signals_csv, low_memory=False)

            # Run audit (never raises)
            # cost_mode=True: pnl_pct values already include trading costs
            audit_result = run_audit_safe(
                trades_df=trades_df,
                signals_df=signals_df,
                prices_df=None,
                cost_mode=True,
            )

            # Save under run directory
            audit_path = self.paths['run_dir'] / '7_audit_result.json'
            save_audit_result(audit_result, audit_path)
            print(f"   💾 Audit saved: {audit_path}")

            # Print summary
            if audit_result.get('status') == 'ok':
                m = audit_result.get('metrics', {})
                print(f"\n   --- AUDIT SUMMARY ---")
                print(f"   Trades: {m.get('trades', 0)}")
                print(f"   Net PF: {m.get('net_pf', 0):.4f}")
                print(f"   Win Rate: {m.get('win_rate', 0):.2%}")
                print(f"   Max DD: {m.get('max_dd_pct', 0):.4f}%")
                density = m.get('density', {})
                if density:
                    print(f"   Density: {density.get('mean_tpd', 0):.1f} trades/day (mean)")
                sides = m.get('side_diagnostics', {})
                for side_name in ('long', 'short'):
                    sd = sides.get(side_name, {})
                    if sd.get('trades', 0) > 0:
                        print(f"   {side_name.upper()}: {sd['trades']} trades, PF={sd.get('net_pf', 0):.2f}, WR={sd.get('win_rate', 0):.2%}")
            else:
                print(f"   ⚠️  Audit status: {audit_result.get('status')} – {audit_result.get('error', 'unknown')}")

            print(f"{'═'*60}")
            return {'success': True, 'audit': audit_result}

        except Exception as e:
            # Audit is observability-only: never fails the pipeline.
            print(f"   ⚠️  Audit error (non-blocking): {e}")
            import traceback
            traceback.print_exc()
            return {'success': True, 'audit': {'status': 'error', 'error': str(e)}}

    def _step_run_backtest_with_profile(self) -> None:
        """
        DEPRECATED: Legacy backtest step.
        
        Use _step_run_backtest_with_profile() instead for profile-based
        backtest with dual gross/net reporting.
        
        This step is kept for backward compatibility and delegates to
        the profile-based engine internally.
        """
        print(f"\n{'─'*60}")
        print(f"🎯 STEP 6: Run Backtest (Legacy Wrapper)")
        print(f"{'─'*60}")
        print(f"⚠️  Note: Consider using run_backtest_signals=true with backtest_profile for full features.")
        
        try:
            # Load raw OHLCV/features data (prefer run_dir artifacts)
            raw_candidates = [
                self.paths['run_dir'] / '2_features.csv',
                self.paths['run_dir'] / '1_raw.csv',
                self.paths['run_dir'] / '1_features.csv',
                Path('storage/latest/2_features.csv'),
                Path('storage/latest/1_features.csv'),
                Path('gold_data.csv'),
            ]
            raw_csv = next((p for p in raw_candidates if p.exists()), None)
            
            if raw_csv is None or not raw_csv.exists():
                print(f"⚠️  OHLCV data not found")
                return
            
            df_raw = pd.read_csv(raw_csv, low_memory=False)
            
            # Load filtered signals
            signals_csv = self.paths['run_dir'] / '5_signals_filtered.csv'
            if not signals_csv.exists():
                signals_csv = Path('storage/latest/5_signals_filtered.csv')
            
            if not signals_csv.exists():
                print(f"⚠️  Filtered signals not found: {signals_csv}")
                print(f"   Run with generate_filtered_signals=true first")
                return
            
            df_signals = pd.read_csv(signals_csv, low_memory=False)

            # Backtest params from config
            bt_cfg = self.config.get('backtest', {}) or {}
            mode = str(bt_cfg.get('mode', 'fast')).lower()
            rp = bt_cfg.get('realistic_params', {}) or {}

            commission_pct = float(bt_cfg.get('commission_pct', 0.0005) or 0.0)
            slippage_pct = float(bt_cfg.get('slippage_pct', 0.0003) or 0.0)
            if mode == 'realistic':
                if 'commission_pct' in rp:
                    commission_pct = float(rp.get('commission_pct') or commission_pct)
                if 'slippage_pct' in rp:
                    slippage_pct = float(rp.get('slippage_pct') or slippage_pct)

            enter_on = str(bt_cfg.get('enter_on', 'next_bar_open')).lower()
            exit_on = str(bt_cfg.get('exit_on', 'next_bar_open')).lower()
            execution = 'next_bar_open' if ('next_bar_open' in (enter_on, exit_on)) else 'close'

            if self.verbose:
                print(f"   ⚙️  Backtest params (config): mode={mode}, execution={execution}")
                print(f"       Commission: {commission_pct*100:.3f}% per side (entry & exit)")
                print(f"       Slippage: {slippage_pct*100:.3f}% per side (entry & exit)")
                print(f"       Total RT cost: {(commission_pct + slippage_pct) * 2 * 100:.3f}%")
            
            # Run backtest (using internal function to avoid deprecation warnings)
            from algorithm.backtest.backtest_unified import _run_backtest_internal
            output_path = str(self.paths['run_dir'] / '6_backtest_signals.csv')
            result = _run_backtest_internal(
                df_raw=df_raw,
                df_signals=df_signals,
                commission_pct=commission_pct,
                slippage_pct=slippage_pct,
                execution=execution,
                output_path=output_path,
                verbose=self.verbose
            )
            
            # Also save to storage/latest
            import shutil
            latest_path = Path('storage/latest/6_backtest_signals.csv')
            try:
                src_resolved = Path(output_path).resolve()
                dst_resolved = latest_path.resolve()
            except Exception:
                src_resolved = Path(output_path)
                dst_resolved = latest_path

            if self._should_touch_legacy_pointers('training'):
                if src_resolved != dst_resolved:
                    latest_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy(output_path, latest_path)
            
            print(f"\n✅ Backtest complete!")
            print(f"   Trades: {result.get('total_trades', 0)}")
            print(f"   Profit Factor: {result.get('profit_factor', 0):.3f}")
            print(f"   Win Rate: {result.get('win_rate', 0):.1f}%")
            print(f"   Output: {output_path}")
            
        except Exception as e:
            print(f"❌ Error running backtest: {e}")
            import traceback
            traceback.print_exc()
    
    
# ==========================================
# MAIN
# ==========================================

def main():
    """Entry point principale."""
    from algorithm.chain_switch import assert_lstm_chain_enabled  # interruttore: config/system_mode.json
    assert_lstm_chain_enabled('gold_train.py')
    from pathlib import Path
    import argparse
    
    parser = argparse.ArgumentParser(description="Gold Training Pipeline")
    parser.add_argument('--config', type=str, help="Path config file")
    parser.add_argument('--asset', type=str, default='gold',
                        help="Asset overlay config/assets/<asset>.json (default: gold, identity no-op). "
                             "Non-gold assets inject their own symbol/interval/market-hours/bad-hours "
                             "and must use a namespaced runs_root (see ROADMAP_MULTIASSET.md).")
    parser.add_argument('--verbose', action='store_true', help="Output dettagliato")
    parser.add_argument('--output-dir', type=str, help="Custom output directory (default: storage/runs/<train_id>)")
    parser.add_argument('--fetch-days', type=int, help="Giorni da scaricare (override config)")
    parser.add_argument(
        '--preset',
        choices=[
            'none',
            'from_sweep_signals',
            'from_sweep_signals_v4_event',
            'lstm_predictions_only',
            'labels_only',
            'labels_to_end',
            'from_lstm_pre',
            'from_lstm_post',
            'lstm_full',
            'full',
        ],
        default='none',
        help=(
            "Preset pipeline: "
            "from_sweep_signals (active unified policy path: da 4_lstm_events_thresholded.csv/4_lstm_events.csv: sweep_signals→5_signals→backtest), "
            "from_sweep_signals_v4_event (DEPRECATED alias storico → from_sweep_signals), "
            "full (features→labels→LSTM pre→predictions→sweep_signals→backtest), "
            "lstm_full (fino a LSTM predictions), "
            "from_lstm_pre (da pre-sweep fino a fine), "
            "from_lstm_post (da post-LSTM: signals→backtest)"
        ),
    )
    parser.add_argument(
        '--end-date',
        type=str,
        default=None,
        help=(
            "Override runtime per training.end_date (es. '2026-06-01'). "
            "Deriva automaticamente il train_id (train_YYYYMMDD_000000) e imposta IS cutoff. "
            "Usa con --train-id per specificare cartella esplicitamente, oppure da solo "
            "per derivazione automatica da end_date. Non scrive config."
        ),
    )
    parser.add_argument('--fetch-data', action='store_true',
                       help="Forza fetch_data=true per questa run (solo runtime, non scrive config)")
    parser.add_argument('--no-auto-disable', action='store_true',
                       help="Disabilita auto-disable dei flag nel config per questa run")
    parser.add_argument('--sweep-lstm-pre-mode', choices=['quick', 'auto', 'extended', 'full'],
                       help="Override modalità sweep LSTM PRE")
    parser.add_argument('--sweep-lstm-post-mode', choices=['quick', 'auto', 'extended', 'full'],
                       help="Override modalità sweep LSTM POST")
    parser.add_argument('--sweep-signals-mode', choices=['quick', 'extended', 'full'],
                       help="Override modalità sweep segnali (V3 unified_policy)")
    parser.add_argument('--sweep-signals-max-evals', type=int,
                       help="Numero massimo eval per sweep segnali (sampling; evita full-grid)")
    parser.add_argument('--sweep-signals-seed', type=int,
                       help="Seed RNG per sweep segnali (sampling deterministico)")
    parser.add_argument('--sweep-signals-min-trades', type=int,
                       help="Min trades target per sweep segnali (reject fuori range)")
    parser.add_argument('--sweep-signals-max-trades', type=int,
                       help="Max trades target per sweep segnali (reject fuori range)")
    # RIMOSSI 2026-08-08: --sweep-labels e --sweep-mode, che governavano il percorso
    # CLI legacy dello sweep label (gold spot, scriveva la SSOT condivisa). Nessuno
    # script del repository li passava. --auto-apply/--no-auto-apply RESTANO: gli altri
    # sweep (soglie, segnali) li leggono via `self.auto_apply`.
    parser.add_argument('--auto-apply', action='store_true',
                       help="(Compat) Auto-applica best config da sweep (DEFAULT: ON)")
    parser.add_argument('--no-auto-apply', action='store_true',
                       help="Disabilita auto-apply: gli sweep NON scriveranno su global_config.json")
    parser.add_argument(
        '--force-relabel',
        action='store_true',
        help="Forza rigenerazione labels anche se esiste già storage/runs/<train_id>/3_labels.csv (runtime only).",
    )

    # LSTM smoke / caps (runtime-only)
    parser.add_argument(
        '--lstm-smoke',
        action='store_true',
        help="Abilita smoke-run LSTM (runtime-only): applica cap per epoche/righe via env vars (non scrive config).",
    )
    parser.add_argument(
        '--lstm-max-epochs',
        type=int,
        default=None,
        help="Cap runtime per LSTM epochs (imposta env LSTM_MAX_EPOCHS).",
    )
    parser.add_argument(
        '--lstm-max-rows',
        type=int,
        default=None,
        help="Cap runtime per righe training LSTM (imposta env LSTM_MAX_ROWS; usa tail).",
    )

    parser.add_argument(
        '--skip-timeline-sniper-acceptance',
        action='store_true',
        help="Disabilita la gate 'timeline_sniper_acceptance' (runtime only, non scrive config). Utile per nightly/debug quando la gate blocca la pipeline.",
    )

    parser.add_argument(
        '--timeline-sniper-within-col',
        default=None,
        help="Override runtime: colonna within-N usata per la pivot_prob_separation (es. pivot_within_N_binary, pivot_within_N_soft). Non scrive config.",
    )
    parser.add_argument(
        '--timeline-sniper-within-threshold',
        type=float,
        default=None,
        help="Override runtime: soglia per separazione (default 0.5). Utile se within_col è soft/continuo. Non scrive config.",
    )
    parser.add_argument(
        '--timeline-sniper-min-side-frac',
        type=float,
        default=None,
        help="Override runtime: min_side_frac per balance BUY/SELL nella gate timeline-sniper. Non scrive config.",
    )
    parser.add_argument(
        '--timeline-sniper-min-prob-separation',
        type=float,
        default=None,
        help="Override runtime: min_prob_separation nella gate timeline-sniper. Non scrive config.",
    )

    parser.add_argument(
        '--v4-pivot-event-direction-source',
        choices=['pivot_direction_binary', 'lstm_direction_pred', 'lstm_dir_probs'],
        default=None,
        help=(
            "Override runtime for engine v4_pivot_event: which column/head provides direction. "
            "Default keeps existing behavior (pivot_direction_binary). Useful for dense-label regime where label-direction is masked. "
            "Runtime-only (non scrive config)."
        ),
    )
    
    parser.add_argument(
        '--promote',
        action='store_true',
        help=(
            "After training completes, promote the run artifacts into storage/runs/<train_id>/ and set "
            "config/global_config.json → training.active_train_id (SSOT)."
        )
    )
    parser.add_argument(
        '--promote-policy',
        type=str,
        default=None,
        help=(
            "Custom policy config to use when promoting. "
            "Supports friendly aliases: 'sweep' (default), 'winner', 'dir_pred', 'production'. "
            "If omitted, promotion uses the run's own sweep/best_config.json."
        )
    )
    parser.add_argument(
        '--post-sweep-only',
        action='store_true',
        help=(
            "Post-sweep-only mode: skip all training stages and run only "
            "sweep_signals → generate_signals → backtest → audit using "
            "existing artifacts from --train-id run directory. "
            "Requires --train-id."
        ),
    )
    parser.add_argument(
        '--train-id',
        type=str,
        default=None,
        help=(
            "Explicit train ID to use (e.g. train_20260131_235900). "
            "Sets output-dir to storage/runs/<train_id>/ so the pipeline "
            "reads/writes exclusively from that run (SSOT). "
            "If ZIPs exist but CSVs are missing, they are auto-extracted."
        ),
    )
    parser.add_argument(
        '--csv-only',
        action='store_true',
        help=(
            "CSV-only mode: disable all data fetching and model training. "
            "Use only pre-generated CSV artifacts from --train-id. "
            "Implies --post-sweep-only when combined with --train-id."
        ),
    )
    
    args = parser.parse_args()

    # --asset: install the per-asset run namespace BEFORE any train_id → path resolution
    # in main() (the --train-id block below + resolve_from_train_id). Gold leaves it unset
    # (storage/runs) → identity. This is what makes a non-gold run land in storage/runs_<asset>/.
    if getattr(args, 'asset', 'gold') != 'gold':
        from algorithm.assets.asset_config import load_asset_config
        from algorithm.storage.artifact_resolver import set_active_runs_root
        _acfg = load_asset_config(args.asset)
        set_active_runs_root((_acfg.get('paths') or {}).get('runs_root'))
        print(f"[ASSET] run namespace: {active_runs_root()} (asset={args.asset})")

    # --end-date: runtime override for training.end_date + auto-derive train_id
    if getattr(args, 'end_date', None):
        import re as _re
        _ed = str(args.end_date).strip()
        # Validate format YYYY-MM-DD
        if not _re.fullmatch(r'\d{4}-\d{2}-\d{2}', _ed):
            print(f"❌ --end-date deve essere formato YYYY-MM-DD (es. 2026-06-01), ricevuto: '{_ed}'")
            sys.exit(1)
        # Inject into config (runtime-only, no write)
        try:
            import json as _json
            _cfg_path = Path(args.config) if args.config else Path("config/global_config.json")
            with open(_cfg_path) as _f:
                _cfg_data = _json.load(_f)
            _cfg_data.setdefault('training', {})['use_end_date'] = True
            _cfg_data['training']['end_date'] = _ed
            # Derive train_id from end_date (YYYYMMDD_000000)
            _derived_tid = f"train_{_ed.replace('-', '')}{'01'[:8-len(_ed.replace('-', ''))]}_000000"
            _derived_tid = f"train_{_ed.replace('-', '')}_000000"
            # Auto-set --train-id if not provided
            if not args.train_id:
                args.train_id = _derived_tid
                print(f"[END-DATE] train_id derivato: {args.train_id}")
            # RIMOSSE 2026-07-29 le due env var `_GOLD_TRAIN_END_DATE_OVERRIDE` e
            # `_GOLD_TRAIN_USE_END_DATE`: venivano scritte qui e non lette da NESSUNO
            # (grep sull'intero repo: solo questi due set). Suggerivano un canale di
            # override che non esiste. L'override vero avviene piu' sotto, via
            # `pipeline.config.set(..., save=False)`.
            print(f"[END-DATE] IS cutoff: {_ed} (IS finisce giorno prima, OOS parte dal {_ed})")
        except Exception as _ex:
            print(f"⚠️  --end-date override warning: {_ex}")

    # Apply LSTM runtime caps before the pipeline runs.
    # These are consumed by algorithm/lstm/lstm_orchestrator.py.
    try:
        if args.lstm_smoke and args.lstm_max_epochs is None:
            args.lstm_max_epochs = 2
        if args.lstm_smoke and args.lstm_max_rows is None:
            args.lstm_max_rows = 40000

        if args.lstm_max_epochs is not None and int(args.lstm_max_epochs) > 0:
            os.environ['LSTM_MAX_EPOCHS'] = str(int(args.lstm_max_epochs))
        if args.lstm_max_rows is not None and int(args.lstm_max_rows) > 0:
            os.environ['LSTM_MAX_ROWS'] = str(int(args.lstm_max_rows))
    except Exception:
        pass

    # --csv-only implies --post-sweep-only when combined with --train-id
    if getattr(args, 'csv_only', False) and args.train_id and not args.post_sweep_only:
        args.post_sweep_only = True
        print("[CSV-ONLY] --csv-only implies --post-sweep-only (fetch/train disabled)")

    # ------------------------------------------------------------------
    # --train-id: resolve run dir & auto-extract ZIPs → CSVs
    # ------------------------------------------------------------------
    if args.train_id:
        _tid_run_dir = Path(active_runs_root()) / args.train_id
        if not _tid_run_dir.is_dir():
            # Allow creation when --end-date is driving a brand-new month train
            if getattr(args, 'end_date', None):
                _tid_run_dir.mkdir(parents=True, exist_ok=True)
                print(f"[TRAIN_ID] ✨ Creata nuova run dir: {_tid_run_dir}")
            else:
                print(f"❌ Run directory not found: {_tid_run_dir}")
                sys.exit(1)
        # Override output-dir so the pipeline uses exactly this run
        args.output_dir = str(_tid_run_dir)

        # Auto-extract ZIPs → flat CSVs/JSONs (FASE A)
        try:
            from algorithm.storage.artifact_resolver import (
                extract_zips_to_csvs,
                resolve_from_train_id,
            )
            extracted = extract_zips_to_csvs(_tid_run_dir)
            if extracted:
                print(f"[TRAIN_ID] Extracted {len(extracted)} artifact(s) from ZIPs")
            # Print SSOT truth table
            arts = resolve_from_train_id(args.train_id)
            arts.print_summary()
        except Exception as _e:
            print(f"⚠️  Artifact resolution warning: {_e}")

    # --post-sweep-only validation
    if args.post_sweep_only and not args.train_id:
        print("❌ --post-sweep-only requires --train-id <train_id>")
        sys.exit(1)

    def _apply_pipeline_preset(p: 'GoldTrainingPipeline', preset: str) -> None:
        """Applica preset runtime senza modificare il file config."""
        # NOTE: Training pipeline now honors the active production engine.
        # We keep legacy preset names only for backward compatibility.
        if preset == 'none':
            return

        if preset == 'from_lstm_pre':
            # Assume che features/labels siano già disponibili nello stato caricato
            p.enable_sweep_lstm_pre = True
            p.enable_lstm = True
            p.enable_lstm_predictions = True
            # Post-LSTM production path: sweep_signals → generate_signals → backtest
            p.enable_raw_signals = False
            p.enable_filtered_signals = False
            p.enable_sweep_signals = True
            p.enable_generate_signals = True
            p.enable_backtest = True
            # GBM NON usato in produzione (dual_engine LSTM-only)
            return

        if preset == 'from_sweep_signals':
            # Assume existing 4_lstm_predictions.csv is available in storage/latest or in the latest run.
            # Run only: sweep_signals → generate_signals → backtest
            p.enable_fetch = False
            p.enable_features = False
            p.enable_labels = False
            p.enable_sweep_lstm_pre = False
            p.enable_lstm = False
            p.enable_lstm_predictions = False

            # Disable legacy post-LSTM signals path
            p.enable_raw_signals = False
            p.enable_filtered_signals = False

            # Post-LSTM production path: sweep_signals → generate_signals → backtest
            p.enable_sweep_signals = True
            p.enable_generate_signals = True
            p.enable_backtest = True

            return

        if preset == 'from_sweep_signals_v4_event':
            # DEPRECATED: v4_event is no longer supported in training.
            # Keep name as an alias for older scripts/tasks.
            print("[PRESET] ⚠️  'from_sweep_signals_v4_event' is DEPRECATED. Using V4 Pivot-Event (from_sweep_signals) instead.")
            _apply_pipeline_preset(p, 'from_sweep_signals')
            return

        if preset == 'lstm_predictions_only':
            # Regenerate 4_lstm_predictions.csv using the current LSTM model artifacts,
            # without retraining and without running downstream signal/backtest steps.
            # Useful for schema changes (e.g., exporting tier/bucket columns).
            p.enable_fetch = False
            p.enable_features = False
            p.enable_labels = False
            p.enable_sweep_lstm_pre = False
            p.enable_lstm = False
            p.enable_lstm_predictions = True
            p.enable_sweep_lstm_threshold = False

            # Disable legacy post-LSTM signals path
            p.enable_raw_signals = False
            p.enable_filtered_signals = False

            # Disable V3 path by default; user can run sweep_signals separately
            p.enable_sweep_signals = False
            p.enable_generate_signals = False
            p.enable_backtest = False

            return

        if preset == 'labels_only':
            # Regenerate 3_labels.csv (including schema_v2 enrichment) using existing features,
            # without retraining models or running sweeps/backtests.
            p.enable_fetch = False
            p.enable_features = False
            p.enable_labels = True

            # Do not run labeling sweep here (labels_only should be fast and deterministic).
            p.enable_sweep_labeling = False

            p.enable_sweep_lstm_pre = False
            p.enable_lstm = False
            p.enable_lstm_predictions = False
            p.enable_sweep_lstm_threshold = False

            # Disable legacy post-LSTM signals path
            p.enable_raw_signals = False
            p.enable_filtered_signals = False

            # Disable V3 path
            p.enable_sweep_signals = False
            p.enable_generate_signals = False
            p.enable_backtest = False

            return

        if preset == 'labels_to_end':
            # Run from labels through the end of the V3 post-LSTM pipeline WITHOUT running sweeps.
            # Assumes an existing features dataset is available (loaded from storage/latest or root).
            p.enable_fetch = False
            p.enable_features = False
            p.enable_labels = True

            # Do NOT run LSTM sweeps here (requested: focus on labels + training targets).
            p.enable_sweep_labeling = False
            p.enable_sweep_lstm_pre = False
            p.enable_sweep_lstm_threshold = False

            p.enable_lstm = True
            p.enable_lstm_predictions = True

            # Disable legacy post-LSTM signals path
            p.enable_raw_signals = False
            p.enable_filtered_signals = False

            # V3 path: generate signals + backtest, but skip sweep_signals
            p.enable_sweep_signals = False
            p.enable_generate_signals = True
            p.enable_backtest = True

            return

        if preset == 'from_lstm_post':
            # Assume che predizioni LSTM e artefatti precedenti siano già disponibili.
            # Post-LSTM signal generation (v2.0)
            p.enable_raw_signals = True
            p.enable_filtered_signals = True
            p.enable_backtest = True
            return


        if preset == 'lstm_full':
            # LSTM pipeline only: features → labels → sweep_lstm_pre → train → predictions.
            # Explicitly disable any downstream signal/backtest/GBM steps so this preset
            # is safe even if the config file has those enabled.
            p.enable_features = True
            p.enable_labels = True
            p.enable_sweep_labeling = False
            p.enable_sweep_lstm_pre = True
            p.enable_lstm = True
            p.enable_lstm_predictions = True
            p.enable_sweep_lstm_threshold = False

            # Disable legacy post-LSTM signals path
            p.enable_raw_signals = False
            p.enable_filtered_signals = False

            # Disable V3/V4 post-LSTM policy path
            p.enable_sweep_signals = False
            p.enable_generate_signals = False
            p.enable_backtest = False

            return

        if preset == 'full':
            p.enable_features = True
            p.enable_labels = True
            p.enable_sweep_lstm_pre = True
            p.enable_lstm = True
            p.enable_lstm_predictions = True
            # Post-LSTM signal generation (v2.0)
            p.enable_raw_signals = True
            p.enable_filtered_signals = True
            p.enable_backtest = True
            return

    # Apply sweep-signals overrides (runtime only)
    # Note: GoldTrainingPipeline reads defaults from config; these args allow fast iteration.
    # These assignments occur after pipeline construction (see below).
    
    # RIMOSSO 2026-08-08 — il percorso CLI `--sweep-labels`.
    # Era l'entry point dell'era gold spot: girava sul `gold_data.csv` di ROOT,
    # promuoveva i pick nella `config/global_config.json` CONDIVISA con
    # `auto_apply=True` di default, e usciva senza allenare. Nessuno script del
    # repository lo invocava, gold spot e' deprecato dal 2026-08-03, e lo sweep
    # oggi pretende il config DEL RUN come base di valutazione — cosa che questo
    # percorso non ha. Lo sweep delle label vive dentro la pipeline
    # (`step_sweep_labeling`), che lo chiama col config del run e applica i pick
    # al run stesso.

    # Inizializza pipeline (se NON sweep)
    pipeline = GoldTrainingPipeline(
        config_path=args.config,
        verbose=args.verbose or True,
        output_dir=args.output_dir,
        asset=args.asset
    )

    # Runtime-only override: force relabel even when 3_labels.csv exists.
    if getattr(args, 'force_relabel', False):
        pipeline.force_relabel = True

    # Runtime-only: --end-date override injected into pipeline config
    if getattr(args, 'end_date', None):
        try:
            pipeline.config.set('training.use_end_date', True, save=False)
            pipeline.config.set('training.end_date', str(args.end_date).strip(), save=False)
            pipeline.config.set('training.active_train_id', args.train_id, save=False)
            # Only enable fetch if config explicitly allows it; don't override fetch_data=false
            _fetch_cfg = (pipeline.config.get('training', {}) or {}).get('pipeline', {}) or {}
            if _fetch_cfg.get('fetch_data', False):
                pipeline.enable_fetch = True
        except Exception:
            pass

    # Runtime-only: v4_pivot_event direction source override.
    if getattr(args, 'v4_pivot_event_direction_source', None):
        try:
            pipeline.v4_pivot_event_direction_source = str(args.v4_pivot_event_direction_source).strip().lower()
        except Exception:
            pipeline.v4_pivot_event_direction_source = None

    # Runtime-only: allow bypassing the hard acceptance gate for timeline-sniper.
    if getattr(args, 'skip_timeline_sniper_acceptance', False):
        try:
            pipeline.config.set('training.pipeline.timeline_sniper_acceptance.enabled', False, save=False)
        except Exception:
            pass

    # Runtime-only: tune timeline-sniper acceptance without writing config.
    if getattr(args, 'timeline_sniper_within_col', None):
        try:
            pipeline.config.set('training.pipeline.timeline_sniper_acceptance.within_col', str(args.timeline_sniper_within_col), save=False)
        except Exception:
            pass
    if getattr(args, 'timeline_sniper_within_threshold', None) is not None:
        try:
            pipeline.config.set('training.pipeline.timeline_sniper_acceptance.within_threshold', float(args.timeline_sniper_within_threshold), save=False)
        except Exception:
            pass
    if getattr(args, 'timeline_sniper_min_side_frac', None) is not None:
        try:
            pipeline.config.set('training.pipeline.timeline_sniper_acceptance.min_side_frac', float(args.timeline_sniper_min_side_frac), save=False)
        except Exception:
            pass
    if getattr(args, 'timeline_sniper_min_prob_separation', None) is not None:
        try:
            pipeline.config.set('training.pipeline.timeline_sniper_acceptance.min_prob_separation', float(args.timeline_sniper_min_prob_separation), save=False)
        except Exception:
            pass


    # Sweeps auto-apply by default; can be disabled via --no-auto-apply.
    # Non-gold: the constructor forces auto_apply=False (shared-config leak fix, see
    # MULTIASSET_ROADMAP "FIXED — shared-config leak"). This CLI line must NOT undo it
    # (audit 2026-07-23 B2: it did, re-enabling writes to gold's shared SSOT config).
    if getattr(pipeline, 'asset', 'gold') == 'gold':
        pipeline.auto_apply = (not args.no_auto_apply)
    elif args.no_auto_apply is False and pipeline.verbose:
        print("   [ASSET] auto_apply resta False (non-gold): le scritture su config condivisi sono disabilitate")

    # Runtime overrides / presets (NON scrivono config)
    if args.no_auto_disable:
        pipeline.auto_disable_on_completion = False
        if pipeline.verbose:
            print(
                "\n[CONFIG] ⚠️  --no-auto-disable attivo: i flag in config/global_config.json NON verranno auto-disabilitati.\n"
                "         Quindi i flag pipeline resteranno 'true' finché non li cambi a mano o rilanci senza questo flag.\n"
            )
    if args.fetch_data:
        pipeline.enable_fetch = True
    if args.post_sweep_only:
        # Override: acts like from_sweep_signals but uses the explicit --train-id run
        _apply_pipeline_preset(pipeline, 'from_sweep_signals')
        if pipeline.verbose:
            print(f"\n[POST-SWEEP-ONLY] Using artifacts from {args.train_id}")
        # --csv-only: skip sweep, use existing policy.json directly
        if getattr(args, 'csv_only', False):
            pipeline.enable_sweep_signals = False
            print("[CSV-ONLY] Sweep disabled — using existing policy.json from run dir")
    elif args.preset and args.preset != 'none':
        _apply_pipeline_preset(pipeline, args.preset)
    if args.sweep_lstm_pre_mode:
        pipeline.sweep_lstm_pre_mode = args.sweep_lstm_pre_mode
        pipeline.enable_sweep_lstm_pre = True
    if args.sweep_lstm_post_mode:
        pipeline.sweep_lstm_post_mode = args.sweep_lstm_post_mode
        if pipeline.verbose:
            print("[POLICY] ⚠️  --sweep-lstm-post-mode is ignored (DISABLED_BY_DESIGN)")

    # Sweep-signals (Unified Policy) runtime overrides
    if args.sweep_signals_mode:
        pipeline.sweep_signals_mode = args.sweep_signals_mode
        pipeline.enable_sweep_signals = True
        try:
            pipeline.config.set('training.pipeline.sweep_signals_mode', args.sweep_signals_mode, save=False)
        except Exception:
            pass
    if args.sweep_signals_max_evals is not None:
        pipeline.sweep_signals_max_evals = int(args.sweep_signals_max_evals)
        pipeline.enable_sweep_signals = True
        try:
            pipeline.config.set('training.pipeline.sweep_signals_max_evals', int(args.sweep_signals_max_evals), save=False)
        except Exception:
            pass
    if args.sweep_signals_seed is not None:
        pipeline.sweep_signals_seed = int(args.sweep_signals_seed)
        try:
            pipeline.config.set('training.pipeline.sweep_signals_seed', int(args.sweep_signals_seed), save=False)
        except Exception:
            pass
    if args.sweep_signals_min_trades is not None:
        pipeline.sweep_signals_min_trades = int(args.sweep_signals_min_trades)
        try:
            pipeline.config.set('training.pipeline.sweep_signals_min_trades', int(args.sweep_signals_min_trades), save=False)
        except Exception:
            pass
    if args.sweep_signals_max_trades is not None:
        pipeline.sweep_signals_max_trades = int(args.sweep_signals_max_trades)
        try:
            pipeline.config.set('training.pipeline.sweep_signals_max_trades', int(args.sweep_signals_max_trades), save=False)
        except Exception:
            pass

    if pipeline.verbose and args.preset != 'none':
        print("\n[PRESET] ⚙️  Pipeline runtime preset applicato:")
        print(f"   preset: {args.preset}")
        print(f"   fetch_data: {pipeline.enable_fetch}")
        print(f"   features: {pipeline.enable_features}")
        print(f"   labels: {pipeline.enable_labels}")
        print(f"   sweep_lstm_pre: {pipeline.enable_sweep_lstm_pre} (mode: {pipeline.sweep_lstm_pre_mode})")
        print(f"   train_lstm: {pipeline.enable_lstm}")
        print(f"   lstm_predictions: {pipeline.enable_lstm_predictions}")
        print(f"   sweep_lstm_post: DISABLED_BY_DESIGN")
        print(f"   backtest: {pipeline.enable_backtest}")
        print(f"   auto_disable_on_completion: {pipeline.auto_disable_on_completion}\n")

    # ------------------------------------------------------------------
    # SINGLE LOGIC ENFORCEMENT (training)
    # ------------------------------------------------------------------
    # Full training and post-LSTM reruns must honor the active production engine.
    # Legacy V4 remains supported only when it is explicitly selected upstream.
    try:
        cur_eng = str(getattr(pipeline, 'unified_policy_engine', '') or '').strip().lower()
        if cur_eng:
            pipeline.unified_policy_engine = cur_eng
            pipeline._signals_engine = cur_eng
    except Exception:
        pass
    
    # Override fetch_days da CLI se specificato
    if args.fetch_days:
        pipeline.fetch_days = args.fetch_days
        pipeline.dm.fetch_days = args.fetch_days

    # Show the effective runtime config after preset + CLI overrides.
    pipeline.print_effective_runtime_summary()
    
    # Esegui pipeline
    try:
        results = pipeline.run()

        # Promote to active if requested (CLI) or configured (single-pipeline automation)
        # This makes LIVE/OOS always read from storage/runs/<active_train_id>/ after a successful train run.
        should_promote = False
        try:
            should_promote = bool(args.promote)
        except Exception:
            should_promote = False

        if not should_promote:
            try:
                pipeline_cfg = (pipeline.config.get('training', {}) or {}).get('pipeline', {}) or {}
                should_promote = bool(pipeline_cfg.get('auto_promote_to_active', False))
            except Exception:
                should_promote = False

        if results['success'] and should_promote:
            try:
                from pathlib import Path
                from algorithm.utils.active_artifacts import promote_run_to_active
                # PRODUCTION FREEZE: RF009_TG_CB_SUNDAY is frozen (2026-04-06).
                # auto_promote_to_active must be explicitly enabled in global_config.json pipeline config.
                # Do NOT promote automatically without a deliberate production review.
                print("\n" + "="*60)
                print("🚀 Promoting run to active artifacts (Single Source of Truth)...")
                print("="*60)
                
                def _resolve_policy_path() -> 'Path | None':
                    # CLI override wins
                    try:
                        if args.promote_policy:
                            return Path(args.promote_policy)
                    except Exception:
                        pass

                    # Config-driven policy
                    try:
                        pipeline_cfg = (pipeline.config.get('training', {}) or {}).get('pipeline', {}) or {}
                        cfg_val = pipeline_cfg.get('auto_promote_policy', None)
                        if isinstance(cfg_val, str) and cfg_val.strip():
                            v = cfg_val.strip()
                            # Friendly aliases
                            # CRITICAL: "sweep" or "run" means use the run's own sweep/best_config.json
                            if v.lower() in ('sweep', 'run', 'best'):
                                # Return None to let promote_run_to_active find sweep/best_config.json
                                return None
                            if v.lower() in ('dir_pred', 'dir-pred', 'oos_dir_pred', 'oos-dir-pred'):
                                return Path('config/oos_v4_pivot_event_dirpred.json')
                            if v.lower() in ('winner', 'capacity_winner', 'lstm_capacity_winner'):
                                return Path('config/lstm_capacity_winner.json')
                            if v.lower() in ('production', 'prod', 'production_unified_policy', 'prod_unified_policy'):
                                return Path('config/production_unified_policy.json')
                            return Path(v)
                    except Exception:
                        pass

                    return None

                policy_path = _resolve_policy_path()
                if policy_path is not None and not policy_path.is_absolute():
                    policy_path = (Path(__file__).parent.parent / policy_path).resolve()
                
                promote_run_to_active(
                    run_dir=pipeline.run_dir,
                    policy_config_path=policy_path,
                    project_root=Path(__file__).parent.parent,
                    force=True
                )

                # Refresh deprecated legacy pointers only AFTER promotion.
                try:
                    pipeline._update_legacy_pointers_after_promotion()
                except Exception:
                    pass
                
                print("✅ Promotion complete!")

                # Auto-publish web SSOT so dashboard always shows certified RF011 data
                try:
                    import subprocess as _sp
                    _ssot_script = Path(__file__).parent.parent / 'scripts' / 'publish_web_ssot.py'
                    if _ssot_script.exists():
                        _r = _sp.run(
                            [sys.executable, str(_ssot_script)],
                            cwd=str(Path(__file__).parent.parent),
                            check=False,
                            timeout=120,
                            capture_output=False,
                        )
                        if _r.returncode == 0:
                            print("✅ Web SSOT auto-updated (official_results_final.csv + canonical_oos_validation_trades.json)")
                        else:
                            print(f"⚠️  Web SSOT publish returned code {_r.returncode} (non-fatal)")
                    else:
                        print("⚠️  publish_web_ssot.py not found — skipping SSOT update")
                except Exception as _ssot_err:
                    print(f"⚠️  Web SSOT auto-publish failed (non-fatal): {_ssot_err}")
            except Exception as e:
                print(f"⚠️  Failed to promote artifacts: {e}")
        
        sys.exit(0 if results['success'] else 1)
    except Exception as e:
        print(f"\n💥 Errore fatale: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
