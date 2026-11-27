"""Read native profile metadata without discovering tools or contacting services."""

from pathlib import Path


def profile_label():
    from plugins.boltzmann import profiles
    return next((row['name'] for row in profiles.list_profiles() if row['active']), 'main')


def list_profiles(ui):
    from hermes_cli.config import read_user_config_raw
    from plugins.boltzmann import profiles
    choices = {}
    for row in profiles.list_profiles():
        marker = ' [active]' if row['active'] else ''
        try:
            cfg = read_user_config_raw(Path(row['path']) / 'config.yaml')
            tools = cfg.get('platform_toolsets', {}).get('cli')
            backend = cfg.get('terminal', {}).get('backend', 'local')
            summary = f"{backend}; capabilities: {', '.join(tools) if isinstance(tools, list) else 'profile defaults'}"
        except (OSError, ValueError):
            summary = 'configuration needs attention'
        choices[f"{row['name']}{marker} — {summary}"] = row['name']
    from .skill_add import Cancelled
    try:
        selected = ui.choose('Profiles · Choose a workspace to open', [*choices, 'Cancel'])
    except (Cancelled, KeyboardInterrupt, EOFError):
        return None
    return choices.get(selected)


def inventory(cli):
    from .inventory_capabilities import Capability
    from .inventory_catalog import authorization_summary
    from plugins.boltzmann.host import get_home
    from hermes_cli.config import load_config_readonly
    from plugins.boltzmann.services import DEFAULTS
    from hermes_cli.plugins_discovery import collect_directory_manifests, resolve_manifest_winners
    from hermes_cli.toolset_validation import parse_platform_toolsets_value
    from agent.skill_utils import iter_skill_index_files, get_disabled_skill_names, parse_config_string_list, parse_frontmatter
    from agent.secret_scope import build_profile_secret_scope
    from toolsets import resolve_toolset, get_toolset, bundle_non_core_tools
    from tools.registry import registry
    from tools.mcp_tool_common import mcp_server_enabled

    cfg, home = load_config_readonly(), get_home()
    agent = getattr(cli, 'agent', None)
    live = {t.get('function', {}).get('name') for t in getattr(agent, 'tools', []) or []}
    live.discard(None)
    saved = parse_platform_toolsets_value(cfg.get('platform_toolsets', {}).get('cli'))
    # tools_config's UI resolver can start plugin discovery. The inventory reads
    # the saved selection and already loaded registry, without activating code.
    selected = set(saved if saved is not None else (getattr(cli, 'enabled_toolsets', None) or ['hermes-cli']))
    excluded = parse_config_string_list(cfg.get('agent', {}).get('disabled_toolsets', []))
    # SCI's interactive input dialogs are available even when saved scientific
    # toolsets exclude them. This is a display rule, not a config mutation.
    selected.add('clarify')
    excluded = [name for name in excluded if name != 'clarify']
    selected_names = set()
    for name in selected:
        selected_names.update(resolve_toolset(name))
    for name in excluded:
        spec = get_toolset(name) or {}
        removed = bundle_non_core_tools(name) if name.startswith('hermes-') or spec.get('posture') else resolve_toolset(name)
        selected_names.difference_update(removed)
    rows = []
    for name in sorted(set(registry.get_all_tool_names()) | live):
        entry = registry.get_entry(name)
        current = name in live if agent and 'tool_search' not in live else (True if name in live else None)
        detail = ('Built-in interactive input dialogs. No setup required. Start a new conversation if this session predates the update.'
                  if name == 'clarify' else 'Deferred tools require discovery; dependencies and readiness not probed.')
        if name.startswith('boltzmann_'):
            detail += '\n' + authorization_summary()
        rows.append(Capability('tool', name, name in selected_names, current, detail))

    for name, value in cfg.get('mcp_servers', {}).items():
        if not isinstance(value, dict):
            continue
        names = {name, 'mcp-' + name}
        enabled = mcp_server_enabled(value) and not names.intersection(excluded) and bool(names & selected)
        allowlist = value.get('tools', {})
        detail = 'Connection/authentication not probed. ' + (
            f"Explicit allowlist: {len(allowlist['include'])} entries." if 'include' in allowlist
            else 'No explicit allowlist; review permissions.')
        pending = name in getattr(cli, '_sci_deferred_mcp', ())
        rows.append(Capability('MCP', name, enabled, detail=detail, pending=pending))

    plugins = cfg.get('plugins', {})
    manifests = resolve_manifest_winners(collect_directory_manifests())
    secrets = build_profile_secret_scope(home)
    for name in sorted(set(manifests) | set(plugins.get('enabled', []))):
        manifest = manifests.get(name)
        enabled = (name in plugins.get('enabled', []) and name not in plugins.get('disabled', []) and name not in excluded)
        kind, detail = 'plugin', 'Plugin-wide permissions; dependencies/authentication not verified.'
        if manifest is None:
            detail = 'Configured plugin installation/manifest is missing; setup required.'
        elif manifest.kind != 'standalone':
            enabled, kind = None, 'provider'
            detail = 'Category-managed integration; consult its provider/backend configuration.'
        else:
            required = [item if isinstance(item, str) else item.get('name', '') for item in manifest.requires_env]
            missing = [key for key in required if key and not secrets.get(key)]
            if missing:
                detail += ' Missing credential/environment slots: ' + ', '.join(missing) + '.'
        if name == 'boltzmann':
            detail = (authorization_summary() + '\nScientific inventory: /boltzmann_tools. '
                      'Inspect request schemas through tool discovery; this view does not test live execution.')
        visible = True if manifest and set(manifest.provides_tools) & live else None
        rows.append(Capability(kind, name, enabled, visible, detail, installed=manifest is not None))

    disabled = get_disabled_skill_names('cli')
    for path in iter_skill_index_files(home / 'skills', 'SKILL.md'):
        name = path.parent.relative_to(home / 'skills').as_posix()
        metadata, _ = parse_frontmatter(path.read_text(encoding='utf-8-sig'))
        identifiers = {name, path.parent.name, str(metadata.get('name') or path.parent.name)}
        rows.append(Capability('skill', name, not identifiers & disabled,
                               detail="Saved instructions; this conversation's cached skill index is not refreshed."))
    for name in DEFAULTS:
        if name not in cfg.get('mcp_servers', {}):
            rows.append(Capability('default MCP', name, False,
                                   detail='Choose Set up missing defaults to review setup and permissions.'))
    return sorted(rows, key=lambda row: (row.kind, row.name))
