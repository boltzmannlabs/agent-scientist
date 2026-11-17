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
import signal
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
        if 'MODAL_QUESTION' in text and names:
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
        self.end_headers();self.wfile.write(raw)


server=ThreadingHTTPServer(('127.0.0.1',0),Stub)
threading.Thread(target=server.serve_forever,daemon=True).start()
state='interaction-'+uuid.uuid4().hex[:8]
home,env=launch.environment(args.runtime,state_set=state);launch.initialize(home)
config=json.loads((home/'config.yaml').read_text())
config.update(model={'provider':'custom','default':'sci-modal-check','base_url':f'http://127.0.0.1:{server.server_port}/v1','api_mode':'chat_completions','supports_vision':True},
              agent={'image_input_mode':'native'},
              compression={'enabled':False},auxiliary={'title':{'enabled':False}},platform_toolsets={'cli':['file','clarify']})
(home/'config.yaml').write_text(json.dumps(config))
(home/'.env').write_text('OPENAI_API_KEY=controlled-modal-fixture\n');(home/'.env').chmod(0o600)
credential_before=(home/'.env').read_bytes()
image=home/'workspace/fixture.png';image.write_bytes(image_bytes)
# Native clipboard support uses this explicit remote-terminal transport identity.
# The destination is our captured PTY, never an external SSH connection/clipboard.
env['SSH_CONNECTION']='127.0.0.1 1 127.0.0.1 2'
master,slave=pty.openpty()
import fcntl,struct,termios
fcntl.ioctl(slave,termios.TIOCSWINSZ,struct.pack('HHHH',42,140,0,0))
child=subprocess.Popen([str(launch.interpreter(args.runtime)),'-m','science_layer.entry','--cli'],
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
        report.with_suffix('.live.log').write_text(output)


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


def send(text):os.write(master,text.encode())


def settle():
    deadline=time.monotonic()+.6
    while time.monotonic()<deadline:pump(.1)


try:
    wait('Welcome to Agent Scientist');wait('[main]  main conversation');wait('/ commands');settle()
    send('/boltzmann_login\r');wait('Boltzmann API key');settle()
    send(secret);settle()
    assert secret not in output,'Masked input was echoed as plaintext'
    send('\x1b');until(lambda:'Boltzmann login cancelled' in output,'masked login cancellation')
    assert (home/'.env').read_bytes()==credential_before and not requests
    checks.append('masked Boltzmann cancellation leaves credentials unchanged and sends no model request')
    settle();send('MAIN_MODAL_QUESTION\r');wait('SCI_MAIN_CHOICE');send('\r')
    wait('SCI_MAIN_MODAL_DONE');checks.append('main clarification completes through the actual tool/RPC/modal path')
    settle();send('\x1f');wait('Side · ready');settle()
    assert '\x1b[?1006h' in output,'Side view did not enable terminal mouse reporting'
    send('SIDE_MODAL_QUESTION\r');wait('SCI_SIDE_CHOICE');send('\r')
    wait('SCI_SIDE_MODAL_DONE');wait('Side · ready');wait(copy_marker,timeout=30)
    rows=[(y,row.index(copy_marker)) for y,row in enumerate(terminal.display) if copy_marker in row]
    assert rows,'Copy target was not rendered'
    y,x=rows[-1];start=len(output)
    send(f'\x1b[<0;{x+1};{y+1}M');settle()
    send(f'\x1b[<32;{x+len(copy_marker)};{y+1}M');settle()
    send(f'\x1b[<0;{x+len(copy_marker)};{y+1}m')
    copied=until(lambda:re.search(r'\x1b\]52;c;([^\x07]*)\x07',output[start:]),'captured side drag-copy')
    assert base64.b64decode(copied[1]).decode()==copy_marker
    send('\x03');settle()
    assert child.poll() is None,'Copy selection incorrectly cancelled/exited the CLI'
    checks.append('side drag and Ctrl+C copy use captured OSC52 without cancelling a turn or touching the OS clipboard')
    # Click to drop the selection before typing an independent paste.
    send(f'\x1b[<0;{x+1};{y+1}M\x1b[<0;{x+1};{y+1}m');settle()
    send('\x1b[200~SCI_PASTE_FIRST\nSCI_PASTE_SECOND\x1b[201~\r')
    wait('SCI_PASTE_DONE');checks.append('bracketed multiline paste remains in the side conversation')
    start=len(output);send('\x1f');settle()
    assert 'SCI_SIDE_QUESTION → SCI_SIDE_CHOICE' not in output[start:],'Side modal summary leaked when returning to main'
    checks.append('side clarification summary stays in side; returning to main does not replay it')
    send('/image '+str(image)+'\r');wait('fixture.png');settle()
    send('/btw SCI_SIDE_IMAGE\r');wait('SCI_IMAGE_DONE')
    assert not faults,'; '.join(faults)
    checks.append('explicit main image attachment transfers exactly once to the requested side assignment')
    send('\x1f');settle();send('SCI_MAIN_CONTINUE\r');wait('SCI_MAIN_CONTINUE_DONE')
    main=next(r for r in reversed(requests) if 'SCI_MAIN_CONTINUE' in json.dumps(r.get('messages',[])[-1].get('content','')))
    assert 'SCI_PASTE_FIRST' not in json.dumps(main['messages']) and 'SCI_SIDE_IMAGE' not in json.dumps(main['messages'])
    assert secret not in json.dumps(requests) and (home/'.env').read_bytes()==credential_before
    checks.append('main continuation excludes side data and cancelled secrets')
    result={'passed':True,'home':str(home),'checks':checks,'model_requests':len(requests),'faults':faults,'os_clipboard_changed':False,'scientific_jobs':0}
except Exception as error:
    report.with_suffix('.screen.txt').write_text('\n'.join(terminal.display)+'\n')
    result={'passed':False,'home':str(home),'checks':checks,'model_requests':len(requests),'faults':faults,'error':repr(error)}
finally:
    if child.poll() is None:
        os.killpg(child.pid,signal.SIGTERM)
        try:child.wait(timeout=10)
        except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait()
    os.close(master);server.shutdown();server.server_close()
    report.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
    report.with_suffix('.requests.json').write_text(json.dumps(requests,indent=2)+'\n')
    print(json.dumps(result,indent=2))
raise SystemExit(0 if result['passed'] else 1)
