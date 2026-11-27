"""Drive the public CLI launcher, including delayed terminal replies, without inference."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import argparse
import json
import os
import sys
import threading
import time
import uuid

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'distribution/scripts'))
import launch
from conversation_endurance import Terminal, terminal_python


def run(pin,pyte):
    posts=[]
    class Stub(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            raw=json.dumps({'data':[{'id':'startup-fixture','context_length':131072}]}).encode()
            self.send_response(200);self.send_header('Content-Type','application/json')
            self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        def do_POST(self):
            posts.append(self.path);self.send_response(503);self.end_headers()
    server=ThreadingHTTPServer(('127.0.0.1',0),Stub)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    result={'passed':False,'runtime':pin,'checks':[],'scientific_jobs':0,'model_requests':0}
    try:
        for remote in (True,False):
            state='startup-ui-'+uuid.uuid4().hex[:8]
            home,env=launch.environment(pin,state_set=state);launch.initialize(home)
            config=json.loads((home/'config.yaml').read_text())
            config.update(model={'provider':'custom:startup-fixture','default':'startup-fixture','api_mode':'chat_completions'},
                providers={'startup-fixture':{'base_url':f'http://127.0.0.1:{server.server_port}/v1','api_mode':'chat_completions','key_env':'SCI_STARTUP_FIXTURE_KEY'}},
                platform_toolsets={'cli':['file']},auxiliary={'title_generation':{'model_upgrade_enabled':False}})
            (home/'config.yaml').write_text(json.dumps(config))
            (home/'.env').write_text('SCI_STARTUP_FIXTURE_KEY=controlled-fixture-only\n');(home/'.env').chmod(0o600)
            secret_before=(home/'.env').read_bytes()
            env.update(TERM='xterm-256color',TERM_PROGRAM='vscode',COLORTERM='truecolor')
            for name in ('SSH_CONNECTION','SSH_CLIENT','SSH_TTY'):env.pop(name,None)
            if remote:env['SSH_CONNECTION']='192.0.2.1 12345 192.0.2.2 22'
            report=ROOT.parent/'evidence'/f'{pin}-startup-ui-{"remote" if remote else "local"}'
            viewer=Terminal([str(ROOT/'bin/sci-prototype'),'--runtime',pin,'--state-set',state,'--cli'],env,home,report,pyte)
            viewer.stream.feed('OLD SHELL OUTPUT\r\n')
            original_pump=viewer.pump;query_at=None;replied=False
            def pump(timeout=.1):
                nonlocal query_at,replied
                original_pump(timeout)
                if query_at is None and '\x1b[c' in viewer.output:query_at=time.monotonic()
                if query_at is not None and not replied and time.monotonic()-query_at>=.3:
                    os.write(viewer.master,b'\x1b[?1;2c');replied=True
            viewer.pump=pump
            try:
                viewer.wait('Welcome to Agent Scientist',timeout=90)
                viewer.until(lambda:any('❯ ' in row for row in viewer.screen.display),'interactive composer')
                viewer.settle()
                assert '\x1b[2J\x1b[3J\x1b[H' in viewer.output
                assert all('OLD SHELL OUTPUT' not in row for row in viewer.screen.display)
                assert '\n'*20 not in viewer.output
                assert '^[[?1;2c' not in viewer.output
                assert '\x1b]11;?' not in viewer.output
                if remote:assert query_at is None,'Remote terminal must not receive a capability probe'
                else:
                    viewer.until(lambda:replied,'delayed terminal reply')
                    viewer.settle()
                viewer.send('/usage\r');viewer.wait('No active agent')
                assert all('[?1;2c' not in row for row in viewer.screen.display)
                assert not posts and (home/'.env').read_bytes()==secret_before
                result['checks'].append({'remote':remote,'capability_query_sent':query_at is not None,
                    'delayed_reply_injected':replied,'clean_screen':True,'no_reply_echo':True,
                    'usage_command_worked':True,'credentials_unchanged':True,'screen':viewer.screen.display})
            finally:viewer.close()
        result['passed']=True
    except Exception as error:result['error']=repr(error)
    finally:
        server.shutdown();server.server_close();result['model_requests']=len(posts)
        (ROOT.parent/'evidence'/f'{pin}-startup-ui.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({**result,'checks':[{k:v for k,v in row.items() if k!='screen'} for row in result['checks']]},indent=2))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--runtime',choices=['candidate','baseline'],default='candidate')
    args=parser.parse_args();raise SystemExit(run(args.runtime,terminal_python(__file__)))
