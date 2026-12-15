"""Explicit viewer moves keep the same live PTY and fence the old terminal."""

import asyncio
import base64
import json
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize(
    ('target', 'timeout_stage', 'expected', 'requests'),
    [(None, 'preflight', None, []), ('saved-chat', 'preflight', 1, []), (None, 'start', 1, ['start']),
     (None, 'older-release', None, []), ('saved-chat', 'older-release', None, [])],
)
def test_foreground_fallback_requires_that_no_background_start_was_sent(
        science_home, monkeypatch, target, timeout_stage, expected, requests):
    import os

    from science_layer import background_chat_launch as launch
    from science_layer.background_chats import BackgroundServiceTimeout

    def ensure_server(home):
        if timeout_stage == 'preflight':
            raise BackgroundServiceTimeout('status timed out')
        if timeout_stage == 'older-release':
            return False

    calls = []

    def request(action, **kwargs):
        calls.append(action)
        raise BackgroundServiceTimeout('startup uncertain')

    tty = SimpleNamespace(isatty=lambda: True)
    monkeypatch.setattr(launch.sys, 'stdin', tty)
    monkeypatch.setattr(launch.sys.stdout, 'isatty', tty.isatty)
    monkeypatch.setattr(launch.os, 'get_terminal_size', lambda: os.terminal_size((120, 32)))
    monkeypatch.setattr(launch, 'ensure_server', ensure_server)
    monkeypatch.setattr(launch, 'request', request)
    monkeypatch.setattr(launch, '_resolve_session', lambda _home, session: session)
    monkeypatch.setattr(launch, 'review_target', lambda *args, **kwargs: None)
    options = SimpleNamespace(sci_transition_id='fixture', sci_background_worker=False,
                              sci_no_daemon=False, sci_view='main', sci_seed='', sci_move_worker=None)
    arguments = ['--cli', '--resume', target] if target else ['--cli']

    assert launch.launch_interactive(options, arguments, science_home) == expected
    assert calls == requests


def test_managed_release_leaves_existing_background_workers_in_place(science_home, tmp_path, monkeypatch):
    from science_layer import background_chats as chats

    release = tmp_path / 'selected'
    release.mkdir()
    (release / '.agsci-release.json').touch()
    monkeypatch.setattr(chats, '__file__', str(release / 'builds/candidate/science_layer/background_chats.py'))
    monkeypatch.setattr(chats.sys, 'executable', str(release / 'environments/current/bin/python'))
    older_python = str(tmp_path / 'previous/environments/older/bin/python')
    monkeypatch.setattr(chats.psutil, 'Process', lambda _: SimpleNamespace(cmdline=lambda: [older_python]))
    monkeypatch.setattr(chats, 'read_server', lambda _: {'pid': 100})
    actions = []
    monkeypatch.setattr(chats, 'request', lambda action, **_: actions.append(action))

    assert chats.ensure_server(science_home) is False
    assert actions == []


def test_review_captures_the_exact_viewer_and_allows_cancellation(science_home, monkeypatch):
    from science_layer import background_chat_launch as launch
    from science_layer.skill_add import Cancelled

    worker = {'id': 'chat-worker', 'viewer_id': 'current-terminal', 'attached': True}
    monkeypatch.setattr(launch, 'find_view_worker', lambda session, home: worker)
    decisions = iter(('Cancel', 'Move viewer'))

    def choose(question, choices):
        assert 'its agent keeps running' in question
        assert choices == ('Cancel', 'Move viewer')
        return next(decisions)

    ui = SimpleNamespace(choose=choose)
    with pytest.raises(Cancelled):
        launch.review_target('live-chat', science_home, ui)
    assert launch.review_target('live-chat', science_home, ui) == {
        'worker': 'chat-worker', 'viewer': 'current-terminal',
    }


@pytest.mark.parametrize('close_code', [4409, 0], ids=['moved', 'detached'])
def test_viewer_removes_previous_chat_scrollback_on_move_only(science_home, monkeypatch, close_code):
    import io
    import os
    import socket

    from science_layer import background_chat_console, background_chat_terminal as terminal

    class Output(io.StringIO):
        def isatty(self):
            return True

    output = Output()
    local, server = socket.socketpair()
    with local, server, monkeypatch.context() as patch:
        server.sendall(b''.join(json.dumps(event).encode() + b'\n' for event in (
            {'attached': 'fixture', 'terminal_activity': True},
            {'output': base64.b64encode(b'OLD_SCI_STATUS_BAR').decode()},
            {'closed': close_code},
            {'output': base64.b64encode(b'LATE_SCI_REDRAW').decode()},
        )))

        class Console:
            stopped = resized = False

            def __enter__(self):
                return self

            def poll(self, sock, *, timeout=None):
                return False, None

            def __exit__(self, *args):
                output.write('COOKED_TERMINAL\n')

        patch.setattr(terminal, 'connect', lambda home: local)
        patch.setattr(terminal.sys, 'stdin', SimpleNamespace(isatty=lambda: True))
        patch.setattr(terminal.sys, 'stdout', output)
        patch.setattr(terminal.os, 'get_terminal_size', lambda: os.terminal_size((120, 32)))
        patch.setattr(background_chat_console, 'terminal_console', lambda outcome: Console())
        terminal.attach('fixture', home=science_home)
        print('SHELL_PROMPT')

    value = output.getvalue()
    cleanup = value.split('OLD_SCI_STATUS_BAR', 1)[1]
    assert '\x1b[2J' in cleanup and '\x1b[23;2t' in cleanup
    assert ('\x1b[3J' in cleanup) == (close_code == 4409)
    if close_code == 4409:
        assert cleanup.index('\x1b[2J') < cleanup.index('\x1b[3J') < cleanup.index('COOKED_TERMINAL')
    assert cleanup.endswith('COOKED_TERMINAL\nSHELL_PROMPT\n')
    assert 'LATE_SCI_REDRAW' not in value


def test_status_stays_responsive_while_the_chat_snapshot_write_is_blocked(science_home, monkeypatch):
    from threading import Event

    from science_layer import background_chat_service as background

    entered, release = Event(), Event()
    written = []

    def stalled_write(path, snapshot, *, mode):
        entered.set()
        assert release.wait(15), 'The status request was blocked by the snapshot write.'
        written.append((path, snapshot, mode))

    monkeypatch.setattr(background, 'atomic_json_write', stalled_write)

    async def exercise():
        service = background.ChatService(science_home)
        service.root.mkdir(parents=True)
        server = await asyncio.start_server(service.handle, '127.0.0.1', 0)
        host, port = server.sockets[0].getsockname()
        try:
            service.persist()
            assert await asyncio.to_thread(entered.wait, 5)
            reader, writer = await asyncio.open_connection(host, port)
            try:
                for frame in ({'home': str(science_home), 'token': service.token}, {'action': 'status'}):
                    writer.write(json.dumps(frame).encode() + b'\n')
                await writer.drain()
                reply = json.loads(await asyncio.wait_for(reader.readline(), 5))
                assert reply == service.snapshot()
                assert written == []
            finally:
                writer.close()
                await writer.wait_closed()
        finally:
            release.set()
            server.close()
            await server.wait_closed()
            if snapshot_writer := getattr(service, '_snapshot_writer', None):
                await asyncio.wait_for(snapshot_writer, 30)
        assert written == [(service.root / 'chats.json', reply, 0o600)]

    asyncio.run(exercise())


@pytest.mark.platforms('posix')
def test_live_viewer_transport_requires_review_of_the_current_terminal(science_home):
    from pathlib import Path
    from tempfile import TemporaryDirectory

    import psutil

    from hermes_cli.pty_session import PtySession
    from science_layer.background_chat_service import ChatService

    async def exercise(socket):
        delivered = asyncio.Queue()

        async def write(data, *, fence, **kwargs):
            fence(lambda: delivered.put_nowait(data))
            return True

        bridge = SimpleNamespace(is_alive=lambda: True, resize=lambda *_: None, write=write)
        session = PtySession('worker', bridge, buffer_cap=4096, read_timeout=0.1)
        service = ChatService(science_home)
        service.root.mkdir(parents=True)
        runtime = psutil.Process()
        service.chats['worker'] = {
            'id': 'worker', 'session_id': 'in-flight', 'pty': session, 'state': 'running',
            'reported': float('inf'), 'process': runtime, 'attach_lock': asyncio.Lock(),
        }
        server = await asyncio.start_unix_server(service.handle, path=socket)
        clients = []

        async def send(writer, **payload):
            writer.write(json.dumps(payload).encode() + b'\n')
            await writer.drain()

        async def read(reader):
            return json.loads(await asyncio.wait_for(reader.readline(), 5))

        async def connect(expected_viewer=None):
            reader, writer = await asyncio.open_unix_connection(socket)
            clients.append(writer)
            await send(writer, home=str(science_home), token=service.token)
            await send(writer, action='attach', id='worker', expected_viewer=expected_viewer)
            return reader, writer

        try:
            first, _ = await connect()
            assert (await read(first))['attached'] == 'worker'
            assert 'output' in await read(first)
            peer = session._ws
            unreviewed, _ = await connect('previous-terminal')
            assert 'changed' in (await read(unreviewed))['error']
            assert session._ws is peer

            moved, writer = await connect(peer.id)
            assert (await read(first))['closed'] == 4409
            assert (await read(moved))['attached'] == 'worker'
            assert 'output' in await read(moved)
            assert session._ws is not peer and service.chats['worker']['pty'] is session
            await send(writer, action='input', data=base64.b64encode(b'continue').decode())
            assert await asyncio.wait_for(delivered.get(), 5) == b'continue'
            with pytest.raises(ValueError, match='viewer changed'):
                await service.detach({'pid': runtime.pid, 'viewer_id': peer.id, 'suspend': True})
            await service.detach({'pid': runtime.pid, 'viewer_id': session._ws.id, 'suspend': True})
            assert await read(moved) == {'closed': 0, 'suspend': True}
            assert session._ws is None and service.chats['worker']['pty'] is session
        finally:
            server.close()
            for writer in clients:
                writer.close()
            for writer in clients:
                await writer.wait_closed()
            await server.wait_closed()

    with TemporaryDirectory(prefix='sci-viewer-') as temporary:
        asyncio.run(exercise(Path(temporary) / 'control.sock'))


@pytest.mark.platforms('posix')
def test_unhandled_service_error_and_pty_failure_return_structured_errors(science_home, monkeypatch):
    from pathlib import Path
    from tempfile import TemporaryDirectory

    from science_layer import background_chat_launch as launch
    from science_layer import background_chats as chats
    from science_layer.background_chat_service import ChatService

    class FakeWinptyError(Exception):
        pass

    async def exercise(socket_path):
        (science_home / 'workspace').mkdir(parents=True, exist_ok=True)
        mode = {'kind': 'winpty'}

        def fake_worker(session_id, cwd, cols, rows, **kwargs):
            if mode['kind'] == 'winpty':
                raise FakeWinptyError('ConPTY failed to spawn')
            raise AssertionError('unexpected spawn')

        service = ChatService(science_home, worker_factory=fake_worker)
        service.root.mkdir(parents=True, exist_ok=True)
        server = await asyncio.start_unix_server(service.handle, path=socket_path)
        server_task = asyncio.create_task(server.serve_forever())

        async def broken_control(_params):
            raise RuntimeError('unexpected internal failure')

        try:
            def wire_client():
                return (socket_path, service.token, str(science_home))

            # 1. worker_factory non-ValueError (e.g. pywinpty WinptyError) -> pty_unavailable JSON frame
            import socket as std_socket
            def roundtrip(payload):
                with std_socket.socket(std_socket.AF_UNIX, std_socket.SOCK_STREAM) as sock:
                    sock.connect(str(socket_path))
                    sock.sendall(json.dumps({'home': str(science_home), 'token': service.token}).encode() + b'\n')
                    sock.sendall(json.dumps(payload).encode() + b'\n')
                    with sock.makefile('rb') as stream:
                        return json.loads(stream.readline())

            reply = await asyncio.to_thread(roundtrip, {'action': 'start', 'cols': 80, 'rows': 24})
            assert reply['pty_unavailable'] is True
            assert 'FakeWinptyError' in reply['error']

            # 2. Unhandled Exception inside control() returns JSON error instead of closing with EOF.
            monkeypatch.setattr(service, 'control', broken_control)
            reply2 = await asyncio.to_thread(roundtrip, {'action': 'status'})
            assert 'RuntimeError: unexpected internal failure' in reply2['error']
        finally:
            server.close()
            server_task.cancel()
            try:
                await server.wait_closed()
            except Exception:
                pass

    with TemporaryDirectory(prefix='sci-err-') as temporary:
        asyncio.run(exercise(Path(temporary) / 'control.sock'))

    # 3. launch_interactive falls back to foreground (None) on fresh chat when PTY unavailable,
    #    and refuses fallback (exit 1) when resuming an existing session.
    tty = SimpleNamespace(isatty=lambda: True)
    monkeypatch.setattr(launch.sys, 'stdin', tty)
    monkeypatch.setattr(launch.sys.stdout, 'isatty', tty.isatty)
    monkeypatch.setattr(launch.os, 'get_terminal_size', lambda *_args: SimpleNamespace(columns=100, lines=30))
    monkeypatch.setattr(launch, 'ensure_server', lambda _home: True)
    monkeypatch.setattr(launch, '_resolve_session', lambda _home, s: s)
    monkeypatch.setattr(launch, 'review_target', lambda *a, **k: None)

    def raise_pty(action, **kwargs):
        raise chats.BackgroundTerminalUnavailable('ConPTY missing')

    monkeypatch.setattr(launch, 'request', raise_pty)
    fresh_opts = SimpleNamespace(sci_transition_id='t1', sci_background_worker=False,
                                 sci_no_daemon=False, sci_view='main', sci_seed='', sci_move_worker=None)
    assert launch.launch_interactive(fresh_opts, ['--cli'], science_home) is None
    assert launch.launch_interactive(fresh_opts, ['--cli', '--resume', 's1'], science_home) == 1


def test_request_disconnect_vs_oversized_and_corrupt_server_record(science_home, monkeypatch):
    from io import BytesIO
    from science_layer import background_chats as chats

    _, root, _ = chats.locations(science_home)
    root.mkdir(parents=True, exist_ok=True)
    (root / 'server.json').write_text('{not valid json', encoding='utf-8')
    assert chats.read_server(science_home) is None

    class FakeSock:
        def __init__(self, payload: bytes):
            self.payload = payload
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def settimeout(self, _):
            pass
        def sendall(self, _):
            pass
        def makefile(self, _mode):
            return BytesIO(self.payload)

    monkeypatch.setattr(chats, 'connect', lambda _home=None: FakeSock(b''))
    with pytest.raises(RuntimeError, match='disconnected before replying') as caught_eof:
        chats.request('start', home=science_home)
    assert 'service.log' in str(caught_eof.value)

    monkeypatch.setattr(chats, 'connect', lambda _home=None: FakeSock(b'x' * (chats.FRAME_LIMIT + 1) + b'\n'))
    with pytest.raises(RuntimeError, match='oversized response'):
        chats.request('start', home=science_home)

    monkeypatch.setattr(chats, 'connect', lambda _home=None: FakeSock(
        json.dumps({'error': 'ConPTY failed', 'pty_unavailable': True}).encode() + b'\n'))
    with pytest.raises(chats.BackgroundTerminalUnavailable, match='ConPTY failed'):
        chats.request('start', home=science_home)
