"""Real terminal response/footer qualification; no inference or scientific jobs."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse
import json
import os
import sys
import threading
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'distribution/scripts'))
import launch
from conversation_endurance import Terminal, terminal_python
from qualification_transport import write


def run(pin, pyte, *, usage=False, status=False):
    home, env = launch.environment(pin, state_set='response-ui-'+uuid.uuid4().hex[:8])
    launch.initialize(home)
    posts = []

    class Stub(BaseHTTPRequestHandler):
        def log_message(self, *args): pass

        def do_GET(self):
            raw = json.dumps({'data': [{'id': 'response-fixture', 'context_length': 256000}]}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers(); self.wfile.write(raw)

        def do_POST(self):
            posts.append(self.path); self.send_response(503); self.end_headers()

    server = ThreadingHTTPServer(('127.0.0.1', 0), Stub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    config = json.loads((home/'config.yaml').read_text())
    config.update(model={'provider':'custom:response-fixture','default':'response-fixture','api_mode':'chat_completions'},
        providers={'response-fixture': {'base_url':f'http://127.0.0.1:{server.server_port}/v1',
            'api_mode':'chat_completions','key_env':'SCI_RESPONSE_LLM_KEY'}},
        auxiliary={'title_generation':{'model_upgrade_enabled':False}}, platform_toolsets={'cli':['file']})
    (home/'config.yaml').write_text(json.dumps(config))
    (home/'.env').write_text('SCI_RESPONSE_LLM_KEY=qualification-only\n')
    (home/'.env').chmod(0o600)
    before = (home/'.env').read_bytes()
    fixture = home/'qualification-transports'; fixture.mkdir(); write(fixture, {})
    completed = home/'response-completed.json'
    # Drive the production renderer and metadata formatter without creating a
    # model turn. The fixture has no usable API key or remote transport.
    code = '''from science_layer.cli import ScientistCLI
from plugins.boltzmann.host import get_home
from plugins.boltzmann.model_response import remember_response, latest_response
from types import SimpleNamespace
from pathlib import Path
import json, os
original = ScientistCLI.process_command
def command(self, text, **kwargs):
    if not text.startswith('/response_fixture '): return original(self, text, **kwargs)
    mode = text.split()[-1]
    if mode == 'status':
        from plugins.boltzmann import auth, nodeapi_helpers
        from plugins.boltzmann.authentication import AuthenticationResult
        from hermes_cli.skin_engine import get_active_skin
        saved = auth.current_key, auth.available, nodeapi_helpers.authenticate_api_key
        try:
            auth.current_key = lambda:'fixture-status-key'
            auth.available = lambda:True
            nodeapi_helpers.authenticate_api_key = lambda key:AuthenticationResult(True,'verified','status@example.test',8741.000000000045,595)
            original(self,'/boltzmann_status')
        finally:
            auth.current_key,auth.available,nodeapi_helpers.authenticate_api_key = saved
        skin=get_active_skin()
        path=Path(COMPLETED);temporary=path.with_suffix('.tmp')
        temporary.write_text(json.dumps({'mode':mode,'accent':skin.get_color('banner_title'),
            'background':skin.get_color('terminal_elevated'),'border':skin.get_color('banner_border')}))
        os.replace(temporary,path)
        return True
    answer = 'Hi, I’m Sci Agent from Boltzmann Labs, currently running on the codex model.' if mode == 'plain' else 'This is the controlled streamed answer.'
    home = get_home()
    endpoint = 'http://127.0.0.1/fixture/v1'
    record = SimpleNamespace(id='controlled-response',
        usage=SimpleNamespace(prompt_tokens=18725,completion_tokens=24,total_tokens=18749),
        billing={'input_credits':'1.76','output_credits':'0.01','total_credits':'1.77'},
        account={'email':'private@example.test','credits':8498.67,'freezedCredits':5})
    if mode == 'usage':
        record.billing.update(managed_by='boltzmann_gateway',status='submitted',pricing_model='gpt-6.1-terra',
            currency='INR',input_tokens=18725,cached_input_tokens=0,uncached_input_tokens=18725,
            output_tokens=24,cache_usage_source='reported')
    remember_response(home, endpoint, 'fixture-key', 'codex', record)
    snapshot = latest_response(home, endpoint, 'fixture-key')
    if mode == 'usage':
        from hermes_cli.gateway_agent import GatewayAgent
        from hermes_cli.gateway_connection import SessionState
        from agent.account_usage import render_account_usage_lines
        from datetime import timedelta
        from cli import datetime, _accent_hex
        state = SessionState(self.session_id)
        state.info = dict(model='qwen',provider='boltzmann_models',context_length=131072)
        state.usage = dict(input_tokens=99821,output_tokens=237,prompt_tokens=152813,
            completion_tokens=237,total_tokens=153050,api_calls=4,last_prompt_tokens=42000,
            context_length=131072,context_source='provider_usage',compression_count=2)
        def call(method, **params):
            if method == 'config.set': return {}
            assert method == 'plugin.boltzmann.account.get' and params['session_id'] == self.session_id
            return dict(authorized=True,details=list(snapshot.details),lines=render_account_usage_lines(snapshot))
        connection = SimpleNamespace(state=lambda session:state,call=call,epoch='fixture')
        saved = self.agent,self._session_db,self.session_start,self._print_nous_credits_block
        try:
            self.agent = GatewayAgent(connection=connection,session_id=self.session_id,model='qwen',provider='boltzmann_models')
            self._session_db = connection
            self.session_start = datetime.now()-timedelta(minutes=42)
            self._print_nous_credits_block = lambda:False
            original(self,'/usage')
        finally:
            self.agent,self._session_db,self.session_start,self._print_nous_credits_block = saved
        path=Path(COMPLETED);temporary=path.with_suffix('.tmp')
        temporary.write_text(json.dumps({'mode':mode,'accent':_accent_hex()}));os.replace(temporary,path)
        return True
    self._print_user_message_preview('hi' if mode == 'plain' else 'stream the controlled reply')
    self._reset_stream_state()
    self._last_turn_interrupted = False
    self._streamed_text_this_turn = ''
    if mode == 'stream':
        self._stream_started = True
        self._emit_stream_text(answer+'\\n')
        self._flush_stream()
    response = answer+'\\n\\n'+'\\n'.join(snapshot.after_turn_lines)
    result = dict(provider='boltzmann_models',response_transformed=True,pre_transform_response=answer,final_response=response)
    self._chat_print_response_panel(SimpleNamespace(result=result,use_streaming_tts=False,box_opened=False),response)
    self._on_thinking('')
    path=Path(COMPLETED); temporary=path.with_suffix('.tmp')
    temporary.write_text(json.dumps({'mode':mode,'answer':answer}));os.replace(temporary,path)
    return True
ScientistCLI.process_command = command
from science_layer.entry import main
raise SystemExit(main())
'''.replace('COMPLETED', repr(str(completed)))
    env['PYTHONPATH'] = str(fixture)+os.pathsep+env['PYTHONPATH']
    env.update(TERM='xterm-256color', COLORTERM='truecolor'); env.pop('NO_COLOR', None)
    report = ROOT.parent/'evidence'/(pin+('-boltzmann-status-ui' if status else '-usage-ui' if usage else '-response-ui'))
    viewer = None; frames = []
    result = {'passed':False,'runtime':pin,'model_requests':0,'scientific_jobs':0}
    try:
        viewer = Terminal([str(launch.interpreter(pin)),'-c',code],env,home,report,pyte)
        viewer.ready('main')
        for mode in (('status',) if status else ('usage',) if usage else ('plain','stream')):
            completed.unlink(missing_ok=True)
            viewer.send('/response_fixture '+mode+'\r')
            viewer.until(lambda:completed.exists(),mode+' response completed')
            if mode == 'status':
                viewer.wait('Available credits: 8,741.00')
                viewer.ready('main');viewer.settle()
                rows=viewer.screen.display[:]
                assert sum(row.lstrip().startswith('╭') and 'Boltzmann status' in row for row in rows)==1
                assert any('Profile: main (default)' in row for row in rows)
                assert any('Logged in — verified with Boltzmann.' in row for row in rows)
                assert any('Email: status@example.test' in row for row in rows)
                assert any('Frozen credits: 595.00' in row for row in rows)
                colors=json.loads(completed.read_text());checks=[]
                for label in ('Profile:','Status:','Email:','Available credits:','Frozen credits:'):
                    y=next(i for i,row in enumerate(rows) if label in row);x=rows[y].index(label)
                    cell=viewer.screen.buffer[y][x]
                    assert cell.bold and cell.fg==colors['accent'][1:].lower(),(label,cell)
                    assert cell.bg==colors['background'][1:].lower(),(label,cell)
                    checks.append(label)
                title_y=next(i for i,row in enumerate(rows) if row.lstrip().startswith('╭') and 'Boltzmann status' in row)
                assert viewer.screen.buffer[title_y][rows[title_y].index('╭')].fg==colors['border'][1:].lower()
                frames.append(dict(mode=mode,screen=rows,highlighted_fields=checks,colors=colors))
                continue
            if mode == 'usage':
                viewer.until(lambda:any('Available credits: 8,498.67' in row for row in viewer.screen.display)
                    and any('42,000 / 131,072' in row for row in viewer.screen.display), 'full usage table')
                viewer.ready('main');viewer.settle()
                rows=viewer.screen.display[:]
                assert any('Session Token Usage' in row for row in rows)
                assert any('99,821' in row for row in rows) and any('153,050' in row for row in rows)
                assert any('Boltzmann account · gateway response' in row for row in rows)
                assert any('Gateway billing:' in row for row in rows)
                session_header=next(i for i,row in enumerate(rows) if 'Session Token Usage' in row)
                context_row=next(i for i,row in enumerate(rows) if 'Current context:' in row)
                account_header=next(i for i,row in enumerate(rows) if 'Boltzmann account · gateway response' in row)
                assert session_header < context_row < account_header
                accent=json.loads(completed.read_text())['accent'][1:].lower()
                fields=[]
                for label in ('Email:','Available credits:','Frozen credits:'):
                    y=next(i for i,row in enumerate(rows) if label in row)
                    x=rows[y].index(label);cell=viewer.screen.buffer[y][x]
                    assert cell.bold and cell.fg==accent,(label,cell,accent)
                    assert rows[y].startswith('  '+label)
                    fields.append(label)
                frames.append(dict(mode=mode,screen=rows,highlighted_fields=fields,foreground=accent))
                continue
            viewer.until(lambda:any('Type /usage to view detailed' in row for row in viewer.screen.display)
                and any('❯ ' in row for row in viewer.screen.display),mode+' footer and composer')
            viewer.settle()
            rows=viewer.screen.display[:]
            # Earlier messages are real scrollback; inspect this new response only.
            start=max(i for i,row in enumerate(rows) if '● You:' in row)
            rows=rows[start:]
            header=next(i for i,row in enumerate(rows) if '☤ Sci' in row)
            answer=next(i for i,row in enumerate(rows) if json.loads(completed.read_text())['answer'] in row)
            tokens=next(i for i,row in enumerate(rows) if 'Token usage: input 18,725 · output 24 · total 18,749' in row)
            credits=next(i for i,row in enumerate(rows) if 'Input credits: 1.76 · Output credits: 0.01 · Total credits: 1.77 Available Credits: 8,498.67' in row)
            hint=next(i for i,row in enumerate(rows) if 'Type /usage to view detailed' in row)
            prompt=next(i for i,row in enumerate(rows) if '❯ ' in row)
            status=next(i for i,row in enumerate(rows) if '[main]' in row)
            assert header < answer < tokens < credits < hint < prompt < status
            assert any(set(row.strip()) <= {'─'} and len(row.strip())>30 for row in rows[answer+1:tokens])
            rules=[row for row in rows[hint+1:prompt] if set(row.strip()) <= {'─'} and len(row.strip())>30]
            assert len(rules)==1, 'Footer duplicated the composer separator'
            assert sum('Token usage:' in row for row in rows)==1
            assert sum(json.loads(completed.read_text())['answer'] in row for row in rows)==1
            assert not any('private@example.test' in row or 'Frozen credits:' in row for row in rows)
            assert 'Window too small' not in '\n'.join(rows)
            frames.append({'mode':mode,'screen':rows,'tokens_row':tokens,'credits_row':credits,'prompt_row':prompt})
        assert not posts and (home/'.env').read_bytes()==before
        result.update(passed=True,frames=frames,credentials_unchanged=True)
    except Exception as error:
        result.update(error=repr(error),frames=frames,screen=viewer.screen.display if viewer else [])
    finally:
        if viewer:viewer.close()
        server.shutdown()
        report.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


if __name__ == '__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--runtime',choices=('candidate','baseline'),default='candidate')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--usage',action='store_true',help='Exercise the native /usage table and account projection.')
    mode.add_argument('--boltzmann-status',action='store_true',help='Exercise SCI’s original account status box.')
    args=parser.parse_args(); result=run(args.runtime,terminal_python(__file__),usage=args.usage,status=args.boltzmann_status)
    print(json.dumps({key:value for key,value in result.items() if key not in ('frames','screen')},indent=2))
    raise SystemExit(0 if result['passed'] else 1)
