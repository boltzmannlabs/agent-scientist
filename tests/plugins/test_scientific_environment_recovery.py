"""Real owned client processes exercise image preparation and cancellation offline."""
from pathlib import Path
from types import SimpleNamespace
import json,shlex,subprocess,sys,threading,time
import pytest
from plugins.boltzmann import profile_environment as backend,profiles
from plugins.boltzmann.host import update_config
from science_layer import environment_wizard
from science_layer.skill_add import Cancelled


@pytest.fixture
def docker_fixture(science_home,monkeypatch):
    state=science_home/'docker-state.json';calls=science_home/'docker-calls.jsonl'
    state.write_text(json.dumps({'cached':False,'download':'success'}))
    script=science_home/'fixture_docker.py'
    script.write_text('''import json,os,sys,time
from pathlib import Path
state=Path(sys.argv[1]);calls=Path(sys.argv[2]);args=sys.argv[3:]
with calls.open('a') as output:output.write(json.dumps(args)+'\\n')
value=json.loads(state.read_text())
if args[0]=='version':print('controlled-daemon');sys.exit(0)
if args[:2]==['image','inspect']:
 if not value['cached']:sys.exit(1)
 print(json.dumps({'Id':'sha256:'+'a'*64,'Config':{'Volumes':{'/implicit':{}} if value.get('volumes') else None}}));sys.exit(0)
if args[0]=='pull':
 if value['download']=='fail':sys.exit(9)
 if value['download']=='wait':
  while True:time.sleep(.05)
 value['cached']=True;state.write_text(json.dumps(value));sys.exit(0)
sys.exit(2)
''')
    wrapper=science_home/'fixture-docker'
    wrapper.write_text('#!/bin/sh\nexec '+shlex.join([sys.executable,str(script),str(state),str(calls)])+' "$@"\n');wrapper.chmod(0o700)
    from tools.environments import docker
    monkeypatch.setattr(docker,'find_docker',lambda:str(wrapper))
    return state,calls


@pytest.mark.platforms('posix')
def test_missing_image_is_not_pulled_without_consent_and_failed_download_retains_draft(science_home,docker_fixture):
    state,calls=docker_fixture
    update_config(lambda cfg:cfg.update(terminal={'backend':'docker','docker_image':'fixture/image:one'}))
    before=(science_home/'config.yaml').read_bytes()
    with pytest.raises(backend.ImageUnavailable) as missing:profiles.create('no-image')
    assert not (science_home/'profiles/no-image').exists()
    from science_layer.specialist_private_setup import prepare_home
    from plugins.boltzmann.specialists.store import Specialist
    with pytest.raises(backend.ImageUnavailable):prepare_home(Specialist('needs-docker','Review supplied data.'))
    assert not (science_home/'subagent-data').exists(),'Failed preparation must not leave an unpublished private capability home.'
    assert not any(json.loads(line)[0]=='pull' for line in calls.read_text().splitlines())
    messages=[];ui=SimpleNamespace(cli=SimpleNamespace(),show=messages.append)
    ui.choose=lambda *args:(_ for _ in ()).throw(Cancelled())
    with pytest.raises(Cancelled):environment_wizard.recover(ui,missing.value)
    assert not any(json.loads(line)[0]=='pull' for line in calls.read_text().splitlines())
    state.write_text(json.dumps({'cached':False,'download':'fail'}))
    ui.choose=lambda question,options:'Approve configured image download' if 'not installed' in question else 'Continue review'
    environment_wizard.recover(ui,missing.value)
    assert any('exit 9' in text for text in messages) and not (science_home/'profiles/no-image').exists()
    state.write_text(json.dumps({'cached':False,'download':'success'}))
    environment_wizard.recover(ui,missing.value)
    target=profiles.create('prepared')
    from plugins.boltzmann.host import profile_scope,read_config
    with profile_scope(target):
        terminal=read_config()['terminal']
        assert terminal['docker_image']=='sha256:'+'a'*64 and terminal['docker_image_pinned']
        assert terminal['docker_mount_cwd_to_workspace'] is False
    state.write_text(json.dumps({'cached':True,'download':'success','volumes':True}))
    with pytest.raises(ValueError,match='implicit volumes'):profiles.create('implicit-volume')
    assert not (science_home/'profiles/implicit-volume').exists()
    assert (science_home/'config.yaml').read_bytes()==before and not (science_home/'.env').exists()


@pytest.mark.platforms('posix')
@pytest.mark.parametrize('ending',['cancel','timeout'])
def test_download_cancellation_and_timeout_reap_only_the_owned_client(science_home,docker_fixture,monkeypatch,ending):
    from prompt_toolkit.key_binding import KeyBindings
    state,_=docker_fixture;state.write_text(json.dumps({'cached':False,'download':'wait'}))
    clients=[];started=threading.Event();finished=threading.Event();errors=[];ui=SimpleNamespace(cli=SimpleNamespace())
    real_popen=subprocess.Popen
    def popen(*args,**kwargs):
        client=real_popen(*args,**kwargs);clients.append(client);return client
    monkeypatch.setattr(backend.subprocess,'Popen',popen)
    ui.show=lambda text:started.set() if text.startswith('Downloading configured image:') else None
    ui.choose=lambda *args:'Approve configured image download'
    def run():
        try:
            if ending=='cancel':environment_wizard.recover(ui,backend.ImageUnavailable('fixture/image:one'))
            else:backend.download('fixture/image:one',cancel=threading.Event(),progress=ui.show,timeout=2)
        except (Cancelled,TimeoutError) as error:errors.append(error)
        finally:finished.set()
    from agent.memory_provider import spawn_context_thread
    thread=spawn_context_thread(run,name='controlled-docker-download');thread.start()
    assert started.wait(5) and len(clients)==1 and clients[0].poll() is None
    if ending=='cancel':
        kb=KeyBindings();environment_wizard.bind_cancellation(ui.cli,kb)
        binding=next(row for row in kb.bindings if str(row.keys[0].value)=='c-c')
        assert binding.filter()
        binding.handler(SimpleNamespace(app=SimpleNamespace(invalidate=lambda:None)))
    assert finished.wait(10);thread.join(2)
    assert len(errors)==1 and clients[0].poll() is not None
    assert getattr(ui.cli,'_sci_setup_cancel',None) is None
