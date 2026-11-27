"""Exercise registered scientific tools against a loopback-only API fixture.

The result is transport/integration evidence, never a scientific prediction.
No live credential, production upload, scientific job or credit deduction runs.
"""
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import argparse
import importlib.util
import json
import subprocess
import sys
import threading
import uuid

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'distribution/scripts'))
from assemble import assemble
from qualification_transport import write
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py')
launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--runtime',choices=['baseline','candidate'],default='candidate')
args=parser.parse_args()
calls=[]
artifact=b'{"fixture_only":true,"scientific_result":false}\n'
water=b'3\nwater\nO 0 0 0\nH 0 0 1\nH 0 1 0\n'


class Fixture(BaseHTTPRequestHandler):
    def log_message(self,*args):pass

    def body(self):return self.rfile.read(int(self.headers.get('Content-Length',0)))

    def send(self,payload,kind='application/json'):
        raw=payload if isinstance(payload,bytes) else json.dumps(payload).encode()
        self.send_response(200);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(raw)))
        self.end_headers();self.wfile.write(raw)

    def do_GET(self):
        calls.append(('GET',self.path))
        if self.path=='/api/agent-authenticate':
            self.send({'success':True,'email':'wire-check@example.test','credits':100,'freezedCredits':0})
        elif self.path=='/api/result':
            data=json.loads(self.body());assert data=={'job_name':'Single_Point_Energy','docId':'fixture-wire-job'}
            self.send({'status':'completed','job_name':'Single_Point_Energy','docId':'fixture-wire-job',
                       'output_url':f'http://127.0.0.1:{self.server.server_port}/fixture-result.json'})
        elif self.path=='/fixture-result.json':self.send(artifact)
        else:self.send_error(404)

    def do_POST(self):
        calls.append(('POST',self.path))
        if self.path=='/api/fileUpload':
            data=self.body();assert water in data
            self.send({'status':True,'fileDetails':{'folderPath':'fixture/water.xyz'}})
        elif self.path=='/api/submit-job':
            data=json.loads(self.body())
            assert data['job_name']=='Single_Point_Energy' and data['experimentData']['molecule_path']=='fixture/water.xyz'
            self.send({'success':True,'docId':'fixture-wire-job'})
        else:self.send_error(404)


server=ThreadingHTTPServer(('127.0.0.1',0),Fixture)
threading.Thread(target=server.serve_forever,daemon=True).start()
state='scientific-wire-'+uuid.uuid4().hex[:8]
home,env=launch.environment(args.runtime,state_set=state);launch.initialize(home)
home_b=home/'profiles/b';launch.initialize(home_b)
for owner in (home,home_b):
    config=json.loads((owner/'config.yaml').read_text())
    config.setdefault('gateway',{})['standalone']=True
    (owner/'config.yaml').write_text(json.dumps(config))
(home/'workspace/water.xyz').write_bytes(water)
build=assemble(args.runtime,target=ROOT.parent/'builds'/('scientific-wire-fixture-'+uuid.uuid4().hex[:8]))
origin=f'http://127.0.0.1:{server.server_port}'
write(build,{'nodeapis.boltzmann.co':origin,'nodejsdev.grsmano.shop':origin})
# Deliberately reproduce an old gateway's missing registry entry. This RPC
# exists only in this transport-confined, disposable qualification assembly.
with (build/'plugins/boltzmann/__init__.py').open('a') as plugin:
    plugin.write("\n    def forget_workflow(params,**context):\n"
        "        from hermes_cli.plugins import get_plugin_manager\n"
        "        get_plugin_manager().remove_plugin_skill('boltzmann:tools')\n"
        "        return {'removed':True}\n"
        "    ctx.register_rpc('qualification.forget-workflow',forget_workflow)\n")
env.update(PYTHONPATH=str(build),HERMES_INSTALL_ROOT=str(build))
env['SCI_WIRE_SECOND_HOME']=str(home_b)
code='''import json,os,time
from pathlib import Path
from plugins.boltzmann.host import get_home,profile_scope,PluginState
from plugins.boltzmann import onboarding,auth
from plugins.boltzmann.receipt_store import ReceiptStore
from hermes_cli.plugins import discover_plugins
from model_tools import discover_builtin_tools,handle_function_call
home=get_home(); b=Path(os.environ['SCI_WIRE_SECOND_HOME'])
def invoke(name,arguments):
 result=json.loads(handle_function_call(name,arguments,enabled_toolsets=['boltzmann']))
 assert 'error' not in result,result
 return result
def setup():
 discover_plugins(force=True);discover_builtin_tools()
assert not auth.available()
assert onboarding.verify_and_save(token='wire-fixture-key').authenticated
setup()
state=PluginState('boltzmann');state.set('unrelated',{'preserve':True})
authorization=state.get('authorization')
payload={'task_name':'fixture-water','method':'B3LYP','basis':'def2-TZVP','charge':0,'spin_multiplicity':'1','dispersion':'D3BJ'}
upload=invoke('boltzmann_upload',{'local_path':str(home/'workspace/water.xyz'),'job_name':'Single_Point_Energy',
 'input_field':'molecule_path','experiment_data':payload,'allow_partial_validation':True})
assert upload['status']=='uploaded' and upload['s3_path']=='fixture/water.xyz'
assert len(ReceiptStore().inspect()['records'])==1
payload['molecule_path']=upload['s3_path']
submitted=invoke('boltzmann_submit',{'job_name':'Single_Point_Energy','experiment_name':'Controlled wire check',
 'experiment_data':payload,'allow_partial_validation':True})
assert submitted['doc_id']=='fixture-wire-job',submitted
pending=ReceiptStore().inspect()
assert any(row.get('protected_reason') for row in pending['records'])
status=invoke('boltzmann_status',{'job_name':'Single_Point_Energy','doc_id':submitted['doc_id']})
assert status['job_terminal_confirmed'] and status['status']=='completed'
download=invoke('boltzmann_download',{'download_url':status['output_url']})
paths=download['output_paths'];assert len(paths)==1 and Path(paths[0]).is_relative_to(home)
assert json.loads(Path(paths[0]).read_text())=={'fixture_only':True,'scientific_result':False}
with profile_scope(b):
 setup();assert not auth.available()
 denied=json.loads(handle_function_call('boltzmann_upload',{'local_path':str(home/'workspace/water.xyz'),
  'job_name':'Single_Point_Energy','input_field':'molecule_path'},enabled_toolsets=['boltzmann']))
 assert denied.get('error') and not (b/'.env').exists()
with profile_scope(home):
 setup();assert auth.available()
 assert state.get('authorization')==authorization and state.get('unrelated')=={'preserve':True}
 records=ReceiptStore().inspect()['records']
 assert any(row.get('eligible_after',0) and row['eligible_after']>time.time() for row in records)
 assert not any(key.startswith('upload:') for key in json.loads(state.path.read_text()))
from hermes_cli.gateway_runtime import ensure_gateway_runtime,control_home_for
from hermes_cli.gateway_connection import GatewayConnection
for owner,key in ((home,'wire-fixture-key'),(b,'wire-fixture-key-b'),(home,'wire-fixture-key')):
 with profile_scope(owner):
  ready=ensure_gateway_runtime(owner,idle_exit=True)
  assert ready.endpoint and control_home_for(owner,ready.endpoint)==owner
  connection=GatewayConnection()
  try:
   connection.call('plugin.boltzmann.qualification.forget-workflow')
   assert not connection.call('plugin.boltzmann.workflow.get')['skill_available']
   message=onboarding.login(token=key)
   assert 'workflow setup needs attention' not in message and 'did not confirm' not in message and 'cannot confirm' not in message,message
   observed=connection.call('plugin.boltzmann.workflow.get')
   assert observed['skill_available'] and observed['authorized_locally'],observed
   assert auth.current_key()==key
  finally:connection.close()
with profile_scope(home):
 assert state.get('authorization')==authorization and state.get('unrelated')=={'preserve':True}
print('SCI_WIRE_RESULT='+json.dumps({'passed':True,'home':str(home),'upload_receipt_id':upload['receipt_id'],
 'doc_id':submitted['doc_id'],'download_paths':paths,'record_count':len(records),'profile_round_trip':True,
 'authorization_preserved':True,'unrelated_state_preserved':True,'retention_preserved':True,
 'gateway_login_round_trip':True,'gateway_skill_reloads':3}))
'''
report=ROOT.parent/'evidence'/f'{args.runtime}-scientific-wire'
try:
    run=subprocess.run([str(launch.interpreter(args.runtime)),'-c',code],cwd=build,env=env,
                       capture_output=True,text=True,timeout=180)
    report.with_suffix('.log').write_text(run.stdout+'\n'+run.stderr)
    assert run.returncode==0,run.stdout[-4000:]+run.stderr[-4000:]
    result=json.loads(run.stdout.split('SCI_WIRE_RESULT=')[-1].strip())
    assert calls.count(('POST','/api/fileUpload'))==1 and calls.count(('POST','/api/submit-job'))==1
    assert ('POST','/api/agent-update') not in calls
    result.update(calls=calls,production_jobs=0,real_uploads=0,model_requests=0,credit_deductions=0,
                  external_transports_blocked=True)
except Exception as error:
    result={'passed':False,'home':str(home),'error':repr(error),'calls':calls,'production_jobs':0}
finally:
    server.shutdown();server.server_close()
    report.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
raise SystemExit(0 if result['passed'] else 1)
