"""Real native Codex request path with fake rotating credentials and a local Responses server."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import base64,importlib.util,json,subprocess,threading,time,uuid
from assemble import assemble
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py')
launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
state='codex-reference-'+uuid.uuid4().hex[:8]
home,env=launch.environment('candidate',state_set=state);launch.initialize(home)
external=home/'fixture-codex';external.mkdir(mode=0o700)
seen=[]
class Stub(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,data,kind='application/json'):
        raw=data.encode() if isinstance(data,str) else json.dumps(data).encode()
        self.send_response(200);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    def do_GET(self):self.send({'data':[]})
    def do_POST(self):
        raw=self.rfile.read(int(self.headers.get('Content-Length',0)))
        if self.headers.get('Content-Encoding')=='zstd':
            from compression import zstd
            raw=zstd.decompress(raw)
        body=json.loads(raw)
        seen.append({'path':self.path,'authorization':self.headers.get('Authorization'),'model':body.get('model')})
        response={'id':'fixture-response','object':'response','created_at':1,'status':'completed','model':body['model'],
            'output':[{'type':'message','id':'fixture-message','status':'completed','role':'assistant',
                'content':[{'type':'output_text','text':'SCI_CODEX_REFERENCE_OK','annotations':[]}]}],
            'usage':{'input_tokens':100,'output_tokens':5,'total_tokens':105,'input_tokens_details':{'cached_tokens':0}}}
        if body.get('stream'):
            events=[{'type':'response.created','response':{**response,'status':'in_progress','output':[]}},
                {'type':'response.output_text.delta','delta':'SCI_CODEX_REFERENCE_OK','item_id':'fixture-message','output_index':0,'content_index':0},
                {'type':'response.completed','response':response}]
            self.send(''.join('data: '+json.dumps(event)+'\n\n' for event in events),'text/event-stream')
        else:self.send(response)
server=ThreadingHTTPServer(('127.0.0.1',0),Stub);threading.Thread(target=server.serve_forever,daemon=True).start()
endpoint=f'http://127.0.0.1:{server.server_port}/v1'
fixture_build=assemble('candidate',target=ROOT.parent/'builds'/('codex-fixture-'+uuid.uuid4().hex[:8]))
# Kept only in this disposable qualification build. The real Codex URL remains
# selected; its transport is redirected BEFORE any socket is opened. No installed
# interpreter or normal prototype build imports this controlled fixture.
transport='''import ipaddress,socket
import httpx
from urllib.parse import urlsplit
TARGET=TARGET_URL
original=httpx.HTTPTransport.handle_request
async_original=httpx.AsyncHTTPTransport.handle_async_request
def redirect(request):
    if request.url.host in {'chatgpt.com','api.openai.com'}:
        request.url=httpx.URL(TARGET+request.url.path.removeprefix('/backend-api/codex'))
    elif request.url.host not in {'127.0.0.1','localhost','::1'}:
        raise RuntimeError('Qualification blocked external HTTP traffic: '+request.url.host)
    return request
def send(self,request):return original(self,redirect(request))
async def send_async(self,request):return await async_original(self,redirect(request))
httpx.HTTPTransport.handle_request=send
httpx.AsyncHTTPTransport.handle_async_request=send_async
connect=socket.create_connection
def local_only(address,*args,**kwargs):
    host=str(address[0])
    if host!='localhost' and not ipaddress.ip_address(host).is_loopback:
        raise RuntimeError('Qualification blocked external socket')
    return connect(address,*args,**kwargs)
socket.create_connection=local_only
'''.replace('TARGET_URL',repr(endpoint))
(fixture_build/'sitecustomize.py').write_text(transport)
env.update(PYTHONPATH=str(fixture_build),HERMES_INSTALL_ROOT=str(fixture_build))
def write(generation):
    claims={'exp':int(time.time())+3600,'sub':'fixture-user','generation':generation,
        'https://api.openai.com/auth':{'chatgpt_account_id':'fixture-account'}}
    token='e30.'+base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip('=')+'.fixture'
    (external/'auth.json').write_text(json.dumps({'tokens':{'access_token':token,'refresh_token':'fixture-never-used-refresh'}}))
    (external/'auth.json').chmod(0o600)
    return token
current=write(1);env['CODEX_HOME']=str(external)
setup='''from pathlib import Path
from plugins.boltzmann import profiles
from plugins.boltzmann.host import profile_scope,update_config
from science_layer.auth_codex_shared import link_external
from science_layer.shared_provider_lifecycle import publish
link_external(Path(EXTERNAL));publish('openai-codex')
for name in ('reference-a','reference-b'):
    owner=profiles.create(name)
    with profile_scope(owner):
        update_config(lambda c:c.update(model={'provider':'openai-codex','default':'gpt-6.1-sol','api_mode':'codex_responses'},
            compression={'enabled':False},auxiliary={'title':{'enabled':False}},platform_toolsets={'cli':['file']}))
'''
checks=[]
try:
    with (ROOT.parent/'evidence/codex-reference-smoke.log').open('w') as log:
        subprocess.run([str(launch.interpreter('candidate')),'-c','EXTERNAL='+repr(str(external))+'\nENDPOINT='+repr(endpoint)+'\n'+setup],cwd=fixture_build,env=env,check=True,stdout=log,stderr=subprocess.STDOUT)
        for index,name in enumerate(('reference-a','reference-b','reference-a')):
            if index==2:current=write(2)
            before=len(seen)
            owner,profile_env=launch.environment('candidate',name,state)
            profile_env.update(PYTHONPATH=str(fixture_build),HERMES_INSTALL_ROOT=str(fixture_build),CODEX_HOME=str(external))
            result=subprocess.run([str(launch.interpreter('candidate')),'-m','science_layer.entry','--cli','-q','Reply with the controlled Codex marker.'],cwd=owner/'workspace',env=profile_env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90,text=True)
            log.write(result.stdout);log.flush()
            assert result.returncode==0 and 'SCI_CODEX_REFERENCE_OK' in result.stdout,'Linked Codex chat did not complete in '+name
            assert len(seen)>before and all(row['authorization']=='Bearer '+current for row in seen[before:]),'A stale credential was sent.'
            checks.append({'profile':name,'credential_generation':2 if index==2 else 1,'completed':True})
    for path in [home/'auth.json',*(home/'profiles').glob('*/auth.json')]:
        if path.exists():assert 'fixture-never-used-refresh' not in path.read_text() and 'access_token' not in path.read_text()
    result={'passed':True,'checks':checks,'requests':len(seen),'home':str(home),'rotating_tokens_copied':False}
except Exception as error:result={'passed':False,'checks':checks,'requests':len(seen),'home':str(home),'error':repr(error)}
finally:
    server.shutdown();server.server_close()
    (ROOT.parent/'evidence/codex-reference-smoke.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
raise SystemExit(0 if result['passed'] else 1)
