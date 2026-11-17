"""Refresh only SCI-owned additions inside already assembled disposable builds."""
from pathlib import Path
import shutil,sys
from package_metadata import write as write_metadata
from skill_overlays import apply as apply_skills
ROOT=Path(__file__).resolve().parents[2]
for version in sys.argv[1:] or ['baseline']:
 build=ROOT.parent/'builds'/version
 if not (build/'.sci-build.json').is_file():raise SystemExit('Not an assembled prototype')
 dst=build/'plugins/boltzmann'
 shutil.copytree(ROOT/'science/skills',build/'skills/sci-science',dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
 apply_skills(ROOT,build)
 shutil.copytree(ROOT/'science/specialists',dst/'specialists',dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
 shutil.copytree(ROOT/'science/subagent-catalog',dst/'specialists/catalog',dirs_exist_ok=True)
 shutil.copytree(ROOT/'science/boltzmann',dst,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
 for surface in ('dashboard','desktop'):
  shutil.copytree(ROOT/'science/integrations/hermes'/surface,dst/surface,dirs_exist_ok=True)
 for src,name in [('host.py','host.py'),('plugin.py','__init__.py')]:shutil.copy2(ROOT/'science/integrations/hermes'/src,dst/name)
 shutil.copytree(ROOT/'science/integrations/hermes/model_provider',build/'plugins/model-providers/boltzmann_models',dirs_exist_ok=True)
 shutil.copytree(ROOT/'science/integrations/hermes/cli_layer',build/'science_layer',dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
 shutil.copy2(ROOT/'science/integrations/hermes/rpc.py',build/'science_layer/rpc.py')
 write_metadata(ROOT,build)
 print(f'Synced SCI edges: {version}')
