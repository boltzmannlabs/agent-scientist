"""Refresh the shared development build for launchers linked to this checkout."""

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import NamedTemporaryFile


IGNORED_DIRS = {'.git', '__pycache__', 'node_modules', '.pytest_cache', '.vite',
                'dist', 'coverage', 'build', 'native', 'native-baseline'}

# A development checkout can be linked to one managed home at a time. The link
# file lives inside the home it serves and is never created by the installer;
# without it every command runs the selected managed release. Paths are
# relative to the user's home directory. `.sci` is checked first so a checkout
# linked to both homes (a retired `.agentsci` link left in place) resolves to
# the same home everywhere.
LINK_FILES = {
    '.sci': '.sci/runtime/checkout.json',
    '.agentsci': '.agentscientist/runtime/checkout.json',
}


def checkout_link(root):
    """Return the link that makes `root` serve its managed home, with that home."""
    for home_name, relative in LINK_FILES.items():
        path = Path.home() / relative
        if not path.exists() and not path.is_symlink():
            continue
        if any(part.is_symlink() for part in (path, path.parent, path.parent.parent)):
            raise ValueError('The checkout link cannot use symbolic links.')
        link = json.loads(path.read_text(encoding='utf-8'))
        if link.get('checkout') != str(root):
            continue
        if link.get('surface') not in {'cli', 'web', 'desktop'}:
            raise ValueError('The Agent Scientist checkout link has an unknown surface.')
        return {**link, 'home': str(Path.home() / home_name)}
    return None


def uses_installed_state(link, state_set, runtime, selected):
    """Route a retired local state-set spelling to the installed profile store."""
    aliases = link.get('installed_state_aliases', []) if link else []
    return bool(
        isinstance(aliases, list) and state_set is not None and state_set in aliases
        and runtime in (None, selected)
    )


def fingerprint(root, inputs):
    digest = hashlib.sha256()
    for name in inputs:
        path = root / name
        paths = [path]
        if path.is_dir():
            paths = []
            for folder, dirs, files in os.walk(path):
                dirs[:] = sorted(d for d in dirs if d not in IGNORED_DIRS
                                 or d == 'dist' and name == 'science')
                paths.extend(Path(folder) / f for f in sorted(files)
                             if not f.startswith('.env') and not f.endswith(('.pyc', '.tsbuildinfo')))
        for file in paths:
            digest.update(file.relative_to(root).as_posix().encode() + b'\0')
            digest.update(hashlib.sha256(file.read_bytes()).digest() if file.is_file() else b'missing')
    return digest.hexdigest()


@contextmanager
def locked(path):
    with path.open('a+b') as lock:
        if os.name == 'nt':
            import msvcrt
            if not lock.tell():
                lock.write(b'\0')
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def write_receipt(path, data):
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        json.dump(data, stream)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def refresh(root, version, *, web=False):
    """Refresh owned code once for both launchers and rebuild the dashboard when opened."""
    base = root.parent
    build = base / 'builds' / version
    scripts = root / 'distribution/scripts'
    state = Path.home() / '.agentscientist/runtime'
    receipt = state / f'{version}-refresh.json'

    def run(script, *arguments):
        subprocess.run([sys.executable, str(scripts / script), *arguments], cwd=root, check=True)

    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    with locked(state / f'{version}-refresh.lock'):
        previous = json.loads(receipt.read_text(encoding='utf-8')) if receipt.is_file() else {}
        current = {}
        core_inputs = ('distribution/upstream.lock.yaml', 'distribution/patches')
        edge_inputs = ('science', 'distribution/skills', 'distribution/scripts/sync_edges.py',
                       'distribution/scripts/skill_overlays.py', 'pyproject.toml')
        current['core'] = fingerprint(root, core_inputs)
        current['edges'] = fingerprint(root, edge_inputs)

        if not (build / '.sci-build.json').is_file():
            run('build.py', version)
        elif current['core'] != previous.get('core'):
            lock = json.loads((root / core_inputs[0]).read_text(encoding='utf-8'))
            assembled = json.loads((build / '.sci-build.json').read_text(encoding='utf-8'))
            if assembled['commit'] != lock['versions'][version]['commit']:
                raise ValueError('The Hermes pin changed. Reassemble the development build for the new pin.')
            run('patches.py', version)
        if current['edges'] != previous.get('edges') or not (build / 'science_layer/entry.py').is_file():
            run('sync_edges.py', version)
            if fingerprint(root, edge_inputs) != current['edges']:
                raise ValueError('Source files changed during refresh. Retry the launch.')

        if current != previous:
            write_receipt(receipt, current)
        generation = hashlib.sha256(f"{current['core']}:{current['edges']}".encode()).hexdigest()
        marker = build / '.sci-runtime-generation.json'
        expected = {'generation': generation}
        if not marker.is_file() or json.loads(marker.read_text(encoding='utf-8')) != expected:
            write_receipt(marker, expected)
    if web:
        web_receipt = state / f'{version}-web.json'
        with locked(state / f'{version}-web.lock'):
            web_inputs = ('ui/web', 'ui/assets', 'ui/apps/shared', 'ui/scripts/build',
                          'ui/package.json', 'ui/pnpm-lock.yaml', 'ui/pnpm-workspace.yaml')
            web_hash = fingerprint(root, web_inputs)
            saved = json.loads(web_receipt.read_text(encoding='utf-8')) if web_receipt.is_file() else None
            if web_hash != saved or not (build / 'sci-web-dist/index.html').is_file():
                run('ui.py', 'build', '--runtime', version)
                write_receipt(web_receipt, web_hash)
    return generation
