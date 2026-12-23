"""Assemble an exact upstream tree and SCI edges into disposable build output."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,subprocess,tarfile,tempfile,tomllib
ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT.parent

def assemble(version,*,target=None):
 lock=json.loads((ROOT/'distribution/upstream.lock.yaml').read_text())
 pin=lock['versions'][version]
 ref_override=os.environ.get('SCI_UPSTREAM_REFERENCE','').strip()
 reference=Path(ref_override) if ref_override else BASE/'upstream/hermes'
 target=Path(target or BASE/'builds'/version).resolve()
 if target.parent!=(BASE/'builds').resolve():raise ValueError('Assembly output must be a dedicated prototype build.')
 if target.exists():raise ValueError(f'Build already exists: {target}; choose a fresh build directory.')
 target.parent.mkdir(parents=True,exist_ok=True)
 print('Assembling '+version+': reading the pinned source archive.',flush=True)
 with tempfile.TemporaryFile() as archive:
  subprocess.run(['git','archive','--format=tar',pin['commit']],cwd=reference,stdout=archive,check=True)
  archive.seek(0);target.mkdir()
  print('Extracting the complete Hermes runtime (large source tree).',flush=True)
  with tarfile.open(fileobj=archive) as tar:tar.extractall(target,filter='data')
 print('Checking extracted source and adding SCI extensions.',flush=True)
 original={p.relative_to(target).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in target.rglob('*') if p.is_file() and not p.is_symlink()}
 (target/'.sci-upstream-tree.json').write_text(json.dumps(original,sort_keys=True))
 from skill_overlays import apply as apply_skills
 apply_skills(ROOT,target)
 plugin=target/'plugins/boltzmann'
 shutil.copytree(ROOT/'science/boltzmann',plugin,ignore=shutil.ignore_patterns('__pycache__'))
 if (ROOT/'science/specdeck').is_dir():
  shutil.copytree(ROOT/'science/specdeck',target/'plugins/specdeck',ignore=shutil.ignore_patterns('__pycache__'))
 if (ROOT/'science/vendor/specdeck').is_dir():
  shutil.copytree(ROOT/'science/vendor/specdeck',target/'plugins/specdeck/vendor',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
 if (ROOT/'science/persistent_mode').is_dir():
  shutil.copytree(ROOT/'science/persistent_mode',target/'plugins/persistent_mode',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
 shutil.copytree(ROOT/'science/specialists',plugin/'specialists',ignore=shutil.ignore_patterns('__pycache__'))
 shutil.copytree(ROOT/'science/subagent-catalog',plugin/'specialists/catalog')
 adapter=ROOT/'science/integrations/hermes'
 for surface in ('dashboard','desktop'):shutil.copytree(adapter/surface,plugin/surface)
 if (adapter/'plugin.py').exists():shutil.copy2(adapter/'plugin.py',plugin/'__init__.py')
 if (adapter/'host.py').exists():shutil.copy2(adapter/'host.py',plugin/'host.py')
 shutil.copytree(adapter/'model_provider',target/'plugins/model-providers/boltzmann_models',ignore=shutil.ignore_patterns('__pycache__'))
 shutil.copytree(ROOT/'science/skills',target/'skills/sci-science',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
 shutil.copytree(adapter/'cli_layer',target/'science_layer',ignore=shutil.ignore_patterns('__pycache__'))
 if (ROOT/'science/vendor/reaction_draw').is_dir():
  shutil.copytree(ROOT/'science/vendor/reaction_draw',target/'science_layer/vendor/reaction_draw',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
 shutil.copy2(adapter/'rpc.py',target/'science_layer/rpc.py')
 from package_metadata import write as write_metadata
 write_metadata(ROOT,target)
 (target/'.sci-build.json').write_text(json.dumps({'version':version,'distribution_version':tomllib.loads((ROOT/'pyproject.toml').read_text())['project']['version'],**pin,'product':'Agent Scientist','patches':[]},indent=2))
 from patches import apply
 apply(target)
 print(target)
 return target
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('version',choices=['baseline','candidate']);args=parser.parse_args();assemble(args.version)
