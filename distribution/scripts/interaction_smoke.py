"""Actual CLI modals, masked cancellation, side mouse/copy, paste and images.

All inference uses a loopback fixture. Clipboard sequences are captured by the
private PTY; no OS clipboard, real key, scientific job or account is used.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse
import base64
import importlib.util
import json
import os
import pty
import re
import select
import shlex
import signal
import sqlite3
import subprocess
import sys
import threading
import time
import uuid

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py')
launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--runtime',choices=['baseline','candidate'],default='candidate')
parser.add_argument('--prestart-gateway', action='store_true',
                    help='Check side behavior after the fixture gateway has finished startup.')
parser.add_argument('--queue-steer-only', action='store_true',
                    help='Run the active-tool queue and steering checks in a fresh conversation.')
args=parser.parse_args()
try:
    import pyte
except ImportError:
    _,tool_env=launch.environment('candidate')
    code=("from pathlib import Path;import pm,json;python=pm.ensure_environment('sci-terminal-qualification',"
          "['pyte==0.8.2'],root=Path("+repr(str(ROOT.parent/'environments/terminal-qualification'))+
          "),explicit=True);print('SCI_TERMINAL_PYTHON='+json.dumps(str(python)))")
    ready=subprocess.run([str(launch.interpreter('candidate')),'-c',code],cwd=ROOT.parent/'builds/candidate',
                         env=tool_env,capture_output=True,text=True,check=True)
    python=json.loads(ready.stdout.split('SCI_TERMINAL_PYTHON=')[-1].strip())
    os.execve(python,[python,str(Path(__file__).resolve()),*sys.argv[1:]],tool_env)

requests=[]
faults=[]
checks=[]
main_held = threading.Event()
main_replied = threading.Event()
side_held = threading.Event()
secret='SCI_FIXTURE_SECRET_NEVER_SUBMITTED'
copy_marker='SCI_COPY_REGION'
image_bytes=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a1xkAAAAASUVORK5CYII=')


class Stub(BaseHTTPRequestHandler):
    def log_message(self,*args):pass

    def send_json(self,status,payload):
        raw=json.dumps(payload).encode();self.send_response(status)
        self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)))
        self.end_headers();self.wfile.write(raw)

    def do_GET(self):
        if self.path.rstrip('/')!='/v1/models':self.send_json(404,{});return
        self.send_json(200,{'data':[{'id':'sci-modal-check','context_length':131072,'max_completion_tokens':2048}]})

    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))))
        requests.append(body)
        messages=body.get('messages',[])
        last=max((i for i,m in enumerate(messages) if m.get('role')=='user'),default=0)
        text=json.dumps(messages[last].get('content','')) if messages else ''
        tools=[m for m in messages[last+1:] if m.get('role')=='tool']
        names={t.get('function',{}).get('name') for t in body.get('tools',[])}
        where='SIDE' if 'SIDE_MODAL_QUESTION' in text else 'MAIN'
        finish='stop'
        message={'role':'assistant','content':'SCI_MODAL_AUXILIARY'}
        order_match = re.search(r'SCI_ORDER_(MAIN|SIDE)_(START|STEER|EDITED|ONE|TWO|DROP)', text)
        if order_match and names:
            view, phase = order_match.groups()
            steering = f'SCI_ORDER_{view}_STEER'
            if phase == 'STEER' or (phase == 'START' and steering in json.dumps(tools)):
                if 'SCI_FIXTURE_TOOL_DONE' not in json.dumps(messages):
                    faults.append(f'{view} steering preceded the tool result')
                message = {'role':'assistant', 'content':f'SCI_ORDER_{view}_STEERED'}
            elif phase == 'START' and not tools:
                started = shlex.quote(str(home / f'{view}-tool-started'))
                released = shlex.quote(str(home / f'{view}-tool-release'))
                command = f'touch {started}; while ! test -f {released}; do sleep 0.1; done; printf SCI_FIXTURE_TOOL_DONE'
                arguments = {'command':command, 'timeout':90}
                name = 'terminal' if 'terminal' in names else 'tool_call'
                if name == 'tool_call':
                    arguments = {'name':'terminal', 'arguments':arguments}
                message = {'role':'assistant','tool_calls':[{'index':0, 'id':f'queue-{view.lower()}',
                           'type':'function', 'function':{'name':name,'arguments':json.dumps(arguments)}}]}
                finish = 'tool_calls'
            else:
                message = {'role':'assistant', 'content':f'SCI_ORDER_{view}_{phase}_DONE'}
        elif 'MODAL_QUESTION' in text and names:
            if tools:
                if 'SCI_'+where+'_CHOICE' not in json.dumps(tools):faults.append('Clarification answer lost for '+where)
                message={'role':'assistant','content':'SCI_'+where+'_MODAL_DONE'+('\n'+copy_marker if where=='SIDE' else '')}
            else:
                arguments={'questions':[{'question':'SCI_'+where+'_QUESTION','choices':['SCI_'+where+'_CHOICE','Different choice']}]}
                name='clarify' if 'clarify' in names else 'tool_call'
                if name=='tool_call':arguments={'name':'clarify','arguments':arguments}
                message={'role':'assistant','tool_calls':[{'index':0,'id':'modal-'+where.lower(),'type':'function',
                         'function':{'name':name,'arguments':json.dumps(arguments)}}]};finish='tool_calls'
        elif 'SCI_PASTE_FIRST' in text:
            if 'SCI_PASTE_SECOND' not in text:faults.append('Multiline paste lost its second line')
            message={'role':'assistant','content':'SCI_PASTE_DONE'}
        elif 'SCI_SIDE_IMAGE' in text:
            images=[item for item in messages[last].get('content',[]) if isinstance(item,dict) and item.get('type')=='image_url'] if isinstance(messages[last].get('content'),list) else []
            if not images:faults.append('Side assignment did not receive its explicitly attached image')
            else:
                encoded=images[0].get('image_url',{}).get('url','').split(',',1)[-1]
                if base64.b64decode(encoded)!=image_bytes:faults.append('Attached image bytes changed')
            message={'role':'assistant','content':'SCI_IMAGE_DONE'}
        elif 'SCI_SECOND_SIDE' in text:
            message={'role':'assistant','content':'SCI_SECOND_SIDE_DONE'}
        elif 'SCI_SIDE_FOLLOWUP' in text:
            message={'role':'assistant','content':'SCI_SIDE_FOLLOWUP_DONE'}
        elif 'SCI_CANCEL_SIDE' in text:
            side_held.wait(60)
            message={'role':'assistant','content':'SCI_CLOSED_SIDE_LATE_REPLY'}
        elif 'SCI_HOLD_MAIN' in text:
            main_held.wait(150)
            main_replied.set()
            message={'role':'assistant','content':'SCI_MAIN_HOLD_DONE'}
        elif 'SCI_MAIN_CONTINUE' in text:
            message={'role':'assistant','content':'SCI_MAIN_CONTINUE_DONE'}
        payload={'id':'modal-'+str(len(requests)),'object':'chat.completion','created':1,'model':'sci-modal-check',
                 'choices':[{'index':0,'message':message,'finish_reason':finish}],
                 'usage':{'prompt_tokens':100,'completion_tokens':10,'total_tokens':110}}
        if not body.get('stream'):self.send_json(200,payload);return
        delta={k:v for k,v in message.items() if k!='role'}
        parts=[{'index':0,'delta':{'role':'assistant',**delta},'finish_reason':None}]
        final=[{'index':0,'delta':{},'finish_reason':finish}]
        raw=(''.join('data: '+json.dumps({**payload,'object':'chat.completion.chunk','choices':part})+'\n\n' for part in (parts,final))+'data: [DONE]\n\n').encode()
        self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            # Ctrl+C deliberately disconnects a held side response.
            pass


server=ThreadingHTTPServer(('127.0.0.1',0),Stub)
threading.Thread(target=server.serve_forever,daemon=True).start()
state='interaction-'+uuid.uuid4().hex[:8]
home,env=launch.environment(args.runtime,state_set=state);launch.initialize(home)
config=json.loads((home/'config.yaml').read_text())
config.update(model={'provider':'custom','default':'sci-modal-check','base_url':f'http://127.0.0.1:{server.server_port}/v1','api_mode':'chat_completions','supports_vision':True},
              agent={'image_input_mode':'native'},
              compression={'enabled':False},auxiliary={'title':{'enabled':False}},platform_toolsets={'cli':['file','clarify','terminal']})
(home/'config.yaml').write_text(json.dumps(config))
(home/'.env').write_text('OPENAI_API_KEY=controlled-modal-fixture\n');(home/'.env').chmod(0o600)
credential_before=(home/'.env').read_bytes()
image=home/'workspace/fixture.png';image.write_bytes(image_bytes)
# Initialize the disposable database outside the launcher's first attach deadline.
subprocess.run([str(launch.interpreter(args.runtime)), '-c',
                'from hermes_state import SessionDB; SessionDB().close()'],
               cwd=home/'workspace', env=env, check=True)
# Native clipboard support uses this explicit remote-terminal transport identity.
# The destination is our captured PTY, never an external SSH connection/clipboard.
env['SSH_CONNECTION']='127.0.0.1 1 127.0.0.1 2'
env['TERM'] = 'xterm-256color'

def prestart_gateway():
    with (home/'fixture-gateway.log').open('w') as log:
        gateway = subprocess.Popen([str(launch.interpreter(args.runtime)), '-m', 'hermes_cli.main',
                                    'gateway', 'run', '--quiet', '--idle-exit'],
                                   cwd=home/'workspace', env=env, stdin=subprocess.DEVNULL,
                                   stdout=log, stderr=log, start_new_session=True)
    deadline = time.monotonic() + 150
    while time.monotonic() < deadline and gateway.poll() is None:
        try:
            state = json.loads((home/'gateway_state.json').read_text())
        except (OSError, ValueError):
            state = {}
        if state.get('pid') == gateway.pid and state.get('gateway_state') == 'running':
            return
        time.sleep(0.2)
    if gateway.poll() is None:
        gateway.terminate()
    raise RuntimeError('The fixture gateway did not finish startup.')


if args.prestart_gateway:
    prestart_gateway()
master,slave=pty.openpty()
import fcntl,struct,termios
fcntl.ioctl(slave,termios.TIOCSWINSZ,struct.pack('HHHH',42,140,0,0))
child=subprocess.Popen([str(launch.interpreter(args.runtime)),'-m','science_layer.entry','--sci-no-daemon','--cli'],
                       cwd=home/'workspace',env=env,stdin=slave,stdout=slave,stderr=slave,start_new_session=True)
os.close(slave)
terminal=pyte.Screen(140,42);stream=pyte.Stream(terminal)
output=''
report=ROOT.parent/'evidence'/f'{args.runtime}-interaction-smoke'


def pump(timeout=.1):
    global output
    ready,_,_=select.select([master],[],[],timeout)
    if ready:
        chunk=os.read(master,65536).decode(errors='replace');output+=chunk;stream.feed(chunk)


def until(predicate,description,timeout=60):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        result=predicate()
        if result:return result
        if child.poll() is not None:raise AssertionError('CLI exited before '+description)
        pump()
    raise AssertionError('Did not observe '+description)


def screen_has(text):return text in '\n'.join(terminal.display)


def wait(text,timeout=60):return until(lambda:screen_has(text),text,timeout)


def wait_main():
    until(lambda: screen_has('[main]') and not screen_has('PgUp/PgDn or wheel'), 'main view')


def send(text):os.write(master,text.encode())


def settle():
    deadline=time.monotonic()+.6
    while time.monotonic()<deadline:pump(.1)


def check_queue_and_steer(view, *, side_number=1):
    start = len(requests)
    marker = f'SCI_ORDER_{view}'
    if view == 'SIDE':
        send('/side\r');wait(f'Side {side_number} · ready');settle()
    send(marker+'_START\r')
    until((home / f'{view}-tool-started').is_file, f'{view} started the held shell tool', timeout=65)
    start_output = len(output)
    send(marker+'_ONE\r')
    wait('1 waiting · '+marker+'_ONE')
    send('\x1b[20~' if view == 'MAIN' else '/queue\r')
    wait('Queue (1 pending)')
    send('\r')
    wait('Ctrl+S save')
    send('\x01\x0b'+marker+'_EDITED\x13')
    wait('Queued message updated.')
    send('\x1b')
    wait('1 waiting · '+marker+'_EDITED')
    send(marker+'_DROP\r')
    wait('2 waiting')
    send('\x1bq' if view == 'MAIN' else '\x1b[20~')
    wait('Queue (2 pending)')
    assert screen_has(marker+'_EDITED') and screen_has(marker+'_DROP')
    send('\x1b[Bd')
    wait('Delete this waiting message?')
    send('y')
    wait('Queued message deleted.')
    send('\x1b')
    wait('1 waiting · '+marker+'_EDITED')
    assert 'Queued for the next turn:' not in output[start_output:]
    assert 'Queued for this side (' not in output[start_output:]
    send(marker+'_TWO\r')
    wait('2 waiting')
    send('/steer '+marker+'_STEER\r')
    wait('Steer queued' if view == 'MAIN' else 'Steering sent to this side')
    assert not any(marker+suffix in json.dumps(r['messages'])
                   for r in requests[start:] for suffix in ('_ONE', '_EDITED', '_DROP', '_TWO'))
    (home / f'{view}-tool-release').touch()
    wait(marker+'_TWO_DONE', timeout=90)
    turns = [r['messages'] for r in requests[start:] if r.get('tools')]
    steer_turn = next(i for i, messages in enumerate(turns) if marker+'_STEER' in json.dumps(messages))
    one_turn = next(i for i, messages in enumerate(turns) if marker+'_EDITED' in json.dumps(messages))
    two_turn = next(i for i, messages in enumerate(turns) if marker+'_TWO' in json.dumps(messages))
    assert steer_turn < one_turn < two_turn and 'SCI_FIXTURE_TOOL_DONE' in json.dumps(turns[steer_turn])
    assert not any(marker+suffix in json.dumps(turns) for suffix in ('_ONE', '_DROP'))
    assert not faults, '; '.join(faults)
    checks.append(f'{view.lower()} previews, edits and deletes waiting messages; the tool finishes, steering applies and the edited queue drains in order')
    if view == 'SIDE':
        send('\x03');wait_main();settle()


def check_existing_interactions():
    send('/boltzmann_login\r');wait('Boltzmann API key');settle()
    send(secret);settle()
    assert secret not in output,'Masked input was echoed as plaintext'
    send('\x1b');until(lambda:'Boltzmann login cancelled' in output,'masked login cancellation')
    assert (home/'.env').read_bytes()==credential_before and not requests
    checks.append('masked Boltzmann cancellation leaves credentials unchanged and sends no model request')
    settle();send('MAIN_MODAL_QUESTION\r');wait('SCI_MAIN_CHOICE');send('\r')
    wait('SCI_MAIN_MODAL_DONE');checks.append('main clarification completes through the actual tool/RPC/modal path')
    settle();send('/side\r');wait('Side 1 · ready');settle()
    assert '\x1b[?1006h' in output,'Side view did not enable terminal mouse reporting'
    send('SIDE_MODAL_QUESTION\r');wait('SCI_SIDE_CHOICE');send('\r')
    wait('SCI_SIDE_MODAL_DONE');wait('Side 1 · ready');wait(copy_marker,timeout=30)
    rows=[(y,row.index(copy_marker)) for y,row in enumerate(terminal.display) if copy_marker in row]
    assert rows,'Copy target was not rendered'
    y,x=rows[-1];start=len(output)
    send(f'\x1b[<0;{x+1};{y+1}M');settle()
    send(f'\x1b[<32;{x+len(copy_marker)};{y+1}M');settle()
    send(f'\x1b[<0;{x+len(copy_marker)};{y+1}m')
    copied=until(lambda:re.search(r'\x1b\]52;c;([^\x07]*)\x07',output[start:]),'captured side drag-copy')
    assert base64.b64decode(copied[1]).decode()==copy_marker
    start = len(output)
    send('\x03')
    copied = until(lambda:re.search(r'\x1b\]52;c;([^\x07]*)\x07',output[start:]), 'Ctrl+C re-copies the selection')
    assert base64.b64decode(copied[1]).decode() == copy_marker
    assert screen_has('Side 1 · ready')
    checks.append('Ctrl+C copies selected side text, preserving the view')
    send('/rename\r');wait('New conversation name')
    send('SIDE_RENAMED_TITLE\r');wait('Side renamed to SIDE_RENAMED_TITLE.')
    checks.append('the normal rename prompt updates the focused side title')
    # Click to drop the selection before typing an independent paste.
    send(f'\x1b[<0;{x+1};{y+1}M\x1b[<0;{x+1};{y+1}m');settle()
    send('\x1b[200~SCI_PASTE_FIRST\nSCI_PASTE_SECOND\x1b[201~\r')
    wait('SCI_PASTE_DONE');checks.append('bracketed multiline paste remains in the side conversation')
    start=len(output);send('\x1f');settle()
    assert 'SCI_SIDE_QUESTION → SCI_SIDE_CHOICE' not in output[start:],'Side modal summary leaked when returning to main'
    checks.append('side clarification summary stays in side; returning to main does not replay it')
    send('/image '+str(image)+'\r');wait('fixture.png');settle()
    send('/side SCI_SIDE_IMAGE\r');wait('SCI_IMAGE_DONE');wait('Side 2 · ready')
    assert not faults,'; '.join(faults)
    checks.append('explicit main image attachment transfers exactly once to the requested side assignment')
    send('\x03');wait_main();settle()
    send('SCI_HOLD_MAIN\r')
    until(lambda:any('SCI_HOLD_MAIN' in json.dumps(r.get('messages',[])[-1]) for r in requests
                     if r.get('messages')), 'main request reaches the fixture')
    send('/side SCI_SECOND_SIDE\r');wait('SCI_SECOND_SIDE_DONE');wait('Side 3 · ready')
    assert not main_replied.is_set(), 'Side waited for main to finish'
    second = next(r for r in reversed(requests)
                  if 'SCI_SECOND_SIDE' in json.dumps(r['messages'][-1]))
    assert 'SCI_MAIN_HOLD_DONE' not in json.dumps(second['messages'])
    assert 'SCI_PASTE_FIRST' not in json.dumps(second['messages'])
    assert not any(m['role'] == 'user' and m.get('content') == 'SCI_HOLD_MAIN' for m in second['messages'])
    checks.append('a third side completes while main is held and excludes sibling history')
    send('/sides\r');wait('Switch side conversation');send('SIDE_RENAMED_TITLE');settle();send('\r')
    wait('Side 1 · ready');wait('SCI_PASTE_DONE')
    main_held.set()
    send('SCI_SIDE_FOLLOWUP\r');wait('SCI_SIDE_FOLLOWUP_DONE');wait('Side 1 · ready')
    followup = next(r for r in reversed(requests)
                    if 'SCI_SIDE_FOLLOWUP' in json.dumps(r['messages'][-1]))
    assert 'SCI_PASTE_DONE' in json.dumps(followup['messages'])
    assert 'SCI_MAIN_HOLD_DONE' not in json.dumps(followup['messages'])
    send('\x03');wait_main();settle()
    send('\x1f');wait('Side 3 · ready');wait('SCI_SECOND_SIDE_DONE')
    send('\x03');wait_main();settle()
    checks.append('the picker restores independent ongoing sides; Ctrl+C removes only the focused side')
    send('/side SCI_CANCEL_SIDE\r')
    until(lambda:any('SCI_CANCEL_SIDE' in json.dumps(r['messages'][-1]) for r in requests
                     if r.get('messages')), 'side request is in flight')
    send('\x03');wait_main()
    side_held.set();settle()
    assert 'SCI_CLOSED_SIDE_LATE_REPLY' not in output
    checks.append('Ctrl+C closes a running side and its late response never enters either transcript')
    with sqlite3.connect(home/'state.db') as db:
        assert not db.execute("SELECT id FROM sessions WHERE id LIKE 'side-%'").fetchall()
        assert not db.execute("SELECT id FROM messages WHERE content LIKE '%SCI_SECOND_SIDE_DONE%'").fetchall()
    checks.append('side sessions and messages never appear in the retained chat database')
    log = (home/'logs/agent.log').read_text()
    assert 'SCI_SIDE_FOLLOWUP' not in log and 'SCI_PASTE_FIRST' not in log
    checks.append('temporary side prompts are omitted from turn-start logs')
    send('SCI_MAIN_CONTINUE\r');wait('SCI_MAIN_CONTINUE_DONE')
    main=next(r for r in reversed(requests) if 'SCI_MAIN_CONTINUE' in json.dumps(r.get('messages',[])[-1].get('content','')))
    assert 'SCI_PASTE_FIRST' not in json.dumps(main['messages']) and 'SCI_SIDE_IMAGE' not in json.dumps(main['messages'])
    assert secret not in json.dumps(requests) and (home/'.env').read_bytes()==credential_before
    checks.append('main continuation excludes side data and cancelled secrets')


try:
    until(lambda: 'Welcome to Agent Scientist' in output, 'startup banner', timeout=150)
    wait('[main]');settle()
    if not args.queue_steer_only:
        check_existing_interactions()
        settle()
    check_queue_and_steer('MAIN')
    check_queue_and_steer('SIDE', side_number=1 if args.queue_steer_only else 5)
    result={'passed':True,'home':str(home),'checks':checks,'model_requests':len(requests),'faults':faults,'os_clipboard_changed':False,'scientific_jobs':0}
except Exception as error:
    report.with_suffix('.screen.txt').write_text('\n'.join(terminal.display)+'\n')
    result={'passed':False,'home':str(home),'checks':checks,'model_requests':len(requests),'faults':faults,'error':repr(error)}
finally:
    main_held.set();side_held.set()
    for view in ('MAIN', 'SIDE'):
        (home / f'{view}-tool-release').touch()
    if child.poll() is None:
        os.killpg(child.pid,signal.SIGTERM)
        try:child.wait(timeout=10)
        except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait()
    gateway_pid = home/'gateway.pid'
    if gateway_pid.is_file():
        try:
            pid = json.loads(gateway_pid.read_text())['pid']
            environment = (Path('/proc')/str(pid)/'environ').read_bytes().split(b'\0')
            if os.fsencode(f'HERMES_HOME={home}') in environment:
                os.kill(pid, signal.SIGTERM)
        except (FileNotFoundError, ProcessLookupError):
            pass
    os.close(master);server.shutdown();server.server_close()
    report.with_suffix('.live.log').write_text(output)
    report.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
    report.with_suffix('.requests.json').write_text(json.dumps(requests,indent=2)+'\n')
    print(json.dumps(result,indent=2))
raise SystemExit(0 if result['passed'] else 1)
