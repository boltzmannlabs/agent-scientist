"""Prepare a clean pinned official reference without touching installed runtimes."""
from pathlib import Path
import json
import os
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def checked_reference(path):
    path = Path(path).absolute()
    if '..' in path.parts:
        raise ValueError('Reference path cannot contain parent traversal.')
    # Check before Git can follow a link or mutate another checkout's remotes.
    if any(part.is_symlink() for part in (path, *path.parents)):
        raise ValueError('Reference directories cannot use symbolic links.')
    return path


def git(reference, *args):
    return subprocess.check_output(['git', '-C', str(reference), *args], text=True).strip()


def _longpaths():
    """Windows' default path limit breaks the upstream documentation trees.

    ``git clone -c`` does NOT persist the setting into the new repository, so
    every file-creating git call below carries it explicitly as well."""
    return ['-c', 'core.longpaths=true']


def verify_pins(lock, reference, *, shallow=False):
    for pin in lock['versions'].values():
        if pin.get('kind', 'release') == 'commit':
            subprocess.run(['git', '-C', str(reference), *_longpaths(), 'fetch', *(['--depth=1'] if shallow else []),
                            'origin', pin['commit']], check=True)
            resolved = git(reference, 'rev-parse', 'FETCH_HEAD^{commit}')
            if resolved != pin['commit']:
                raise ValueError('Fetched source does not match the locked commit; reference publication refused.')
            continue
        subprocess.run(['git', '-C', str(reference), *_longpaths(), 'fetch', *(['--depth=1'] if shallow else []),
                        'origin', 'tag', pin['release']], check=True)
        resolved = git(reference, 'rev-parse', pin['release']+'^{commit}')
        if resolved != pin['commit']:
            raise ValueError('Release tag does not match the locked commit; reference publication refused.')


def prepare_reference(lock, reference):
    """Publish only a complete clone. Failed attempts never create the final path.

    Existing references are never checked out/reset: local files are preserved.
    Interrupted staging directories can be retained after a hard process kill;
    retries use a new staging directory rather than trust or erase the old one.
    """
    reference = checked_reference(reference)
    versions = lock.get('versions', {})
    selected = lock.get('selected')
    if selected not in versions or not versions or not lock.get('repository'):
        raise ValueError('Select an approved upstream pin before bootstrap.')
    for pin in versions.values():
        kind = pin.get('kind', 'release')
        if (not re.fullmatch(r'[0-9a-f]{40}', str(pin.get('commit', '')))
                or kind not in {'release', 'commit'}
                or (kind == 'release' and not str(pin.get('release', '')).startswith('v'))
                or (kind == 'commit' and not str(pin.get('release', '')).startswith('unreleased-'))):
            raise ValueError('Upstream pins require a release tag or explicit unreleased commit kind and an exact 40-character commit.')
    if reference.exists():
        if not (reference/'.git').is_dir() or (reference/'.git').is_symlink():
            raise ValueError('Reference must own a separate Git directory; linked worktrees are not modified.')
        if git(reference, 'remote', 'get-url', 'origin') != lock['repository']:
            raise ValueError('Reference origin differs from the approved lock; nothing changed.')
        subprocess.run(['git', '-C', str(reference), 'remote', 'set-url', '--push', 'origin', 'DISABLED'], check=True)
        # Deep upstream doc trees exceed Windows' default path limit; make sure a reference
        # cloned by an older installer can still check out new pins on such hosts, and keep
        # its line endings patch-compatible.
        subprocess.run(['git', '-C', str(reference), 'config', 'core.longpaths', 'true'], check=True)
        subprocess.run(['git', '-C', str(reference), 'config', 'core.autocrlf', 'false'], check=True)
        subprocess.run(['git', '-C', str(reference), 'config', 'core.eol', 'lf'], check=True)
        verify_pins(lock, reference)
        return reference
    reference.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.sci-reference-', dir=reference.parent) as staging:
        clone = Path(staging)/'hermes'
        if versions[selected].get('kind', 'release') == 'commit':
            subprocess.run(['git', 'init', str(clone)], check=True)
            subprocess.run(['git', '-C', str(clone), 'remote', 'add', 'origin', lock['repository']], check=True)
        else:
            subprocess.run(['git', *_longpaths(), 'clone', '--filter=blob:none',
                            '--no-checkout', '--depth=1',
                            '--branch', versions[selected]['release'],
                            lock['repository'], str(clone)], check=True)
        subprocess.run(['git', '-C', str(clone), 'remote', 'set-url', '--push', 'origin', 'DISABLED'], check=True)
        # LF line endings in the reference worktree: Windows' default autocrlf would check
        # the source out with CRLF and every patch would fail its context match.
        subprocess.run(['git', '-C', str(clone), 'config', 'core.longpaths', 'true'], check=True)
        subprocess.run(['git', '-C', str(clone), 'config', 'core.autocrlf', 'false'], check=True)
        subprocess.run(['git', '-C', str(clone), 'config', 'core.eol', 'lf'], check=True)
        verify_pins(lock, clone, shallow=True)
        subprocess.run(['git', '-C', str(clone), *_longpaths(), 'checkout', '--detach', versions[selected]['commit']], check=True)
        if git(clone, 'status', '--porcelain'):
            raise ValueError('New upstream reference is not clean; publication refused.')
        if reference.exists():
            raise ValueError('A reference appeared during bootstrap; keep it and retry verification.')
        clone.rename(reference)
    return reference


def default_reference() -> Path:
    override = os.environ.get('SCI_UPSTREAM_REFERENCE', '').strip()
    return Path(override) if override else ROOT.parent / 'upstream/hermes'


def main():
    lock = json.loads((ROOT/'distribution/upstream.lock.yaml').read_text())
    prepare_reference(lock, default_reference())
    print('Pinned official reference available; pushes disabled. No global installation was changed.')


if __name__ == '__main__':
    main()
