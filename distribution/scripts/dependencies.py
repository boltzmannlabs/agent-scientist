"""Build a managed union of installed core/test packages and science dependencies."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess

ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT.parent


def installed_requirements(core, *, environment=None):
    # The assembled source supplies local discovery .dist-info records. Those
    # are application code, not published dependencies. Query only the actual
    # interpreter's site-packages, independently of cwd/PYTHONPATH/user sites.
    code='''import importlib.metadata,json,sysconfig
paths={sysconfig.get_path('purelib'),sysconfig.get_path('platlib')}
print(json.dumps(sorted({d.metadata['Name']+'=='+d.version
 for d in importlib.metadata.distributions(path=paths)
 if d.metadata['Name'] and d.metadata['Name'].lower().replace('_','-')!='hermes-agent'})))
'''
    return json.loads(subprocess.check_output([str(core),'-I','-c',code],env=environment,text=True))


def main(argv=None):
    from launch import persistent_cache, venv_python, manager_runtime, PACKAGE_HTTP_TIMEOUT
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version',choices=['baseline','candidate'])
    version=parser.parse_args(argv).version
    build=BASE/'builds'/version
    core=venv_python(BASE/'environments'/version)
    requirements=installed_requirements(core)+['gemmi>=0.7.5,<0.8','rdkit>=2026.9.1,<2027']
    # Dashboard voice transcription ships with the runtime: the same pins as the
    # pyproject ``stt-whisper`` extra (whose platform gate is mirrored here), so the
    # local whisper provider works without a manual ``pm install`` step.
    import platform as _platform
    import sys as _sys
    _supported=(_platform.machine()!='ARM64' or _sys.platform!='win32') and \
        (_platform.machine()!='x86_64' or _platform.system()!='Darwin') and _sys.platform!='android'
    if _supported:
        requirements+=['faster-whisper==1.2.1','av==18.1.0','edge-tts==7.3.1']  # STT + TTS ship with every build
    vendor=ROOT/'science/vendor/agriformulations'
    from vendor_wheel import formulation_wheel
    wheel,wheel_sha=formulation_wheel(vendor,persistent_cache())
    requirements.append('sci-agriformulations @ '+wheel.as_uri()+'#sha256='+wheel_sha)
    identity={'requirements':requirements,'lock':hashlib.sha256((build/'uv.lock').read_bytes()).hexdigest(),
        'commit':json.loads((build/'.sci-build.json').read_text())['commit'],'wheel_sha256':wheel_sha}
    digest=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
    out=BASE/'environments'/(version+'-science-'+digest[:16])
    target=BASE/'environments'/f'{version}.json'
    current=json.loads(target.read_text()) if target.exists() else {}
    if current.get('dependency_fingerprint')==digest and venv_python(out).is_file():
        print('Managed scientific environment already matches the package inputs.');return 0
    evidence=BASE/'evidence';evidence.mkdir(parents=True,exist_ok=True)
    (evidence/f'{version}-requirements.json').write_text(json.dumps(requirements,indent=2))
    env={k:v for k,v in os.environ.items() if k in {'HOME','PATH','LANG','TZ','SYSTEMROOT','USERPROFILE','LOCALAPPDATA','APPDATA','TEMP','TMP','ComSpec','PATHEXT'}}
    env.update(HERMES_HOME=str(BASE/'data/bootstrap'),HERMES_RUNTIME_DIR=str(manager_runtime(version)),
               XDG_CACHE_HOME=str(persistent_cache()),PYTHONPATH=str(build),PYTHONNOUSERSITE='1',
               UV_HTTP_TIMEOUT=PACKAGE_HTTP_TIMEOUT)
    request=evidence/f'{version}-dependency-build.py'
    request.write_text('import pm\nfrom pathlib import Path\nrequirements='+repr(requirements)+
        '\nprint(pm.build_requirements_environment(requirements,out=Path('+repr(str(out))+
        '),cache=Path('+repr(str(persistent_cache()/'python'))+'),explicit=True,lock=Path('+repr(str(build/'uv.lock'))+')))\n')
    marker=out/'.sci-dependency-input.json'
    if not (venv_python(out).is_file() and marker.is_file() and json.loads(marker.read_text())==identity):
        result=subprocess.run([str(core),str(request)],cwd=build,env=env)
        if result.returncode:return result.returncode
        marker.write_text(json.dumps(identity,indent=2)+'\n');marker.chmod(0o600)
    record={'dependency_fingerprint':digest,'python':str(venv_python(out)),'source_lock':str(build/'uv.lock'),
            'source_commit':json.loads((build/'.sci-build.json').read_text())['commit'],
            'source_lock_sha256':hashlib.sha256((build/'uv.lock').read_bytes()).hexdigest()}
    temporary=target.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(record,indent=2)+'\n');temporary.chmod(0o600);temporary.replace(target)
    return 0


if __name__=='__main__':raise SystemExit(main())
