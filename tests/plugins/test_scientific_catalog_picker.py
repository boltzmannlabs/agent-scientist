"""SCI catalog resolution, closed radio cards and scrolling retain profile boundaries."""
import json
from queue import Queue
import shutil
from types import SimpleNamespace


def test_installed_canonical_and_legacy_catalogs_follow_a_b_a_without_loading_plugins(science_home):
    from plugins.boltzmann.catalog import registry_path, catalog_rows
    from plugins.boltzmann.host import profile_scope, update_config
    from science_layer.inventory_commands import dispatch

    class UI:
        def __init__(self): self.menus = []; self.messages = []
        def show(self, text): self.messages.append(text)
        def choose(self, title, choices): self.menus.append((title, choices)); return 'Done'

    homes = [science_home/'profiles/a', science_home/'profiles/b']
    for index, home in enumerate(homes):
        home.mkdir(parents=True)
        with profile_scope(home):
            update_config(lambda cfg: cfg.update(plugins={'enabled': []}))
        (home/'.env').write_text('PRIVATE_TEST_KEY="fixture-private"\n')
        plugin = home/'plugins/boltzmann'; refs = plugin/'skills/boltzmann-tools/references'
        refs.mkdir(parents=True)
        (plugin/'plugin.yaml').write_text('name: boltzmann\nversion: "1.0.0"\ndescription: Fixture\n')
        (plugin/'__init__.py').write_text('raise AssertionError("Inventory must not load plugin code")\n')
        data = {'status': 'canonical', 'modules': [{'id': 'test', 'domain': 'Protein Engineering', 'title': 'Fixture module'}],
                'tools': [{'display_name': home.name+'-fixture', 'module_id': 'test', 'status': 'active', 'aliases': ['fixture-alias']}],
                'unavailable_entries': [{'display_name': home.name+'-unavailable', 'status': 'unavailable'}]}
        if index:
            (refs/'module-registry.v1.json').write_text(json.dumps(data))
            (refs/'tool-contracts.v1.json').write_text('{"status":"not-migrated"}')
            (home/'science-profile.json').write_text('{}')
        else:
            (refs/'tool-contracts.v1.json').write_text(json.dumps(data))
        # A real CLI initializes config/persona before slash commands run.
        with profile_scope(home):
            from hermes_cli.config import load_config_readonly
            load_config_readonly()
    before = {p: p.read_bytes() for home in homes for p in home.rglob('*') if p.is_file()}
    cli = SimpleNamespace(agent=SimpleNamespace(system_prompt='Frozen prefix', tools=[{'name': 'existing'}]))
    for home in (homes[0], homes[1], homes[0]):
        with profile_scope(home):
            assert registry_path().is_relative_to(home/'plugins/boltzmann')
            assert registry_path().name == ('module-registry.v1.json' if home == homes[1] else 'tool-contracts.v1.json')
            assert catalog_rows(query='fixture-alias')[0]['name'] == home.name+'-fixture'
            ui = UI(); dispatch(cli, '/boltzmann_tools search fixture-alias', ui)
            assert any(home.name+'-fixture' in c for c in ui.menus[0][1])
            assert ('legacy isolation policy applies' in ui.messages[0]) is (home == homes[1])
            assert '/boltzmann_login' in ui.messages[0] and 'restricted/not selected' in ui.messages[0]
            assert not cli._sci_inventory_open
    after = {p: p.read_bytes() for home in homes for p in home.rglob('*') if p.is_file()}
    assert after == before
    assert cli.agent.system_prompt == 'Frozen prefix' and cli.agent.tools == [{'name': 'existing'}]


def test_catalog_radio_card_scrolls_with_selection_and_cannot_enter_hidden_other(science_home, monkeypatch):
    from prompt_toolkit.application import create_app_session
    from prompt_toolkit.data_structures import Size
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput
    from prompt_toolkit.styles import Style
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.keys import Keys
    from prompt_toolkit.buffer import Buffer
    from hermes_cli.skin_engine import set_active_skin
    from plugins.boltzmann.host import profile_scope
    from science_layer.cli import ScientistCLI
    from science_layer.theme import get_prompt_toolkit_style_overrides
    from science_layer.pickers import bind_keys

    class Output(DummyOutput):
        rows = 24
        def get_size(self): return Size(rows=self.rows, columns=80)

    from science_layer.skin_defaults import DEFAULT_COLORS
    import hermes_yaml as yaml
    output = Output(); choices = ['Choice '+str(i)+' with a description that wraps over terminal rows '*2 for i in range(40)]
    for owner in (science_home/'a', science_home/'b'):
        owner.mkdir(); (owner/'skins').mkdir()
        (owner/'skins/neon-theme.yaml').write_text(yaml.safe_dump({'name':'neon-theme','colors':{**DEFAULT_COLORS,
            'banner_title':'#AB1234' if owner.name=='a' else '#CD3456'}}))
    with create_pipe_input() as pipe, create_app_session(input=pipe, output=output):
        # Ordinary dialogs must use the same renderer without an inventory flag.
        cli = ScientistCLI.__new__(ScientistCLI); cli.compact = False
        cli._persist_prompt_summary = lambda *args: None
        cli._paint_now = lambda: None
        event = SimpleNamespace(app=SimpleNamespace(invalidate=lambda: None, current_buffer=Buffer()))
        bindings = KeyBindings(); bind_keys(cli, bindings)
        agent = SimpleNamespace(system_prompt='Frozen prefix', tools=[{'name': 'existing'}]); cli.agent = agent
        for owner in (science_home/'a', science_home/'b', science_home/'a'):
            with profile_scope(owner):
                skin = set_active_skin('neon-theme')
                style = Style.from_dict(get_prompt_toolkit_style_overrides())
                selected = style.get_attrs_for_style_str('class:clarify-selected')
                assert selected.color == skin.get_color('banner_title')[1:]
                assert selected.bgcolor == skin.get_color('completion_menu_current_bg')[1:]
                for rows in (24, 42):
                    output.rows = rows
                    monkeypatch.setattr('hermes_cli.cli_tui_mixin._term_rows', lambda: rows)
                    monkeypatch.setattr(shutil, 'get_terminal_size', lambda fallback=(80,24): __import__('os').terminal_size((80,rows)))
                    state = {'questions': [{'qid': 'catalog', 'question': 'Choose a scientific tool', 'choices': choices,
                              'multi_select': False, 'allow_other': False}], 'answers': {}, 'answer_meta': {}, 'response_queue': Queue()}
                    cli._clarify_state = state; cli._clarify_batch_set_active(state, 0)
                    for index in (0, 24, 39, 0):
                        state['selected'] = index
                        fragments = cli._get_clarify_display_fragments()
                        text = ''.join(part[1] for part in fragments)
                        assert '◉ Choice '+str(index)+' ' in text
                        assert '↑/↓ choose · Enter confirm · Esc cancel' in text
                        assert 'Other' not in text and '1. Choice' not in text
                        assert len(text.splitlines()) <= rows - 6
                    state['selected'] = len(choices)-1
                    cli._tui_clarify_down(event)
                    assert state['selected'] == len(choices)-1
                    state['numbered_choices'] = False
                    cli._tui_make_clarify_number_handler(0)(event)
                    assert not state['answers']
                    state['numbered_choices'] = True
                    cli._tui_make_clarify_number_handler(len(choices))(event)
                    assert not cli._clarify_freetext and not state['answers']
                    cli._clarify_batch_enter(state)
                    assert state['response_queue'].get_nowait() == {'catalog': choices[-1]}
                    assert cli._clarify_state is None
                    cancelled = {**state, 'answers': {}, 'response_queue': Queue()}
                    cli._clarify_state = cancelled; cli._clarify_batch_set_active(cancelled, 0)
                    active = [binding for binding in bindings.get_bindings_for_keys((Keys.Escape,)) if binding.filter()]
                    assert len(active) == 1
                    active[0].handler(event)
                    assert cancelled['response_queue'].get_nowait() is None and not cancelled['answers']
                    assert cli._clarify_state is None and cli._clarify_deadline is None
        assert agent.system_prompt == 'Frozen prefix' and agent.tools == [{'name': 'existing'}]
