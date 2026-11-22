from __future__ import annotations

from dataclasses import asdict, dataclass
from math import isfinite
from typing import Any, Dict, Optional


OFFICIAL_SPREAD_PCT = 0.0164
OFFICIAL_SLIPPAGE_PCT = 0.01
OFFICIAL_COMMISSION_PCT = 0.0


def normalize_trade_side(direction: str) -> str:
    side = str(direction or "").strip().upper()
    if side in {"LONG", "BUY"}:
        return "BUY"
    if side in {"SHORT", "SELL"}:
        return "SELL"
    raise ValueError(f"Unsupported direction: {direction!r}")


def _validate_pct(value: float, label: str) -> float:
    pct = float(value)
    if not isfinite(pct) or pct < 0.0:
        raise ValueError(f"{label} must be a finite non-negative number, got {value!r}")
    return pct


def _validate_price(value: float, label: str) -> float:
    price = float(value)
    if not isfinite(price) or price <= 0.0:
        raise ValueError(f"{label} must be a finite positive number, got {value!r}")
    return price


@dataclass(frozen=True)
class CostModelConfig:
    spread_pct: float = OFFICIAL_SPREAD_PCT
    slippage_pct: float = OFFICIAL_SLIPPAGE_PCT
    commission_pct: float = OFFICIAL_COMMISSION_PCT

    def __post_init__(self) -> None:
        object.__setattr__(self, "spread_pct", _validate_pct(self.spread_pct, "spread_pct"))
        object.__setattr__(self, "slippage_pct", _validate_pct(self.slippage_pct, "slippage_pct"))
        object.__setattr__(self, "commission_pct", _validate_pct(self.commission_pct, "commission_pct"))

    @property
    def total_round_trip_pct(self) -> float:
        return float(self.spread_pct + self.slippage_pct + self.commission_pct)

    @property
    def per_side_spread_pct(self) -> float:
        return float(self.spread_pct / 2.0)

    @property
    def per_side_slippage_pct(self) -> float:
        return float(self.slippage_pct / 2.0)

    @property
    def per_side_commission_pct(self) -> float:
        return float(self.commission_pct / 2.0)

    @property
    def total_per_side_pct(self) -> float:
        return float(self.total_round_trip_pct / 2.0)

    def to_dict(self) -> Dict[str, float]:
        return {
            "spread_pct": float(self.spread_pct),
            "slippage_pct": float(self.slippage_pct),
            "commission_pct": float(self.commission_pct),
            "total_round_trip_pct": float(self.total_round_trip_pct),
            "total_per_side_pct": float(self.total_per_side_pct),
        }


@dataclass(frozen=True)
class CostLegBreakdown:
    raw_price: float
    effective_price: float
    spread_pct: float
    slippage_pct: float
    commission_pct: float
    total_cost_pct: float

    def to_dict(self) -> Dict[str, float]:
        return {
            "raw_price": float(self.raw_price),
            "effective_price": float(self.effective_price),
            "spread_pct": float(self.spread_pct),
            "slippage_pct": float(self.slippage_pct),
            "commission_pct": float(self.commission_pct),
            "total_cost_pct": float(self.total_cost_pct),
        }


@dataclass(frozen=True)
class TradeCostBreakdown:
    side: str
    entry: CostLegBreakdown
    exit: CostLegBreakdown
    gross_pnl_pct: float
    net_pnl_pct: float
    total_cost_pct: float

    def to_dict(self) -> Dict[str, Any]:
        payload = asdict(self)
        payload["side"] = self.side
        payload["gross_pnl_pct"] = float(self.gross_pnl_pct)
        payload["net_pnl_pct"] = float(self.net_pnl_pct)
        payload["total_cost_pct"] = float(self.total_cost_pct)
        return payload


def build_cost_model_config(
    *,
    cost_per_trade_pct: float = OFFICIAL_SPREAD_PCT,
    slippage_pct: float = OFFICIAL_SLIPPAGE_PCT,
    commission_pct: float = OFFICIAL_COMMISSION_PCT,
) -> CostModelConfig:
    return CostModelConfig(
        spread_pct=cost_per_trade_pct,
        slippage_pct=slippage_pct,
        commission_pct=commission_pct,
    )


def apply_entry_cost(
    entry_price: float,
    direction: str,
    *,
    config: Optional[CostModelConfig] = None,
) -> CostLegBreakdown:
    _validate_price(entry_price, "entry_price")
    normalize_trade_side(direction)
    cfg = config or CostModelConfig()
    return CostLegBreakdown(
        raw_price=float(entry_price),
        effective_price=float(entry_price),
        spread_pct=float(cfg.per_side_spread_pct),
        slippage_pct=float(cfg.per_side_slippage_pct),
        commission_pct=float(cfg.per_side_commission_pct),
        total_cost_pct=float(cfg.total_per_side_pct),
    )


def apply_exit_cost(
    exit_price: float,
    direction: str,
    *,
    config: Optional[CostModelConfig] = None,
) -> CostLegBreakdown:
    _validate_price(exit_price, "exit_price")
    normalize_trade_side(direction)
    cfg = config or CostModelConfig()
    return CostLegBreakdown(
        raw_price=float(exit_price),
        effective_price=float(exit_price),
        spread_pct=float(cfg.per_side_spread_pct),
        slippage_pct=float(cfg.per_side_slippage_pct),
        commission_pct=float(cfg.per_side_commission_pct),
        total_cost_pct=float(cfg.total_per_side_pct),
    )


def compute_trade_pnl_gross(entry_price: float, exit_price: float, direction: str) -> float:
    entry = _validate_price(entry_price, "entry_price")
    exit_ = _validate_price(exit_price, "exit_price")
    side = normalize_trade_side(direction)
    if side == "BUY":
        return float((exit_ - entry) / entry * 100.0)
    return float((entry - exit_) / entry * 100.0)


def compute_trade_pnl_net_from_gross(
    gross_pnl_pct: float,
    *,
    config: Optional[CostModelConfig] = None,
) -> float:
    gross = float(gross_pnl_pct)
    if not isfinite(gross):
        raise ValueError(f"gross_pnl_pct must be finite, got {gross_pnl_pct!r}")
    cfg = config or CostModelConfig()
    return float(gross - cfg.total_round_trip_pct)


def get_trade_cost_breakdown(
    entry_price: float,
    exit_price: float,
    direction: str,
    *,
    config: Optional[CostModelConfig] = None,
) -> TradeCostBreakdown:
    cfg = config or CostModelConfig()
    side = normalize_trade_side(direction)
    entry_cost = apply_entry_cost(entry_price, side, config=cfg)
    exit_cost = apply_exit_cost(exit_price, side, config=cfg)
    gross_pnl_pct = compute_trade_pnl_gross(entry_price, exit_price, side)
    net_pnl_pct = compute_trade_pnl_net_from_gross(gross_pnl_pct, config=cfg)
    return TradeCostBreakdown(
        side=side,
        entry=entry_cost,
        exit=exit_cost,
        gross_pnl_pct=float(gross_pnl_pct),
        net_pnl_pct=float(net_pnl_pct),
        total_cost_pct=float(entry_cost.total_cost_pct + exit_cost.total_cost_pct),
    )


def compute_trade_pnl_net(
    entry_price: float,
    exit_price: float,
    direction: str,
    *,
    config: Optional[CostModelConfig] = None,
) -> float:
    breakdown = get_trade_cost_breakdown(entry_price, exit_price, direction, config=config)
    return float(breakdown.net_pnl_pct)


def build_trade_cost_fields(
    entry_price: float,
    exit_price: float,
    direction: str,
    *,
    config: Optional[CostModelConfig] = None,
) -> Dict[str, float]:
    breakdown = get_trade_cost_breakdown(entry_price, exit_price, direction, config=config)
    return {
        "entry_price_raw": float(breakdown.entry.raw_price),
        "entry_price_effective": float(breakdown.entry.effective_price),
        "exit_price_raw": float(breakdown.exit.raw_price),
        "exit_price_effective": float(breakdown.exit.effective_price),
        "spread_entry_pct": float(breakdown.entry.spread_pct),
        "spread_exit_pct": float(breakdown.exit.spread_pct),
        "slippage_entry_pct": float(breakdown.entry.slippage_pct),
        "slippage_exit_pct": float(breakdown.exit.slippage_pct),
        "commission_entry_pct": float(breakdown.entry.commission_pct),
        "commission_exit_pct": float(breakdown.exit.commission_pct),
        "cost_entry_pct": float(breakdown.entry.total_cost_pct),
        "cost_exit_pct": float(breakdown.exit.total_cost_pct),
        "total_cost_pct": float(breakdown.total_cost_pct),
        "gross_pnl": float(breakdown.gross_pnl_pct),
        "net_pnl": float(breakdown.net_pnl_pct),
    }


def compute_trade_pnl_per_oz(
    open_price: float,
    close_price: float,
    side: str,
    cost_pct: float = 0.000264,
) -> tuple[float, float]:
    """Compute gross and net PnL in $/oz (Single Source of Truth).

    Args:
        open_price:  Trade entry price in $/oz.
        close_price: Trade exit price in $/oz.
        side:        "BUY" or "SELL".
        cost_pct:    Total round-trip cost as a decimal fraction (default=0.0264%).

    Returns:
        (gross_per_oz, net_per_oz) — both in $/oz.

    Validation:
        open=4742.11, close=4757.38, BUY → gross≈+15.27, net≈+14.02.
    """
    normalized_side = normalize_trade_side(side)
    if normalized_side == "BUY":
        gross = float(close_price) - float(open_price)
    else:
        gross = float(open_price) - float(close_price)
    cost = (float(open_price) + float(close_price)) * 0.5 * float(cost_pct)
    net = gross - cost
    return gross, net


def build_trade_cost_fields_from_gross(
    gross_pnl_pct: float,
    *,
    config: Optional[CostModelConfig] = None,
) -> Dict[str, float]:
    cfg = config or CostModelConfig()
    entry_cost_pct = float(cfg.total_per_side_pct)
    exit_cost_pct = float(cfg.total_per_side_pct)
    return {
        "spread_entry_pct": float(cfg.per_side_spread_pct),
        "spread_exit_pct": float(cfg.per_side_spread_pct),
        "slippage_entry_pct": float(cfg.per_side_slippage_pct),
        "slippage_exit_pct": float(cfg.per_side_slippage_pct),
        "commission_entry_pct": float(cfg.per_side_commission_pct),
        "commission_exit_pct": float(cfg.per_side_commission_pct),
        "cost_entry_pct": entry_cost_pct,
        "cost_exit_pct": exit_cost_pct,
        "total_cost_pct": float(cfg.total_round_trip_pct),
        "gross_pnl": float(gross_pnl_pct),
        "net_pnl": float(compute_trade_pnl_net_from_gross(gross_pnl_pct, config=cfg)),
    }
