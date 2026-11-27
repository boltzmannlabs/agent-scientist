"""Qualify command suggestions and setup handoffs in a real, isolated terminal."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse
import json
import os
import sys
import threading
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'distribution/scripts'))
import launch
from qualification_transport import write
from conversation_endurance import Terminal, terminal_python


def run(pin, pyte):
    home, env = launch.environment(pin, state_set='command-ui-' + uuid.uuid4().hex[:8])
    launch.initialize(home)
    requests = []; auth_checks = []
    class Stub(BaseHTTPRequestHandler):
        def log_message(self, *args): pass
        def do_GET(self):
            if self.path == '/api/agent-authenticate':
                assert json.loads(self.rfile.read(int(self.headers['Content-Length']))) == {'apiToken': 'fake-command-login-only'}
                auth_checks.append(self.path)
                value = {'success': True, 'email': 'fixture@example.test', 'credits': 8741.000000000045, 'freezedCredits': 595}
            else:
                value = {'data': [{'id': name, 'context_length': 131072, 'max_completion_tokens': 4096}
                                  for name in ('command-fixture', 'qwen', 'glm', 'discoveryrsi', 'codex')]}
            raw = json.dumps(value).encode()
            self.send_response(200); self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)
        def do_POST(self):
            requests.append(self.path)
            self.send_response(503); self.end_headers()
    server = ThreadingHTTPServer(('127.0.0.1', 0), Stub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{server.server_port}'
    config = json.loads((home / 'config.yaml').read_text())
    config.update(model={'provider': 'custom:command-fixture', 'default': 'command-fixture', 'api_mode': 'chat_completions'},
        providers={'command-fixture': {'base_url': url + '/v1', 'api_mode': 'chat_completions', 'key_env': 'SCI_COMMAND_LLM_KEY'}},
        auxiliary={'title_generation': {'model_upgrade_enabled': False}}, platform_toolsets={'cli': ['file']})
    (home / 'config.yaml').write_text(json.dumps(config))
    (home / '.env').write_text('SCI_COMMAND_LLM_KEY=fake-command-only\n'); (home / '.env').chmod(0o600)
    workflow = home / 'skills/boltzmann-random-antibody-generation'
    workflow.mkdir(parents=True)
    (workflow / 'SKILL.md').write_text('---\nname: boltzmann-random-antibody-generation\ndescription: Qualification workflow\n---\nInternal fixture instructions.')
    fixture = home / 'qualification-transports'; fixture.mkdir()
    write(fixture, {host: url for host in ('nodejsdev.grsmano.shop', 'sciagent.boltzmann.co.in', 'nodeapis.boltzmann.co')})
    completions = home / 'completion-observation.json'
    outcomes = home / 'command-observation.json'
    # Observe real events only. User actions still go through the terminal and
    # native input; secret buffers and model messages are never recorded here.
    code = ('from science_layer.cli import ScientistCLI\nimport json,os\nfrom pathlib import Path\n'
        'def save(name,value):\n p=Path(name);t=p.with_suffix(".tmp");t.write_text(json.dumps(value));os.replace(t,p)\n'
        'original=ScientistCLI._tui_build_input_area\n'
        'def build(self):\n'
        ' area=original(self)\n'
        ' def observe(buffer):\n'
        '  if buffer.text.startswith("/"):\n'
        '   rows=buffer.complete_state.completions if buffer.complete_state else []\n'
        '   save(' + repr(str(completions)) + ',{"text":buffer.text,"rows":[r.display_text for r in rows]})\n'
        ' area.buffer.on_completions_changed+=observe\n return area\n'
        'ScientistCLI._tui_build_input_area=build\n'
        'process=ScientistCLI.process_command\n'
        'def command(self,text,*a,**kw):\n'
        ' before=(self.model,self.session_id)\n result=process(self,text,*a,**kw)\n'
        ' save(' + repr(str(outcomes)) + ',{"command":text,"unchanged":before==(self.model,self.session_id)})\n return result\n'
        'ScientistCLI.process_command=command\n'
        'from science_layer.entry import main\nraise SystemExit(main())')
    env['PYTHONPATH'] = str(fixture) + os.pathsep + env['PYTHONPATH']
    env['TERM'] = 'xterm-256color'; env['COLORTERM'] = 'truecolor'; env.pop('NO_COLOR', None)
    report = ROOT.parent / 'evidence' / (pin + '-command-login-ui')
    result = {'passed': False, 'runtime': pin, 'scientific_jobs': 0, 'production_model_requests': 0}
    viewer = None
    try:
        viewer = Terminal([str(launch.interpreter(pin)), '-c', code], env, home, report, pyte)
        viewer.wait('Welcome to Agent Scientist'); viewer.ready('main')
        def hints(text, expected):
            viewer.send(text)
            viewer.until(lambda: completions.exists() and json.loads(completions.read_text())['text'] == text
                and expected <= set(json.loads(completions.read_text())['rows']), 'completion rows for ' + text)
            viewer.settle()
            frame = viewer.screen.display[:]
            viewer.send('\x15'); viewer.settle()
            return frame
        result['model_login_hint_screen'] = hints('/log', {'/login'})
        assert any('/login' in line and 'Sign in with a model provider' in line
                   for line in result['model_login_hint_screen'])
        result['bare_subagent_screen'] = hints('/subagent', {'run', 'show', 'status', 'history', 'stop', 'steer'})
        assert any(line.startswith(' run ') and 'Run a saved specialist' in line for line in result['bare_subagent_screen'])
        result['filtered_subagent_screen'] = hints('/subagent st', {'status', 'stop', 'steer'})
        for action in ('status', 'stop', 'steer'):
            assert any(line.startswith(' ' + action + ' ') for line in result['filtered_subagent_screen'])
        start = len(viewer.output); viewer.send('/login\r')
        viewer.wait('Opening SCI model setup', start); viewer.wait('Boltzmann models —', start)
        viewer.settle()
        result['provider_picker_screen'] = viewer.screen.display[:]
        viewer.send('\x1b'); viewer.wait('SCI model setup closed', start); viewer.ready('main')
        assert 'Unhandled exception' not in viewer.output[start:] and 'Press ENTER to continue' not in viewer.output[start:]
        start = len(viewer.output); viewer.send('/boltzmann_login\r')
        viewer.wait('Boltzmann API key', start); viewer.send('fake-command-login-only\r')
        viewer.wait('Available credits: 8,741.00', start); viewer.wait('Frozen credits: 595.00', start)
        viewer.wait('Boltzmann is saved', start); viewer.settle()
        assert viewer.output[start:].count('Boltzmann account') == 1
        assert 'fake-command-login-only' not in viewer.output
        result['boltzmann_login_screen'] = viewer.screen.display[:]
        viewer.send('2'); viewer.ready('main')
        viewer.until(lambda: outcomes.exists() and json.loads(outcomes.read_text())['command'] == '/boltzmann_login', 'login outcome')
        assert json.loads(outcomes.read_text())['unchanged']
        result['catalog_completion_screen'] = hints('/boltzmann', {'/boltzmann_tools'})
        rows = json.loads(completions.read_text())['rows']
        assert '/boltzmann:tools' not in rows and '/boltzmann-tools' not in rows
        assert not any(row.startswith(('/boltzmann-', '/boltzmann:')) for row in rows)
        assert {'/boltzmann_login', '/boltzmann_tools', '/boltzmann_status'} <= set(rows)
        result['login_alias_completion_screen'] = hints('/add_boltz', {'/boltzmann_login'})
        assert '/add_boltz' not in json.loads(completions.read_text())['rows']
        start = len(viewer.output); viewer.send('/log\r')
        viewer.wait('Opening SCI model setup', start); viewer.wait('Boltzmann models —', start)
        viewer.wait('currently active', start); viewer.settle()
        result['authorized_provider_picker_screen'] = viewer.screen.display[:]
        viewer.send('\x1b'); viewer.wait('SCI model setup closed', start); viewer.ready('main')
        assert 'Unhandled exception' not in viewer.output[start:] and 'Press ENTER to continue' not in viewer.output[start:]
        assert not requests and len(auth_checks) == 1
        result.update(passed=True, bare_and_filtered_suggestions=True, catalog_shortcut_distinct=True,
            model_setup_terminal_handoff=True, account_single_themed_panel=True, credits_two_decimals=True,
            masked_key=True, conversation_unchanged=True, escape_cancel_without_error_prompt=True,
            explicit_boltzmann_provider_label=True, workflow_shortcuts_hidden=True, short_add_alias_removed=True,
            provider_login_description=True)
    except Exception as error:
        result['error'] = repr(error)
        if viewer: result['last_screen'] = viewer.screen.display[:]
    finally:
        if viewer: viewer.close()
        server.shutdown(); server.server_close()
        result.update(model_requests=len(requests), authentication_fixture_requests=len(auth_checks))
        report.with_suffix('.json').write_text(json.dumps(result, indent=2) + '\n')
        print(json.dumps({key: value for key, value in result.items() if not key.endswith('screen')}, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--runtime', choices=['baseline', 'candidate'], default='candidate')
    args = parser.parse_args()
    raise SystemExit(run(args.runtime, terminal_python(__file__)))
