"""Drive native CLI profile creation/update panels in disposable homes.

Model responses and authentication are loopback fixtures. The normal launcher
owns profile handoffs. A separate transport-restricted assembly checks credential
reuse/new-key input without contacting production services or changing real keys.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse
import codecs
import hashlib
import importlib.util
import json
import os
import pty
import re
import select
import signal
import subprocess
import sys
import threading
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'distribution/scripts'))
from assemble import assemble
from qualification_transport import write
spec = importlib.util.spec_from_file_location('launch', ROOT / 'distribution/scripts/launch.py')
launch = importlib.util.module_from_spec(spec); spec.loader.exec_module(launch)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--runtime', choices=['baseline', 'candidate'], default='candidate')
args = parser.parse_args()
try:
    import pyte
except ImportError:
    _, tool_env = launch.environment(args.runtime)
    code = ("from pathlib import Path;import pm,json;python=pm.ensure_environment('sci-terminal-qualification',"
            "['pyte==0.8.2'],root=Path(" + repr(str(ROOT.parent / 'environments/terminal-qualification')) +
            "),explicit=True);print('SCI_TERMINAL_PYTHON='+json.dumps(str(python)))")
    ready = subprocess.run([str(launch.interpreter(args.runtime)), '-c', code], cwd=ROOT.parent / 'builds' / args.runtime,
                           env=tool_env, capture_output=True, text=True, check=True)
    python = json.loads(ready.stdout.split('SCI_TERMINAL_PYTHON=')[-1].strip())
    os.execve(python, [python, str(Path(__file__).resolve()), *sys.argv[1:]], tool_env)

calls = []
requests = []
checks = []
fixture_key = 'profile-wizard-fixture-key'
new_key = 'profile-wizard-new-fixture-key'
rejected_key = 'profile-wizard-rejected-fixture-key'
transient_key = 'profile-wizard-transient-fixture-key'
transient_attempts = 0
auth_statuses = []


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args): pass

    def send_json(self, payload, status=200):
        data = json.dumps(payload).encode(); self.send_response(status)
        self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(data)))
        self.end_headers(); self.wfile.write(data)

    def do_GET(self):
        global transient_attempts
        calls.append(('GET', self.path))
        if self.path == '/api/agent-authenticate':
            body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))))
            key = body.get('apiToken')
            if key == transient_key:
                transient_attempts += 1
                if transient_attempts == 1:
                    auth_statuses.append(503); self.send_json({'success': False}, 503); return
            valid = key in {fixture_key, new_key, transient_key}
            status = 200 if valid else 401; auth_statuses.append(status)
            self.send_json({'success': valid, 'email': 'wizard@example.test', 'credits': 100, 'freezedCredits': 0}, status)
        elif self.path == '/v1/models':
            self.send_json({'data': [{'id': 'sci-profile-check', 'context_length': 131072, 'max_completion_tokens': 1024}]})
        else: self.send_json({}, 404)

    def do_POST(self):
        calls.append(('POST', self.path))
        if self.path != '/v1/chat/completions': self.send_json({}, 404); return
        body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0)))); requests.append(body)
        text = str(next((m.get('content', '') for m in reversed(body.get('messages', [])) if m.get('role') == 'user'), ''))
        answer = next((v for k, v in [('SCI_MAIN_BEFORE', 'SCI_MAIN_BEFORE_DONE'), ('SCI_PROFILE_AFTER', 'SCI_PROFILE_AFTER_DONE'),
                                     ('SCI_MAIN_RETURN', 'SCI_MAIN_RETURN_DONE')] if k in text), 'SCI_PROFILE_AUXILIARY')
        base = {'id': 'profile-' + str(len(requests)), 'object': 'chat.completion', 'created': 1,
                'model': 'sci-profile-check', 'usage': {'prompt_tokens': 100, 'completion_tokens': 10, 'total_tokens': 110}}
        if not body.get('stream'):
            self.send_json({**base, 'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': answer}, 'finish_reason': 'stop'}]}); return
        parts = [{'index': 0, 'delta': {'role': 'assistant', 'content': answer}, 'finish_reason': None},
                 {'index': 0, 'delta': {}, 'finish_reason': 'stop'}]
        data = (''.join('data: ' + json.dumps({**base, 'object': 'chat.completion.chunk', 'choices': [part]}) + '\n\n' for part in parts)
                + 'data: [DONE]\n\n').encode()
        self.send_response(200); self.send_header('Content-Type', 'text/event-stream'); self.send_header('Content-Length', str(len(data)))
        self.end_headers(); self.wfile.write(data)


server = ThreadingHTTPServer(('127.0.0.1', 0), Fixture)
threading.Thread(target=server.serve_forever, daemon=True).start()
origin = f'http://127.0.0.1:{server.server_port}'
state = 'profile-wizard-' + uuid.uuid4().hex[:8]
home, env = launch.environment(args.runtime, state_set=state); launch.initialize(home)
config = json.loads((home / 'config.yaml').read_text())
config.update(model={'provider': 'custom', 'default': 'sci-profile-check', 'base_url': origin + '/v1', 'api_mode': 'chat_completions'},
              compression={'enabled': False}, auxiliary={'title': {'enabled': False}}, platform_toolsets={'cli': ['file']})
(home / 'config.yaml').write_text(json.dumps(config))
(home / '.env').write_text('OPENAI_API_KEY=profile-wizard-llm-fixture\n'); (home / '.env').chmod(0o600)
before_key = (home / '.env').read_bytes()
source = home / 'workspace/approved-reference.md'; source.write_text('Fixture source: not automatically read or uploaded.\n')
report = ROOT.parent / 'evidence' / f'{args.runtime}-profile-wizard-smoke'
child = None
master = None
output = ''
terminal = pyte.Screen(140, 42); stream = pyte.Stream(terminal)
decoder = None


def pump(timeout=.1):
    global output
    ready, _, _ = select.select([master], [], [], timeout)
    if ready:
        chunk = decoder.decode(os.read(master, 65536)); output += chunk; stream.feed(chunk)
        report.with_suffix('.live.log').write_text(output)


def screen(): return '\n'.join(terminal.display)


def until(predicate, label, timeout=60):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate(): return
        if child.poll() is not None: raise AssertionError('CLI exited before ' + label)
        pump()
    raise AssertionError('Did not observe ' + label)


def wait(text, timeout=60): until(lambda: text in screen(), text, timeout)


def send(text): os.write(master, text.encode())


def settings(owner):
    # Native profile publication/config migration may choose YAML formatting.
    # Read it with the runtime's installed parser, not a test-only JSON assumption.
    code = ('import json,sys;sys.path.insert(0,' + repr(str(ROOT.parent/'builds'/args.runtime)) + ');'
            'import hermes_yaml as yaml;print(json.dumps(yaml.safe_load(sys.stdin.read())))')
    result = subprocess.run([str(launch.interpreter(args.runtime)), '-I', '-c', code],
        input=(owner / 'config.yaml').read_text(), capture_output=True, text=True, check=True, env=env)
    return json.loads(result.stdout)


def settle():
    end = time.monotonic() + .2
    while time.monotonic() < end: pump()


def choice(label):
    # Read the current card and use the same radio/checkbox navigation as the user.
    def current_selection():
        text=screen()
        if '╭─ Agent Scientist needs your input' not in text:return None
        panel=text.rsplit('╭─ Agent Scientist needs your input',1)[-1].split('╰',1)[0]
        rows=[]
        for line in panel.splitlines():
            item=line.strip().strip('│').strip()
            match=re.match(r'^(?:([◉○❯])\s+|(?=\[[ x]\]\s+))(.+)$',item)
            if match:rows.append(match.groups())
        selected=next((i for i,(cursor,_) in enumerate(rows) if cursor in ('◉','❯')),None)
        target=next((i for i,(_,title) in enumerate(rows) if label in title),None)
        return (selected,target) if selected is not None and target is not None else None
    settle();until(lambda:current_selection() is not None,'modal choice '+label)
    selected,target=current_selection()
    if selected!=target:
        send(('\x1b[B' if target>selected else '\x1b[A')*abs(target-selected))
    until(lambda: (selection:=current_selection()) is not None and selection[0]==selection[1], 'selection '+label)
    start=len(output);send('\r')
    until(lambda:'? Clarify:' in output[start:],'native choice acknowledgement: '+label)
    settle()


def start(command, environment):
    global child, master, terminal, stream, decoder
    master, slave = pty.openpty()
    import fcntl, struct, termios
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 42, 140, 0, 0))
    terminal = pyte.Screen(140, 42); stream = pyte.Stream(terminal)
    decoder = codecs.getincrementaldecoder('utf-8')(errors='replace')
    child = subprocess.Popen(command, cwd=home / 'workspace', env=environment, stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
    os.close(slave); wait('Welcome to Agent Scientist'); wait('[main]'); settle()


def stop():
    global child, master
    if child is not None and child.poll() is None:
        os.killpg(child.pid, signal.SIGTERM)
        try: child.wait(timeout=10)
        except subprocess.TimeoutExpired: os.killpg(child.pid, signal.SIGKILL); child.wait()
    if master is not None: os.close(master)
    child = None; master = None


def basic_sections(*, plugins=False, exercise_skill_controls=False):
    wait('Scientific skills:')
    if exercise_skill_controls:
        choice('Select all'); choice('Clear selection'); choice('[ ]')
    choice('Done')
    wait('MCP connections:'); choice('Done')
    wait('Plugins (plugin-wide')
    if plugins:
        choice('plugin:boltzmann')
    choice('Done')


def enter_create_key(key):
    choice('Enter new key for this profile')
    wait('New BOLTZMANN_API_KEY for this profile')
    send(key); settle(); assert key not in output
    send('\r'); choice('Validate key')


def new_boltzmann_draft(name, key):
    settle(); send('/Create_profile ' + name + '\r'); basic_sections(plugins=True)
    enter_create_key(key)


def save_creation(activate):
    wait('Optional sources:'); choice('Done')
    choice('Create profile')
    wait('Activate the new profile now?'); choice(activate)


try:
    start([str(ROOT / 'bin/sci-prototype'), '--runtime', args.runtime, '--state-set', state, '--cli'], env)
    send('SCI_MAIN_BEFORE\r'); wait('SCI_MAIN_BEFORE_DONE'); settle()
    send('/Create_profile cancelled-draft\r'); wait('Scientific skills:'); send('\x03')
    until(lambda: 'Profile creation cancelled.' in output, 'cancelled creation')
    assert not (home / 'profiles/cancelled-draft').exists()
    checks.append('real creation cancellation publishes no profile')
    settle(); send('/Create_profile wizard-a\r'); basic_sections(exercise_skill_controls=True)
    wait('Optional sources:'); choice('Add file/folder'); wait('Source path or public HTTPS URL')
    send(str(source) + '\r'); choice('Reference only'); save_creation('Activate now')
    wait('Welcome to Agent Scientist'); wait('wizard-a ❯'); settle()
    target = home / 'profiles/wizard-a'
    assert target.is_dir()
    target_config = settings(target)
    assert len(target_config['science']['skills']) == 1 and target_config['science']['sources'] == [{'reference': str(source), 'access': 'reference-only'}]
    assert target_config['terminal']['cwd'] == str(target / 'workspace')
    assert (target / 'skins/neon-theme.yaml').read_bytes() == (home / 'skins/neon-theme.yaml').read_bytes()
    checks.append('real create/select-all/clear/individual/source/review flow saves selected capabilities and separate native workspace/theme')
    send('SCI_PROFILE_AFTER\r'); wait('SCI_PROFILE_AFTER_DONE'); settle()
    request = next(r for r in requests if r.get('messages', [])[-1].get('content') == 'SCI_PROFILE_AFTER')
    assert 'SCI_MAIN_BEFORE' not in json.dumps(request['messages'])
    policy = (ROOT / 'distribution/branding/SOUL.md').read_text().strip()
    assert policy in (target / 'SOUL.md').read_text()
    assert policy in '\n'.join(str(message.get('content','')) for message in request['messages'] if message.get('role') in {'system','developer'})
    persona_before = (target / 'SOUL.md').read_bytes()
    checks.append('wizard activation starts the actual profile and reuses the reviewed shared model without copied LLM secrets')
    assert 'profile-wizard-llm-fixture' not in ((target / '.env').read_text() if (target / '.env').exists() else '')
    # Cancellation of an update must preserve already saved configuration/history.
    saved = (target / 'config.yaml').read_bytes()
    send('/Update_profile wizard-a\r'); wait('Scientific skills:'); send('\x03'); settle()
    assert (target / 'config.yaml').read_bytes() == saved
    send('/Update_profile wizard-a\r'); wait('Scientific skills: 1 selected;'); choice('Clear selection'); choice('Done')
    wait('MCP connections:'); choice('Done'); wait('Plugins (plugin-wide'); choice('Done')
    wait('Optional sources:'); choice('Done'); wait('Save these profile settings?'); choice('Save')
    until(lambda: settings(target)['science']['skills'] == [], 'updated selection saved')
    choice('Keep current conversation')
    assert settings(target)['science']['sources'] == target_config['science']['sources']
    assert (target / 'SOUL.md').read_bytes() == persona_before
    checks.append('real update preselects prior skills, cancellation preserves them, save disables them and retains sources/history')
    settle(); send('/activate main\r'); wait('Welcome to Agent Scientist'); wait('[main]'); settle()
    send('SCI_MAIN_RETURN\r'); wait('SCI_MAIN_RETURN_DONE')
    request = next(r for r in requests if r.get('messages', [])[-1].get('content') == 'SCI_MAIN_RETURN')
    assert not any(marker in json.dumps(request['messages']) for marker in ('SCI_MAIN_BEFORE', 'SCI_PROFILE_AFTER'))
    assert (home / '.env').read_bytes() == before_key
    checks.append('main → created profile → main starts a fresh main conversation with the original credentials')
    stop()
    # Authenticated service authoring uses the same panels in a fixture-only
    # assembly, rather than redirecting traffic in the distributable runtime.
    build = assemble(args.runtime, target=ROOT.parent / 'builds' / ('wizard-fixture-' + uuid.uuid4().hex[:8]))
    write(build, {'nodeapis.boltzmann.co': origin, 'nodejsdev.grsmano.shop': origin})
    fixture_env = {**env, 'PYTHONPATH': str(build), 'HERMES_INSTALL_ROOT': str(build)}
    setup = subprocess.run([str(launch.interpreter(args.runtime)), '-c',
        "from plugins.boltzmann.onboarding import verify_and_save;assert verify_and_save(token=" + repr(fixture_key) + ").authenticated"],
        cwd=build, env=fixture_env, capture_output=True, text=True, check=True)
    authorized_key = (home / '.env').read_bytes()
    start([str(launch.interpreter(args.runtime)), '-m', 'science_layer.entry', '--cli'], fixture_env)
    send('/Create_profile reuse-boltz\r'); basic_sections(plugins=True)
    choice('Use existing key from source profile'); choice('Validate key')
    save_creation('Stay in current profile')
    reused = home / 'profiles/reuse-boltz'
    assert fixture_key in (reused / '.env').read_text() and (home / '.env').read_bytes() == authorized_key
    assert settings(reused)['science']['modules']
    assert json.loads((reused / 'plugin-data/agent-plugin-boltzmann-07d90381/state.json').read_text())['authorization']
    checks.append('explicit existing-key choice creates a separate private credential and profile-specific authorization receipt')
    new_boltzmann_draft('new-boltz', new_key)
    save_creation('Stay in current profile')
    fresh = home / 'profiles/new-boltz'
    assert new_key in (fresh / '.env').read_text() and fixture_key not in (fresh / '.env').read_text()
    assert (home / '.env').read_bytes() == authorized_key and fixture_key in (reused / '.env').read_text()
    assert not any(method == 'POST' and path != '/v1/chat/completions' for method, path in calls)
    checks.append('masked new-key creation validates against the controlled service without changing sibling credentials or submitting jobs')
    # Retry is an explicitly selected repeat of the read-only authentication
    # check. The failed attempt must not have published any profile files.
    new_boltzmann_draft('retry-boltz',transient_key)
    wait('Choose another credential'); assert not (home / 'profiles/retry-boltz').exists()
    choice('Choose another credential'); enter_create_key(transient_key)
    save_creation('Cancel')
    until(lambda: 'Profile retry-boltz remains saved' in output, 'saved-profile activation cancellation')
    retried = home / 'profiles/retry-boltz'
    assert transient_attempts == 3 and settings(retried)['science']['modules'] == ['*']
    assert transient_key in (retried / '.env').read_text()
    checks.append('explicit authentication retry preserves the draft; cancelling activation honestly retains the saved profile')
    new_boltzmann_draft('replace-boltz',rejected_key)
    wait('Choose another credential'); assert not (home / 'profiles/replace-boltz').exists()
    choice('Choose another credential'); choice('Use existing key from source profile'); choice('Validate key')
    save_creation('Stay in current profile')
    replacement = home / 'profiles/replace-boltz'
    assert fixture_key in (replacement / '.env').read_text() and settings(replacement)['science']['modules']
    checks.append('a rejected new key can be replaced with the explicitly reviewed active-profile key without repeating the selection flow')
    new_boltzmann_draft('remove-boltz',rejected_key)
    wait('Choose another credential'); assert not (home / 'profiles/remove-boltz').exists()
    choice('Remove service'); save_creation('Stay in current profile')
    removed = home / 'profiles/remove-boltz'; removed_cfg = settings(removed)
    assert removed_cfg['science']['modules'] == [] and 'plugin:boltzmann' not in removed_cfg['science']['services']
    assert rejected_key not in ((removed / '.env').read_text() if (removed / '.env').exists() else '')
    checks.append('rejected credentials can remove Boltzmann tools and finish the same reviewed draft without publishing a key or grant')
    retained = {name:(fresh/name).read_bytes() for name in ('config.yaml','.env','SOUL.md','plugin-data/agent-plugin-boltzmann-07d90381/state.json')}
    settle(); send('/Update_profile new-boltz\r'); basic_sections()
    wait('Keep this profile’s saved key'); choice('Enter new profile key'); wait('New profile Boltzmann API key')
    send(rejected_key); settle(); assert rejected_key not in output
    send('\r'); wait('Optional sources:'); choice('Done'); choice('Edit integrations')
    wait('MCP connections:'); choice('Done'); wait('Plugins (plugin-wide'); choice('Done')
    choice('Save'); choice('Validate key and save')
    wait('Choose another credential'); choice('Cancel')
    settle()
    assert {name:(fresh/name).read_bytes() for name in retained} == retained
    assert (home / '.env').read_bytes() == authorized_key
    assert not any(method == 'POST' and path != '/v1/chat/completions' for method,path in calls)
    checks.append('rejected replacement followed by cancellation preserves destination configuration, credentials, authorization and persona byte for byte')
    result = {'passed': True, 'home': str(home), 'checks': checks, 'model_requests': len(requests),
              'authentication_checks': calls.count(('GET', '/api/agent-authenticate')), 'authentication_statuses':auth_statuses,
              'production_jobs': 0, 'credit_deductions': 0}
except Exception as error:
    report.with_suffix('.screen.txt').write_text(screen())
    result = {'passed': False, 'home': str(home), 'checks': checks, 'error': repr(error), 'model_requests': len(requests), 'production_jobs': 0}
finally:
    stop(); server.shutdown(); server.server_close()
    report.with_suffix('.json').write_text(json.dumps(result, indent=2) + '\n')
    report.with_suffix('.requests.json').write_text(json.dumps(requests, indent=2) + '\n')
    print(json.dumps(result, indent=2))
raise SystemExit(0 if result['passed'] else 1)
