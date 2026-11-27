"""Queued CLI inputs retain identity across concurrent drain and interactive edits."""

import asyncio
from types import SimpleNamespace

import pytest

from science_layer.cli_input_queue import PendingInputQueue
from science_layer.cli_queue_picker import QueueView, build_queue_application


def test_pending_identity_preserves_payloads_and_conversation_boundaries():
    from cli import _VoiceInputMessage
    from science_layer.cli import ScientistCLI as SciCLI

    pending = PendingInputQueue()
    cli = SciCLI.__new__(SciCLI)
    cli.session_id = 'a'
    cli._pending_input = pending
    duplicate = 'same message'
    pending.put(duplicate)
    pending.put(duplicate)
    view = QueueView(cli)
    departed, remaining = view.entries
    assert pending.get_nowait() is duplicate
    pending.put(duplicate)
    with pytest.raises(ValueError, match='already started'):
        view.change(departed, 'must not overwrite the next message')
    view.change(remaining, 'edited pending copy')
    assert [entry.value for entry in pending.snapshot()] == ['edited pending copy', duplicate]
    pending.mutate(lambda _: [])
    images = ['image.png']
    pending.put(('original caption', images))
    pending.put(_VoiceInputMessage('spoken original'))
    view.refresh()
    image_entry, voice_entry = view.entries
    view.change(image_entry, 'new caption')
    view.change(voice_entry, 'spoken revision')
    image, voice = [entry.value for entry in pending.snapshot()]
    assert image == ('new caption', images) and image[1] is images
    assert isinstance(voice, _VoiceInputMessage) and voice.text == 'spoken revision'
    view.refresh()
    target = view.entries[0]
    other = PendingInputQueue()
    other.put('profile B input')
    cli.session_id, cli._pending_input = 'b', other
    with pytest.raises(ValueError, match='conversation changed'):
        view.change(target, 'wrong profile')
    assert other.get_nowait() == 'profile B input'
    cli.session_id, cli._pending_input = 'a', pending
    # The existing slash-command mutation path invalidates obsolete picker targets.
    cli._mutate_pending_input(lambda items: items[1:])
    with pytest.raises(ValueError, match='already started'):
        view.change(target, 'must not change the shifted voice entry')
    assert pending.get_nowait() is voice


def test_queue_picker_keys_edit_delete_and_refuse_a_message_claimed_mid_edit(monkeypatch):
    from science_layer.cli import ScientistCLI as SciCLI
    from prompt_toolkit.application import Application
    from prompt_toolkit.application.current import create_app_session
    from prompt_toolkit.data_structures import Size
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.layout import Layout
    from prompt_toolkit.output import DummyOutput
    from prompt_toolkit.widgets import TextArea
    from science_layer import cli_queue_picker
    from hermes_cli.cli_subagent_monitor import SubagentMonitor

    pending = PendingInputQueue()
    pending.put('first')
    pending.put('second')
    cli = SimpleNamespace(session_id='a', _pending_input=pending, agent=None)
    monitor = SubagentMonitor(cli)
    cli._subagent_monitor = monitor
    monitor.refresh()
    monitor.queue_expanded=False
    compact = monitor.dock_text(columns=80, rows=24)
    assert '2 waiting' in compact and 'first · second' in compact and '\n' not in compact
    tight = monitor.dock_text(columns=38, rows=24)
    assert len(tight) <= 38 and 'F9' in tight

    async def run():
        with create_pipe_input() as pipe, create_pipe_input() as picker_pipe:
            output = DummyOutput()
            output.get_size = lambda: Size(rows=12, columns=40)
            rendered = asyncio.Event()
            closed = asyncio.Event()
            children = []

            def build(view, **kwargs):
                app = build_queue_application(view, **kwargs)
                app.after_render += lambda _: rendered.set()
                children.append(app)
                return app

            monkeypatch.setattr(cli_queue_picker, 'build_queue_application', build)
            monkeypatch.setattr('prompt_toolkit.input.create_input', lambda: picker_pipe)
            draft = TextArea(text='unsent draft', multiline=False)
            draft.buffer.cursor_position = 3
            kb = KeyBindings()

            @kb.add('f9')
            def manage(event):
                SciCLI._cmd_queue(cli, '/queue')  # real slash-command dispatch, on the live app loop

            @kb.add('c-q')
            def quit(event):
                event.app.exit()

            with create_app_session(input=pipe, output=output):
                main_app = Application(layout=Layout(draft), key_bindings=kb, full_screen=True)
                cli._app = main_app

                def invalidate():
                    if not monitor.opening:
                        closed.set()
                    main_app.invalidate()

                cli._invalidate = invalidate
                ready = asyncio.Event()
                main_app.after_render += lambda _: ready.set()
                task = asyncio.create_task(main_app.run_async())
                await asyncio.wait_for(ready.wait(), 5)
                pipe.send_text('\x1b[20~')  # F9 opens the queue from the existing composer
                await asyncio.wait_for(rendered.wait(), 5)

                async def send(keys):
                    rendered.clear()
                    picker_pipe.send_text(keys)
                    await asyncio.wait_for(rendered.wait(), 5)

                await send('\r')  # open the first message
                await send('\x01\x0brevised\x13')  # replace and Ctrl+S save
                assert pending.snapshot()[0].value == 'revised'
                await send('\x1b[Bdy')  # select second, Delete, confirm
                assert [entry.value for entry in pending.snapshot()] == ['revised']
                await send('\r')
                assert pending.get_nowait() == 'revised'  # the worker claims this exact entry
                pending.put('new pending message')
                await send('\x13')  # saving an obsolete edit must not replace the new head
                assert pending.snapshot()[0].value == 'new pending message'
                notice = children[0].layout.container.children[-2].content.text()
                assert 'already started' in notice
                picker_pipe.send_text('\x1b')
                await asyncio.wait_for(closed.wait(), 5)
                assert draft.text == 'unsent draft' and draft.buffer.cursor_position == 3
                pipe.send_text('\x11')
                await asyncio.wait_for(task, 5)

    asyncio.run(run())



def test_gateway_adoption_keeps_pending_picker_entries_editable():
    from hermes_cli.cli_session_dock import queued_prompts
    from hermes_cli.gateway_queue import OwnQueueHold
    from hermes_cli.gateway_tools_notify import _put_first

    pending = PendingInputQueue()
    pending.put('Local queued text')
    local, = pending.snapshot()
    _put_first(pending, SimpleNamespace(admission_id='gateway-1'))
    assert queued_prompts(SimpleNamespace(_pending_input=pending)) == ['Local queued text']
    assert pending.get_nowait().admission_id == 'gateway-1'
    _put_first(pending, SimpleNamespace(admission_id='gateway-2'))
    hold = OwnQueueHold('later', SimpleNamespace(info={'running': True}, pending_seq=0), 'gateway-2')
    assert hold.take_gateway_turn(pending).admission_id == 'gateway-2'
    assert pending.snapshot() == [local]
    pending.change(local.id, local.value, 'Edited local text')
    assert pending.get_nowait() == 'Edited local text'


def test_foreground_admission_never_counts_as_a_waiting_message():
    from hermes_cli.cli_session_dock import queued_prompts
    from hermes_cli.gateway_agent import GatewayAgent
    from hermes_cli.gateway_queue import queued_rows
    from tests.hermes_cli.test_gateway_agent import SID, frame
    from tests.hermes_cli.test_gateway_tools_notify import _connected, _idle_cli

    connection, client = _connected()
    try:
        cli = _idle_cli(connection)
        agent = GatewayAgent(connection=connection, session_id=SID)
        client.script = [frame('message.complete', {'text': 'OK', 'outcome': 'completed'})]
        client.result = {'final_response': 'OK'}
        rpc = client.rpc
        visible = []

        async def capture_pending(method, **params):
            if method == 'prompt.submit':
                state = connection.state(SID)
                current = {'admission_id': 'adm-1', 'input_id': params['submission_id'],
                           'status': 'queued', 'sequence': 1, 'text': 'yes'}
                following = {**current, 'admission_id': 'adm-next', 'input_id': 'next', 'sequence': 2}
                for pending in ([current], [current, following]):
                    state.apply_event('session.info', {'pending': pending})
                    visible.append((queued_prompts(cli), queued_rows(cli, cli._session_db)))
            return await rpc(method, **params)

        client.rpc = capture_pending
        assert agent.run_conversation('yes')['final_response'] == 'OK'
        assert visible == [([], []), (['yes'], [('adm-next', 'yes')])]
    finally:
        connection.close()
