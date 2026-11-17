"""Read-only import from a recorded SCI source checkout; never import user state."""
from pathlib import Path
import hashlib,json,shutil,subprocess
ROOT=Path(__file__).resolve().parents[2]
SOURCE=Path('/home/boltzmann20/storage2/Perception_agent')
MAP={'plugins/boltzmann':'science/boltzmann','skills/science':'science/skills',
     'plugins/model-providers/boltzmann_models':'science/integrations/hermes/model_provider'}
records=[]
for original,destination in MAP.items():
 for p in sorted((SOURCE/original).rglob('*')):
  if not p.is_file() or p.is_symlink() or any(x in {'.git','__pycache__','node_modules'} for x in p.parts) or p.suffix in {'.pyc','.pyo'} or p.name in {'.env','config.yaml'}:continue
  target=ROOT/destination/p.relative_to(SOURCE/original)
  if target.exists():raise SystemExit(f'Refusing to overwrite {target}')
  target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target)
  records.append({'source':str(p.relative_to(SOURCE)),'destination':str(target.relative_to(ROOT)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
(ROOT/'distribution/source-provenance.json').write_text(json.dumps({'source':str(SOURCE),'commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=SOURCE,text=True).strip(),'files':records},indent=2)+'\n')
shutil.copy2(SOURCE/'LICENSE',ROOT/'LICENSE')
print(f'Copied {len(records)} source files; source remains read-only.')
