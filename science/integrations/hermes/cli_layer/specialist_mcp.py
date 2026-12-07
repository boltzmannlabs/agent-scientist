"""Select exact specialist grants from the owning profile's MCP catalog."""

from dataclasses import dataclass, replace

from science_layer.selection import select_science_items


@dataclass(frozen=True)
class ProfileMCP:
    name: str
    tools: dict[str, str]
    detail: str = ''


def _connection_tools(name, config, visible, descriptions):
    from tools.mcp_schema_cache import config_fingerprint, get_cached_entry, tools_from_cache_entry
    from tools.mcp_tool_registration import _make_tool_filter
    from tools.mcp_tool_schema import mcp_prefixed_tool_name

    filters = config.get('tools') or {}
    include, exclude = (filters.get(key) for key in ('include', 'exclude'))
    if isinstance(include, str):
        include = [include]
    if isinstance(exclude, str):
        exclude = [exclude]
    has_allowlist = isinstance(include, (list, tuple, set))
    allows = _make_tool_filter(name, config)
    cached = get_cached_entry(name, config_fingerprint(config))
    tools = {}
    for row in tools_from_cache_entry(cached or {}):
        raw = row.get('name') if isinstance(row, dict) else None
        if isinstance(raw, str) and raw and allows(raw):
            wire = mcp_prefixed_tool_name(name, raw)
            tools[wire] = descriptions.get(wire) or str(row.get('description') or f'Tool from {name}')

    if has_allowlist:
        # The profile setup wizard saves the reviewed raw names in tools.include.
        # A pattern alone supplies no evidence of any specific server tool.
        for raw in include:
            if isinstance(raw, str) and raw and not any(char in raw for char in '*?['):
                wire = mcp_prefixed_tool_name(name, raw)
                if cached is None or wire in visible:
                    tools.setdefault(wire, descriptions.get(wire) or f'Tool from {name}')
    else:
        excluded = [str(raw) for raw in exclude] if isinstance(exclude, (list, tuple, set)) else []
        # A wire name may be normalized or shortened. Use raw schema names to
        # evaluate exclusion patterns instead of guessing how to reverse it.
        if not any(any(char in raw for char in '*?[') for raw in excluded):
            denied = {mcp_prefixed_tool_name(name, raw) for raw in excluded}
            for wire in visible - denied:
                tools.setdefault(wire, descriptions.get(wire) or f'Tool from {name}')
    return tools


def profile_connections(cli, available_tools=None):
    from agent.skill_utils import parse_config_string_list
    from hermes_cli.config import load_config_readonly
    from hermes_cli.gateway_tools_notify import gateway_store
    from plugins.boltzmann.specialists.runtime import BLOCKED
    from tools.mcp_tool_common import mcp_server_enabled

    config = load_config_readonly()
    configured = {name: entry for name, entry in (config.get('mcp_servers') or {}).items()
                  if isinstance(entry, dict)}
    if not configured:
        return ()

    store = gateway_store(cli)
    if store is not None:
        # The terminal process does not own the gateway's tool registry.
        info = store.connection.state(cli.session_id).info
        grouped = info.get('tools') or {}
        statuses = info.get('mcp_servers') or []
    else:
        from tools.mcp_tool_discovery import get_mcp_status
        from tools.registry import registry

        grouped = {f'mcp-{name}': registry.get_tool_names_for_toolset(f'mcp-{name}') for name in configured}
        statuses = get_mcp_status(configured)
    status_by_name = {row['name']: row for row in statuses}
    disabled = set(parse_config_string_list(config.get('agent', {}).get('disabled_toolsets')))
    deferred = getattr(cli, '_sci_deferred_mcp', ())
    result = []
    for name, entry in sorted(configured.items()):
        group = f'mcp-{name}'
        status = status_by_name.get(name, {})
        detail = ''
        tools = {}
        if not mcp_server_enabled(entry) or {name, group} & disabled or status.get('disabled'):
            detail = 'Disabled in this profile.'
        elif status.get('needs_auth'):
            detail = 'Authentication required. Sign in to this connection in the owning profile.'
        elif status.get('status') == 'failed':
            detail = 'MCP discovery failed. Check the connection and its credentials in this profile.'
        else:
            visible = set(grouped.get(group, ()))
            catalog = _connection_tools(name, entry, visible, available_tools or {})
            tools = {tool: catalog[tool] for tool in sorted(catalog.keys() - BLOCKED)}
            if not tools:
                detail = 'No assignable tools. Review this connection’s tool access in the profile.'
            elif name in deferred or not tools.keys() <= visible:
                detail = 'Uses saved profile permissions. Connection checked when used.'
        result.append(ProfileMCP(name, tools, detail))
    return tuple(result)


def select_connections(ui, item, connections):
    if not connections:
        ui.show('MCPs: this profile has no configured connections. Use /add_mcp to add one.')
        return item

    private = set(item.private_tools)
    groups, labels = {}, {}
    for connection in connections:
        options = {tool: description for tool, description in connection.tools.items() if tool not in private}
        if options:
            groups[connection.name] = options
            detail = connection.detail or 'Uses this profile’s connection.'
            labels[connection.name] = f'{len(options)} tools · {detail}'
        else:
            detail = connection.detail if not connection.tools else 'Tool names already used by private MCP access.'
            ui.show(f'MCP {connection.name} — {detail}')
    if not groups:
        return item

    managed = {name for group in groups.values() for name in group}
    selected = set(item.tools)
    revised = select_science_items(ui, 'MCPs / existing profile connections', labels,
                                   selected=sorted(selected & managed), groups=groups)
    return replace(item, tools=tuple(sorted((selected - managed) | set(revised))))


def review_mcp_grants(item, connections):
    from hermes_cli.config import read_user_config_raw
    from plugins.boltzmann.specialists.extensions import extension_home
    from tools.mcp_tool_schema import mcp_prefixed_tool_name

    private = {name for name in item.private_tools if name.startswith('mcp__')}
    profile = {name for name in item.tools if name.startswith('mcp__')} - private

    def summarize(selected, groups):
        groups = dict(groups)
        identified = {tool for tools in groups.values() for tool in tools}
        if remaining := selected - identified:
            groups['Unavailable or unlisted'] = remaining
        return ' | '.join(f'{name} ({len(tools & selected)}) · {", ".join(sorted(tools & selected))}'
                          for name, tools in groups.items() if tools & selected) or 'none'

    private_groups = {}
    if private and (home := extension_home(item)) is not None:
        try:
            servers = read_user_config_raw(home / 'config.yaml').get('mcp_servers', {})
            private_groups = {server: {mcp_prefixed_tool_name(server, name) for name in (cfg.get('tools') or {}).get('include', [])}
                              for server, cfg in servers.items() if isinstance(cfg, dict)}
        except (OSError, ValueError):
            pass  # The review can still show the exact saved grant names.
    return (f'Profile MCPs: {summarize(profile, ((row.name, set(row.tools)) for row in connections))}\n'
            f'Private MCPs: {summarize(private, private_groups.items())}')
