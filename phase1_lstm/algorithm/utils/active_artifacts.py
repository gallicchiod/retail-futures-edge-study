"""
Active Artifacts Manager - Single Source of Truth Pipeline
===========================================================

This module implements the "Single Source of Truth" pattern for model/policy artifacts.

**CANONICAL LOCATION**: Each train-ID run directory is self-contained:
    storage/runs/<active_train_id>/
        model/                     - LSTM model files
        policy.json                - Active policy configuration
        manifest.json              - Manifest with metadata and provenance
        config/global_config.json  - Config snapshot at promotion time
        (+ training CSVs, sweep results, etc.)

The currently active train ID is stored in:
    config/global_config.json → training.active_train_id

To switch between training runs, simply change ``training.active_train_id``
in the global config (or use ``scripts/promote_run.py``).

For LSTM inference to work, the run's ``model/`` sub-directory must contain:
- lstm_model.keras
- lstm_model_scaler.pkl
- lstm_model_metadata.pkl

**RULES**:
1. ALL live/simulation/OOS components load from storage/runs/<active_train_id>/
2. If the active run directory is incomplete, the system MUST refuse to start
3. No silent fallbacks, no auto-picking, no override configs
4. The ONLY way to change what's active is: promote_run_to_active()

**DEPRECATED** (do NOT use):
- storage/active/            → DEPRECATED (kept as mirror for backward compat)
- storage/latest             → DEPRECATED
- applied/                   → DEPRECATED
- GOLD_SWEEP_CONFIG env var  → DEPRECATED
- --sweep-config CLI arg     → DEBUG ONLY (with warning)
"""
from __future__ import annotations

import csv as _csv
import json
import os
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


_PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Per-asset run namespace (gold → "storage/runs"; non-gold → "storage/runs_<asset>").
# Single source shared with the artifact resolver; unset = gold (byte-identical).
from algorithm.storage.artifact_resolver import active_runs_root

_TRAIN_RUN_RE = re.compile(r"^train_(\d{8})_(\d{6})(?:_.*)?$")


class ActiveArtifactsError(Exception):
    """Raised when active artifacts are incomplete or invalid."""
    pass


class LegacyPathBlockedError(Exception):
    """Raised when a legacy/deprecated path is detected and blocked."""
    pass


def block_legacy_paths(*, project_root: Optional[Path] = None) -> None:
    """Check for and block legacy paths that should not be used.
    
    This enforces the Single Source of Truth principle by raising an error
    if any deprecated paths are detected being used.
    
    Raises:
        LegacyPathBlockedError: If GOLD_SWEEP_CONFIG env var is set
    """
    # Block GOLD_SWEEP_CONFIG env var
    sweep_config_env = os.environ.get('GOLD_SWEEP_CONFIG')
    if sweep_config_env:
        raise LegacyPathBlockedError(
            "❌ GOLD_SWEEP_CONFIG environment variable is BLOCKED.\n"
            "This legacy override is no longer supported.\n\n"
            "The Single Source of Truth is: config/global_config.json → training.active_train_id\n\n"
            "To change active artifacts, use:\n"
            "  python scripts/promote_run.py --winner\n"
            "  python scripts/promote_run.py <run_dir> --policy <path>\n\n"
            "Then unset the env var:\n"
            "  unset GOLD_SWEEP_CONFIG"
        )


def check_metadata_exists(model_path: Path) -> bool:
    """Check if LSTM metadata file exists for the given model.
    
    Args:
        model_path: Path to the LSTM model file (.keras)
        
    Returns:
        True if metadata file exists, False otherwise
    """
    if model_path is None:
        return False
    
    # Expected metadata path: same dir, lstm_model_metadata.pkl
    metadata_path = model_path.parent / "lstm_model_metadata.pkl"
    return metadata_path.exists()


def check_scaler_exists(model_path: Path) -> bool:
    """Check if LSTM scaler file exists for the given model."""
    if model_path is None:
        return False
    scaler_path = model_path.parent / "lstm_model_scaler.pkl"
    return scaler_path.exists()


def _active_asset_from_runs_root() -> str:
    """Derive the current asset from the active-runs-root global (set by --asset via
    set_active_runs_root). Gold = default 'storage/runs' -> 'gold'. Non-gold =
    'storage/runs_<asset>' -> '<asset>' (inverse of canonical_replay_engine._runs_root)."""
    from algorithm.storage.artifact_resolver import active_runs_root
    root = active_runs_root()
    prefix = "storage/runs_"
    if root.startswith(prefix):
        return root[len(prefix):]
    return "gold"


def _read_active_train_id_from_config(project_root: Path) -> Optional[str]:
    """Read the active train_id for the CURRENT asset (per set_active_runs_root/--asset).

    Gold (default namespace): ``training.active_train_id`` from
    ``config/global_config.json`` — identity, unchanged. Non-gold: ``active_train_id``
    from ``config/assets/<asset>.json`` instead — gold's shared config is never
    consulted when resolving a non-gold asset's active run (this was the bug: a
    non-gold simulator invoked without --train-id would silently resolve GOLD's own
    active_train_id and look for it under the non-gold run namespace).

    Returns the train ID string (e.g. ``"train_20260131_235900"``) or *None*
    if the field is missing / unreadable.
    """
    asset = _active_asset_from_runs_root()
    if asset != "gold":
        asset_cfg_path = project_root / "config" / "assets" / f"{asset}.json"
        if not asset_cfg_path.exists():
            return None
        try:
            acfg = json.loads(asset_cfg_path.read_text(encoding="utf-8"))
            tid = acfg.get("active_train_id")
            if tid and isinstance(tid, str) and tid.strip():
                return tid.strip()
        except Exception:
            pass
        return None

    config_path = project_root / "config" / "global_config.json"
    if not config_path.exists():
        return None
    try:
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
        tid = cfg.get("training", {}).get("active_train_id")
        if tid and isinstance(tid, str) and tid.strip():
            return tid.strip()
    except Exception:
        pass
    return None


def _write_active_train_id_to_config(project_root: Path, train_id: str) -> None:
    """Persist ``training.active_train_id`` in global_config.json."""
    config_path = project_root / "config" / "global_config.json"
    if not config_path.exists():
        return
    try:
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
        cfg.setdefault("training", {})["active_train_id"] = train_id
        _atomic_write_json(config_path, cfg)
    except Exception:
        pass



@dataclass(frozen=True)
class ActiveArtifacts:
    """Single Source of Truth container for active model and policy artifacts.

    Artifacts are resolved from the run directory pointed to by
    ``config/global_config.json → training.active_train_id``, i.e.
    ``storage/runs/<active_train_id>/``.

    Attributes:
        project_root: Project root directory
        model_path: Path to active LSTM model (.keras file)
        policy_path: Path to active policy config (policy.json)
        manifest_path: Path to manifest.json with metadata
        manifest: Parsed manifest dict with provenance info
    """
    project_root: Path
    model_path: Optional[Path]
    policy_path: Optional[Path]
    manifest_path: Optional[Path]
    manifest: Dict[str, Any] = field(default_factory=dict)
    
    # DEPRECATED - for backward compatibility only
    active_run_dir: Optional[Path] = None
    active_run_link: Optional[Path] = None
    latest_run_link: Optional[Path] = None
    active_policy_link: Optional[Path] = None
    active_policy_target: Optional[Path] = None

    def is_complete(self) -> bool:
        """Check if all required active artifacts exist."""
        if self.model_path is None or not self.model_path.exists():
            return False
        if self.policy_path is None or not self.policy_path.exists():
            return False
        if self.manifest_path is None or not self.manifest_path.exists():
            return False
        return True
    
    def get_missing(self) -> list[str]:
        """Return list of missing artifact descriptions."""
        missing = []
        if self.model_path is None or not self.model_path.exists():
            missing.append(f"model: {self.model_path or '<run_dir>/model/lstm_model.keras'}")
        if self.policy_path is None or not self.policy_path.exists():
            missing.append(f"policy: {self.policy_path or '<run_dir>/policy.json'}")
        if self.manifest_path is None or not self.manifest_path.exists():
            missing.append(f"manifest: {self.manifest_path or '<run_dir>/manifest.json'}")
        return missing

    def get_active_run_dir(self) -> Optional[Path]:
        """Return the resolved run directory for the active train ID.

        This returns ``storage/runs/<active_train_id>/`` if the manifest is
        available, falling back to the ``active_run_dir`` compat field.
        """
        # Prefer manifest → source_run_dir (most reliable)
        data_dir = self.get_data_dir()
        if data_dir is not None:
            return data_dir
        # Fallback to deprecated field
        if self.active_run_dir is not None and self.active_run_dir.is_dir():
            return self.active_run_dir
        return None

    def get_config_snapshot_path(self) -> Optional[Path]:
        """Return the config snapshot path inside the active run directory."""
        run_dir = self.get_active_run_dir()
        if run_dir is not None:
            candidate = run_dir / "config" / "global_config.json"
            if candidate.exists():
                return candidate
        return None

    def log_active_startup(self) -> None:
        """Log active artifacts at startup."""
        print("[ACTIVE] ============================================")
        print(f"[ACTIVE] model={self.model_path}")
        print(f"[ACTIVE] policy={self.policy_path}")
        print(f"[ACTIVE] manifest={self.manifest_path}")
        data_dir = self.get_data_dir()
        print(f"[ACTIVE] data_dir={data_dir}")
        if self.manifest:
            train_id = self.get_active_train_id()
            promoted_at = self.manifest.get("promoted_at", "unknown")
            source_run = self.manifest.get("source_run_dir", "unknown")
            first_bar = self.get_first_train_bar_ts()
            last_bar = self.get_last_train_bar_ts()
            print(f"[ACTIVE] active_train_id={train_id}")
            print(f"[ACTIVE] promoted_at={promoted_at}")
            print(f"[ACTIVE] source_run={source_run}")
            if first_bar:
                print(f"[ACTIVE] first_train_bar_ts={first_bar}")
            else:
                print("[ACTIVE] ⚠️  first_train_bar_ts MISSING — manifest was created before semantic binding.")
            if last_bar:
                print(f"[ACTIVE] last_train_bar_ts={last_bar}")
            else:
                print("[ACTIVE] ⚠️  last_train_bar_ts MISSING — manifest was created before semantic binding.")
            if not first_bar or not last_bar:
                print("[ACTIVE] ⚠️  Re-promote the training run to add data timestamps:")
                print(f"[ACTIVE]    python scripts/promote_run.py {source_run}")
            # Log key policy metrics if available
            metrics = self.manifest.get("policy_metrics", {})
            if metrics:
                pf = metrics.get("pf_oos", "?")
                wr = metrics.get("winrate", "?")
                trades = metrics.get("trades_per_day", "?")
                print(f"[ACTIVE] metrics: PF={pf}, WR={wr}, trades/day={trades}")
        print("[ACTIVE] ============================================")
    
    def get_active_train_id(self) -> Optional[str]:
        """Return the active train ID from the manifest.

        Reads the explicit ``active_train_id`` field first.  Falls back to
        extracting the directory name from ``source_run_dir`` for backward
        compatibility with manifests written before this field was introduced.
        """
        train_id = self.manifest.get("active_train_id")
        if train_id:
            return str(train_id)
        source_run = self.manifest.get("source_run_dir")
        if source_run:
            return Path(source_run).name
        return None

    def get_last_train_bar_ts(self) -> Optional[str]:
        """Return the ``last_train_bar_ts`` stored in the manifest, if any."""
        return self.manifest.get("last_train_bar_ts")

    def get_first_train_bar_ts(self) -> Optional[str]:
        """Return the ``first_train_bar_ts`` stored in the manifest, if any."""
        return self.manifest.get("first_train_bar_ts")

    def get_policy_hash(self) -> str:
        """Get a hash of the policy config for verification."""
        import hashlib
        if self.policy_path and self.policy_path.exists():
            content = self.policy_path.read_bytes()
            return hashlib.sha256(content).hexdigest()[:16]
        return "none"
    
    def get_data_dir(self) -> Optional[Path]:
        """Get the data directory from the source run.
        
        This returns the source_run_dir from the manifest, which contains
        all training artifacts (CSVs, ZIPs, etc.).
        
        Returns:
            Path to source run directory, or None if not available
        """
        source_run = self.manifest.get("source_run_dir")
        if source_run:
            # Handle both absolute and relative paths
            p = Path(source_run)
            if p.is_absolute():
                if p.exists():
                    return p
                # If absolute path doesn't exist, try to find the run by name
                # Look for storage/runs/<run_name> in project root
                run_name = p.name  # e.g., train_20251201_203800
                candidate = self.project_root / active_runs_root() / run_name
                if candidate.exists():
                    return candidate
            else:
                # Relative path - resolve from project root
                candidate = self.project_root / p
                if candidate.exists():
                    return candidate
        return None
    
    def get_data_file(self, filename: str) -> Optional[Path]:
        """Get a specific data file from the source run.
        
        Args:
            filename: Name of the file (e.g., '4_lstm_events.csv')
            
        Returns:
            Path to the file if it exists, None otherwise
        """
        data_dir = self.get_data_dir()
        if data_dir is None:
            return None
        
        file_path = data_dir / filename
        if file_path.exists():
            return file_path
        
        # Try with .zip extension if CSV not found
        if filename.endswith('.csv'):
            zip_path = data_dir / filename.replace('.csv', '.zip')
            if zip_path.exists():
                return zip_path
        
        return None
    
    def require_data_file(self, filename: str) -> Path:
        """Get a data file from the source run, or raise error if missing.
        
        Args:
            filename: Name of the file (e.g., '4_lstm_events.csv')
            
        Returns:
            Path to the file
            
        Raises:
            ActiveArtifactsError: If the file doesn't exist
        """
        file_path = self.get_data_file(filename)
        if file_path is None:
            data_dir = self.get_data_dir()
            raise ActiveArtifactsError(
                f"❌ Required data file not found: {filename}\n"
                f"Data directory: {data_dir or 'unknown'}\n"
                "\n"
                "This file is required for OOS/live operation.\n"
                "To fix, re-run training to regenerate this artifact, then promote:\n"
                "  python scripts/promote_run.py <run_dir>"
            )
        return file_path


def verify_config_alignment(*, project_root: Optional[Path] = None) -> Dict[str, Any]:
    """Verify that active artifacts and global config are aligned.
    
    Checks that:
    1. storage/active/ exists and is complete
    2. global_config.json policy.sweep_config_path (if set) matches active
    3. No conflicting legacy paths
    
    Returns:
        Dict with alignment status and any issues found
    """
    root = project_root or _PROJECT_ROOT
    issues = []
    
    # Check active artifacts
    aa = get_active_artifacts(project_root=root)
    if not aa.is_complete():
        issues.append("Active artifacts incomplete - run promote_run.py first")
    
    # Check global_config.json for conflicting sweep_config_path
    config_path = root / "config" / "global_config.json"
    if config_path.exists():
        try:
            config_data = json.loads(config_path.read_text(encoding='utf-8'))
            sweep_path = (config_data.get('policy', {}) or {}).get('sweep_config_path')
            if sweep_path:
                sweep_path = Path(sweep_path)
                if not sweep_path.is_absolute():
                    sweep_path = root / sweep_path
                if sweep_path.exists() and aa.policy_path and sweep_path.resolve() != aa.policy_path.resolve():
                    issues.append(
                        f"Config sweep_config_path ({sweep_path}) differs from active policy ({aa.policy_path})"
                    )
        except Exception as e:
            issues.append(f"Failed to parse global_config.json: {e}")
    
    # Check for legacy GOLD_SWEEP_CONFIG
    if os.environ.get('GOLD_SWEEP_CONFIG'):
        issues.append("GOLD_SWEEP_CONFIG env var is set - this is blocked")
    
    return {
        "aligned": len(issues) == 0,
        "issues": issues,
        "active_policy": str(aa.policy_path) if aa.policy_path else None,
        "active_model": str(aa.model_path) if aa.model_path else None,
        "policy_hash": aa.get_policy_hash() if aa.is_complete() else None,
    }


def _is_truthy_env(name: str) -> bool:
    try:
        return str(os.environ.get(name, "") or "").strip().lower() in {"1", "true", "yes", "y"}
    except Exception:
        return False


def _atomic_write_json(path: Path, obj: Any) -> None:
    """Atomically write JSON to a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    tmp.replace(path)


def get_active_artifacts_for_train_id(
    train_id: str,
    *,
    project_root: Optional[Path] = None,
    require_model: bool = False,
) -> ActiveArtifacts:
    """Resolve artifacts for an **explicit** train-ID (SSOT hard mode).

    Unlike :func:`get_active_artifacts`, this function does **not** read
    ``training.active_train_id`` from the global config.  It forces resolution
    from ``storage/runs/<train_id>/`` and raises if the directory is missing.

    When *require_model* is False (the default), the function returns even if
    the model binary is missing — useful for OOS / backtest modes that only
    need the data CSVs and policy config.

    Args:
        train_id: e.g. ``"train_20260131_235900"``
        project_root: Project root directory (default: auto-detect)
        require_model: If True, raise when model is absent.

    Returns:
        ActiveArtifacts with all paths resolved from the given run directory.

    Raises:
        ActiveArtifactsError: if the run directory does not exist or is
            incomplete (see *require_model*).
    """
    root = project_root or _PROJECT_ROOT
    run_dir = root / active_runs_root() / train_id
    if not run_dir.is_dir():
        raise ActiveArtifactsError(
            f"❌ Run directory does not exist: {run_dir}\n"
            f"Requested train-id: {train_id}\n"
            "Please verify the train-id or re-run the training pipeline."
        )
    # Try full resolution (model + policy required)
    result = _resolve_artifacts_from_run_dir(run_dir, root)
    if result is not None:
        return result

    # Partial resolution: build ActiveArtifacts even if model is missing
    # (needed for backtest / OOS / simulate modes that don't run inference)
    policy_path: Optional[Path] = None
    for candidate in [
        run_dir / "policy.json",
        run_dir / "sweep" / "best_config.json",
    ]:
        if candidate.exists():
            policy_path = candidate
            break

    manifest_path = run_dir / "manifest.json"
    manifest: Dict[str, Any] = {}
    # Also try zip
    if not manifest_path.exists() and (run_dir / "manifest.zip").exists():
        import zipfile
        with zipfile.ZipFile(run_dir / "manifest.zip") as zf:
            names = zf.namelist()
            if names:
                manifest = json.loads(zf.read(names[0]).decode("utf-8"))
    elif manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    else:
        manifest_path = None

    if require_model:
        raise ActiveArtifactsError(
            f"❌ Run directory incomplete (missing model or policy): {run_dir}\n"
            f"Requested train-id: {train_id}\n"
            "The run directory must contain model/ and policy.json."
        )

    return ActiveArtifacts(
        project_root=root,
        model_path=None,
        policy_path=policy_path,
        manifest_path=manifest_path if (manifest_path and manifest_path.exists()) else None,
        manifest=manifest,
        active_run_dir=run_dir,
        active_run_link=run_dir,
        latest_run_link=root / "storage" / "latest",
        active_policy_link=policy_path,
        active_policy_target=policy_path,
    )


def get_active_artifacts(*, project_root: Optional[Path] = None) -> ActiveArtifacts:
    """Get the active artifacts based on ``training.active_train_id`` in config.

    Resolution order:
    1. Read ``training.active_train_id`` from ``config/global_config.json``
    2. Resolve artifacts inside ``storage/runs/<active_train_id>/``
    3. Fallback: ``storage/active/`` (backward compatibility)

    This is the ONLY function that should be used to load model/policy in production.

    Args:
        project_root: Project root directory (default: auto-detect)

    Returns:
        ActiveArtifacts with paths to model, policy, and manifest
    """
    root = project_root or _PROJECT_ROOT

    # --- 1. Try run-centric resolution via config active_train_id ----------
    active_train_id = _read_active_train_id_from_config(root)
    if active_train_id:
        run_dir = root / active_runs_root() / active_train_id
        if run_dir.is_dir():
            result = _resolve_artifacts_from_run_dir(run_dir, root)
            if result is not None:
                return result

    # --- 2. Fallback: legacy storage/active/ directory ----------------------
    active_dir = root / "storage" / "active"

    model_dir = active_dir / "model"
    model_path = model_dir / "lstm_model.keras"
    if not model_path.exists():
        for alt in ["lstm_model", "best.keras"]:
            alt_path = model_dir / alt
            if alt_path.exists():
                model_path = alt_path
                break
        else:
            model_path = None

    policy_path = active_dir / "policy.json"
    if not policy_path.exists():
        policy_path = None

    manifest_path = active_dir / "manifest.json"
    manifest: Dict[str, Any] = {}
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        except Exception:
            pass
    else:
        manifest_path = None

    return ActiveArtifacts(
        project_root=root,
        model_path=model_path,
        policy_path=policy_path,
        manifest_path=manifest_path,
        manifest=manifest,
        # DEPRECATED backward compat fields
        active_run_dir=active_dir,
        active_run_link=active_dir,
        latest_run_link=root / "storage" / "latest",
        active_policy_link=policy_path,
        active_policy_target=policy_path,
    )


def _resolve_artifacts_from_run_dir(
    run_dir: Path, root: Path,
) -> Optional[ActiveArtifacts]:
    """Try to build an ``ActiveArtifacts`` from a self-contained run directory.

    Returns ``None`` if the directory does not contain the minimum required
    artifacts (model + policy + manifest) so the caller can fall through to the
    legacy ``storage/active/`` path.
    """
    # Model: run_dir/model/lstm_model.keras (promoted layout)
    model_path: Optional[Path] = None
    for candidate in [
        run_dir / "model" / "lstm_model.keras",
        run_dir / "models" / "lstm" / "lstm_model.keras",
    ]:
        if candidate.exists():
            model_path = candidate
            break

    # Policy: run_dir/policy.json (promoted) or run_dir/sweep/best_config.json
    policy_path: Optional[Path] = None
    for candidate in [
        run_dir / "policy.json",
        run_dir / "sweep" / "best_config.json",
    ]:
        if candidate.exists():
            policy_path = candidate
            break

    # Manifest
    manifest_path = run_dir / "manifest.json"
    manifest: Dict[str, Any] = {}
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    else:
        manifest_path = None

    # Require at least model + policy to consider this run dir valid
    if model_path is None or policy_path is None:
        return None

    return ActiveArtifacts(
        project_root=root,
        model_path=model_path,
        policy_path=policy_path,
        manifest_path=manifest_path,
        manifest=manifest,
        # DEPRECATED backward compat fields
        active_run_dir=run_dir,
        active_run_link=run_dir,
        latest_run_link=root / "storage" / "latest",
        active_policy_link=policy_path,
        active_policy_target=policy_path,
    )


def resolve_oos_dataset(
    train_id: str,
    year: int,
    month: int,
    *,
    project_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Load bars + events OOS data for a given train-ID and calendar month.

    This is the **Single Source of Truth** resolver for OOS evaluation.
    All data is read from ``storage/runs/<train_id>/`` — no split-by-date,
    no legacy fallbacks.

    **Priority**: If an official ``oos.zip`` artifact exists inside the run
    directory it is used (contains pre-filtered OOS events).  Otherwise the
    full training CSVs are returned and the caller must filter by date.

    Args:
        train_id: e.g. ``"train_20260131_235900"``
        year: Calendar year for the OOS window (e.g. 2026)
        month: Calendar month for the OOS window (e.g. 2)
        project_root: Project root (auto-detected if omitted)

    Returns:
        dict with keys:
            ``bars_csv``    – Path (or zip path) to bars / predictions data
            ``events_csv``  – Path (or zip path) to events data
            ``oos_events_csv`` – Path inside oos.zip to official OOS events (or None)
            ``oos_bars_csv``   – Path inside oos.zip to official OOS bars (or None)
            ``has_official_oos`` – bool, True if oos.zip was found
            ``start_utc``   – datetime (UTC, inclusive)
            ``end_utc``     – datetime (UTC, exclusive)
            ``row_count``   – int, number of rows in the events file
            ``artifacts``   – ActiveArtifacts object

    Raises:
        ActiveArtifactsError: if required CSVs are missing.
    """
    from utils.timeutils import month_range_ch  # local import to avoid circular deps
    import zipfile as _zipfile

    aa = get_active_artifacts_for_train_id(train_id, project_root=project_root)
    root = aa.project_root

    run_dir = root / active_runs_root() / train_id
    start_utc, end_utc = month_range_ch(year, month)

    # ------------------------------------------------------------------
    # 1) Check for official oos.zip artifact (preferred source)
    # ------------------------------------------------------------------
    oos_zip_path = run_dir / "oos.zip"
    has_official_oos = oos_zip_path.exists()
    # These point to the containing ZIP file (not the CSV directly).
    # Callers should use zipfile to extract the inner CSV entries.
    oos_events_csv: Optional[Path] = None
    oos_bars_csv: Optional[Path] = None

    if has_official_oos:
        try:
            with _zipfile.ZipFile(oos_zip_path) as zf:
                names = zf.namelist()
                # Look for official OOS events file
                for candidate in [
                    "oos/4_lstm_events_oos.csv",
                    "oos/4_lstm_events_oos_candidates.csv",
                ]:
                    if candidate in names:
                        oos_events_csv = oos_zip_path  # caller reads from zip
                        break
                # Look for official OOS bars file
                for candidate in [
                    "oos/gold_data_oos_upto_now.csv",
                ]:
                    if candidate in names:
                        oos_bars_csv = oos_zip_path
                        break
        except Exception:
            has_official_oos = False

    # ------------------------------------------------------------------
    # 2) Fallback: resolve from full training CSVs
    # ------------------------------------------------------------------
    bars_csv = run_dir / "4_lstm_predictions.csv"
    if not bars_csv.exists():
        bars_zip = run_dir / "4_lstm_predictions.zip"
        if bars_zip.exists():
            bars_csv = bars_zip  # caller can unzip if needed
        else:
            raise ActiveArtifactsError(
                f"❌ Bars CSV not found: {bars_csv} (also checked .zip)\n"
                f"Train-id: {train_id}"
            )

    events_csv = run_dir / "4_lstm_events_thresholded.csv"
    if not events_csv.exists():
        events_zip = run_dir / "4_lstm_events_thresholded.zip"
        if events_zip.exists():
            events_csv = events_zip
        else:
            events_csv = run_dir / "4_lstm_events.csv"
            if not events_csv.exists():
                events_zip = run_dir / "4_lstm_events.zip"
                if events_zip.exists():
                    events_csv = events_zip
                else:
                    raise ActiveArtifactsError(
                        f"❌ Events CSV not found in: {run_dir}\n"
                        f"Train-id: {train_id}"
                    )

    # Count rows for logging (streaming for large files)
    row_count = 0
    try:
        if has_official_oos and oos_events_csv:
            with _zipfile.ZipFile(oos_events_csv) as zf:
                for candidate in ["oos/4_lstm_events_oos.csv", "oos/4_lstm_events_oos_candidates.csv"]:
                    if candidate in zf.namelist():
                        with zf.open(candidate) as f:
                            row_count = sum(1 for _ in f) - 1
                        break
        elif str(events_csv).endswith('.zip'):
            with _zipfile.ZipFile(events_csv) as zf:
                names = zf.namelist()
                if names:
                    with zf.open(names[0]) as f:
                        row_count = sum(1 for _ in f) - 1
        else:
            with open(events_csv, "r") as f:
                row_count = sum(1 for _ in f) - 1  # subtract header
    except Exception:
        pass

    source = "oos.zip (official)" if has_official_oos else "training CSVs"
    print(f"[OOS_RESOLVE] train_id={train_id} month={year}-{month:02d}")
    print(f"[OOS_RESOLVE]   source:     {source}")
    print(f"[OOS_RESOLVE]   bars_csv:   {bars_csv}")
    print(f"[OOS_RESOLVE]   events_csv: {events_csv}")
    if has_official_oos:
        print(f"[OOS_RESOLVE]   oos_events: {oos_events_csv}")
        print(f"[OOS_RESOLVE]   oos_bars:   {oos_bars_csv}")
    print(f"[OOS_RESOLVE]   date range: {start_utc.isoformat()} → {end_utc.isoformat()}")
    print(f"[OOS_RESOLVE]   event rows: {row_count}")

    return {
        "bars_csv": bars_csv,
        "events_csv": events_csv,
        "oos_events_csv": oos_events_csv,
        "oos_bars_csv": oos_bars_csv,
        "has_official_oos": has_official_oos,
        "start_utc": start_utc,
        "end_utc": end_utc,
        "row_count": row_count,
        "artifacts": aa,
    }


def assert_active_complete(
    *,
    project_root: Optional[Path] = None,
    check_metadata: bool = False,
    check_scaler: bool = False,
) -> ActiveArtifacts:
    """Assert that all active artifacts are present and complete.
    
    This MUST be called at startup of gold_live.py, gold_live_run.py, and any
    OOS simulator. If artifacts are incomplete, raises ActiveArtifactsError.
    
    Also blocks legacy paths (GOLD_SWEEP_CONFIG, etc.) to enforce Single Source of Truth.
    
    Args:
        project_root: Project root directory (default: auto-detect)
        check_metadata: If True, also verify LSTM metadata file exists (default: False)
        check_scaler: If True, also verify LSTM scaler file exists (default: False)
        
    Returns:
        ActiveArtifacts if complete
        
    Raises:
        ActiveArtifactsError: If any required artifacts are missing or
            ``training.active_train_id`` is not configured
        LegacyPathBlockedError: If legacy override paths are detected
    """
    root = project_root or _PROJECT_ROOT

    # First, block any legacy paths
    block_legacy_paths(project_root=root)

    # Enforce that an active_train_id is set for the current asset (gold:
    # config/global_config.json; non-gold: config/assets/<asset>.json — see
    # _read_active_train_id_from_config).
    active_train_id = _read_active_train_id_from_config(root)
    if not active_train_id:
        asset = _active_asset_from_runs_root()
        cfg_hint = "config/global_config.json" if asset == "gold" else f"config/assets/{asset}.json"
        raise ActiveArtifactsError(
            f"❌ active_train_id is not set in {cfg_hint}.\n"
            "\n"
            "Every live/OOS session MUST have an explicit active train ID "
            "(or pass --train-id explicitly).\n"
            "\n"
            "To fix, either:\n"
            "  python scripts/promote_run.py <run_dir>          # promotes + sets ID (gold)\n"
            "  python scripts/set_active_run.py <train_id>      # sets ID only (gold)\n"
        )

    # Verify the run directory exists
    run_dir = root / active_runs_root() / active_train_id
    if not run_dir.is_dir():
        raise ActiveArtifactsError(
            f"❌ Run directory not found: {run_dir}\n"
            f"training.active_train_id = {active_train_id!r}\n"
            "\n"
            "The run directory must exist and be a promoted (self-contained) run.\n"
            "To fix:\n"
            "  python scripts/promote_run.py <existing_run_dir>\n"
            "  python scripts/list_runs.py                       # see available runs\n"
        )

    aa = get_active_artifacts(project_root=root)
    
    if not aa.is_complete():
        missing = aa.get_missing()
        msg = (
            "❌ Active artifacts incomplete. Cannot start live/simulator.\n"
            f"active_train_id: {active_train_id}\n"
            f"Missing: {', '.join(missing)}\n"
            "\n"
            "To fix, run:\n"
            f"  python scripts/promote_run.py {active_train_id}\n"
        )
        raise ActiveArtifactsError(msg)
    
    # Optionally check for metadata
    if check_metadata and aa.model_path is not None:
        if not check_metadata_exists(aa.model_path):
            metadata_expected = aa.model_path.parent / "lstm_model_metadata.pkl"
            msg = (
                "❌ LSTM metadata file missing. Cannot start live/simulator.\n"
                f"Expected: {metadata_expected}\n"
                "\n"
                "The metadata file contains scaler and feature_columns required for LSTM inference.\n"
                "\n"
                "To fix:\n"
                "1. Re-train LSTM to regenerate metadata, or\n"
                "2. Promote a run that includes metadata:\n"
                "   python scripts/promote_run.py <run_dir_with_metadata>"
            )
            raise ActiveArtifactsError(msg)

    # Optionally check for scaler
    if check_scaler and aa.model_path is not None:
        if not check_scaler_exists(aa.model_path):
            scaler_expected = aa.model_path.parent / "lstm_model_scaler.pkl"
            msg = (
                "❌ LSTM scaler file missing. Cannot start live/simulator.\n"
                f"Expected: {scaler_expected}\n"
                "\n"
                "To fix:\n"
                "1. Re-train LSTM to regenerate scaler, or\n"
                "2. Promote a run that includes scaler:\n"
                "   python scripts/promote_run.py <run_dir_with_scaler>"
            )
            raise ActiveArtifactsError(msg)
    
    return aa


def get_active_data_dir(*, project_root: Optional[Path] = None) -> Path:
    """Get the data directory from active artifacts.
    
    This is a convenience function that returns the source run directory
    containing all training data artifacts.
    
    Args:
        project_root: Project root directory (default: auto-detect)
        
    Returns:
        Path to the source run directory
        
    Raises:
        ActiveArtifactsError: If active artifacts are incomplete or data dir missing
    """
    aa = get_active_artifacts(project_root=project_root)
    if not aa.is_complete():
        raise ActiveArtifactsError(
            "❌ Cannot get data directory: active artifacts incomplete.\n"
            "Run: python scripts/promote_run.py <run_dir>"
        )
    
    data_dir = aa.get_data_dir()
    if data_dir is None or not data_dir.exists():
        raise ActiveArtifactsError(
            f"❌ Data directory not found.\n"
            f"Manifest source_run_dir: {aa.manifest.get('source_run_dir', 'unknown')}\n"
            "\n"
            "The source run directory must exist for OOS/live operation.\n"
            "Re-run training and promote, or manually fix the manifest."
        )
    
    return data_dir


def get_active_data_file(filename: str, *, project_root: Optional[Path] = None) -> Path:
    """Get a specific data file from active artifacts' source run.
    
    This is a convenience function for accessing training artifacts.
    
    Args:
        filename: Name of the file (e.g., '4_lstm_events.csv')
        project_root: Project root directory (default: auto-detect)
        
    Returns:
        Path to the file
        
    Raises:
        ActiveArtifactsError: If file not found or active artifacts incomplete
    """
    aa = get_active_artifacts(project_root=project_root)
    if not aa.is_complete():
        raise ActiveArtifactsError(
            "❌ Cannot get data file: active artifacts incomplete.\n"
            "Run: python scripts/promote_run.py <run_dir>"
        )
    
    return aa.require_data_file(filename)


# Required data artifacts for a complete training run (base names without extension)
# Either .csv or .zip format is acceptable for each
REQUIRED_DATA_ARTIFACTS = [
    "4_lstm_events",  # Either 4_lstm_events.csv or 4_lstm_events.zip required
]

# Optional data artifacts (base names without extension)
OPTIONAL_DATA_ARTIFACTS = [
    "1_raw",
    "2_features",
    "3_labels",
    "4_lstm_predictions",
    "4_lstm_events_thresholded",
    "5_signals",
    "5_signals_full",
    "6_backtest_results.json",  # JSON files kept with extension
    "6_backtest_trades.json",
]


def validate_run_completeness(run_dir: Path, *, strict: bool = False) -> Dict[str, Any]:
    """Validate that a training run directory has all required artifacts.
    
    Args:
        run_dir: Path to the training run directory
        strict: If True, also check for optional artifacts
        
    Returns:
        Dict with validation results:
            - valid: bool - True if all required artifacts present
            - missing_required: List of missing required artifacts (base names)
            - missing_optional: List of missing optional artifacts
            - found: List of found artifacts
    """
    if not run_dir.exists():
        return {
            "valid": False,
            "missing_required": ["run_dir does not exist"],
            "missing_optional": [],
            "found": [],
        }
    
    found = []
    missing_required = []
    missing_optional = []
    
    # Check required artifacts (at least one of csv/zip for each base name)
    for base in REQUIRED_DATA_ARTIFACTS:
        csv_path = run_dir / f"{base}.csv"
        zip_path = run_dir / f"{base}.zip"
        
        if csv_path.exists():
            found.append(str(csv_path.name))
        elif zip_path.exists():
            found.append(str(zip_path.name))
        else:
            missing_required.append(base)
    
    # Check optional artifacts
    for artifact in OPTIONAL_DATA_ARTIFACTS:
        if artifact.endswith('.json'):
            # JSON files - check exact name
            path = run_dir / artifact
            if path.exists():
                found.append(artifact)
            else:
                missing_optional.append(artifact)
        else:
            # For other files, check csv or zip
            csv_path = run_dir / f"{artifact}.csv"
            zip_path = run_dir / f"{artifact}.zip"
            if csv_path.exists():
                found.append(str(csv_path.name))
            elif zip_path.exists():
                found.append(str(zip_path.name))
            else:
                missing_optional.append(artifact)
    
    valid = len(missing_required) == 0
    if strict:
        valid = valid and len(missing_optional) == 0
    
    return {
        "valid": valid,
        "missing_required": missing_required,
        "missing_optional": missing_optional,
        "found": found,
    }


def promote_run_to_active(
    run_dir: Path,
    *,
    model_path: Optional[Path] = None,
    policy_config_path: Optional[Path] = None,
    project_root: Optional[Path] = None,
    force: bool = False,
    require_inference_bundle: bool = True,
    validate_data: bool = True,
) -> None:
    """Promote a training run to be the active artifacts.

    This makes the run directory **self-contained** by copying the model,
    policy, config snapshot, and manifest INTO ``storage/runs/<train_id>/``,
    then sets ``training.active_train_id`` in the global config so every
    downstream component knows which run to use.

    A mirror copy is also written to ``storage/active/`` for backward
    compatibility with any code that still reads from there.

    Args:
        run_dir: Path to the training run directory (e.g., storage/runs/train_XXXX)
        model_path: Optional explicit LSTM model path to promote
        policy_config_path: Optional explicit policy config to use instead of run's policy
        project_root: Project root directory (default: auto-detect)
        force: If True, overwrite existing active artifacts without confirmation
        require_inference_bundle: If True, require metadata + scaler
        validate_data: If True, validate that run_dir has required data artifacts

    Raises:
        ValueError: If run_dir is invalid or missing required files
    """
    root = project_root or _PROJECT_ROOT
    active_dir = root / "storage" / "active"
    
    # Validate run_dir
    if not run_dir.exists():
        raise ValueError(f"Run directory does not exist: {run_dir}")
    
    # Validate data artifacts if requested
    if validate_data:
        validation = validate_run_completeness(run_dir)
        if not validation["valid"]:
            missing = ", ".join(validation["missing_required"])
            raise ValueError(
                f"❌ Run directory is missing required data artifacts: {missing}\n"
                f"Run directory: {run_dir}\n"
                "\n"
                "Cannot promote incomplete run. Re-run training to generate these artifacts."
            )
    
    # Find model in run directory or frozen models (or use explicit model_path)
    model_source: Optional[Path] = None
    if model_path is not None:
        model_source = Path(model_path)
        if not model_source.is_absolute():
            model_source = root / model_source
        if not model_source.exists():
            raise ValueError(f"Specified model_path does not exist: {model_source}")
    else:
        model_search_paths = [
            run_dir / "model" / "lstm_model.keras",
            run_dir / "models" / "lstm" / "lstm_model.keras",
            run_dir / "lstm_model.keras",
            root / "models" / "lstm" / "lstm_model.keras",
            root / "storage" / "frozen_models" / "lstm" / "lstm_model.keras",
        ]
        for mp in model_search_paths:
            if mp.exists():
                model_source = mp
                break
    
    if model_source is None:
        raise ValueError(
            f"No LSTM model found in run directory or frozen models.\n"
            f"Searched: {[str(p) for p in model_search_paths]}"
        )
    
    # Find policy config
    policy_source: Optional[Path] = None
    if policy_config_path is not None:
        pp = Path(policy_config_path)
        if not pp.is_absolute():
            pp = root / pp
        if not pp.exists():
            raise ValueError(f"Specified policy config does not exist: {pp}")
        policy_source = pp
    else:
        # Search for policy in order of preference.
        # IMPORTANT: for parity between training backtest and OOS/live, when promoting
        # a specific run we must prefer the run-local policy used to generate 5_signals
        # and 6_backtest_results.
        policy_search_paths = [
            run_dir / "sweep" / "best_config.json",  # Best config from THIS run's sweep (MUST BE FIRST)
            run_dir / "policy.json",
            root / "config" / "production_unified_policy.json",
            # Fallbacks (not run-specific): only use if no run policy exists.
            root / "config" / "lstm_capacity_winner.json",
            root / "config" / "oos_v4_pivot_event_dirpred.json",
            root / "config" / "oos_lstm_only_winner.json",
        ]
        for pp in policy_search_paths:
            if pp.exists():
                policy_source = pp
                break
    
    if policy_source is None:
        raise ValueError(
            f"No policy config found.\n"
            "Searched (in order): run sweep/best_config.json, run policy.json, config/production_unified_policy.json, "
            "then fallback templates in config/*.json"
        )

    # ------------------------------------------------------------------
    # Resolve inference bundle (metadata + scaler)
    # ------------------------------------------------------------------
    bundle_dirs = [
        model_source.parent,
        run_dir / "models" / "lstm",
        root / "models" / "lstm",
        root / "storage" / "frozen_models" / "lstm",
    ]

    metadata_source: Optional[Path] = None
    scaler_source: Optional[Path] = None
    for bundle_dir in bundle_dirs:
        if not bundle_dir.exists():
            continue

        metadata_candidates = [
            bundle_dir / (model_source.stem + "_metadata.pkl"),
            bundle_dir / "lstm_model_metadata.pkl",
            bundle_dir / "lstm_metadata.pkl",
        ]
        scaler_candidates = [
            bundle_dir / "lstm_model_scaler.pkl",
            bundle_dir / "lstm_scaler.pkl",
        ]

        if metadata_source is None:
            for cand in metadata_candidates:
                if cand.exists():
                    metadata_source = cand
                    break

        if scaler_source is None:
            for cand in scaler_candidates:
                if cand.exists():
                    scaler_source = cand
                    break

        if metadata_source is not None and scaler_source is not None:
            break

    if require_inference_bundle and (metadata_source is None or scaler_source is None):
        missing_files = []
        if metadata_source is None:
            missing_files.append("lstm_model_metadata.pkl")
        if scaler_source is None:
            missing_files.append("lstm_model_scaler.pkl")
        raise ValueError(
            "❌ Cannot promote incomplete LSTM inference bundle.\n"
            f"Missing: {', '.join(missing_files)}\n"
            "\n"
            "This bundle is required for OOS/live inference when LSTM columns are not precomputed.\n"
            "Fix by re-training LSTM (to regenerate scaler+metadata), then re-run promotion."
        )

    # ------------------------------------------------------------------
    # Helper: SHA-256 first-16 hex chars
    # ------------------------------------------------------------------
    def _sha16(p: Path) -> str:
        import hashlib
        try:
            return hashlib.sha256(p.read_bytes()).hexdigest()[:16]
        except Exception:
            return "unknown"

    # ==================================================================
    # STEP 1 — Write artifacts INTO the run directory (self-contained)
    # ==================================================================
    run_model_dir = run_dir / "model"
    run_model_dir.mkdir(parents=True, exist_ok=True)

    run_model_dest = run_model_dir / "lstm_model.keras"
    if model_source.resolve() != run_model_dest.resolve():
        print(f"📦 Copying model → {run_model_dest}")
        shutil.copy2(model_source, run_model_dest)

    if metadata_source is not None:
        run_meta_dest = run_model_dir / "lstm_model_metadata.pkl"
        if metadata_source.resolve() != run_meta_dest.resolve():
            print(f"📦 Copying metadata → {run_meta_dest}")
            shutil.copy2(metadata_source, run_meta_dest)

    if scaler_source is not None:
        run_scaler_dest = run_model_dir / "lstm_model_scaler.pkl"
        if scaler_source.resolve() != run_scaler_dest.resolve():
            print(f"📦 Copying scaler → {run_scaler_dest}")
            shutil.copy2(scaler_source, run_scaler_dest)

    # Policy → run_dir/policy.json
    run_policy_dest = run_dir / "policy.json"
    if policy_source.resolve() != run_policy_dest.resolve():
        print(f"📋 Copying policy → {run_policy_dest}")
        shutil.copy2(policy_source, run_policy_dest)

    # Config snapshot → run_dir/config/global_config.json
    config_source = root / "config" / "global_config.json"
    run_config_dest: Optional[Path] = None
    if config_source.exists():
        run_config_dir = run_dir / "config"
        run_config_dir.mkdir(parents=True, exist_ok=True)
        run_config_dest = run_config_dir / "global_config.json"
        print(f"🧾 Writing config snapshot → {run_config_dest}")
        try:
            cfg = json.loads(config_source.read_text(encoding='utf-8') or '{}')
        except Exception:
            cfg = {}
        try:
            live_cfg = cfg.get('live', {}) if isinstance(cfg, dict) else {}
            sim_cfg = live_cfg.get('simulator', {}) if isinstance(live_cfg, dict) else {}
            oos_cfg = sim_cfg.get('oos', {}) if isinstance(sim_cfg, dict) else {}
            if isinstance(oos_cfg, dict):
                oos_out_dir = Path(run_dir) / 'oos'
                oos_cfg['start_date_token'] = 'AUTO_LAST_TRAIN_PLUS_1MIN'
                oos_cfg.setdefault('end_date_token', 'NOW')
                oos_cfg['stats_file'] = str((oos_out_dir / 'gold_stats.json').as_posix())
                oos_cfg['extend_market_csv_path'] = str((oos_out_dir / 'gold_data_oos_upto_now.csv').as_posix())
                oos_cfg['extend_events_csv_path'] = str((oos_out_dir / '4_lstm_events_oos.csv').as_posix())
                sim_cfg['oos'] = oos_cfg
                live_cfg['simulator'] = sim_cfg
                cfg['live'] = live_cfg
        except Exception:
            pass
        _atomic_write_json(run_config_dest, cfg)

    # ------------------------------------------------------------------
    # Build manifest
    # ------------------------------------------------------------------
    manifest = {
        "promoted_at": datetime.now(timezone.utc).isoformat(),
        "active_train_id": Path(run_dir).name,
        "source_run_dir": str(run_dir),
        "model_source": str(model_source),
        "policy_source": str(policy_source),
        "policy_sha256_16": _sha16(policy_source),
        "global_config_source": str(config_source) if config_source.exists() else None,
        "global_config_dest": str(run_config_dest) if run_config_dest is not None else None,
        "global_config_sha256_16": _sha16(run_config_dest) if run_config_dest is not None else None,
        "model_dest": str(run_model_dest),
        "policy_dest": str(run_policy_dest),
        "version": "2.0.0",
        "schema": "active_artifacts_v2",
    }

    # Persist first/last_train_bar_ts from the actual training data CSVs so the
    # manifest is semantically tied to the data, not to clock time.
    first_train_bar_ts: Optional[str] = None
    last_train_bar_ts: Optional[str] = None
    data_csv_sha256_16: Optional[str] = None
    data_csv_name: Optional[str] = None
    for csv_name in ("3_labels.csv", "1_raw.csv"):
        csv_path = Path(run_dir) / csv_name
        if csv_path.exists():
            try:
                with open(csv_path, "r", newline="") as fh:
                    reader = _csv.reader(fh)
                    header = next(reader, None)
                    if header:
                        ts_idx = None
                        for i, col in enumerate(header):
                            if col.strip().lower() == "timestamp":
                                ts_idx = i
                                break
                        if ts_idx is not None:
                            first_line: Optional[list] = None
                            last_line: Optional[list] = None
                            for row in reader:
                                if first_line is None:
                                    first_line = row
                                last_line = row
                            if first_line and ts_idx < len(first_line):
                                first_train_bar_ts = first_line[ts_idx].strip()
                            if last_line and ts_idx < len(last_line):
                                last_train_bar_ts = last_line[ts_idx].strip()
                # Hash the data CSV so the manifest captures a fingerprint of the
                # actual training dataset (useful for future reproducibility checks).
                data_csv_sha256_16 = _sha16(csv_path)
                data_csv_name = csv_name
            except Exception:
                pass
        if last_train_bar_ts:
            break
    if first_train_bar_ts:
        manifest["first_train_bar_ts"] = first_train_bar_ts
    if last_train_bar_ts:
        manifest["last_train_bar_ts"] = last_train_bar_ts
    if data_csv_sha256_16:
        manifest["data_csv_sha256_16"] = data_csv_sha256_16
        manifest["data_csv_name"] = data_csv_name

    # Semantic validation: refuse to promote if no data timestamps were found.
    # The active manifest MUST be tied to real training data, not just a directory name.
    if not last_train_bar_ts:
        raise ValueError(
            f"❌ Cannot promote run: no last_train_bar_ts could be resolved from "
            f"training data CSVs (3_labels.csv, 1_raw.csv) in {run_dir}.\n"
            "The active manifest must be semantically tied to real training data.\n"
            "Ensure the run directory contains a CSV with a 'timestamp' column."
        )
    
    # Try to read policy config and extract key parameters
    try:
        policy_data = json.loads(policy_source.read_text(encoding='utf-8'))
        manifest["policy_config"] = policy_data.get("config", policy_data)
        manifest["policy_metrics"] = policy_data.get("metrics", {})
    except Exception:
        pass
    
    # Write manifest into run directory
    run_manifest_dest = run_dir / "manifest.json"
    _atomic_write_json(run_manifest_dest, manifest)
    print(f"📝 Created manifest: {run_manifest_dest}")

    # ==================================================================
    # STEP 2 — Update training.active_train_id in global config
    # ==================================================================
    train_id = Path(run_dir).name
    _write_active_train_id_to_config(root, train_id)
    print(f"🔧 Set training.active_train_id = {train_id}")

    # ==================================================================
    # STEP 3 — Mirror to storage/active/ (backward compatibility)
    # ==================================================================
    if active_dir.is_symlink():
        print(f"🔗 Removing legacy symlink: {active_dir}")
        active_dir.unlink()

    mirror_model_dir = active_dir / "model"
    mirror_model_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(run_model_dest, mirror_model_dir / "lstm_model.keras")
    if (run_model_dir / "lstm_model_metadata.pkl").exists():
        shutil.copy2(run_model_dir / "lstm_model_metadata.pkl", mirror_model_dir / "lstm_model_metadata.pkl")
    if (run_model_dir / "lstm_model_scaler.pkl").exists():
        shutil.copy2(run_model_dir / "lstm_model_scaler.pkl", mirror_model_dir / "lstm_model_scaler.pkl")
    shutil.copy2(run_policy_dest, active_dir / "policy.json")
    _atomic_write_json(active_dir / "manifest.json", manifest)
    if run_config_dest is not None:
        mirror_config_dir = active_dir / "config"
        mirror_config_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(run_config_dest, mirror_config_dir / "global_config.json")

    print(f"\n✅ Active artifacts promoted successfully!")
    print(f"   train_id: {train_id}")
    print(f"   run_dir:  {run_dir}")
    print(f"   model:    {run_model_dest}")
    print(f"   policy:   {run_policy_dest}")
    print(f"   manifest: {run_manifest_dest}")


# ============================================================================
# DEPRECATED FUNCTIONS - For backward compatibility only
# ============================================================================

def _pick_latest_train_run_dir(runs_dir: Path) -> Optional[Path]:
    """DEPRECATED: Use get_active_artifacts() instead."""
    if not runs_dir.exists() or not runs_dir.is_dir():
        return None

    candidates: list[Path] = []
    for child in runs_dir.iterdir():
        if not child.is_dir():
            continue
        if _TRAIN_RUN_RE.match(child.name):
            candidates.append(child)

    if not candidates:
        return None

    return sorted(candidates, key=lambda p: p.name)[-1]


def _safe_symlink(link_path: Path, target: Path) -> None:
    """DEPRECATED: Symlinks are no longer used for active artifacts."""
    link_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        if link_path.is_symlink() or link_path.exists():
            try:
                current = link_path.resolve()
                if current == target.resolve():
                    return
            except Exception:
                pass
            try:
                link_path.unlink()
            except Exception:
                return

        os.symlink(str(target), str(link_path))
    except Exception:
        return


def _pick_latest_applied_policy(applied_dir: Path) -> Optional[Path]:
    """DEPRECATED: Use get_active_artifacts() instead."""
    if not applied_dir.exists() or not applied_dir.is_dir():
        return None

    patterns = [
        "frozen_v4_pivot_event_best_train_*.json",
        "frozen_v4_pivot_event_backtest_train_*.json",
    ]

    matches: list[Path] = []
    for pat in patterns:
        matches.extend(sorted(applied_dir.glob(pat)))

    if not matches:
        return None

    return sorted(matches, key=lambda p: p.name)[-1]


def _pick_single_production_policy(root: Path) -> Optional[Path]:
    """DEPRECATED: Use get_active_artifacts() instead."""
    preferred = root / 'config' / 'oos_v4_pivot_event_dirpred.json'
    if preferred.exists():
        return preferred
    return None


def ensure_active_artifacts(*, project_root: Optional[Path] = None, update_latest_symlink: bool = True) -> ActiveArtifacts:
    """DEPRECATED: Use get_active_artifacts() and assert_active_complete() instead.
    
    This function is kept for backward compatibility but should not be used in new code.
    It will print a deprecation warning.
    """
    import warnings
    warnings.warn(
        "ensure_active_artifacts() is DEPRECATED. Use get_active_artifacts() instead.",
        DeprecationWarning,
        stacklevel=2
    )
    
    # For backward compat, try to return something sensible
    root = project_root or _PROJECT_ROOT
    
    # First try the new active artifacts
    aa = get_active_artifacts(project_root=root)
    if aa.is_complete():
        return aa
    
    # Fall back to legacy behavior for backward compatibility
    runs_dir = root / active_runs_root()
    applied_dir = root / "applied"
    active_link = root / "storage" / "active"
    latest_link = root / "storage" / "latest"
    active_policy_link = applied_dir / "active_unified_policy.json"

    active_run = _pick_latest_train_run_dir(runs_dir)

    if active_run is not None and not _is_truthy_env("GOLD_NO_AUTOLINK"):
        _safe_symlink(active_link, active_run)
        if update_latest_symlink:
            _safe_symlink(latest_link, active_run)

    policy_target = _pick_single_production_policy(root)
    if policy_target is None:
        policy_target = _pick_latest_applied_policy(applied_dir)

    if policy_target is None and active_run is not None:
        fallback = (active_link / '6_backtest_results.json')
        if fallback.exists():
            policy_target = fallback

    if policy_target is not None and not _is_truthy_env("GOLD_NO_AUTOLINK"):
        _safe_symlink(active_policy_link, policy_target)

    return ActiveArtifacts(
        project_root=root,
        model_path=aa.model_path,
        policy_path=aa.policy_path,
        manifest_path=aa.manifest_path,
        manifest=aa.manifest,
        active_run_dir=active_run,
        active_run_link=active_link,
        latest_run_link=latest_link,
        active_policy_link=active_policy_link,
        active_policy_target=policy_target,
    )
