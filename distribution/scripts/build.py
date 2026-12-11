"""Build a pinned, independent runtime and its dependency environments through PM."""
from pathlib import Path
import argparse,importlib.util,json,os,subprocess,sys,tempfile
from package_metadata import mark_distribution_owner
ROOT=Path(__file__).resolve().parents[2];BASE=ROOT.parent
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py');launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
parser=argparse.ArgumentParser();parser.add_argument('version',choices=['baseline','candidate']);args=parser.parse_args();version=args.version
build=BASE/'builds'/version
pin=json.loads((ROOT/'distribution/upstream.lock.yaml').read_text())['versions'][version]
if (build/'.sci-build.json').exists() and json.loads((build/'.sci-build.json').read_text())['commit']!=pin['commit']:
 raise SystemExit('The existing '+version+' assembly has another upstream pin. Archive its stopped build and dependency environments before rebuilding; no files were changed. See docs/UPGRADES.md.')
(BASE/'evidence').mkdir(parents=True,exist_ok=True)
assembled=not (build/'.sci-build.json').is_file()
if assembled:subprocess.run([sys.executable,str(ROOT/'distribution/scripts/assemble.py'),version],check=True)
subprocess.run([sys.executable,str(ROOT/'distribution/scripts/sync_edges.py'),version],check=True)
patch_cmd=[sys.executable,str(ROOT/'distribution/scripts/patches.py'),version]
if assembled:patch_cmd.append('--skip-verify')
subprocess.run(patch_cmd,check=True)
_,env=launch.environment(version)
env['HERMES_HOME']=str(BASE/'data/bootstrap');env['HERMES_RUNTIME_DIR']=str(launch.manager_runtime(version));env['XDG_CACHE_HOME']=str(launch.persistent_cache())
# Both package steps (the runtime and the science environment) inherit this environment.
env['UV_HTTP_TIMEOUT']=launch.PACKAGE_HTTP_TIMEOUT
out=BASE/'environments'/version
if not launch.venv_python(out).exists():
 group_args=[] if os.environ.get('SCI_INSTALL_RUNTIME_ONLY')=='1' else ['--group','dev','--group','test']
 subprocess.run([sys.executable,'-m','pm.build_env','--source',str(build),'--out',str(out),*group_args,'--cache',str(launch.persistent_cache()/'python')],cwd=build,env=env,check=True)
# Reuse matching generations; changed extension inputs build a fresh one.
subprocess.run([sys.executable,str(ROOT/'distribution/scripts/dependencies.py'),version],cwd=ROOT,env=env,check=True)
subprocess.run([str(launch.interpreter(version)),'-c','from pm.client import ensure_tools_for_sync; ensure_tools_for_sync()'],cwd=build,env=env,check=True)
with tempfile.TemporaryDirectory(dir=build,prefix='.sci-stamp-') as temporary:
 stamp_root=Path(temporary)
 subprocess.run([str(launch.interpreter(version)),'scripts/write_install_stamp.py',
  '--output',str(stamp_root/'install-stamp.json'),
  '--commit',pin['commit'],'--branch','sci-prototype','--base-version',pin.get('base_version',pin['release'].lstrip('v')),
  '--distance',str(pin.get('distance',0)),'--source','local','--update-mechanism','external'],cwd=build,env=env,check=True)
 mark_distribution_owner(stamp_root)
 if os.name=='nt':
  (build/'install-stamp.json').write_bytes((stamp_root/'install-stamp.json').read_bytes())
 else:
  os.replace(stamp_root/'install-stamp.json',build/'install-stamp.json')
print(f'Built {version}. Run bin/sci-prototype --version {version} -- --help')
