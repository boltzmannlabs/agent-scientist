"""Build/check SCI-owned UI through the prototype's managed Node/pnpm tools."""
from pathlib import Path
import argparse, importlib.util, json, subprocess
ROOT=Path(__file__).resolve().parents[2];BASE=ROOT.parent
spec=importlib.util.spec_from_file_location('launch',ROOT/'distribution/scripts/launch.py')
launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
p=argparse.ArgumentParser();p.add_argument('action',choices=['install','build','typecheck','test']);p.add_argument('--runtime',default='candidate',choices=['baseline','candidate']);args=p.parse_args()
_,env=launch.environment(args.runtime)
env.update(HERMES_HOME=str(BASE/'data/bootstrap'),HERMES_RUNTIME_DIR=str(launch.manager_runtime('candidate')),XDG_CACHE_HOME=str(launch.persistent_cache()))
commands={'install':[['pnpm','install','--frozen-lockfile','--ignore-scripts']],
 'build':[['pnpm','--filter','web','exec','node','../scripts/build/web.mjs','--source',str(ROOT/'ui'),'--icons',str(ROOT/'ui'),'--out',str(BASE/'builds'/args.runtime/'sci-web-dist')]],
 'typecheck':[['pnpm','--filter','web','typecheck']],
 'test':[['pnpm','--filter','web','test']]}
code='import pm\nr=pm.ensure("pnpm",explicit=True)\n'
for command in commands[args.action]:code+=f'r.run({command!r},cwd={str(ROOT/"ui")!r},check=True)\n'
report=BASE/'evidence'/f'{args.runtime}-ui-{args.action}.log'
with report.open('w',encoding='utf-8',errors='replace') as out:
 tool_env=dict(env,PYTHONPATH=str(BASE/'builds/candidate'))
 result=subprocess.run([str(launch.interpreter('candidate')),'-c',code],cwd=BASE/'builds/candidate',env=tool_env,stdout=out,stderr=subprocess.STDOUT)
print(report.read_text(encoding='utf-8',errors='replace')[-10000:]);raise SystemExit(result.returncode)
