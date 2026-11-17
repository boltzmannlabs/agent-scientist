"""Actual Electron chat, reload/resume and scientific pane against a local model fixture."""
from pathlib import Path
from http.server import ThreadingHTTPServer
import argparse,importlib.util,json,os,signal,socket,subprocess,threading,uuid
from smoke_server import Stub,requests
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py')
launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
parser=argparse.ArgumentParser();parser.add_argument('--runtime',choices=['baseline','candidate'],default='candidate');args=parser.parse_args()
state='desktop-chat-'+uuid.uuid4().hex[:8]
home,env=launch.environment(args.runtime,state_set=state);launch.initialize(home)
server=ThreadingHTTPServer(('127.0.0.1',0),Stub)
threading.Thread(target=server.serve_forever,daemon=True).start()
config=json.loads((home/'config.yaml').read_text())
config.update(model={'provider':'custom','default':'sci-local-check','base_url':f'http://127.0.0.1:{server.server_port}/v1','api_mode':'chat_completions'},
    compression={'enabled':False},auxiliary={'title':{'enabled':False}},platform_toolsets={'cli':['file']})
(home/'config.yaml').write_text(json.dumps(config,indent=2)+'\n')
(home/'.env').write_text('OPENAI_API_KEY=desktop-fixture-only\n');(home/'.env').chmod(0o600)
report=ROOT.parent/f'evidence/{args.runtime}-desktop-chat-runtime.log'
process=None
with socket.socket() as reservation:
    reservation.bind(('127.0.0.1',0));debug_port=reservation.getsockname()[1]
try:
    with report.open('w') as log:
        process=subprocess.Popen(['python3',str(ROOT/'distribution/scripts/desktop.py'),'run','--runtime',args.runtime,'--state-set',state,
            '--test-display',':92','--debug-port',str(debug_port)],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        command=['pnpm','--filter','web','exec','node','desktop-chat-smoke.mjs',f'http://127.0.0.1:{debug_port}']
        code="import pm; r=pm.ensure('pnpm',explicit=True); r.run("+repr(command)+",cwd="+repr(str(ROOT/'ui'))+",check=True)"
        check=subprocess.run([str(launch.interpreter('candidate')),'-c',code],cwd=ROOT.parent/'builds/candidate',env=env,
            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=180)
        (ROOT.parent/f'evidence/{args.runtime}-desktop-chat-ui.log').write_text(check.stdout)
        if check.returncode:raise RuntimeError(check.stdout[-6000:])
        prompts=[request['messages'] for request in requests if 'desktop first question' in json.dumps(request)]
        assert len(prompts)>=2 and 'desktop second question' in json.dumps(prompts[-1])
        assert 'desktop first question' in json.dumps(prompts[-1]),'Reload lost the earlier model context.'
    result={'passed':True,'home':str(home),'model_requests':len(requests),'native_chat':True,'reload_retains_context':True}
except Exception as error:
    result={'passed':False,'home':str(home),'model_requests':len(requests),'error':repr(error)}
finally:
    if process is not None and process.poll() is None:
        os.killpg(process.pid,signal.SIGTERM)
        try:process.wait(timeout=10)
        except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
    server.shutdown();server.server_close()
    (ROOT.parent/f'evidence/{args.runtime}-desktop-chat-model-requests.json').write_text(json.dumps(requests,indent=2)+'\n')
    (ROOT.parent/f'evidence/{args.runtime}-desktop-chat-smoke.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
raise SystemExit(0 if result['passed'] else 1)
