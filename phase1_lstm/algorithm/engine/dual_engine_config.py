"""
dual_engine_config.py
=====================
Production config dataclasses for the Dual Engine Architecture (BUY/SELL separation).

Each side has an independent signal-selection config + a shared replay/execution config.
The OrchestratorConfig decides conflict resolution when both sides fire simultaneously.

Usage:
    from algorithm.engine.dual_engine_config import (
        BuyProductionConfig,
        SellProductionConfig,
        OrchestratorConfig,
        RunManifest,
        load_buy_config,
        load_sell_config,
        load_orchestrator_config,
        load_manifest,
    )

    cfg = load_buy_config(run_dir)
    cfg.conf_buy  # 0.50
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

# ── File names written under storage/runs/<train_id>/ ─────────────────────────
BUY_CONFIG_FILENAME = "buy_config.json"
SELL_CONFIG_FILENAME = "sell_config.json"
ORCHESTRATOR_CONFIG_FILENAME = "orchestrator_config.json"
MANIFEST_FILENAME = "manifest.json"

# ── Global production config paths ────────────────────────────────────────────
_CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"
BUY_ELITE_FROZEN_PATH = _CONFIG_DIR / "archive" / "buy_elite_frozen.json"
SELL_ELITE_FROZEN_PATH = _CONFIG_DIR / "archive" / "sell_elite_frozen.json"

# Per-asset PROVISIONAL base configs (non-gold only) — never the certified gold
# frozen files above. See load_base_dual_engine_configs().
_DUAL_ENGINE_BASE_DIR = _CONFIG_DIR / "assets" / "dual_engine_base"

# Backward-compatible aliases kept for older callers.
BUY_BEST_PRODUCTION_PATH = BUY_ELITE_FROZEN_PATH
SELL_BEST_PRODUCTION_PATH = SELL_ELITE_FROZEN_PATH


# ══════════════════════════════════════════════════════════════════════════════
# BUY side
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class BuyProductionConfig:
    """Production configuration for the BUY side of the Dual Engine.

    Signal selection + execution parameters. All fields match the `_replay`
    function in run_elite_short_preservation_and_buy_recovery.py.
    """

    # --- signal selection ---
    conf_buy: float = 0.50
    min_lstm_score: float = 0.0
    score_mode: str = "none"        # "none" | "real" | "auto" | "proxy"

    # --- execution / replay ---
    entry_mode: str = "delay_window"   # "delay_window" | "immediate"
    min_gap_bars: int = 60
    sl_atr_mult: float = 1.25
    tp_atr_mult: float = 2.50
    time_stop_bars: int = 240
    cost_pct: float = 0.0264  # round-trip cost: 0.0164% spread + 0.01% slippage
    # Per-UTC-hour cost instead of the flat cost_pct. Gold lascia False e resta
    # byte-identico; un asset con curva misurata (config/assets/<asset>.json
    # cost_model) la accende e canonical_replay usa cost_for_hour().
    hourly_cost: bool = False
    min_duration_bars: int = 0  # minimum hold: delay SL/TS for first N bars (TP always allowed)
    # Session-only assets (e.g. SPY RTH): force-close open positions at the last bar of
    # the entry's trading session. Without this the replay holds through the overnight
    # gap with optimistic threshold fills (audit 2026-07-23: +8.9pp SL-fill overstatement
    # on SP500). Gold (continuous session) never sets it → False → byte-identical.
    force_close_eod: bool = False
    quality_filter_enabled: bool = False
    quality_filter_prob_thr: float = 0.0   # e.g. 0.60 — flat prob gate (non-regime)
    quality_filter_atr_lo: float = 0.0     # e.g. 0.02 — min atr_pct at signal bar
    quality_filter_adx_min: float = 0.0    # e.g. 12 — min ADX at signal bar
    # V5.1: regime-aware overrides (when regime_aware=True, per-regime thresholds
    # override the flat thresholds above; fallback used if regime unknown)
    quality_filter_regime_aware: bool = False
    quality_filter_regime_configs: Dict[str, Dict[str, float]] = field(default_factory=dict)

    # --- time gate (UTC hours to block, e.g. [10, 16, 19, 20]) ---
    forbidden_hours_utc: list = field(default_factory=list)
    forbidden_days_of_week: list = field(default_factory=list)

    # --- metadata (set at sweep time) ---
    version: str = "1.0"
    sweep_validated: bool = False
    validation_trades: int = 0
    validation_pf: float = 0.0
    validation_net_pct: float = 0.0
    validation_months_pass: int = 0

    def to_dict(self) -> Dict[str, Any]:
        d = {
            "engine": "buy",
            "version": self.version,
            "signal": {
                "conf_buy": self.conf_buy,
                "min_lstm_score": self.min_lstm_score,
                "score_mode": self.score_mode,
            },
            "replay": {
                "entry_mode": self.entry_mode,
                "min_gap_bars": self.min_gap_bars,
                "sl_atr_mult": self.sl_atr_mult,
                "tp_atr_mult": self.tp_atr_mult,
                "time_stop_bars": self.time_stop_bars,
                "cost_pct": self.cost_pct,
                "min_duration_bars": self.min_duration_bars,
            },
            "validation": {
                "sweep_validated": self.sweep_validated,
                "total_trades": self.validation_trades,
                "pf": self.validation_pf,
                "net_pct": self.validation_net_pct,
                "months_pass": f"{self.validation_months_pass}/4",
            },
            "quality_filter": {
                "enabled": self.quality_filter_enabled,
                "prob_thr": self.quality_filter_prob_thr,
                "atr_lo": self.quality_filter_atr_lo,
                "adx_min": self.quality_filter_adx_min,
                "regime_aware": self.quality_filter_regime_aware,
                **({k: v for k, v in self.quality_filter_regime_configs.items()}
                   if self.quality_filter_regime_aware else {}),
            },
        }
        if self.forbidden_hours_utc or self.forbidden_days_of_week:
            d["time_gate"] = {}
            if self.forbidden_hours_utc:
                d["time_gate"]["forbidden_hours_utc"] = list(self.forbidden_hours_utc)
            if self.forbidden_days_of_week:
                d["time_gate"]["forbidden_days_of_week"] = list(self.forbidden_days_of_week)
        return d

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BuyProductionConfig":
        sig = data.get("signal", {})
        rep = data.get("replay", {})
        val = data.get("validation", {})
        qf  = data.get("quality_filter", {})
        tg  = data.get("time_gate", {})
        months_pass_raw = val.get("months_pass", "0/4")
        months_pass = int(str(months_pass_raw).split("/")[0]) if "/" in str(months_pass_raw) else int(months_pass_raw or 0)
        return cls(
            version=str(data.get("version", "1.0")),
            conf_buy=float(sig.get("conf_buy", 0.50)),
            min_lstm_score=float(sig.get("min_lstm_score", 0.0)),
            score_mode=str(sig.get("score_mode", "none")),
            entry_mode=str(rep.get("entry_mode", "delay_window")),
            min_gap_bars=int(rep.get("min_gap_bars", 60)),
            sl_atr_mult=float(rep.get("sl_atr_mult", 1.25)),
            tp_atr_mult=float(rep.get("tp_atr_mult", 2.50)),
            time_stop_bars=int(rep.get("time_stop_bars", 240)),
            cost_pct=float(rep.get("cost_pct", 0.0264)),
            hourly_cost=bool(rep.get("hourly_cost", False)),
            min_duration_bars=int(rep.get("min_duration_bars", 0)),
            force_close_eod=bool(rep.get("force_close_eod", False)),
            sweep_validated=bool(val.get("sweep_validated", False)),
            validation_trades=int(val.get("total_trades", 0)),
            validation_pf=float(val.get("pf", 0.0)),
            validation_net_pct=float(val.get("net_pct", 0.0)),
            validation_months_pass=months_pass,
            quality_filter_enabled=bool(qf.get("enabled", False)),
            quality_filter_prob_thr=float(qf.get("prob_thr", 0.0)),
            quality_filter_atr_lo=float(qf.get("atr_lo", 0.0)),
            quality_filter_adx_min=float(qf.get("adx_min", 0.0)),
            quality_filter_regime_aware=bool(qf.get("regime_aware", False)),
            quality_filter_regime_configs={
                k: {sk: float(sv) for sk, sv in v.items()}
                for k, v in qf.items()
                if isinstance(v, dict)
            },
            forbidden_hours_utc=[int(h) for h in tg.get("forbidden_hours_utc", [])],
            forbidden_days_of_week=[int(d) for d in tg.get("forbidden_days_of_week", [])],
        )

    @classmethod
    def load(cls, path: Path) -> "BuyProductionConfig":
        with open(path) as f:
            return cls.from_dict(json.load(f))


# ══════════════════════════════════════════════════════════════════════════════
# SELL side
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class SellProductionConfig:
    """Production configuration for the SELL side of the Dual Engine."""

    # --- signal selection ---
    conf_sell: float = 0.65
    min_lstm_score: float = 0.38
    score_mode: str = "real"        # "none" | "real" | "auto" | "proxy"
    min_volatility_regime: float = 0.0  # 0=all, 1=MID+HIGH only, 2=HIGH only
    sell_mid_vol_adx_min: float = 0.0   # >0: allow MID_VOL SELL only when ADX >= this threshold

    # --- execution / replay ---
    entry_mode: str = "sell_delay_window"   # "sell_delay_window" | "immediate"
    min_gap_bars: int = 60
    sl_atr_mult: float = 1.25
    tp_atr_mult: float = 2.50
    time_stop_bars: int = 240
    cost_pct: float = 0.0264  # round-trip cost: 0.0164% spread + 0.01% slippage
    # Per-UTC-hour cost instead of the flat cost_pct. Gold lascia False e resta
    # byte-identico; un asset con curva misurata (config/assets/<asset>.json
    # cost_model) la accende e canonical_replay usa cost_for_hour().
    hourly_cost: bool = False
    min_duration_bars: int = 0  # minimum hold: delay SL/TS for first N bars (TP always allowed)
    # Session-only assets: force-close at the last bar of the entry's session (see
    # BuyProductionConfig.force_close_eod). Gold never sets it → False → byte-identical.
    force_close_eod: bool = False

    # --- time gate (UTC hours to block, e.g. [10, 16, 19, 20]) ---
    forbidden_hours_utc: list = field(default_factory=list)
    forbidden_days_of_week: list = field(default_factory=list)

    # --- metadata ---
    version: str = "1.0"
    sweep_validated: bool = False
    validation_trades: int = 0
    validation_pf: float = 0.0
    validation_net_pct: float = 0.0
    validation_months_pass: int = 0

    def to_dict(self) -> Dict[str, Any]:
        d = {
            "engine": "sell",
            "version": self.version,
            "signal": {
                "conf_sell": self.conf_sell,
                "min_lstm_score": self.min_lstm_score,
                "score_mode": self.score_mode,
                "min_volatility_regime": self.min_volatility_regime,
                "sell_mid_vol_adx_min": self.sell_mid_vol_adx_min,
            },
            "replay": {
                "entry_mode": self.entry_mode,
                "min_gap_bars": self.min_gap_bars,
                "sl_atr_mult": self.sl_atr_mult,
                "tp_atr_mult": self.tp_atr_mult,
                "time_stop_bars": self.time_stop_bars,
                "cost_pct": self.cost_pct,
                "min_duration_bars": self.min_duration_bars,
            },
            "validation": {
                "sweep_validated": self.sweep_validated,
                "total_trades": self.validation_trades,
                "pf": self.validation_pf,
                "net_pct": self.validation_net_pct,
                "months_pass": f"{self.validation_months_pass}/4",
            },
        }
        if self.forbidden_hours_utc or self.forbidden_days_of_week:
            d["time_gate"] = {}
            if self.forbidden_hours_utc:
                d["time_gate"]["forbidden_hours_utc"] = list(self.forbidden_hours_utc)
            if self.forbidden_days_of_week:
                d["time_gate"]["forbidden_days_of_week"] = list(self.forbidden_days_of_week)
        return d

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SellProductionConfig":
        sig = data.get("signal", {})
        rep = data.get("replay", {})
        val = data.get("validation", {})
        tg  = data.get("time_gate", {})
        months_pass_raw = val.get("months_pass", "0/4")
        months_pass = int(str(months_pass_raw).split("/")[0]) if "/" in str(months_pass_raw) else int(months_pass_raw or 0)
        return cls(
            version=str(data.get("version", "1.0")),
            conf_sell=float(sig.get("conf_sell", 0.65)),
            min_lstm_score=float(sig.get("min_lstm_score", 0.38)),
            score_mode=str(sig.get("score_mode", "real")),
            min_volatility_regime=float(sig.get("min_volatility_regime", 0.0)),
            sell_mid_vol_adx_min=float(sig.get("sell_mid_vol_adx_min", 0.0)),
            entry_mode=str(rep.get("entry_mode", "sell_delay_window")),
            min_gap_bars=int(rep.get("min_gap_bars", 60)),
            sl_atr_mult=float(rep.get("sl_atr_mult", 1.25)),
            tp_atr_mult=float(rep.get("tp_atr_mult", 2.50)),
            time_stop_bars=int(rep.get("time_stop_bars", 240)),
            cost_pct=float(rep.get("cost_pct", 0.0264)),
            hourly_cost=bool(rep.get("hourly_cost", False)),
            min_duration_bars=int(rep.get("min_duration_bars", 0)),
            force_close_eod=bool(rep.get("force_close_eod", False)),
            sweep_validated=bool(val.get("sweep_validated", False)),
            validation_trades=int(val.get("total_trades", 0)),
            validation_pf=float(val.get("pf", 0.0)),
            validation_net_pct=float(val.get("net_pct", 0.0)),
            validation_months_pass=months_pass,
            forbidden_hours_utc=[int(h) for h in tg.get("forbidden_hours_utc", [])],
            forbidden_days_of_week=[int(d) for d in tg.get("forbidden_days_of_week", [])],
        )

    @classmethod
    def load(cls, path: Path) -> "SellProductionConfig":
        with open(path) as f:
            return cls.from_dict(json.load(f))


# ══════════════════════════════════════════════════════════════════════════════
# Orchestrator
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class OrchestratorConfig:
    """Configuration for the DualEngineOrchestrator.

    Determines how to handle simultaneous BUY and SELL signals.
    """

    version: str = "1.0"

    # How to handle BUY+SELL conflict: "isolation" | "priority_sell" | "priority_buy"
    mode: str = "isolation"

    # When mode="isolation": never allow simultaneous BUY+SELL positions
    # When mode="priority_*": one side takes priority over the other
    conflict_resolution: str = "sell_wins"  # "sell_wins" | "buy_wins" | "skip_both"

    # Maximum concurrent positions (1 = single direction only)
    max_concurrent_positions: int = 1

    # Minimum bars after one side exits before the other can enter
    side_switch_cooldown_bars: int = 0

    # Side enable gates — set allow_sell=False to run BUY-only mode
    allow_buy: bool = True
    allow_sell: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "mode": self.mode,
            "conflict_resolution": self.conflict_resolution,
            "max_concurrent_positions": self.max_concurrent_positions,
            "side_switch_cooldown_bars": self.side_switch_cooldown_bars,
            "allow_buy": self.allow_buy,
            "allow_sell": self.allow_sell,
        }

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "OrchestratorConfig":
        if not isinstance(data, dict):
            return cls()
        return cls(
            version=str(data.get("version", "1.0")),
            mode=str(data.get("mode", "isolation")),
            conflict_resolution=str(data.get("conflict_resolution", "sell_wins")),
            max_concurrent_positions=int(data.get("max_concurrent_positions", 1)),
            side_switch_cooldown_bars=int(data.get("side_switch_cooldown_bars", 0)),
            allow_buy=bool(data.get("allow_buy", True)),
            allow_sell=bool(data.get("allow_sell", True)),
        )

    @classmethod
    def load(cls, path: Path) -> "OrchestratorConfig":
        with open(path) as f:
            return cls.from_dict(json.load(f))


def load_frozen_dual_engine_configs() -> tuple[BuyProductionConfig, SellProductionConfig]:
    """Load the single official frozen BUY/SELL configs.

    Raises:
        FileNotFoundError: if one of the frozen config files is missing.
    """
    if not BUY_ELITE_FROZEN_PATH.exists():
        raise FileNotFoundError(f"Frozen BUY config not found: {BUY_ELITE_FROZEN_PATH}")
    if not SELL_ELITE_FROZEN_PATH.exists():
        raise FileNotFoundError(f"Frozen SELL config not found: {SELL_ELITE_FROZEN_PATH}")
    return (
        BuyProductionConfig.load(BUY_ELITE_FROZEN_PATH),
        SellProductionConfig.load(SELL_ELITE_FROZEN_PATH),
    )


def load_base_dual_engine_configs(asset: str = "gold") -> tuple[BuyProductionConfig, SellProductionConfig]:
    """Load the BUY/SELL base config an asset's sweep runs execution search on top of.

    Gold: the certified frozen configs (identity, unchanged — asset="gold" is a
    no-op alias for load_frozen_dual_engine_configs()).

    Non-gold: a PROVISIONAL per-asset base under config/assets/dual_engine_base/
    (never the gold-certified files above). These hold the signal-selection
    fields the sweep does NOT search (conf_buy/conf_sell, score_mode, cost_pct,
    quality filters) plus placeholder execution fields (sl/tp/time_stop/gap)
    that a widened sweep is expected to override per candidate. Missing file is
    a hard error — no silent fallback to gold's numbers.
    """
    if asset == "gold":
        return load_frozen_dual_engine_configs()
    buy_path = _DUAL_ENGINE_BASE_DIR / f"{asset}_buy.json"
    sell_path = _DUAL_ENGINE_BASE_DIR / f"{asset}_sell.json"
    if not buy_path.exists():
        raise FileNotFoundError(f"Missing base BUY config for asset '{asset}': {buy_path}")
    if not sell_path.exists():
        raise FileNotFoundError(f"Missing base SELL config for asset '{asset}': {sell_path}")
    return (
        BuyProductionConfig.load(buy_path),
        SellProductionConfig.load(sell_path),
    )


# ══════════════════════════════════════════════════════════════════════════════
# Run Manifest
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class RunManifest:
    """Manifest for a training run, describing its production artifacts.

    Written as manifest.json to storage/runs/<train_id>/.
    """

    train_id: str = ""
    oos_month: str = ""
    version: str = "1.0"
    created_at: str = ""
    buy_config: str = BUY_CONFIG_FILENAME
    sell_config: str = SELL_CONFIG_FILENAME
    orchestrator_config: str = ORCHESTRATOR_CONFIG_FILENAME
    buy_validated: bool = False
    sell_validated: bool = False
    buy_pf: float = 0.0
    sell_pf: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "train_id": self.train_id,
            "oos_month": self.oos_month,
            "version": self.version,
            "created_at": self.created_at or datetime.now(timezone.utc).isoformat(),
            "artifacts": {
                "buy_config": self.buy_config,
                "sell_config": self.sell_config,
                "orchestrator_config": self.orchestrator_config,
            },
            "validation": {
                "buy_validated": self.buy_validated,
                "sell_validated": self.sell_validated,
                "buy_pf": self.buy_pf,
                "sell_pf": self.sell_pf,
            },
        }

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).isoformat()
        with open(path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RunManifest":
        art = data.get("artifacts", {})
        val = data.get("validation", {})
        return cls(
            train_id=str(data.get("train_id", "")),
            oos_month=str(data.get("oos_month", "")),
            version=str(data.get("version", "1.0")),
            created_at=str(data.get("created_at", "")),
            buy_config=str(art.get("buy_config", BUY_CONFIG_FILENAME)),
            sell_config=str(art.get("sell_config", SELL_CONFIG_FILENAME)),
            orchestrator_config=str(art.get("orchestrator_config", ORCHESTRATOR_CONFIG_FILENAME)),
            buy_validated=bool(val.get("buy_validated", False)),
            sell_validated=bool(val.get("sell_validated", False)),
            buy_pf=float(val.get("buy_pf", 0.0)),
            sell_pf=float(val.get("sell_pf", 0.0)),
        )

    @classmethod
    def load(cls, path: Path) -> "RunManifest":
        with open(path) as f:
            return cls.from_dict(json.load(f))


# ══════════════════════════════════════════════════════════════════════════════
# Convenience loaders (from run directory)
# ══════════════════════════════════════════════════════════════════════════════

def load_buy_config(run_dir: Path) -> BuyProductionConfig:
    """Load buy_config.json from a run directory.

    Production dual-engine runs are expected to be fully materialized; missing
    configs are a hard error so callers cannot silently fall back to dataclass
    defaults that diverge from the frozen policy.
    """
    p = run_dir / BUY_CONFIG_FILENAME
    if not p.exists():
        raise FileNotFoundError(f"Missing BUY config in run dir: {p}")
    return BuyProductionConfig.load(p)


def load_sell_config(run_dir: Path) -> SellProductionConfig:
    """Load sell_config.json from a run directory.

    Production dual-engine runs are expected to be fully materialized; missing
    configs are a hard error so callers cannot silently fall back to dataclass
    defaults that diverge from the frozen policy.
    """
    p = run_dir / SELL_CONFIG_FILENAME
    if not p.exists():
        raise FileNotFoundError(f"Missing SELL config in run dir: {p}")
    return SellProductionConfig.load(p)


def load_orchestrator_config(run_dir: Path) -> OrchestratorConfig:
    """Load orchestrator_config.json from a run directory.

    Production dual-engine runs are expected to carry an explicit orchestrator
    snapshot. Missing configs must fail fast instead of implicitly changing the
    conflict-resolution policy via defaults.
    """
    p = run_dir / ORCHESTRATOR_CONFIG_FILENAME
    if not p.exists():
        raise FileNotFoundError(f"Missing orchestrator config in run dir: {p}")
    return OrchestratorConfig.load(p)


def load_manifest(run_dir: Path) -> Optional[RunManifest]:
    """Load manifest.json from a run directory. Returns None if missing."""
    p = run_dir / MANIFEST_FILENAME
    if not p.exists():
        return None
    return RunManifest.load(p)
