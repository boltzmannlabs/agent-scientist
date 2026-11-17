"""Side painting follows its owning view, including callbacks from plain native threads."""
import threading
from types import SimpleNamespace
from science_layer.cli import ScientistCLI
from cli import HermesCLI


def test_side_stream_and_response_stay_in_side_view_without_ambient_context(science_home,monkeypatch):
    from cli import _cprint
    painted=[]
    ui=ScientistCLI.__new__(ScientistCLI)
    ui._side_surface=True
    ui._side_owner=SimpleNamespace(_side_controller=SimpleNamespace(emit=painted.append))
    monkeypatch.setattr(HermesCLI,'_chat_print_response_panel',lambda self,turn,response:_cprint(response))
    def worker():
        ui._emit_stream_line('Side streamed text')
        ui._chat_print_response_panel(None,'Side final panel')
    thread=threading.Thread(target=worker);thread.start();thread.join(timeout=5)
    assert not thread.is_alive()
    assert painted==['Side streamed text','Side final panel']


def test_side_agent_thread_binds_tool_activity_without_rewriting_main(science_home,monkeypatch):
    from cli import _cprint
    side=[];main=[]
    monkeypatch.setattr(HermesCLI,'_chat_run_agent',lambda self,*args,**kwargs:_cprint('Tool activity'))
    ui=ScientistCLI.__new__(ScientistCLI)
    ui._side_surface=True;ui.session_id='side-fixture';ui._streamed_text_this_turn=''
    ui._side_owner=SimpleNamespace(_side_controller=SimpleNamespace(emit=side.append))
    parent=ScientistCLI.__new__(ScientistCLI);parent._side_surface=False
    from hermes_cli.cli_transcript_routing import output_scope
    with output_scope(main.append):
        thread=threading.Thread(target=ui._chat_run_agent);thread.start();thread.join(timeout=5)
        parent._chat_run_agent()
    assert not thread.is_alive()
    assert side==['Tool activity'] and main==['Tool activity']


def test_side_viewer_owns_queue_and_close_does_not_close_parent(science_home):
    from hermes_cli.gateway_connection import GatewayConnection
    route=lambda:None
    parent=GatewayConnection(connect=route)
    parent.launch_api_key='fixture-launch-key';parent.launch_api_key_typed=True
    side=parent.fork_viewer()
    assert side._connect is route and side.launch_api_key==parent.launch_api_key
    assert side.launch_api_key_typed is True
    parent.events.put('parent result');side.events.put('side result')
    assert parent.events.get_nowait()=='parent result'
    assert side.events.get_nowait()=='side result'
    side.close()
    assert side.final and not parent.final


def test_wrapper_registers_side_scrolling_and_returns_controls_to_parent(science_home,monkeypatch):
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.keys import Keys
    from science_layer import side_session
    moves=[];toggles=[];closed=[]
    view=SimpleNamespace(visible=True,selected_text=lambda:'',transcript=SimpleNamespace(window=SimpleNamespace(move=lambda *a,**kw:moves.append((a,kw)))))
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
    press(Keys.ControlHome);press(Keys.ControlEnd);press(Keys.ControlUnderscore);press(Keys.ControlQ)
    assert moves==[((0,),{'fraction':0}),((0,),{'fraction':1})]
    assert toggles==[owner] and closed==[True]


def test_side_modal_summary_paints_only_its_own_transcript(science_home):
    from science_layer.side_view import SideView
    from hermes_cli.cli_transcript_routing import output_scope
    from cli import _cprint
    side=[];main=[]
    view=SideView.__new__(SideView)
    view.cli=SimpleNamespace(_side_controller=SimpleNamespace(emit=side.append))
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
