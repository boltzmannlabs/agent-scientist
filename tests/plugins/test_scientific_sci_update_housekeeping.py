"""Release housekeeping of the managed installer and of the updater's source cache."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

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
                        ('reset', '--hard', 'FETCH_HEAD'), ('clean', '-fdx'), ('rev-parse', '--short', 'HEAD')]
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


def test_failed_build_step_keeps_log_and_removes_half_built_release(tmp_path, monkeypatch):
    module = _load('install_sci')
    monkeypatch.setattr(module, 'terminate_descendants', lambda **kwargs: None)
    monkeypatch.setattr(module, 'stage_source', lambda dest: (dest / 'staged.txt').write_text('ok', encoding='utf-8'))
    monkeypatch.setattr(
        module,
        'release_steps',
        lambda release, version, surface: [
            ('runtime-candidate', [sys.executable, '-c', 'import sys; print("cause: simulated build failure"); sys.exit(1)']),
        ],
    )
    home = tmp_path / '.sci'
    bin_dir = tmp_path / 'bin'
    with pytest.raises(RuntimeError, match='runtime-candidate failed'):
        module.install_sci(home, (bin_dir,), 'cli')

    kept = home / 'runtime/last-failed-installation'
    assert (kept / 'runtime-candidate.log').is_file()
    assert 'cause: simulated build failure' in (kept / 'runtime-candidate.log').read_text(encoding='utf-8')
    assert (kept / 'install.json').is_file()
    releases = home / 'runtime/releases'
    assert releases.is_dir() and list(releases.iterdir()) == []


def test_url_preserves_saved_commit_unless_source_changes(tmp_path, monkeypatch):
    module = _load('update_managed')
    monkeypatch.setattr(module, 'HOME', _update_home(tmp_path))
    monkeypatch.setattr(module, 'RECORD', tmp_path / 'update-source.json')
    url = 'https://example.invalid/sci.git'
    module.save_record(url, 'main', '0123456')

    builds = []
    monkeypatch.setattr(module, 'ensure_source', lambda u, b: '0123456')
    monkeypatch.setattr(module, 'install', lambda non_interactive: builds.append(non_interactive) or 0)

    # Same URL (even with trailing slash) keeps the saved commit and skips rebuilding.
    assert module.main(['--yes', '--url', url + '/']) == 0
    assert builds == []
    assert json.loads(module.RECORD.read_text(encoding='utf-8'))['commit'] == '0123456'

    # --pull-only with a different URL must not wipe the currently installed commit.
    other = 'https://example.invalid/other.git'
    assert module.main(['--yes', '--url', other, '--pull-only']) == 0
    assert builds == []
    assert json.loads(module.RECORD.read_text(encoding='utf-8')) == {
        'url': other, 'branch': 'main', 'commit': '0123456',
    }

    # Changing URL without --pull-only clears the saved commit so the new source builds.
    module.save_record(url, 'main', '0123456')
    monkeypatch.setattr(module, 'install', lambda non_interactive: builds.append(non_interactive) or 1)
    assert module.main(['--yes', '--url', other]) == 1
    assert len(builds) == 1
    assert 'commit' not in json.loads(module.RECORD.read_text(encoding='utf-8'))

    # Changing branch with --url also clears the saved commit.
    module.save_record(url, 'main', '0123456')
    assert module.main(['--yes', '--url', url, '--branch', 'release']) == 1
    assert len(builds) == 2
    assert 'commit' not in json.loads(module.RECORD.read_text(encoding='utf-8'))


def test_update_install_preserves_surface_from_current_pointer(tmp_path, monkeypatch):
    module = _load('update_managed')
    home = _update_home(tmp_path)
    source = tmp_path / 'source'
    installer = source / 'distribution' / 'scripts' / 'install_sci.py'
    installer.parent.mkdir(parents=True)
    installer.write_text('# stub\n', encoding='utf-8')
    monkeypatch.setattr(module, 'HOME', home)
    monkeypatch.setattr(module, 'SOURCE', source)

    calls = []
    monkeypatch.setattr(subprocess, 'run', lambda argv, **kwargs: calls.append(list(argv)) or SimpleNamespace(returncode=0))

    pointer = home / 'runtime' / 'current.json'
    pointer.parent.mkdir(parents=True)
    for surface in ('cli', 'desktop', 'web'):
        pointer.write_text(json.dumps({'release': 'r1', 'surface': surface}), encoding='utf-8')
        assert module.install(non_interactive=True) == 0
        assert calls[-1] == [sys.executable, str(installer), '--non-interactive', '--surface', surface]

    # Invalid or missing surface omits --surface so install_sci uses its default.
    pointer.write_text(json.dumps({'release': 'r1', 'surface': 'invalid'}), encoding='utf-8')
    assert module.install(non_interactive=False) == 0
    assert calls[-1] == [sys.executable, str(installer), '--non-interactive']

    pointer.unlink()
    assert module.install(non_interactive=True) == 0
    assert calls[-1] == [sys.executable, str(installer), '--non-interactive']


def test_release_in_use_without_proc_handles_missing_psutil_and_fake_psutil(tmp_path, monkeypatch):
    module = _load('install_sci')
    release = tmp_path / 'runtime' / 'releases' / 'Rel-1'
    release.mkdir(parents=True)
    orig_isdir = os.path.isdir
    monkeypatch.setattr(module.os.path, 'isdir', lambda p: False if p == '/proc' else orig_isdir(p))

    # When psutil is unavailable, Windows is conservative (True) and non-Windows returns False.
    monkeypatch.setitem(sys.modules, 'psutil', None)
    monkeypatch.setattr(module.os, 'name', 'nt')
    assert module._release_in_use(release) is True
    monkeypatch.setattr(module.os, 'name', 'posix')
    assert module._release_in_use(release) is False

    # With fake psutil, exe/cwd/cmdline are checked (case-insensitively on Windows).
    class _FakeProc:
        def __init__(self, *, exe='', cwd='', cmdline=()):
            self._exe, self._cwd, self._cmdline = exe, cwd, cmdline

        def exe(self):
            return self._exe

        def cwd(self):
            return self._cwd

        def cmdline(self):
            return list(self._cmdline)

    class _FakePsutilError(Exception):
        pass

    procs = []
    fake_psutil = SimpleNamespace(Error=_FakePsutilError, process_iter=lambda: iter(procs))
    monkeypatch.setitem(sys.modules, 'psutil', fake_psutil)
    monkeypatch.setattr(module.os, 'name', 'nt')

    procs[:] = [_FakeProc(exe=str(tmp_path / 'other/python.exe'), cwd=str(tmp_path), cmdline=['python', '-V'])]
    assert module._release_in_use(release) is False

    procs[:] = [_FakeProc(exe=str(release).upper() + os.sep + 'python.exe')]
    assert module._release_in_use(release) is True

    procs[:] = [_FakeProc(cwd=str(release).lower() + os.sep + 'workspace')]
    assert module._release_in_use(release) is True

    procs[:] = [_FakeProc(cmdline=['python', str(release).upper() + os.sep + 'launch.py'])]
    assert module._release_in_use(release) is True


def test_ensure_source_recovers_from_interrupted_clone_without_git(tmp_path, monkeypatch):
    module = _load('update_managed')
    source = tmp_path / 'source'
    (source / 'partial').mkdir(parents=True)
    (source / 'partial' / 'leftover.txt').write_text('interrupted', encoding='utf-8')
    monkeypatch.setattr(module, 'SOURCE', source)

    clones = []
    def fake_run(argv, **kwargs):
        assert not source.exists(), 'interrupted clone directory must be removed before git clone'
        clones.append(list(argv))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(subprocess, 'run', fake_run)
    monkeypatch.setattr(module, 'git', lambda src, *args: SimpleNamespace(returncode=0, stdout='abc1234\n', stderr=''))

    assert module.ensure_source('https://example.invalid/sci.git', 'main') == 'abc1234'
    assert len(clones) == 1


def test_installed_commit_matches_short_and_long_prefixes(tmp_path, monkeypatch, capsys):
    module = _load('update_managed')
    monkeypatch.setattr(module, 'HOME', _update_home(tmp_path))
    monkeypatch.setattr(module, 'RECORD', tmp_path / 'update-source.json')
    monkeypatch.setattr(module, 'install', lambda non_interactive: (_ for _ in ()).throw(AssertionError('built')))

    # Recorded short commit matches longer pulled commit.
    module.save_record('https://example.invalid/sci.git', 'main', '0123456')
    monkeypatch.setattr(module, 'ensure_source', lambda url, branch: '0123456789ab')
    assert module.main(['--yes']) == 0
    assert 'nothing to update' in capsys.readouterr().out

    # Recorded longer commit matches shorter pulled commit.
    module.save_record('https://example.invalid/sci.git', 'main', '0123456789ab')
    monkeypatch.setattr(module, 'ensure_source', lambda url, branch: '0123456')
    assert module.main(['--yes']) == 0
    assert 'nothing to update' in capsys.readouterr().out


def test_trim_release_build_artifacts_removes_build_only_trees_and_keeps_runtime(tmp_path):
    module = _load('install_sci')
    release = tmp_path / 'runtime' / 'releases' / 'rel1'
    for rel in (
        'distribution/ui/node_modules/pkg/index.js',
        'distribution/ui/web/node_modules/pkg/index.js',
        'distribution/ui/apps/shared/node_modules/pkg/index.js',
        'distribution/ui/apps/ui/node_modules/pkg/index.js',
        'upstream/hermes/.git/HEAD',
        'cache/python/wheel.whl',
        'builds/candidate/sci-web-dist/index.html',
        'environments/candidate/bin/python',
        'distribution/distribution/scripts/launch.py',
        'evidence/installation/install.json',
    ):
        target = release / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('ok', encoding='utf-8')

    removed = module.trim_release_build_artifacts(release)
    assert 'distribution/ui/node_modules' in removed
    assert 'upstream' in removed
    assert 'cache' in removed
    assert not (release / 'distribution/ui/node_modules').exists()
    assert not (release / 'distribution/ui/web/node_modules').exists()
    assert not (release / 'upstream').exists()
    assert not (release / 'cache').exists()
    # Runtime trees remain intact.
    assert (release / 'builds/candidate/sci-web-dist/index.html').is_file()
    assert (release / 'environments/candidate/bin/python').is_file()
    assert (release / 'distribution/distribution/scripts/launch.py').is_file()
    assert (release / 'evidence/installation/install.json').is_file()


def test_build_release_sets_shared_upstream_reference_and_trims_artifacts(tmp_path, monkeypatch):
    module = _load('install_sci')
    home = tmp_path / '.sci'
    home.mkdir()
    observed = {}

    monkeypatch.setattr(module, 'stage_source', lambda dest: (dest / 'staged.txt').write_text('ok', encoding='utf-8'))
    monkeypatch.setattr(module, 'release_steps', lambda release, version, surface: [('stub', [])])

    def fake_install(steps, evidence_dir, *, verbose=False):
        observed['env_ref'] = os.environ.get('SCI_UPSTREAM_REFERENCE')
        rel = evidence_dir.parents[1]
        (rel / 'distribution/ui/node_modules/a').mkdir(parents=True)
        (rel / 'distribution/ui/node_modules/a/index.js').write_text('js', encoding='utf-8')
        (rel / 'builds/candidate/sci-web-dist').mkdir(parents=True)
        (rel / 'builds/candidate/sci-web-dist/index.html').write_text('<html/>', encoding='utf-8')
        return evidence_dir / 'install.json'

    monkeypatch.setattr(module, 'install', fake_install)
    monkeypatch.delenv('SCI_UPSTREAM_REFERENCE', raising=False)

    release, _, _ = module.build_release(home, 'web')
    assert observed['env_ref'] == str(home / 'cache' / 'upstream' / 'hermes')
    assert 'SCI_UPSTREAM_REFERENCE' not in os.environ
    assert not (release / 'distribution/ui/node_modules').exists()
    assert (release / 'builds/candidate/sci-web-dist/index.html').is_file()


def test_install_prunes_previous_release_by_default_and_honors_keep_previous(tmp_path, monkeypatch):
    module = _load('install_sci')
    home = tmp_path / '.sci'
    bin_dir = tmp_path / 'bin'
    releases = home / 'runtime/releases'
    home.mkdir()
    (home / module.OWNERSHIP_MARKER).write_text(module.OWNERSHIP_TEXT, encoding='utf-8')
    prev_id = 'a' * 32
    _release(releases, prev_id)
    (home / 'runtime/current.json').write_text(json.dumps({'release': prev_id, 'surface': 'web'}), encoding='utf-8')

    monkeypatch.setattr(module, '_release_in_use', lambda path: False)
    monkeypatch.setattr(module, '_windows_post_install_hygiene', lambda *a, **kw: None)

    def fake_build(h, surface, *, verbose=False, release=None):
        release.mkdir(parents=True, exist_ok=True)
        return release, 'candidate', release / 'evidence/installation/install.json'

    def fake_publish(h, plan, rel, ver, surf, *, fresh_home):
        (rel / module.RELEASE_MARKER).write_text(json.dumps({'runtime': ver, 'surface': surf}), encoding='utf-8')
        (h / 'runtime/current.json').write_text(json.dumps({'release': rel.name, 'surface': surf}), encoding='utf-8')

    monkeypatch.setattr(module, 'build_release', fake_build)
    monkeypatch.setattr(module, 'publish_release', fake_publish)

    # Default (keep_previous=False): previous release is pruned immediately so storage does not double.
    res1 = module.install_sci(home, (bin_dir,), 'web')
    assert not (releases / prev_id).exists()
    assert (releases / res1.release.name).is_dir()

    # With keep_previous=True: previous release is retained for rollback.
    res2 = module.install_sci(home, (bin_dir,), 'web', keep_previous=True)
    assert (releases / res1.release.name).is_dir()
    assert (releases / res2.release.name).is_dir()

    # Running process protection: previous release is kept even with keep_previous=False if in use.
    monkeypatch.setattr(module, '_release_in_use', lambda path: path.name == res2.release.name)
    res3 = module.install_sci(home, (bin_dir,), 'web', keep_previous=False)
    assert not (releases / res1.release.name).exists()
    assert (releases / res2.release.name).is_dir()
    assert (releases / res3.release.name).is_dir()


def test_update_clean_and_noop_sweep_remove_previously_locked_releases(tmp_path, monkeypatch, capsys):
    upd = _load('update_managed')
    inst = _load('install_sci')
    home = _update_home(tmp_path)
    releases = home / 'runtime/releases'
    old_id, cur_id = '1' * 32, '2' * 32
    _release(releases, old_id)
    _release(releases, cur_id)
    (home / 'runtime/current.json').write_text(json.dumps({'release': cur_id, 'surface': 'web'}), encoding='utf-8')

    monkeypatch.setattr(upd, 'HOME', home)
    monkeypatch.setattr(upd, 'RECORD', home / 'update-source.json')
    monkeypatch.setattr(upd, 'sweep_old_releases', lambda: inst.sweep_superseded_releases(home, in_use=lambda p: False))

    # --clean removes superseded old release without rebuilding.
    assert upd.main(['--clean']) == 0
    assert not (releases / old_id).exists()
    assert (releases / cur_id).is_dir()
    assert f'Removed superseded release {old_id}.' in capsys.readouterr().out

    # No-op `sci update` also sweeps any leftover unlocked release automatically.
    _release(releases, old_id)
    upd.save_record('https://example.invalid/sci.git', 'main', 'abc1234')
    monkeypatch.setattr(upd, 'ensure_source', lambda u, b: 'abc1234')
    monkeypatch.setattr(upd, 'install', lambda non_interactive: (_ for _ in ()).throw(AssertionError('should not build')))
    assert upd.main(['--yes']) == 0
    assert not (releases / old_id).exists()
    assert (releases / cur_id).is_dir()
    out = capsys.readouterr().out
    assert f'Removed superseded release {old_id}.' in out
    assert 'nothing to update' in out

    # Fail-closed: missing current.json removes nothing.
    _release(releases, old_id)
    (home / 'runtime/current.json').unlink()
    assert inst.sweep_superseded_releases(home, in_use=lambda p: False) == ([], [], [])
    assert (releases / old_id).is_dir()


def test_bootstrap_default_reference_honors_env_override(tmp_path, monkeypatch):
    boot = _load('bootstrap')
    custom = tmp_path / 'shared-hermes'
    monkeypatch.setenv('SCI_UPSTREAM_REFERENCE', str(custom))
    assert boot.default_reference() == custom
    monkeypatch.delenv('SCI_UPSTREAM_REFERENCE', raising=False)
    assert boot.default_reference() == boot.ROOT.parent / 'upstream/hermes'


def test_update_install_forwards_keep_previous_flag(tmp_path, monkeypatch):
    module = _load('update_managed')
    home = _update_home(tmp_path)
    source = tmp_path / 'source'
    installer = source / 'distribution' / 'scripts' / 'install_sci.py'
    installer.parent.mkdir(parents=True)
    installer.write_text('# stub\n', encoding='utf-8')
    monkeypatch.setattr(module, 'HOME', home)
    monkeypatch.setattr(module, 'SOURCE', source)
    pointer = home / 'runtime' / 'current.json'
    pointer.parent.mkdir(parents=True)
    pointer.write_text(json.dumps({'release': 'r1', 'surface': 'web'}), encoding='utf-8')

    calls = []
    monkeypatch.setattr(subprocess, 'run', lambda argv, **kwargs: calls.append(list(argv)) or SimpleNamespace(returncode=0))

    assert module.install(non_interactive=True, keep_previous=True) == 0
    assert calls[-1] == [sys.executable, str(installer), '--non-interactive', '--surface', 'web', '--keep-previous']
    assert module.install(non_interactive=True, keep_previous=False) == 0
    assert calls[-1] == [sys.executable, str(installer), '--non-interactive', '--surface', 'web']
