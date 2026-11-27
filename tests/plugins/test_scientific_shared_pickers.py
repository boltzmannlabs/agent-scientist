"""Shared picker presentation cannot change native choices or cross profile skins."""
from types import SimpleNamespace


def test_every_overlay_uses_sci_presentation_without_changing_native_state(science_home, monkeypatch):
    from prompt_toolkit.application import create_app_session
    from prompt_toolkit.data_structures import Size
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput
    from rich.cells import cell_len
    from science_layer.cli import ScientistCLI
    from science_layer.skin_defaults import DEFAULT_COLORS
    from plugins.boltzmann.host import profile_scope, update_config
    from hermes_cli.skin_engine import set_active_skin
    import hermes_yaml as yaml
    import os, shutil
    import sys

    class Output(DummyOutput):
        columns = 80
        def get_size(self): return Size(rows=24, columns=self.columns)

    cli = ScientistCLI.__new__(ScientistCLI)
    cli._clarify_freetext = False; cli.compact = False; cli.reasoning_config = {'effort': 'medium'}
    cli.agent = SimpleNamespace(system_prompt='frozen-prefix', tools=[{'name':'unchanged'}])
    output = Output()
    homes = [science_home/'a', science_home/'b']
    for home in homes:
        (home/'skins').mkdir(parents=True)
        (home/'skins/neon-theme.yaml').write_text(yaml.safe_dump({'name':'neon-theme', 'colors':DEFAULT_COLORS}))
        with profile_scope(home):update_config(lambda cfg: cfg.update(display={'skin':'neon-theme'}))
    # The same entry point owns standalone setup and /login's child process.
    # A legacy default gets SCI's palette; an authored default stays private.
    from science_layer.entry import main
    from hermes_cli.skin_engine import get_active_skin
    observed=[]
    monkeypatch.setattr('hermes_cli.main.main',lambda:observed.append(get_active_skin()))
    monkeypatch.setattr(sys,'argv',['sci-prototype','model'])
    with profile_scope(homes[0]):
        update_config(lambda cfg:cfg.update(display={'skin':'default'}))
        config_before=(homes[0]/'config.yaml').read_bytes()
        main()
        assert observed[-1].name=='neon-theme'
        (homes[0]/'skins/default.yaml').write_text(yaml.safe_dump({'name':'default',
            'colors':{**DEFAULT_COLORS,'banner_title':'#12AB34'}}))
        main()
        assert observed[-1].name=='default' and observed[-1].get_color('banner_title')=='#12AB34'
        assert (homes[0]/'config.yaml').read_bytes()==config_before
    with create_pipe_input() as pipe, create_app_session(input=pipe, output=output):
        monkeypatch.setattr(shutil, 'get_terminal_size', lambda fallback=(80,24): os.terminal_size((output.columns,24)))
        monkeypatch.setattr('hermes_cli.cli_tui_mixin._term_rows', lambda:24)
        # The shared renderer handles all provider/model/effort stages and the
        # palette without adding/removing actions or rebuilding cached context.
        for home in (homes[0], homes[1], homes[0]):
            with profile_scope(home):
                set_active_skin('neon-theme')
                for columns in (48, 100):
                    output.columns = columns
                    for stage in ('provider','models','reasoning'):
                        cli._model_picker_state = {'stage':stage, 'selected':0,
                            'providers':[{'name':'Fixture provider','models':['fixture-model']}],
                            'provider_data':{'name':'Fixture provider','slug':'fixture'},
                            'model_list':['fixture-model'], 'switch_result':SimpleNamespace(new_model='fixture-model')}
                        text = ''.join(x[1] for x in cli._get_model_picker_display_fragments())
                        assert '◉ ' in text and 'Cancel' in text
                        assert max(map(cell_len,text.splitlines())) <= columns
                    cli._command_palette_state = {'entries':[('/usage','Info','Review account usage')], 'filter':'', 'selected':0}
                    text = ''.join(x[1] for x in cli._get_command_palette_display_fragments())
                    assert '◉ /usage' in text
                    cli._slash_confirm_state = {'title':'Review', 'detail':'Keep conversation saved',
                        'choices':[('yes','Continue','Reviewed'),('no','Cancel','Keep working')], 'selected':1}
                    text = ''.join(x[1] for x in cli._get_slash_confirm_display_fragments())
                    assert '❯ Cancel' in text and '[2]' not in text
                    cli._approval_state = {'command':'controlled command', 'description':'Needs explicit approval',
                        'choices':['once','deny'], 'selected':1}
                    text = ''.join(x[1] for x in cli._get_approval_display_fragments())
                    assert '◉ ' in text and '○ ' in text
                    assert cli._approval_state['selected'] == 1
                    cli._secret_state = {'var_name':'BOLTZMANN_API_KEY','value':'must-never-be-displayed'}
                    fragments = cli._get_secret_display_fragments()
                    text = ''.join(x[1] for x in fragments)
                    assert 'must-never-be-displayed' not in text and 'app.boltzmann.co' in text
                    assert any(style == 'class:secret-title' for style, _ in fragments)
                    assert max(map(cell_len,text.splitlines())) <= columns
        assert cli.agent.system_prompt == 'frozen-prefix' and cli.agent.tools == [{'name':'unchanged'}]


def test_standalone_menus_share_profile_colors_and_keyboard_fallback_contract(science_home, monkeypatch):
    from prompt_toolkit.application import create_app_session
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput
    from plugins.boltzmann.host import profile_scope, update_config
    from hermes_cli import curses_ui as menus
    from science_layer.skin_defaults import DEFAULT_COLORS
    import hermes_yaml as yaml
    import sys

    class EnterKey:
        def getch(self): return 13

    # Search browsers preserve raw printable keys; action menus keep their
    # existing action-valued API. Neither adapter may shadow the other.
    assert menus.read_menu_key(EnterKey()) == menus.NAV_SELECT
    assert menus.read_browser_key(EnterKey()) == 13

    class Palette:
        COLORS = 256
        COLOR_WHITE, COLOR_MAGENTA, COLOR_GREEN, COLOR_RED = 7,5,2,1
        def __init__(self): self.pairs = {}
        def curs_set(self, value): pass
        def has_colors(self): return True
        def start_color(self): pass
        def use_default_colors(self): pass
        def init_pair(self, index, foreground, background): self.pairs[index]=(foreground,background)
        def color_pair(self, index): return index

    homes=[science_home/'a',science_home/'b']
    for home,accent in zip(homes,('#AA1234','#12AA34')):
        (home/'skins').mkdir(parents=True)
        (home/'skins/neon-theme.yaml').write_text(yaml.safe_dump({'name':'neon-theme',
            'colors':{**DEFAULT_COLORS,'banner_title':accent}}))
        with profile_scope(home):update_config(lambda cfg:cfg.update(display={'skin':'neon-theme'}))
    palettes=[]
    for home in (homes[0],homes[1],homes[0]):
        with profile_scope(home):
            palette=Palette(); menus._init_colors(palette,True); palettes.append(palette.pairs)
    assert palettes[0]==palettes[2] and palettes[0][2]!=palettes[1][2]
    # Force only the missing-curses path, on the actual host, through the real
    # shared public menu functions. Headings remain non-selectable.
    monkeypatch.setitem(sys.modules,'curses',None)
    monkeypatch.setattr(sys.stdin,'isatty',lambda:True)
    monkeypatch.setattr(sys.stdout,'isatty',lambda:True)
    events=[]
    def navigation(event,*args):
        events.append(event)
        if event==menus.MenuNavigationEvent.BEGIN:return menus.MenuNavigationStart(allow_back=True)
    token=menus.set_menu_navigation_handler(navigation)
    try:
        with profile_scope(homes[0]), create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):
            pipe.send_text('\x1b[B\r')
            assert menus.curses_radiolist('Providers',['Alpha','Beta'],headings={0:'First',1:'Second'},cancel_returns=-1)==1
            pipe.send_text(' \x1b[B \r')
            assert menus.curses_checklist('Tools',['One','Two'],set())=={0,1}
            pipe.send_text('/beta\r')
            assert menus.curses_radiolist('Search',['Alpha','Beta'],searchable=True,cancel_returns=-1)==1
            pipe.send_text('\x1b[D\x1b')
            assert menus.curses_single_select('Back',['Keep'],cancel_label='Cancel') is None
            pipe.send_text('\x1b')
            assert menus.curses_radiolist('Cancel',['Keep'],cancel_returns=-1)==-1
    finally:menus.reset_menu_navigation_handler(token)
    assert menus.MenuNavigationEvent.BACK in events and menus.MenuNavigationEvent.CANCEL in events


def test_boltzmann_picker_offers_profile_login_instead_of_an_empty_catalog(science_home, monkeypatch):
    from queue import Queue
    from plugins.boltzmann import auth, profiles
    from plugins.boltzmann.authentication import PLATFORM_URL
    from plugins.boltzmann.host import profile_scope, save_secret
    from science_layer.cli import ScientistCLI

    connected = profiles.create('picker-connected')
    guest = profiles.create('picker-guest')
    with profile_scope(connected):
        save_secret(auth.KEY_NAME, 'fixture-key')
        auth.authorize_saved_key()

    rows = [
        {'slug': 'boltzmann_models', 'name': 'Boltzmann models', 'models': [], 'is_current': True},
        {'slug': 'openai-codex', 'name': 'ChatGPT or Codex Subscription', 'models': ['fixture-codex']},
    ]
    cli = ScientistCLI.__new__(ScientistCLI)
    cli._pending_input = Queue()
    for method in ('_capture_modal_input_snapshot', '_restore_modal_input_snapshot', '_invalidate'):
        monkeypatch.setattr(cli, method, lambda **kwargs: None)

    for home, signed_in in ((guest, False), (connected, True), (guest, False)):
        with profile_scope(home):
            offered = [{**rows[0], 'models': ['fixture-boltzmann']}, rows[1]] if signed_in else rows
            cli._open_model_picker(offered, 'codex', 'Boltzmann models')
            text = ''.join(value for _, value in cli._get_model_picker_display_fragments())
            assert 'ChatGPT or Codex Subscription' in text
            assert ('Sign-in required' in text) == (not signed_in)
            assert (PLATFORM_URL in text) == (not signed_in)
            assert 'Boltzmann models (0 models)' not in text
            if signed_in:
                assert 'Boltzmann models (1 model)' in text
                cli._handle_model_picker_selection()
                assert cli._model_picker_state['model_list'] == ['fixture-boltzmann']
            else:
                cli._model_picker_state['selected'] = 1
                cli._handle_model_picker_selection()
                assert cli._model_picker_state['model_list'] == ['fixture-codex']
                cli._open_model_picker(offered, 'codex', 'Boltzmann models')
                cli._handle_model_picker_selection()
                assert cli._model_picker_state is None
                assert cli._pending_input.get_nowait() == '/boltzmann_login'
            assert cli._pending_input.empty()

    assert all('sci_boltzmann_login' not in row for row in rows)
