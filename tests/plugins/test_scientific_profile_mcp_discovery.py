"""Profile creation must exercise the pinned native MCP API, including cancellation."""
from io import StringIO
import json
import sys
import threading
from types import SimpleNamespace

from rich.console import Console


class CreationUI:
    def __init__(self, cli):
        self.cli = cli
        self.messages = []
        self.questions = []
        self.allow_retry = False
        self.retries = 0

    def show(self, text):
        from science_layer.wizards import Wizard
        self.messages.append(str(text))
        Wizard(self.cli).show(text)

    def many(self, title, options, selected=()):
        return ['mcp:controlled'] if title == 'MCP connections' else []

    def choose(self, question, choices):
        self.questions.append(question)
        if ': allowed tools ' in question:
            return 'Done' if any(row.startswith('[selected] approved') for row in choices) else next(row for row in choices if row.startswith('approved —'))
        if question.startswith('Credential '):
            return 'Use existing key from source profile'
        if question.startswith('Optional sources'):
            return 'Done'
        if question.startswith('Activate the new'):
            return 'Stay in current profile'
        if 'setup failed' in question:
            assert self.allow_retry and self.retries < 1, self.messages
            self.retries += 1
            return 'Retry'
        return choices[0]


def test_creation_discovers_real_stdio_tools_and_publishes_only_selected_access(science_home):
    from plugins.boltzmann import profiles
    from plugins.boltzmann.host import profile_scope, read_config, update_config
    from science_layer.profile_wizard import profile_wizard
    from dotenv import dotenv_values
    program = science_home / 'fixture_mcp.py'
    calls = science_home / 'fixture-calls.jsonl'
    program.write_text('''import json,sys
from pathlib import Path
calls=Path(sys.argv[1])
for line in sys.stdin:
 request=json.loads(line);method=request.get('method')
 with calls.open('a') as log:log.write(json.dumps({'method':method})+'\\n')
 if 'id' not in request:continue
 if method=='initialize':
  result={'protocolVersion':request['params']['protocolVersion'],'capabilities':{'tools':{}},'serverInfo':{'name':'controlled','version':'1'}}
 elif method=='tools/list':
  result={'tools':[{'name':name,'description':name+' operation','inputSchema':{'type':'object','properties':{}}} for name in ('approved','not-selected')]}
 elif method=='ping':result={}
 else:raise RuntimeError('No business tool may run')
 print(json.dumps({'jsonrpc':'2.0','id':request['id'],'result':result}),flush=True)
''')
    update_config(lambda cfg: cfg.update(mcp_servers={'controlled': {
        'command': sys.executable, 'args': [str(program), str(calls)], 'connect_timeout': 10,
        'tools': {'include': ['approved', 'not-selected']}}}))
    original = (science_home / 'config.yaml').read_bytes()
    a = profiles.create('source-a')
    b = profiles.create('source-b')
    output = StringIO()
    console = Console(file=output, color_system=None, width=140)
    cache = object()
    cli = SimpleNamespace(_console_print=console.print, _cached_system_prompt=cache)
    for index, owner in enumerate((a, b, a)):
        ui = CreationUI(cli)
        with profile_scope(owner):
            assert profile_wizard(cli, 'ready-' + str(index), ui=ui) is True
        target = science_home / 'profiles' / ('ready-' + str(index))
        assert target.is_dir(), ui.messages
        with profile_scope(target):
            cfg = read_config()
            assert cfg['mcp_servers']['controlled']['tools'] == {'include': ['approved'], 'resources': False, 'prompts': False}
            assert 'mcp-controlled' in cfg['platform_toolsets']['cli']
        assert not any('setup failed' in question for question in ui.questions)
        assert not dotenv_values(target / '.env')
    requests = [json.loads(line)['method'] for line in calls.read_text().splitlines()]
    assert requests.count('initialize') == 3 and requests.count('tools/list') == 3
    assert 'tools/call' not in requests
    assert '[controlled discovery] Started.' in output.getvalue()
    assert (science_home / 'config.yaml').read_bytes() == original
    assert cli._cached_system_prompt is cache


def test_native_probe_errors_are_explained_without_keys_and_cancel_awaits_cleanup(science_home, monkeypatch):
    import asyncio
    from plugins.boltzmann.host import save_secret, update_config
    from science_layer.profile_wizard import profile_wizard
    from tools import mcp_tool_discovery
    from agent.memory_provider import spawn_context_thread
    from agent.secret_scope import current_secret_scope
    secret = 'fixture-private-mcp-key'
    save_secret('FIXTURE_MCP_KEY', secret)
    update_config(lambda cfg: cfg.update(mcp_servers={'controlled': {
        'url': 'https://fixture.example.test/mcp', 'connect_timeout': 10,
        'headers': {'X-Api-Key': '${FIXTURE_MCP_KEY}'}}}))
    original = (science_home / 'config.yaml').read_bytes()
    keys = (science_home / '.env').read_bytes()
    connected = threading.Event()
    cleaned = threading.Event()
    attempts = []
    async def connect(name, config):
        attempts.append(name)
        assert secret in current_secret_scope().values()
        if len(attempts) == 1:
            raise TypeError('Fixture adapter mismatch ' + secret)
        connected.set()
        try:
            await asyncio.Future()
        finally:
            await asyncio.sleep(0)
            cleaned.set()
    monkeypatch.setattr(mcp_tool_discovery, '_connect_server', connect)
    output = StringIO()
    console = Console(file=output, color_system=None, width=140)
    cli = SimpleNamespace(_console_print=console.print)
    ui = CreationUI(cli)
    ui.allow_retry = True
    cancelled = []
    def cancel():
        if connected.wait(10):
            cli._science_cancel.set()
            cancelled.append(True)
    worker = spawn_context_thread(cancel, name='controlled-probe-cancel', daemon=True)
    worker.start()
    try:
        assert profile_wizard(cli, 'cancelled-discovery', ui=ui) is True
    finally:
        worker.join(timeout=12)
    assert cancelled and cleaned.is_set(), ui.messages
    assert attempts == ['controlled', 'controlled']
    assert not (science_home / 'profiles/cancelled-discovery').exists()
    assert any('TypeError' in message and 'adapter mismatch' in message for message in ui.messages)
    assert secret not in output.getvalue() and secret not in str(ui.messages)
    assert '[controlled discovery] Started.' in output.getvalue()
    assert (science_home / 'config.yaml').read_bytes() == original and (science_home / '.env').read_bytes() == keys
