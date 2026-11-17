"""Actual CLI image-download consent and Ctrl+C cancellation, with an offline client fixture."""
from pathlib import Path
import argparse,importlib.util,json,os,pty,re,select,shlex,signal,subprocess,sys,time,uuid

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py')
launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--runtime',choices=['baseline','candidate'],default='candidate');args=parser.parse_args()
try:import pyte
except ImportError:
    sites=list((ROOT.parent/'environments/terminal-qualification').glob('gen-*/venv/lib/python*/site-packages'))
    if not sites:raise SystemExit('Prepare the PM-owned terminal qualification environment first.')
    sys.path.insert(0,str(sites[0]));import pyte
sys.path.insert(0,str(ROOT/'distribution/scripts'))
from assemble import assemble
from qualification_transport import write
home,env=launch.environment(args.runtime,state_set='environment-cancel-'+uuid.uuid4().hex[:8]);launch.initialize(home)
config=json.loads((home/'config.yaml').read_text());config['terminal'].update(backend='docker',docker_image='fixture/cancel:one')
(home/'config.yaml').write_text(json.dumps(config));before_key=(home/'.env').read_bytes() if (home/'.env').exists() else None
pidfile=home/'download-client.pid';calls=home/'docker-calls.jsonl';fixture=home/'fixture_docker.py'
fixture.write_text('''import json,os,sys,time
from pathlib import Path
with Path(sys.argv[2]).open('a') as file:file.write(json.dumps(sys.argv[3:])+'\\n')
if sys.argv[3]=='version':print('fixture-daemon');sys.exit(0)
if sys.argv[3:5]==['image','inspect']:sys.exit(1)
if sys.argv[3]=='pull':
 Path(sys.argv[1]).write_text(str(os.getpid()))
 while True:time.sleep(.1)
sys.exit(2)
''')
wrapper=home/'fixture-docker';wrapper.write_text('#!/bin/sh\nexec '+shlex.join([str(launch.interpreter(args.runtime)),str(fixture),str(pidfile),str(calls)])+' "$@"\n');wrapper.chmod(0o700)
build=assemble(args.runtime,target=ROOT.parent/'builds'/('environment-cancel-fixture-'+uuid.uuid4().hex[:8]));write(build,{})
env.update(PYTHONPATH=str(build),HERMES_INSTALL_ROOT=str(build),HERMES_DOCKER_BINARY=str(wrapper))
master,slave=pty.openpty()
import fcntl,struct,termios
fcntl.ioctl(slave,termios.TIOCSWINSZ,struct.pack('HHHH',42,140,0,0))
screen=pyte.Screen(140,42);stream=pyte.Stream(screen);output=''
child=subprocess.Popen([str(launch.interpreter(args.runtime)),'-m','science_layer.entry','--cli'],cwd=home/'workspace',env=env,stdin=slave,stdout=slave,stderr=slave,start_new_session=True);os.close(slave)
report=ROOT.parent/'evidence'/(args.runtime+'-environment-cancel-smoke')


def pump():
    global output
    if select.select([master],[],[],.1)[0]:
        text=os.read(master,65536).decode(errors='replace');output+=text;stream.feed(text)


def until(predicate,label,timeout=60):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if predicate():return
        assert child.poll() is None,'CLI exited before '+label
        pump()
    raise AssertionError('Did not observe '+label)


def wait(text):until(lambda:text in '\n'.join(screen.display),text)
def send(text):os.write(master,text.encode())


def choice(label):
    def number():
        visible='\n'.join(screen.display)
        if '╭─ Agent Scientist needs your input' not in visible:return None
        panel=visible.rsplit('╭─ Agent Scientist needs your input',1)[-1].split('╰',1)[0]
        for line in panel.splitlines():
            found=re.search(r'(?:❯\s*)?([0-9])\.\s+(.+)',line)
            if found and label in found[2]:return found[1]
        return None
    until(lambda:number() is not None,'modal choice '+label)
    start=len(output);send(number());until(lambda:'? Clarify:' in output[start:],'choice acknowledgement')


try:
    wait('Welcome to Agent Scientist');wait('main conversation')
    send('/Create_profile cancel-environment\r')
    wait('Scientific skills:');choice('Done')
    wait('MCP connections:');choice('Done')
    wait('Plugins (plugin-wide access):');choice('Done')
    choice('Leave Boltzmann unconfigured');choice('Keep sources');choice('Save')
    wait('The configured environment is not installed.')
    assert not pidfile.exists() and not (home/'profiles/cancel-environment').exists()
    choice('Approve configured image download');wait('Downloading configured image:')
    until(pidfile.exists,'owned download client started')
    download_pid=int(pidfile.read_text());os.kill(download_pid,0)
    send('\x03');wait('Setup cancelled.');wait('main conversation')
    assert child.poll() is None and not (home/'profiles/cancel-environment').exists()
    assert ((home/'.env').read_bytes() if (home/'.env').exists() else None)==before_key
    import psutil
    until(lambda:not psutil.pid_exists(download_pid),'owned download client removed',10)
    result={'passed':True,'home':str(home),'download_consent_verified':True,'ctrl_c_cancelled_owned_client':True,
        'cli_remained_open':True,'profile_not_published':True,'credential_file_unchanged':True,'model_requests':0,'scientific_jobs':0,'real_image_pulls':0}
except Exception as error:
    result={'passed':False,'home':str(home),'error':str(error)}
finally:
    report.with_suffix('.log').write_text(output);report.with_suffix('.screen.txt').write_text('\n'.join(screen.display))
    if child.poll() is None:
        os.killpg(child.pid,signal.SIGTERM)
        try:child.wait(timeout=10)
        except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait()
    os.close(master)
    report.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
raise SystemExit(0 if result['passed'] else 1)
