"""Installed workflows that Main runs over a saved specialist's subject.

A catalog package may bring a plugin that gives Main a workflow over one of its specialists
(its manifest dependency carries ``owner_workflow``). That specialist is a worker of the
workflow: it returns an interim result that only the workflow can decode and merge, so handing
a request to it on its own loses the work and skips the steps that run beside it. Activating
such a package records the binding as ``plugins.entries.<plugin>.settings.workflow_specialist_name``.

The engine asks, per profile, which toolsets stay out of tool search. Answering it from here
keeps a workflow's tools in Main's direct tool list in every process, whichever profile it serves.
"""
import threading

_cached = [None, {}]  # (config path, modified time, size) -> bindings, so a per-turn read costs one stat
_lock = threading.Lock()


def _bindings(config):
    plugins = config.get('plugins') if isinstance(config, dict) else None
    if not isinstance(plugins, dict):
        return {}
    enabled, disabled = plugins.get('enabled'), plugins.get('disabled')
    enabled = set(enabled) if isinstance(enabled, (list, tuple, set, frozenset)) else set()
    disabled = set(disabled) if isinstance(disabled, (list, tuple, set, frozenset)) else set()
    found = {}
    for key, entry in (plugins.get('entries') or {}).items():
        settings = entry.get('settings') if isinstance(entry, dict) else None
        name = settings.get('workflow_specialist_name') if isinstance(settings, dict) else None
        if isinstance(name, str) and name and key in enabled and key not in disabled:
            found[name] = key
    return found


def bindings(config=None):
    """Saved specialist name -> workflow plugin, for the workflow plugins active in scope."""
    if config is not None:
        return _bindings(config)
    from ..host import get_home, read_config
    path = get_home() / 'config.yaml'
    try:
        status = path.stat()
    except OSError:
        return _bindings(read_config())
    signature = (str(path), status.st_mtime_ns, status.st_size)
    with _lock:
        if _cached[0] == signature:
            return _cached[1]
    found = _bindings(read_config())
    with _lock:
        _cached[0], _cached[1] = signature, found
    return found


def toolsets(config=None):
    """Toolsets of the workflow plugins active in scope."""
    return tuple(sorted(set(bindings(config).values())))


def register():
    """Start answering the engine's direct-toolset question from the profile in scope.

    An assembly whose patch step has not run yet has no extension point to offer; a workflow
    then stays behind tool search exactly as before, and nothing else changes."""
    try:
        from tools.tool_search import add_direct_toolset_source
    except ImportError:
        return False
    add_direct_toolset_source(toolsets)
    return True
