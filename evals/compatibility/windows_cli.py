"""Real Windows ConPTY journey using new homes and loopback-only inference.

Run with the installed scientific interpreter on Windows. This intentionally
qualifies Windows itself; it never pretends that a Linux interpreter is Windows.
"""
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import asyncio
import json
import os
import re
import sqlite3
import sys
import threading
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'distribution/scripts'))
import launch
from qualification_transport import write


def run():
    if os.name != 'nt':
        raise RuntimeError('Run this journey on native Windows, not a simulated platform.')
    pin = 'candidate'; state = 'windows-cli-' + uuid.uuid4().hex[:8]
    report = ROOT.parent/'evidence'/('candidate-' + state)
    requests = []; faults = []; homes = {}; prefixes = {}; checks = []
    held=threading.Event(); release=threading.Event()

    class Stub(BaseHTTPRequestHandler):
        def log_message(self, *args): pass

        def send(self, status, value, kind='application/json'):
            raw = value if isinstance(value, bytes) else json.dumps(value).encode()
            self.send_response(status); self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)

        def do_GET(self):
            self.send(200, {'data': [{'id': 'windows-fixture', 'context_length': 131072,
                'max_completion_tokens': 4096}]}) if self.path == '/v1/models' else self.send(404, {})

        def do_POST(self):
            if self.path != '/v1/chat/completions': self.send(404, {}); return
            body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))))
            requests.append(body); messages = body.get('messages', [])
            user = next((m.get('content', '') for m in reversed(messages) if m.get('role') == 'user'), '')
            match = re.search(r'WIN_FIXTURE_([AB])_(MAIN|SIDE)_(\d+)', str(user))
            if not match: self.send(400, {'error': 'Unexpected qualification request'}); return
            owner, lane, number = match.groups(); key = owner + lane
            if self.headers.get('Authorization') != 'Bearer fake-windows-' + owner.lower(): faults.append('Cross-profile credential')
            if 'WIN_FIXTURE_' + ('B' if owner == 'A' else 'A') in json.dumps(messages): faults.append('Cross-profile history')
            prefix = {'system': [m for m in messages if m.get('role') in {'system', 'developer'}], 'tools': body.get('tools', [])}
            if key in prefixes and prefixes[key] != prefix: faults.append('Changed conversation prefix')
            prefixes.setdefault(key, prefix)
            if (owner,lane,number)==('A','MAIN','5'):
                held.set();release.wait(120)
            answer = 'WINDOWSANSWER_' + '_'.join(match.groups())
            value = {'id': 'windows-' + str(len(requests)), 'object': 'chat.completion', 'created': 1,
                'model': 'windows-fixture', 'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': answer}, 'finish_reason': 'stop'}],
                'usage': {'prompt_tokens': 100, 'completion_tokens': 5, 'total_tokens': 105}}
            if not body.get('stream'): self.send(200, value); return
            wire = ''
            for choices in ([{'index': 0, 'delta': {'role': 'assistant', 'content': answer}, 'finish_reason': None}],
                            [{'index': 0, 'delta': {}, 'finish_reason': 'stop'}]):
                wire += 'data: ' + json.dumps({**value, 'object': 'chat.completion.chunk', 'choices': choices}) + '\n\n'
            self.send(200, (wire + 'data: [DONE]\n\n').encode(), 'text/event-stream')

    server = ThreadingHTTPServer(('127.0.0.1', 0), Stub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for owner in ('a', 'b'):
        home, _ = launch.environment(pin, 'win-' + owner, state); launch.initialize(home); homes[owner] = home
        config = json.loads((home/'config.yaml').read_text())
        config.update(model={'provider': 'custom:windows-fixture', 'default': 'windows-fixture', 'api_mode': 'chat_completions'},
            providers={'windows-fixture': {'base_url': f'http://127.0.0.1:{server.server_port}/v1',
                'api_mode': 'chat_completions', 'key_env': 'SCI_WINDOWS_TEST_KEY'}},
            auxiliary={'title_generation': {'model_upgrade_enabled': False}}, compression={'enabled': False},
            platform_toolsets={'cli': ['file']}, terminal={'backend': 'local', 'cwd': str(home/'workspace')})
        (home/'config.yaml').write_text(json.dumps(config), encoding='utf-8')
        (home/'.env').write_text('SCI_WINDOWS_TEST_KEY=fake-windows-' + owner + '\n', encoding='utf-8')
    fixture = homes['a']/'qualification-transports'; fixture.mkdir(); write(fixture, {})
    _, env = launch.environment(pin, 'win-a', state)
    sys.path.insert(0, str(ROOT.parent/'builds'/pin))
    from hermes_cli.win_pty_bridge import WinPtyBridge
    code = ("import sys,os;sys.path.insert(0," + repr(str(ROOT/'distribution/scripts')) + ");import launch;native=launch.environment\n"
        "def fixture(*a,**kw):\n home,env=native(*a,**kw);env['PYTHONPATH']=" + repr(str(fixture)) +
        "+os.pathsep+env['PYTHONPATH'];return home,env\nlaunch.environment=fixture\nraise SystemExit(launch.main())")
    env['PYTHONPATH'] = str(fixture) + os.pathsep + env['PYTHONPATH']
    viewer = None; output = bytearray(); result = {'passed': False, 'platform': sys.platform, 'state_set': state,
        'scientific_jobs': 0, 'production_model_requests': 0}

    def until(predicate, label, timeout=120):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if viewer and (chunk := viewer.read(.05)):
                output.extend(chunk)
                with report.with_suffix('.live.log').open('ab') as log: log.write(chunk)
            if predicate(): return
            if viewer and not viewer.is_alive(): raise AssertionError('CLI exited before ' + label)
        raise AssertionError('Did not observe ' + label)

    def visible(start=0):
        return re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', output[start:].decode('utf-8', errors='replace'))

    def send(text):
        assert asyncio.run(viewer.write(text.encode())), 'ConPTY write failed'

    def command(text):
        send(text); time.sleep(.4); send('\r')

    def ask(owner, lane, number):
        marker = f'{owner}_{lane}_{number}'; start = len(output)
        command('WIN_FIXTURE_' + marker)
        until(lambda: ('WINDOWSANSWER_' + marker) in visible(start), 'reply ' + marker)
        until(lambda: '❯ ' in visible()[-5000:], 'idle composer')
        time.sleep(.5)
        if faults: raise AssertionError(faults)

    try:
        viewer = WinPtyBridge.spawn([str(launch.interpreter(pin)), '-c', code,
            '--runtime', pin, '--state-set', state, '-p', 'win-a', '--cli'], env=env,
            cwd=str(homes['a']/'workspace'), cols=140, rows=42)
        until(lambda: '❯ ' in visible(), 'initial composer', timeout=180)
        ask('A', 'MAIN', 1); checks.append('native Windows chat')
        start = len(output); send('\x1f')
        until(lambda: 'Ctrl+Q' in visible(start), 'side view')
        ask('A', 'SIDE', 1)
        send('\x1f'); time.sleep(.8)
        ask('A', 'MAIN', 2); checks.append('Ctrl+/ side/main with independent history')
        for owner, number in (('B', 1), ('A', 3)):
            start = len(output); command('/activate win-' + owner.lower())
            until(lambda: 'Welcome to Agent Scientist' in visible(start), 'profile activation')
            until(lambda: '❯ ' in visible()[-8000:], 'profile composer')
            ask(owner, 'MAIN', number)
        checks.append('A to B to A profile activation')
        saved = json.loads((homes['a']/'sci-views.json').read_text())['main_session']
        start = len(output); command('/new now')
        until(lambda: 'Welcome to Agent Scientist' in visible(start), 'new conversation')
        start = len(output); command('/resume')
        until(lambda:'Resume conversation' in visible(start) and 'Search:' in visible(start),'SCI resume picker')
        send('WIN_FIXTURE_A_MAIN_1');time.sleep(.4);send('\r')
        until(lambda: 'Resumed session' in visible(start) and 'WINDOWSANSWER_A_MAIN_1' in visible(start)
            and 'WINDOWSANSWER_A_MAIN_3' in visible(start), 'complete retained human resume')
        assert 'WINDOWSANSWER_A_SIDE_1' not in visible(start), 'Resume leaked side history'
        ask('A', 'MAIN', 4); checks.append('SCI live-search resume picker and complete human history')
        with sqlite3.connect(homes['a']/'state.db') as db:
            assert db.execute('SELECT COUNT(*) FROM messages WHERE session_id=? AND role=?', (saved, 'assistant')).fetchone()[0] == 4
        command('WIN_FIXTURE_A_MAIN_5')
        until(held.is_set, 'held gateway request')
        start=len(output);send('\x03')
        until(lambda:'Task is still running' in visible(start), 'SCI running-task menu')
        send('2')
        until(lambda:not viewer.is_alive(), 'background detach')
        viewer.close();viewer=None;release.set()
        def completed():
            with sqlite3.connect(homes['a']/'state.db') as db:
                return bool(db.execute('SELECT 1 FROM messages WHERE session_id=? AND role=? AND content=?',
                    (saved,'assistant','WINDOWSANSWER_A_MAIN_5')).fetchone())
        until(completed,'background completion retained')
        start=len(output)
        viewer=WinPtyBridge.spawn([str(launch.interpreter(pin)), '-c', code,
            '--runtime',pin,'--state-set',state,'-p','win-a','--cli','--resume',saved],
            env=env,cwd=str(homes['a']/'workspace'),cols=140,rows=42)
        until(lambda:'WINDOWSANSWER_A_MAIN_5' in visible(start),'resume after background detach',timeout=180)
        checks.append('Ctrl+C menu background detach preserves the single gateway task and resumed result')
        assert len(requests)==7 and not faults
        result.update(passed=True, checks=checks, model_requests=len(requests), faults=faults)
    except Exception as error:
        result.update(error=repr(error), checks=checks, model_requests=len(requests), faults=faults)
    finally:
        release.set()
        if viewer: viewer.close()
        server.shutdown(); server.server_close()
        report.with_suffix('.log').write_bytes(output)
        report.with_suffix('.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
        print(json.dumps(result, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__': raise SystemExit(run())
