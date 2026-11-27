"""Real CLI fresh-main navigation, named-profile resume and retained transcript.

Fresh generated homes and loopback inference only; existing user data is not an input.
"""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import argparse,json,sqlite3,subprocess,threading,uuid
from conversation_endurance import Terminal,terminal_python,launch,assemble,write,ROOT,SCRIPTS


def run(pin,pyte):
    state='profile-activation-'+uuid.uuid4().hex[:8]
    report=ROOT.parent/'evidence'/(pin+'-profile-activation')
    homes={};requests=[];faults=[];expect={};checks=[]
    class Stub(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def send_json(self,status,value):
            body=json.dumps(value).encode();self.send_response(status)
            self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)))
            self.end_headers();self.wfile.write(body)
        def do_GET(self):
            self.send_json(200,{'data':[{'id':'activation-fixture','context_length':131072,'max_completion_tokens':1024}]}) if self.path=='/v1/models' else self.send_json(404,{})
        def do_POST(self):
            if self.path!='/v1/chat/completions':self.send_json(404,{});return
            body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            requests.append(body)
            messages=body['messages'];text=json.dumps(messages)
            if self.headers.get('Authorization')!='Bearer fixture-activation-'+expect['profile']:
                faults.append('Credential crossed profile scope')
            for token in expect.get('present',[]):
                if token not in text:faults.append('Missing retained context: '+token)
            for token in expect.get('absent',[]):
                if token in text:faults.append('Unexpected context: '+token)
            answer='ANSWER_'+expect['marker']
            value={'id':'activation-'+str(len(requests)),'object':'chat.completion','created':1,'model':'activation-fixture',
                'choices':[{'index':0,'message':{'role':'assistant','content':answer},'finish_reason':'stop'}],
                'usage':{'prompt_tokens':200,'completion_tokens':10,'total_tokens':210}}
            if body.get('stream'):
                chunks=[{'index':0,'delta':{'role':'assistant','content':answer},'finish_reason':None},
                        {'index':0,'delta':{},'finish_reason':'stop'}]
                raw=(''.join('data: '+json.dumps({**value,'object':'chat.completion.chunk','choices':[chunk]})+'\n\n' for chunk in chunks)+'data: [DONE]\n\n').encode()
                self.send_response(200);self.send_header('Content-Type','text/event-stream')
                self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
            else:self.send_json(200,value)
    server=ThreadingHTTPServer(('127.0.0.1',0),Stub)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    for profile in ('main','lab-a','lab-b'):
        home,env=launch.environment(pin,profile,state);launch.initialize(home);homes[profile]=home
        config=json.loads((home/'config.yaml').read_text())
        config.update(model={'provider':'custom:activation-fixture','default':'activation-fixture','api_mode':'chat_completions'},
            providers={'activation-fixture':{'base_url':f'http://127.0.0.1:{server.server_port}/v1','api_mode':'chat_completions',
                'key_env':'SCI_ACTIVATION_FIXTURE_KEY'}},auxiliary={'title_generation':{'model_upgrade_enabled':False}},
            compression={'enabled':False},platform_toolsets={'cli':['file']})
        (home/'config.yaml').write_text(json.dumps(config))
        (home/'.env').write_text('SCI_ACTIVATION_FIXTURE_KEY=fixture-activation-'+profile+'\n');(home/'.env').chmod(0o600)
    before={profile:(home/'.env').read_bytes() for profile,home in homes.items()}
    build=assemble(pin,target=ROOT.parent/'builds'/('activation-fixture-'+uuid.uuid4().hex[:8]));write(build,{})
    code=("import sys;sys.path.insert(0,"+repr(str(SCRIPTS))+");import launch;native=launch.environment\n"
        "def fixture(*a,**kw):\n home,env=native(*a,**kw);env.update(PYTHONPATH="+repr(str(build))+
        ",HERMES_INSTALL_ROOT="+repr(str(build))+");return home,env\nlaunch.environment=fixture\nraise SystemExit(launch.main())")
    _,env=launch.environment(pin,'main',state)
    terminal=None;result={'passed':False,'runtime':pin,'state_set':state,'scientific_jobs':0,'production_model_requests':0}
    def turn(profile,marker,*,present=(),absent=()):
        expect.update(profile=profile,marker=marker,present=present,absent=absent)
        start=len(terminal.output);terminal.send(marker+'\r')
        terminal.until(lambda:'ANSWER_'+marker in terminal.output[start:] or 'ANSWER_'+marker in '\n'.join(terminal.screen.display),'reply '+marker)
        terminal.ready(profile)
        assert not faults,faults
        checks.append(marker)
    def activate(command,profile):
        start=len(terminal.output);terminal.send(command+'\r')
        terminal.until(lambda:'Welcome to Agent Scientist' in terminal.output[start:],'new native CLI after '+command)
        terminal.ready(profile)
    try:
        terminal=Terminal([str(launch.interpreter(pin)),'-c',code,'--runtime',pin,'--state-set',state,'--cli'],env,homes['main'],report,pyte)
        terminal.wait('Welcome to Agent Scientist');terminal.ready('main')
        turn('main','MAIN_ORIGINAL')
        with sqlite3.connect('file:'+str(homes['main']/'state.db')+'?mode=ro',uri=True) as db:
            original=db.execute("SELECT session_id FROM messages WHERE role='user' AND content LIKE '%MAIN_ORIGINAL%' ORDER BY id DESC LIMIT 1").fetchone()[0]
        activate('/activate lab-a','lab-a');turn('lab-a','A_FIRST',absent=['MAIN_ORIGINAL'])
        activate('/activate lab-b','lab-b');turn('lab-b','B_FIRST',absent=['MAIN_ORIGINAL','A_FIRST'])
        activate('/activate lab-a','lab-a');turn('lab-a','A_SECOND',present=['A_FIRST'],absent=['B_FIRST','MAIN_ORIGINAL'])
        activate('/deactivate','main');turn('main','MAIN_FRESH_ONE',absent=['MAIN_ORIGINAL','A_FIRST','B_FIRST'])
        activate('/activate main','main');turn('main','MAIN_FRESH_TWO',absent=['MAIN_FRESH_ONE','MAIN_ORIGINAL'])
        start=len(terminal.output);terminal.send('/resume '+original+'\r')
        terminal.until(lambda:'Resumed session' in terminal.output[start:],'retained main session acknowledgement')
        terminal.until(lambda:'MAIN_ORIGINAL' in terminal.output[start:] and 'ANSWER_MAIN_ORIGINAL' in terminal.output[start:],'retained original human pair')
        terminal.ready('main')
        turn('main','MAIN_CONTINUED',present=['MAIN_ORIGINAL','ANSWER_MAIN_ORIGINAL'],absent=['MAIN_FRESH_ONE','MAIN_FRESH_TWO','A_FIRST','B_FIRST'])
        assert all((home/'.env').read_bytes()==before[profile] for profile,home in homes.items())
        result.update(passed=True,checks=checks,model_requests=len(requests),credentials_unchanged=True,
            named_profiles_resume=True,main_is_fresh=True,original_history_retained=True,faults=faults)
    except Exception as exc:result.update(error=repr(exc),checks=checks,model_requests=len(requests),faults=faults)
    finally:
        if terminal:terminal.close()
        server.shutdown();server.server_close()
        report.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
        report.with_suffix('.requests.json').write_text(json.dumps(requests,indent=2)+'\n')
        print(json.dumps(result,indent=2))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--runtime',choices=['baseline','candidate'],default='candidate')
    args=parser.parse_args();raise SystemExit(run(args.runtime,terminal_python(__file__)))
