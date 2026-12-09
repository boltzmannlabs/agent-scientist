"""Release housekeeping of the managed installer and of the updater's source cache."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

def _source_root() -> Path:
    override = os.environ.get('SCI_SOURCE_CHECKOUT')
    if override:
        return Path(override)
    for candidate in Path(__file__).resolve().parents:
        if (candidate / 'distribution/scripts/install_sci.py').is_file():
            return candidate
    raise RuntimeError('Agent Scientist checkout not found above this test file')


ROOT = _source_root()
SCRIPTS_DIR = ROOT / 'distribution/scripts'


def _load(name):
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    module_name = f'{name}_housekeeping_fixture'
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS_DIR / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module  # dataclasses resolve their module through sys.modules
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(module_name, None)
    return module


def _release(releases: Path, name: str, *, published: bool = True, age: float = 0) -> Path:
    path = releases / name
    path.mkdir(parents=True)
    (path / 'payload.bin').write_bytes(b'release')
    if published:
        (path / '.sci-release.json').write_text('{"runtime": "candidate", "surface": "web"}', encoding='utf-8')
    if age:
        moment = time.time() - age
        os.utime(path, (moment, moment))
    return path


def test_failed_build_log_outlives_its_release(tmp_path):
    module = _load('install_sci')
    home = tmp_path / 'home'
    evidence = home / 'runtime/releases/first/evidence/installation'
    evidence.mkdir(parents=True)
    (evidence / 'runtime-candidate.log').write_text('cause: operation timed out\n', encoding='utf-8')
    (evidence / 'install.json').write_text('{}', encoding='utf-8')
    (evidence / 'verify-cli.log').write_text('done\n', encoding='utf-8')
    kept = module.keep_failure_evidence(home, home / 'runtime/releases/first')
    assert kept == home / 'runtime/last-failed-installation'
    module.legacy_replace.remove_tree(home / 'runtime/releases/first')  # the installer's own cleanup
    assert (kept / 'runtime-candidate.log').read_text(encoding='utf-8') == 'cause: operation timed out\n'
    # The next failure replaces the earlier log instead of mixing the two.
    later = home / 'runtime/releases/second/evidence/installation'
    later.mkdir(parents=True)
    (later / 'runtime-candidate.log').write_text('cause: Failed to download\n', encoding='utf-8')
    assert module.keep_failure_evidence(home, home / 'runtime/releases/second') == kept
    assert sorted(path.name for path in kept.iterdir()) == ['runtime-candidate.log']
    assert (kept / 'runtime-candidate.log').read_text(encoding='utf-8') == 'cause: Failed to download\n'
    assert module.keep_failure_evidence(home, home / 'runtime/releases/never-built') is None


def test_selected_release_is_read_from_the_pointer(tmp_path):
    module = _load('install_sci')
    pointer = tmp_path / 'runtime/current.json'
    assert module.selected_release(tmp_path) is None
    pointer.parent.mkdir(parents=True)
    pointer.write_text(json.dumps({'release': 'abc', 'surface': 'web'}), encoding='utf-8')
    assert module.selected_release(tmp_path) == 'abc'
    pointer.write_text('not json', encoding='utf-8')
    assert module.selected_release(tmp_path) is None
    elsewhere = tmp_path / 'elsewhere.json'
    elsewhere.write_text(json.dumps({'release': 'abc'}), encoding='utf-8')
    pointer.unlink()
    pointer.symlink_to(elsewhere)
    assert module.selected_release(tmp_path) is None  # a pointer nobody may have swapped in


def test_update_removes_superseded_releases_and_keeps_the_previous_one(tmp_path, monkeypatch):
    module = _load('install_sci')
    monkeypatch.setattr(module, '_release_in_use', lambda path: False)
    releases = tmp_path / 'runtime/releases'
    for name in ('old1', 'old2', 'previous', 'current'):
        _release(releases, name)
    _release(releases, 'crashed', published=False, age=2 * 3600)  # a build that never cleaned up
    _release(releases, 'building', published=False)  # another install may be in it right now
    outside = tmp_path / 'outside'
    outside.mkdir()
    (releases / 'link').symlink_to(outside, target_is_directory=True)
    (releases / 'notes.txt').write_text('not a release', encoding='utf-8')
    removed, kept, not_removed = module.prune_releases(tmp_path, {'current', 'previous'})
    assert sorted(removed) == ['crashed', 'old1', 'old2']
    assert kept == ['building'] and not_removed == []
    for name in ('previous', 'current', 'building'):
        assert (releases / name / 'payload.bin').is_file()
    assert (releases / 'link').is_symlink() and outside.is_dir() and (releases / 'notes.txt').is_file()


def test_release_a_running_process_uses_is_kept(tmp_path, monkeypatch):
    module = _load('install_sci')
    monkeypatch.setattr(module, '_release_in_use', lambda path: path.name == 'old1')
    releases = tmp_path / 'runtime/releases'
    for name in ('old1', 'old2', 'previous', 'current'):
        _release(releases, name)
    removed, kept, not_removed = module.prune_releases(tmp_path, {'current', 'previous'})
    assert removed == ['old2'] and kept == ['old1'] and not_removed == []


def test_update_cache_tracks_the_branch_tip_without_merging(tmp_path, monkeypatch):
    module = _load('update_managed')
    monkeypatch.setattr(module, 'SOURCE', tmp_path / 'source')
    commands = []
    url = 'https://example.invalid/sci.git'
    monkeypatch.setattr(module, 'git', lambda source, *args: commands.append(args) or
                        SimpleNamespace(returncode=0, stdout=(url + '\n') if args[:2] == ('remote', 'get-url') else 'abc1234\n',
                                        stderr=''))
    (tmp_path / 'source/.git').mkdir(parents=True)
    assert module.ensure_source(url, 'main') == 'abc1234'
    assert commands == [('remote', 'get-url', 'origin'), ('fetch', '--depth', '1', 'origin', 'main'),
                        ('reset', '--hard', 'FETCH_HEAD'), ('rev-parse', '--short', 'HEAD')]
    # A fresh clone is already at the branch tip: nothing to fetch or reset.
    commands.clear()
    monkeypatch.setattr(module, 'SOURCE', tmp_path / 'fresh')
    clones = []
    monkeypatch.setattr(subprocess, 'run', lambda argv, **kwargs: clones.append(list(argv)))
    assert module.ensure_source('https://example.invalid/sci.git', 'main') == 'abc1234'
    assert commands == [('rev-parse', '--short', 'HEAD')] and len(clones) == 1


def test_failed_update_says_what_is_kept(tmp_path, monkeypatch, capsys):
    module = _load('update_managed')
    monkeypatch.setattr(module, 'HOME', tmp_path)
    monkeypatch.setattr(module, 'RECORD', tmp_path / 'update-source.json')
    (tmp_path / '.sci-install').write_text('managed', encoding='utf-8')
    module.save_record('https://example.invalid/sci.git', 'main')
    monkeypatch.setattr(module, 'ensure_source', lambda url, branch: 'abc1234')
    monkeypatch.setattr(module, 'install', lambda non_interactive: 1)
    assert module.main(['--yes']) == 1
    out = capsys.readouterr().out
    assert 'previous release is still in use' in out
    assert 'Packages already downloaded are kept' in out


def _update_home(tmp_path):
    """A managed home whose updater has already installed one release."""
    home = tmp_path / '.sci'
    home.mkdir()
    (home / '.sci-install').write_text('managed', encoding='utf-8')
    return home


def test_no_change_update_skips_the_build(tmp_path, monkeypatch, capsys):
    # `sci update` on a main that has not moved since the last successful update
    # must not spend ten minutes rebuilding an identical release.
    module = _load('update_managed')
    monkeypatch.setattr(module, 'HOME', _update_home(tmp_path))
    monkeypatch.setattr(module, 'RECORD', tmp_path / 'update-source.json')
    module.save_record('https://example.invalid/sci.git', 'main', '0123456')
    monkeypatch.setattr(module, 'ensure_source', lambda url, branch: '0123456')
    monkeypatch.setattr(module, 'install', lambda non_interactive: (_ for _ in ()).throw(AssertionError('built')))
    assert module.main(['--yes']) == 0
    assert 'nothing to update' in capsys.readouterr().out


def test_force_and_a_moved_source_still_build(tmp_path, monkeypatch):
    module = _load('update_managed')
    monkeypatch.setattr(module, 'HOME', _update_home(tmp_path))
    monkeypatch.setattr(module, 'RECORD', tmp_path / 'update-source.json')
    module.save_record('https://example.invalid/sci.git', 'main', '0123456')
    builds = []
    monkeypatch.setattr(module, 'ensure_source', lambda url, branch: '0123456')
    monkeypatch.setattr(module, 'install', lambda non_interactive: builds.append(non_interactive) or 0)
    assert module.main(['--yes', '--force']) == 0  # an explicit request rebuilds at the same commit
    monkeypatch.setattr(module, 'ensure_source', lambda url, branch: 'fedcba9')  # main moved
    assert module.main(['--yes']) == 0
    assert len(builds) == 2
    # Each successful install updates the record, so the next no-change pull skips.
    assert json.loads(module.RECORD.read_text(encoding='utf-8'))['commit'] == 'fedcba9'


def test_a_failed_update_records_no_commit(tmp_path, monkeypatch):
    # The old release is still running after a failure; recording the pulled commit
    # would make the retry skip the build it needs.
    module = _load('update_managed')
    monkeypatch.setattr(module, 'HOME', _update_home(tmp_path))
    monkeypatch.setattr(module, 'RECORD', tmp_path / 'update-source.json')
    module.save_record('https://example.invalid/sci.git', 'main')
    monkeypatch.setattr(module, 'ensure_source', lambda url, branch: 'abc1234')
    monkeypatch.setattr(module, 'install', lambda non_interactive: 1)
    assert module.main(['--yes']) == 1
    assert 'commit' not in json.loads(module.RECORD.read_text(encoding='utf-8'))
