"""Inventory menus preserve profile and live conversation state while browsing."""

from types import SimpleNamespace


class ScriptUI:
    def __init__(self, *steps):
        self.steps = iter(steps)
        self.menus = []
        self.messages = []

    def show(self, text):
        self.messages.append(text)

    def choose(self, title, choices):
        self.menus.append((title, list(choices)))
        step = next(self.steps)
        answer = step(title, choices) if callable(step) else step
        assert answer in choices, (answer, title, choices)
        return answer

    def ask(self, question):
        return next(self.steps)


def test_catalog_domain_search_pagination_and_details_do_not_authorize(science_home):
    import json
    from plugins.boltzmann.catalog import catalog_rows, registry_path
    from plugins.boltzmann.auth import available
    from science_layer.inventory_commands import dispatch
    from science_layer import inventory_catalog as catalog

    cli = SimpleNamespace(agent=SimpleNamespace(tools=[]))
    original = (science_home / 'config.yaml').read_bytes()
    all_rows = catalog._filtered_rows('All', '', '')
    assert len(all_rows) > catalog._PAGE_SIZE
    repeated = [all_rows[0], dict(all_rows[0])]
    assert list(catalog._tool_choices(repeated, 'All').values()) == repeated

    def first_page(title, choices):
        assert 'page 1/' in title and 'Next page' in choices and 'Previous page' not in choices
        entries = catalog._tool_choices(all_rows, 'All')
        assert [label for label in choices if label in entries] == list(entries)[:catalog._PAGE_SIZE]
        return 'Next page'

    def second_page(title, choices):
        assert 'page 2/' in title and 'Previous page' in choices
        entries = catalog._tool_choices(all_rows, 'All')
        labels = list(entries)[catalog._PAGE_SIZE:2 * catalog._PAGE_SIZE]
        assert [label for label in choices if label in entries] == labels
        return labels[0]

    ui = ScriptUI('All', first_page, second_page, 'Back', 'Search', 'no-such-inventory-item-xyz',
                  'Clear search', 'Back', 'Done')
    assert dispatch(cli, '/boltzmann_tools', ui)
    assert any('No matching tools' in title for title, choices in ui.menus)
    assert any('Catalog details only; no tool has run or been enabled' in title for title, choices in ui.menus)
    assert 'missing' in ui.messages[0] and 'execution permission' in ui.messages[0]

    for section in catalog._SECTIONS:
        expected = catalog._filtered_rows(section, '', '')
        if not expected:
            continue
        def check_section(title, choices, expected=expected, section=section):
            assert title.startswith(section + ' — ')
            assert set(catalog._tool_choices(expected[:catalog._PAGE_SIZE], section)) <= set(choices)
            return 'Done'
        dispatch(cli, '/boltzmann_tools ' + section.replace(' ', '_'), ScriptUI(check_section))

    registry = json.loads(registry_path().read_text())
    entries = registry['tools'].values() if isinstance(registry['tools'], dict) else registry['tools']
    entry = next(row for row in entries if row.get('aliases') and row.get('status') not in {'removed', 'ignored'})
    alias = entry['aliases'][0]
    expected = catalog_rows(query=alias)
    assert any(row['name'] == entry['display_name'] for row in expected)
    def check_alias(title, choices):
        assert f'search: {alias}' in title
        assert any(entry['display_name'] in label for label in choices)
        return 'Done'
    dispatch(cli, '/boltzmann_tools search ' + alias, ScriptUI(check_alias))
    assert (science_home / 'config.yaml').read_bytes() == original
    assert not available()
    assert cli.agent.tools == []


def test_capabilities_and_profile_alias_use_owner_metadata_without_mutating_live_tools(science_home,monkeypatch):
    from hermes_cli.profiles import get_profile_dir
    from plugins.boltzmann.host import profile_scope, update_config
    from science_layer.inventory_commands import dispatch
    from science_layer.inventory_metadata import inventory
    from model_tools import discover_builtin_tools
    from tools.registry import registry

    discover_builtin_tools()
    from toolsets import resolve_toolset
    name = next(name for name in registry.get_all_tool_names()
                if name in resolve_toolset(registry.get_entry(name).toolset,include_registry=False))
    toolset = registry.get_entry(name).toolset
    def unexpected_discovery(*args,**kwargs):raise AssertionError('Inventory must not discover or activate plugins')
    monkeypatch.setattr('hermes_cli.plugins.discover_plugins',unexpected_discovery)
    homes = [get_profile_dir('inventory-a'), get_profile_dir('inventory-b')]
    for index, home in enumerate(homes):
        home.mkdir(parents=True)
        with profile_scope(home):
            update_config(lambda cfg: cfg.update(platform_toolsets={'cli': [] if index == 0 else [toolset]}, terminal={'backend': 'local'},
                                                plugins={'enabled': ['boltzmann']},
                                                skills={'disabled': ['disabled-protocol' if index == 0 else 'enabled-protocol']},
                                                mcp_servers={'pubmed': {'url': 'https://inventory.example.test/mcp', 'enabled': False}}))
        for skill in ('enabled-protocol', 'disabled-protocol'):
            folder = home / 'skills' / skill
            folder.mkdir(parents=True)
            (folder / 'SKILL.md').write_text('---\nname: ' + skill + '\ndescription: Synthetic protocol\n---\nInspect data.')
    originals = {home: (home / 'config.yaml').read_bytes() for home in [science_home, *homes]}

    tools = [{'function': {'name': name}}]
    cli = SimpleNamespace(agent=SimpleNamespace(tools=tools, valid_tool_names={name}))
    for home in [*homes, homes[0]]:
        with profile_scope(home):
            activated = []
            cli._sci_activate = activated.append
            listed = ScriptUI('Cancel')
            assert dispatch(cli, '/profile_list', listed)
            assert not activated
            active = [label for label in listed.menus[0][1] if '[active]' in label]
            assert len(active) == 1 and home.name in active[0] and 'local; capabilities:' in active[0]
            selected = ScriptUI(lambda title, choices: next(c for c in choices if c.startswith('main —')))
            assert dispatch(cli, '/profile_list', selected)
            assert activated == ['main']
            assert not dispatch(cli, '/profiles_list', ScriptUI())
            rows = inventory(cli)
            live = next(row for row in rows if row.kind == 'tool' and row.name == name)
            assert live.in_session and live.enabled is (home == homes[1])
            assert ('disabled in settings' in live.summary) is (home == homes[0])
            states = {row.name: row.enabled for row in rows if row.kind == 'skill'}
            assert states['enabled-protocol'] is (home == homes[0])
            assert states['disabled-protocol'] is (home == homes[1])
            assert any(row.kind == 'default MCP' for row in rows)
            assert not any(row.kind == 'default MCP' and row.name == 'pubmed' for row in rows)
            ui = ScriptUI(lambda title, choices: next(c for c in choices if c.startswith('Skills (')),
                          'Search', 'disabled-protocol',
                          lambda title, choices: next(c for c in choices if c.startswith('disabled-protocol [')),
                          'Back', 'Clear search', 'Back', 'Done')
            dispatch(cli, '/capabilities', ui)
            assert any('Profile: Disabled' in title for title, choices in ui.menus) is (home == homes[0])
            assert any('search: disabled-protocol' in title for title, choices in ui.menus)
            assert ui.messages[-1] == 'Capabilities closed. Nothing changed.'
            assert cli.agent.tools is tools and cli.agent.valid_tool_names == {name}
    assert all((home / 'config.yaml').read_bytes() == value for home, value in originals.items())
    for running in ('main', 'side'):
        cli._agent_running = running == 'main'
        cli._side_controller = SimpleNamespace(running=running == 'side')
        ui = ScriptUI()
        dispatch(cli, '/capabilities setup', ui)
        assert not ui.menus and 'running work' in ui.messages[-1]
    assert all((home / 'config.yaml').read_bytes() == value for home, value in originals.items())
