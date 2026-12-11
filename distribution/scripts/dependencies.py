"""Build the science environment: the core runtime's packages plus the science packages.

The environment is installed from an exact lock, distribution/science-env/<runtime>/uv.lock,
which lock_science_env.py generates from the core runtime's own lock and
requirements.in. An update therefore never asks PyPI which versions exist, every
machine gets the same files, and once the wheels are cached nothing needs the network.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tomllib

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT.parent
GENERATOR = 'distribution/scripts/lock_science_env.py'


def stale_lock(project: Path, core_lock: Path, *, wheel_sha: str | None = None,
               wheel_input_sha: str | None = None) -> str | None:
    """Why the science lock can no longer be trusted, or None when it can."""
    if not (project / 'pyproject.toml').is_file() or not (project / 'uv.lock').is_file():
        return 'it is missing'
    sci = tomllib.loads((project / 'pyproject.toml').read_text(encoding='utf-8')) \
        .get('tool', {}).get('sci', {})
    if sci.get('core_lock_sha256') != hashlib.sha256(core_lock.read_bytes()).hexdigest():
        return 'the core runtime\'s package list changed since it was generated'
    recorded_input = sci.get('formulation_input_sha256')
    if recorded_input:
        if wheel_input_sha is not None and recorded_input != wheel_input_sha:
            return 'the bundled formulation wheel changed since it was generated'
        return None
    recorded_wheel = sci.get('formulation_wheel_sha256')
    if wheel_sha is not None and recorded_wheel and recorded_wheel != wheel_sha:
        return 'the bundled formulation wheel changed since it was generated'
    return None


def main(argv=None):
    from launch import PACKAGE_HTTP_TIMEOUT, manager_runtime, persistent_cache, venv_python
    import vendor_wheel
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version', choices=['baseline', 'candidate'])
    version = parser.parse_args(argv).version
    build = BASE / 'builds' / version
    core = venv_python(BASE / 'environments' / version)
    project = ROOT / 'distribution/science-env' / version
    vendor_dir = ROOT / 'science/vendor/agriformulations'
    wheel, wheel_sha = vendor_wheel.formulation_wheel(vendor_dir, persistent_cache())
    wheel_input_sha = (vendor_wheel.formulation_input_sha256(vendor_dir)
                       if hasattr(vendor_wheel, 'formulation_input_sha256') else None)
    problem = stale_lock(project, build / 'uv.lock', wheel_sha=wheel_sha, wheel_input_sha=wheel_input_sha)
    if problem:
        print(f'The science environment lock for {version} is stale: {problem}. '
              f'Run `python {GENERATOR} {version}` in the source checkout.', file=sys.stderr)
        return 1

    identity = {'science_lock': hashlib.sha256((project / 'uv.lock').read_bytes()).hexdigest(),
                'wheel_sha256': wheel_sha,
                'commit': json.loads((build / '.sci-build.json').read_text())['commit']}
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    out = BASE / 'environments' / (version + '-science-' + digest[:16])
    target = BASE / 'environments' / f'{version}.json'
    try:
        current = json.loads(target.read_text()) if target.exists() else {}
    except (OSError, ValueError):
        current = {}
    if not isinstance(current, dict):
        current = {}
    if current.get('dependency_fingerprint') == digest and venv_python(out).is_file():
        print('Managed scientific environment already matches the package inputs.')
        return 0

    evidence = BASE / 'evidence'
    evidence.mkdir(parents=True, exist_ok=True)
    cache = persistent_cache() / 'python'
    allowed_env = {'HOME', 'PATH', 'LANG', 'TZ', 'SYSTEMROOT', 'USERPROFILE', 'LOCALAPPDATA',
                   'APPDATA', 'TEMP', 'TMP', 'COMSPEC', 'PATHEXT', 'UV_LINK_MODE'}
    env = {k: v for k, v in os.environ.items() if k.upper() in allowed_env}
    env.update(HERMES_HOME=str(BASE / 'data/bootstrap'), HERMES_RUNTIME_DIR=str(manager_runtime(version)),
               XDG_CACHE_HOME=str(persistent_cache()), PYTHONPATH=str(build), PYTHONNOUSERSITE='1',
               UV_HTTP_TIMEOUT=PACKAGE_HTTP_TIMEOUT)
    try:
        sync_timeout = max(1, int(os.environ.get('SCI_UV_SYNC_TIMEOUT', '3600')))
    except ValueError:
        sync_timeout = 3600
    request = evidence / f'{version}-dependency-build.py'
    request.write_text(
        'import pm\nfrom pathlib import Path\nfrom pm.environment import managed_environment\n'
        '# Everything but the bundled wheel comes from the committed lock, never from an index.\n'
        'out = Path(' + repr(str(out)) + ')\n'
        'pm.build_environment(source=Path(' + repr(str(project)) + '), out=out,\n'
        '    python=Path(' + repr(str(core)) + '), cache=Path(' + repr(str(cache)) + '),\n'
        '    no_install_project=True, frozen=True, explicit=True, timeout=' + str(sync_timeout) + ')\n'
        '# The bundled formulation wheel is a local file and its requirements are in the\n'
        '# lock, so adding it to the built environment needs no network either.\n'
        'managed_environment(out, python=Path(' + repr(str(venv_python(out))) + '), cache=Path('
        + repr(str(cache)) + '), offline=True, explicit=True).install_requirements(['
        + repr('sci-agriformulations @ ' + wheel.as_uri() + '#sha256=' + wheel_sha) + '])\n')
    marker = out / '.sci-dependency-input.json'
    try:
        marker_data = json.loads(marker.read_text()) if marker.is_file() else None
    except (OSError, ValueError):
        marker_data = None
    complete = venv_python(out).is_file() and marker_data == identity
    if not complete:
        shutil.rmtree(out, ignore_errors=True)  # an interrupted build of these same inputs
        result = subprocess.run([str(core), str(request)], cwd=build, env=env)
        if result.returncode:
            return result.returncode
        marker.write_text(json.dumps(identity, indent=2) + '\n')
        marker.chmod(0o600)
    record = {'dependency_fingerprint': digest, 'python': str(venv_python(out)),
              'source_lock': str(build / 'uv.lock'),
              'source_commit': identity['commit'],
              'source_lock_sha256': hashlib.sha256((build / 'uv.lock').read_bytes()).hexdigest(),
              'science_lock': str(project / 'uv.lock'),
              'science_lock_sha256': identity['science_lock']}
    temporary = target.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(record, indent=2) + '\n')
    temporary.chmod(0o600)
    temporary.replace(target)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
