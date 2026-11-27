"""Model setup owns terminal input temporarily and preserves the live conversation."""
import asyncio
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


@pytest.mark.platforms('posix')
def test_login_real_setup_child_preserves_profile_and_cached_conversation(science_home, monkeypatch):
    import pty
    import select
    import threading
    from prompt_toolkit import Application
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput
    from plugins.boltzmann import profiles
    from plugins.boltzmann.host import profile_scope, read_config, update_config
    from science_layer.cli import ScientistCLI
    from science_layer import model_login
    import cli as facade
    main = science_home
    update_config(lambda cfg: cfg.update(model={'provider': 'openai-codex', 'default': 'old'}))
    a = profiles.create('setup-a')
    b = profiles.create('setup-b')
    source_before = (main / 'config.yaml').read_bytes()
    output = []
    monkeypatch.setattr(facade, '_cprint', lambda *lines: output.extend(lines))
    code = '''import socket
print('controlled setup output ' * 4096,flush=True)
attempts=[]
def blocked(*a,**kw):
 attempts.append(True);raise AssertionError('No network allowed in setup qualification')
socket.socket.connect=blocked
from hermes_cli import main, main_provider_setup
from hermes_cli.auth_model_picker import _save_model_choice
from hermes_cli.config import atomic_config_replace,read_user_config_raw,save_env_value
from hermes_constants import get_hermes_home
from science_layer.entry import main as entry
home=get_hermes_home()
model='fixture-reviewed-default'
def save_model(config, current_model):
 save_env_value('OPENAI_API_KEY', 'fixture-key-from-setup')
 _save_model_choice(model)
main._pick_provider=lambda *a,**kw: 'openai-codex' if home.name == 'setup-a' else None
main._model_flow_openai_codex=save_model
main_provider_setup._main_model_reasoning_efforts=lambda *a: ['low', 'high']
main_provider_setup._prompt_reasoning_effort_selection=lambda *a,**kw: 'high'
if home.name == 'setup-b':
 path=home/'config.yaml';config=read_user_config_raw(path)
 config['model']['default']=model
 atomic_config_replace(path,config)
entry()
assert not attempts
'''
    master, slave = pty.openpty()
    terminal = os.fdopen(os.dup(slave), 'r')
    stopped = threading.Event()
    drained = []
    def drain():
        while not stopped.is_set():
            if select.select([master], [], [], .1)[0]:
                data = os.read(master, 65536)
                if not data: break
                drained.append(data)
    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    monkeypatch.setattr(sys, 'stdin', terminal)
    real_spawn = asyncio.create_subprocess_exec
    spawns = []
    async def spawn(*argv, **kwargs):
        assert list(argv[1:4]) == ['-m', 'science_layer.entry', '--sci-login-result']
        assert kwargs['cwd'] == Path(model_login.__file__).resolve().parents[1]
        spawns.append(kwargs['env']['HERMES_HOME'])
        return await real_spawn(sys.executable, '-c', code, *argv[3:], **kwargs, stdin=slave, stdout=slave, stderr=slave)
    monkeypatch.setattr(asyncio, 'create_subprocess_exec', spawn)
    async def exercise(owner):
        with create_pipe_input() as input_pipe:
            app = Application(input=input_pipe, output=DummyOutput())
            cli = ScientistCLI.__new__(ScientistCLI)
            cli._app=app;cli._agent_running=False;cli._invalidate=lambda:None
            cli.model='active-model'
            cli.agent=SimpleNamespace(system_prompt='frozen-prefix',tools=[{'name':'fixture'}])
            cli.conversation_history=[{'role':'user','content':'Keep this history'}]
            before=json.dumps([vars(cli.agent),cli.conversation_history])
            switch_calls=[]
            def switch(command):
                from agent.secret_scope import get_secret
                from hermes_constants import get_hermes_home
                from hermes_cli.model_switch import parse_model_switch_args
                request = parse_model_switch_args(command.split(maxsplit=1)[1])
                switch_calls.append((get_hermes_home(), app._running_in_terminal, request,
                                     get_secret('OPENAI_API_KEY')))
                cli.model = request.target
            cli._handle_model_switch=switch
            failures=[]
            async def launch():
                try:
                    with profile_scope(owner):
                        await asyncio.to_thread(cli.process_command,'/LOGIN')
                    while getattr(cli,'_login_setup_open',False): await asyncio.sleep(.01)
                    assert json.dumps([vars(cli.agent),cli.conversation_history]) == before
                    if owner == a:
                        assert cli.model=='fixture-reviewed-default', '\n'.join(output)+'\n'+b''.join(drained)[-400:].decode(errors='replace')
                        assert len(switch_calls)==1
                        scope, child_owns_terminal, request, credential = switch_calls[0]
                        assert scope == owner and not child_owns_terminal
                        assert credential == 'fixture-key-from-setup'
                        assert not request.errors and request.is_session
                        assert request.explicit_provider == 'openai-codex'
                        assert request.reasoning_effort == 'high'
                    else:
                        assert cli.model=='active-model'
                        assert not switch_calls
                    with profile_scope(owner):
                        assert read_config()['model']['default']=='fixture-reviewed-default'
                except BaseException as error: failures.append(error)
                finally: app.exit()
            await asyncio.wait_for(app.run_async(pre_run=lambda:app.create_background_task(launch())),timeout=40)
            if failures: raise failures[0]
    try:
        for owner in (a,b,a): asyncio.run(exercise(owner))
        assert spawns==[str(a),str(b),str(a)]
        assert sum('The chat model is unchanged.' in str(line) for line in output)==1
        assert sum(map(len, drained))>=len('controlled setup output ')*4096*3
        assert (main/'config.yaml').read_bytes()==source_before
    finally:
        stopped.set();reader.join(timeout=5)
        terminal.close();os.close(master);os.close(slave)


def test_login_cancellation_reaps_before_input_returns_and_closed_loop_can_retry(monkeypatch):
    from science_layer import model_login
    import cli as facade
    output=[]
    monkeypatch.setattr(facade,'_cprint',lambda *lines:output.extend(lines))
    monkeypatch.setattr(sys,'stdin',SimpleNamespace(isatty=lambda:True))
    async def exercise():
        started=asyncio.Event();tasks=[];released=[]
        process=SimpleNamespace(returncode=None)
        async def wait():
            if process.returncode is None:
                started.set();await asyncio.Event().wait()
            return process.returncode
        process.wait=wait
        process.terminate=lambda:setattr(process,'returncode',-15)
        async def spawn(*args,**kwargs):return process
        @asynccontextmanager
        async def terminal():
            try:yield
            finally:
                assert process.returncode==-15
                released.append(True)
        monkeypatch.setattr(asyncio,'create_subprocess_exec',spawn)
        monkeypatch.setattr('prompt_toolkit.application.in_terminal',terminal)
        app=SimpleNamespace(is_running=True,loop=asyncio.get_running_loop(),
            create_background_task=lambda coro:tasks.append(asyncio.create_task(coro)))
        cli=SimpleNamespace(_app=app,_invalidate=lambda:None)
        model_login.open_model_setup(cli)
        await asyncio.wait_for(started.wait(),timeout=3)
        tasks[0].cancel()
        with pytest.raises(asyncio.CancelledError):await tasks[0]
        assert released and not cli._login_setup_open
    asyncio.run(exercise())
    class ClosedLoop:
        def call_soon_threadsafe(self, callback):raise RuntimeError('loop is closed')
    cli=SimpleNamespace(_app=SimpleNamespace(is_running=True,loop=ClosedLoop()))
    model_login.open_model_setup(cli)
    assert cli._login_setup_open is False
    assert any('No setup process was started' in str(line) for line in output)
