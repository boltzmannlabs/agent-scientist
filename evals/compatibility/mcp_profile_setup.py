"""Verify profile MCP setup through real native handshakes on loopback only.

No live credentials, research tool calls, external services or paid jobs are used.
"""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import argparse,importlib.util,json,subprocess,sys,threading,uuid

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'distribution/scripts'))
from assemble import assemble
from qualification_transport import write
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py')
launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--runtime',choices=['baseline','candidate'],default='candidate')
args=parser.parse_args();calls=[]


class Fixture(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*args):pass
    def send_json(self,payload,status=200):
        data=json.dumps(payload).encode() if payload is not None else b''
        self.send_response(status);self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def do_GET(self):self.send_json(None,405)
    def do_DELETE(self):self.send_json(None,405)
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))))
        key=self.headers.get('X-Api-Key');method=body.get('method')
        status=200 if key in {'fixture-a','fixture-b'} else 401
        calls.append({'path':self.path,'method':method,'status':status})
        if status==401:self.send_json({'error':'Controlled authentication failure'},401);return
        if 'id' not in body:self.send_json(None,202);return
        if method=='initialize':result={'protocolVersion':body['params']['protocolVersion'],
            'capabilities':{'tools':{}},'serverInfo':{'name':'sci-loopback-qualification','version':'1'}}
        elif method=='tools/list':result={'tools':[{'name':name,'description':name+' fixture tool',
            'inputSchema':{'type':'object','properties':{}}} for name in ('approved','not-selected')]}
        elif method=='ping':result={}
        else:self.send_json({'jsonrpc':'2.0','id':body['id'],'error':{'code':-32601,'message':'No research tools executed'}},400);return
        self.send_json({'jsonrpc':'2.0','id':body['id'],'result':result})


server=ThreadingHTTPServer(('127.0.0.1',0),Fixture)
threading.Thread(target=server.serve_forever,daemon=True).start()
state='mcp-profile-setup-'+uuid.uuid4().hex[:8]
home,env=launch.environment(args.runtime,state_set=state);launch.initialize(home)
build=assemble(args.runtime,target=ROOT.parent/'builds'/('mcp-profile-fixture-'+uuid.uuid4().hex[:8]))
write(build,{})
env.update(PYTHONPATH=str(build),HERMES_INSTALL_ROOT=str(build),SCI_MCP_FIXTURE_URL=f'http://127.0.0.1:{server.server_port}/mcp')
code='''import json,os
from types import SimpleNamespace
from plugins.boltzmann import profiles,services
from plugins.boltzmann.host import get_home,profile_scope,read_config,update_config,save_secret
from science_layer.service_wizard import selections
from science_layer.skill_add import Cancelled
from agent.secret_scope import get_secret
home=get_home();a=profiles.create('a');b=profiles.create('b')
raw={'url':os.environ['SCI_MCP_FIXTURE_URL'],'transport':'http','auth':'none','enabled':False,'connect_timeout':3,
 'headers':{'X-Api-Key':'${env:SCI_FIXTURE_MCP_KEY}'},
 'tools':{'include':['approved'],'resources':False,'prompts':False}}
for owner,key in [(a,'fixture-a'),(b,'fixture-b')]:
 with profile_scope(owner):
  update_config(lambda cfg:cfg.update(mcp_servers={'controlled':raw}))
  save_secret('SCI_FIXTURE_MCP_KEY',key)
messages=[];rounds=[];prompts=[]
def run(owner,first_key,fail_action='Choose another credential',empty_once=False):
 with profile_scope(owner):current=read_config()
 expected={n:(owner/n).read_bytes() for n in ('config.yaml','.env')}
 keys=iter([first_key,'fixture-a' if owner==a else 'fixture-b'])
 tool_panels=[]
 def choose(question,options):
  prompts.append(question)
  if 'SCI_FIXTURE_MCP_KEY' in question:return 'Enter new profile key'
  if 'setup failed' in question:
   if fail_action=='Cancel':raise Cancelled()
   return fail_action
  return options[0]
 def many(title,options,selected=()):
  if title=='MCP connections':return ['mcp:controlled']
  if title.startswith('Plugins'):return []
  tool_panels.append(set(selected));assert set(selected)=={'approved'}
  return [] if empty_once and len(tool_panels)==1 else list(selected)
 ui=SimpleNamespace(choose=choose,many=many,secret=lambda *args:next(keys),show=messages.append)
 try:result=selections(ui,current,target_home=owner)
 except Cancelled:
  assert fail_action=='Cancel';result=None
 assert {n:(owner/n).read_bytes() for n in expected}==expected
 if result:
  assert result[0]['config']['enabled']
  assert result[0]['config']['tools']['include']==['approved']
  profiles.update('a' if owner==a else 'b',services=result,reviewed_services=ui.reviewed_services)
 rounds.append({'profile':owner.name,'outcome':'cancelled' if result is None else 'saved' if result else 'service removed','tool_panels':len(tool_panels)})
 if first_key=='fixture-invalid':
  expected='cancelled' if fail_action=='Cancel' else 'service removed' if fail_action=='Remove service' else 'saved'
  assert rounds[-1]['outcome']==expected,{'expected':expected,'rounds':rounds,'prompts':prompts,'messages':messages}
run(a,'fixture-invalid','Cancel')
run(a,'fixture-invalid','Remove service')
run(a,'fixture-invalid',empty_once=True)
run(b,'fixture-b')
run(a,'fixture-a')
for owner,expected in [(a,'fixture-a'),(b,'fixture-b'),(a,'fixture-a')]:
 with profile_scope(owner):
  assert get_secret('SCI_FIXTURE_MCP_KEY')==expected
  cfg=read_config();assert cfg['mcp_servers']['controlled']['tools']['include']==['approved']
  discovery=services.discover('controlled',approve_network=True,approve_local_execution=False)
  other=b if owner==a else a
  with profile_scope(other):
   try:services.reviewed_mcp('controlled',discovery['token'],['approved'])
   except ValueError:pass
   else:raise AssertionError('Discovery approval crossed a profile boundary')
assert not (home/'.env').exists()
assert all('fixture-invalid' not in str(text) and 'fixture-a' not in str(text) and 'fixture-b' not in str(text) for text in messages)
print('SCI_MCP_SETUP='+json.dumps({'rounds':rounds,'profile_isolation':True,'unchanged_until_save':True,'future_tools_not_granted':True,'discovery_token_scoped':True}))
'''
report=ROOT.parent/'evidence'/(args.runtime+'-mcp-profile-setup.json')
try:
    process=subprocess.run([str(launch.interpreter(args.runtime)),'-c',code],cwd=build,env=env,capture_output=True,text=True,timeout=180)
    report.with_suffix('.log').write_text(process.stdout+process.stderr)
    assert process.returncode==0,(process.stdout+process.stderr)[-6000:]
    check=json.loads(process.stdout.split('SCI_MCP_SETUP=')[-1].strip())
    assert not any(row['method']=='tools/call' for row in calls)
    assert any(row['status']==401 for row in calls) and any(row['method']=='tools/list' for row in calls)
    result={'passed':True,'home':str(home),'runtime':args.runtime,'checks':check,'requests':calls,'production_jobs':0,'research_tool_calls':0}
except Exception as error:
    result={'passed':False,'home':str(home),'error':str(error),'requests':calls,'production_jobs':0}
finally:
    server.shutdown();server.server_close()
    report.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
raise SystemExit(0 if result['passed'] else 1)
