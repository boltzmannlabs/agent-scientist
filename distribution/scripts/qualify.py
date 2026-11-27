"""Sequential upgrade gates; a failed stage stops promotion."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--select-candidate',action='store_true')
args=p.parse_args()
for version in ('baseline','candidate'):
    for script,extra in [('build.py',[]),('test.py',[]),('test.py',['--upstream']),('test.py',['--upstream-context']),('verify.py',[])]:
        subprocess.run([sys.executable,str(ROOT/'distribution/scripts'/script),version,*extra],cwd=ROOT,check=True)
base=ROOT.parent
baseline=json.loads((base/'evidence/baseline-assembly-verification.json').read_text())
candidate=json.loads((base/'evidence/candidate-assembly-verification.json').read_text())
if baseline['scientific_source_sha256']!=candidate['scientific_source_sha256']:
    raise SystemExit('SCI source changed during qualification; rerun both gates.')
if args.select_candidate:
    path=ROOT/'distribution/upstream.lock.yaml'
    lock=json.loads(path.read_text());lock['selected']='candidate'
    path.write_text(json.dumps(lock,indent=2)+'\n')
print('Baseline and candidate pass the same SCI component suite. Native GUI release qualification is separate.')
