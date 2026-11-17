"""Twelve named specialists in six overlapping main/side pairs across two homes.

Uses the native CLI/delegation/file tool and loopback model responses. No
external credential, scientific upload/job or existing runtime participates.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'distribution/scripts'))
from assemble import assemble
from qualification_transport import write
import launch
from conversation_endurance import Terminal


def terminal_python():
    try:
        import pyte
        return pyte
    except ImportError:
        _, env = launch.environment('candidate')
        code = ('from pathlib import Path;import pm,json;python=pm.ensure_environment("sci-terminal-qualification",'
            '["pyte==0.8.2"],root=Path(' + repr(str(ROOT.parent / 'environments/terminal-qualification'))
            + '),explicit=True);print("SCI_TERMINAL_PYTHON="+json.dumps(str(python)))')
        ready = subprocess.run([str(launch.interpreter('candidate')), '-c', code],
            cwd=ROOT.parent / 'builds/candidate', env=env, capture_output=True, text=True, check=True)
        python = json.loads(ready.stdout.split('SCI_TERMINAL_PYTHON=')[-1].strip())
        os.execve(python, [python, str(Path(__file__).resolve()), *sys.argv[1:]], env)


def run(pin, pyte):
    state = 'specialist-endurance-' + uuid.uuid4().hex[:8]
    report = ROOT.parent / 'evidence' / (pin + '-specialist-endurance')
    assignments = {(owner, lane, pair): f'{owner.lower()}-{lane.lower()}-{pair:02d}'
        for pair, owner in enumerate('ABABAB') for lane in ('MAIN', 'SIDE')}
    homes = {}; requests = []; faults = []; rounds = []; keys = {}; terminal = None
    started = {key: threading.Event() for key in assignments}
    release = {key: threading.Event() for key in assignments}
    lock = threading.Lock(); live = set(); maximum_live = 0

    def output_marker(key): return 'SCI_MULTI_REPORT_' + '_'.join((key[0], key[1], f'{key[2]:02d}'))

    class Stub(BaseHTTPRequestHandler):
        def log_message(self, *args): pass

        def respond(self, value, stream=False):
            if stream:
                message = value['choices'][0]['message']
                delta = {key: field for key, field in message.items() if key != 'role'}
                chunks = [{'index': 0, 'delta': {'role': 'assistant', **delta}, 'finish_reason': None}]
                end = [{'index': 0, 'delta': {}, 'finish_reason': value['choices'][0]['finish_reason']}]
                raw = (''.join('data: ' + json.dumps({**value, 'object': 'chat.completion.chunk', 'choices': part})
                    + '\n\n' for part in (chunks, end)) + 'data: [DONE]\n\n').encode()
                kind = 'text/event-stream'
            else:
                raw = json.dumps(value).encode(); kind = 'application/json'
            self.send_response(200); self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(raw))); self.end_headers()
            try: self.wfile.write(raw)
            except (BrokenPipeError, ConnectionResetError): pass  # Owned stop can close a live request.

        def do_GET(self):
            self.respond({'data': [{'id': 'specialist-endurance', 'context_length': 131072}]})

        def do_POST(self):
            nonlocal maximum_live
            body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))))
            requests.append(body); messages = body.get('messages', []); prompt = json.dumps(messages)
            child = re.search(r'Purpose: SCI_MULTI_CHILD_([AB])_(MAIN|SIDE)_(\d{2})', prompt)
            user = next((row.get('content', '') for row in reversed(messages) if row.get('role') == 'user'), '')
            match = child or re.search(r'SCI_MULTI_REQUEST_([AB])_(MAIN|SIDE)_(\d{2})', str(user))
            if match is None:
                faults.append('Unexpected model request without an owned assignment')
                self.respond({'error': 'Unexpected qualification request'}); return
            owner, lane, pair = match.groups(); key = owner, lane, int(pair)
            if key not in assignments:
                faults.append('Unknown assignment'); self.respond({'error': 'Unknown assignment'}); return
            if self.headers.get('Authorization') != 'Bearer fixture-specialist-' + owner.lower():
                faults.append('Profile credential crossed request scope')
            other = 'B' if owner == 'A' else 'A'
            if 'SCI_MULTI_REQUEST_' + other + '_' in prompt or 'SCI_MULTI_CHILD_' + other + '_' in prompt:
                faults.append('Profile history or specialist definition crossed scope')
            # The parent retains previous tool exchanges. Only tools after its
            # current user message belong to this assignment; a child is fresh.
            latest_user = max((i for i, row in enumerate(messages) if row.get('role') == 'user'), default=-1)
            scope = messages if child else messages[latest_user + 1:]
            tools = [row for row in scope if row.get('role') == 'tool']
            if child:
                if not tools:
                    with lock:
                        live.add(key); maximum_live = max(maximum_live, len(live))
                    started[key].set()
                    if not release[key].wait(90): faults.append('Driver failed to release ' + str(key))
                    message = {'role': 'assistant', 'tool_calls': [{'index': 0, 'id': 'read-' + assignments[key],
                        'type': 'function', 'function': {'name': 'read_file',
                        'arguments': json.dumps({'path': str(homes[owner] / 'workspace/input.txt')})}}]}
                    finish = 'tool_calls'
                else:
                    if 'SCI_MULTI_INPUT_' + owner not in json.dumps(tools): faults.append('Child did not read its approved input')
                    if key == ('A', 'MAIN', 2) and 'SCI_MULTI_STEER' not in prompt: faults.append('Queued steering was lost')
                    marker = output_marker(key)
                    answer = '\n'.join([marker + '_HEAD', *[f'{marker} evidence line {n:02d}' for n in range(40)], marker + '_TAIL'])
                    message = {'role': 'assistant', 'content': answer}; finish = 'stop'
                    with lock: live.discard(key)
            elif tools:
                message = {'role': 'assistant', 'content': 'PARENT_REWRITE_MUST_NEVER_BE_SHOWN'}; finish = 'stop'
            else:
                names = {row.get('function', {}).get('name') for row in body.get('tools', [])}
                direct = 'sci_specialist_run' in names
                args = {'specialist': assignments[key], 'task': 'Read the exact file '
                    + str(homes[owner] / 'workspace/input.txt') + ' and report all evidence lines.'}
                message = {'role': 'assistant', 'tool_calls': [{'index': 0, 'id': 'run-' + assignments[key],
                    'type': 'function', 'function': {'name': 'sci_specialist_run' if direct else 'tool_call',
                    'arguments': json.dumps(args if direct else {'name': 'sci_specialist_run', 'arguments': args})}}]}
                finish = 'tool_calls'
            self.respond({'id': 'multi-' + str(len(requests)), 'object': 'chat.completion', 'created': 1,
                'model': 'specialist-endurance', 'choices': [{'index': 0, 'message': message, 'finish_reason': finish}],
                'usage': {'prompt_tokens': 200, 'completion_tokens': 100, 'total_tokens': 300}}, body.get('stream', False))

    server = ThreadingHTTPServer(('127.0.0.1', 0), Stub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    result = {'passed': False, 'status': 'running', 'runtime': pin, 'state_set': state,
        'evaluation_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'scientific_jobs': 0, 'production_model_requests': 0}
    report.with_suffix('.json').write_text(json.dumps(result, indent=2) + '\n')

    def records(owner):
        return {row['specialist']: row for path in (homes[owner] / 'subagent-runs').glob('*.json')
            if (row := json.loads(path.read_text())).get('specialist') in assignments.values()}

    def row(key): return records(key[0]).get(assignments[key], {})

    def finished(key): return bool(row(key).get('finished_at'))

    try:
        build = assemble(pin, target=ROOT.parent / 'builds' / ('multi-fixture-' + uuid.uuid4().hex[:8])); write(build, {})
        for owner in ('A', 'B'):
            home, env = launch.environment(pin, 'multi-' + owner.lower(), state); launch.initialize(home); homes[owner] = home
            config = json.loads((home / 'config.yaml').read_text())
            config.update(model={'provider': 'custom:specialist-endurance', 'default': 'specialist-endurance', 'api_mode': 'chat_completions'},
                providers={'specialist-endurance': {'base_url': f'http://127.0.0.1:{server.server_port}/v1',
                    'api_mode': 'chat_completions', 'key_env': 'SCI_MULTI_LLM_KEY'}},
                auxiliary={'title_generation': {'model_upgrade_enabled': False}}, compression={'enabled': False},
                delegation={'prefix_stagger_seconds': 0}, platform_toolsets={'cli': ['file', 'science_specialists']})
            (home / 'config.yaml').write_text(json.dumps(config))
            (home / '.env').write_text('SCI_MULTI_LLM_KEY=fixture-specialist-' + owner.lower() + '\n'); (home / '.env').chmod(0o600)
            keys[owner] = (home / '.env').read_bytes()
            (home / 'workspace/input.txt').write_text('SCI_MULTI_INPUT_' + owner + '\n')
            definitions = [(assignments[key], 'SCI_MULTI_CHILD_' + '_'.join((owner, key[1], f'{key[2]:02d}')))
                for key in assignments if key[0] == owner]
            setup = 'from plugins.boltzmann.specialists.store import save,Specialist\nfor name,purpose in ' + repr(definitions) + ':\n save(Specialist(name,purpose,tools=("read_file",),output="Return all evidence lines unchanged."))'
            env.update(PYTHONPATH=str(build), HERMES_INSTALL_ROOT=str(build))
            subprocess.run([str(launch.interpreter(pin)), '-c', setup], cwd=build, env=env, capture_output=True, text=True, timeout=30, check=True)
        code = ('import sys;sys.path.insert(0,' + repr(str(ROOT / 'distribution/scripts')) + ');import launch;native=launch.environment\n'
            'def fixture(*a,**kw):\n home,env=native(*a,**kw);env.update(PYTHONPATH=' + repr(str(build))
            + ',HERMES_INSTALL_ROOT=' + repr(str(build)) + ');return home,env\nlaunch.environment=fixture\nraise SystemExit(launch.main())')
        _, env = launch.environment(pin, 'multi-a', state)
        command = [str(launch.interpreter(pin)), '-c', code, '--runtime', pin, '--state-set', state, '-p', 'multi-a', '--cli']
        terminal = Terminal(command, env, homes['A'], report, pyte)
        terminal.wait('Welcome to Agent Scientist'); terminal.ready('multi-a')
        for pair, owner in enumerate('ABABAB'):
            if pair:
                start = len(terminal.output); terminal.send('/activate multi-' + owner.lower() + '\r')
                terminal.wait('Welcome to Agent Scientist', start); terminal.ready('multi-' + owner.lower())
            main = owner, 'MAIN', pair; side = owner, 'SIDE', pair
            terminal.send(f'SCI_MULTI_REQUEST_{owner}_MAIN_{pair:02d}\r')
            terminal.until(started[main].is_set, 'main specialist model entry')
            start = len(terminal.output); terminal.send('\x1f'); terminal.wait('Side · ready', start); terminal.settle()
            terminal.send(f'SCI_MULTI_REQUEST_{owner}_SIDE_{pair:02d}\r')
            terminal.until(started[side].is_set, 'side specialist model entry')
            terminal.until(lambda: bool(row(main)) and bool(row(side)), 'two durable live run records')
            assert row(main)['parent_session_id'] != row(side)['parent_session_id']
            assert row(main)['session_id'] != row(side)['session_id']
            terminal.send('\x1f'); terminal.settle()
            start = len(terminal.output)
            terminal.send('/subagent stop ' + row(side)['run_id'] + '\r'); terminal.wait('"found": false', start)
            if pair == 2:
                start = len(terminal.output); terminal.send('/subagent steer ' + row(main)['run_id'] + ' SCI_MULTI_STEER\r')
                terminal.wait('"status": "queued"', start)
            # Complete the hidden side while main is visible; nothing may leak.
            start = len(terminal.output)
            if pair == 5:
                terminal.send('\x1f'); terminal.settle(); start = len(terminal.output)
                terminal.send('/subagent stop ' + row(side)['run_id'] + '\r'); terminal.wait('"found": true', start)
                terminal.send('\x1f'); terminal.settle(); start = len(terminal.output)
            release[side].set(); terminal.until(lambda: finished(side), 'side run terminal receipt')
            terminal.settle()
            assert output_marker(side) not in terminal.output[start:]
            assert output_marker(side) not in '\n'.join(terminal.screen.display)
            # Complete main, then read each exact report in its owning view.
            start = len(terminal.output); release[main].set()
            terminal.wait(output_marker(main) + '_TAIL', start); terminal.ready('multi-' + owner.lower())
            start = len(terminal.output); terminal.send('\x1f'); terminal.wait('Side · ready', start); terminal.settle()
            if pair != 5: terminal.wait(output_marker(side) + '_TAIL', start)
            else: assert output_marker(side) not in terminal.output[start:]
            terminal.send('\x1f'); terminal.ready('multi-' + owner.lower())
            assert finished(main) and finished(side)
            assert row(main)['status'] == 'completed'
            assert row(side)['status'] == ('interrupted' if pair == 5 else 'completed')
            rounds.append({'pair': pair, 'profile': owner, 'main': row(main)['status'], 'side': row(side)['status']})
            report.with_suffix('.progress.json').write_text(json.dumps({'rounds': rounds, 'faults': faults}, indent=2))
            assert not faults, faults
        assert 'PARENT_REWRITE_MUST_NEVER_BE_SHOWN' not in terminal.output
        assert maximum_live == 2
        assert all((home / '.env').read_bytes() == keys[owner] for owner, home in homes.items())
        retained = [entry for owner in homes for entry in records(owner).values()]
        assert len(retained) == 12 and len({entry['run_id'] for entry in retained}) == 12
        for entry in retained:
            if entry['status'] == 'completed': assert '_HEAD' in json.dumps(entry['result']) and '_TAIL' in json.dumps(entry['result'])
        result.update(passed=True, status='completed', rounds=rounds, named_runs=len(retained),
            completed_runs=11, interrupted_runs=1, maximum_concurrent_child_requests=maximum_live,
            model_requests=len(requests), hidden_completions_buffered=True, exact_report_delivery=True,
            cross_owner_controls_denied=True, steering_delivered=True, credentials_unchanged=True, faults=faults)
    except Exception as error:
        result.update(status='failed', error=repr(error), rounds=rounds, model_requests=len(requests), faults=faults)
        if terminal is not None: result['last_screen'] = terminal.screen.display
    except KeyboardInterrupt:
        result.update(status='cancelled', error='Qualification driver interrupted', rounds=rounds, faults=faults)
    finally:
        for event in release.values(): event.set()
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
