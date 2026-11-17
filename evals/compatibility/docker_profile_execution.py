"""Exercise real native Docker tools in independent temporary profile workspaces.

Uses only the configured cached sandbox image. No image pull, host credential
mount, model request, scientific job or operation on an existing container.
"""
from pathlib import Path
import argparse,importlib.util,json,subprocess,uuid

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py')
launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--runtime',choices=['baseline','candidate'],default='candidate')
args=parser.parse_args()
home,env=launch.environment(args.runtime,state_set='docker-execution-'+uuid.uuid4().hex[:8]);launch.initialize(home)
report=ROOT.parent/'evidence'/(args.runtime+'-docker-profile-execution.json')
code='''import json,os,subprocess,uuid
from pathlib import Path
from plugins.boltzmann import profiles
from plugins.boltzmann.host import get_home,profile_scope,read_config,update_config,save_secret
from plugins.boltzmann.specialists.extensions import capability_scope
from hermes_cli.config_defaults import DEFAULT_SANDBOX_IMAGE
from tools import terminal_tool
from tools.registry import registry
root=get_home();created=[];results=[];environments={};task='sci-docker-check-'+uuid.uuid4().hex
private=root/'parent-private';private.mkdir();(private/'witness').write_text('Parent-only witness')
save_secret('SCI_FIXTURE_PARENT_KEY','fixture-must-not-forward')
update_config(lambda cfg:cfg.update(terminal={'backend':'docker','docker_image':DEFAULT_SANDBOX_IMAGE,
 'docker_volumes':[str(private)+':/private:rw'],'docker_mount_cwd_to_workspace':True,
 'docker_extra_args':['--privileged'],'docker_forward_env':['SCI_FIXTURE_PARENT_KEY'],
 'docker_env':{'SCI_FIXTURE_PARENT_KEY':'fixture-must-not-forward'},'env_passthrough':['SCI_FIXTURE_PARENT_KEY'],
 'docker_shared_container_key':'must-not-share','credential_files':[str(private/'witness')],
 'docker_network':False,'docker_orphan_reaper':False,'docker_persist_across_processes':False,
 'docker_run_as_host_user':True,'container_cpu':.5,'container_memory':512,'container_disk':0}))
parent_before=(root/'config.yaml').read_bytes()
a=profiles.create('docker-a');b=profiles.create('docker-b')
def checked(command):
 raw=registry.dispatch('terminal',{'command':command,'timeout':30},task_id=task)
 result=json.loads(raw) if isinstance(raw,str) else raw
 assert not result.get('error'),result
 assert result.get('exit_code',result.get('returncode'))==0,result
 return result['output']
try:
 for owner,marker in [(a,'a'),(b,'b'),(a,'a')]:
  with capability_scope(owner):
   cfg=read_config()['terminal'];assert cfg['docker_image'].startswith('sha256:') and cfg['docker_image_pinned']
   assert cfg['docker_mount_cwd_to_workspace'] is False
   # Fixed fixture commands; no downloaded code or scientific inputs.
   output=checked("test ! -e /private/witness && test -z \\\"${SCI_FIXTURE_PARENT_KEY+x}\\\" && printf '%s' "+marker+" > /workspace/profile-marker && cat /workspace/profile-marker")
   assert output.strip()==marker,output
   assert (owner/'workspace/profile-marker').read_text()==marker
   for other in (a,b):
    if other!=owner and (other/'workspace/profile-marker').exists():
     assert (other/'workspace/profile-marker').read_text()==('a' if other==a else 'b')
   # Find only this fresh process's native environment objects, never scan/reap others.
   cache=terminal_tool._active_environments
   for entry in cache.values():
    candidate=entry.get('env') if isinstance(entry,dict) else entry
    container=getattr(candidate,'_container_id',None)
    if container and container not in created:created.append(container);environments[container]=candidate
   results.append({'profile':owner.name,'marker':marker,'backend':cfg['backend']})
 assert len(created)==2,{'created':created,'cache_keys':[str(key) for key in terminal_tool._active_environments]}
 for container in created:
  record=json.loads(subprocess.check_output(['docker','inspect',container],text=True))[0]
  assert record['HostConfig']['NetworkMode']=='none'
  assert record['Image']==read_image(a)
  for mount in record['Mounts']:
   source=Path(mount['Source']).resolve()
   if mount['RW']:assert source.is_relative_to(a) or source.is_relative_to(b),mount
   assert source.is_relative_to(root) or source.is_relative_to(Path(os.environ['HERMES_INSTALL_ROOT'])),mount
 assert (private/'witness').read_text()=='Parent-only witness' and (root/'config.yaml').read_bytes()==parent_before
 print('SCI_DOCKER_EXECUTION='+json.dumps({'passed':True,'round_trips':results,'containers_created':created,'image_pulls':0,'scientific_jobs':0,'model_requests':0}))
finally:
 for environment in terminal_tool._active_environments.values():
  container=getattr(environment,'_container_id',None)
  if container:environments[container]=environment
 for container,environment in environments.items():
  environment.cleanup(force_remove=True);assert environment.wait_for_cleanup(timeout=30)
 for container in created:
  probe=subprocess.run(['docker','inspect',container],capture_output=True,text=True,timeout=10)
  assert probe.returncode!=0,'Owned qualification container remains: '+container
'''
# Keep helper before execution while leaving the exact native calls readable above.
code=code.replace("def checked(command):", "def read_image(home):\n with profile_scope(home):return read_config()['terminal']['docker_image']\ndef checked(command):")
try:
    process=subprocess.run([str(launch.interpreter(args.runtime)),'-c',code],cwd=ROOT.parent/'builds'/args.runtime,env=env,capture_output=True,text=True,timeout=180)
    report.with_suffix('.log').write_text(process.stdout+process.stderr)
    assert process.returncode==0,(process.stdout+process.stderr)[-6500:]
    result=json.loads(process.stdout.split('SCI_DOCKER_EXECUTION=')[-1].strip())
    result.update(home=str(home),runtime=args.runtime,owned_containers_removed=True)
except Exception as error:result={'passed':False,'home':str(home),'runtime':args.runtime,'error':str(error)}
report.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
raise SystemExit(0 if result['passed'] else 1)
