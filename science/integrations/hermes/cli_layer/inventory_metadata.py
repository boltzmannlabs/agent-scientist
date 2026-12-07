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
    from .inventory_controls import cli_toolsets, configurable_toolsets, plugin_manifests, plugin_setup_requirements
    from plugins.boltzmann.host import get_home
    from hermes_cli.config import load_config_readonly
    from plugins.boltzmann.services import DEFAULTS
    from plugins.boltzmann.research_provider_defaults import DETAILS
    from hermes_cli.left_core_migration import legacy_plugin_keys
    from hermes_cli.relay_plugin_cutover import LEGACY_RELAY_PLUGIN_KEYS
    from agent.skill_utils import ESSENTIAL_SKILLS, get_disabled_skill_names, parse_config_string_list
    from agent.secret_scope import build_profile_secret_scope
    from toolsets import bundle_non_core_tools, get_toolset, resolve_toolset
    from tools.registry import registry
    from tools.skills_tool import _skill_catalog
    from tools.mcp_tool_common import mcp_server_enabled

    cfg, home = load_config_readonly(), get_home()
    agent = getattr(cli, 'agent', None)
    live = {t.get('function', {}).get('name') for t in getattr(agent, 'tools', []) or []}
    live.discard(None)
    selected = cli_toolsets(cfg)
    # SCI's interactive input dialogs are available even when saved scientific
    # toolsets exclude them. This is a display rule, not a config mutation.
    selected.add('clarify')
    excluded = parse_config_string_list((cfg.get('agent') or {}).get('disabled_toolsets'))
    selected_names = {name for group in selected for name in resolve_toolset(group)}
    for name in excluded:
        if name == 'clarify':
            continue
        spec = get_toolset(name) or {}
        removed = bundle_non_core_tools(name) if name.startswith('hermes-') or spec.get('posture') else resolve_toolset(name)
        selected_names.difference_update(removed)
    rows = []
    for name, (label, description) in configurable_toolsets().items():
        required = name == 'clarify'
        enabled = name in selected
        detail = f'{label}\n{description}'
        if required:
            detail += '\nSCI uses this toolset for its interactive prompts.'
        rows.append(Capability('toolset', name, enabled, detail=detail, required=required,
                               switch_enabled=None if required else enabled))
    for name in sorted(set(registry.get_all_tool_names()) | live):
        entry = registry.get_entry(name)
        current = name in live if agent and 'tool_search' not in live else (True if name in live else None)
        detail = ('Built-in interactive input dialogs. No setup required. Start a new conversation if this session predates the update.'
                  if name == 'clarify' else 'Deferred tools require discovery; dependencies and readiness not probed.')
        if name.startswith('boltzmann_'):
            detail += '\n' + authorization_summary()
        if entry and entry.toolset:
            detail += f'\nManaged by toolset: {entry.toolset}.'
        rows.append(Capability('tool', name, name in selected_names, current, detail))

    for name, value in cfg.get('mcp_servers', {}).items():
        if not isinstance(value, dict):
            continue
        names = {name, 'mcp-' + name}
        connection_enabled = mcp_server_enabled(value)
        enabled = connection_enabled and bool(names & selected)
        allowlist = value.get('tools', {})
        detail = 'Connection/authentication not probed. ' + (
            f"Explicit allowlist: {len(allowlist['include'])} entries." if 'include' in allowlist
            else 'No explicit allowlist; review permissions.')
        if connection_enabled and not enabled:
            detail += '\nThis connection is outside the current CLI toolset selection or is excluded by profile settings.'
        pending = enabled and name in getattr(cli, '_sci_deferred_mcp', ())
        rows.append(Capability('MCP', name, enabled, detail=detail, pending=pending,
                               switch_enabled=connection_enabled))

    plugins = cfg.get('plugins', {})
    manifests = plugin_manifests()
    secrets = build_profile_secret_scope(home)
    enabled_plugins = set(parse_config_string_list(plugins.get('enabled')))
    disabled_plugins = set(parse_config_string_list(plugins.get('disabled')))
    known = {alias for name, manifest in manifests.items()
             for alias in (name, name.rsplit('/', 1)[-1], manifest.name, *legacy_plugin_keys(name))}
    for name in sorted(set(manifests) | (enabled_plugins - known)):
        manifest = manifests.get(name)
        if manifest and (manifest.kind != 'standalone' or name in LEGACY_RELAY_PLUGIN_KEYS):
            continue
        aliases = {name, name.rsplit('/', 1)[-1], *legacy_plugin_keys(name)}
        if manifest:
            aliases.add(manifest.name)
        enabled = bool(aliases & enabled_plugins) and not aliases & disabled_plugins
        needs_setup = False
        detail = 'Plugin-wide permissions. Dependency and service availability are checked separately.'
        if manifest is None:
            detail = 'Configured plugin installation/manifest is missing; setup required.'
        else:
            missing, pending = plugin_setup_requirements(name, manifest, cfg, secrets)
            needs_setup = bool(missing or pending)
            if missing:
                detail += ' Missing credential/environment slots: ' + ', '.join(missing) + '.'
            if pending:
                detail += ' Review requested permissions: ' + ', '.join(pending) + '.'
        if name == 'boltzmann':
            from plugins.boltzmann.auth import available
            needs_setup = needs_setup or not available()
            detail = (authorization_summary() + '\nScientific inventory: /boltzmann_tools. '
                      'Inspect request schemas through tool discovery; this view does not test live execution.')
        visible = True if manifest and set(manifest.provides_tools) & live else None
        rows.append(Capability('plugin', name, enabled, visible, detail, installed=manifest is not None,
                               switch_enabled=enabled if manifest else None, needs_setup=needs_setup))

    disabled = get_disabled_skill_names('cli')
    for skill in _skill_catalog(skip_disabled=True):
        name = skill['load_name']
        if not name:
            continue
        identifiers = {name, skill['name']}
        required = bool(identifiers & ESSENTIAL_SKILLS)
        enabled = required or not bool(identifiers & disabled)
        detail = skill['description'] or "Saved skill instructions."
        rows.append(Capability('skill', name, enabled, detail=detail, required=required,
                               switch_enabled=None if required else enabled,
                               aliases=tuple(identifiers - {name})))
    for name in DEFAULTS:
        if name not in cfg.get('mcp_servers', {}):
            rows.append(Capability('default MCP', name, False,
                                   detail=' '.join(filter(None, (DETAILS.get(name),
                                       'Choose Set up connection to review permissions for this MCP.')))))
    return sorted(rows, key=lambda row: ('Tools' if row.kind in {'tool', 'toolset'} else row.kind,
                                         row.kind == 'tool', row.name))
