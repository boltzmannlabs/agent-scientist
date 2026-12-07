"""Real Enter/arrow/Escape input must never wait for a modal on the UI thread."""
import asyncio
from copy import deepcopy
from queue import Queue
from threading import Event, get_ident
from types import SimpleNamespace

from prompt_toolkit.application import Application
from prompt_toolkit.filters import Condition
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import HSplit, Layout, Window
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.output import DummyOutput
from prompt_toolkit.widgets import TextArea

from agent.memory_provider import spawn_context_thread
from plugins.boltzmann.host import get_home, profile_scope
from plugins.boltzmann.specialists import runtime, store
from science_layer.cli import ScientistCLI
from science_layer.pickers import bind_keys
from tests.waiting import async_wait_until


def terminal(messages):
    cli=ScientistCLI.__new__(ScientistCLI)
    for name in ('connection', 'sudo', 'secret', 'approval', 'slash_confirm', 'model_picker', 'clarify'):
        setattr(cli, '_'+name+'_state', None)
    cli._clarify_freetext=False; cli._clarify_prefill=''; cli._clarify_multi_base=None
    cli._side_surface=False; cli._side_view=None; cli._sci_wizard_open=False; cli._detach_on_exit=False
    cli._tui_multiline_shortcuts=False; cli._attached_images=[]; cli._pending_input=Queue()
    cli._pending_agent_seed=None; cli._agent_running=False; cli.compact=False
    cli._console_print=messages.append
    cli._inline_pastes=lambda buf: None
    cli._ring_bell=lambda **kwargs: None
    cli._persist_prompt_summary=lambda *args: None
    cli.agent=SimpleNamespace(system_prompt='frozen-prefix', tools=[{'name': 'existing'}])
    cli.conversation_history=[{'role': 'user', 'content': 'Preserve the active conversation'}]
    return cli


def test_enter_opens_real_run_modal_and_show_picker_and_escape_releases_worker_a_b_a(science_home, monkeypatch):
    homes=[science_home/name for name in ('a', 'b')]
    for home in homes:
        home.mkdir()
        with profile_scope(home):
            store.save(store.Specialist('reviewer', 'Review fixture '+home.name, tools=()))
            runtime._receipt({'run_id': 'sa-0-00000000', 'specialist': 'reviewer',
                'goal': 'Only '+home.name, 'status': 'completed', 'started_at': 1793770787,
                'result': {'results': [{'status': 'completed', 'exit_reason': 'completed',
                                       'summary': 'EXACT_REPORT_'+home.name}]}})
    messages=[]
    monkeypatch.setattr('cli._cprint', messages.append)

    async def exercise(home):
        with profile_scope(home), create_pipe_input() as pipe:
            cli=terminal(messages); ui_thread=get_ident(); errors=[]; processed=[]; calls=[]
            before=deepcopy((vars(cli.agent), cli.conversation_history))
            original=cli._clarify_callback
            def clarify(questions):
                assert get_ident() != ui_thread, 'Blocking specialist modal executed inside the UI Enter handler'
                return original(questions)
            cli._clarify_callback=clarify
            def call(method, **params):
                assert get_ident() != ui_thread, 'Synchronous gateway request executed inside UI Enter handler'
                assert method == 'subagent.list' and params['session_id'] == 'owner-'+home.name
                calls.append(params)
                return {'subagents': []}
            cli.session_id='owner-'+home.name; cli._session_db=SimpleNamespace(call=call)
            area=TextArea(multiline=True)
            kb=KeyBindings()
            @kb.add('enter')
            def enter(event):
                try: cli._tui_handle_enter(event)
                except BaseException as error:
                    errors.append(error); event.app.exit()
            kb.add('down', filter=Condition(lambda: bool(cli._clarify_state)))(cli._tui_clarify_down)
            kb.add('up', filter=Condition(lambda: bool(cli._clarify_state)))(cli._tui_clarify_up)
            bind_keys(cli, kb)
            frames=[]
            def fragments():
                result=cli._get_clarify_display_fragments()
                if result: frames.append(''.join(text for _, text in result))
                return result
            app=Application(layout=Layout(HSplit([Window(FormattedTextControl(fragments)), area]),
                focused_element=area), key_bindings=kb, input=pipe, output=DummyOutput())
            cli._app=app
            stop=object()
            def process():
                while True:
                    command=cli._pending_input.get()
                    if command is stop: return
                    try: cli._tui_run_slash_input(command)
                    except BaseException as error: errors.append(error)
                    finally: processed.append(command)
            worker=spawn_context_thread(process, name='test-native-command-worker'); worker.start()
            task=asyncio.create_task(app.run_async())
            try:
                await async_wait_until(lambda: app.is_running, timeout=5)
                async def submit(command):
                    area.text=command; pipe.send_text('\r')
                    await async_wait_until(lambda: cli._clarify_state is not None or errors, timeout=5)
                    assert not errors, errors
                for command in ('/subagent history', '/subagent status'):
                    await submit(command)
                    assert cli._sci_wizard_open and cli._clarify_state['questions'][0]['table']
                    await async_wait_until(lambda: any('Subagent '+command.split()[-1] in f for f in frames), timeout=5)
                    if command.endswith('history'):
                        selected=next(i for i, choice in enumerate(cli._clarify_state['choices']) if choice.startswith('sa-0-'))
                        pipe.send_text('\x1b[B'*selected+'\r')
                        await async_wait_until(lambda: cli._clarify_state and
                            cli._clarify_state['question'].startswith('Run sa-0-'), timeout=5)
                        assert any('EXACT_REPORT_'+home.name in value for value in messages)
                    pipe.send_text('\x1b')
                    await async_wait_until(lambda: command in processed and not cli._sci_wizard_open, timeout=5)
                    assert cli._clarify_state is None and area.text == ''
                await submit('/subagent show')
                assert 'Choose a specialist to view' in cli._clarify_state['question']
                pipe.send_text('\r')
                await async_wait_until(lambda: '/subagent show' in processed, timeout=5)
                assert any('Review fixture '+home.name in value for value in messages)
                area.text='/subagent status sa-0-00000000'; pipe.send_text('\r')
                await async_wait_until(lambda: '/subagent status sa-0-00000000' in processed, timeout=5)
                assert not errors and calls and cli._clarify_state is None
                assert before == (vars(cli.agent), cli.conversation_history)
            finally:
                if cli._clarify_state:
                    cli._clarify_state['response_queue'].put(None)
                cli._pending_input.put(stop)
                await asyncio.to_thread(worker.join, 5)
                if app.is_running and not app.is_done: app.exit()
                await asyncio.wait_for(task, 5)
                assert not worker.is_alive()
    for home in (homes[0], homes[1], homes[0]): asyncio.run(exercise(home))


def test_busy_inspection_and_controls_run_off_ui_without_waiting_for_foreground(science_home, monkeypatch):
    messages=[]; monkeypatch.setattr('cli._cprint', messages.append)
    cli=terminal(messages); cli._agent_running=True; cli.session_id='original-conversation'
    entered=Event(); release=Event(); ui_thread=get_ident(); calls=[]; worker_home=[]
    runtime._receipt({'run_id': 'sa-0-00000000', 'specialist': 'reviewer', 'status': 'running',
                      'started_at': 1793770787, 'goal': 'Original assignment'})
    def call(method, **params):
        assert get_ident() != ui_thread, 'Busy control blocked the UI key handler'
        worker_home.append(get_home()); entered.set()
        assert release.wait(5), 'Test did not release controlled runtime response'
        calls.append((method, params))
        return {'subagents': [{'subagent_id': 'sa-0-00000000', 'status': 'running', 'last_tool': 'read_file'}]}
    cli._session_db=SimpleNamespace(call=call)
    from prompt_toolkit.buffer import Buffer
    cli._app=SimpleNamespace(current_buffer=Buffer(), invalidate=lambda: None, is_running=True)
    event=SimpleNamespace(app=cli._app)
    for command, method in (('/subagent history', 'subagent.list'), ('/subagent status', 'subagent.list'),
                            ('/subagent stop sa-0-00000000', 'subagent.interrupt'),
                            ('/subagent steer sa-0-00000000 use supplied input', 'subagent.steer')):
        entered.clear(); release.clear(); cli.session_id='original-conversation'
        cli._app.current_buffer.text=command
        try:
            assert cli._sci_specialist_control(event, command, False)
            assert cli._app.current_buffer.text == '' and entered.wait(5)
            assert cli._pending_input.empty() and cli._clarify_state is None
            # A foreground turn ending or a conversation changing during the
            # roster request cannot turn this worker into a modal or move controls.
            cli._agent_running=False; cli.session_id='next-conversation'
            release.set()
            from tests.waiting import wait_until
            wait_until(lambda: not cli._sci_specialist_control_pending, timeout=5)
            assert calls[-1][0] == method and calls[-1][1]['session_id'] == 'original-conversation'
            assert worker_home[-1] == science_home and not cli._sci_wizard_open
            assert cli._clarify_state is None and not cli._agent_running
        finally:
            release.set()
            cli._agent_running=True
    assert any('Subagent history' in value for value in messages)
    assert any('Subagent status' in value for value in messages)
