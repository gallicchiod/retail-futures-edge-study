#!/usr/bin/env python3
"""Unified policy engine selector.

`unified_policy_v1_0` is the only production engine.
Legacy engines remain importable only for historical compatibility and research
replays, but runtime resolution no longer selects them dynamically.
"""

from __future__ import annotations

import warnings
from typing import Any, Dict


PRODUCTION_ENGINE = "unified_policy_v1_0"
ENGINE_ALIASES = {"unified_policy_v2": PRODUCTION_ENGINE}
LEGACY_ENGINES = {"v3", "v4_event", "v4_pivot_event", "elite_policy"}
SUPPORTED_ENGINES = tuple([PRODUCTION_ENGINE, *ENGINE_ALIASES.keys(), *sorted(LEGACY_ENGINES)])


def resolve_unified_policy_engine(config: Dict[str, Any]) -> str:
    """Return the single production engine.

    Engine switching is no longer supported in runtime resolution: production,
    train, replay, and sweep entrypoints must all converge on the same stable
    policy implementation.
    """
    return PRODUCTION_ENGINE


def _validate_engine(engine: str) -> str:
    e = engine.strip().lower()
    if e in ENGINE_ALIASES:
        warnings.warn(
            (
                f"unified_policy_engine={engine!r} is deprecated. "
                f"Use {PRODUCTION_ENGINE!r} instead."
            ),
            DeprecationWarning,
            stacklevel=3,
        )
        return ENGINE_ALIASES[e]
    if e not in SUPPORTED_ENGINES:
        raise ValueError(
            f"Invalid unified_policy_engine={engine!r}. Supported: {list(SUPPORTED_ENGINES)}"
        )
    return e


def _warn_if_legacy_engine(engine: str) -> None:
    if engine in LEGACY_ENGINES:
        warnings.warn(
            (
                f"unified_policy_engine={engine!r} is deprecated and kept only for "
                f"legacy compatibility. Prefer {PRODUCTION_ENGINE!r}."
            ),
            DeprecationWarning,
            stacklevel=3,
        )


def get_policy_class(engine: str):
    """Get the policy class for the specified engine.
    
    Returns the class (not an instance) for the specified engine.
    """
    e = _validate_engine(engine)
    _warn_if_legacy_engine(e)
    
    if e == "v3":
        from algorithm.policy.unified_policy import UnifiedPolicy
        return UnifiedPolicy
    elif e == "v4_event":
        from algorithm.policy.unified_policy_v4_event import UnifiedPolicyV4Event
        return UnifiedPolicyV4Event
    elif e == "v4_pivot_event":
        from algorithm.policy.unified_policy_v4_pivot_event import UnifiedPolicyV4PivotEvent
        return UnifiedPolicyV4PivotEvent
    elif e == "unified_policy_v1_0":
        from algorithm.policy.unified_policy_v1_0 import UnifiedPolicyV1_0
        return UnifiedPolicyV1_0
    elif e == "elite_policy":
        from algorithm.policy.elite_policy import ElitePolicy
        return ElitePolicy
    else:
        raise ValueError(f"Unknown engine: {engine}")


def create_policy(engine: str, config: Dict[str, Any] = None):
    """Create a policy instance for the specified engine.
    
    Args:
        engine: Engine name. `unified_policy_v1_0` is the primary production path.
        config: Configuration dict. Structure depends on engine:
            - v3: UnifiedPolicyConfig dict
            - v4_event: UnifiedPolicyV4EventConfig dict
            - v4_pivot_event: {"signal_config": {...}, "execution_config": {...}}
            - unified_policy_v1_0: {"signal_config": {...}, "execution_config": {...}}
    
    Returns:
        Policy instance ready to call generate_signals()
    """
    e = _validate_engine(engine)
    _warn_if_legacy_engine(e)
    config = config or {}
    
    if e == "v3":
        from algorithm.policy.unified_policy import UnifiedPolicy, UnifiedPolicyConfig
        cfg = UnifiedPolicyConfig.from_dict(config) if config else UnifiedPolicyConfig()
        return UnifiedPolicy(cfg)
    
    elif e == "v4_event":
        from algorithm.policy.unified_policy_v4_event import UnifiedPolicyV4Event, UnifiedPolicyV4EventConfig
        cfg = UnifiedPolicyV4EventConfig.from_dict(config) if config else UnifiedPolicyV4EventConfig()
        return UnifiedPolicyV4Event(cfg)
    
    elif e == "v4_pivot_event":
        from algorithm.policy.unified_policy_v4_pivot_event import (
            UnifiedPolicyV4PivotEvent,
            V4PivotEventSignalConfig,
            V4PivotEventExecutionConfig,
        )
        signal_cfg = V4PivotEventSignalConfig.from_dict(config.get("signal_config", {}))
        exec_cfg = V4PivotEventExecutionConfig.from_dict(config.get("execution_config", {}))
        return UnifiedPolicyV4PivotEvent(signal_config=signal_cfg, execution_config=exec_cfg)

    elif e == "unified_policy_v1_0":
        from algorithm.policy.unified_policy_v1_0 import (
            UnifiedPolicyV1_0,
            UnifiedPolicyV1_0SignalConfig,
        )
        from algorithm.policy.unified_policy_v4_pivot_event import V4PivotEventExecutionConfig

        signal_cfg = UnifiedPolicyV1_0SignalConfig.from_dict(config.get("signal_config", {}))
        exec_cfg = V4PivotEventExecutionConfig.from_dict(config.get("execution_config", {}))
        return UnifiedPolicyV1_0(signal_config=signal_cfg, execution_config=exec_cfg)

    elif e == "elite_policy":
        from algorithm.policy.elite_policy import ElitePolicy, ElitePolicySignalConfig

        signal_cfg = ElitePolicySignalConfig.from_dict(
            config.get("policy_config") or config.get("signal_config") or {}
        )
        return ElitePolicy(signal_config=signal_cfg)
    
    else:
        raise ValueError(f"Unknown engine: {engine}")
