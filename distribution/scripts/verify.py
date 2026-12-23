"""Verify assembly boundaries, patch footprints, source parity and protected launcher."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import os
import subprocess

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT.parent


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def source_files():
    yield ROOT/'pyproject.toml'
    yield ROOT/'install-prototype.sh'
    yield ROOT/'install-prototype.ps1'
    for parent in (ROOT/'science',ROOT/'distribution',ROOT/'bin',ROOT/'ui'):
        for directory,children,files in os.walk(parent):
            children[:]=[name for name in children if name not in {'node_modules','__pycache__','.git','.vite','.cache'} and not (parent.name=='ui' and name in {'native','native-baseline','dist'})]
            for name in files:
                path=Path(directory)/name
                if not path.is_symlink() and path.suffix not in {'.pyc','.tsbuildinfo'}:yield path


def verify(version):
    build=BASE/'builds'/version
    assert not (build/'sitecustomize.py').exists() and not (build/'.sci-qualification-only.json').exists(), 'Test transports must never enter a normal build.'
    lock=json.loads((ROOT/'distribution/upstream.lock.yaml').read_text())
    pin=lock['versions'][version]
    metadata=json.loads((build/'.sci-build.json').read_text())
    assert metadata['commit']==pin['commit']
    spec=importlib.util.spec_from_file_location('patches',ROOT/'distribution/scripts/patches.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.apply(build,verify=os.environ.get('SCI_INSTALL_FAST_VERIFY')!='1')
    records=json.loads((build/'.sci-patches.json').read_text())
    allowed=set()
    for row in records:
        patch=ROOT/row.get('source','distribution/patches/'+row['patch'])
        allowed.update(line[6:] for line in patch.read_text(encoding='utf-8').splitlines() if line.startswith('+++ b/'))
    original={name.replace('\\','/'):digest for name,digest in json.loads((build/'.sci-upstream-tree.json').read_text()).items()}
    changed=[name for name,digest in original.items() if not (build/name).is_file() or sha(build/name)!=digest]
    assert set(changed)<=allowed, 'Unexpected upstream modifications: '+str(set(changed)-allowed)
    mappings=[(ROOT/'science/boltzmann',build/'plugins/boltzmann'),
              (ROOT/'science/specialists',build/'plugins/boltzmann/specialists'),
              (ROOT/'science/skills',build/'skills/sci-science'),
              (ROOT/'science/subagent-catalog',build/'plugins/boltzmann/specialists/catalog'),
              (ROOT/'science/integrations/hermes/cli_layer',build/'science_layer'),
              (ROOT/'science/vendor/reaction_draw',build/'science_layer/vendor/reaction_draw'),
              (ROOT/'science/integrations/hermes/model_provider',build/'plugins/model-providers/boltzmann_models')]
    if (ROOT/'science/specdeck').is_dir():
        mappings.append((ROOT/'science/specdeck',build/'plugins/specdeck'))
    if (ROOT/'science/vendor/specdeck').is_dir():
        mappings.append((ROOT/'science/vendor/specdeck',build/'plugins/specdeck/vendor'))
    if (ROOT/'science/persistent_mode').is_dir():
        mappings.append((ROOT/'science/persistent_mode',build/'plugins/persistent_mode'))
    count=0
    overlays=json.loads((build/'.sci-skill-overlays.json').read_text())
    mappings.extend((ROOT/'distribution/skills'/row['name'],build/row['path']) for row in overlays['installed'])
    for source,destination in mappings:
        for path in source.rglob('*'):
            if not path.is_file() or '__pycache__' in path.parts or path.suffix=='.pyc':continue
            relative=path.relative_to(source)
            if source.name=='boltzmann' and relative.as_posix()=='__init__.py':continue
            assert sha(path)==sha(destination/relative), 'SCI edge differs: '+str(path)
            count+=1
    for surface in ('dashboard','desktop'):
        source=ROOT/'science/integrations/hermes'/surface
        for path in source.rglob('*'):
            if path.is_file() and '__pycache__' not in path.parts:
                assert sha(path)==sha(build/'plugins/boltzmann'/surface/path.relative_to(source))
    for source,target in [('plugin.py','__init__.py'),('host.py','host.py')]:
        assert sha(ROOT/'science/integrations/hermes'/source)==sha(build/'plugins/boltzmann'/target)
    assert sha(ROOT/'science/integrations/hermes/rpc.py')==sha(build/'science_layer/rpc.py')
    ref_override=os.environ.get('SCI_UPSTREAM_REFERENCE','').strip()
    reference=Path(ref_override) if ref_override else BASE/'upstream/hermes'
    assert not subprocess.check_output(['git','status','--porcelain','--untracked-files=no'],cwd=reference,text=True).strip()
    assert subprocess.check_output(['git','remote','get-url','--push','origin'],cwd=reference,text=True).strip()=='DISABLED'
    initial_path=BASE/'evidence/initial-state.json'
    initial=json.loads(initial_path.read_text()) if initial_path.exists() else None
    if initial is not None:
        for name,digest in initial['protected_launchers'].items():assert sha(Path(name))==digest
    fingerprint=hashlib.sha256(json.dumps({p.relative_to(ROOT).as_posix():sha(p) for p in source_files()},sort_keys=True).encode()).hexdigest()
    result={'version':version,'upstream':pin,'scientific_source_sha256':fingerprint,
            'scientific_files_verified':count,'modified_upstream_files':sorted(changed),
            'patches':records,'reference_clean':True,'upstream_push_disabled':True,'installed_sci_launcher_unchanged':True if initial is not None else None}
    (BASE/'evidence'/f'{version}-assembly-verification.json').write_text(json.dumps(result,indent=2)+'\n')
    summary=f"{result['scientific_files_verified']} scientific files verified · {len(result['patches'])} patches applied"
    # The installer shows this one line beside the step's result; everything else stays in the log.
    print('SCI_SUMMARY: '+summary)
    print(f"{summary} · reference clean: {result['reference_clean']} · full report: {BASE/'evidence'/f'{version}-assembly-verification.json'}")
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('version',choices=['baseline','candidate']);args=p.parse_args();verify(args.version)
