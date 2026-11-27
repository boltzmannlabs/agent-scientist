"""Actual native CLI -> saved specialist -> approved file -> exact original report."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import argparse,importlib.util,json,os,signal,subprocess,threading,uuid
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py');launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
parser=argparse.ArgumentParser();parser.add_argument('--package',action='store_true');args=parser.parse_args()
label='specialist-package-cli' if args.package else 'specialist-cli'
state='specialist-chat-'+uuid.uuid4().hex[:8]
home,env=launch.environment('candidate',state_set=state);launch.initialize(home)
requests=[]
class Stub(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def do_GET(self):self.respond({'data':[{'id':'sci-specialist-fixture','context_length':131072,'max_completion_tokens':1024}]})
 def respond(self,data,stream=False):
  if stream:
   msg=data['choices'][0]['message'];delta={key:value for key,value in msg.items() if key!='role'}
   chunks=[{**data,'object':'chat.completion.chunk','choices':[{'index':0,'delta':{'role':'assistant',**delta},'finish_reason':None}]},
           {**data,'object':'chat.completion.chunk','choices':[{'index':0,'delta':{},'finish_reason':data['choices'][0]['finish_reason']}]}]
   body=(''.join('data: '+json.dumps(chunk)+'\n\n' for chunk in chunks)+'data: [DONE]\n\n').encode();kind='text/event-stream'
  else:body=json.dumps(data).encode();kind='application/json'
  self.send_response(200);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
 def do_POST(self):
  body=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))));requests.append(body)
  names={tool.get('function',{}).get('name') for tool in body.get('tools',[])}
  messages=body.get('messages',[]);tools=[message for message in messages if message.get('role')=='tool']
  if 'sci_specialist_run' in names or any(str(m.get('content','')).startswith('Use the fixture-reader specialist') for m in messages):
   if tools:message={'role':'assistant','content':'REWRITTEN_PARENT_RESPONSE'};finish='stop'
   else:
    message={'role':'assistant','tool_calls':[{'index':0,'id':'run-fixture','type':'function','function':{'name':'sci_specialist_run' if 'sci_specialist_run' in names else 'tool_call','arguments':json.dumps(({'specialist':'fixture-reader','task':'Read the exact file '+str(home/'workspace/input.txt')+' and report the marker.'}) if 'sci_specialist_run' in names else {'name':'sci_specialist_run','arguments':{'specialist':'fixture-reader','task':'Read the exact file '+str(home/'workspace/input.txt')+' and report the marker.'}})}}]};finish='tool_calls'
  elif tools:
   assert 'APPROVED_SCI_EVIDENCE' in json.dumps(tools)
   message={'role':'assistant','content':'SCI_SPECIALIST_EXACT_REPORT: APPROVED_SCI_EVIDENCE'};finish='stop'
  else:
   message={'role':'assistant','tool_calls':[{'index':0,'id':'read-fixture','type':'function','function':{'name':'read_file','arguments':json.dumps({'path':str(home/'workspace/input.txt')})}}]};finish='tool_calls'
  self.respond({'id':'fixture-'+str(len(requests)),'object':'chat.completion','created':1,'model':'sci-specialist-fixture',
    'choices':[{'index':0,'message':message,'finish_reason':finish}],
    'usage':{'prompt_tokens':100,'completion_tokens':5,'total_tokens':105}},body.get('stream',False))
server=ThreadingHTTPServer(('127.0.0.1',0),Stub);threading.Thread(target=server.serve_forever,daemon=True).start()
config=json.loads((home/'config.yaml').read_text());config.update(model={'provider':'custom','default':'sci-specialist-fixture','base_url':f'http://127.0.0.1:{server.server_port}/v1','api_mode':'chat_completions','context_length':131072},
 compression={'enabled':False},auxiliary={'title':{'enabled':False}},platform_toolsets={'cli':['file'] if args.package else ['file','science_specialists']})
(home/'config.yaml').write_text(json.dumps(config));(home/'.env').write_text('OPENAI_API_KEY=specialist-fixture-only\n');(home/'.env').chmod(0o600)
(home/'workspace/input.txt').write_text('APPROVED_SCI_EVIDENCE\n')
prepare="from plugins.boltzmann.specialists.store import save,Specialist;save(Specialist('fixture-reader','Read supplied scientific evidence.',tools=('read_file',),output='Report the exact evidence marker.'))"
if args.package:
 package=home/'workspace/package';package.mkdir()
 (package/'instructions.md').write_text('Read the explicitly supplied file and report its exact marker.')
 (package/'input.txt').write_text('APPROVED_SCI_EVIDENCE')
 (package/'expected.json').write_text('{}')
 manifest={'schema_version':1,'id':'fixture-reader-package','name':'fixture-reader','version':'1.0.0',
  'authors':['SCI qualification'],'license':'MIT','description':'Read supplied scientific evidence.',
  'sci_requires':'>=0,<1','instructions':'instructions.md','output':'Report the exact marker.',
  'tools':['read_file'],'skills':[],'dependencies':[],'references':[],
  'fixtures':[{'input':'input.txt','expected':'expected.json'}],
  'limits':{'max_iterations':5,'timeout_seconds':60},'platforms':['any']}
 (package/'manifest.yaml').write_text(json.dumps(manifest))
 prepare='''from pathlib import Path
from plugins.boltzmann.host import get_home
from science_layer.subagent_package_install import install
class UI:
 def show(self,text):pass
 def choose(self,text,choices):return choices[0]
install(Path(PACKAGE),get_home(),None,UI())
'''.replace('PACKAGE',repr(str(package)))
result={}
try:
 subprocess.run([str(launch.interpreter('candidate')),'-c',prepare],cwd=ROOT.parent/'builds/candidate',env=env,check=True,capture_output=True,text=True)
 run=subprocess.run([str(ROOT/'bin/sci-prototype'),'--state-set',state,'-q','Use the fixture-reader specialist to read '+str(home/'workspace/input.txt')],cwd=ROOT,env=env,capture_output=True,text=True,timeout=120)
 (ROOT.parent/f'evidence/{label}-smoke.log').write_text(run.stdout+run.stderr)
 assert run.returncode==0,run.stderr[-2000:]
 assert 'SCI_SPECIALIST_EXACT_REPORT' in run.stdout,run.stdout[-4000:]
 assert 'REWRITTEN_PARENT_RESPONSE' not in run.stdout
 records=[row for path in (home/'subagent-runs').glob('*.json')
          if (row:=json.loads(path.read_text())).get('run_id')]
 assert records and all(row['status']=='completed' for row in records)
 result={'passed':True,'home':str(home),'model_requests':len(requests),'saved_run_count':len(records),'native_child_file_execution':True,'exact_report_delivery':True,'installed_package':args.package}
except Exception as error:result={'passed':False,'home':str(home),'model_requests':len(requests),'error':repr(error)}
finally:
 server.shutdown();server.server_close()
 (ROOT.parent/f'evidence/{label}-requests.json').write_text(json.dumps(requests,indent=2)+'\n')
 (ROOT.parent/f'evidence/{label}-smoke.json').write_text(json.dumps(result,indent=2)+'\n')
 print(json.dumps(result,indent=2))
raise SystemExit(0 if result['passed'] else 1)
