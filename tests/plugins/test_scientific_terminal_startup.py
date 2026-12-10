"""Clean startup must preserve typed input, profile state and the shell's TTY mode."""
from io import StringIO
import importlib.util
import json
import os
from pathlib import Path
import sys
import uuid

import pytest


def test_clean_canvas_and_remote_metadata_do_not_change_profile_state(science_home, monkeypatch):
    from plugins.boltzmann.host import prototype_root
    from science_layer.terminal_startup import prepare_screen, quiet_terminal_input
    module_path = prototype_root() / 'distribution/distribution/scripts/launch.py'
    spec = importlib.util.spec_from_file_location('terminal_startup_launcher', module_path)
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    monkeypatch.setenv('SSH_CONNECTION', '192.0.2.1 12345 192.0.2.2 22')
    monkeypatch.setenv('SSH_CLIENT', '192.0.2.1 12345 22')
    monkeypatch.setenv('SSH_TTY', '/dev/pts/fixture')
    monkeypatch.setenv('BOLTZMANN_API_KEY', 'fixture-shell-key-must-not-travel')
    _, env = launcher.environment('candidate', state_set='startup-' + uuid.uuid4().hex[:8])
    for name in ('SSH_CONNECTION', 'SSH_CLIENT', 'SSH_TTY'):
        assert env[name] == os.environ[name]
    assert 'BOLTZMANN_API_KEY' not in env
    before = (science_home / 'config.yaml').read_bytes()
    class TTY(StringIO):
        def isatty(self): return True
    monkeypatch.setenv('TERM', 'xterm-256color')
    stream = TTY()
    assert prepare_screen(stream) is True
    assert stream.getvalue() == '\x1b[2J\x1b[3J\x1b[H'
    # Redirected output and dumb terminals receive no terminal control bytes.
    plain = StringIO()
    assert prepare_screen(plain) is False and not plain.getvalue()
    monkeypatch.setenv('TERM', 'dumb')
    dumb = TTY()
    assert prepare_screen(dumb) is False and not dumb.getvalue()
    with quiet_terminal_input(False):
        assert (science_home / 'config.yaml').read_bytes() == before
    from contextlib import contextmanager
    from science_layer import entry, terminal_startup
    guarded=[]
    @contextmanager
    def record(enabled=True):
        guarded.append(enabled)
        yield
    monkeypatch.setattr(terminal_startup,'quiet_terminal_input',record)
    monkeypatch.setattr(entry,'_main',lambda args,remaining:remaining)
    for command,expected in ((['model'],False),(['setup','--quick'],False),(['--cli'],True),([],True)):
        monkeypatch.setattr(sys,'argv',['sci-prototype','--sci-view','main',*command])
        assert entry.main()==command and guarded[-1] is expected


def test_startup_waits_for_the_gateway_contract_then_creates_once(monkeypatch):
    from types import SimpleNamespace

    from cli import HermesCLI
    from hermes_cli.gateway_client import DEFAULT_RPC_TIMEOUT, GatewayClientError
    from hermes_cli.gateway_session_store import GatewaySessionStore
    from science_layer.cli import ScientistCLI

    calls = []

    def call(method, **params):
        calls.append((method, params))
        if method == 'runtime.describe':
            # The busy owner answers after the ordinary deadline.
            if params.get('timeout', DEFAULT_RPC_TIMEOUT) <= DEFAULT_RPC_TIMEOUT:
                raise GatewayClientError('Gateway did not answer runtime.describe')
            return {'session_create': {'parameters': ['client_env']}}
        assert method == 'session.create'
        return {'stored_session_id': 'created-chat'}

    connection = SimpleNamespace(call=call, state=lambda sid: SimpleNamespace(adopt_snapshot=lambda data: None))
    store = GatewaySessionStore(connection)
    monkeypatch.setattr('hermes_cli.gateway_chat.shell_client_env', lambda: {'PATH': '/fixture/bin'})
    monkeypatch.setattr(HermesCLI, '_ensure_gateway_session', lambda shell: store.open_session(shell))
    cli = ScientistCLI.__new__(ScientistCLI)
    cli._session_db = store
    cli._resumed = False

    cli._ensure_gateway_session()
    assert [method for method, _ in calls] == ['runtime.describe', 'session.create']
    describe, create = (params for _, params in calls)
    assert describe['timeout'] == create['timeout'] > DEFAULT_RPC_TIMEOUT
    assert create['client_env'] == {'PATH': '/fixture/bin'}
    assert store.current['stored_session_id'] == 'created-chat'
    store.create()
    assert [method for method, _ in calls].count('runtime.describe') == 1
    assert 'timeout' not in calls[-1][1]


@pytest.mark.platforms('posix')
def test_stopped_viewer_stops_launcher_and_foreground_continue_reaps_both():
    import pty
    import signal
    import subprocess
    import time

    import psutil
    from plugins.boltzmann.host import prototype_root

    launcher = prototype_root() / 'distribution/distribution/scripts/launch.py'
    code = """
import os
import runpy
import subprocess
import sys
wait_for_child = runpy.run_path(sys.argv[1])['wait_for_child']
with subprocess.Popen([sys.executable, '-c',
                       'import os, signal; os.kill(os.getpid(), signal.SIGSTOP); raise SystemExit(7)']) as viewer:
    raise SystemExit(wait_for_child(viewer))
"""
    master, slave = pty.openpty()
    try:
        with subprocess.Popen([sys.executable, '-c', code, str(launcher)],
                              stdin=slave, start_new_session=True) as process:
            try:
                wrapper = psutil.Process(process.pid)
                deadline = time.monotonic() + 15
                while wrapper.status() != psutil.STATUS_STOPPED:
                    assert process.poll() is None, 'The launcher exited before the viewer resumed.'
                    assert time.monotonic() < deadline, 'The launcher did not stop with the viewer.'
                    time.sleep(.05)
                [viewer] = wrapper.children()
                assert viewer.status() == psutil.STATUS_STOPPED
                os.killpg(process.pid, signal.SIGCONT)
                assert process.wait(timeout=15) == 7
            finally:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGKILL)
    finally:
        os.close(master)
        os.close(slave)


@pytest.mark.platforms('posix')
def test_real_entry_consumes_late_reply_without_echo_and_restores_shell_on_every_exit(science_home):
    import pty
    import select
    import shutil
    import subprocess
    import termios
    import time
    import hermes_cli
    from tools.environments.local import served_profile_child_env
    from plugins.boltzmann.host import prototype_root, update_config
    (science_home / 'skins').mkdir()
    shutil.copy2(prototype_root() / 'distribution/distribution/branding/neon-theme.yaml', science_home / 'skins/neon-theme.yaml')
    update_config(lambda cfg: cfg.update(display={'skin': 'neon-theme'}))
    before = (science_home / 'config.yaml').read_bytes()
    code = '''import json,sys,termios,time
from pathlib import Path
import hermes_cli.main as native
stage,gate,result,mode=map(Path,sys.argv[1:])
def interactive():
 from science_layer.cli import ScientistCLI
 from hermes_cli.pt_input_extras import install_ignored_terminal_sequences
 from prompt_toolkit import Application
 from prompt_toolkit.buffer import Buffer
 from prompt_toolkit.layout import Layout,Window,BufferControl
 from prompt_toolkit.key_binding import KeyBindings
 from hermes_cli.skin_engine import get_active_skin
 view=ScientistCLI.__new__(ScientistCLI);view._console_print=print
 view._tui_prepare_startup_screen()
 sys.stdout.write('\\x1b[c');sys.stdout.flush()
 stage.write_text(json.dumps({'echo':bool(termios.tcgetattr(0)[3]&termios.ECHO),'skin':get_active_skin().name}))
 deadline=time.monotonic()+20
 while not gate.exists():
  if time.monotonic()>deadline:raise TimeoutError('test gate')
  time.sleep(.02)
 install_ignored_terminal_sequences()
 buffer=Buffer();keys=KeyBindings()
 @keys.add('enter')
 def accept(event):
  result.write_text(buffer.text);event.app.exit()
 Application(layout=Layout(Window(BufferControl(buffer=buffer))),key_bindings=keys,full_screen=False).run()
 if mode.name=='error':raise RuntimeError('controlled startup exit')
native.main=interactive
sys.argv=['sci-prototype','--cli']
from science_layer.entry import main
main()
'''
    for mode in ('normal', 'error'):
        folder = science_home / mode
        folder.mkdir()
        stage, gate, result = (folder / name for name in ('stage.json', 'continue', 'input.txt'))
        env = served_profile_child_env(base=os.environ, target_home=science_home)
        env.update(TERM='xterm-256color', COLORTERM='truecolor')
        for name in ('SSH_CONNECTION', 'SSH_CLIENT', 'SSH_TTY', 'COLORFGBG'):
            env.pop(name, None)
        master, slave = pty.openpty()
        original = termios.tcgetattr(slave)
        os.write(slave, b'OLD SHELL INFORMATION\r\n')
        output = bytearray()
        process = subprocess.Popen([sys.executable, '-c', code, str(stage), str(gate), str(result), mode],
            cwd=Path(hermes_cli.__file__).parent.parent, env=env,
            stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
        def pump():
            if select.select([master], [], [], .05)[0]: output.extend(os.read(master, 65536))
        try:
            deadline = time.monotonic() + 30
            while not stage.exists() and process.poll() is None and time.monotonic() < deadline: pump()
            assert stage.exists(), output.decode(errors='replace')
            metadata = json.loads(stage.read_text())
            assert metadata == {'echo': False, 'skin': 'neon-theme'}
            # Arrives after a probe has stopped reading, before the app starts.
            os.write(master, b'\x1b[?1;2c/help\r')
            gate.write_text('continue')
            deadline = time.monotonic() + 30
            while process.poll() is None and time.monotonic() < deadline: pump()
            assert process.poll() is not None, output.decode(errors='replace')
            while select.select([master], [], [], 0)[0]: output.extend(os.read(master, 65536))
            assert process.returncode == (1 if mode == 'error' else 0), output.decode(errors='replace')
            assert result.read_text() == '/help'
            assert b'^[[?1;2c' not in output and b'[?1;2c' not in output
            assert b'\x1b]11;?' not in output, 'Authored theme must load before native CLI import probes.'
            assert b'\x1b[2J\x1b[3J\x1b[H' in output
            assert b'\n' * 20 not in output
            assert termios.tcgetattr(slave) == original
        finally:
            if process.poll() is None:
                process.kill(); process.wait(timeout=5)
            os.close(master); os.close(slave)
    assert (science_home / 'config.yaml').read_bytes() == before


def test_windows_secret_paste_and_clean_termios_fallback(monkeypatch):
    from io import StringIO as _StringIO
    from hermes_cli import secret_prompt
    from science_layer import terminal_startup

    # Multi-char clipboard chunks mask each char; stray control chars are ignored.
    chunks = iter(['\x16', 'sk-test-1234', '\x01', '\r'])
    output = _StringIO()
    result = secret_prompt._collect_masked_input(lambda: next(chunks), output.write, 'Key: ', mask='*')
    assert result == 'sk-test-1234'
    assert output.getvalue() == 'Key: ' + '*' * len('sk-test-1234') + '\r\n'

    # Simulate missing termios (Windows): error inside block must not chain ModuleNotFoundError.
    orig_import = __builtins__['__import__'] if isinstance(__builtins__, dict) else __builtins__.__import__
    def fake_import(name, *args, **kwargs):
        if name == 'termios':
            raise ImportError('No module named termios')
        return orig_import(name, *args, **kwargs)
    monkeypatch.setattr('builtins.__import__', fake_import)
    class TTY(_StringIO):
        def isatty(self): return True
    monkeypatch.setattr(sys, 'stdin', TTY())
    monkeypatch.setattr(sys, 'stdout', TTY())
    with pytest.raises(RuntimeError) as exc_info:
        with terminal_startup.quiet_terminal_input(True):
            raise RuntimeError('boom')
    assert exc_info.value.__context__ is None
