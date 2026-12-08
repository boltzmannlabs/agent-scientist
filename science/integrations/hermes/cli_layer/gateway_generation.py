"""Report pending linked builds without restarting a verified gateway on attach."""

import json
import os
from pathlib import Path

import psutil


def _owned_build(build, selected, home):
    if build == selected:
        return True
    releases = home / 'runtime/releases'
    release = build.parent.parent
    has_marker = any(
        (release / name).is_file() and not (release / name).is_symlink()
        for name in ('.sci-release.json', '.agsci-release.json')
    )
    return (build.name in {'candidate', 'baseline'} and build.parent.name == 'builds'
            and release.parent == releases and has_marker)


def _blocked(detail):
    return 'incompatible', 'sci_runtime_generation', detail


def _pending(detail):
    return 'ready', 'sci_update_pending', f'Agent Scientist update pending. {detail}'


def published_generation(build):
    try:
        marker = json.loads((build / '.sci-runtime-generation.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    generation = marker.get('generation') if isinstance(marker, dict) else None
    return generation if isinstance(generation, str) and generation else None


def reconcile(home, control, *, deadline):
    """Return the native discovery verdict, or None when this owner can be used."""
    from hermes_cli.gateway_runtime_discovery import query_identify
    from hermes_cli.gateway_runtime_replace import _verified_owner
    from hermes_cli.gateway_runtime_service import remaining

    from plugins.boltzmann.host import managed_command, owns_home, state_root

    def timeout():
        return min(2.0, remaining(deadline))

    selected = Path(__file__).resolve().parents[1]
    root = state_root()
    cmd = managed_command(root) or 'sci'
    if not (owns_home(home) and owns_home(control)):
        return _blocked('The gateway belongs to a different Agent Scientist installation.')
    try:
        published = published_generation(selected)
        identity = query_identify(control, timeout=timeout())
        owner = _verified_owner(control, identity)
        if isinstance(owner, str):
            return _blocked('Could not verify the gateway owner for the Agent Scientist update.')
        pid, _ = owner
        env = psutil.Process(pid).environ()
        owner_root = env.get('HERMES_INSTALL_ROOT')
        owner_home = env.get('HERMES_HOME')
        if not owner_root or not owner_home or Path(owner_home).resolve() != control:
            return _blocked('Could not verify the gateway installation for the Agent Scientist update.')
        build = Path(owner_root).resolve()
        if not _owned_build(build, selected, root):
            return _blocked('The gateway belongs to a different Agent Scientist installation.')
        if identity.get('state') != 'ready':
            return None  # Preserve native restart-wait semantics for existing approvals.
        if published and build == selected and env.get('AGSCI_RUNTIME_GENERATION') == published:
            return None
        if not published or os.environ['AGSCI_RUNTIME_GENERATION'] != published:
            return _pending(f'Reopen {cmd} to pick up the new build.')
        if identity.get('supervisor') != 'none':
            return _pending('The gateway service must be updated to switch builds.')
        return _pending('Using the current gateway. The refreshed build takes effect on the next gateway start.')
    except TimeoutError:
        raise
    except (OSError, ValueError, psutil.Error):
        return _blocked(f'Could not check the running Agent Scientist build. Reopen {cmd} or check {cmd} gateway status.')
