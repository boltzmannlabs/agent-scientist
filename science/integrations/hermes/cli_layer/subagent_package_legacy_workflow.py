"""Retire the Main-side workflow that earlier Agent Scientist versions activated for a package.

A package's plugin dependency may carry ``owner_workflow: true``, a request to hosts that give Main
a workflow over the specialist. Earlier versions honoured it: they copied the plugin into the owning
profile as well, enabled it there, bound it to the specialist
(``plugins.entries.<plugin>.settings.workflow_specialist_name``) and added its toolset to Main's.
The specialist is the entry point now and answers with its full result, so nothing may steer Main to
that workflow or offer its tools.

Only a plugin entry that carries the binding is touched: a plugin the user configured on their own
never has it. Such a plugin was installed with no Python dependencies of its own (its tools run in
the specialist's isolated backend), so nothing in the profile's environment depends on it and the
plugin sets are written directly, like the other saved-profile repair.

The plugin's copy is removed only when the package installer pinned it, and the specialist's own
private copy is not touched. A profile that is loading its plugins cannot remove the directory yet:
the plugin manager still has it on its list and would report a failed load. Its entry module is
emptied instead, which loads as a plugin without tools, and the directory goes on a later load.
"""
import logging
from pathlib import Path

BOUND_SETTING = "workflow_specialist_name"
RETIRED_SETTING = "main_workflow_retired"  # value: the specialist the plugin was bound to
ACTIVATED_SETTINGS = ("enabled", "backend_python")  # what the activation wrote besides the binding
logger = logging.getLogger(__name__)


def _entries(config):
    plugins = config.get("plugins") if isinstance(config, dict) else None
    entries = plugins.get("entries") if isinstance(plugins, dict) else None
    return entries if isinstance(entries, dict) else {}


def _settings(config, key):
    entry = _entries(config).get(key)
    settings = entry.get("settings") if isinstance(entry, dict) else None
    return settings if isinstance(settings, dict) else {}


def _carrying(config, setting):
    """Plugins whose entry carries *setting*, in configuration order."""
    return [key for key, entry in _entries(config).items()
            if isinstance(entry, dict) and isinstance(entry.get("settings"), dict) and entry["settings"].get(setting)]


def bound(config):
    """Plugins that an earlier activation bound to a specialist."""
    return [key for key in _carrying(config, BOUND_SETTING) if isinstance(_settings(config, key)[BOUND_SETTING], str)]


def _kept(config):
    """Plugins whose copy was left for a later load."""
    return _carrying(config, RETIRED_SETTING)


def _drop_entry_if_empty(config, key):
    entry = _entries(config)[key]
    if not entry["settings"]:
        del entry["settings"]
    if not entry:
        del config["plugins"]["entries"][key]


def _unbind(config, key):
    """Unbind and disable one plugin and drop it from Main's tools; return the specialist it was
    bound to. The other settings the activation wrote stay until the retirement is finished: the
    plugin manager still checks them for a copy it is loading."""
    plugins = config.setdefault("plugins", {})
    name = _settings(config, key)[BOUND_SETTING]
    if isinstance(plugins.get("enabled"), list):
        plugins["enabled"] = [member for member in plugins["enabled"] if member != key]
    if not isinstance(plugins.get("disabled"), list):
        plugins["disabled"] = []
    if key not in plugins["disabled"]:
        plugins["disabled"].append(key)
    del _settings(config, key)[BOUND_SETTING]
    cli = config.setdefault("platform_toolsets", {}).setdefault("cli", [])
    if key in cli:
        cli.remove(key)
    return name


def _forget(config, key):
    """Drop the settings the activation wrote; the entry goes when nothing else is in it."""
    for setting in ACTIVATED_SETTINGS:
        _settings(config, key).pop(setting, None)
    _drop_entry_if_empty(config, key)


def _unmark(config, key):
    """Finish a retirement whose copy was kept for a later load; True when there was one."""
    if RETIRED_SETTING not in _settings(config, key):
        return False
    del _settings(config, key)[RETIRED_SETTING]
    _forget(config, key)
    return True


def _pinned_copy(pc, key):
    """The copy the package installer pinned into this profile, or None for any other directory."""
    directory = pc._plugins_dir()
    target = directory / key
    if directory.is_symlink() or target.is_symlink() or not target.is_dir():
        return None
    record = pc._read_install_metadata().get(key, {})
    return target if record.get("pinned") is True and isinstance(record.get("revision"), str) else None


def _remove_copy(key):
    """Remove the pinned copy, if there is one."""
    from hermes_cli import plugins_cmd as pc

    target = _pinned_copy(pc, key)
    if target is not None:
        from hermes_cli.plugins_cmd_remove import _remove_plugin_core

        _remove_plugin_core(target)


def _keep_for_this_load(key):
    """Empty the entry module of the pinned copy so that this load gets a plugin without tools.
    True when there is no copy to keep for a later load."""
    from hermes_cli import plugins_cmd as pc

    target = _pinned_copy(pc, key)
    if target is None:
        return True
    module = target / "__init__.py"
    if module.is_symlink():
        raise ValueError("Plugin entry module must not be a symbolic link.")
    if module.is_file():
        module.write_bytes(b"")
    return False


def retire(ui=None, *, loading=False):
    """Retire those plugins in the profile in scope; return ``(plugin, specialist)`` pairs.

    ``loading`` is set while the profile loads its plugins: a pinned copy is then kept for a later
    load, as the module docstring explains, and that later load removes it. Each plugin is handled
    on its own, so one that fails does not hold back the rest: what could not be undone stays and is
    reported in the log. Nothing here runs a workflow."""
    from hermes_cli.config import (
        _CONFIG_LOCK,
        atomic_config_replace,
        is_managed,
        read_user_config_raw,
    )
    from plugins.boltzmann.host import get_home, storage_lock

    home = Path(get_home())
    path = home / "config.yaml"
    if is_managed() or not path.is_file() or path.is_symlink():
        return []
    config = read_user_config_raw(path)
    if not bound(config) and not _kept(config):
        return []
    show = getattr(ui, "show", None)
    retired = []
    # The same locks as the other saved-profile repair: one writer per profile and per config file.
    with storage_lock(home / "profile-update"), storage_lock(path), _CONFIG_LOCK:
        config = read_user_config_raw(path)
        for key in dict.fromkeys([*bound(config), *_kept(config)]):
            name = None
            try:
                kept = False
                if key in bound(config):
                    name = _unbind(config, key)
                    # The marker keeps the specialist's name for whoever finishes the retirement.
                    kept = loading and not _keep_for_this_load(key)
                    if kept:
                        _entries(config).setdefault(key, {}).setdefault("settings", {})[RETIRED_SETTING] = name
                    if not kept:
                        _forget(config, key)
                    atomic_config_replace(path, config)
                else:  # a copy that an earlier load kept for this one
                    name = _settings(config, key)[RETIRED_SETTING]
                if not kept:
                    _remove_copy(key)
                    config = read_user_config_raw(path)
                    if _unmark(config, key):
                        atomic_config_replace(path, config)
            except Exception as exc:  # a stale binding must not stop a profile from starting
                logger.warning("Main workflow plugin %s was not retired: %s: %s", key, type(exc).__name__, exc)
                continue
            if name is not None:
                logger.info("Retired Main workflow plugin %s that was bound to %s", key, name)
                retired.append((key, str(name)))
    for key, name in retired:
        if show is not None:
            show(f"Earlier Agent Scientist versions gave Main a workflow over {name} through plugin {key}. "
                 "The specialist answers with its full result itself, so that workflow is retired: unbound, "
                 "disabled and removed from Main's tools.")
    return retired


def retire_on_load():
    """`retire()` when a profile loads its plugins: a failure is logged and never raised, so the
    profile starts either way and the binding is tried again on the next load."""
    try:
        return retire(loading=True)
    except Exception as exc:
        logger.warning("Main workflows left by an earlier installation were not retired: %s: %s", type(exc).__name__, exc)
        return []
