"""Authored SCI colors survive host-theme detection and true-color menu rendering."""
from io import StringIO
from types import SimpleNamespace


def test_authored_surface_colors_do_not_follow_a_stale_host_cache_across_profiles(science_home,monkeypatch):
    from plugins.boltzmann.host import profile_scope,update_config
    from hermes_cli.skin_engine import set_active_skin
    from science_layer.skin_defaults import DEFAULT_COLORS
    from science_layer import theme
    from prompt_toolkit.styles import Style
    from prompt_toolkit.formatted_text import FormattedText
    from prompt_toolkit.shortcuts import print_formatted_text
    from prompt_toolkit.output.vt100 import Vt100_Output
    from prompt_toolkit.output import ColorDepth
    from prompt_toolkit.data_structures import Size
    from prompt_toolkit.application import create_app_session
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput
    from prompt_toolkit.layout import Layout,Window
    from prompt_toolkit.key_binding import KeyBindings
    from science_layer.cli import ScientistCLI
    import hermes_yaml as yaml
    import cli

    # Host metadata can still describe a light terminal after SCI paints dark.
    monkeypatch.setenv('COLORFGBG','0;15')
    monkeypatch.setenv('COLORTERM','truecolor')
    monkeypatch.delenv('PROMPT_TOOLKIT_COLOR_DEPTH',raising=False)
    monkeypatch.setattr(cli,'_LIGHT_MODE_CACHE',True)
    homes=[science_home/'a',science_home/'b']
    for home,background in zip(homes,('#ffffff','#ffffff')):
        (home/'skins').mkdir(parents=True)
        data={'name':'fixture','colors':{**DEFAULT_COLORS,'terminal_bg':background,'background':background,
              'banner_text':'#FFF8DC'},'dark_colors':{'background':'#080408','banner_title':'#E31278'} if home==homes[0] else {}}
        (home/'skins/fixture.yaml').write_text(yaml.safe_dump(data))
        with profile_scope(home):update_config(lambda c:c.update(display={'skin':'fixture'}))
        (home/'.env').write_text('PRIVATE_FIXTURE_KEY=do-not-copy\n')
    before={p:p.read_bytes() for home in homes for p in home.rglob('*') if p.is_file()}
    class TTY(StringIO):
        def isatty(self):return True
    for home in (homes[0],homes[1],homes[0]):
        with profile_scope(home):
            skin=set_active_skin('fixture')
            assert cli._detect_light_mode() is (home==homes[1])
            if home==homes[0]:
                assert skin.get_color('banner_text')=='#FFF8DC'
                assert skin.get_color('banner_title')==skin.dark_colors['banner_title']
                styles=theme.get_prompt_toolkit_style_overrides()
                assert '' not in styles, 'The canvas must inherit terminal defaults, as in SCI'
                style=Style.from_dict(styles)
                attrs=style.get_attrs_for_style_str('class:clarify-selected')
                assert attrs.color.lower()==skin.get_color('banner_title')[1:].lower()
                assert attrs.bgcolor.lower()==skin.get_color('completion_menu_current_bg')[1:].lower()
                assert attrs.bold
                hint=style.get_attrs_for_style_str('class:clarify-hint')
                assert hint.color.lower()==skin.get_color('hint_text')[1:].lower() and hint.italic
                stream=TTY();output=Vt100_Output(stream,get_size=lambda:Size(rows=24,columns=80),
                    term='xterm-256color',default_color_depth=ColorDepth.DEPTH_24_BIT)
                print_formatted_text(FormattedText([('class:clarify-selected','Fixture choice')]),
                    output=output,style=style,color_depth=ColorDepth.DEPTH_24_BIT)
                rgb=lambda value:';'.join(str(int(value[i:i+2],16)) for i in (1,3,5))
                assert '38;2;'+rgb(skin.get_color('banner_title')) in stream.getvalue()
                assert '48;2;'+rgb(skin.get_color('completion_menu_current_bg')) in stream.getvalue()
                with create_pipe_input() as pipe,create_app_session(input=pipe,output=DummyOutput()):
                    cli_view=ScientistCLI.__new__(ScientistCLI)
                    cli_view._vim_mode=False;cli_view._side_view=None;cli_view._welcome_animation=None
                    app=cli_view._tui_build_application(Layout(Window()),KeyBindings(),style)
                    assert app.color_depth==ColorDepth.DEPTH_24_BIT
                    monkeypatch.setenv('PROMPT_TOOLKIT_COLOR_DEPTH','DEPTH_8_BIT')
                    limited=cli_view._tui_build_application(Layout(Window()),KeyBindings(),style)
                    assert limited.color_depth==ColorDepth.DEPTH_8_BIT
                    monkeypatch.delenv('PROMPT_TOOLKIT_COLOR_DEPTH')
    assert {p:p.read_bytes() for home in homes for p in home.rglob('*') if p.is_file()}==before


def test_rgb_menus_keep_rich_labels_and_full_selected_background_without_curses(science_home,monkeypatch):
    from prompt_toolkit.application import create_app_session,Application
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput,ColorDepth
    from prompt_toolkit.data_structures import Size
    from hermes_cli import curses_ui as menus
    from hermes_cli.skin_engine import set_active_skin
    from science_layer.skin_defaults import DEFAULT_COLORS
    import hermes_yaml as yaml
    import sys

    (science_home/'skins').mkdir(exist_ok=True)
    (science_home/'skins/rgb.yaml').write_text(yaml.safe_dump({'name':'rgb','colors':DEFAULT_COLORS}))
    skin=set_active_skin('rgb')
    class Output(DummyOutput):
        def get_default_color_depth(self):return ColorDepth.DEPTH_24_BIT
        def get_size(self):return Size(rows=24,columns=100)
    def forbidden(*args,**kwargs):raise AssertionError('RGB menus must not quantize through curses')
    monkeypatch.setitem(sys.modules,'curses',SimpleNamespace(wrapper=forbidden,error=RuntimeError))
    monkeypatch.setattr(sys.stdin,'isatty',lambda:True)
    monkeypatch.setattr(sys.stdout,'isatty',lambda:True)
    monkeypatch.delenv('PROMPT_TOOLKIT_COLOR_DEPTH',raising=False)
    applications=[]
    def observe(**kwargs):
        app=Application(**kwargs);applications.append(app);return app
    monkeypatch.setattr('prompt_toolkit.application.Application',observe)
    labels=[[('First',None),(' discounted','green')],[('Second',None),(' unavailable','red')]]
    with create_pipe_input() as pipe,create_app_session(input=pipe,output=Output()):
        assert menus._keyboard_menu_preferred()
        pipe.send_text('\r')
        assert menus.curses_radiolist('Fixture models',labels,cancel_returns=-1)==0
        app=applications[-1]
        attrs=app.style.get_attrs_for_style_str('class:selected')
        assert attrs.bgcolor.lower()==skin.get_color('completion_menu_current_bg')[1:].lower()
        assert attrs.color.lower()==skin.get_color('banner_text')[1:].lower()
        assert app.style.get_attrs_for_style_str('class:segment-red').color.lower()==skin.get_color('ui_error')[1:].lower()
        controls=[w.content for w in app.layout.find_all_windows() if callable(getattr(w.content,'text',None))]
        rows=next(c.text() for c in controls if 'First' in ''.join(text for _,text in c.text()))
        assert any(style=='class:segment-red' and text==' unavailable' for style,text in rows)
        selected=''.join(text for style,text in rows if style=='class:selected')
        assert len(selected)==100 and 'First discounted' in selected
        pipe.send_text('\x1b')
        assert menus.curses_radiolist('Cancel',labels,cancel_returns=-1)==-1
