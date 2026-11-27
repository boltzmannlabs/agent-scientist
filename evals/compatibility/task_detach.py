"""Actual POSIX CLI running-task menu, native detach and retained-result resume."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse
import hashlib
import json
import os
import sqlite3
import sys
import threading
import time
import uuid

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'distribution/scripts'))
import launch
from qualification_transport import write
from conversation_endurance import Terminal, terminal_python


def run(pin,pyte):
    state='task-detach-'+uuid.uuid4().hex[:8];home,env=launch.environment(pin,state_set=state);launch.initialize(home)
    started=threading.Event();release=threading.Event();requests=[];viewer=None
    report=ROOT.parent/'evidence'/(pin+'-task-detach');result={'passed':False,'runtime':pin,'scientific_jobs':0,'production_model_requests':0}
    class Stub(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            raw=json.dumps({'data':[{'id':'detach-fixture','context_length':131072,'max_completion_tokens':4096}]}).encode()
            self.send_response(200);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        def do_POST(self):
            body=json.loads(self.rfile.read(int(self.headers['Content-Length'])));requests.append(body)
            text=str(next(m['content'] for m in reversed(body['messages']) if m['role']=='user'))
            if 'BACKGROUND_START' in text:started.set();release.wait(120);answer='ORIGINAL_BACKGROUND_RESULT'
            else:answer='RESUMED_CHAT_RESULT'
            value={'id':'detach-'+str(len(requests)),'object':'chat.completion','created':1,'model':'detach-fixture',
                   'choices':[{'index':0,'message':{'role':'assistant','content':answer},'finish_reason':'stop'}],
                   'usage':{'prompt_tokens':100,'completion_tokens':5,'total_tokens':105}}
            raw=json.dumps(value).encode();kind='application/json'
            if body.get('stream'):
                raw=('data: '+json.dumps({**value,'object':'chat.completion.chunk','choices':[{'index':0,'delta':{'content':answer},'finish_reason':None}]})+'\n\ndata: '+json.dumps({**value,'object':'chat.completion.chunk','choices':[{'index':0,'delta':{},'finish_reason':'stop'}]})+'\n\ndata: [DONE]\n\n').encode();kind='text/event-stream'
            self.send_response(200);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    server=ThreadingHTTPServer(('127.0.0.1',0),Stub);threading.Thread(target=server.serve_forever,daemon=True).start()
    config=json.loads((home/'config.yaml').read_text());config.update(model={'provider':'custom','default':'detach-fixture','base_url':f'http://127.0.0.1:{server.server_port}/v1','api_mode':'chat_completions'},compression={'enabled':False},auxiliary={'title_generation':{'model_upgrade_enabled':False}},platform_toolsets={'cli':['file']})
    (home/'config.yaml').write_text(json.dumps(config));(home/'.env').write_text('OPENAI_API_KEY=fake-detach-only\n')
    fixture=home/'qualification-transports';fixture.mkdir();write(fixture,{})
    code=("import sys,os;sys.path.insert(0,"+repr(str(ROOT/'distribution/scripts'))+");import launch;original=launch.environment\n"
          "def own(*a,**kw):\n h,e=original(*a,**kw);e['PYTHONPATH']="+repr(str(fixture))+"+os.pathsep+e['PYTHONPATH'];return h,e\nlaunch.environment=own\nraise SystemExit(launch.main())")
    env['PYTHONPATH']=str(fixture)+os.pathsep+env['PYTHONPATH'];command=[str(launch.interpreter(pin)),'-c',code,'--runtime',pin,'--state-set',state,'--cli']
    try:
        viewer=Terminal(command,env,home,report,pyte);viewer.wait('Welcome to Agent Scientist');viewer.ready('main')
        viewer.send('BACKGROUND_START\r');viewer.until(started.is_set,'held model request')
        viewer.send('\x03');viewer.wait('Task is still running');viewer.send('2')
        try:viewer.until(lambda:viewer.child.poll() is not None,'native background detach')
        except OSError as error:
            import errno
            if error.errno!=errno.EIO:raise
            viewer.child.wait(timeout=10)
        assert viewer.child.returncode==0, 'CLI detach did not exit cleanly'
        viewer.close();viewer=None
        saved=json.loads((home/'sci-views.json').read_text())['main_session'];release.set()
        deadline=time.monotonic()+60
        while time.monotonic()<deadline:
            with sqlite3.connect(home/'state.db') as db:
                completed=db.execute('SELECT COUNT(*) FROM messages WHERE session_id=? AND role=? AND content=?',(saved,'assistant','ORIGINAL_BACKGROUND_RESULT')).fetchone()[0]
            if completed:break
            time.sleep(.05)
        assert completed==1,'Detached request was cancelled, duplicated or not retained'
        viewer=Terminal([*command,'--resume',saved],env,home,report.with_name(report.name+'-resume'),pyte)
        viewer.wait('ORIGINAL_BACKGROUND_RESULT');viewer.ready('main')
        viewer.send('CONTINUE_AFTER_RESUME\r');viewer.wait('RESUMED_CHAT_RESULT');viewer.ready('main')
        assert len(requests)==2
        result.update(passed=True,model_requests=2,background_completions=completed,complete_resume=True,
                      evaluation_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    except Exception as error:result.update(error=repr(error),model_requests=len(requests))
    finally:
        release.set()
        if viewer:viewer.close()
        server.shutdown();server.server_close();report.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--runtime',choices=['baseline','candidate'],default='candidate');args=parser.parse_args()
    raise SystemExit(run(args.runtime,terminal_python(__file__)))
