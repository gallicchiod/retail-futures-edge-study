"""
Artifact Resolver — Single Source of Truth (SSOT) for train-ID artifact resolution.

Given a train_id, resolves **all** artifact paths exclusively from
``storage/runs/<train_id>/`` with zero fallbacks.  Every path is validated
and content hashes are computed so that gold_train, gold_live --simulate,
and gold_live --backtest can be compared deterministically.

Usage::

    from algorithm.storage.artifact_resolver import resolve_from_train_id

    arts = resolve_from_train_id("train_20260131_235900")
    arts.print_summary()          # structured log
    assert arts.dataset_hash      # sha-256 of 4_lstm_predictions.zip
"""
from __future__ import annotations

import hashlib
import logging
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Multi-asset run namespace. GOLD leaves this None → runs resolve under "storage/runs"
# byte-identically (the gold path never sets it). A non-gold asset pipeline calls
# set_active_runs_root("storage/runs_<asset>") at startup so resolve_from_train_id()
# lands in the asset's isolated namespace — outside the backend train_* glob, so a
# non-gold run can never collide with / clobber a gold run of the same train_id.
_ACTIVE_RUNS_ROOT: Optional[str] = None


def set_active_runs_root(runs_root: Optional[str]) -> None:
    """Install the run namespace for resolve_from_train_id() (non-gold assets).

    ``None`` or "storage/runs" restores the gold default. The value is relative to
    the project root (e.g. "storage/runs_sp500").
    """
    global _ACTIVE_RUNS_ROOT
    _ACTIVE_RUNS_ROOT = str(runs_root).strip("/") if runs_root else None


def clear_active_runs_root() -> None:
    """Restore the gold default run namespace ("storage/runs")."""
    global _ACTIVE_RUNS_ROOT
    _ACTIVE_RUNS_ROOT = None


def active_runs_root() -> str:
    """The active run namespace as a path string. Gold (unset) → "storage/runs".

    Single source of truth for every ``storage/runs`` construction across the
    pipeline, so a non-gold run's direct path builds honour the asset namespace too.
    """
    return _ACTIVE_RUNS_ROOT or "storage/runs"


# ---------------------------------------------------------------------------
#  Dataclass
# ---------------------------------------------------------------------------

@dataclass
class ResolvedArtifacts:
    """Container holding every resolved artifact path + content hashes."""

    run_dir: Path
    dataset_csv: Path                   # 4_lstm_predictions (bars)
    events_csv: Path                    # 4_lstm_events_thresholded (events)
    policy_json: Path                   # policy.json (winner / applied profile)
    sweep_dir: Path                     # sweep/ (inside sweep.zip)
    backtest_results_json: Path         # 6_backtest_results.json
    backtest_trades_csv: Path           # 6_backtest_trades.csv
    manifest_json: Path                 # manifest.json
    config_snapshot_json: Path          # config_snapshot.json
    dataset_hash: Optional[str] = None
    config_hash: Optional[str] = None
    policy_hash: Optional[str] = None

    # ------------------------------------------------------------------
    # convenience helpers
    # ------------------------------------------------------------------
    def missing_files(self) -> list[str]:
        """Return list of artifact labels whose files do not exist on disk."""
        checks = [
            ("dataset_csv", self.dataset_csv),
            ("events_csv", self.events_csv),
            ("policy_json", self.policy_json),
            ("sweep_dir", self.sweep_dir),
            ("backtest_results_json", self.backtest_results_json),
            ("backtest_trades_csv", self.backtest_trades_csv),
            ("manifest_json", self.manifest_json),
            ("config_snapshot_json", self.config_snapshot_json),
        ]
        return [label for label, p in checks if not p.exists()]

    def is_complete(self) -> bool:
        return len(self.missing_files()) == 0

    def print_summary(self) -> None:
        """Alias kept for backward compat."""
        print_resolved_summary(self)


# ---------------------------------------------------------------------------
#  Hash helper
# ---------------------------------------------------------------------------

def compute_file_hash(path: Path | str, algorithm: str = "sha256") -> Optional[str]:
    """Return hex-digest of *path* using *algorithm* (default sha-256).

    Returns ``None`` if the file does not exist.
    """
    path = Path(path)
    if not path.exists():
        return None
    h = hashlib.new(algorithm)
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
#  ZIP extraction
# ---------------------------------------------------------------------------

# Mapping: zip filename → list of expected flat files to extract into run_dir
_ZIP_EXTRACT_MAP = {
    "4_lstm_predictions.zip":        ["4_lstm_predictions.csv"],
    "4_lstm_events_thresholded.zip": ["4_lstm_events_thresholded.csv"],
    "policy.zip":                    ["policy.json"],
    "6_backtest_results.zip":        ["6_backtest_results.json"],
    "6_backtest_trades.zip":         ["6_backtest_trades.csv"],
    "manifest.zip":                  ["manifest.json"],
    "config_snapshot.zip":           ["config_snapshot.json"],
}


def extract_zips_to_csvs(
    run_dir: Path | str,
    *,
    overwrite: bool = False,
) -> dict[str, Path]:
    """Extract flat CSV/JSON files from ZIPs in *run_dir*.

    For each ZIP in ``_ZIP_EXTRACT_MAP`` that exists in *run_dir*, the inner
    file is extracted directly into *run_dir* (no sub-directories).  Only the
    first-level files listed in the mapping are extracted — nested zip entries
    are ignored.

    Parameters
    ----------
    run_dir:
        Path to ``storage/runs/<train_id>/``.
    overwrite:
        If *True*, overwrite existing extracted files.  Default is *False*
        (skip if the target already exists).

    Returns
    -------
    dict[str, Path]
        Mapping ``{extracted_filename: absolute_path}`` for every file that
        was actually written (or already existed when *overwrite* is False).
        SHA-256 of each file is logged.
    """
    run_dir = Path(run_dir)
    extracted: dict[str, Path] = {}

    for zip_name, members in _ZIP_EXTRACT_MAP.items():
        zip_path = run_dir / zip_name
        if not zip_path.exists():
            continue

        for member in members:
            target = run_dir / member
            if target.exists() and not overwrite:
                logger.info("[EXTRACT] %s already exists — skipping", target.name)
                extracted[member] = target
                continue

            try:
                with zipfile.ZipFile(zip_path, "r") as zf:
                    if member not in zf.namelist():
                        logger.warning(
                            "[EXTRACT] %s not found inside %s — skipping",
                            member, zip_name,
                        )
                        continue
                    data = zf.read(member)
                target.write_bytes(data)
                sha = compute_file_hash(target)
                logger.info(
                    "[EXTRACT] %s → %s  sha256=%s",
                    zip_name, member, sha,
                )
                print(
                    f"[ARTIFACT_RESOLVER] extracted {zip_name} → {member}  "
                    f"sha256={sha}"
                )
                extracted[member] = target
            except Exception as exc:
                logger.error("[EXTRACT] Failed %s from %s: %s", member, zip_name, exc)

    return extracted


# ---------------------------------------------------------------------------
#  Resolver
# ---------------------------------------------------------------------------

def resolve_from_train_id(
    train_id: str,
    *,
    project_root: Optional[Path] = None,
) -> ResolvedArtifacts:
    """Resolve **all** artifact paths from ``storage/runs/<train_id>/``.

    Parameters
    ----------
    train_id:
        E.g. ``"train_20260131_235900"``.
    project_root:
        Override for the repository root (default: auto-detected).

    Returns
    -------
    ResolvedArtifacts
        Fully-populated container.  Call ``.is_complete()`` to check for
        missing files; call ``.print_summary()`` to log the truth table.

    Raises
    ------
    FileNotFoundError
        If ``storage/runs/<train_id>/`` does not exist.
    """
    root = Path(project_root) if project_root else _PROJECT_ROOT
    # Gold: _ACTIVE_RUNS_ROOT is None → "storage/runs" (byte-identical). Non-gold: the
    # asset's isolated namespace (e.g. "storage/runs_sp500").
    run_dir = root / (_ACTIVE_RUNS_ROOT or "storage/runs") / train_id

    if not run_dir.is_dir():
        raise FileNotFoundError(
            f"Run directory not found: {run_dir}\n"
            f"Ensure storage/runs/{train_id}/ exists."
        )

    # Map logical names → physical zip (or plain) files
    dataset_csv = run_dir / "4_lstm_predictions.zip"
    events_csv = run_dir / "4_lstm_events_thresholded.zip"
    policy_json = run_dir / "policy.zip"
    sweep_dir = run_dir / "sweep.zip"
    backtest_results_json = run_dir / "6_backtest_results.zip"
    backtest_trades_csv = run_dir / "6_backtest_trades.zip"
    manifest_json = run_dir / "manifest.zip"
    config_snapshot_json = run_dir / "config_snapshot.zip"

    # Compute hashes for the three critical artifacts
    dataset_hash = compute_file_hash(dataset_csv)
    config_hash = compute_file_hash(config_snapshot_json)
    policy_hash = compute_file_hash(policy_json)

    return ResolvedArtifacts(
        run_dir=run_dir,
        dataset_csv=dataset_csv,
        events_csv=events_csv,
        policy_json=policy_json,
        sweep_dir=sweep_dir,
        backtest_results_json=backtest_results_json,
        backtest_trades_csv=backtest_trades_csv,
        manifest_json=manifest_json,
        config_snapshot_json=config_snapshot_json,
        dataset_hash=dataset_hash,
        config_hash=config_hash,
        policy_hash=policy_hash,
    )


# ---------------------------------------------------------------------------
#  Pretty-print
# ---------------------------------------------------------------------------

def print_resolved_summary(resolved: ResolvedArtifacts) -> None:
    """Print a structured summary of resolved artifact paths + hashes.

    This is the "truth table" that must appear in every run log so that
    train vs live/sim mismatches become immediately visible.
    """
    _h = "─"
    print(f"[ARTIFACT_RESOLVER] {_h * 55}")
    print(f"[ARTIFACT_RESOLVER]  SSOT Truth Table — {resolved.run_dir.name}")
    print(f"[ARTIFACT_RESOLVER] {_h * 55}")

    rows = [
        ("run_dir",              resolved.run_dir),
        ("dataset_csv",          resolved.dataset_csv),
        ("events_csv",           resolved.events_csv),
        ("policy_json",          resolved.policy_json),
        ("sweep_dir",            resolved.sweep_dir),
        ("backtest_results",     resolved.backtest_results_json),
        ("backtest_trades",      resolved.backtest_trades_csv),
        ("manifest_json",        resolved.manifest_json),
        ("config_snapshot_json", resolved.config_snapshot_json),
    ]

    for label, path in rows:
        exists = "✅" if path.exists() else "❌"
        print(f"[ARTIFACT_RESOLVER]   {label:24s} {exists}  {path}")

    missing = resolved.missing_files()
    if missing:
        print(f"[ARTIFACT_RESOLVER]   ⚠️  MISSING: {', '.join(missing)}")

    print(f"[ARTIFACT_RESOLVER] {_h * 55}")
    print(f"[ARTIFACT_RESOLVER]   dataset_hash = {resolved.dataset_hash or 'N/A'}")
    print(f"[ARTIFACT_RESOLVER]   config_hash  = {resolved.config_hash or 'N/A'}")
    print(f"[ARTIFACT_RESOLVER]   policy_hash  = {resolved.policy_hash or 'N/A'}")
    print(f"[ARTIFACT_RESOLVER] {_h * 55}")
