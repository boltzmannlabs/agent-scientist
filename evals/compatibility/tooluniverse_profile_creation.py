"""Qualify an already-installed ToolUniverse through native profile creation.

Lists tool schemas only. Uses a fresh isolated home, never imports credentials,
never installs packages and never invokes a scientific/business tool.
"""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import uuid

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'distribution/scripts'))
import launch

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--runtime',choices=['candidate','baseline'],default='candidate')
parser.add_argument('--command',required=True,type=Path,help='Approved existing ToolUniverse executable')
args=parser.parse_args()
command=args.command.resolve(strict=True)
home,env=launch.environment(args.runtime,state_set='tooluniverse-create-'+uuid.uuid4().hex[:8])
launch.initialize(home)
code='''from pathlib import Path
from io import StringIO
from types import SimpleNamespace
from rich.console import Console
import json,sys
from plugins.boltzmann.host import get_home,read_config,update_config,profile_scope
from plugins.boltzmann.services import DEFAULTS
from science_layer.profile_wizard import profile_wizard
from science_layer.wizards import Wizard
from hermes_cli import mcp_config

raw=dict(DEFAULTS['tooluniverse']);raw.update(command=sys.argv[1],connect_timeout=60)
update_config(lambda cfg:cfg.update(mcp_servers={'tooluniverse':raw}))
home=get_home();before=(home/'config.yaml').read_bytes()
output=StringIO();console=Console(file=output,color_system=None,width=140)
cli=SimpleNamespace(_console_print=console.print);questions=[];discovered=[]
original=mcp_config._probe_single_server
def observe(name,config,*a,**kwargs):
 result=original(name,config,*a,**kwargs);discovered.extend(name for name,description in result);return result
mcp_config._probe_single_server=observe
class UI:
 def __init__(self):self.cli=cli
 def show(self,text):Wizard(cli).show(text)
 def many(self,title,options,selected=()):return ['mcp:tooluniverse'] if title=='MCP connections' else []
 def choose(self,question,choices):
  questions.append(question)
  if 'setup failed' in question:raise AssertionError(output.getvalue())
  if ': allowed tools ' in question:
   return 'Done' if any(c.startswith('[selected] list_tools') for c in choices) else next(c for c in choices if c.startswith('list_tools —'))
  if question.startswith('Optional sources'):return 'Done'
  if question.startswith('Activate the new'):return 'Stay in current profile'
  return choices[0]
assert profile_wizard(cli,'tooluniverse-ready',ui=UI()) is True
target=home/'profiles/tooluniverse-ready'
assert target.is_dir(),output.getvalue()
with profile_scope(target):
 cfg=read_config();allowed=cfg['mcp_servers']['tooluniverse']['tools']['include']
 assert allowed==['list_tools'] and 'mcp-tooluniverse' in cfg['platform_toolsets']['cli']
 assert not (target/'science-profile.json').exists()
assert (home/'config.yaml').read_bytes()==before
assert '[tooluniverse discovery] Started.' in output.getvalue()
print('SCI_TOOLUNIVERSE_CREATE='+json.dumps({'discovered_tools':sorted(discovered),'allowed_tools':allowed,
 'profile':str(target),'source_config_unchanged':True,'discovery_succeeded':True,'progress_label_visible':True}))
'''
report=ROOT.parent/'evidence'/(args.runtime+'-tooluniverse-profile-creation')
try:
    process=subprocess.run([str(launch.interpreter(args.runtime)),'-c',code,str(command)],cwd=home/'workspace',
        env=env,capture_output=True,text=True,timeout=100)
    report.with_suffix('.log').write_text(process.stdout+process.stderr)
    assert process.returncode==0,(process.stdout+process.stderr)[-6000:]
    check=json.loads(process.stdout.split('SCI_TOOLUNIVERSE_CREATE=')[-1].strip())
    result={'passed':True,'runtime':args.runtime,'home':str(home),'command':str(command),'checks':check,
        'scientific_jobs':0,'model_requests':0,'packages_installed':0,'live_credentials_used':False}
except Exception as error:
    result={'passed':False,'runtime':args.runtime,'error':str(error),'home':str(home)}
report.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
raise SystemExit(0 if result['passed'] else 1)
