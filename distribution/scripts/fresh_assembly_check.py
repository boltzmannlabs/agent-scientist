"""Reassemble both pins from archive and compare source bytes with qualified runtimes."""
from pathlib import Path
import hashlib,json,uuid
from assemble import assemble,ROOT,BASE
from verify import verify

results=[]
for version in ('baseline','candidate'):
    qualified=BASE/'builds'/version
    report=verify(version)
    target=BASE/'builds'/f'fresh-{version}-{uuid.uuid4().hex[:8]}'
    assemble(version,target=target)
    differences=[];count=0
    for path in target.rglob('*'):
        if not path.is_file() or path.name=='.sci-build.json' or '__pycache__' in path.parts or path.suffix=='.pyc':continue
        relative=path.relative_to(target);other=qualified/relative
        if not other.is_file() or path.read_bytes()!=other.read_bytes():differences.append(str(relative))
        count+=1
    if differences:raise RuntimeError('Fresh assembly differs: '+str(differences[:30]))
    results.append({'version':version,'fresh_build':str(target),'files_identical':count,
        'scientific_source_sha256':report['scientific_source_sha256'],'upstream_commit':report['upstream']['commit']})
(BASE/'evidence/fresh-assembly-check.json').write_text(json.dumps({'passed':True,'builds':results},indent=2)+'\n')
print(json.dumps(results,indent=2))
