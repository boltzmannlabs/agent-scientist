"""Drive the real SCI foreground dock against loopback-only model/job fixtures.

No production credential, upload, submission, inference or scientific result is used.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse
import json
import subprocess
import sys
import threading
import time
import uuid

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'distribution/scripts'))
from assemble import assemble
from qualification_transport import write
import launch
from conversation_endurance import Terminal,terminal_python


def run(pin,pyte):
    state='poll-ui-'+uuid.uuid4().hex[:8]
    report=ROOT.parent/'evidence'/(pin+'-scientific-poll-ui')
    calls=[];requests=[];captures=[];terminal=None
    class Fixture(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def body(self):return json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))) or b'{}')
        def respond(self,value,stream=False):
            if stream:
                choice=value['choices'][0]
                parts=[{'index':0,'delta':choice['message'],'finish_reason':None},
                       {'index':0,'delta':{},'finish_reason':choice['finish_reason']}]
                raw=(''.join('data: '+json.dumps({**value,'object':'chat.completion.chunk','choices':[part]})+'\n\n' for part in parts)+'data: [DONE]\n\n').encode()
            else:raw=json.dumps(value).encode()
            self.send_response(200);self.send_header('Content-Type','text/event-stream' if stream else 'application/json')
            self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        def do_GET(self):
            calls.append(('GET',self.path))
            if self.path=='/api/agent-authenticate':self.respond({'success':True,'email':'fixture@example.test','credits':100,'freezedCredits':0})
            elif self.path=='/v1/models':self.respond({'data':[{'id':'poll-fixture','context_length':131072}]})
            elif self.path=='/api/result':
                body=self.body();assert body=={'job_name':'Single_Point_Energy','docId':'fixture-only-existing-job'}
                count=sum(path=='/api/result' for method,path in calls)
                self.respond({'status':'running' if count<8 else 'completed','message':'fixture check '+str(count),
                              'job_name':'Single_Point_Energy','docId':'fixture-only-existing-job'})
            else:self.send_error(404)
        def do_POST(self):
            calls.append(('POST',self.path));body=self.body()
            if self.path!='/v1/chat/completions':self.send_error(400);return
            requests.append(body)
            messages=body['messages'];tools=[m for m in messages if m.get('role')=='tool']
            if tools:message={'role':'assistant','content':'SCI_POLL_UI_COMPLETE'};finish='stop'
            else:
                names={row.get('function',{}).get('name') for row in body.get('tools',[])}
                args={'job_name':'Single_Point_Energy','doc_id':'fixture-only-existing-job'}
                direct='boltzmann_status' in names
                message={'role':'assistant','tool_calls':[{'index':0,'id':'fixture-poll-call','type':'function',
                         'function':{'name':'boltzmann_status' if direct else 'tool_call',
                                     'arguments':json.dumps(args if direct else {'name':'boltzmann_status','arguments':args})}}]}
                finish='tool_calls'
            self.respond({'id':'poll-fixture-response','object':'chat.completion','created':1,'model':'poll-fixture',
                          'choices':[{'index':0,'message':message,'finish_reason':finish}],
                          'usage':{'prompt_tokens':100,'completion_tokens':20,'total_tokens':120}},body.get('stream',False))
    server=ThreadingHTTPServer(('127.0.0.1',0),Fixture)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    home,env=launch.environment(pin,state_set=state);launch.initialize(home)
    config=json.loads((home/'config.yaml').read_text())
    origin='http://127.0.0.1:'+str(server.server_port)
    config.update(model={'provider':'custom:poll-fixture','default':'poll-fixture','api_mode':'chat_completions'},
                  providers={'poll-fixture':{'base_url':origin+'/v1','key_env':'SCI_POLL_FIXTURE_KEY'}},
                  platform_toolsets={'cli':['boltzmann']},auxiliary={'title_generation':{'model_upgrade_enabled':False}},
                  compression={'enabled':False})
    (home/'config.yaml').write_text(json.dumps(config))
    (home/'.env').write_text('SCI_POLL_FIXTURE_KEY=fixture-only\n');(home/'.env').chmod(0o600)
    build=assemble(pin,target=ROOT.parent/'builds'/('poll-ui-fixture-'+uuid.uuid4().hex[:8]))
    write(build,{'nodeapis.boltzmann.co':origin,'nodejsdev.grsmano.shop':origin})
    env.update(PYTHONPATH=str(build),HERMES_INSTALL_ROOT=str(build))
    code="from plugins.boltzmann.onboarding import verify_and_save;assert verify_and_save(token='fixture-only').authenticated"
    subprocess.run([str(launch.interpreter(pin)),'-c',code],cwd=build,env=env,capture_output=True,text=True,check=True)
    result={'passed':False,'runtime':pin,'state_set':state,'production_jobs':0,'production_inference':0}
    try:
        terminal=Terminal([str(launch.interpreter(pin)),'-m','science_layer.entry','--cli'],env,home,report,pyte)
        terminal.wait('Welcome to Agent Scientist',timeout=90)
        terminal.until(lambda:'[main]' in '\n'.join(terminal.screen.display) and any('❯ ' in row for row in terminal.screen.display),'main composer')
        terminal.send('Observe the existing fixture job, then report completion.');terminal.settle();terminal.send('\r')
        deadline=time.monotonic()+240
        while time.monotonic()<deadline:
            terminal.pump(.2);screen='\n'.join(terminal.screen.display)
            if '◴ Single_Point_Energy — Waiting for result' in screen:
                frame=[line.rstrip() for line in terminal.screen.display if line.lstrip().startswith(('◴ ','[Boltzmann]'))]
                if not captures or frame!=captures[-1]:captures.append(frame)
            if ('SCI_POLL_UI_COMPLETE' in screen and '◴ Single_Point_Energy' not in screen
                    and any(row.lstrip().startswith('❯ ') for row in terminal.screen.display)):break
            if terminal.child.poll() is not None:raise AssertionError('CLI exited while waiting')
        else:raise AssertionError('Controlled poll did not return to composer')
        assert captures,'Native RPC did not paint foreground progress'
        updates=[[row for row in frame if row.lstrip().startswith('[Boltzmann]')] for frame in captures]
        assert max(map(len,updates))==5,'Expected the rolling five-update SCI window'
        assert all(len(rows)<=5 for rows in updates)
        assert '◴ Single_Point_Energy' not in '\n'.join(terminal.screen.display),'Completed dock did not clear'
        assert len(requests)==2,'Unexpected model request or tool replay'
        assert sum(path=='/api/result' for method,path in calls)==8
        assert all(path!='/api/submit-job' for method,path in calls)
        result.update(passed=True,frames=captures,status_checks=8,model_fixture_requests=len(requests),
                      maximum_updates=max(map(len,updates)),cleared_after_completion=True)
    finally:
        if terminal:terminal.close()
        server.shutdown();report.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--runtime',choices=['baseline','candidate'],default='candidate')
    args=parser.parse_args();run(args.runtime,terminal_python(__file__))
