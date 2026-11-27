"""Side painting follows its owning view, including callbacks from plain native threads."""
from types import SimpleNamespace
from science_layer.cli import ScientistCLI
from cli import HermesCLI


def test_wrapper_registers_side_scrolling_and_returns_controls_to_parent(science_home,monkeypatch):
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.keys import Keys
    from science_layer import side_session
    moves=[];toggles=[];closed=[];copied=[];selected=[]
    view=SimpleNamespace(visible=True,selected_text=lambda: ''.join(selected),copy_text=copied.append,
                         refresh=lambda: None,transcript=SimpleNamespace(window=SimpleNamespace(move=lambda *a,**kw:moves.append((a,kw)))))
    owner=SimpleNamespace(_side_view=view,_side_controller=SimpleNamespace(close=lambda:closed.append(True)))
    ui=ScientistCLI.__new__(ScientistCLI)
    ui._side_surface=True;ui._side_owner=owner;ui._sci_seed='';ui._sci_view='side'
    monkeypatch.setattr(HermesCLI,'_register_extra_tui_keybindings',lambda *a,**kw:None)
    monkeypatch.setattr(side_session,'toggle',lambda cli:toggles.append(cli))
    kb=KeyBindings()
    ui._register_extra_tui_keybindings(kb,input_area=SimpleNamespace(text='preserved draft'))
    def press(key):
        binding=next(row for row in reversed(kb.get_bindings_for_keys((key,))) if row.filter())
        binding.handler(SimpleNamespace())
    press(Keys.ControlHome);press(Keys.ControlEnd);press(Keys.ControlUnderscore)
    selected.append('selected prompt')
    press(Keys.ControlC)
    assert copied == ['selected prompt'] and not closed
    selected.clear()
    press(Keys.ControlC)
    assert moves==[((0,),{'fraction':0}),((0,),{'fraction':1})]
    assert toggles==[owner] and closed==[True]


def test_ctrl_slash_switches_the_latest_side_in_both_directions(science_home):
    from threading import Event

    from prompt_toolkit.input.vt100_parser import Vt100Parser
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.widgets import TextArea

    from hermes_cli.pt_input_extras import install_modify_other_keys_aliases
    from science_layer.side_session import TerminalSides
    from science_layer.side_view import bind_keys

    class View:
        visible = False

        def select(self, visible, *, transfer_to=None):
            self.visible = visible

    cli = ScientistCLI.__new__(ScientistCLI)
    cli._app = SimpleNamespace()
    cli._sci_view, cli._sci_seed, cli._resumed = 'main', '', False
    cli._side_view = cli._side_controller = None
    cli._side_deck = TerminalSides(cli, footer=None, composer=None)
    first = SimpleNamespace(view=View(), closed=Event())
    latest = SimpleNamespace(view=View(), closed=Event())
    cli._side_deck.sides.update(first=first, latest=latest)
    cli._side_deck.select(latest)
    cli._side_deck.toggle()

    main_input = TextArea(text='unsent main draft')
    main_keys, side_keys = KeyBindings(), KeyBindings()
    cli._register_extra_tui_keybindings(main_keys, input_area=main_input)
    bind_keys(SimpleNamespace(_side_owner=cli), side_keys)
    install_modify_other_keys_aliases()

    for sequence in ('\x1f', '\x1b[47;5u', '\x1b[47;197u', '\x1b[27;5;47~', '\x1b[17~'):
        presses = []
        parser = Vt100Parser(presses.append)
        parser.feed(sequence)
        parser.flush()
        [press] = presses
        for bindings, visible in ((main_keys, True), (side_keys, False)):
            binding = next(row for row in reversed(bindings.get_bindings_for_keys((press.key,))) if row.filter())
            binding.handler(SimpleNamespace())
            assert latest.view.visible is visible
            assert cli._side_controller is latest and not first.view.visible
        assert main_input.text == 'unsent main draft'


def test_side_modal_summary_paints_only_its_own_transcript(science_home):
    from science_layer.side_view import SideView
    from hermes_cli.cli_transcript_routing import output_scope
    from cli import _cprint
    side=[];main=[]
    view=SideView.__new__(SideView)
    view.surface=SimpleNamespace(_parent_side_controller=SimpleNamespace(emit=side.append))
    ui=ScientistCLI.__new__(ScientistCLI)
    handle=view._key_handler(lambda event:ui._persist_prompt_summary('?', 'Clarify', 'SIDE_ONLY_QUESTION', 'APPROVED'))
    with output_scope(main.append):
        handle(None)
        _cprint('MAIN_ONLY_TEXT')
    assert len(side)==1 and 'SIDE_ONLY_QUESTION' in side[0]
    assert main==['MAIN_ONLY_TEXT']


def test_mouse_reporting_follows_side_visibility_and_preserves_native_setting(science_home,monkeypatch):
    from prompt_toolkit.application import Application
    from prompt_toolkit.filters import Condition
    from prompt_toolkit.input import DummyInput
    from prompt_toolkit.output import DummyOutput
    native={'mouse':False}
    app=Application(input=DummyInput(),output=DummyOutput(),mouse_support=Condition(lambda:native['mouse']))
    monkeypatch.setattr(HermesCLI,'_tui_build_application',lambda *args:app)
    ui=ScientistCLI.__new__(ScientistCLI);ui._side_view=SimpleNamespace(visible=False)
    assert ui._tui_build_application(None,None,None) is app
    readers=(app.mouse_support,app.renderer.mouse_support)
    assert not any(read() for read in readers)
    ui._side_view.visible=True
    assert all(read() for read in readers)
    ui._side_view.visible=False
    assert not any(read() for read in readers)
    native['mouse']=True
    assert all(read() for read in readers)


def test_side_rename_routes_to_its_in_memory_owner(science_home):
    from threading import Event
    from prompt_toolkit.buffer import Buffer
    from science_layer.side_session import SideController

    painted = []
    side = SideController.__new__(SideController)
    side.title = 'Side 1'
    side.closed = Event()
    side.emit = painted.append
    ui = ScientistCLI.__new__(ScientistCLI)
    ui._side_surface, ui._parent_side_controller = True, side
    def save_main(_):
        raise AssertionError('Main title was changed')
    ui._cmd_title = save_main
    composer = Buffer()
    composer.text = '/rename "Analysis and notes"'
    ui._tui_submit_buffer(None, composer)
    assert side.title == ui._get_status_bar_session_title() == 'Analysis and notes'
    assert painted == ['Side renamed to Analysis and notes.'] and not composer.text


def test_selected_side_draft_copies_text_without_modifying_it(science_home):
    from prompt_toolkit.buffer import Buffer
    from prompt_toolkit.selection import SelectionState
    from science_layer.side_view import SideView

    view = SideView.__new__(SideView)
    view.side_buffer = Buffer()
    view.side_buffer.text = 'a side draft'
    view.side_buffer.cursor_position = 6
    view.side_buffer.selection_state = SelectionState(original_cursor_position=2)
    assert view.selected_text() == 'side'
    assert view.side_buffer.text == 'a side draft'
    assert view.side_buffer.selection_state is not None
