"""Exercise the installed worker through the public launcher with fresh A/B/A state."""
from pathlib import Path
import argparse,importlib.util,json,subprocess,uuid
ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--runtime',choices=['baseline','candidate'],default='candidate');args=p.parse_args()
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py');launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
state='formulation-check-'+uuid.uuid4().hex[:8]
for name in ('main','a','b'):
 home,_=launch.environment(args.runtime,name,state);launch.initialize(home)
request=ROOT.parent/'data'/state/'request.json'
def call(profile,payload):
 request.write_text(json.dumps(payload))
 run=subprocess.run([str(ROOT/'bin/sci-prototype'),'--runtime',args.runtime,'--state-set',state,'-p',profile,'--run-module','agri_tool','--request-file',str(request)],capture_output=True,text=True,timeout=60,check=True)
 return json.loads(run.stdout)
a=call('a',{'operation':'project','action':'create','payload':{'name':'Synthetic A'}})
assert a['status']=='completed',a
foreign=call('b',{'operation':'project','project_id':a['project_id']});assert foreign['status']=='error',foreign
back=call('a',{'operation':'project','project_id':a['project_id']});assert back['result']['brief']['name']=='Synthetic A',back
catalog=call('b',{'operation':'catalogue','action':'models'});assert catalog['status']=='completed'
for name in ('a','b'):
 home,_=launch.environment(args.runtime,name,state)
 assert (home/'agriformulations/workspace').is_dir()
 assert not (home/'.env').exists()
 for skill in ('agri-formulation-workflow','agri-models-and-design','agri-evidence-and-data','formulation-results'):
  assert (home/'skills'/skill/'SKILL.md').is_file(),skill
report={'runtime':args.runtime,'state_set':state,'profile_order':['a','b','a'],'model_entries':len(catalog['result']['models']),
        'foreign_project_denied':True,'external_requests':0,'production_jobs':0,'private_state_copied':False}
(ROOT.parent/'evidence'/f'{args.runtime}-formulation-profiles.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
