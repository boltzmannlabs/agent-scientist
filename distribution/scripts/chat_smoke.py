"""Run a real CLI/gateway request against a local model stub, never a paid provider."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import argparse,importlib.util,json,subprocess,threading,uuid
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py');launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
p=argparse.ArgumentParser();p.add_argument('--runtime',default='candidate',choices=['baseline','candidate']);args=p.parse_args()
requests=[]
class Stub(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):
  self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers()
  self.wfile.write(json.dumps({'data':[{'id':'sci-local-check','context_length':131072,'max_completion_tokens':1024}]}).encode())
 def do_POST(self):
  body=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))));requests.append(body)
  payload={'id':'sci-controlled-response','object':'chat.completion','created':1,'model':'sci-local-check',
   'choices':[{'index':0,'message':{'role':'assistant','content':'SCI_LOCAL_CHAT_OK'},'finish_reason':'stop'}],
   'usage':{'prompt_tokens':100,'completion_tokens':5,'total_tokens':105}}
  if body.get('stream'):
   first={**payload,'object':'chat.completion.chunk','choices':[{'index':0,'delta':{'role':'assistant','content':'SCI_LOCAL_CHAT_OK'},'finish_reason':None}]}
   last={**payload,'object':'chat.completion.chunk','choices':[{'index':0,'delta':{},'finish_reason':'stop'}]}
   data=('data: '+json.dumps(first)+'\n\ndata: '+json.dumps(last)+'\n\ndata: [DONE]\n\n').encode();kind='text/event-stream'
  else:data=json.dumps(payload).encode();kind='application/json'
  self.send_response(200);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)

server=ThreadingHTTPServer(('127.0.0.1',0),Stub);threading.Thread(target=server.serve_forever,daemon=True).start()
name='check-'+uuid.uuid4().hex[:10];home,env=launch.environment(args.runtime,name);launch.initialize(home)
config=json.loads((home/'config.yaml').read_text());endpoint=f'http://127.0.0.1:{server.server_port}/v1'
config.update(model={'provider':'custom','default':'sci-local-check','base_url':endpoint,'api_mode':'chat_completions'},
 compression={'enabled':False},auxiliary={'title':{'enabled':False},'title_generation':{'enabled':False}},
 agent={'skip_context_files':True},platform_toolsets={'cli':['file']})
(home/'config.yaml').write_text(json.dumps(config));(home/'.env').write_text('OPENAI_API_KEY=controlled-fixture-key\n');(home/'.env').chmod(0o600)
report=ROOT.parent/'evidence'/f'{args.runtime}-chat-smoke.log'
try:
 with report.open('w') as out:
  result=subprocess.run([str(ROOT/'bin/sci-prototype'),'--runtime',args.runtime,'-p',name,'--cli','-q','Reply with the controlled marker.'],cwd=ROOT,stdout=out,stderr=subprocess.STDOUT,timeout=120)
 text=report.read_text();print(text[-8000:])
 evidence={'profile':str(home),'exit_code':result.returncode,'model_requests':len(requests),'answer_visible':'SCI_LOCAL_CHAT_OK' in text}
 (ROOT.parent/'evidence'/f'{args.runtime}-chat-smoke.json').write_text(json.dumps(evidence,indent=2))
 if result.returncode or not evidence['answer_visible']:raise SystemExit(1)
finally:server.shutdown();server.server_close()
