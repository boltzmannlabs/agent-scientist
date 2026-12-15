"""The toolsets saved specialists use privately stay out of tool search.

A package's plugin is installed into its specialist's private home and enabled only there. Those
tools are the specialist's own, not a catalog to search: behind the search bridge a specialist
spends its first turns finding them and has to nest every call's arguments one level deeper, which
the default model gets wrong on large payloads (measured on route-proposer: it wrote its final
validation call as text in the bridge's format, so its routes stayed unverified).

The engine asks, per profile, which toolsets stay out of tool search (patch 0093). The question is
asked in two places. For the owning profile the answer comes from its saved specialists; while a
specialist's own capabilities are in scope (its private home is the profile in scope, which is
where the engine classifies its tools) the answer comes from that private home. Only toolsets the
owning profile does not have enabled itself are named, so Main's own tool list is exactly as before.
"""
import threading
from pathlib import Path

_homes = {}          # profile home -> (specialists directory signature, private config paths)
_enabled = {}        # config path -> ((modified time, size), toolsets enabled there, or None)
_lock = threading.Lock()


def _toolsets(path):
    """Toolsets enabled in one profile's config, or None when it names none; read again when it changes."""
    from hermes_cli.config import read_user_config_raw

    try:
        status = path.stat()
    except OSError:
        return frozenset()
    signature = (status.st_mtime_ns, status.st_size)
    with _lock:
        cached = _enabled.get(path)
    if cached is not None and cached[0] == signature:
        return cached[1]
    config = read_user_config_raw(path)
    enabled = config.get('platform_toolsets', {}).get('cli') if isinstance(config, dict) else None
    found = frozenset(name for name in enabled if isinstance(name, str)) if isinstance(enabled, list) else None
    with _lock:
        _enabled[path] = (signature, found)
    return found


def _homes_in_scope():
    """The owning profile and, when the profile in scope is one, the private home of a specialist."""
    from hermes_constants import get_hermes_home

    home = Path(get_hermes_home())
    if home.parent.name == 'subagent-data':
        return home.parent.parent, home
    return home, None


def toolsets():
    """Toolsets that enabled saved specialists in scope have in their private homes and the owning
    profile has not enabled itself."""
    from .extensions import extension_home
    from .store import definition_dir, inventory

    owner, private = _homes_in_scope()
    own = _toolsets(owner / 'config.yaml')
    if own is None:  # nothing to tell a private toolset from: leave every tool where it is
        return ()
    if private is not None:
        return tuple(sorted((_toolsets(private / 'config.yaml') or frozenset()) - own))
    try:
        status = definition_dir().stat()
    except (OSError, ValueError):
        return ()
    signature = (status.st_mtime_ns, status.st_size)
    with _lock:
        cached = _homes.get(str(owner))
    if cached is None or cached[0] != signature:
        paths = []
        try:
            items = inventory()[0]
        except (OSError, ValueError):
            return ()
        for item in items.values():
            if item.enabled and not item.needs_review and item.private_tools and item.extension_id:
                try:
                    private = extension_home(item)
                except ValueError:
                    continue
                if private is not None:
                    paths.append(private / 'config.yaml')
        with _lock:
            _homes[str(owner)] = cached = (signature, paths)
    found = set()
    for path in cached[1]:
        found |= _toolsets(path) or frozenset()
    return tuple(sorted(found - own))


def register():
    """Start answering the engine's direct-toolset question from the profile in scope.

    An assembly whose patch step has not run yet has no extension point to offer; a specialist's
    tools then sit behind tool search exactly as before, and nothing else changes."""
    try:
        from tools.tool_search import add_direct_toolset_source
    except ImportError:
        return False
    add_direct_toolset_source(toolsets)
    return True
