"""
dual_engine_orchestrator.py
============================
Runtime orchestrator for the Dual Engine Architecture.

Per-bar decision flow:
  1. BuyEngine generates buy signals from lstm_buy_prob + config
  2. SellEngine generates sell signals from lstm_sell_prob + score + config
  3. DualEngineOrchestrator resolves conflicts → final OrchestratorDecision

Modes:
  "isolation"      — BUY and SELL are fully independent; no concurrent positions.
                     Only the SELL signal fires when both are present (sell_wins).
  "priority_sell"  — SELL always wins over BUY in same bar.
  "priority_buy"   — BUY always wins over SELL in same bar.

Usage (gold_live integration):
    from algorithm.engine.dual_engine_orchestrator import DualEngineOrchestrator

    orch = DualEngineOrchestrator.from_run_dir(run_dir)
    result = orch.step(bar)          # returns OrchestratorDecision
    result.final_signal              # -1 / 0 / 1
    result.buy_signal                # raw buy signal
    result.sell_signal               # raw sell signal
    result.reason                    # human-readable explanation
"""

from __future__ import annotations

import logging

import numpy as np
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

from algorithm.engine.dual_engine_config import (
    BuyProductionConfig,
    SellProductionConfig,
    OrchestratorConfig,
    load_buy_config,
    load_sell_config,
    load_orchestrator_config,
)

warnings.filterwarnings("ignore")


class DualEngineContractError(RuntimeError):
    """Raised when the DataFrame passed to DualEngineOrchestrator does not
    satisfy the official runtime contract (missing or all-zero lstm_buy_prob /
    lstm_sell_prob).  No silent fallback is permitted in production mode.
    """


# ══════════════════════════════════════════════════════════════════════════════
# Output types
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class OrchestratorDecision:
    """Output of one orchestrator step (one bar)."""
    final_signal: int       # -1=SELL, 0=HOLD, 1=BUY
    buy_signal: int         # raw signal from BUY side (0 or 1)
    sell_signal: int        # raw signal from SELL side (0 or -1)
    buy_prob: float = 0.0
    sell_prob: float = 0.0
    lstm_score: float = 0.0
    reason: str = ""

    @property
    def operational_signal(self) -> str:
        if self.final_signal == 1:
            return "BUY"
        elif self.final_signal == -1:
            return "SELL"
        return "HOLD"


# ══════════════════════════════════════════════════════════════════════════════
# Signal generators (stateless, bar-level)
# ══════════════════════════════════════════════════════════════════════════════

class _BuySignalGen:
    """BUY signal generation from a single bar dict."""

    def __init__(self, cfg: BuyProductionConfig) -> None:
        self.cfg = cfg
        # "auto" enables score gate (same as "real") but resolver handles column fallback
        self._use_score = cfg.score_mode in ("real", "auto")
        self._conf = cfg.conf_buy
        self._min_score = cfg.min_lstm_score if self._use_score else 0.0
        # V4/V5.1 quality filter
        self._qf = cfg.quality_filter_enabled
        self._qf_regime_aware = cfg.quality_filter_regime_aware
        self._qf_regime_cfgs = cfg.quality_filter_regime_configs  # {LOW_VOL: {prob_thr,atr_lo,adx_min}, ...}
        self._qf_prob = cfg.quality_filter_prob_thr
        self._qf_atr = cfg.quality_filter_atr_lo
        self._qf_adx = cfg.quality_filter_adx_min
        # Regime int->name mapping (from enriched CSV: 0=LOW_VOL, 1=MID_VOL, 2=HIGH_VOL)
        self._regime_int_map = {0: "LOW_VOL", 1: "MID_VOL", 2: "HIGH_VOL",
                                0.0: "LOW_VOL", 1.0: "MID_VOL", 2.0: "HIGH_VOL"}

    def _get_regime_thresholds(self, regime) -> tuple:
        """Return (prob_thr, atr_lo, adx_min) for the given regime value."""
        if not self._qf_regime_aware:
            return self._qf_prob, self._qf_atr, self._qf_adx
        name = self._regime_int_map.get(regime, str(regime).upper())
        cfg = self._qf_regime_cfgs.get(name) or self._qf_regime_cfgs.get("fallback", {})
        return (
            float(cfg.get("prob_thr", self._qf_prob)),
            float(cfg.get("atr_lo", self._qf_atr)),
            float(cfg.get("adx_min", self._qf_adx)),
        )

    def generate(self, buy_prob: float, lstm_score: float,
                 atr_pct: float = 0.0, adx: float = 0.0,
                 regime=None) -> int:
        if buy_prob >= self._conf:
            if not self._use_score or lstm_score >= self._min_score:
                if self._qf:
                    # V4/V5.1: regime-aware or flat quality gate
                    prob_thr, atr_lo, adx_min = self._get_regime_thresholds(regime)
                    if (buy_prob >= prob_thr
                            and atr_pct >= atr_lo
                            and adx >= adx_min):
                        return 1
                else:
                    return 1
        return 0


class _SellSignalGen:
    """SELL signal generation from a single bar dict."""

    def __init__(self, cfg: SellProductionConfig) -> None:
        self.cfg = cfg
        # "auto" enables score gate (same as "real") but resolver handles column fallback
        self._use_score = cfg.score_mode in ("real", "auto")
        self._conf = cfg.conf_sell
        self._min_score = cfg.min_lstm_score if self._use_score else 0.0
        self._min_vol_regime = float(getattr(cfg, "min_volatility_regime", 0.0))
        # ADX override for MID_VOL: when > 0, allow SELL in MID_VOL if adx >= this threshold
        self._sell_mid_vol_adx_min = float(getattr(cfg, "sell_mid_vol_adx_min", 0.0))

    def generate(self, sell_prob: float, lstm_score: float, regime=None, adx: float = 0.0) -> int:
        # Regime gate: block signals below minimum volatility regime (0=LOW,1=MID,2=HIGH)
        if self._min_vol_regime > 0.0 and regime is not None:
            try:
                regime_int = int(regime)
            except (TypeError, ValueError):
                regime_int = {"LOW_VOL": 0, "MID_VOL": 1, "HIGH_VOL": 2}.get(str(regime), 0)
            if regime_int < self._min_vol_regime:
                # ADX override: allow MID_VOL (regime_int==1) when ADX is strong enough
                mid_vol_adx_override = (
                    regime_int == 1
                    and self._sell_mid_vol_adx_min > 0.0
                    and adx >= self._sell_mid_vol_adx_min
                )
                if not mid_vol_adx_override:
                    return 0
        if sell_prob >= self._conf:
            if not self._use_score or lstm_score >= self._min_score:
                return -1
        return 0


# ══════════════════════════════════════════════════════════════════════════════
# Orchestrator
# ══════════════════════════════════════════════════════════════════════════════

class DualEngineOrchestrator:
    """Live orchestrator: generates per-bar dual signals and resolves conflicts."""

    def __init__(
        self,
        buy_cfg: BuyProductionConfig,
        sell_cfg: SellProductionConfig,
        orch_cfg: Optional[OrchestratorConfig] = None,
    ) -> None:
        self.buy_cfg = buy_cfg
        self.sell_cfg = sell_cfg
        self.orch_cfg = orch_cfg or OrchestratorConfig()
        self._buy_gen = _BuySignalGen(buy_cfg)
        self._sell_gen = _SellSignalGen(sell_cfg)
        self._mode = self.orch_cfg.mode
        self._conflict_res = self.orch_cfg.conflict_resolution
        self._allow_buy = self.orch_cfg.allow_buy
        self._allow_sell = self.orch_cfg.allow_sell

    @classmethod
    def from_run_dir(cls, run_dir: Path) -> "DualEngineOrchestrator":
        """Load all three configs from a run directory and return orchestrator."""
        buy_cfg = load_buy_config(run_dir)
        sell_cfg = load_sell_config(run_dir)
        try:
            orch_cfg = load_orchestrator_config(run_dir)
        except FileNotFoundError:
            orch_cfg = OrchestratorConfig()
        return cls(buy_cfg, sell_cfg, orch_cfg)

    @classmethod
    def from_global_config(cls) -> "DualEngineOrchestrator":
        """Load from the single official frozen dual-engine configs."""
        from algorithm.engine.dual_engine_config import (
            load_frozen_dual_engine_configs,
        )
        buy_cfg, sell_cfg = load_frozen_dual_engine_configs()
        return cls(buy_cfg, sell_cfg)

    def step(
        self,
        buy_prob: float,
        sell_prob: float,
        lstm_score: float = 0.0,
        atr_pct: float = 0.0,
        adx: float = 0.0,
        regime=None,
    ) -> OrchestratorDecision:
        """Generate BUY/SELL signals for one bar and resolve conflict.

        Args:
            buy_prob:   lstm_buy_prob for this bar
            sell_prob:  lstm_sell_prob for this bar
            lstm_score: lstm quality score for this bar (0.0 if not available)
            atr_pct:    ATR as % of price at signal bar (for V4/V5.1 quality filter)
            adx:        ADX value at signal bar (for V4/V5.1 quality filter)
            regime:     volatility regime (int 0/1/2 or str LOW_VOL/MID_VOL/HIGH_VOL)

        Returns:
            OrchestratorDecision with final_signal in {-1, 0, 1}
        """
        buy_sig = self._buy_gen.generate(buy_prob, lstm_score, atr_pct, adx, regime) if self._allow_buy else 0
        sell_sig = self._sell_gen.generate(sell_prob, lstm_score, regime, adx) if self._allow_sell else 0

        if buy_sig == 0 and sell_sig == 0:
            return OrchestratorDecision(
                final_signal=0, buy_signal=0, sell_signal=0,
                buy_prob=buy_prob, sell_prob=sell_prob, lstm_score=lstm_score,
                reason="HOLD: no signal",
            )

        if buy_sig == 1 and sell_sig == 0:
            return OrchestratorDecision(
                final_signal=1, buy_signal=1, sell_signal=0,
                buy_prob=buy_prob, sell_prob=sell_prob, lstm_score=lstm_score,
                reason=f"BUY (prob={buy_prob:.3f})",
            )

        if buy_sig == 0 and sell_sig == -1:
            return OrchestratorDecision(
                final_signal=-1, buy_signal=0, sell_signal=-1,
                buy_prob=buy_prob, sell_prob=sell_prob, lstm_score=lstm_score,
                reason=f"SELL (prob={sell_prob:.3f}, score={lstm_score:.3f})",
            )

        # Conflict: both fired simultaneously → resolve
        return self._resolve_conflict(buy_prob, sell_prob, lstm_score)

    def _resolve_conflict(
        self, buy_prob: float, sell_prob: float, lstm_score: float
    ) -> OrchestratorDecision:
        """Handle bar where both BUY and SELL signals fire."""

        if self._conflict_res == "sell_wins":
            return OrchestratorDecision(
                final_signal=-1, buy_signal=1, sell_signal=-1,
                buy_prob=buy_prob, sell_prob=sell_prob, lstm_score=lstm_score,
                reason=f"CONFLICT→SELL (sell_wins policy, buy_prob={buy_prob:.3f}, sell_prob={sell_prob:.3f})",
            )
        elif self._conflict_res == "buy_wins":
            return OrchestratorDecision(
                final_signal=1, buy_signal=1, sell_signal=-1,
                buy_prob=buy_prob, sell_prob=sell_prob, lstm_score=lstm_score,
                reason=f"CONFLICT→BUY (buy_wins policy, buy_prob={buy_prob:.3f}, sell_prob={sell_prob:.3f})",
            )
        elif self._conflict_res == "higher_prob":
            if sell_prob >= buy_prob:
                return OrchestratorDecision(
                    final_signal=-1, buy_signal=1, sell_signal=-1,
                    buy_prob=buy_prob, sell_prob=sell_prob, lstm_score=lstm_score,
                    reason=f"CONFLICT→SELL (higher_prob: sell={sell_prob:.3f} > buy={buy_prob:.3f})",
                )
            else:
                return OrchestratorDecision(
                    final_signal=1, buy_signal=1, sell_signal=-1,
                    buy_prob=buy_prob, sell_prob=sell_prob, lstm_score=lstm_score,
                    reason=f"CONFLICT→BUY (higher_prob: buy={buy_prob:.3f} > sell={sell_prob:.3f})",
                )
        else:
            # Default: HOLD on conflict (safest)
            return OrchestratorDecision(
                final_signal=0, buy_signal=1, sell_signal=-1,
                buy_prob=buy_prob, sell_prob=sell_prob, lstm_score=lstm_score,
                reason=f"CONFLICT→HOLD (policy={self._conflict_res})",
            )

    # ------------------------------------------------------------------
    # Official runtime contract (v1):
    #   Required columns in df:
    #     lstm_buy_prob   float64  [0,1]  – BUY direction probability from LSTM direction head
    #     lstm_sell_prob  float64  [0,1]  – SELL direction probability from LSTM direction head
    #   Optional:
    #     lstm_score      float64  [0,1]  – quality score (used for min_lstm_score gate)
    #     signal_score    float64  [0,1]  – alias for lstm_score when lstm_score absent
    #
    # Incompatible models (no silent fallback):
    #   Score-only models that produce only `lstm_score` (no direction head)
    #   will be REJECTED with DualEngineContractError.  Re-train with direction
    #   head or use a compatible checkpoint.
    # ------------------------------------------------------------------

    REQUIRED_COLUMNS = ("lstm_buy_prob", "lstm_sell_prob")

    @staticmethod
    def validate_contract(df: "Any") -> None:
        """Raise DualEngineContractError if df does not satisfy the runtime contract."""
        import pandas as pd
        missing = [c for c in DualEngineOrchestrator.REQUIRED_COLUMNS if c not in df.columns]
        if missing:
            raise DualEngineContractError(
                f"Dual-engine runtime contract VIOLATED — missing columns: {missing}. "
                "The active LSTM model must produce `lstm_buy_prob` and `lstm_sell_prob` "
                "(continuous 0-1 probabilities from the direction classification head). "
                "Score-only models are not compatible with dual_engine mode. "
                "Re-train with a multi-head LSTM or switch to a compatible checkpoint."
            )
        for col in DualEngineOrchestrator.REQUIRED_COLUMNS:
            vals = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
            if vals.max() == 0.0:
                raise DualEngineContractError(
                    f"Dual-engine runtime contract VIOLATED — column `{col}` is all-zero. "
                    "The active LSTM model's direction head appears inactive (score-only mode). "
                    "Re-train with a multi-head LSTM or switch to a compatible checkpoint."
                )

    @staticmethod
    def _apply_score_compat(df: "Any") -> "Any":
        """Score-compat layer for score_only models.

        When lstm_buy_prob / lstm_sell_prob are absent but lstm_score is present,
        synthesize direction-aware probs using the event signal direction column:
          - signal == +1  (buy event)  → lstm_buy_prob  = lstm_score, lstm_sell_prob = 0
          - signal == -1  (sell event) → lstm_sell_prob = lstm_score, lstm_buy_prob  = 0
          - signal ==  0  (no event)   → both = 0  (engine stays flat)
        If no signal column exists, set both equal to lstm_score and let the orchestrator
        conflict-resolution policy (sell_wins / buy_wins) break ties.
        """
        import pandas as pd
        scores = pd.to_numeric(df["lstm_score"], errors="coerce").fillna(0.0).to_numpy(float)
        if "buy_signal" in df.columns and "sell_signal" in df.columns:
            buy_flag  = pd.to_numeric(df["buy_signal"],  errors="coerce").fillna(0).to_numpy(float).astype(bool)
            sell_flag = pd.to_numeric(df["sell_signal"], errors="coerce").fillna(0).to_numpy(float).astype(bool)
            df = df.copy()
            df["lstm_buy_prob"]  = np.where(buy_flag,  scores, 0.0)
            df["lstm_sell_prob"] = np.where(sell_flag, scores, 0.0)
        elif "signal" in df.columns:
            sig = pd.to_numeric(df["signal"], errors="coerce").fillna(0).to_numpy(float)
            df = df.copy()
            df["lstm_buy_prob"]  = np.where(sig > 0, scores, 0.0)
            df["lstm_sell_prob"] = np.where(sig < 0, scores, 0.0)
        else:
            # No direction info — both equal; orchestrator conflict policy resolves ties
            df = df.copy()
            df["lstm_buy_prob"]  = scores
            df["lstm_sell_prob"] = scores
        return df

    def apply_to_dataframe(self, df) -> "Any":
        """Apply orchestrator to a full DataFrame (replay / batch mode).

        Returns df with columns: signal, buy_signal, sell_signal, orchestrator_reason,
        signal_score, operational_signal.

        Runtime contract (strict for direction-head models):
          df MUST contain lstm_buy_prob and lstm_sell_prob (continuous 0-1).
          Score-only compat: if those columns are absent but lstm_score is present,
          direction is inferred from the event signal column (score-compat mode).
          Raises DualEngineContractError only when neither direction nor score is available.
        """
        import pandas as pd

        # Score-compat: synthesize buy/sell probs from lstm_score when model is score_only
        needs_compat = any(c not in df.columns or
                           pd.to_numeric(df[c], errors="coerce").fillna(0.0).max() == 0.0
                           for c in self.REQUIRED_COLUMNS)
        if needs_compat:
            if "lstm_score" in df.columns and \
                    pd.to_numeric(df["lstm_score"], errors="coerce").fillna(0.0).max() > 0.0:
                df = self._apply_score_compat(df)
            else:
                self.validate_contract(df)  # will raise with informative message

        self.validate_contract(df)

        n = len(df)
        buy_probs  = pd.to_numeric(df["lstm_buy_prob"],  errors="coerce").fillna(0.0).to_numpy(float)
        sell_probs = pd.to_numeric(df["lstm_sell_prob"], errors="coerce").fillna(0.0).to_numpy(float)

        # Time gate: build forbidden-hour mask from timestamps
        _forbidden_buy  = set(int(h) for h in (self.buy_cfg.forbidden_hours_utc  or []))
        _forbidden_sell = set(int(h) for h in (self.sell_cfg.forbidden_hours_utc or []))
        _any_forbidden  = _forbidden_buy | _forbidden_sell
        # Le ore vietate arrivano dalla POLICY (buy/sell_config), non da
        # `edge_filters.bad_hours_utc` del run config. Quando un asset eredita la policy
        # di un altro (resolve_asset_policy, default gold), eredita anche le SUE ore, e
        # il proprio config viene ignorato in silenzio. Misurato il 2026-07-29: btc
        # dichiarava `bad_hours_utc: []` e aveva 7 ore completamente vuote, e dichiarava
        # `bad_days_utc: [5,6]` con 539 trade nel weekend. Ora la divergenza si dichiara
        # una volta per processo, invece di restare invisibile.
        # CORRETTO 2026-07-29. La versione precedente confrontava le ore della policy con
        # `getattr(self, "config", None)` — ma `self.config` NON ESISTE su questa classe
        # (`__init__` assegna solo buy_cfg/sell_cfg/orch_cfg/_buy_gen/_sell_gen/_mode/
        # _conflict_res/_allow_buy/_allow_sell). Quindi risolveva sempre a `set()`, il ramo
        # «divergenza» era SEMPRE preso, e il messaggio stampava sempre «il run config
        # dichiara []» qualunque cosa il run config dichiarasse davvero: un log che non
        # misurava la cosa che diceva di misurare.
        #
        # E la sua premessa era rovesciata. Nel percorso di produzione/OOS la policy NON
        # vince: `gold_live.py:3663-3665` azzera `forbidden_hours_utc` su entrambi i config
        # PRIMA che l'orchestrator li usi (la calibrazione che lo fa e' attiva in tutti i
        # global_config verificati), quindi qui `_any_forbidden` arriva vuoto e questo
        # blocco non parte nemmeno. L'unico gate orario vivo e' `edge_filters`.
        #
        # L'orchestrator non ha accesso al run config e non puo' fare quel confronto: qui
        # si dichiara solo cio' che questa classe applica davvero. Il confronto policy-vs-
        # run-config, se serve, va fatto a monte da chi ha entrambi.
        if _any_forbidden and not getattr(self, "_forbidden_hours_declared", False):
            self._forbidden_hours_declared = True
            logging.getLogger(__name__).info(
                "⏰ ore vietate applicate DALL'ORCHESTRATOR (dalla policy buy/sell_config): "
                "buy %s / sell %s. Nota: nel percorso OOS/live queste vengono azzerate a "
                "monte e il gate effettivo e' `edge_filters.bad_hours_utc` del run config.",
                sorted(_forbidden_buy), sorted(_forbidden_sell))
        if _any_forbidden and "timestamp" in df.columns:
            _ts = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
            _hours = _ts.dt.hour.to_numpy(int)
            _buy_hour_blocked  = np.isin(_hours, np.array(sorted(_forbidden_buy),  dtype=int)) if _forbidden_buy  else np.zeros(n, dtype=bool)
            _sell_hour_blocked = np.isin(_hours, np.array(sorted(_forbidden_sell), dtype=int)) if _forbidden_sell else np.zeros(n, dtype=bool)
        else:
            _buy_hour_blocked  = np.zeros(n, dtype=bool)
            _sell_hour_blocked = np.zeros(n, dtype=bool)

        # Day-of-week gate (e.g., Sunday=6 UTC)
        _forbidden_dow_buy  = set(int(d) for d in (self.buy_cfg.forbidden_days_of_week  or []))
        _forbidden_dow_sell = set(int(d) for d in (self.sell_cfg.forbidden_days_of_week or []))

        if (_forbidden_dow_buy or _forbidden_dow_sell) and "timestamp" in df.columns:
            _dow = pd.to_datetime(df["timestamp"], utc=True, errors="coerce").dt.dayofweek.to_numpy(int)
            if _forbidden_dow_buy:
                _buy_hour_blocked  |= np.isin(_dow, np.array(sorted(_forbidden_dow_buy),  dtype=int))
            if _forbidden_dow_sell:
                _sell_hour_blocked |= np.isin(_dow, np.array(sorted(_forbidden_dow_sell), dtype=int))

        if "lstm_score" in df.columns:
            scores = pd.to_numeric(df["lstm_score"], errors="coerce").fillna(0.0).to_numpy(float)
        elif "lstm_event_score" in df.columns:
            # Compatibility fallback: OCT/NOV OOS data has lstm_event_score instead of lstm_score
            scores = pd.to_numeric(df["lstm_event_score"], errors="coerce").fillna(0.0).to_numpy(float)
        elif "signal_score" in df.columns:
            scores = pd.to_numeric(df["signal_score"], errors="coerce").fillna(0.0).to_numpy(float)
        else:
            scores = np.zeros(n)

        # V4/V5.1 quality filter features (optional — zeros mean filter is inactive unless
        # quality_filter_enabled=True in buy_config, in which case signals will be blocked
        # when these columns are missing; log a warning in that case)
        atr_pcts = pd.to_numeric(df["atr_pct"], errors="coerce").fillna(0.0).to_numpy(float) \
            if "atr_pct" in df.columns else np.zeros(n)
        adxs = pd.to_numeric(df["adx"], errors="coerce").fillna(0.0).to_numpy(float) \
            if "adx" in df.columns else np.zeros(n)
        # V5.1: regime column — try volatility_regime, then volatility_regime_sig
        _regime_col = (
            "volatility_regime" if "volatility_regime" in df.columns
            else "volatility_regime_sig" if "volatility_regime_sig" in df.columns
            else None
        )
        regimes: list = df[_regime_col].tolist() if _regime_col else [None] * n

        if self._buy_gen._qf and not ("atr_pct" in df.columns and "adx" in df.columns):
            import warnings as _w
            _w.warn(
                "[DualEngineOrchestrator] BUY V5.1 quality filter is enabled but "
                "'atr_pct'/'adx' columns are missing from df — all BUY signals will be BLOCKED. "
                "Ensure the live feature pipeline produces these columns.",
                RuntimeWarning, stacklevel=2,
            )
        if self._buy_gen._qf_regime_aware and _regime_col is None:
            import warnings as _w
            _w.warn(
                "[DualEngineOrchestrator] V5.1 regime-aware filter enabled but no "
                "'volatility_regime'/'volatility_regime_sig' column found — falling back to flat thresholds.",
                RuntimeWarning, stacklevel=2,
            )

        signals  = np.zeros(n, dtype=int)
        buy_sigs = np.zeros(n, dtype=int)
        sell_sigs = np.zeros(n, dtype=int)
        reasons  = [""] * n

        for i in range(n):
            _buy_p  = 0.0 if _buy_hour_blocked[i]  else float(buy_probs[i])
            _sell_p = 0.0 if _sell_hour_blocked[i] else float(sell_probs[i])
            dec = self.step(_buy_p, _sell_p, float(scores[i]),
                            float(atr_pcts[i]), float(adxs[i]), regimes[i])
            signals[i]   = dec.final_signal
            buy_sigs[i]  = dec.buy_signal
            sell_sigs[i] = dec.sell_signal
            reasons[i]   = dec.reason

        out = df.copy()
        out["signal"]            = signals
        out["buy_signal"]        = buy_sigs
        out["sell_signal"]       = sell_sigs
        out["orchestrator_reason"] = reasons
        out["signal_score"]      = scores
        out["operational_signal"] = (
            pd.Series(signals).map({1: "BUY", -1: "SELL", 0: "HOLD"}).fillna("HOLD").values
        )
        return out

    def describe(self) -> str:
        """Human-readable summary of current config."""
        qf_note = ""
        if self.buy_cfg.quality_filter_enabled:
            qf_note = (f"  QF: prob≥{self.buy_cfg.quality_filter_prob_thr:.2f}"
                       f" atr≥{self.buy_cfg.quality_filter_atr_lo:.3f}"
                       f" adx≥{self.buy_cfg.quality_filter_adx_min:.0f}\n")
        side_note = ""
        if not self._allow_buy or not self._allow_sell:
            side_note = f"  SIDES: BUY={'ON' if self._allow_buy else 'OFF'}  SELL={'ON' if self._allow_sell else 'OFF'}\n"
        # Show BUY/SELL gates SEPARATELY (the union was misleading).
        tg_buy  = sorted(self.buy_cfg.forbidden_hours_utc or [])
        tg_sell = sorted(self.sell_cfg.forbidden_hours_utc or [])
        tg_dow  = sorted(set((self.buy_cfg.forbidden_days_of_week or []) + (self.sell_cfg.forbidden_days_of_week or [])))
        tg_note = ""
        if tg_buy or tg_sell or tg_dow:
            tg_note = (f"  TIME GATE: BUY_forbidden_h_utc={tg_buy}  SELL_forbidden_h_utc={tg_sell}"
                       + (f"  forbidden_dow={tg_dow}" if tg_dow else "")
                       + "\n")
        return (
            f"DualEngineOrchestrator\n"
            f"  BUY:  conf≥{self.buy_cfg.conf_buy:.2f}  score_mode={self.buy_cfg.score_mode}"
            f"  min_score≥{self.buy_cfg.min_lstm_score:.2f}  entry={self.buy_cfg.entry_mode}"
            f"  gap={self.buy_cfg.min_gap_bars}  [{self.buy_cfg.validation_trades}t PF={self.buy_cfg.validation_pf:.3f}]\n"
            f"{qf_note}"
            f"  SELL: conf≥{self.sell_cfg.conf_sell:.2f}  score_mode={self.sell_cfg.score_mode}"
            f"  min_score≥{self.sell_cfg.min_lstm_score:.2f}  entry={self.sell_cfg.entry_mode}"
            f"  gap={self.sell_cfg.min_gap_bars}  [{self.sell_cfg.validation_trades}t PF={self.sell_cfg.validation_pf:.3f}]\n"
            f"{side_note}"
            f"{tg_note}"
            f"  ORCH: mode={self.orch_cfg.mode}  conflict={self.orch_cfg.conflict_resolution}"
        )
