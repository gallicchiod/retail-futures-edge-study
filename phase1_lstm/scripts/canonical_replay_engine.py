"""
canonical_replay_engine.py
==========================
Single shared execution layer for frozen universe replay.

Used by:
  - scripts/elite_sweep_engine_v1.py  (sweep evaluation)
  - gold_live.py  _run_frozen_universe_replay  (simulator)

Guarantees:
  - Identical min_gap / TP / SL / time_stop / fee logic between sweep and simulator.
  - Deterministic given same universe + same BEST_CONFIG + same bars.
  - No LSTM inference, no candidates CSV reads/writes.

REPLAY_ENGINE_VERSION: bumped when execution logic changes.
Any change here invalidates previous sweep results — re-run the sweep.
"""
from __future__ import annotations

import hashlib
import io
import json
import zipfile
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import pandas as pd

REPLAY_ENGINE_VERSION: str = "1.1.0"  # 1.1.0 (2026-07-23): force_close_eod for session assets — invalidates prior non-gold sweeps

ROOT = Path(__file__).resolve().parent.parent

_BC_PATH = ROOT / "reports" / "elite" / "archive" / "v3" / "sweep_promoted" / "BEST_CONFIG.json"
_UNIVERSE_ROOT = ROOT / "storage" / "signal_universe"
_RUNS_ROOT = ROOT / "storage" / "runs"


def _runs_root(asset: str) -> Path:
    """Per-asset run namespace. Gold = storage/runs (identity, unchanged)."""
    return _RUNS_ROOT if asset == "gold" else ROOT / "storage" / f"runs_{asset}"


def _universe_root(asset: str) -> Path:
    """Per-asset signal-universe namespace. Gold = storage/signal_universe (identity, unchanged)."""
    return _UNIVERSE_ROOT if asset == "gold" else ROOT / "storage" / f"signal_universe_{asset}"


# ── BestConfig ────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class BestConfig:
    buy_min_prob:  float       = 0.0
    sell_min_prob: float       = 0.0
    buy_forb:      frozenset   = field(default_factory=frozenset)
    sell_forb:     frozenset   = field(default_factory=frozenset)
    config_id:     str         = "none"
    config_hash:   str         = "none"
    source_path:   str         = ""

    # Execution-parameter overrides — gold NEVER sets these (stays None), so
    # replay_month() loads gold's frozen execution config unmodified (identity).
    # Non-gold assets have no certified execution engine yet; the widened sweep
    # (elite_sweep_engine_v1.py --asset <non-gold>) searches these on top of the
    # asset's PROVISIONAL base config (see dual_engine_config.load_base_dual_engine_configs).
    sl_atr_mult:    Optional[float] = None
    tp_atr_mult:    Optional[float] = None
    time_stop_bars: Optional[int]   = None
    min_gap_bars:   Optional[int]   = None

    def passes(self, signal: int, prob: float, hour: int) -> bool:
        if signal == 1:
            return prob >= self.buy_min_prob and hour not in self.buy_forb
        elif signal == -1:
            return prob >= self.sell_min_prob and hour not in self.sell_forb
        return False

    def execution_overrides(self) -> dict:
        """Non-None execution fields, ready to merge onto a base config via dataclasses.replace()."""
        fields = {
            "sl_atr_mult": self.sl_atr_mult,
            "tp_atr_mult": self.tp_atr_mult,
            "time_stop_bars": self.time_stop_bars,
            "min_gap_bars": self.min_gap_bars,
        }
        return {k: v for k, v in fields.items() if v is not None}

    def as_dict(self) -> dict:
        d = {
            "buy_min_prob":  self.buy_min_prob,
            "sell_min_prob": self.sell_min_prob,
            "buy_forbidden_hours": sorted(self.buy_forb),
            "sell_forbidden_hours": sorted(self.sell_forb),
            "config_id": self.config_id,
            "config_hash": self.config_hash,
            "source_path": self.source_path,
        }
        d.update(self.execution_overrides())
        return d


def load_best_config(path: Path | None = None) -> BestConfig:
    """Load BEST_CONFIG.json from canonical path (or override path)."""
    p = Path(path) if path else _BC_PATH
    if not p.exists():
        return BestConfig(source_path=str(p))
    raw = json.loads(p.read_text())
    cfg = raw.get("config", {})
    return BestConfig(
        buy_min_prob  = float(cfg.get("buy_min_prob",  0.0)),
        sell_min_prob = float(cfg.get("sell_min_prob", 0.0)),
        buy_forb      = frozenset(int(h) for h in cfg.get("buy_forbidden_hours_extra",  [])),
        sell_forb     = frozenset(int(h) for h in cfg.get("sell_forbidden_hours_extra", [])),
        config_id     = str(raw.get("config_id",   "?")),
        config_hash   = str(raw.get("config_hash", raw.get("release_fingerprint", "?"))),
        source_path   = str(p),
    )


def make_best_config(
    buy_min_prob: float,
    sell_min_prob: float,
    buy_forb: frozenset,
    sell_forb: frozenset,
    sl_atr_mult: Optional[float] = None,
    tp_atr_mult: Optional[float] = None,
    time_stop_bars: Optional[int] = None,
    min_gap_bars: Optional[int] = None,
) -> BestConfig:
    """Build a BestConfig inline (for sweep grid evaluation).

    The execution-override kwargs default to None (gold's path never sets them,
    so the config_hash and replay behavior are byte-identical to before they existed).
    """
    cfg_dict = {
        "buy_min_prob":  buy_min_prob,
        "sell_min_prob": sell_min_prob,
        "buy_forb":      sorted(buy_forb),
        "sell_forb":     sorted(sell_forb),
    }
    exec_overrides = {
        "sl_atr_mult": sl_atr_mult, "tp_atr_mult": tp_atr_mult,
        "time_stop_bars": time_stop_bars, "min_gap_bars": min_gap_bars,
    }
    exec_overrides = {k: v for k, v in exec_overrides.items() if v is not None}
    if exec_overrides:
        cfg_dict["exec"] = exec_overrides
    cfg_str = json.dumps(cfg_dict, sort_keys=True)
    cfg_hash = hashlib.md5(cfg_str.encode()).hexdigest()[:16]
    cfg_id   = hashlib.md5(cfg_str.encode()).hexdigest()[:12]
    return BestConfig(
        buy_min_prob=buy_min_prob,
        sell_min_prob=sell_min_prob,
        buy_forb=buy_forb,
        sell_forb=sell_forb,
        config_id=cfg_id,
        config_hash=cfg_hash,
        source_path="inline",
        sl_atr_mult=sl_atr_mult,
        tp_atr_mult=tp_atr_mult,
        time_stop_bars=time_stop_bars,
        min_gap_bars=min_gap_bars,
    )


# ── Universe loading ──────────────────────────────────────────────────────────

@dataclass
class UniverseMonth:
    label:    str
    train_id: str
    signals:  pd.DataFrame    # columns: timestamp(UTC), signal, lstm_buy_prob, lstm_sell_prob, hour
    bars:     pd.DataFrame    # full OHLCV + use_atr
    universe_hash: str
    asset:    str = "gold"


def _compute_universe_hash(df: pd.DataFrame) -> str:
    sig_rows = df[df["signal"].astype(str).isin(["1", "-1"])].copy()
    sig_rows = sig_rows.sort_values("timestamp")
    key = "|".join(f"{r['timestamp']}:{r['signal']}" for _, r in sig_rows.iterrows())
    return hashlib.sha256(key.encode()).hexdigest()[:24]


def _load_bars(tid: str, asset: str = "gold") -> pd.DataFrame:
    bars_path = _runs_root(asset) / tid / "oos" / "gold_data_oos_upto_now.csv"
    if not bars_path.exists():
        # Try zip fallback
        zp = bars_path.with_suffix(".zip")
        if zp.exists():
            with zipfile.ZipFile(zp) as zf:
                inner = [n for n in zf.namelist() if n.endswith(".csv")]
                with zf.open(inner[0]) as f:
                    bars = pd.read_csv(io.BytesIO(f.read()), low_memory=False)
        else:
            raise FileNotFoundError(f"Bars not found: {bars_path}")
    else:
        bars = pd.read_csv(bars_path, low_memory=False)

    bars["timestamp"] = pd.to_datetime(bars["timestamp"], utc=True, errors="coerce")
    bars = bars.dropna(subset=["timestamp"]).reset_index(drop=True)

    if "use_atr" not in bars.columns:
        if "atr_pct" in bars.columns and "close" in bars.columns:
            bars["use_atr"] = (
                pd.to_numeric(bars["atr_pct"], errors="coerce").fillna(0.0) / 100.0
                * pd.to_numeric(bars["close"],  errors="coerce").fillna(0.0)
            )
        elif "atr" in bars.columns:
            bars["use_atr"] = pd.to_numeric(bars["atr"], errors="coerce").fillna(0.0)
        else:
            raise ValueError(f"Bars for {tid} missing ATR column (use_atr / atr_pct / atr)")

    return bars


def load_universe_month(label: str, tid: str, asset: str = "gold") -> UniverseMonth | None:
    """Load one month's universe CSV and its OHLCV bars. Returns None if missing."""
    csv_path = _universe_root(asset) / tid / "raw_signal_universe.csv"
    if not csv_path.exists():
        return None
    df = pd.read_csv(csv_path, low_memory=False)
    if df.empty or "signal" not in df.columns:
        return None

    df = df[df["signal"].astype(str).isin(["1", "-1"])].copy()
    if df.empty:
        return None

    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    df = df.dropna(subset=["timestamp"])
    df["hour"] = df["timestamp"].dt.hour
    df["signal"] = df["signal"].astype(float).astype(int)

    for col in ("lstm_buy_prob", "lstm_sell_prob"):
        if col not in df.columns:
            df[col] = 0.0
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

    universe_hash = _compute_universe_hash(df)

    try:
        bars = _load_bars(tid, asset=asset)
    except FileNotFoundError:
        return None

    return UniverseMonth(
        label=label,
        train_id=tid,
        signals=df.reset_index(drop=True),
        bars=bars,
        universe_hash=universe_hash,
        asset=asset,
    )


# ── Filter application ────────────────────────────────────────────────────────

def apply_best_config_filter(
    signals: pd.DataFrame,
    bc: BestConfig,
) -> pd.DataFrame:
    """Return only rows that pass the BestConfig gates (prob + hour)."""
    mask = signals.apply(
        lambda r: bc.passes(
            int(r["signal"]),
            float(r["lstm_buy_prob"] if r["signal"] == 1 else r["lstm_sell_prob"]),
            int(r["hour"]),
        ),
        axis=1,
    )
    return signals[mask].copy()


# ── Canonical replay ──────────────────────────────────────────────────────────

def replay_month(
    month: UniverseMonth,
    bc: BestConfig,
) -> "ReplayResult":
    """Apply BEST_CONFIG filter then run canonical replay for one month."""
    from algorithm.engine.canonical_replay import run_canonical_replay
    from algorithm.engine.dual_engine_config import load_base_dual_engine_configs

    filtered = apply_best_config_filter(month.signals, bc)
    n_signals = len(filtered)

    if filtered.empty:
        return ReplayResult(
            label=month.label, train_id=month.train_id,
            universe_hash=month.universe_hash,
            bc=bc, n_signals_raw=len(month.signals), n_signals_filt=0,
            trades=[],
        )

    # asset="gold" (bc has no execution overrides) is byte-identical to the old
    # unconditional load_frozen_dual_engine_configs() call. Non-gold assets load
    # their own PROVISIONAL base config and layer the sweep's execution overrides
    # on top (dataclasses.replace) — see BestConfig.execution_overrides().
    buy_cfg, sell_cfg = load_base_dual_engine_configs(month.asset)
    overrides = bc.execution_overrides()
    if overrides:
        buy_cfg = replace(buy_cfg, **overrides)
        sell_cfg = replace(sell_cfg, **overrides)

    # run_canonical_replay expects signals_df with no is_event pre-filter
    # because the universe already contains only event-level rows.
    # We pass the filtered df directly; the is_event filter inside
    # run_canonical_replay is a no-op here (no is_event column in universe).
    buy_trades, sell_trades = run_canonical_replay(
        month.bars, buy_cfg, sell_cfg, signals_df=filtered
    )
    all_trades = buy_trades + sell_trades

    return ReplayResult(
        label=month.label, train_id=month.train_id,
        universe_hash=month.universe_hash,
        bc=bc,
        n_signals_raw=len(month.signals),
        n_signals_filt=n_signals,
        trades=all_trades,
    )


# ── Result dataclass ──────────────────────────────────────────────────────────

@dataclass
class ReplayResult:
    label:          str
    train_id:       str
    universe_hash:  str
    bc:             BestConfig
    n_signals_raw:  int
    n_signals_filt: int
    trades:         list[dict[str, Any]]

    # Computed on access
    @property
    def n_trades(self) -> int:
        return len(self.trades)

    @property
    def net_pnls(self) -> list[float]:
        return [float(t["net_pnl"]) for t in self.trades]

    @property
    def total_net(self) -> float:
        return sum(self.net_pnls)

    @property
    def gross_win(self) -> float:
        return sum(p for p in self.net_pnls if p > 0)

    @property
    def gross_loss(self) -> float:
        return abs(sum(p for p in self.net_pnls if p < 0))

    @property
    def pf(self) -> float:
        gl = self.gross_loss
        return self.gross_win / gl if gl > 0 else (float("inf") if self.gross_win > 0 else 0.0)

    @property
    def win_rate(self) -> float:
        n = self.n_trades
        return sum(1 for p in self.net_pnls if p > 0) / n if n > 0 else 0.0

    @property
    def max_drawdown(self) -> float:
        eq = 0.0; peak = 0.0; dd = 0.0
        for p in self.net_pnls:
            eq += p; peak = max(peak, eq); dd = min(dd, eq - peak)
        return dd

    @property
    def positive(self) -> bool:
        return self.total_net > 0

    def trade_hash(self) -> str:
        """Deterministic hash of (entry_time, side, net_pnl) tuples."""
        key = "|".join(
            f"{t.get('entry_time','')}:{t.get('side','')}:{t.get('net_pnl',0.0):.8f}"
            for t in sorted(self.trades, key=lambda x: str(x.get("entry_time", "")))
        )
        return hashlib.sha256(key.encode()).hexdigest()[:24]

    def metrics(self) -> dict:
        return {
            "n_signals_raw":  self.n_signals_raw,
            "n_signals_filt": self.n_signals_filt,
            "n_trades":       self.n_trades,
            "total_net":      round(self.total_net, 6),
            "pf":             round(self.pf, 4) if self.pf < 1e9 else 9999.0,
            "win_rate":       round(self.win_rate, 4),
            "max_drawdown":   round(self.max_drawdown, 6),
            "positive":       self.positive,
        }


# ── Multi-month replay ────────────────────────────────────────────────────────

MONTHS_ORDERED: list[tuple[str, str]] = [
    ("OCT", "train_20251001_000000"),
    ("NOV", "train_20251101_000000"),
    ("DEC", "train_20251201_000000"),
    ("JAN", "train_20260101_000000"),
    ("FEB", "train_20260201_000000"),
    ("MAR", "train_20260301_000000"),
    ("APR", "train_20260401_000000"),
]


def _asset_months(asset: str) -> list[tuple[str, str]]:
    """Per-asset month list. Gold = the hardcoded certified 7-month list (identity).

    Non-gold: read from config/assets/<asset>.json's "sweep.months" — no silent
    fallback to gold's list (a new asset usually has one or a handful of runs,
    not gold's 7-month certified history).
    """
    if asset == "gold":
        return MONTHS_ORDERED
    cfg_path = ROOT / "config" / "assets" / f"{asset}.json"
    if not cfg_path.exists():
        raise FileNotFoundError(f"Missing asset config: {cfg_path}")
    cfg = json.loads(cfg_path.read_text())
    months = cfg.get("sweep", {}).get("months")
    if not months:
        raise ValueError(
            f"config/assets/{asset}.json has no 'sweep.months' — "
            "add [[label, train_id], ...] for the runs this asset should sweep over."
        )
    return [(str(l), str(t)) for l, t in months]


def load_all_months(
    months: list[tuple[str, str]] | None = None,
    asset: str = "gold",
) -> dict[str, UniverseMonth]:
    """Load all months that have a universe CSV + bars. Returns label→UniverseMonth."""
    result: dict[str, UniverseMonth] = {}
    for label, tid in (months or _asset_months(asset)):
        m = load_universe_month(label, tid, asset=asset)
        if m is not None:
            result[label] = m
    return result


def replay_all(
    loaded_months: dict[str, UniverseMonth],
    bc: BestConfig,
) -> dict[str, ReplayResult]:
    """Run canonical replay for all loaded months with given BestConfig."""
    return {label: replay_month(m, bc) for label, m in loaded_months.items()}


# ── Aggregate metrics (sweep gates) ──────────────────────────────────────────

@dataclass
class AggregateMetrics:
    results:         dict[str, ReplayResult]
    n_total_trades:  int
    n_months_data:   int
    n_months_pos:    int
    overall_pf:      float
    overall_net:     float
    worst_dd:        float
    trade_hash:      str    # deterministic hash of all trades across all months

    def passes_gates(
        self,
        min_pf: float,
        max_dd: float,
        min_months_pos_frac: float,
        min_total_trades: int,
        min_month_trades: int,
    ) -> bool:
        if self.n_total_trades < min_total_trades:
            return False
        if self.overall_pf < min_pf:
            return False
        if self.worst_dd < max_dd:
            return False
        if (self.n_months_pos / max(self.n_months_data, 1)) < min_months_pos_frac:
            return False
        for r in self.results.values():
            if 0 < r.n_trades < min_month_trades:
                return False
        return True


def compute_aggregate(results: dict[str, ReplayResult]) -> AggregateMetrics:
    """Aggregate per-month results into overall metrics."""
    all_pnls: list[float] = []
    for r in results.values():
        all_pnls.extend(r.net_pnls)

    gw = sum(p for p in all_pnls if p > 0)
    gl = abs(sum(p for p in all_pnls if p < 0))
    total_net = sum(all_pnls)
    pf = gw / gl if gl > 0 else (float("inf") if gw > 0 else 0.0)

    eq = 0.0; peak = 0.0; worst_dd = 0.0
    for p in all_pnls:
        eq += p; peak = max(peak, eq); worst_dd = min(worst_dd, eq - peak)

    months_with_data = [r for r in results.values() if r.n_trades > 0]
    months_pos       = [r for r in results.values() if r.positive]

    # Deterministic trade hash across all months (sorted by entry_time)
    all_trades_sorted = sorted(
        [t for r in results.values() for t in r.trades],
        key=lambda x: str(x.get("entry_time", "")),
    )
    hash_key = "|".join(
        f"{t.get('entry_time','')}:{t.get('side','')}:{t.get('net_pnl',0.0):.8f}"
        for t in all_trades_sorted
    )
    trade_hash = hashlib.sha256(hash_key.encode()).hexdigest()[:24]

    return AggregateMetrics(
        results=results,
        n_total_trades=len(all_pnls),
        n_months_data=len(months_with_data),
        n_months_pos=len(months_pos),
        overall_pf=round(pf, 4) if pf < 1e9 else 9999.0,
        overall_net=round(total_net, 6),
        worst_dd=round(worst_dd, 6),
        trade_hash=trade_hash,
    )


# ── Audit log ─────────────────────────────────────────────────────────────────

def build_audit_log(
    loaded_months: dict[str, UniverseMonth],
    bc: BestConfig,
    agg: AggregateMetrics,
    mode: str = "sweep",
) -> dict:
    """Build a structured audit log for this replay run."""
    return {
        "replay_engine_version": REPLAY_ENGINE_VERSION,
        "mode":                  mode,
        "generated_at":          datetime.now(timezone.utc).isoformat(),
        "best_config": {
            "config_id":   bc.config_id,
            "config_hash": bc.config_hash,
            "source_path": bc.source_path,
            "buy_min_prob":        bc.buy_min_prob,
            "sell_min_prob":       bc.sell_min_prob,
            "buy_forbidden_hours": sorted(bc.buy_forb),
            "sell_forbidden_hours":sorted(bc.sell_forb),
        },
        "universe": {
            label: {
                "train_id":      m.train_id,
                "universe_hash": m.universe_hash,
                "n_signals":     len(m.signals),
            }
            for label, m in loaded_months.items()
        },
        "aggregate": {
            "n_total_trades": agg.n_total_trades,
            "n_months_data":  agg.n_months_data,
            "n_months_pos":   agg.n_months_pos,
            "overall_pf":     agg.overall_pf,
            "overall_net":    agg.overall_net,
            "worst_dd":       agg.worst_dd,
            "trade_hash":     agg.trade_hash,
        },
        "per_month": {
            label: agg.results[label].metrics()
            for label in agg.results
        },
    }
