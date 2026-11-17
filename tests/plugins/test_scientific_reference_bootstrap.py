"""Fresh/failed bootstrap publishes clean references and preserves other checkouts."""
from pathlib import Path
import importlib.util
import subprocess

import pytest

from plugins.boltzmann.host import prototype_root


def bootstrap():
    path = prototype_root()/'distribution/distribution/scripts/bootstrap.py'
    spec = importlib.util.spec_from_file_location('distribution_reference_bootstrap', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fixture_repository(root):
    repo = root/'approved-upstream'
    repo.mkdir()
    subprocess.run(['git', 'init', str(repo)], check=True, capture_output=True)
    (repo/'README.md').write_text('Approved upstream fixture\n')
    subprocess.run(['git', '-C', str(repo), 'add', 'README.md'], check=True)
    subprocess.run(['git', '-C', str(repo), '-c', 'user.name=SCI fixture', '-c', 'user.email=fixture@example.test',
                    'commit', '-m', 'Pinned fixture'], check=True, capture_output=True)
    subprocess.run(['git', '-C', str(repo), 'tag', 'v1.0.0'], check=True)
    commit = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True).strip()
    return {'repository': str(repo), 'selected': 'candidate',
            'versions': {'candidate': {'release': 'v1.0.0', 'commit': commit}}}


def test_bootstrap_rejects_bad_pin_then_retries_cleanly_without_discarding_existing_files(science_home):
    module = bootstrap()
    lock = fixture_repository(science_home)
    reference = science_home/'reference/hermes'
    bad = {**lock, 'versions': {'candidate': {**lock['versions']['candidate'], 'commit': '0'*40}}}
    with pytest.raises(ValueError, match='locked commit'):
        module.prepare_reference(bad, reference)
    assert not reference.exists()
    assert not list(reference.parent.glob('.sci-reference-*'))
    # Simulate evidence retained after a hard-killed earlier staging attempt.
    interrupted = reference.parent/'.sci-reference-interrupted'
    interrupted.mkdir(); (interrupted/'recovery.txt').write_text('retain failed attempt evidence')
    module.prepare_reference(lock, reference)
    assert module.git(reference, 'rev-parse', 'HEAD') == lock['versions']['candidate']['commit']
    assert module.git(reference, 'status', '--porcelain') == ''
    assert module.git(reference, 'remote', 'get-url', '--push', 'origin') == 'DISABLED'
    assert (reference/'README.md').read_text() == 'Approved upstream fixture\n'
    (reference/'local-note').write_text('Do not discard an existing reference file')
    module.prepare_reference(lock, reference)
    assert (reference/'local-note').exists() and (interrupted/'recovery.txt').exists()


def test_exact_commit_snapshot_is_verified_and_failed_fetch_never_publishes(science_home):
    module = bootstrap()
    lock = fixture_repository(science_home)
    commit = lock['versions']['candidate']['commit']
    lock['versions']['candidate'] = {'kind': 'commit', 'release': 'unreleased-fixture', 'commit': commit}
    reference = science_home/'snapshot-reference/hermes'
    bad = {**lock, 'versions': {'candidate': {**lock['versions']['candidate'], 'commit': '0'*40}}}
    with pytest.raises(subprocess.CalledProcessError):
        module.prepare_reference(bad, reference)
    assert not reference.exists()
    module.prepare_reference(lock, reference)
    assert module.git(reference, 'rev-parse', 'HEAD') == commit
    assert module.git(reference, 'remote', 'get-url', '--push', 'origin') == 'DISABLED'
    (reference/'retained-note').write_text('Private local note')
    module.prepare_reference(lock, reference)
    assert (reference/'retained-note').read_text() == 'Private local note'


@pytest.mark.platforms('posix')
def test_bootstrap_rejects_links_before_remote_changes(science_home):
    module = bootstrap()
    lock = fixture_repository(science_home)
    protected = science_home/'protected'
    module.prepare_reference(lock, protected)
    subprocess.run(['git', '-C', str(protected), 'remote', 'set-url', '--push', 'origin', 'PRESERVE'], check=True)
    linked = science_home/'linked'
    linked.symlink_to(protected, target_is_directory=True)
    with pytest.raises(ValueError, match='symbolic links'):
        module.prepare_reference(lock, linked)
    assert module.git(protected, 'remote', 'get-url', '--push', 'origin') == 'PRESERVE'
    with pytest.raises(ValueError, match='symbolic links'):
        module.prepare_reference(lock, linked/'nested')
    assert module.git(protected, 'remote', 'get-url', '--push', 'origin') == 'PRESERVE'
    worktree=science_home/'linked-worktree'
    subprocess.run(['git','-C',str(protected),'worktree','add','--detach',str(worktree)],check=True,capture_output=True)
    with pytest.raises(ValueError,match='separate Git directory'):
        module.prepare_reference(lock,worktree)
    assert module.git(protected,'remote','get-url','--push','origin')=='PRESERVE'
