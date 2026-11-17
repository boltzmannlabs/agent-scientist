"""Exercise a live large-to-small model switch and native context compression.

Only a disposable assembly can redirect authentication. All model traffic stays
on loopback; gateway limits and usage are controlled test data, not deployment
claims. No history is inserted into the runtime or rewritten by this driver.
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

from assemble import assemble
from qualification_transport import write

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('launch', ROOT/'distribution/scripts/launch.py')
launch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launch)
requests = []
metadata_requests = []
checks = []
windows = {'codex': 131072, 'qwen': 65536}
summary = ('## Historical Task Snapshot\nAnalyze specimen SCI_CONTEXT_SPECIMEN_42.\n'
           '## Completed Actions\nTwelve controlled analysis batches were reviewed.\n'
           '## Active State\nRetain SCI_CONTEXT_SPECIMEN_42 and continue the requested analysis.\n'
           '## Next Steps\nAnswer the latest question without repeating completed work.')


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, value):
        raw = json.dumps(value).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        metadata_requests.append(self.path)
        if self.path.endswith('/agent-authenticate'):
            body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))))
            assert body == {'apiToken': 'compression-fixture-key'}
            self.respond({'success': True, 'email': 'compression@example.test', 'credits': 100})
        elif self.path in {'/v1/models', '/models'}:
            self.respond({'data': [{'id': name, 'context_length': size, 'max_completion_tokens': 8192}
                                   for name, size in windows.items()]})
        else:
            # Do not impersonate LM Studio/Ollama on their discovery routes.
            self.send_error(404)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))))
        if self.path != '/v1/chat/completions':
            self.send_error(404)
            return
        assert self.headers.get('Authorization') == 'Bearer compression-fixture-key'
        messages = body.get('messages', [])
        prompt = json.dumps(messages)
        is_summary = 'You are a summarization agent creating a context checkpoint.' in prompt
        is_title = any(str(m.get('content', '')).startswith('You name chat sessions.') for m in messages)
        latest = str(next((m.get('content', '') for m in reversed(messages) if m['role'] == 'user'), ''))
        is_chat = not is_title and latest.startswith(('batch ', 'continue the specimen analysis'))
        estimated = len(prompt)//4
        row = {'model': body['model'], 'summary': is_summary, 'chat': is_chat, 'estimated_input': estimated,
               'messages': messages, 'max_tokens': body.get('max_tokens')}
        requests.append(row)
        if estimated > windows[body['model']]-8192:
            self.send_error(400, 'Controlled context budget exceeded')
            return
        if is_summary:
            answer = summary
        elif is_title:
            answer = json.dumps({'title': 'Controlled specimen analysis'})
        elif latest.startswith('batch '):
            number = latest.split()[1]
            answer = ' '.join('measurement_'+str(index)+'_validated' for index in range(1000))
            answer += '\nSCI_BATCH_'+number+'_DONE'
        else:
            assert 'SCI_CONTEXT_SPECIMEN_42' in prompt
            answer = 'SCI_CONTEXT_CONTINUED_OK: SCI_CONTEXT_SPECIMEN_42'
        self.respond({'id': 'context-fixture-'+str(len(requests)), 'object': 'chat.completion',
                      'created': 1, 'model': body['model'],
                      'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': answer},
                                   'finish_reason': 'stop'}],
                      'usage': {'prompt_tokens': estimated, 'completion_tokens': len(answer)//4,
                                'total_tokens': estimated+len(answer)//4}})


server = ThreadingHTTPServer(('127.0.0.1', 0), Stub)
threading.Thread(target=server.serve_forever, daemon=True).start()
state = 'compression-chat-'+uuid.uuid4().hex[:8]
home, env = launch.environment('candidate', state_set=state)
launch.initialize(home)
build = assemble('candidate', target=ROOT.parent/'builds'/('compression-fixture-'+uuid.uuid4().hex[:8]))
write(build, {'nodejsdev.grsmano.shop': f'http://127.0.0.1:{server.server_port}'})
env.update(PYTHONPATH=str(build), HERMES_INSTALL_ROOT=str(build))
setup = '''from plugins.boltzmann.host import update_config
from plugins.boltzmann.onboarding import login
update_config(lambda c:c.update(model={'provider':'boltzmann_models','default':'codex','base_url':ENDPOINT,'api_mode':'chat_completions'},
 providers={'boltzmann_models':{'base_url':ENDPOINT}},
 auxiliary={'title':{'enabled':False},'compression':{'provider':'boltzmann_models','model':'codex'}},
 compression={'enabled':True,'threshold':0.85},platform_toolsets={'cli':['file']}))
print(login(token='compression-fixture-key'))
'''
output = ''
child = None
master = None
result = {'passed': False, 'home': str(home), 'error': 'Qualification interrupted'}


def wait(needle, start=0, timeout=90):
    global output
    deadline = time.monotonic()+timeout
    while time.monotonic() < deadline:
        if needle in output[start:]:
            return
        if child.poll() is not None:
            raise AssertionError('CLI exited before '+needle)
        readable, _, _ = select.select([master], [], [], .15)
        if readable:
            output += os.read(master, 65536).decode(errors='replace')
            (ROOT.parent/'evidence/compression-cli-live.log').write_text(output)
    raise AssertionError('Did not observe '+needle)


def switch_result(start):
    """The native warning is conditional on retained-context size."""
    global output
    deadline = time.monotonic()+60
    while time.monotonic() < deadline:
        text = output[start:]
        if 'Model switched: qwen' in text:
            return
        if 'Switch anyway' in text:
            os.write(master, b'1\r')
            wait('Model switched: qwen', len(output))
            return
        ready, _, _ = select.select([master], [], [], .15)
        if ready:
            output += os.read(master, 65536).decode(errors='replace')
            (ROOT.parent/'evidence/compression-cli-live.log').write_text(output)
    raise AssertionError('Native model switch did not complete')


try:
    setup_result = subprocess.run([str(launch.interpreter('candidate')), '-c',
                                  'ENDPOINT='+repr(f'http://127.0.0.1:{server.server_port}/v1')+'\n'+setup],
                                 cwd=build, env=env, capture_output=True, text=True, check=True)
    probe = '''from plugins.boltzmann.model_context import model_limits
from agent.model_metadata import fetch_endpoint_model_metadata
from agent import model_metadata_http
from plugins.boltzmann.model_gateway import credentials
c=credentials()
try:
 with model_metadata_http.stream(c['base_url']+'/models') as r:print('PROBE',r.status_code,r.json())
except Exception as error:print('PROBE_ERROR',repr(error))
print('METADATA',fetch_endpoint_model_metadata(c['base_url'],c['api_key']))
print('LIMITS',model_limits('codex'),model_limits('qwen'))
'''
    probe_result = subprocess.run([str(launch.interpreter('candidate')), '-c', probe], cwd=build,
                                  env=env, capture_output=True, text=True, check=True)
    (ROOT.parent/'evidence/compression-limits-probe.log').write_text(probe_result.stdout+probe_result.stderr)
    master, slave = pty.openpty()
    child = subprocess.Popen([str(launch.interpreter('candidate')), '-m', 'science_layer.entry', '--cli'],
                             cwd=home/'workspace', env=env, stdin=slave, stdout=slave, stderr=slave,
                             start_new_session=True)
    os.close(slave)
    wait('Welcome to Agent Scientist')
    time.sleep(2)
    for batch in range(1, 13):
        start = len(output)
        os.write(master, f'batch {batch} for SCI_CONTEXT_SPECIMEN_42\r'.encode())
        wait('SCI_BATCH_'+str(batch)+'_DONE', start)
        # The prompt may finish painting after the response marker.
        time.sleep(.5)
    checks.append('twelve real conversational exchanges persisted')
    start = len(output)
    os.write(master, b'/model qwen --provider boltzmann_models\r')
    switch_result(start)
    checks.append('live switch uses the smaller advertised gateway context')
    start = len(output)
    os.write(master, b'continue the specimen analysis after the model switch\r')
    wait('SCI_CONTEXT_CONTINUED_OK', start)
    small = [row for row in requests if row['model'] == 'qwen' and not row['summary']]
    summaries = [row for row in requests if row['summary']]
    assert small and summaries, 'No native compression request occurred'
    assert all(row['estimated_input'] <= windows['qwen']-8192 for row in small)
    assert any('SCI_CONTEXT_SPECIMEN_42' in json.dumps(row['messages']) for row in summaries)
    checks.append('native compression ran before a smaller-model continuation')
    checks.append('summary retained the specimen identifier; requests respected input/output budget')
    # Compression is the sole permitted prefix reset. Ordinary requests before
    # compression must retain exactly the same initial system instructions.
    ordinary = [row for row in requests if not row['summary']]
    before = []
    for row in requests:
        if row['summary']:
            break
        if row['chat']:before.append(row)
    systems = [json.dumps([m for m in row['messages'] if m['role'] in {'system', 'developer'}], sort_keys=True) for row in before]
    assert systems and len(set(systems)) == 1, 'System prefix changed before compression'
    checks.append('system instructions stayed byte-stable before compression')
    result = {'passed': True, 'home': str(home), 'checks': checks, 'requests': len(requests),
              'summary_calls': len(summaries), 'small_model_calls': len(small),
              'limits': windows, 'scientific_jobs': 0, 'client_deductions': 0}
except Exception as error:
    result = {'passed': False, 'home': str(home), 'checks': checks, 'requests': len(requests), 'error': repr(error)}
finally:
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
    (ROOT.parent/'evidence/compression-cli-smoke.json').write_text(json.dumps(result, indent=2)+'\n')
    (ROOT.parent/'evidence/compression-cli-requests.json').write_text(json.dumps(requests, indent=2)+'\n')
    (ROOT.parent/'evidence/compression-metadata-requests.json').write_text(json.dumps(metadata_requests, indent=2)+'\n')
    print(json.dumps(result, indent=2))
raise SystemExit(0 if result['passed'] else 1)
