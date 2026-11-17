"""Qualify actual dashboard pages and a model turn using isolated state and a local model."""
from http.server import ThreadingHTTPServer
from pathlib import Path
import argparse,importlib.util,json,os,signal,socket,subprocess,threading,time,urllib.request,uuid
from smoke_server import Stub,requests
ROOT=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--browser-cache',type=Path,help='Use an explicitly supplied Playwright test-browser cache.')
args=parser.parse_args()
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py');launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
state='browser-check-'+uuid.uuid4().hex[:8]
home,env=launch.environment('candidate',state_set=state);launch.initialize(home)
server=ThreadingHTTPServer(('127.0.0.1',0),Stub);threading.Thread(target=server.serve_forever,daemon=True).start()
config=json.loads((home/'config.yaml').read_text());config.update(model={'provider':'custom','default':'sci-local-check','base_url':f'http://127.0.0.1:{server.server_port}/v1','api_mode':'chat_completions'},compression={'enabled':False},auxiliary={'title':{'enabled':False}},platform_toolsets={'cli':['file']})
(home/'config.yaml').write_text(json.dumps(config));(home/'.env').write_text('OPENAI_API_KEY=fixture-browser-only\n');(home/'.env').chmod(0o600)
with socket.socket() as reservation:
 reservation.bind(('127.0.0.1',0));port=reservation.getsockname()[1]
origin=f'http://127.0.0.1:{port}';report=ROOT.parent/'evidence/browser-backend.log'
with report.open('w') as log:
 process=subprocess.Popen([str(ROOT/'bin/sci-prototype'),'--state-set',state,'dashboard','--host','127.0.0.1','--port',str(port),'--no-open'],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
 try:
  end=time.monotonic()+60
  while time.monotonic()<end:
   if process.poll() is not None:raise RuntimeError(report.read_text()[-3000:])
   try:
    with urllib.request.urlopen(origin,timeout=2) as response:
     if response.status==200:break
   except (OSError,TimeoutError):time.sleep(.2)
  else:raise RuntimeError('Dashboard did not become available.')
  env.update(HERMES_RUNTIME_DIR=str(launch.manager_runtime('candidate')),PLAYWRIGHT_BROWSERS_PATH=str(args.browser_cache.resolve() if args.browser_cache else ROOT.parent/'cache/playwright'))
  code='import pm; r=pm.ensure("node",explicit=True); r.run(["node","browser-smoke.mjs",'+repr(origin)+'],cwd='+repr(str(ROOT/'ui/web'))+',check=True)'
  subprocess.run([str(launch.interpreter('candidate')),'-c',code],cwd=ROOT.parent/'builds/candidate',env=env,check=True,timeout=180)
  if not requests:raise RuntimeError('No actual browser model request reached the local stub.')
  print('Browser model requests:',len(requests),'Profile:',home)
 finally:
  if process.poll() is None:os.killpg(process.pid,signal.SIGTERM)
  try:process.wait(timeout=10)
  except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait()
  server.shutdown();server.server_close()
