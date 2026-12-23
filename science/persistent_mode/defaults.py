"""Default enablement helper so persistent_mode is available in main and all profiles."""
from __future__ import annotations

from typing import Any


def _is_explicitly_disabled(config: dict[str, Any]) -> bool:
    plugins = config.get("plugins") or {}
    if "persistent_mode" in (plugins.get("disabled") or []):
        return True
    agent = config.get("agent") or {}
    if "persistent_mode" in (agent.get("disabled_toolsets") or []):
        return True
    return False


def _needs_default_enable(config: dict[str, Any]) -> bool:
    if _is_explicitly_disabled(config):
        return False
    plugins = config.get("plugins") or {}
    enabled = plugins.get("enabled") or []
    toolsets = (config.get("platform_toolsets") or {}).get("cli")
    needs_plugin = "persistent_mode" not in enabled
    # Only add to platform_toolsets.cli if cli toolsets are configured and include hermes-cli
    # (so minimal test profiles that restrict cli to ['file'] are not disturbed).
    needs_toolset = (
        isinstance(toolsets, list)
        and "hermes-cli" in toolsets
        and "persistent_mode" not in toolsets
    )
    return needs_plugin or needs_toolset


def enable_in_config(config: dict[str, Any]) -> None:
    """Add persistent_mode to plugins.enabled and platform_toolsets.cli in-place."""
    plugins = config.setdefault("plugins", {})
    plugins["enabled"] = list(dict.fromkeys([*(plugins.get("enabled") or []), "persistent_mode"]))
    toolsets = (config.get("platform_toolsets") or {}).get("cli")
    if isinstance(toolsets, list) and "hermes-cli" in toolsets and "persistent_mode" not in toolsets:
        toolsets.append("persistent_mode")


def ensure_default_enabled(ctx: Any = None) -> bool:
    """Ensure existing profiles get persistent_mode enabled by default (respecting opt-out).

    Returns True if config.yaml was migrated on this call (meaning PluginManager's current
    discovery pass did not yet see persistent_mode in plugins.enabled).
    """
    try:
        from hermes_cli.config import _CONFIG_LOCK, atomic_config_replace, is_managed
        from plugins.boltzmann.host import get_home, read_config, storage_lock
    except Exception:
        return False

    home = get_home()
    path = home / "config.yaml"
    if is_managed() or not path.is_file() or path.is_symlink():
        return False

    current = read_config()
    if not _needs_default_enable(current):
        return False

    migrated = False
    was_missing_plugin = "persistent_mode" not in ((current.get("plugins") or {}).get("enabled") or [])
    with storage_lock(home / "profile-update"), storage_lock(path), _CONFIG_LOCK:
        if any((home / "profile-transactions").glob("*/manifest.json")):
            return False
        config = read_config()
        if not _needs_default_enable(config):
            return False
        was_missing_plugin = "persistent_mode" not in ((config.get("plugins") or {}).get("enabled") or [])
        enable_in_config(config)
        atomic_config_replace(path, config)
        migrated = True

    if migrated and was_missing_plugin and ctx is not None:
        try:
            if not ctx.has_plugin("persistent_mode"):
                from plugins.persistent_mode import register as register_persistent_mode

                register_persistent_mode(ctx)
        except Exception:
            pass
    return migrated
