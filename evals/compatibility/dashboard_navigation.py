"""Read-only navigation of every registered SCI browser page in a fresh home."""
from pathlib import Path
import argparse,hashlib,json,os,signal,socket,subprocess,sys,time,urllib.request,uuid

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'distribution/scripts'))
import launch


def main(pin):
    state='dashboard-navigation-'+uuid.uuid4().hex[:8]
    home,env=launch.environment(pin,state_set=state);launch.initialize(home)
    evidence=ROOT.parent/'evidence'/(pin+'-dashboard-navigation')
    with socket.socket() as reservation:
        reservation.bind(('127.0.0.1',0));port=reservation.getsockname()[1]
    origin=f'http://127.0.0.1:{port}'
    process=None
    with evidence.with_suffix('.backend.log').open('w') as log:
        try:
            process=subprocess.Popen([str(ROOT/'bin/sci-prototype'),'--runtime',pin,'--state-set',state,
                'dashboard','--host','127.0.0.1','--port',str(port),'--no-open'],
                cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
            deadline=time.monotonic()+60
            while time.monotonic()<deadline:
                if process.poll() is not None:raise RuntimeError('Owned dashboard exited during startup')
                try:
                    with urllib.request.urlopen(origin,timeout=2) as response:
                        if response.status==200:break
                except OSError:time.sleep(.2)
            else:raise TimeoutError('Owned dashboard did not become ready')
            env.update(PLAYWRIGHT_BROWSERS_PATH=str(ROOT.parent/'cache/playwright'))
            # PM tooling is owned by candidate; each server still uses its selected pin.
            tool_env={**env,'PYTHONPATH':str(ROOT.parent/'builds/candidate')}
            script=Path(__file__).with_suffix('.mjs')
            code='import pm;r=pm.ensure("node",explicit=True);r.run('+repr(['node',str(script),origin,str(home/'workspace'),str(evidence)])+',cwd='+repr(str(ROOT/'ui/web'))+',check=True)'
            run=subprocess.run([str(launch.interpreter('candidate')),'-c',code],cwd=ROOT.parent/'builds/candidate',env=tool_env,timeout=180)
            result=json.loads(evidence.with_suffix('.json').read_text())
            result.update(runtime=pin,home=str(home),evaluation_sha256=hashlib.sha256(script.read_bytes()).hexdigest())
            evidence.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
            return 0 if run.returncode==0 and result['passed'] else 1
        finally:
            if process is not None and process.poll() is None:
                os.killpg(process.pid,signal.SIGTERM)
                try:process.wait(timeout=10)
                except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL);process.wait(timeout=5)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime',choices=['baseline','candidate'],default='candidate')
    raise SystemExit(main(parser.parse_args().runtime))
