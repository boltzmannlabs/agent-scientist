"""Configuration resolution and clamping for the persistent_mode plugin."""
from __future__ import annotations

from dataclasses import dataclass
import os
from typing import Any


@dataclass(frozen=True)
class PersistentConfig:
    """Resolved runtime guardrails for persistent mode."""

    default_max_rounds: int = 50
    default_max_minutes: int = 120
    max_consecutive_errors: int = 3
    max_team_agents: int = 16
    max_parallel_agents: int = 4
    verify_timeout_seconds: int = 30
    wait_max_seconds: int = 300
    verify_output_max_chars: int = 4000


_HARD_CEILINGS = {
    "default_max_rounds": (1, 1000),
    "default_max_minutes": (1, 1440),
    "max_consecutive_errors": (1, 20),
    "max_team_agents": (1, 64),
    "max_parallel_agents": (1, 16),
    "verify_timeout_seconds": (1, 600),
    "wait_max_seconds": (1, 3600),
    "verify_output_max_chars": (256, 32000),
}

_ENV_MAP = {
    "default_max_rounds": ("SCI_PERSISTENT_MAX_ROUNDS", "OMP_PERSISTENT_MAX_ROUNDS"),
    "default_max_minutes": ("SCI_PERSISTENT_MAX_MINUTES", "OMP_PERSISTENT_MAX_MINUTES"),
    "max_consecutive_errors": ("SCI_PERSISTENT_MAX_ERRORS", "OMP_PERSISTENT_MAX_ERRORS"),
    "max_team_agents": ("SCI_PERSISTENT_MAX_TEAM_AGENTS", "OMP_PERSISTENT_MAX_TEAM_AGENTS"),
    "max_parallel_agents": ("SCI_PERSISTENT_MAX_PARALLEL_AGENTS", "OMP_PERSISTENT_MAX_PARALLEL_AGENTS"),
    "verify_timeout_seconds": ("SCI_PERSISTENT_VERIFY_TIMEOUT", "OMP_PERSISTENT_VERIFY_TIMEOUT"),
    "wait_max_seconds": ("SCI_PERSISTENT_WAIT_MAX_SECONDS", "OMP_PERSISTENT_WAIT_MAX_SECONDS"),
    "verify_output_max_chars": ("SCI_PERSISTENT_VERIFY_MAX_CHARS",),
}


def clamp_int(value: Any, *, default: int, minimum: int, maximum: int) -> int:
    """Parse *value* as an int and clamp it into [minimum, maximum]."""
    if value is None or isinstance(value, bool):
        return max(minimum, min(maximum, default))
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return max(minimum, min(maximum, default))
    return max(minimum, min(maximum, parsed))


def clamp_budget(requested: Any, *, default: int, ceiling: int, minimum: int = 1) -> int:
    """Clamp a model- or user-supplied budget to [minimum, ceiling]."""
    effective_ceiling = max(minimum, ceiling)
    effective_default = max(minimum, min(effective_ceiling, default))
    if requested is None or isinstance(requested, bool):
        return effective_default
    try:
        parsed = int(requested)
    except (TypeError, ValueError):
        return effective_default
    return max(minimum, min(effective_ceiling, parsed))


def resolve_config(ctx: Any = None) -> PersistentConfig:
    """Resolve persistent_mode settings: defaults -> plugin config -> env vars."""
    base = PersistentConfig()
    values: dict[str, int] = {}
    for field_name, (lo, hi) in _HARD_CEILINGS.items():
        val: Any = getattr(base, field_name)
        if ctx is not None and hasattr(ctx, "get_config"):
            try:
                cfg_val = ctx.get_config(field_name, None)
                if cfg_val is not None:
                    val = cfg_val
            except Exception:
                pass
        for env_key in _ENV_MAP.get(field_name, ()):
            env_val = os.environ.get(env_key, "").strip()
            if env_val:
                val = env_val
                break
        values[field_name] = clamp_int(val, default=getattr(base, field_name), minimum=lo, maximum=hi)
    return PersistentConfig(**values)
