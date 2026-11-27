"""Bounded real-CLI endurance across native profile and side-conversation owners.

All inference is a loopback fixture in a separate qualification assembly. No
existing runtime, account, clipboard or scientific service participates.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse
import hashlib
import json
import os
import pty
import re
import select
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'distribution/scripts'
sys.path.insert(0, str(SCRIPTS))
import launch
from assemble import assemble
from qualification_transport import write


def terminal_python(script=None):
    try:
        import pyte
        return pyte
    except ImportError:
        _, env = launch.environment('candidate')
        code = ("from pathlib import Path;import pm,json;python=pm.ensure_environment('sci-terminal-qualification',"
                "['pyte==0.8.2'],root=Path(" + repr(str(ROOT.parent / 'environments/terminal-qualification')) +
                "),explicit=True);print('SCI_TERMINAL_PYTHON='+json.dumps(str(python)))")
        ready = subprocess.run([str(launch.interpreter('candidate')), '-c', code],
            cwd=ROOT.parent / 'builds/candidate', env=env, capture_output=True, text=True, check=True)
        python = json.loads(ready.stdout.split('SCI_TERMINAL_PYTHON=')[-1].strip())
        os.execve(python, [python, str(Path(script or __file__).resolve()), *sys.argv[1:]], env)


class Terminal:
    def __init__(self, command, env, home, report, pyte):
        import fcntl, struct, termios
        self.master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 42, 140, 0, 0))
        self.child = subprocess.Popen(command, cwd=home / 'workspace', env=env,
            stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
        os.close(slave)
        self.output = ''; self.report = report
        report.with_suffix('.live.log').write_text('')
        self.screen = pyte.Screen(140, 42); self.stream = pyte.Stream(self.screen)

    def pump(self, timeout=.1):
        ready, _, _ = select.select([self.master], [], [], timeout)
        if ready:
            data = os.read(self.master, 65536).decode(errors='replace')
            self.output += data; self.stream.feed(data)
            with self.report.with_suffix('.live.log').open('a') as log: log.write(data)

    def until(self, condition, label, timeout=60):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if condition(): return
            if self.child.poll() is not None: raise AssertionError('CLI exited before ' + label)
            self.pump()
        raise AssertionError('Did not observe ' + label)

    def wait(self, text, start=0, timeout=60):
        # Incremental terminal redraws can replace part of an existing line;
        # the resulting visible word need not occur contiguously in raw ANSI.
        self.until(lambda: text in self.output[start:] or text in '\n'.join(self.screen.display), text, timeout)

    def settle(self):
        end = time.monotonic() + .3
        while time.monotonic() < end: self.pump()

    def send(self, text): os.write(self.master, text.encode())

    def ready(self, owner):
        self.until(lambda: f'[{owner}]' in '\n'.join(self.screen.display)
            and any('❯ ' in line for line in self.screen.display), owner + ' composer')
        self.settle()

    def close(self):
        if self.child.poll() is None:
            os.killpg(self.child.pid, signal.SIGTERM)
            try: self.child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(self.child.pid, signal.SIGKILL); self.child.wait(timeout=5)
        os.close(self.master)


def run(pin, pyte):
    state = 'conversation-endurance-' + uuid.uuid4().hex[:8]
    homes = {}; requests = []; faults = []; prefixes = {}; previous = {}; turns = {}; checks = []
    report = ROOT.parent / 'evidence' / (pin + '-conversation-endurance')
    report.with_suffix('.progress.json').write_text(json.dumps({'state_set': state, 'visits': [], 'faults': []}))
    tag_pattern = re.compile(r'SCI_ENDURANCE_([AB])_(MAIN|SIDE)_(\d{3})')

    class Stub(BaseHTTPRequestHandler):
        def log_message(self, *args): pass

        def payload(self, status, data, kind='application/json'):
            raw = data if isinstance(data, bytes) else json.dumps(data).encode()
            self.send_response(status); self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)

        def do_GET(self):
            if self.path.rstrip('/') != '/v1/models': self.payload(404, {}); return
            self.payload(200, {'data': [{'id': 'endurance-fixture', 'context_length': 131072, 'max_completion_tokens': 4096}]})

        def do_POST(self):
            if self.path != '/v1/chat/completions': self.payload(404, {}); return
            body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))))
            requests.append(body); messages = body.get('messages', [])
            user = next((row.get('content', '') for row in reversed(messages) if row.get('role') == 'user'), '')
            match = tag_pattern.search(str(user))
            if not match:
                faults.append('Unexpected inference request without an endurance assignment')
                self.payload(400, {'error': 'Unexpected qualification request'}); return
            owner, lane, number = match.groups(); key = owner + '_' + lane
            if self.headers.get('Authorization') != 'Bearer fixture-endurance-' + owner.lower(): faults.append('Credential crossed profile scope')
            text = json.dumps(messages)
            if 'SCI_ENDURANCE_' + ('B' if owner == 'A' else 'A') + '_' in text: faults.append('History crossed profile scope')
            if lane == 'MAIN' and 'SCI_ENDURANCE_' + owner + '_SIDE_' in text: faults.append('Side history reached the parent')
            prefix = {'system': [m for m in messages if m.get('role') in {'system', 'developer'}], 'tools': body.get('tools', [])}
            if key in prefixes and prefixes[key] != prefix: faults.append('Frozen prompt/tool schema changed for ' + key)
            prefixes.setdefault(key, prefix)
            if key in previous and messages[:len(previous[key])] != previous[key]: faults.append('Retained request prefix changed for ' + key)
            roles = [m['role'] for m in messages if m.get('role') in {'user', 'assistant'}]
            if any(a == b for a, b in zip(roles, roles[1:])): faults.append('Role alternation failed for ' + key)
            marker = owner + '_' + lane + '_' + number
            answer = '\n'.join(f'ROW_{marker}_{index:03d} controlled retained transcript evidence' for index in range(60)) + '\nDONE_' + marker
            previous[key] = messages
            turns.setdefault(key, []).append(number)
            value = {'id': 'endurance-' + str(len(requests)), 'object': 'chat.completion', 'created': 1,
                'model': 'endurance-fixture', 'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': answer}, 'finish_reason': 'stop'}],
                'usage': {'prompt_tokens': len(text) // 4, 'completion_tokens': len(answer) // 4, 'total_tokens': (len(text) + len(answer)) // 4}}
            if not body.get('stream'): self.payload(200, value); return
            chunks = [{'index': 0, 'delta': {'role': 'assistant', 'content': answer}, 'finish_reason': None}]
            end = [{'index': 0, 'delta': {}, 'finish_reason': 'stop'}]
            wire = ''.join('data: ' + json.dumps({**value, 'object': 'chat.completion.chunk', 'choices': part}) + '\n\n' for part in (chunks, end)) + 'data: [DONE]\n\n'
            self.payload(200, wire.encode(), 'text/event-stream')

    server = ThreadingHTTPServer(('127.0.0.1', 0), Stub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    for owner in ('a', 'b'):
        home, env = launch.environment(pin, 'lab-' + owner, state); launch.initialize(home); homes[owner] = home
        config = json.loads((home / 'config.yaml').read_text())
        config.update(model={'provider': 'custom:endurance-fixture', 'default': 'endurance-fixture', 'api_mode': 'chat_completions'},
            providers={'endurance-fixture': {'base_url': f'http://127.0.0.1:{server.server_port}/v1',
                'api_mode': 'chat_completions', 'key_env': 'SCI_ENDURANCE_LLM_KEY'}},
            auxiliary={'title_generation': {'model_upgrade_enabled': False}}, compression={'enabled': False},
            platform_toolsets={'cli': ['file']}, terminal={'backend': 'local', 'cwd': str(home / 'workspace')})
        (home / 'config.yaml').write_text(json.dumps(config))
        (home / '.env').write_text('SCI_ENDURANCE_LLM_KEY=fixture-endurance-' + owner + '\n'); (home / '.env').chmod(0o600)
    keys = {owner: (home / '.env').read_bytes() for owner, home in homes.items()}
    build = assemble(pin, target=ROOT.parent / 'builds' / ('endurance-fixture-' + uuid.uuid4().hex[:8])); write(build, {})
    # Bind transport confinement to each native launcher iteration, including its
    # normal profile handoffs. Only this disposable qualification process changes.
    code = ("import sys;sys.path.insert(0," + repr(str(SCRIPTS)) + ");import launch;native=launch.environment\n"
        "def fixture(*a,**kw):\n home,env=native(*a,**kw);env.update(PYTHONPATH=" + repr(str(build)) +
        ",HERMES_INSTALL_ROOT=" + repr(str(build)) + ");return home,env\nlaunch.environment=fixture\nraise SystemExit(launch.main())")
    _, env = launch.environment(pin, 'lab-a', state)
    command = [str(launch.interpreter(pin)), '-c', code, '--runtime', pin, '--state-set', state, '-p', 'lab-a', '--cli']
    terminal = None; result = {'passed': False, 'status': 'running', 'runtime': pin, 'state_set': state,
        'evaluation_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'scientific_jobs': 0, 'production_model_requests': 0}
    report.with_suffix('.json').write_text(json.dumps(result, indent=2) + '\n')
    counters = {(owner, lane): 0 for owner in ('A', 'B') for lane in ('MAIN', 'SIDE')}
    try:
        terminal = Terminal(command, env, homes['a'], report, pyte)
        terminal.wait('Welcome to Agent Scientist'); terminal.ready('lab-a')
        for visit, owner in enumerate('ABABABA'):
            if visit:
                start = len(terminal.output); terminal.send('/activate lab-' + owner.lower() + '\r')
                terminal.wait('Welcome to Agent Scientist', start); terminal.ready('lab-' + owner.lower())
            for lane in ('MAIN', 'SIDE'):
                if lane == 'SIDE':
                    start = len(terminal.output); terminal.send('\x1f'); terminal.wait('Side · ready', start); terminal.settle()
                for _ in range(4):
                    number = counters[owner, lane]; counters[owner, lane] += 1
                    marker = f'{owner}_{lane}_{number:03d}'; start = len(terminal.output)
                    terminal.send('SCI_ENDURANCE_' + marker + '\r'); terminal.wait('DONE_' + marker, start); terminal.settle()
                    terminal.until(lambda: '/ commands' in '\n'.join(terminal.screen.display), lane + ' idle composer')
                    if faults: raise AssertionError(faults)
                if lane == 'SIDE': terminal.send('\x1f'); terminal.ready('lab-' + owner.lower())
            checks.append({'visit': visit, 'owner': owner, 'requests': len(requests)})
            report.with_suffix('.progress.json').write_text(json.dumps({'state_set': state, 'visits': checks, 'faults': faults}, indent=2))
        saved = json.loads((homes['a'] / 'sci-views.json').read_text())['main_session']
        start = len(terminal.output); terminal.send('/new now\r')
        terminal.until(lambda:'Welcome to Agent Scientist' in terminal.output[start:],'fresh viewer welcome'); terminal.ready('lab-a')
        start = len(terminal.output); terminal.send('/resume ' + saved + '\r')
        terminal.until(lambda: 'Resumed session' in terminal.output[start:], 'native session-switch acknowledgement')
        expected = [prefix + number + suffix for number in turns['A_MAIN']
            for prefix, suffix in [('SCI_ENDURANCE_A_MAIN_', ''), ('ROW_A_MAIN_', '_000'), ('ROW_A_MAIN_', '_059')]]
        terminal.until(lambda: all(token in terminal.output[start:] for token in expected), 'complete retained human transcript')
        terminal.ready('lab-a')
        restored = terminal.output[start:]
        for number in turns['A_MAIN']:
            assert 'SCI_ENDURANCE_A_MAIN_' + number in restored, ('missing retained user', number)
            assert 'ROW_A_MAIN_' + number + '_000' in restored, ('missing retained reply head', number)
            assert 'ROW_A_MAIN_' + number + '_059' in restored, ('missing retained reply tail', number)
        assert 'SCI_ENDURANCE_A_SIDE_' not in restored, 'Side transcript shown by main resume'
        start = len(terminal.output); terminal.send('SCI_ENDURANCE_A_MAIN_999\r'); terminal.wait('DONE_A_MAIN_999', start)
        terminal.ready('lab-a')
        assert not faults, faults
        assert all((home / '.env').read_bytes() == keys[owner] for owner, home in homes.items())
        with sqlite3.connect('file:' + str(homes['a'] / 'state.db') + '?mode=ro', uri=True) as db:
            rows = db.execute('SELECT role, content FROM messages WHERE session_id=?', (saved,)).fetchall()
        for number in turns['A_MAIN']:
            assert sum(role == 'user' and ('SCI_ENDURANCE_A_MAIN_' + number) in str(content) for role, content in rows) == 1
            assert sum(role == 'assistant' and ('DONE_A_MAIN_' + number) in str(content) for role, content in rows) == 1
        result.update(passed=True, status='completed', visits=checks, model_requests=len(requests),
            main_profile_round_trips=3, transcript_lines_returned=60 * len(requests),
            request_prefixes_byte_stable=True, tool_schemas_stable=True, credential_separation_verified=True,
            complete_human_resume_verified=True, retained_main_user_messages=len(turns['A_MAIN']),
            faults=faults, scientific_jobs=0, production_model_requests=0)
    except Exception as error:
        result.update(status='failed', error=repr(error), visits=checks, model_requests=len(requests), faults=faults)
        if terminal is not None: result['last_screen'] = terminal.screen.display
    except KeyboardInterrupt:
        result.update(status='cancelled', error='Qualification driver interrupted', visits=checks,
            model_requests=len(requests), faults=faults)
    finally:
        if terminal is not None: terminal.close()
        server.shutdown(); server.server_close()
        report.with_suffix('.json').write_text(json.dumps(result, indent=2) + '\n')
        report.with_suffix('.requests.json').write_text(json.dumps(requests, indent=2) + '\n')
        print(json.dumps(result, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', choices=['baseline', 'candidate'], default='candidate')
    args = parser.parse_args()
    raise SystemExit(run(args.runtime, terminal_python()))
