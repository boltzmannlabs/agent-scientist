"""Native Boltzmann chat/account display with fake login and a controlled local gateway."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import argparse,importlib.util,json,os,pty,select,signal,subprocess,threading,time,uuid
from assemble import assemble
from qualification_transport import write
ROOT=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser();parser.add_argument('--switch-only',action='store_true');args=parser.parse_args()
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py')
launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
state='boltz-chat-'+uuid.uuid4().hex[:8]
home,env=launch.environment('candidate',state_set=state);launch.initialize(home)
seen=[];checks=[]
class Stub(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,value):
        raw=json.dumps(value).encode();self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        if self.path.endswith('/agent-authenticate'):
            body=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))))
            assert body=={'apiToken':'fixture-science-key'}
            self.send({'success':True,'email':'controlled-scientist@example.test','credits':100,'freezedCredits':5})
        else:self.send({'data':[{'id':name,'context_length':131072+index*10000,'max_completion_tokens':4096} for index,name in enumerate(('qwen','glm','discoveryrsi','codex','fixture-other'))]})
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))))
        if self.path!='/v1/chat/completions':
            self.send_error(404,'Controlled fixture has no metadata probe at this route');return
        seen.append(body)
        assert self.headers.get('Authorization')=='Bearer fixture-science-key'
        self.send({'id':'controlled-boltz-response','object':'chat.completion','created':1,'model':body['model'],
            'choices':[{'index':0,'message':{'role':'assistant','content':'SCI_BOLTZ_LOCAL_OK'},'finish_reason':'stop'}],
            'usage':{'prompt_tokens':200,'completion_tokens':30,'total_tokens':230},
            'billing':{'managed_by':'boltzmann_gateway','status':'submitted','input_credits':'0.02','output_credits':'0.01','total_credits':'0.03'},
            'account':{'email':'controlled-scientist@example.test','credits':99.97,'freezedCredits':5}})
server=ThreadingHTTPServer(('127.0.0.1',0),Stub);threading.Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}'
build=assemble('candidate',target=ROOT.parent/'builds'/('boltz-fixture-'+uuid.uuid4().hex[:8]))
write(build,{'nodejsdev.grsmano.shop':base})
env.update(PYTHONPATH=str(build),HERMES_INSTALL_ROOT=str(build))
setup='''from plugins.boltzmann.host import update_config
from plugins.boltzmann.onboarding import login
update_config(lambda c:c.update(providers={'boltzmann_models':{'base_url':ENDPOINT}},auxiliary={'title':{'enabled':False}},compression={'enabled':False},platform_toolsets={'cli':['file']}))
print(login(token='fixture-science-key'))
'''
try:
    with (ROOT.parent/'evidence/boltzmann-chat-smoke.log').open('w') as log:
        subprocess.run([str(launch.interpreter('candidate')),'-c','ENDPOINT='+repr(base+'/v1')+'\n'+setup],cwd=build,env=env,check=True,stdout=log,stderr=subprocess.STDOUT)
        for alias in (() if args.switch_only else ('qwen','glm','discoveryrsi','codex')):
            save="from plugins.boltzmann.host import update_config; update_config(lambda c:c.update(model={'provider':'boltzmann_models','base_url':"+repr(base+'/v1')+",'default':"+repr(alias)+",'api_mode':'chat_completions'}))"
            subprocess.run([str(launch.interpreter('candidate')),'-c',save],cwd=build,env=env,check=True,stdout=log,stderr=subprocess.STDOUT)
            result=subprocess.run([str(launch.interpreter('candidate')),'-m','science_layer.entry','--cli','-q','Reply with the controlled Boltzmann marker.'],cwd=home/'workspace',env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=90)
            log.write(result.stdout);log.flush()
            assert result.returncode==0 and 'SCI_BOLTZ_LOCAL_OK' in result.stdout,'Chat did not complete for '+alias
            assert 'Token usage: input 200' in result.stdout and 'Total credits: 0.03' in result.stdout,'Account display missing for '+alias
            assert seen[-1]['model']==alias and seen[-1]['stream'] is False
            checks.append({'model':alias,'chat':True,'gateway_usage_display':True})
        # A fresh gateway starts on another provider, then switches in-session.
        # Presentation must follow the actual request, not the saved default.
        setup_switch='''from plugins.boltzmann import profiles
from plugins.boltzmann.host import profile_scope,update_config
from plugins.boltzmann.onboarding import login
owner=profiles.create('model-hop')
with profile_scope(owner):
    update_config(lambda c:c.update(model={'provider':'custom','default':'fixture-other','base_url':ENDPOINT,'api_mode':'chat_completions'},providers={'boltzmann_models':{'base_url':ENDPOINT}}))
    login(token='fixture-science-key')
'''
        subprocess.run([str(launch.interpreter('candidate')),'-c','ENDPOINT='+repr(base+'/v1')+'\n'+setup_switch],cwd=build,env=env,check=True,stdout=log,stderr=subprocess.STDOUT)
        target=home/'profiles/model-hop';profile_env={**env,'HERMES_HOME':str(target)}
        master,slave=pty.openpty()
        child=subprocess.Popen([str(launch.interpreter('candidate')),'-m','science_layer.entry','--cli'],cwd=target/'workspace',env=profile_env,
            stdin=slave,stdout=slave,stderr=slave,start_new_session=True);os.close(slave)
        output=''
        def wait(needle,timeout=60,start=0):
            global output
            deadline=time.monotonic()+timeout
            while time.monotonic()<deadline:
                if needle in output[start:]:return
                if child.poll() is not None:raise AssertionError('CLI ended before '+needle)
                ready,_,_=select.select([master],[],[],.2)
                if ready:
                    output+=os.read(master,65536).decode(errors='replace')
                    (ROOT.parent/'evidence/boltzmann-model-switch-live.log').write_text(output)
            raise AssertionError('Model-switch UI did not show '+needle)
        try:
            wait('Welcome to Agent Scientist')
            wait('model-hop ❯')
            os.write(master,b'/model qwen --provider boltzmann_models\r')
            wait('Model switched: qwen')
            os.write(master,b'Reply with the controlled marker after switching provider.\r')
            wait('SCI_BOLTZ_LOCAL_OK')
            wait('Total credits: 0.03',30)
            checks.append({'cross_provider_switch':True,'gateway_usage_display':True})
            usage_start=len(output)
            os.write(master,b'/usage\r')
            wait('Session Token Usage',30,start=usage_start)
            wait('controlled-scientist@example.test',30,start=usage_start)
            wait('Available credits: 99.97',30,start=usage_start)
            checks.append({'usage_account_from_owning_gateway':True})
        finally:
            (ROOT.parent/'evidence/boltzmann-model-switch.log').write_text(output)
            os.write(master,b'\x04')
            try:child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid,signal.SIGTERM)
                try:child.wait(timeout=5)
                except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait()
            os.close(master)
    result={'passed':True,'home':str(home),'checks':checks,'requests':len(seen),'client_deductions':0,'scientific_jobs':0}
except Exception as error:result={'passed':False,'home':str(home),'checks':checks,'requests':len(seen),'error':repr(error)}
finally:
    server.shutdown();server.server_close()
    (ROOT.parent/'evidence'/('boltzmann-model-switch-smoke.json' if args.switch_only else 'boltzmann-chat-smoke.json')).write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
raise SystemExit(0 if result['passed'] else 1)
