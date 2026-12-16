"""Presentation follows the owning skin; fresh viewers never rewrite saved prompts."""
from io import StringIO
from queue import Queue
from types import SimpleNamespace

from rich.console import Console
from hermes_cli.skin_engine import set_active_skin
from hermes_state import SessionDB
from plugins.boltzmann.host import profile_scope
from science_layer.cli import ScientistCLI
from science_layer.skin_defaults import DEFAULT_COLORS
from science_layer import theme, views
from science_layer.banner_science import science_welcome_panel, science_art
from science_layer.logo_animation import logo_frames
from science_layer.terminal_appearance import TerminalAppearance
from science_layer.welcome_animation import WelcomeAnimation


def configure(home, accent):
    import hermes_yaml as yaml
    (home/'skins').mkdir(parents=True)
    (home/'skins/neon-theme.yaml').write_text(yaml.safe_dump({
        'name':'neon-theme','colors':{**DEFAULT_COLORS,'ui_accent':accent}}))
    return set_active_skin('neon-theme')


def test_owned_surfaces_logo_and_terminal_restore_follow_a_b_a_skin(science_home,monkeypatch):
    monkeypatch.setenv('TERM','xterm-256color');monkeypatch.delenv('NO_COLOR',raising=False)
    homes=[science_home/'a',science_home/'b'];accents=['#A12345','#B23456']
    for home,accent in zip(homes,accents):
        with profile_scope(home):configure(home,accent)
    class TTY(StringIO):
        def isatty(self):return True
    for index in (0,1,0):
        with profile_scope(homes[index]):
            set_active_skin('default')
            skin=theme.activate_product_default();styles=theme.get_prompt_toolkit_style_overrides()
            assert skin.name=='neon-theme'
            assert accents[index] in styles['prompt'] and skin.get_color('terminal_elevated') in styles['input-area']
            assert skin.get_color('panel_bg') in styles['approval-desc']
            assert skin.get_color('completion_menu_current_bg') in styles['clarify-selected']
            # SCI uses terminal defaults for the canvas, not an opaque root fill.
            assert '' not in styles
            stream=TTY();appearance=TerminalAppearance(stream);appearance.apply(skin)
            assert '\x1b]11;'+skin.get_color('background') in stream.getvalue()
            appearance.restore();assert stream.getvalue().endswith('\x1b]111\x07\x1b]110\x07')
            before=stream.getvalue();monkeypatch.setenv('NO_COLOR','1');appearance.apply(skin)
            assert stream.getvalue()==before;monkeypatch.delenv('NO_COLOR')
            for width in (40,80,120):
                output=StringIO();console=Console(file=output,width=width,height=42,force_terminal=True)
                params=dict(skin=skin,profile=homes[index].name,model='fixture-model',provider='fixture',
                    cwd=str(homes[index]/'workspace'),tool_count=7,skill_count=9,width=width)
                panel=science_welcome_panel(**params);console.print(panel)
                from rich.ansi import AnsiDecoder
                lines=list(AnsiDecoder().decode(output.getvalue()))
                assert max(line.cell_len for line in lines)<=width
                assert 'Agent Scientist' in ''.join(line.plain for line in lines)
                animation=WelcomeAnimation();assert animation.capture(console,params)==(width>=70)
                if width>=70:
                    assert animation.render();animation.dismiss(SimpleNamespace(console=console,_console_print=lambda panel:None))
                    assert animation.dismissed and animation.render()==[]
            assert logo_frames()['frames'][0]==science_art()['boltzmann']
            from prompt_toolkit.application import create_app_session
            from prompt_toolkit.input import create_pipe_input
            from prompt_toolkit.output import DummyOutput
            from prompt_toolkit.layout import Layout,Window
            from prompt_toolkit.key_binding import KeyBindings
            from prompt_toolkit.styles import Style
            with create_pipe_input() as pipe,create_app_session(input=pipe,output=DummyOutput()):
                cli=ScientistCLI.__new__(ScientistCLI)
                cli._vim_mode=False;cli._side_view=None;cli._welcome_animation=None
                cli._tui_set_base_style()
                app=cli._tui_build_application(Layout(Window()),KeyBindings(),Style.from_dict(cli._build_tui_style_dict()))
                assert app.style.get_attrs_for_style_str('class:status-bar-yolo').bgcolor==skin.get_color('status_bar_bg')[1:]
                assert app.style.get_attrs_for_style_str('class:input-area').bgcolor==skin.get_color('terminal_elevated')[1:]


def test_new_requests_fresh_viewer_and_keeps_queue_and_saved_context(science_home):
    homes=[science_home/'a',science_home/'b']
    for home in homes:
        home.mkdir()
        with SessionDB(home/'state.db') as db:
            db.create_session('saved','cli',system_prompt='frozen-'+home.name)
            db.append_message('saved','user',content='retain me')
    for home in (homes[0],homes[1],homes[0]):
        with profile_scope(home),SessionDB(home/'state.db') as db:
            calls=[];cli=ScientistCLI.__new__(ScientistCLI)
            cli._side_surface=False;cli._sci_view='main';cli._sci_input=None;cli._agent_running=False
            cli._side_controller=None;cli._session_db=db;cli.session_id='saved'
            cli._pending_input=Queue();cli._pending_input.put('queued text')
            cli._console_print=lambda *a,**kw:calls.append(a)
            cli._confirm_destructive_slash=lambda *a,**kw:True
            cli._split_destructive_skip=lambda command:('',True)
            cli._app=SimpleNamespace(is_running=True,exit=lambda:calls.append('exit'),
                loop=SimpleNamespace(call_soon_threadsafe=lambda fn:fn()))
            assert cli._cmd_new('/new now') is True
            assert not (home/'sci-next-view.json').exists()
            assert cli._pending_input.get_nowait()=='queued text'
            cli._pending_agent_seed=None;cli._should_exit=False
            cli._tui_run_slash_input('/new now')
            assert cli._detach_on_exit and cli._should_exit and calls.count('exit')==1
            import json
            request=json.loads((home/'sci-next-view.json').read_text())
            assert request['home'] == str(home.resolve())
            assert request['view'] == 'main'
            assert request['session'] is None and not request['seed']
            assert request.get('move') is None
            assert db.get_session('saved')['system_prompt']=='frozen-'+home.name
            assert db.get_messages('saved')[0]['content']=='retain me'
            (home/'sci-next-view.json').unlink()


def test_tui_clear_opens_fresh_viewer_like_new_and_keeps_saved_context(science_home):
    import json
    home = science_home / 'clear-profile'
    home.mkdir()
    with SessionDB(home / 'state.db') as db:
        db.create_session('saved', 'cli', system_prompt='frozen-clear')
        db.append_message('saved', 'user', content='retain me on clear')
    with profile_scope(home), SessionDB(home / 'state.db') as db:
        calls = []
        cli = ScientistCLI.__new__(ScientistCLI)
        cli._side_surface = False
        cli._sci_view = 'main'
        cli._sci_input = None
        cli._agent_running = False
        cli._side_controller = None
        cli._session_db = db
        cli.session_id = 'saved'
        cli._pending_input = Queue()
        cli._console_print = lambda *a, **kw: calls.append(a)
        cli._app = SimpleNamespace(
            is_running=True,
            exit=lambda: calls.append('exit'),
            loop=SimpleNamespace(call_soon_threadsafe=lambda fn: fn()),
        )

        # Cancelled confirmation does not leave the current view.
        cli._confirm_destructive_slash = lambda *a, **kw: None
        assert cli.process_command('/clear') is True
        assert not (home / 'sci-next-view.json').exists()
        assert calls == []

        # Confirmed /clear leaves the view cleanly and requests a fresh main viewer, just like /new.
        cli._confirm_destructive_slash = lambda *a, **kw: True
        cli._pending_agent_seed = None
        cli._should_exit = False
        cli._tui_run_slash_input('/clear')
        assert cli._detach_on_exit and cli._should_exit and calls.count('exit') == 1
        request = json.loads((home / 'sci-next-view.json').read_text())
        assert request['home'] == str(home.resolve())
        assert request['view'] == 'main'
        assert request['session'] is None and not request['seed']
        assert request.get('move') is None
        assert db.get_session('saved')['system_prompt'] == 'frozen-clear'
        assert db.get_messages('saved')[0]['content'] == 'retain me on clear'
        (home / 'sci-next-view.json').unlink()
