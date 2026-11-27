"""Explicit setup from the inventory reuses the existing native MCP review flow."""

from .side_session import busy as side_busy


def setup_defaults(cli, ui):
    if (getattr(cli, '_agent_running', False) or
            side_busy(cli) or
            getattr(cli, '_science_running_worker', None)):
        ui.show('Finish or explicitly cancel the running work before setting up capabilities.')
        return
    from copy import deepcopy
    from plugins.boltzmann.host import get_home, read_config, update_config
    from plugins.boltzmann import services
    from .selection import select_science_items
    from .mcp_wizard import configure_mcp

    original = read_config()
    missing = {name: raw for name, raw in services.DEFAULTS.items()
               if name not in original.get('mcp_servers', {})}
    chosen = select_science_items(ui, 'Missing standard MCPs (existing connections/exclusions stay unchanged)',
                                  {name: 'Optional setup; installation/connection approvals required' for name in missing})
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
    for name in chosen:
        if name == 'tooluniverse':
            ui.show('ToolUniverse installs pinned tooluniverse==1.5.7 into a managed isolated environment. '
                    'This downloads executable third-party code. Approved downloads remain after cancellation. '
                    'execute_tool is a dispatcher into its changing internal catalog; choose discovery operations '
                    'only if you do not want dispatcher access.')
        else:
            ui.show('PubMed uses the public third-party MCP at https://pubmed.caseyjhand.com/mcp. '
                    'Future literature queries go to that service; it is not an NCBI-operated endpoint.')
        row = services.catalog()['mcp:' + name]
        service = configure_mcp(setup_ui, row, get_home(), None)
        if service:
            if service.get('secrets'):
                raise ValueError('This default now requires credentials. Review it through /update_profile; no connection or key was saved.')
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
    update_config(save)
    cli._sci_deferred_mcp = {*getattr(cli, '_sci_deferred_mcp', ()), *(row['name'] for row in selected)}
    ui.show('Saved: ' + ', '.join(row['name'] for row in selected) +
            '. Enabled for a new conversation after restart. Existing toolset exclusions remain in effect.')
