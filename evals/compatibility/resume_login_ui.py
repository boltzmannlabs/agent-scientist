"""Real bare-resume picker and single login panel, confined to fresh fixture state."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import argparse,json,os,sys,threading,uuid

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'distribution/scripts'))
import launch
from qualification_transport import write
from conversation_endurance import Terminal,terminal_python


def run(pin,pyte):
    state='resume-ui-'+uuid.uuid4().hex[:8];home,env=launch.environment(pin,state_set=state);launch.initialize(home)
    env['TERM']='xterm-256color';env['COLORTERM']='truecolor';env.pop('NO_COLOR',None)
    requests=[];viewer=None;report=ROOT.parent/'evidence'/(pin+'-resume-login-ui')
    class Stub(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def response(self,value,kind='application/json'):
            raw=value if isinstance(value,bytes) else json.dumps(value).encode()
            self.send_response(200);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        def do_GET(self):
            if self.path=='/api/agent-authenticate':
                return self.response({'success':True,'email':'fixture@example.test','credits':8741.000000000045,'freezedCredits':595})
            self.response({'data':[{'id':name,'context_length':131072,'max_completion_tokens':4096} for name in ('picker-fixture','qwen','glm','discoveryrsi','codex')]})
        def do_POST(self):
            body=json.loads(self.rfile.read(int(self.headers['Content-Length'])));requests.append(body)
            user=next(m['content'] for m in reversed(body['messages']) if m['role']=='user')
            answer='REPLY_'+str(user)
            value={'id':'picker-'+str(len(requests)),'object':'chat.completion','created':1,'model':'picker-fixture',
                'choices':[{'index':0,'message':{'role':'assistant','content':answer},'finish_reason':'stop'}],
                'usage':{'prompt_tokens':100,'completion_tokens':5,'total_tokens':105}}
            if not body.get('stream'):return self.response(value)
            wire=''
            for choice in ([{'index':0,'delta':{'role':'assistant','content':answer},'finish_reason':None}],[{'index':0,'delta':{},'finish_reason':'stop'}]):
                wire+='data: '+json.dumps({**value,'object':'chat.completion.chunk','choices':choice})+'\n\n'
            self.response((wire+'data: [DONE]\n\n').encode(),'text/event-stream')
    server=ThreadingHTTPServer(('127.0.0.1',0),Stub);threading.Thread(target=server.serve_forever,daemon=True).start()
    config=json.loads((home/'config.yaml').read_text());config.update(model={'provider':'custom','default':'picker-fixture','base_url':f'http://127.0.0.1:{server.server_port}/v1','api_mode':'chat_completions'},
        compression={'enabled':False},auxiliary={'title_generation':{'model_upgrade_enabled':False}},platform_toolsets={'cli':['file']})
    (home/'config.yaml').write_text(json.dumps(config));(home/'.env').write_text('OPENAI_API_KEY=fake-picker-only\n')
    fixture=home/'qualification-transports';fixture.mkdir();url=f'http://127.0.0.1:{server.server_port}'
    write(fixture,{host:url for host in ('nodejsdev.grsmano.shop','nodeapis.boltzmann.co','sciagent.boltzmann.co.in')})
    code=("import sys,os;sys.path.insert(0,"+repr(str(ROOT/'distribution/scripts'))+");import launch;native=launch.environment\n"
        "def own(*a,**kw):\n h,e=native(*a,**kw);e['PYTHONPATH']="+repr(str(fixture))+"+os.pathsep+e['PYTHONPATH'];return h,e\nlaunch.environment=own\nraise SystemExit(launch.main())")
    env['PYTHONPATH']=str(fixture)+os.pathsep+env['PYTHONPATH']
    command=[str(launch.interpreter(pin)),'-c',code,'--runtime',pin,'--state-set',state,'--cli']
    result={'passed':False,'runtime':pin,'scientific_jobs':0,'production_model_requests':0}
    try:
        viewer=Terminal(command,env,home,report,pyte);viewer.wait('Welcome to Agent Scientist');viewer.ready('main')
        assert '\x1b]11;#080408\x07' in viewer.output and 'Your scientific workspace' in viewer.output
        start=len(viewer.output);viewer.send('/resume\r');viewer.wait('Resume conversation',start);viewer.wait('Search:',start)
        viewer.settle();viewer.send('\x1b');viewer.wait('Conversation selection cancelled',start);viewer.ready('main')
        assert '/history' not in viewer.output[start:] and 'hermes sessions' not in viewer.output[start:]
        for marker in ('PICKER_FIRST','PICKER_SECOND'):
            viewer.send(marker+'\r');viewer.wait('REPLY_'+marker);viewer.ready('main')
            start=len(viewer.output);viewer.send('/new now\r');viewer.until(lambda:'Welcome to Agent Scientist' in viewer.output[start:],'fresh viewer welcome');viewer.ready('main')
        start=len(viewer.output);viewer.send('/resume\r');viewer.wait('Resume conversation',start)
        viewer.wait('Search:',start);viewer.settle();viewer.send('PICKER_')
        viewer.wait('PICKER_SECOND',start);viewer.wait('PICKER_FIRST',start)
        viewer.settle();viewer.send('\x1b[6~\x1b[5~\x1b[B\r')
        viewer.wait('Resumed session',start);viewer.wait('REPLY_PICKER_FIRST',start);viewer.ready('main')
        start=len(viewer.output);viewer.send('/sessions\r');viewer.wait('Resume conversation',start)
        viewer.wait('Search:',start);viewer.settle();viewer.send('PICKER_SECOND')
        viewer.until(lambda:'PICKER_SECOND' in '\n'.join(viewer.screen.display),'live title filtering')
        viewer.settle();viewer.send('\r')
        viewer.wait('Resumed session',start);viewer.wait('REPLY_PICKER_SECOND',start);viewer.ready('main')
        start=len(viewer.output);viewer.send('/boltzmann_login --replace\r');viewer.wait('Boltzmann API key',start)
        viewer.send('fake-boltzmann-only\r');viewer.wait('Available credits: 8,741.00',start);viewer.wait('Frozen credits: 595.00',start)
        viewer.wait('Boltzmann is saved',start)
        # Read both screen and transcript because prompt-toolkit emits partial repaints.
        assert viewer.output[start:].count('Boltzmann account')==1
        viewer.settle();viewer.send('2');viewer.ready('main')
        viewer.send('PICKER_CONTINUE\r');viewer.wait('REPLY_PICKER_CONTINUE');viewer.ready('main')
        assert len(requests)==3
        result.update(passed=True,empty_resume=True,bare_picker=True,sessions_picker=True,search=True,arrow_and_page_keys=True,
            selected_transcript_restored=True,single_account_panel=True,credit_two_decimals=True,science_welcome=True,terminal_background=True,fresh_runtime_new=True,model_requests=3)
    except Exception as error:
        result.update(error=repr(error),model_requests=len(requests))
        if viewer:result['last_screen']=viewer.screen.display
    finally:
        if viewer:viewer.close()
        server.shutdown();server.server_close();report.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--runtime',choices=['baseline','candidate'],default='candidate');a=p.parse_args()
    raise SystemExit(run(a.runtime,terminal_python(__file__)))
