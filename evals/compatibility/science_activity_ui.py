"""Exercise SCI's real activity/composer layout without inference or scientific jobs."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse
import json
import os
import sys
import threading
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'distribution/scripts'))
import launch
from conversation_endurance import Terminal, terminal_python
from qualification_transport import write


def run(pin, pyte):
    home, env = launch.environment(pin, state_set='activity-ui-' + uuid.uuid4().hex[:8])
    launch.initialize(home)
    posts = []

    class Stub(BaseHTTPRequestHandler):
        def log_message(self, *args): pass

        def do_GET(self):
            raw = json.dumps({'data': [{'id': 'activity-fixture', 'context_length': 131072}]}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_POST(self):
            posts.append(self.path)
            self.send_response(503)
            self.end_headers()

    server = ThreadingHTTPServer(('127.0.0.1', 0), Stub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    config = json.loads((home / 'config.yaml').read_text())
    config.update(
        model={'provider': 'custom:activity-fixture', 'default': 'activity-fixture', 'api_mode': 'chat_completions'},
        providers={'activity-fixture': {'base_url': f'http://127.0.0.1:{server.server_port}/v1',
            'api_mode': 'chat_completions', 'key_env': 'SCI_ACTIVITY_LLM_KEY'}},
        auxiliary={'title_generation': {'model_upgrade_enabled': False}}, platform_toolsets={'cli': ['file']})
    # Exercise the product adapter even when a profile has inherited modern mode.
    config.setdefault('display', {})['cli_layout'] = 'modern'
    (home / 'config.yaml').write_text(json.dumps(config))
    (home / '.env').write_text('SCI_ACTIVITY_LLM_KEY=qualification-only\n')
    (home / '.env').chmod(0o600)
    secret_before = (home / '.env').read_bytes()
    fixture = home / 'qualification-transports'
    fixture.mkdir()
    write(fixture, {})
    stage = home / 'activity-stage.json'
    gate = home / 'activity-continue'
    report = ROOT.parent / 'evidence' / (pin + '-activity-ui')
    # This qualification-only command drives native display callbacks. It never
    # creates an agent turn, invokes a model, or executes a scientific tool.
    code = '''from science_layer.cli import ScientistCLI
from pathlib import Path
import json, os, time, threading
stage = Path(STAGE)
gate = Path(GATE)
def mark(name, **details):
    temporary = stage.with_suffix('.tmp')
    temporary.write_text(json.dumps(dict(stage=name, **details)))
    os.replace(temporary, stage)
def pause(name):
    gate.unlink(missing_ok=True)
    mark(name, thread=threading.current_thread().name, welcome_dismissed=ui._welcome_animation.dismissed if ui._welcome_animation else None)
    deadline = time.monotonic() + 45
    while not gate.exists():
        if time.monotonic() > deadline: raise TimeoutError(name)
        time.sleep(.05)
original = ScientistCLI.process_command
def command(self, text, **kwargs):
    if text != '/activity_fixture': return original(self, text, **kwargs)
    global ui
    ui = self
    try:
        self._print_user_message_preview('Controlled activity layout fixture')
        self._agent_running = True
        self._on_thinking('(¬‿¬) reasoning...')
        pause('thinking')
        self._on_tool_progress('tool.started', 'read_file', preview='Reading controlled fixture', function_args={'path': 'fixture.txt'})
        pause('tool')
        self._on_tool_progress('tool.completed', 'read_file', duration=.2, result='Controlled fixture only')
        self._on_thinking('')
        mark('clarify')
        response = self._clarify_callback([{'qid': 'layout', 'question': 'Keep this controlled layout?', 'choices': ['Continue', 'Cancel'], 'multi_select': False, 'allow_other': False}])
        self._on_thinking('(¬‿¬) reasoning...')
        pause('continued')
        self._agent_running = False
        self._on_thinking('')
        mark('idle', response=response)
        return True
    except BaseException as error:
        mark('failed', error=repr(error))
        raise
ScientistCLI.process_command = command
from science_layer.entry import main
raise SystemExit(main())
'''.replace('STAGE', repr(str(stage))).replace('GATE', repr(str(gate)))
    env['PYTHONPATH'] = str(fixture) + os.pathsep + env['PYTHONPATH']
    env.update(TERM='xterm-256color', COLORTERM='truecolor')
    env.pop('NO_COLOR', None)
    viewer = None
    frames = []
    result = {'passed': False, 'runtime': pin, 'scientific_jobs': 0, 'production_model_requests': 0}

    def current():
        return json.loads(stage.read_text()) if stage.exists() else {}

    def wait_stage(name):
        viewer.until(lambda: current().get('stage') in (name, 'failed'), name)
        assert current().get('stage') == name, current()
        viewer.settle()

    def capture(name, spinner):
        viewer.until(lambda: any('❯ ' in row for row in viewer.screen.display)
            and any('[main]' in row for row in viewer.screen.display)
            and (not spinner or any(spinner in row for row in viewer.screen.display)), name + ' settled composer')
        viewer.settle()
        rows = viewer.screen.display[:]
        input_row = next(i for i, row in enumerate(rows) if '❯ ' in row)
        status_row = next(i for i, row in enumerate(rows) if '[main]' in row)
        assert status_row > input_row, rows
        top_rule = rows[input_row - 1].strip()
        assert top_rule and set(top_rule) <= set('─━╌┄'), (name, top_rule)
        if spinner:
            activity_row = next(i for i, row in enumerate(rows) if spinner in row)
            assert activity_row < input_row - 2, (name, activity_row, input_row)
            assert not rows[activity_row + 1].strip(), (name, rows)
        else:
            assert all('reasoning...' not in row for row in rows), rows
        assert not any('Window too small' in row for row in rows)
        frames.append({'stage': name, 'screen': rows, 'input_row': input_row, 'status_row': status_row})

    try:
        viewer = Terminal([str(launch.interpreter(pin)), '-c', code], env, home, report, pyte)
        viewer.ready('main')
        viewer.send('/activity_fixture\r')
        wait_stage('thinking')
        viewer.wait('● You: Controlled activity layout fixture', timeout=12)
        capture('thinking', 'reasoning...')
        gate.write_text('continue')
        wait_stage('tool')
        capture('tool', 'Reading controlled fixture')
        gate.write_text('continue')
        wait_stage('clarify')
        viewer.wait('Keep this controlled layout?')
        viewer.wait('↑/↓ choose · Enter confirm · Esc cancel')
        viewer.send('\r')
        wait_stage('continued')
        capture('continued', 'reasoning...')
        gate.write_text('continue')
        wait_stage('idle')
        viewer.until(lambda: any('❯ ' in row for row in viewer.screen.display) and all('msg=interrupt' not in row for row in viewer.screen.display), 'idle composer')
        capture('idle', None)
        assert current()['response']['outcome'] == 'submitted', current()
        assert not posts, posts
        assert (home / '.env').read_bytes() == secret_before
        assert json.loads((home / 'config.yaml').read_text())['display']['cli_layout'] == 'modern'
        result.update(passed=True, frames=frames, model_requests=0, credentials_unchanged=True,
            saved_layout_unchanged=True, separate_activity_row=True, status_below_composer=True)
    except Exception as error:
        result.update(error=repr(error), stage=current(), frames=frames,
            screen=viewer.screen.display if viewer else [], model_requests=len(posts))
    finally:
        if viewer: viewer.close()
        server.shutdown()
        report.with_suffix('.json').write_text(json.dumps(result, indent=2) + '\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--runtime', choices=('candidate', 'baseline'), default='candidate')
    args = parser.parse_args()
    result = run(args.runtime, terminal_python(__file__))
    print(json.dumps({key: value for key, value in result.items() if key not in ('frames', 'screen')}, indent=2))
    raise SystemExit(0 if result['passed'] else 1)
