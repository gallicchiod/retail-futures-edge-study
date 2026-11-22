"""Asset-configuration layer for the unified multi-asset engine.

One engine, per-asset isolated config. See ``config/assets/<asset>.json`` for the
overlays and the plan/roadmap for the day/night sequence. The compiled core engine
is asset-agnostic by design; genericity is threaded here via config injection.
"""
from algorithm.assets.asset_config import (
    AssetConfigError,
    load_asset_config,
    apply_asset_overlay,
    install_asset_cost_from_config,
    require_derived,
)

__all__ = [
    "AssetConfigError",
    "load_asset_config",
    "apply_asset_overlay",
    "install_asset_cost_from_config",
    "require_derived",
]
