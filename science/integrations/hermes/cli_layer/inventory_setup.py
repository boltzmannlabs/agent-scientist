"""Explicit setup from the inventory reuses the existing native MCP review flow."""

from copy import deepcopy
import json

from .side_session import busy as side_busy


def set_connection_enabled(cli, ui, name, enabled):
    """Change only the saved server switch, keeping credentials and allowances."""
    if (getattr(cli, '_agent_running', False) or side_busy(cli)
            or getattr(cli, '_science_running_worker', None)):
        ui.show('Finish the running work before changing MCP connections.')
        return False
    from plugins.boltzmann.host import update_config

    def save(config):
        server = config.get('mcp_servers', {}).get(name)
        if not isinstance(server, dict):
            raise LookupError('The connection is no longer configured.')
        server['enabled'] = enabled

    try:
        update_config(save)
    except LookupError:
        ui.show(f'{name} is no longer configured in this profile.')
        return False
    state = 'Enabled' if enabled else 'Disabled'
    ui.show(f'{state} {name} in this profile. Saved tool choices and sign-in are kept. '
            'Reopen SCI if the current session does not pick up the change.')
    return True


def setup_defaults(cli, ui, *, connection=None):
    if (getattr(cli, '_agent_running', False) or
            side_busy(cli) or
            getattr(cli, '_science_running_worker', None)):
        ui.show('Finish or explicitly cancel the running work before setting up capabilities.')
        return
    from plugins.boltzmann.host import get_home, read_config, update_config
    from plugins.boltzmann import profile_transactions, services
    from plugins.boltzmann.research_provider_defaults import DETAILS
    from .selection import select_science_items
    from .mcp_wizard import configure_mcp

    home = get_home()
    expected = {name: profile_transactions.read(home / name) for name in ('config.yaml', '.env')}
    original = read_config()
    missing = [name for name in services.DEFAULTS if name not in original.get('mcp_servers', {})]
    if connection is None:
        chosen = select_science_items(ui, 'Missing standard MCPs (existing connections/exclusions stay unchanged)',
                                      {name: DETAILS.get(name, 'Optional setup; installation/connection approvals required')
                                       for name in missing})
    else:
        if connection not in missing:
            ui.show(f'{connection} is no longer available for setup. Reopen Capabilities to review it.')
            return
        chosen = [connection]
    if not chosen:
        ui.show('No defaults added.')
        return

    class SetupUI:
        # Reuse the read-only browser's modal while sharing the established
        # explicit tool allowlist review, without switching the active runtime.
        show = staticmethod(ui.show)
        choose = staticmethod(ui.choose)
        ask = staticmethod(ui.ask)

        def many(self, title, options, selected=()):
            return select_science_items(ui, title, options, selected=selected)

        def secret(self, name, prompt):
            from .wizards import Wizard
            return Wizard(cli).secret(name, prompt)

    selected = []
    setup_ui = SetupUI()
    setup_ui.cli = cli
    for name in chosen:
        if name == 'tooluniverse':
            from plugins.boltzmann.tooluniverse_research import VERSION
            ui.show(f'ToolUniverse installs pinned tooluniverse=={VERSION} into a managed isolated environment. '
                    'This downloads executable third-party code. Approved downloads remain after cancellation. '
                    'Choose individual research operations after discovery.')
        elif name == 'pubmed':
            ui.show('PubMed uses the public third-party MCP at https://pubmed.caseyjhand.com/mcp. '
                    'Future literature queries go to that service; it is not an NCBI-operated endpoint.')
        elif name in DETAILS:
            ui.show(DETAILS[name])
        row = services.catalog()['mcp:' + name]
        service = configure_mcp(setup_ui, row, home, None)
        if service:
            selected.append(service)
    if not selected:
        ui.show('No connections saved.')
        return
    ui.choose('Save and enable for the next session?', ['Save and enable for the next session', 'Cancel'])

    def save(config):
        if services.fingerprint(config) != services.fingerprint(original):
            raise ValueError('Profile configuration changed during review. Reopen setup; nothing was overwritten.')
        toolsets = config.setdefault('platform_toolsets', {}).setdefault('cli', ['hermes-cli'])
        for row in selected:
            # Only absent defaults can enter this flow. Never replace a disabled,
            # customized, or concurrently configured connection.
            config.setdefault('mcp_servers', {})[row['name']] = deepcopy(row['config'])
            for name in row['toolsets']:
                if name not in toolsets:
                    toolsets.append(name)
    secrets = {key: value for row in selected for key, value in row['secrets'].items()}
    if secrets:
        config = read_config()
        save(config)
        profile_transactions.publish({
            '.env': profile_transactions.credential_update(expected['.env'], secrets),
            'config.yaml': (json.dumps(config, indent=2) + '\n').encode(),
        }, expected)
    else:
        update_config(save)
    cli._sci_deferred_mcp = {*getattr(cli, '_sci_deferred_mcp', ()), *(row['name'] for row in selected)}
    ui.show('Saved: ' + ', '.join(row['name'] for row in selected) +
            '. Enabled for a new conversation after restart. Existing toolset exclusions remain in effect.')
