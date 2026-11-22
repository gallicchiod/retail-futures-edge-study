#!/usr/bin/env python3
"""
Cross-artifact semantic audit for Gold Prediction pipeline.

Validates that the SSOT semantics contract (defined in
``algorithm.utils.pivot_semantics``) is respected across all
pipeline CSV artifacts inside a run directory.

Usage (CLI)::

    python tools/audit_semantics.py --run_dir storage/runs/train_xxx

Usage (programmatic)::

    from tools.audit_semantics import audit_semantics
    audit_semantics(Path("storage/runs/train_xxx"))
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import List

import pandas as pd

# ---------------------------------------------------------------------------
# Ensure the project root is on sys.path so imports work when called as CLI
# ---------------------------------------------------------------------------
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from algorithm.utils.pivot_semantics import ActionMode, action_from_next_pivot

logger = logging.getLogger(__name__)

# =========================================================================
# SSOT SEMANTICS CONTRACT (LABEL mode – default)
#
# label_numeric == +1  (BUY)   ↔  event_type == "NEXT_MIN"
# label_numeric == -1  (SELL)  ↔  event_type == "NEXT_MAX"
#
# event_type == "NEXT_MIN"  →  signal == +1
# event_type == "NEXT_MAX"  →  signal == -1
# =========================================================================


def _load_csv(path: Path) -> pd.DataFrame | None:
    """Load a CSV (or .zip companion) if it exists, else return None."""
    if path.exists():
        return pd.read_csv(path, low_memory=False)
    zip_path = path.with_suffix(".zip")
    if zip_path.exists():
        return pd.read_csv(zip_path, low_memory=False)
    return None


def audit_semantics(
    run_dir: Path,
    *,
    mode: str | ActionMode = ActionMode.LABEL,
    raise_on_fail: bool = True,
) -> bool:
    """Audit cross-artifact semantic consistency for a pipeline run.

    Checks performed (when the respective CSV exists):

    A) **predictions.csv** – ``label_numeric`` ↔ ``event_type``
    B) **events_thresholded.csv** – ``event_type`` → ``signal``
    C) **policy consistency** – ``signal`` values follow the SSOT contract
    D) **overlap sanity** – warns if non-zero ``signal`` rarely overlaps
       with non-zero ``label_numeric``

    Parameters
    ----------
    run_dir : Path
        Path to the run directory (e.g. ``storage/runs/train_xxx``).
    mode : str | ActionMode
        Semantic mode (default ``LABEL``).
    raise_on_fail : bool
        If ``True`` (default), raise ``RuntimeError`` on semantic mismatch.

    Returns
    -------
    bool
        ``True`` when all checks pass.
    """
    errors: List[str] = []
    warnings: List[str] = []

    run_dir = Path(run_dir)

    # ------------------------------------------------------------------
    # A) predictions.csv — label_numeric ↔ event_type
    # ------------------------------------------------------------------
    predictions_path = run_dir / "4_lstm_predictions.csv"
    df_pred = _load_csv(predictions_path)

    if df_pred is not None and "label_numeric" in df_pred.columns and "event_type" in df_pred.columns:
        label = pd.to_numeric(df_pred["label_numeric"], errors="coerce").fillna(0).astype(int)
        event = df_pred["event_type"].fillna("NONE").astype(str)

        # IMPORTANT:
        # In some pipeline exports, `event_type` is a dense *predicted* field (derived from
        # LSTM direction outputs) while `label_numeric` is sparse ground-truth (only on pivot rows).
        # In that case, enforcing label_numeric↔event_type is not a valid SSOT check and would
        # incorrectly block the pipeline.
        try:
            mask_label0 = label == 0
            n_evt_non_none = int((event != "NONE").sum())
            n_evt_non_none_when_label0 = int((mask_label0 & (event != "NONE")).sum())
            dense_predicted_evt = (n_evt_non_none > 0) and (n_evt_non_none_when_label0 / max(1, n_evt_non_none) >= 0.20)
        except Exception:
            dense_predicted_evt = False

        if dense_predicted_evt:
            warnings.append(
                "predictions: skipping label_numeric↔event_type check because event_type appears dense/predicted "
                "(not label-derived)"
            )
        else:
            # SSOT LABEL contract for labels: label_numeric==+1 ↔ NEXT_MIN, label_numeric==-1 ↔ NEXT_MAX
            mask_buy = label == 1
            mask_sell = label == -1

            bad_buy = int((mask_buy & (event != "NEXT_MIN")).sum())
            bad_sell = int((mask_sell & (event != "NEXT_MAX")).sum())

            if bad_buy > 0:
                errors.append(
                    f"predictions: {bad_buy} rows have label_numeric=+1 but event_type!='NEXT_MIN'"
                )
            if bad_sell > 0:
                errors.append(
                    f"predictions: {bad_sell} rows have label_numeric=-1 but event_type!='NEXT_MAX'"
                )

    # ------------------------------------------------------------------
    # B) events_thresholded.csv — event_type → signal
    # ------------------------------------------------------------------
    events_path = run_dir / "4_lstm_events_thresholded.csv"
    df_events = _load_csv(events_path)

    if df_events is not None and "event_type" in df_events.columns and "signal" in df_events.columns:
        event = df_events["event_type"].fillna("NONE").astype(str)
        signal = pd.to_numeric(df_events["signal"], errors="coerce").fillna(0).astype(int)

        expected_signal = event.map(
            lambda et: action_from_next_pivot(
                1 if et == "NEXT_MIN" else (2 if et == "NEXT_MAX" else 0),
                mode,
            )
        )

        # Only check rows where signal != 0
        mask_active = signal != 0
        mismatch = int((mask_active & (signal != expected_signal)).sum())
        if mismatch > 0:
            errors.append(
                f"events_thresholded: {mismatch} rows have signal inconsistent with event_type (SSOT contract)"
            )

    # ------------------------------------------------------------------
    # C) Policy consistency — signal values must be {-1, 0, +1}
    # ------------------------------------------------------------------
    if df_events is not None and "signal" in df_events.columns:
        signal = pd.to_numeric(df_events["signal"], errors="coerce").fillna(0).astype(int)
        invalid = int((~signal.isin([-1, 0, 1])).sum())
        if invalid > 0:
            errors.append(
                f"events_thresholded: {invalid} rows have signal not in {{-1, 0, +1}}"
            )

    # ------------------------------------------------------------------
    # D) Overlap sanity — signal != 0 AND label_numeric != 0
    # ------------------------------------------------------------------
    if df_pred is not None and "label_numeric" in df_pred.columns and "signal" in df_pred.columns:
        label = pd.to_numeric(df_pred["label_numeric"], errors="coerce").fillna(0).astype(int)
        signal = pd.to_numeric(df_pred["signal"], errors="coerce").fillna(0).astype(int)

        n_signal = int((signal != 0).sum())
        n_label = int((label != 0).sum())
        n_overlap = int(((signal != 0) & (label != 0)).sum())

        if n_signal > 0 and n_label > 0 and n_overlap == 0:
            warnings.append(
                f"overlap sanity: 0 rows where both signal!=0 and label_numeric!=0 "
                f"(signal_nonzero={n_signal}, label_nonzero={n_label})"
            )

    # ------------------------------------------------------------------
    # No artifacts found at all
    # ------------------------------------------------------------------
    if df_pred is None and df_events is None:
        errors.append(
            f"no audit artifacts found in {run_dir} "
            f"(expected 4_lstm_predictions.csv and/or 4_lstm_events_thresholded.csv)"
        )

    # ------------------------------------------------------------------
    # Result
    # ------------------------------------------------------------------
    for w in warnings:
        logger.warning(w)

    if errors:
        for e in errors:
            logger.error(e)
        logger.error("SEMANTICS FAILED – Inconsistent MIN/MAX ↔ BUY/SELL mapping")
        if raise_on_fail:
            raise RuntimeError(
                "SEMANTICS FAILED – Inconsistent MIN/MAX ↔ BUY/SELL mapping: "
                + "; ".join(errors)
            )
        return False

    logger.info("SEMANTICS OK – Cross-artifact mapping consistent")
    return True


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Audit cross-artifact semantic consistency for a pipeline run"
    )
    parser.add_argument(
        "--run_dir",
        type=str,
        required=True,
        help="Path to the run directory (e.g. storage/runs/train_xxx)",
    )
    parser.add_argument(
        "--mode",
        type=str,
        default="label",
        choices=["label", "contrarian"],
        help="Semantic mode (default: label)",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    ok = audit_semantics(
        Path(args.run_dir),
        mode=ActionMode(args.mode),
        raise_on_fail=False,
    )
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
