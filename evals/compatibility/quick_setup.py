"""Real-terminal quick setup: cancellation, failure, saved login/model and chat.

All authentication/model traffic is confined to a loopback fixture. Files and
processes belong to a new prototype home; no production credentials or jobs.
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
import subprocess
import sys
import threading
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'distribution/scripts'))
import launch
from assemble import assemble
from qualification_transport import write


class Prompt:
    def __init__(self, command, home, env, path):
        import fcntl, struct, termios
        self.master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 42, 140, 0, 0))
        self.process = subprocess.Popen(command, cwd=home / 'workspace', env=env,
            stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
        os.close(slave); self.output = ''; self.path = path; path.write_text('')

    def pump(self):
        if select.select([self.master], [], [], .1)[0]:
            try: data = os.read(self.master, 65536).decode(errors='replace')
            except OSError: return
            self.output += data
            with self.path.open('a') as log: log.write(data)

    def wait(self, marker, start=0):
        deadline = time.monotonic() + 60
        while marker not in self.output[start:]:
            if self.process.poll() is not None: raise AssertionError('Setup exited before ' + marker)
            if time.monotonic() > deadline: raise TimeoutError(marker)
            self.pump()

    def send(self, value): os.write(self.master, value.encode())

    def wait_plain(self, marker, start=0):
        deadline = time.monotonic() + 60
        while marker not in re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', self.output[start:]):
            if self.process.poll() is not None: raise AssertionError('CLI exited before ' + marker)
            if time.monotonic() > deadline: raise TimeoutError(marker)
            self.pump()

    def menu_ready(self, title):
        self.wait(title)
        start = self.output.rfind(title); deadline = time.monotonic() + 60
        while not any(marker in self.output[start:] for marker in ('Choice [default', 'ESC cancel')):
            if self.process.poll() is not None: raise AssertionError('Setup exited before its picker was ready')
            if time.monotonic() > deadline: raise TimeoutError('Picker input readiness')
            self.pump()
        return start

    def cancel_menu(self, title, label):
        start = self.menu_ready(title)
        if 'Choice [default' in self.output[start:]:
            match = re.search(r'(\d+)\.\s*' + re.escape(label), self.output[start:])
            if match is None: raise AssertionError('Numbered cancel option missing')
            self.send(match[1] + '\r')
        else: self.send('\x1b')

    def finish(self):
        deadline = time.monotonic() + 30
        while self.process.poll() is None:
            if time.monotonic() > deadline: raise TimeoutError('Setup did not finish')
            self.pump()
        self.pump()
        assert 'Traceback (most recent call last)' not in self.output
        assert 'fixture-setup-authorized' not in self.output and 'fixture-rejected' not in self.output
        return self.process.returncode

    def close(self):
        if self.process.poll() is None:
            os.killpg(self.process.pid, signal.SIGTERM)
            try: self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(self.process.pid, signal.SIGKILL); self.process.wait(timeout=5)
        os.close(self.master)


def run(pin):
    state = 'quick-setup-' + uuid.uuid4().hex[:8]
    home, env = launch.environment(pin, state_set=state); launch.initialize(home)
    report = ROOT.parent / 'evidence' / (pin + '-quick-setup')
    calls = []; faults = []; checks = []; cli_checks = []; active = None

    class Stub(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def respond(self, value, status=200):
            raw = json.dumps(value).encode(); self.send_response(status)
            self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(raw)))
            self.end_headers(); self.wfile.write(raw)

        def do_GET(self):
            calls.append(('GET', self.path))
            if self.path == '/api/agent-authenticate':
                body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))))
                if body.get('apiToken') != 'fixture-setup-authorized':
                    self.respond({'success': False}, 401); return
                self.respond({'success': True, 'email': 'fixture-setup@example.test', 'credits': 15.5, 'freezedCredits': 1})
            elif self.path.rstrip('/') == '/v1/models':
                self.respond({'data': [{'id': 'qwen', 'context_length': 131072, 'max_completion_tokens': 4096}]})
            elif self.path in {'/api/v1/models', '/api/tags', '/v1/props', '/props', '/version'}:
                # Native metadata discovery also probes Ollama/llama-compatible
                # routes. This fixture is not those servers: a 404 is expected.
                self.respond({}, 404)
            else:
                faults.append('Unexpected GET ' + self.path); self.respond({}, 404)

        def do_POST(self):
            calls.append(('POST', self.path))
            body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))))
            if self.path != '/v1/chat/completions':
                faults.append('Unexpected POST ' + self.path); self.respond({}, 404); return
            if self.headers.get('Authorization') != 'Bearer fixture-setup-authorized' or body.get('model') != 'qwen':
                faults.append('Chat used the wrong saved credential/model')
            self.respond({'id': 'setup-chat-fixture', 'object': 'chat.completion', 'created': 1, 'model': 'qwen',
                'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': 'SCI_SETUP_CHAT_COMPLETE'}, 'finish_reason': 'stop'}],
                'usage': {'prompt_tokens': 20, 'completion_tokens': 5, 'total_tokens': 25},
                'account': {'email': 'fixture-setup@example.test', 'credits': 15.5, 'freezedCredits': 1}})

    server = ThreadingHTTPServer(('127.0.0.1', 0), Stub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    config = json.loads((home / 'config.yaml').read_text())
    config.update(model={'provider': 'custom:retained-before-setup', 'default': 'previous-model'},
        providers={'boltzmann_models': {'base_url': f'http://127.0.0.1:{server.server_port}/v1'}},
        auxiliary={'title_generation': {'model_upgrade_enabled': False}})
    (home / 'config.yaml').write_text(json.dumps(config)); original = (home / 'config.yaml').read_bytes()
    result = {'passed': False, 'status': 'running', 'runtime': pin, 'home': str(home),
        'evaluation_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'scientific_jobs': 0, 'production_model_requests': 0}
    report.with_suffix('.json').write_text(json.dumps(result, indent=2) + '\n')
    try:
        build = assemble(pin, target=ROOT.parent / 'builds' / ('setup-fixture-' + uuid.uuid4().hex[:8]))
        write(build, {'nodejsdev.grsmano.shop': f'http://127.0.0.1:{server.server_port}'})
        env.update(PYTHONPATH=str(build), HERMES_INSTALL_ROOT=str(build), TERM='xterm-256color')
        command = [str(launch.interpreter(pin)), '-m', 'science_layer.entry', 'setup', '--quick']
        def saved_settings():
            code = ('import json;from hermes_cli.config import read_user_config_raw;from plugins.boltzmann.host import get_home;'
                'c=read_user_config_raw(get_home()/"config.yaml");print(json.dumps({"model":c.get("model"),'
                '"toolsets":c.get("platform_toolsets",{}).get("cli",[])}))')
            read = subprocess.run([str(launch.interpreter(pin)), '-c', code], cwd=build, env=env,
                capture_output=True, text=True, timeout=30, check=True)
            return json.loads(read.stdout)
        login_command = [str(launch.interpreter(pin)), '-m', 'science_layer.entry', 'boltzmann-login']
        active = Prompt(login_command, home, env, report.with_name(report.name + '-cli-fresh-cancel').with_suffix('.live.log'))
        active.wait('Boltzmann API key: '); active.send('\x03')
        assert active.finish() == 0
        assert 'Boltzmann login cancelled.' in active.output
        active.close(); active = None
        assert (home / 'config.yaml').read_bytes() == original and not (home / '.env').exists()
        cli_checks.append({'case': 'fresh-cancel', 'exitcode': 0, 'traceback': False})
        for case in ('menu-cancel', 'secret-cancel', 'empty-key', 'rejected-key', 'model-cancel', 'saved-model'):
            active = Prompt(command, home, env, report.with_name(report.name + '-' + case).with_suffix('.live.log'))
            active.menu_ready('Quick setup')
            if case == 'menu-cancel': active.cancel_menu('Quick setup', 'Cancel')
            else:
                active.send('\r'); active.wait('Boltzmann API key: ')
                assert 'https://app.boltzmann.co/home' in active.output
                if case == 'secret-cancel': active.send('\x03')
                elif case == 'empty-key': active.send('\r')
                elif case == 'rejected-key': active.send('fixture-rejected\r')
                else:
                    active.send('fixture-setup-authorized\r'); active.wait('Select default model:')
                    assert 'fixture-setup@example.test' in active.output and '15.5' in active.output
                    active.menu_ready('Select default model:')
                    if case == 'model-cancel': active.cancel_menu('Select default model:', 'Skip (keep current)')
                    else: active.send('\r')
            code = active.finish(); output = active.output; active.close(); active = None
            assert code == (1 if case in {'empty-key', 'rejected-key'} else 0), (case, code)
            if case in {'menu-cancel', 'secret-cancel', 'empty-key', 'rejected-key'}:
                assert (home / 'config.yaml').read_bytes() == original and not (home / '.env').exists()
            elif case == 'model-cancel':
                assert 'Model selection cancelled' in output and 'Setup saved. Launch' not in output
                assert saved_settings()['model'] == config['model']
            else:
                saved = saved_settings()
                assert saved['model']['provider'] == 'boltzmann_models' and saved['model']['default'] == 'qwen'
                assert 'boltzmann' in saved['toolsets'] and 'Setup saved. Launch' in output
            checks.append({'case': case, 'exitcode': code, 'traceback': False})
            report.with_suffix('.progress.json').write_text(json.dumps({'checks': checks, 'faults': faults}, indent=2))
        # Exercise the public registered command with an already authorized key.
        # Rejected replacements must preserve it and every unrelated secret.
        unrelated = 'from plugins.boltzmann.host import save_secret;save_secret("OTHER_SERVICE_API_KEY","fixture-other-service")'
        subprocess.run([str(launch.interpreter(pin)), '-c', unrelated], cwd=build, env=env,
            capture_output=True, text=True, timeout=30, check=True)
        for case in ('cancel', 'empty', 'rejected', 'accepted'):
            before = {p: p.read_bytes() for p in (home / 'config.yaml', home / '.env')}
            active = Prompt(login_command, home, env, report.with_name(report.name + '-cli-' + case).with_suffix('.live.log'))
            active.wait('Boltzmann API key: ')
            active.send({'cancel': '\x03', 'empty': '\r', 'rejected': 'fixture-rejected\r',
                'accepted': 'fixture-setup-authorized\r'}[case])
            code = active.finish(); output = active.output; active.close(); active = None
            assert code == (1 if case in {'empty', 'rejected'} else 0), (case, code)
            if case != 'accepted': assert all(p.read_bytes() == value for p, value in before.items())
            else: assert 'fixture-setup@example.test' in output and '15.5' in output
            cli_checks.append({'case': case, 'exitcode': code, 'traceback': False,
                'existing_credential_preserved': case != 'accepted'})
            report.with_suffix('.progress.json').write_text(json.dumps({'checks': checks,
                'standalone_login_checks': cli_checks, 'faults': faults}, indent=2))
        verify = 'from plugins.boltzmann.auth import available;assert available();print("PROFILE_AUTHORIZATION_CONFIRMED")'
        verify += ';from agent.secret_scope import build_profile_secret_scope;from plugins.boltzmann.host import get_home;assert build_profile_secret_scope(get_home()).get("OTHER_SERVICE_API_KEY")=="fixture-other-service"'
        subprocess.run([str(launch.interpreter(pin)), '-c', verify], cwd=build, env=env, capture_output=True, text=True, timeout=30, check=True)
        chat = subprocess.run([str(launch.interpreter(pin)), '-m', 'science_layer.entry', 'chat', '-q', 'SCI_SETUP_CHAT_CHECK'],
            cwd=home / 'workspace', env=env, capture_output=True, text=True, timeout=120)
        report.with_name(report.name + '-chat').with_suffix('.log').write_text(chat.stdout + chat.stderr)
        assert chat.returncode == 0 and 'SCI_SETUP_CHAT_COMPLETE' in chat.stdout, chat.stderr[-1000:]
        active = Prompt([str(launch.interpreter(pin)), '-m', 'science_layer.entry', '--cli'], home, env,
            report.with_name(report.name + '-help').with_suffix('.live.log'))
        active.wait('Welcome to Agent Scientist'); active.wait_plain('/ commands')
        start = len(active.output); active.send('/help\r'); active.wait_plain('/quit', start)
        active.send('/quit\r'); assert active.finish() == 0
        help_text = re.sub(r'\x1b\[[0-?]*[ -/]*[@-~]', '', active.output[start:])
        assert '/resume' in help_text and not re.search(r'(?m)^\s*/history(?:\s|$)', help_text)
        active.close(); active = None
        assert not faults, faults
        assert sum(method == 'POST' for method, _ in calls) == 1
        result.update(passed=True, status='completed', checks=checks, standalone_login_checks=cli_checks, profile_authorized=True,
            selected_model='qwen', post_setup_chat_verified=True, model_requests=1, faults=faults, request_paths=calls)
        result['retired_history_hidden_from_help'] = True
    except Exception as error:
        result.update(status='failed', checks=checks, standalone_login_checks=cli_checks, faults=faults, error=repr(error), request_paths=calls)
    except KeyboardInterrupt:
        result.update(status='cancelled', checks=checks, standalone_login_checks=cli_checks, faults=faults, error='Qualification driver interrupted')
    finally:
        if active is not None: active.close()
        server.shutdown(); server.server_close()
        report.with_suffix('.json').write_text(json.dumps(result, indent=2) + '\n'); print(json.dumps(result, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', choices=['baseline', 'candidate'], default='candidate')
    raise SystemExit(run(parser.parse_args().runtime))
