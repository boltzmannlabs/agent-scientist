"""Live main/side specialist concurrency, steering, stopping and ownership.

Uses the real CLI, gateway child registry, file tool and persisted run records.
Controlled loopback replies deliberately hold both children until the driver
issues controls through their owning terminal views.
"""
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
import os
import pty
import select
import signal
import subprocess
import threading
import time
import uuid
import sys

from assemble import assemble
from qualification_transport import write

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('launch', ROOT/'distribution/scripts/launch.py')
launch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launch)
try:
    import pyte
except ImportError:
    _, tool_env = launch.environment('candidate')
    code = ("from pathlib import Path;import pm,json;python=pm.ensure_environment('sci-terminal-qualification',"
            "['pyte==0.8.2'],root=Path("+repr(str(ROOT.parent/'environments/terminal-qualification'))+
            "),explicit=True);print('SCI_TERMINAL_PYTHON='+json.dumps(str(python)))")
    ready = subprocess.run([str(launch.interpreter('candidate')), '-c', code],
                           cwd=ROOT.parent/'builds/candidate', env=tool_env,
                           capture_output=True, text=True, check=True)
    python = json.loads(ready.stdout.split('SCI_TERMINAL_PYTHON=')[-1].strip())
    os.execve(python, [python, str(Path(__file__).resolve()), *sys.argv[1:]], tool_env)
state = 'specialist-controls-'+uuid.uuid4().hex[:8]
home, env = launch.environment('candidate', state_set=state)
launch.initialize(home)
requests = []
started = {name: threading.Event() for name in ('alpha', 'beta')}
release = {name: threading.Event() for name in started}


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, value, stream=False):
        if stream:
            message = value['choices'][0]['message']
            delta = {key: field for key, field in message.items() if key != 'role'}
            choices = [{'index': 0, 'delta': {'role': 'assistant', **delta}, 'finish_reason': None}]
            finish = [{'index': 0, 'delta': {}, 'finish_reason': value['choices'][0]['finish_reason']}]
            raw = (''.join('data: '+json.dumps({**value, 'object': 'chat.completion.chunk', 'choices': chunk})+'\n\n'
                           for chunk in (choices, finish))+'data: [DONE]\n\n').encode()
            kind = 'text/event-stream'
        else:
            raw = json.dumps(value).encode()
            kind = 'application/json'
        self.send_response(200)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            # Interrupting a real request may close its owned transport.
            pass

    def do_GET(self):
        self.respond({'data': [{'id': 'specialist-controls', 'context_length': 131072}]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))))
        requests.append(body)
        messages = body.get('messages', [])
        prompt = json.dumps(messages)
        child = next((name for name in started if 'Purpose: CONTROL_'+name.upper() in prompt), None)
        tools = [message for message in messages if message.get('role') == 'tool']
        if child is not None:
            if not tools:
                started[child].set()
                assert release[child].wait(90), 'Driver did not release '+child
                message = {'role': 'assistant', 'tool_calls': [{'index': 0, 'id': 'read-'+child, 'type': 'function',
                           'function': {'name': 'read_file', 'arguments': json.dumps({'path': str(home/'workspace/input.txt')})}}]}
                finish = 'tool_calls'
            else:
                assert 'SCI_APPROVED_CONTROLS_INPUT' in prompt
                if child == 'alpha':
                    assert 'SCI_STEERING_MARKER' in prompt, 'Queued steering never reached the live child'
                message = {'role': 'assistant', 'content': 'SCI_CONTROL_'+child.upper()+'_COMPLETE'}
                finish = 'stop'
        elif tools:
            message = {'role': 'assistant', 'content': 'PARENT_REWRITE_MUST_NOT_REPLACE_CHILD'}
            finish = 'stop'
        else:
            name = 'beta' if 'run beta controls' in prompt else 'alpha'
            names = {tool.get('function', {}).get('name') for tool in body.get('tools', [])}
            arguments = {'specialist': name, 'task': 'Read '+str(home/'workspace/input.txt')+' and report its evidence.'}
            direct = 'sci_specialist_run' in names
            message = {'role': 'assistant', 'tool_calls': [{'index': 0, 'id': 'run-'+name, 'type': 'function',
                       'function': {'name': 'sci_specialist_run' if direct else 'tool_call',
                                    'arguments': json.dumps(arguments if direct else {'name': 'sci_specialist_run', 'arguments': arguments})}}]}
            finish = 'tool_calls'
        self.respond({'id': 'controls-'+str(len(requests)), 'object': 'chat.completion', 'created': 1,
                      'model': 'specialist-controls', 'choices': [{'index': 0, 'message': message, 'finish_reason': finish}],
                      'usage': {'prompt_tokens': 200, 'completion_tokens': 10, 'total_tokens': 210}}, body.get('stream', False))


server = ThreadingHTTPServer(('127.0.0.1', 0), Stub)
threading.Thread(target=server.serve_forever, daemon=True).start()
config = json.loads((home/'config.yaml').read_text())
config.update(model={'provider': 'custom', 'default': 'specialist-controls',
                     'base_url': f'http://127.0.0.1:{server.server_port}/v1', 'api_mode': 'chat_completions'},
              auxiliary={'title': {'enabled': False}}, compression={'enabled': False},
              delegation={'prefix_stagger_seconds': 0}, platform_toolsets={'cli': ['file', 'science_specialists']})
(home/'config.yaml').write_text(json.dumps(config))
(home/'.env').write_text('OPENAI_API_KEY=controlled-specialist-key\n')
(home/'.env').chmod(0o600)
(home/'workspace/input.txt').write_text('SCI_APPROVED_CONTROLS_INPUT\n')
build = assemble('candidate', target=ROOT.parent/'builds'/('specialist-controls-fixture-'+uuid.uuid4().hex[:8]))
write(build, {})
env.update(PYTHONPATH=str(build), HERMES_INSTALL_ROOT=str(build))
setup = '''from plugins.boltzmann.specialists.store import save,Specialist
for name in ('alpha','beta'):
 save(Specialist(name,'CONTROL_'+name.upper(),tools=('read_file',),output='Report the exact evidence marker.'))
'''
output = ''
terminal = pyte.Screen(140, 42)
stream = pyte.Stream(terminal)
checks = []
child = None
master = None
result = {'passed': False, 'home': str(home), 'error': 'Qualification interrupted'}


def pump(timeout=.1):
    global output
    ready, _, _ = select.select([master], [], [], timeout)
    if ready:
        chunk = os.read(master, 65536).decode(errors='replace')
        output += chunk
        stream.feed(chunk)
        (ROOT.parent/'evidence/specialist-controls-live.log').write_text(output)


def wait(needle, start=0, timeout=60):
    deadline = time.monotonic()+timeout
    while time.monotonic() < deadline:
        if needle in output[start:] or needle in '\n'.join(terminal.display):
            return
        if child.poll() is not None:
            raise AssertionError('CLI exited before '+needle)
        pump()
    raise AssertionError('Did not observe '+needle)


def until(predicate, message, timeout=60):
    deadline = time.monotonic()+timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        pump()
    raise AssertionError(message)


def records():
    return {row['specialist']: row for path in (home/'subagent-runs').glob('*.json')
            if (row := json.loads(path.read_text())).get('specialist') in started}


try:
    subprocess.run([str(launch.interpreter('candidate')), '-c', setup], cwd=build, env=env,
                   capture_output=True, text=True, check=True)
    master, slave = pty.openpty()
    import fcntl, struct, termios
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 42, 140, 0, 0))
    child = subprocess.Popen([str(launch.interpreter('candidate')), '-m', 'science_layer.entry', '--cli'],
                             cwd=home/'workspace', env=env, stdin=slave, stdout=slave, stderr=slave,
                             start_new_session=True)
    os.close(slave)
    wait('Welcome to Agent Scientist')
    time.sleep(2)
    os.write(master, ('run alpha controls; read exactly '+str(home/'workspace/input.txt')+'\r').encode())
    until(started['alpha'].is_set, 'Main child never reached its model')
    start = len(output)
    os.write(master, b'\x1f')
    wait('Side · ready', start)
    os.write(master, ('run beta controls; read exactly '+str(home/'workspace/input.txt')+'\r').encode())
    until(started['beta'].is_set, 'Side child never reached its model')
    rows = until(lambda: records() if len(records()) == 2 else None, 'Two live run receipts not saved')
    assert rows['alpha']['parent_session_id'] != rows['beta']['parent_session_id']
    assert all(row['status'] in {'queued', 'running'} for row in rows.values())
    checks.append('main and side specialists run concurrently with different native owners')
    os.write(master, b'\x1f')
    time.sleep(.5)
    start = len(output)
    os.write(master, ('/subagent stop '+rows['beta']['run_id']+'\r').encode())
    wait('"found": false', start)
    checks.append('main cannot stop a child owned by the side conversation')
    start = len(output)
    os.write(master, ('/subagent steer '+rows['alpha']['run_id']+' SCI_STEERING_MARKER\r').encode())
    wait('"status": "queued"', start)
    release['alpha'].set()
    wait('SCI_CONTROL_ALPHA_COMPLETE', start)
    checks.append('steering queued during a model call reaches the child after its tool boundary')
    start = len(output)
    os.write(master, b'\x1f')
    wait('Side · working', start)
    start = len(output)
    os.write(master, ('/subagent stop '+rows['beta']['run_id']+'\r').encode())
    wait('"found": true', start)
    release['beta'].set()
    finished = until(lambda: records() if all(row.get('finished_at') for row in records().values()) else None,
                     'Interrupted/completed run receipts were not finalized')
    assert finished['alpha']['status'] in {'completed', 'complete', 'success'}
    assert finished['beta']['status'] not in {'completed', 'complete', 'success', 'running', 'queued'}
    assert 'SCI_CONTROL_BETA_COMPLETE' not in output
    checks.append('side stop reaches its own child; interrupted result persists without false completion')
    result = {'passed': True, 'home': str(home), 'checks': checks, 'requests': len(requests),
              'statuses': {name: row['status'] for name, row in finished.items()}, 'scientific_jobs': 0}
except Exception as error:
    result = {'passed': False, 'home': str(home), 'checks': checks, 'requests': len(requests), 'error': repr(error)}
finally:
    for event in release.values():
        event.set()
    if child is not None and child.poll() is None:
        os.killpg(child.pid, signal.SIGTERM)
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()
    if master is not None:
        os.close(master)
    server.shutdown()
    server.server_close()
    (ROOT.parent/'evidence/specialist-controls-smoke.json').write_text(json.dumps(result, indent=2)+'\n')
    (ROOT.parent/'evidence/specialist-controls-requests.json').write_text(json.dumps(requests, indent=2)+'\n')
    print(json.dumps(result, indent=2))
raise SystemExit(0 if result['passed'] else 1)
