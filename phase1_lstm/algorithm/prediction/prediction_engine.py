"""Prediction Engine - Unified Signal Generation Module.

OVERVIEW
--------
This module is the SINGLE SOURCE OF TRUTH for generating signals/events
from model outputs. It is used by ALL execution modes:

  - IS backtest / training pipeline
  - OOS simulator
  - Live runtime

All modes must call ``PredictionEngine.generate_signals()`` instead of
directly instantiating UnifiedPolicy engines. This guarantees:

  - Identical threshold application in IS and OOS
  - Identical event construction logic
  - No silent divergence between training and runtime

ARCHITECTURE
------------
  DataFrame (LSTM predictions) → PredictionEngine → standardized signals DataFrame
                                         │
                                         ▼
                          algorithm.policy.unified_policy_selector
                          (delegates to unified_policy_v2 / v3 / v4_event / v4_pivot_event)

OUTPUT SCHEMA (columns added or updated on the returned DataFrame)
------------------------------------------------------------------
  signal            : int   {-1=SELL, 0=HOLD, +1=BUY}
  signal_score      : float continuous score [-1, +1]
  operational_signal: str   {'SELL', 'HOLD', 'BUY'}
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import pandas as pd

logger = logging.getLogger(__name__)

# Map numeric signal values to human-readable strings (canonical mapping).
SIGNAL_INT_TO_STR: Dict[int, str] = {1: "BUY", -1: "SELL", 0: "HOLD"}
SIGNAL_STR_TO_INT: Dict[str, int] = {"BUY": 1, "SELL": -1, "HOLD": 0}


class PredictionEngine:
    """Unified entry point for signal generation in IS and OOS modes.

    This class wraps the underlying UnifiedPolicy engines and ensures that
    the same logic, thresholds, and event construction are applied regardless
    of whether we are running a backtest, the live simulator, or the live
    runtime.

    Parameters
    ----------
    engine_name:
        Which signal engine to use. Accepted values:
        - ``"unified_policy_v1_0"`` (default, recommended for production)
        - ``"v4_pivot_event"``
        - ``"v4_event"``
        - ``"v3"``
    signal_config:
        Pre-built signal configuration object appropriate for ``engine_name``.
        If *None*, the engine's default configuration is used.
    execution_config:
        Pre-built execution configuration object (only used by
        ``v4_pivot_event``). If *None*, the engine's default is used.
    config_dict:
        Raw configuration dictionary. Used only when ``signal_config`` /
        ``execution_config`` are *None*. The structure depends on the engine:
        - v3: flat ``UnifiedPolicyConfig``-compatible dict
        - v4_event: flat ``UnifiedPolicyV4EventConfig``-compatible dict
        - v4_pivot_event: ``{"signal_config": {...}, "execution_config": {...}}``

    Examples
    --------
    >>> engine = PredictionEngine(engine_name='v4_pivot_event')
    >>> df_signals = engine.generate_signals(df_with_lstm_predictions)
    >>> # df_signals contains 'signal', 'signal_score', 'operational_signal'
    """

    def __init__(
        self,
        engine_name: str = "unified_policy_v1_0",
        signal_config: Optional[Any] = None,
        execution_config: Optional[Any] = None,
        config_dict: Optional[Dict[str, Any]] = None,
    ) -> None:
        from algorithm.policy.unified_policy_selector import _validate_engine

        self.engine_name: str = _validate_engine(engine_name)
        self.signal_config = signal_config
        self.execution_config = execution_config
        self.config_dict: Dict[str, Any] = config_dict or {}

        # Lazy-build the underlying policy on first use.
        self._policy: Optional[Any] = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate_signals(
        self,
        df: pd.DataFrame,
        verbose: bool = False,
    ) -> pd.DataFrame:
        """Generate signals from a DataFrame containing model predictions.

        This is the unified entry point used by both IS (backtest/training)
        and OOS (simulator/live) modes.

        Parameters
        ----------
        df:
            Input DataFrame. Must contain the columns required by
            ``unified_policy_v1_0``.
        verbose:
            Whether to print progress information from the underlying engine.

        Returns
        -------
        pd.DataFrame
            Copy of ``df`` enriched with:
            - ``signal``             int  {-1, 0, +1}
            - ``signal_score``       float
            - ``operational_signal`` str  {'SELL','HOLD','BUY'}
        """
        if df is None or df.empty:
            logger.warning("[PredictionEngine] Empty DataFrame received – returning as-is")
            return df if df is not None else pd.DataFrame()

        policy = self._get_policy()

        try:
            signals_df = policy.generate_signals(df, verbose=verbose)
        except TypeError:
            # Some engines accept generate_signals(df) without verbose kwarg.
            signals_df = policy.generate_signals(df)

        # Validate length match (critical for downstream alignment).
        if len(signals_df) != len(df):
            raise ValueError(
                f"[PredictionEngine] Signal engine '{self.engine_name}' produced "
                f"{len(signals_df)} rows but input had {len(df)} rows. "
                "Cannot align signals with input data."
            )

        out = df.copy()

        # Resolve the score column name produced by each engine.
        score_col = (
            "event_score"
            if ("event_score" in signals_df.columns and self.engine_name == "unified_policy_v1_0")
            else "score"
        )

        # Write canonical output columns.
        out["signal"] = signals_df["signal"].values
        try:
            out["signal_score"] = pd.to_numeric(
                signals_df.get(score_col, 0.0), errors="coerce"
            ).fillna(0.0).values
        except Exception:
            out["signal_score"] = 0.0

        # Canonical string representation of the signal.
        out["operational_signal"] = (
            pd.to_numeric(out["signal"], errors="coerce")
            .fillna(0)
            .astype(int)
            .map(SIGNAL_INT_TO_STR)
            .fillna("HOLD")
        )

        return out

    # ------------------------------------------------------------------
    # Class methods / helpers
    # ------------------------------------------------------------------

    @classmethod
    def from_config(
        cls,
        config_dict: Dict[str, Any],
        engine_name: Optional[str] = None,
    ) -> "PredictionEngine":
        """Create a ``PredictionEngine`` from a raw configuration dictionary.

        Parameters
        ----------
        config_dict:
            Full system configuration dict (may contain ``policy``,
            ``training``, ``live``, … sub-keys).
        engine_name:
            Override the engine name.  If *None*, it is resolved from
            ``config_dict`` using
            ``algorithm.policy.unified_policy_selector.resolve_unified_policy_engine``.
        """
        from algorithm.policy.unified_policy_selector import resolve_unified_policy_engine

        resolved_engine = engine_name or resolve_unified_policy_engine(config_dict)

        # Extract the engine-specific sub-config if present.
        policy_cfg = config_dict.get("policy", {}) or {}
        engine_cfg: Dict[str, Any] = {}

        engine_cfg = {
            "signal_config": policy_cfg.get("signal_config", {}),
            "execution_config": policy_cfg.get("execution_config", {}),
        }

        return cls(engine_name=resolved_engine, config_dict=engine_cfg)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_policy(self) -> Any:
        """Lazily build and return the underlying policy instance."""
        if self._policy is not None:
            return self._policy

        self._policy = self._build_policy()
        return self._policy

    def _build_policy(self) -> Any:
        """Instantiate the hardened production UnifiedPolicy engine."""
        engine = self.engine_name

        if engine == "unified_policy_v1_0":
            from algorithm.policy.unified_policy_v1_0 import (
                UnifiedPolicyV1_0,
                UnifiedPolicyV1_0SignalConfig,
            )
            from algorithm.policy.unified_policy_v4_pivot_event import V4PivotEventExecutionConfig

            if self.signal_config is not None:
                sig_cfg = self.signal_config
            else:
                raw_sig = self.config_dict.get("signal_config", {}) or {}
                sig_cfg = UnifiedPolicyV1_0SignalConfig.from_dict(raw_sig)

            if self.execution_config is not None:
                exec_cfg = self.execution_config
            else:
                raw_exec = self.config_dict.get("execution_config", {}) or {}
                exec_cfg = V4PivotEventExecutionConfig.from_dict(raw_exec)

            return UnifiedPolicyV1_0(signal_config=sig_cfg, execution_config=exec_cfg)

        raise ValueError(
            f"[PredictionEngine] Unsupported production engine '{engine}'. "
            "PredictionEngine accepts only 'unified_policy_v1_0'."
        )

    # ------------------------------------------------------------------
    # Unified config loading (recommended for production)
    # ------------------------------------------------------------------

    @classmethod
    def from_unified_config(
        cls,
        use_percentile_thresholds: bool = False,
        df_for_percentiles: Optional[pd.DataFrame] = None,
        percentile: float = 90.0,
    ) -> "PredictionEngine":
        """Create a ``PredictionEngine`` using the unified config loader.

        This is the RECOMMENDED way to create a PredictionEngine for production
        use. It ensures that live, backtest, and simulator all use the SAME
        config from the single source of truth.

        Parameters
        ----------
        use_percentile_thresholds:
            If True, compute thresholds from data percentiles instead of
            using absolute values. This handles calibration drift between
            months. Requires ``df_for_percentiles`` to be provided.
        df_for_percentiles:
            DataFrame with ``pivot_prob`` column used to compute percentile
            thresholds. Only used if ``use_percentile_thresholds=True``.
        percentile:
            Percentile value for threshold computation (default 90 = top 10%).
            Only used if ``use_percentile_thresholds=True``.

        Returns
        -------
        PredictionEngine
            Configured engine ready for signal generation.

        Examples
        --------
        >>> # Standard usage (recommended):
        >>> engine = PredictionEngine.from_unified_config()
        >>> signals_df = engine.generate_signals(df)
        >>>
        >>> # With percentile-based thresholds (for calibration robustness):
        >>> engine = PredictionEngine.from_unified_config(
        ...     use_percentile_thresholds=True,
        ...     df_for_percentiles=df_predictions,
        ...     percentile=90.0,
        ... )
        """
        from algorithm.prediction.unified_config_loader import UnifiedConfigLoader

        loader = UnifiedConfigLoader()

        if use_percentile_thresholds and df_for_percentiles is not None:
            signal_cfg, exec_cfg = loader.load_configs_with_percentiles(
                df_for_percentiles, percentile
            )
        else:
            signal_cfg, exec_cfg = loader.load_configs()

        return cls(
            engine_name="unified_policy_v1_0",
            signal_config=signal_cfg,
            execution_config=exec_cfg,
        )


# ---------------------------------------------------------------------------
# Module-level convenience function
# ---------------------------------------------------------------------------

def generate_signals_from_df(
    df: pd.DataFrame,
    engine_name: str = "unified_policy_v1_0",
    signal_config: Optional[Any] = None,
    execution_config: Optional[Any] = None,
    config_dict: Optional[Dict[str, Any]] = None,
    verbose: bool = False,
) -> pd.DataFrame:
    """Stateless helper: create a ``PredictionEngine`` and call ``generate_signals``.

    Convenience wrapper for callers that do not want to manage a
    ``PredictionEngine`` instance.

    Parameters
    ----------
    df:
        Input DataFrame containing model predictions.
    engine_name:
        Signal engine to use. Production accepts only ``"unified_policy_v1_0"``.
    signal_config:
        Optional pre-built signal config object.
    execution_config:
        Optional pre-built execution config object.
    config_dict:
        Optional raw config dict used to build engine configs when the above
        are not provided.
    verbose:
        Whether to pass verbose=True to the engine's generate_signals().

    Returns
    -------
    pd.DataFrame
        Input ``df`` enriched with ``signal``, ``signal_score``,
        ``operational_signal`` columns.
    """
    engine = PredictionEngine(
        engine_name=engine_name,
        signal_config=signal_config,
        execution_config=execution_config,
        config_dict=config_dict,
    )
    return engine.generate_signals(df, verbose=verbose)
