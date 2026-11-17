"""Prepare a clean pinned official reference without touching installed runtimes."""
from pathlib import Path
import json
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


def verify_pins(lock, reference, *, shallow=False):
    for pin in lock['versions'].values():
        subprocess.run(['git', '-C', str(reference), 'fetch', *(['--depth=1'] if shallow else []),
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
    if any(not re.fullmatch(r'[0-9a-f]{40}', str(pin.get('commit', '')))
           or not str(pin.get('release', '')).startswith('v') for pin in versions.values()):
        raise ValueError('Upstream pins require release tags and exact 40-character commits.')
    if reference.exists():
        if not (reference/'.git').is_dir() or (reference/'.git').is_symlink():
            raise ValueError('Reference must own a separate Git directory; linked worktrees are not modified.')
        if git(reference, 'remote', 'get-url', 'origin') != lock['repository']:
            raise ValueError('Reference origin differs from the approved lock; nothing changed.')
        subprocess.run(['git', '-C', str(reference), 'remote', 'set-url', '--push', 'origin', 'DISABLED'], check=True)
        verify_pins(lock, reference)
        return reference
    reference.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.sci-reference-', dir=reference.parent) as staging:
        clone = Path(staging)/'hermes'
        subprocess.run(['git', 'clone', '--filter=blob:none', '--no-checkout', '--depth=1',
                        '--branch', versions[selected]['release'],
                        lock['repository'], str(clone)], check=True)
        subprocess.run(['git', '-C', str(clone), 'remote', 'set-url', '--push', 'origin', 'DISABLED'], check=True)
        verify_pins(lock, clone, shallow=True)
        subprocess.run(['git', '-C', str(clone), 'checkout', '--detach', versions[selected]['commit']], check=True)
        if git(clone, 'status', '--porcelain'):
            raise ValueError('New upstream reference is not clean; publication refused.')
        if reference.exists():
            raise ValueError('A reference appeared during bootstrap; keep it and retry verification.')
        clone.rename(reference)
    return reference


def main():
    lock = json.loads((ROOT/'distribution/upstream.lock.yaml').read_text())
    prepare_reference(lock, ROOT.parent/'upstream/hermes')
    print('Pinned official reference available; pushes disabled. No global installation was changed.')


if __name__ == '__main__':
    main()
