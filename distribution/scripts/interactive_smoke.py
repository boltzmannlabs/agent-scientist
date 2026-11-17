"""Drive the real prototype CLI with a controlled local model and a private profile."""
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
import hashlib,importlib.util,json,os,pty,select,signal,subprocess,threading,time,uuid,sqlite3,sys
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py');launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
try:
 import pyte
except ImportError:
 _,tool_env=launch.environment('candidate')
 code="from pathlib import Path;import pm,json;python=pm.ensure_environment('sci-terminal-qualification',['pyte==0.8.2'],root=Path("+repr(str(ROOT.parent/'environments/terminal-qualification'))+"),explicit=True);print('SCI_TERMINAL_PYTHON='+json.dumps(str(python)))"
 ready=subprocess.run([str(launch.interpreter('candidate')),'-c',code],cwd=ROOT.parent/'builds/candidate',env=tool_env,capture_output=True,text=True,check=True)
 python=json.loads(ready.stdout.split('SCI_TERMINAL_PYTHON=')[-1].strip())
 os.execve(python,[python,str(Path(__file__).resolve()),*sys.argv[1:]],tool_env)
requests=[]
pending_started=threading.Event();release_pending=threading.Event()
class Stub(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):self.send({'data':[{'id':'sci-local-check','context_length':131072,'max_completion_tokens':1024}]})
 def send(self,data):
  encoded=json.dumps(data).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(encoded)));self.end_headers();self.wfile.write(encoded)
 def do_POST(self):
  body=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))));requests.append(body)
  content=str(next((m.get('content','') for m in reversed(body.get('messages',[])) if m.get('role')=='user'),''))
  if content=='main pending question':pending_started.set();release_pending.wait(60)
  names=[('side long history question','\n'.join('SCI_SIDE_ROW_'+str(index).zfill(4) for index in range(300))+'\nSCI_SIDE_LONG_END'),('main pending question','SCI_MAIN_PENDING_OK'),('side concurrent question','SCI_SIDE_CONCURRENT_OK'),('side restore question','SCI_SIDE_RESTORE_OK'),('profile b marker question','SCI_PROFILE_B_OK'),('main followup question','SCI_MAIN_FOLLOWUP_OK'),('side followup question','SCI_SIDE_FOLLOWUP_OK'),('side marker question','SCI_SIDE_OK'),('main marker question','SCI_MAIN_OK')]
  answer=next((marker for phrase,marker in names if phrase in content),'Controlled auxiliary response')
  base={'id':'controlled-'+str(len(requests)),'object':'chat.completion','created':1,'model':'sci-local-check','usage':{'prompt_tokens':100,'completion_tokens':5,'total_tokens':105}}
  if not body.get('stream'):self.send({**base,'choices':[{'index':0,'message':{'role':'assistant','content':answer},'finish_reason':'stop'}]});return
  parts=[{**base,'object':'chat.completion.chunk','choices':[{'index':0,'delta':{'role':'assistant','content':answer},'finish_reason':None}]},{**base,'object':'chat.completion.chunk','choices':[{'index':0,'delta':{},'finish_reason':'stop'}]}]
  data=(''.join('data: '+json.dumps(part)+'\n\n' for part in parts)+'data: [DONE]\n\n').encode()
  self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
server=ThreadingHTTPServer(('127.0.0.1',0),Stub);threading.Thread(target=server.serve_forever,daemon=True).start()
name='interactive-'+uuid.uuid4().hex[:8];state_set='qualification-'+uuid.uuid4().hex[:8];home,env=launch.environment('candidate',name,state_set);launch.initialize(home)
config=json.loads((home/'config.yaml').read_text());config.update(model={'provider':'custom','default':'sci-local-check','base_url':f'http://127.0.0.1:{server.server_port}/v1','api_mode':'chat_completions'},compression={'enabled':False},auxiliary={'title':{'enabled':False}},platform_toolsets={'cli':['file']})
(home/'config.yaml').write_text(json.dumps(config));(home/'.env').write_text('OPENAI_API_KEY=fixture-only\n');(home/'.env').chmod(0o600)
other='profile-b-'+uuid.uuid4().hex[:8]
other_home,_=launch.environment('candidate',other,state_set);launch.initialize(other_home)
other_config={**config,'terminal':{'backend':'local','cwd':str(other_home/'workspace')}}
(other_home/'config.yaml').write_text(json.dumps(other_config));(other_home/'.env').write_text('OPENAI_API_KEY=fixture-only-b\n');(other_home/'.env').chmod(0o600)
master,slave=pty.openpty();child=subprocess.Popen([str(ROOT/'bin/sci-prototype'),'--state-set',state_set,'-p',name,'--cli'],cwd=ROOT,stdin=slave,stdout=slave,stderr=slave,start_new_session=True);os.close(slave)
output='';checks=[]
terminal=pyte.Screen(80,24);stream=pyte.Stream(terminal)
def wait(needle,timeout=45,start=0):
 global output
 end=time.monotonic()+timeout
 while time.monotonic()<end:
  if needle in output[start:] or needle in '\n'.join(terminal.display):return
  if child.poll() is not None:raise RuntimeError('CLI exited before '+needle)
  ready,_,_=select.select([master],[],[],.2)
  if ready:
   try:
    chunk=os.read(master,65536).decode(errors='replace');output+=chunk;stream.feed(chunk)
    (ROOT.parent/'evidence/interactive-smoke-live.log').write_text(output)
   except OSError:break
 raise RuntimeError('Did not observe '+needle)
def send(text):os.write(master,text.encode())
try:
 wait('Welcome to Agent Scientist',60);time.sleep(2)
 send('main marker question\r');wait('SCI_MAIN_OK',60)
 checks.append('main model request')
 start=len(output);send('\x1f');wait('Side · ready',15,start)
 checks.append('Ctrl+/ same-process side view')
 send('side marker question\r');wait('SCI_SIDE_OK',45,start)
 checks.append('side model request')
 start=len(output);send('side followup question\r');wait('SCI_SIDE_FOLLOWUP_OK',45,start)
 checks.append('multi-turn side model request')
 start=len(output);send('side long history question\r');wait('SCI_SIDE_LONG_END',45,start)
 start=len(output);send('\x1b[1;5H');wait('Resumed session',15,start)
 start=len(output);send('\x1b[1;5F');wait('SCI_SIDE_LONG_END',15,start)
 checks.append('300-line side transcript scrolls to head and tail while composer stays usable')
 start=len(output);send('\x1f');time.sleep(1);send('main followup question\r');wait('SCI_MAIN_FOLLOWUP_OK',45,start)
 checks.append('return to main model request')
 # The model-facing parent prefix never acquired either side question.
 main_request=next(request for request in reversed(requests) if request['messages'][-1].get('content')=='main followup question')
 assert 'side marker question' not in json.dumps(main_request['messages'])
 assert 'main marker question' in json.dumps(main_request['messages'])
 checks.append('parent history isolation')
 # The parent completes while the side view is active; its text must stay buffered until return.
 send('main pending question\r')
 assert pending_started.wait(30),'The parent request did not begin.'
 start=len(output);send('\x1f');wait('Side · ready',15,start)
 send('side concurrent question\r');wait('SCI_SIDE_CONCURRENT_OK',45,start)
 release_pending.set()
 deadline=time.monotonic()+30
 while time.monotonic()<deadline:
  with sqlite3.connect('file:'+str(home/'state.db')+'?mode=ro',uri=True) as db:
   done=db.execute("SELECT 1 FROM messages WHERE role='assistant' AND content LIKE ? LIMIT 1",('%SCI_MAIN_PENDING_OK%',)).fetchone()
  ready,_,_=select.select([master],[],[],.2)
  if ready:
   chunk=os.read(master,65536).decode(errors='replace');output+=chunk;stream.feed(chunk)
  if done:break
 else:raise RuntimeError('The parent completion was not persisted while the side view was open.')
 assert 'SCI_MAIN_PENDING_OK' not in output[start:],'Parent completion leaked into the side view.'
 send('\x1f');wait('SCI_MAIN_PENDING_OK',15,start)
 checks.append('concurrent parent completion stays buffered until returning from side')
 # Switching profiles reuses native persisted conversations and separate credential/workspaces.
 start=len(output);send('/activate '+other+'\r');wait('Welcome to Agent Scientist',60,start);time.sleep(2)
 send('profile b marker question\r');wait('SCI_PROFILE_B_OK',45,start)
 b_request=next(request for request in reversed(requests) if request['messages'][-1].get('content')=='profile b marker question')
 assert 'main marker question' not in json.dumps(b_request['messages'])
 checks.append('profile B starts with isolated history')
 start=len(output);send('/activate '+name+'\r');wait('Welcome to Agent Scientist',60,start);time.sleep(2)
 send('main followup question\r');wait('SCI_MAIN_FOLLOWUP_OK',45,start)
 resumed_main=next(request for request in reversed(requests) if request['messages'][-1].get('content')=='main followup question')
 assert 'main marker question' in json.dumps(resumed_main['messages'])
 assert 'profile b marker question' not in json.dumps(resumed_main['messages'])
 checks.append('A → B → A resumes native parent context')
 start=len(output);send('\x1f');wait('Side · ready',15,start)
 send('side restore question\r');wait('SCI_SIDE_RESTORE_OK',45,start)
 restored=next(request for request in reversed(requests) if str(request['messages'][-1].get('content','')).endswith('side restore question'))
 assert 'side followup question' in json.dumps(restored['messages'])
 checks.append('saved side conversation restored after profile round trip')
 send('\x1f');time.sleep(1)
 result={'checks':checks,'model_requests':len(requests),'profile':str(home),'passed':True}
except Exception as error:
 result={'checks':checks,'model_requests':len(requests),'profile':str(home),'passed':False,'error':str(error)}
finally:
 release_pending.set()
 (ROOT.parent/'evidence/interactive-smoke.log').write_text(output)
 (ROOT.parent/'evidence/interactive-smoke.json').write_text(json.dumps(result,indent=2))
 print(json.dumps(result,indent=2));send('\x04')
 try:child.wait(timeout=10)
 except subprocess.TimeoutExpired:
  os.killpg(child.pid,signal.SIGTERM)
  try:child.wait(timeout=5)
  except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait()
 os.close(master);server.shutdown();server.server_close()
raise SystemExit(0 if result['passed'] else 1)
