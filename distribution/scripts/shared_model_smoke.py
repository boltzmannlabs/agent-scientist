"""Exercise inherited named-model credentials through the real CLI and gateway, never a paid model."""
from pathlib import Path
from http.server import ThreadingHTTPServer
import importlib.util,json,subprocess,threading,uuid
from smoke_server import Stub,requests
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py');launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
state='shared-model-check-'+uuid.uuid4().hex[:8]
home,env=launch.environment('candidate',state_set=state);launch.initialize(home)
server=ThreadingHTTPServer(('127.0.0.1',0),Stub);threading.Thread(target=server.serve_forever,daemon=True).start()
endpoint=f'http://127.0.0.1:{server.server_port}/v1'
code='''from plugins.boltzmann import profiles
from plugins.boltzmann.host import profile_scope,update_config
from hermes_cli.main_provider_setup import _save_custom_provider
from hermes_cli.providers import custom_provider_slug
from pathlib import Path
homes=[profiles.create(name) for name in ('model-a','model-b')]
with profile_scope(homes[0]):
    _save_custom_provider(ENDPOINT,api_key='fixture-shared-key',model='sci-local-check',name='Shared fixture')
for owner in homes:
    with profile_scope(owner):
        update_config(lambda c:c.update(model={'provider':custom_provider_slug('Shared fixture'),'default':'sci-local-check','api_mode':'chat_completions'},compression={'enabled':False},auxiliary={'title':{'enabled':False}},platform_toolsets={'cli':['file']}))
    assert not (owner/'.env').exists() or 'fixture-shared-key' not in (owner/'.env').read_text()
'''
results=[]
report=ROOT.parent/'evidence/shared-model-smoke.log'
try:
 with report.open('w') as log:
  subprocess.run([str(launch.interpreter('candidate')),'-c','ENDPOINT='+repr(endpoint)+'\n'+code],cwd=ROOT.parent/'builds/candidate',env=env,check=True,stdout=log,stderr=subprocess.STDOUT)
  for name in ('model-a','model-b','model-a'):
   result=subprocess.run([str(ROOT/'bin/sci-prototype'),'--state-set',state,'-p',name,'--cli','-q','Reply with the controlled shared-model marker.'],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90,text=True)
   log.write(result.stdout);log.flush()
   results.append({'profile':name,'exit_code':result.returncode,'answer_visible':'SCI_LOCAL_CHAT_OK' in result.stdout})
   if result.returncode or not results[-1]['answer_visible']:raise RuntimeError('Inherited model did not complete in '+name)
 evidence={'passed':True,'checks':results,'model_requests':len(requests),'home':str(home)}
except Exception as error:
 evidence={'passed':False,'checks':results,'model_requests':len(requests),'home':str(home),'error':str(error)}
finally:
 server.shutdown();server.server_close()
 (ROOT.parent/'evidence/shared-model-smoke.json').write_text(json.dumps(evidence,indent=2)+'\n')
 print(json.dumps(evidence,indent=2))
raise SystemExit(0 if evidence['passed'] else 1)
