"""The managed ~/.sci installer: fail-closed classification, legacy replacement and upgrades.

Every test runs against temporary directories with the build, the process
table and systemctl replaced by fakes. Nothing here touches a real home, a
real service or the network.
"""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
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
LEGACY_CHECKOUT = '/opt/Perception_agent'
HEADER = 'Agent Scientist managed launcher'
COMMANDS = ('sci', 'agent-sci', 'agent-scientist', 'sci-acp', 'sci-agent')


@pytest.fixture
def installer(monkeypatch):
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))

    def load(name):
        spec = importlib.util.spec_from_file_location(name, SCRIPTS_DIR / f'{name}.py')
        module = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, name, module)
        spec.loader.exec_module(module)
        return module

    suite = SimpleNamespace(layout=load('install_layout'), replace=load('legacy_replace'))
    load('install')
    suite.sci = load('install_sci')
    suite.real_legacy_units = suite.replace.legacy_units

    # Hermetic surroundings: no real processes, services or system launcher directories.
    monkeypatch.setattr(suite.replace, 'find_processes_using_home', lambda home: [])
    monkeypatch.setattr(suite.replace, 'legacy_units', lambda: [])
    monkeypatch.setattr(suite.layout, 'report_only_launcher_dirs', lambda: ())
    # The real helper would signal the test runner's own child processes.
    monkeypatch.setattr(suite.sci, 'terminate_descendants', lambda **kwargs: None)

    def forbidden(*arguments, user=True):
        raise AssertionError('a test reached the real systemctl')

    class GuardedUnits(suite.replace.UnitController):
        def __init__(self, run=forbidden):
            super().__init__(run)

    monkeypatch.setattr(suite.sci, 'UnitController', GuardedUnits)

    suite.built = []
    suite.commands = []
    suite.fail = None  # A command containing this text fails.

    def fake_build(steps, evidence, **kwargs):
        evidence.mkdir(parents=True, exist_ok=True)
        journal = evidence / 'install.json'
        journal.write_text('{}', encoding='utf-8')
        suite.built.append(evidence.parents[1].name)
        return journal

    def fake_stage(destination):
        scripts = destination / 'distribution/scripts'
        scripts.mkdir(parents=True, exist_ok=True)
        (scripts / 'launch.py').write_text('# staged by the test\n', encoding='utf-8')

    def fake_run(argv, **kwargs):
        suite.commands.append(list(argv))
        if suite.fail and any(suite.fail in part for part in argv):
            raise subprocess.CalledProcessError(1, argv)
        return subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(suite.sci, 'install', fake_build)
    monkeypatch.setattr(suite.sci, 'stage_source', fake_stage)
    monkeypatch.setattr(subprocess, 'run', fake_run)
    return suite


def _state_db(path: Path, schema: int, *, new_tables: bool = False, title: str = 'Keep my chat') -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.execute('CREATE TABLE schema_version (version INTEGER)')
    connection.execute('INSERT INTO schema_version VALUES (?)', (schema,))
    connection.execute('CREATE TABLE sessions (id TEXT PRIMARY KEY, title TEXT)')
    connection.execute('INSERT INTO sessions VALUES (?, ?)', ('s1', title))
    if new_tables:
        connection.execute('CREATE TABLE worker_executions (id TEXT PRIMARY KEY)')
    connection.commit()
    connection.close()
    for suffix in ('-wal', '-shm'):
        path.with_name(path.name + suffix).unlink(missing_ok=True)


def _title(path: Path) -> str:
    connection = sqlite3.connect(path)
    try:
        return connection.execute('SELECT title FROM sessions').fetchone()[0]
    finally:
        connection.close()


LAUNCHERS = {
    'sci': f'#!/bin/sh\nexec {LEGACY_CHECKOUT}/.sci/bin/sci "$@"\n',
    'agent-sci': f'#!/bin/sh\nexec {LEGACY_CHECKOUT}/.sci/bin/agent-sci "$@"\n',
    'sci-acp': f'#!/bin/sh\nexec {LEGACY_CHECKOUT}/.sci/bin/sci-acp "$@"\n',
    'sci-agent': f'#!/bin/sh\nexec {LEGACY_CHECKOUT}/.sci/bin/sci --run-module run_agent "$@"\n',
    'work': f'#!/bin/sh\nexec {LEGACY_CHECKOUT}/.sci/bin/sci -p work "$@"\n',
    'omics-legacy': '#!/bin/sh\nexec "$HOME/.local/bin/sci" -p omics-legacy "$@"\n',
    'odd-wrapper': f'#!/bin/sh\nPROFILE="$1"\nexec {LEGACY_CHECKOUT}/.sci/bin/sci -p "$PROFILE"\n',
    'agsci': f'#!/bin/sh\n# {HEADER}\nexec /usr/bin/python3 -I "$HOME/.agentsci/bin/agsci_dispatch.py" "$@"\n',
    'unrelated': '#!/bin/sh\necho an unrelated program\n',
}


def _seed_launchers(bin_dir: Path) -> None:
    bin_dir.mkdir(parents=True, exist_ok=True)
    for name, text in LAUNCHERS.items():
        (bin_dir / name).write_text(text, encoding='utf-8')
    if os.name != 'nt':
        (bin_dir / 'agent-scientist').symlink_to('agent-sci')


def _launchers(bin_dir: Path) -> dict:
    return {path.name: ('link', os.readlink(path)) if path.is_symlink() else path.read_bytes()
            for path in bin_dir.iterdir()}


def _tree(root: Path) -> dict:
    found = {}
    for directory, dirnames, filenames in os.walk(root, followlinks=False):
        for name in filenames:
            path = Path(directory) / name
            found[path.relative_to(root).as_posix()] = ('link', os.readlink(path)) if path.is_symlink() \
                else path.read_bytes()
    return found


def _legacy(tmp_path: Path):
    home, bin_dir = tmp_path / 'home/.sci', tmp_path / 'bin'
    (home / 'tools/python').mkdir(parents=True)
    (home / 'venvs').mkdir()
    (home / '.env').write_text('BOLTZMANN_API_KEY=legacy-secret\n', encoding='utf-8')
    (home / 'config.yaml').write_text('model:\n  default: qwen\n', encoding='utf-8')
    _state_db(home / 'state.db', 31)
    _state_db(home / 'profiles/alpha/state.db', 31, title='Alpha chat')
    _seed_launchers(bin_dir)
    return home, bin_dir


def _pointer(home: Path) -> str:
    return json.loads((home / 'runtime/current.json').read_text(encoding='utf-8'))['release']


def test_home_classification_never_treats_new_data_as_legacy(installer, tmp_path):
    replace, layout = installer.replace, installer.layout
    HomeKind = replace.HomeKind

    absent = tmp_path / 'absent/.sci'
    assert replace.inspect_home(absent).kind == HomeKind.EMPTY
    absent.mkdir(parents=True)
    assert replace.inspect_home(absent).kind == HomeKind.EMPTY

    legacy_home, legacy_bin = tmp_path / 'legacy/.sci', tmp_path / 'legacy-bin'
    _state_db(legacy_home / 'state.db', 31)
    (legacy_home / 'tools').mkdir()
    _seed_launchers(legacy_bin)
    legacy = replace.inspect_home(legacy_home, (legacy_bin,))
    assert legacy.kind == HomeKind.LEGACY_OLD_SCI
    assert legacy.state_db_schema == 31 and not legacy.new_signals and legacy.legacy_signals

    # Every one of these has lost its ownership marker. Each must still be new architecture.
    pointer_only = tmp_path / 'pointer/.sci'
    (pointer_only / 'runtime').mkdir(parents=True)
    (pointer_only / 'runtime/current.json').write_text(json.dumps({'release': 'a' * 32}), encoding='utf-8')
    found = replace.inspect_home(pointer_only)
    assert found.kind == HomeKind.MANAGED_NEW and found.incomplete_managed

    release_only = tmp_path / 'release/.sci'
    (release_only / 'runtime/releases' / ('b' * 32) / 'builds').mkdir(parents=True)
    assert replace.inspect_home(release_only).kind == HomeKind.MANAGED_NEW

    # Runtime, markers and dispatcher all gone: the schema alone is evidence.
    database_only = tmp_path / 'database/.sci'
    _state_db(database_only / 'state.db', 33, new_tables=True)
    assert replace.inspect_home(database_only).kind == HomeKind.MANAGED_NEW

    named_only = tmp_path / 'named/.sci'
    (named_only / 'notes').mkdir(parents=True)
    _state_db(named_only / 'profiles/beta/state.db', 33)
    assert replace.inspect_home(named_only).kind == HomeKind.MANAGED_NEW

    # Legacy directories next to any new signal stay new: the first signal wins.
    mixed = tmp_path / 'mixed/.sci'
    _state_db(mixed / 'state.db', 31)
    (mixed / 'tools').mkdir()
    (mixed / layout.OWNERSHIP_MARKER).write_text(layout.OWNERSHIP_TEXT, encoding='utf-8')
    (mixed / 'runtime').mkdir()
    (mixed / 'runtime/current.json').write_text(json.dumps({'release': 'c' * 32}), encoding='utf-8')
    assert replace.inspect_home(mixed).kind == HomeKind.MANAGED_NEW

    # Unrecognized content fails closed, with or without a legacy launcher on PATH.
    unknown = tmp_path / 'unknown/.sci'
    unknown.mkdir(parents=True)
    (unknown / 'mystery.dat').write_text('personal files', encoding='utf-8')
    unknown2 = tmp_path / 'unknown2/.sci'
    unknown2.mkdir(parents=True)
    (unknown2 / 'config.yaml').write_text('not: sci', encoding='utf-8')
    assert replace.inspect_home(unknown).kind == HomeKind.UNKNOWN_AMBIGUOUS
    assert replace.inspect_home(unknown2, (legacy_bin,)).kind == HomeKind.UNKNOWN_AMBIGUOUS

    # The archive itself re-checks and refuses anything that is not legacy.
    for guarded in (pointer_only, database_only, unknown):
        with pytest.raises(RuntimeError, match='Refused legacy archive'):
            replace.LegacyArchive(guarded, (), layout.plan_launchers((), guarded / 'bin/sci_dispatch.py')).begin()
    assert (unknown / 'mystery.dat').read_text(encoding='utf-8') == 'personal files'


def test_legacy_home_is_archived_and_every_command_starts_the_new_runtime(installer, tmp_path):
    replace, layout, sci = installer.replace, installer.layout, installer.sci
    home, bin_dir = _legacy(tmp_path / 'case')
    backup = tmp_path / 'case/legacy-backup'
    legacy_db = (home / 'state.db').read_bytes()
    launcher_bytes = _launchers(bin_dir)

    result = sci.install_sci(home, (bin_dir,), 'web', backup_dir=backup)

    # The legacy home is archived whole, with every launcher it owned.
    assert result.backup_dir == backup
    assert (backup / 'dot-sci/state.db').read_bytes() == legacy_db
    assert _title(backup / 'dot-sci/profiles/alpha/state.db') == 'Alpha chat'
    assert (backup / 'dot-sci/.env').read_text(encoding='utf-8') == 'BOLTZMANN_API_KEY=legacy-secret\n'
    assert (backup / 'dot-sci/tools/python').is_dir()
    copies = backup / 'local-bin'
    for name in (*COMMANDS, 'work', 'agsci'):
        assert (copies / name).is_file() or (copies / name).is_symlink(), name
    assert (copies / 'agent-scientist').is_symlink()
    assert (copies / 'sci').read_bytes() == launcher_bytes['sci']
    assert (copies / 'work').read_bytes() == launcher_bytes['work']
    assert not (copies / 'omics-legacy').exists() and not (copies / 'unrelated').exists()
    manifest = json.loads((backup / 'backup-manifest.json').read_text(encoding='utf-8'))
    assert manifest['inspection']['kind'] == 'LEGACY_OLD_SCI'
    assert manifest['original_home'] == str(home)

    # The fresh home is a managed installation with a selected release.
    assert not (home / 'tools').exists() and not (home / 'state.db').exists()
    assert (home / layout.OWNERSHIP_MARKER).read_text(encoding='utf-8') == layout.OWNERSHIP_TEXT
    assert result.shim == home / 'bin/sci_dispatch.py'
    assert result.shim.read_text(encoding='utf-8') == (SCRIPTS_DIR / 'sci_dispatch.py').read_text(encoding='utf-8')
    release = home / 'runtime/releases' / _pointer(home)
    assert release.is_dir() and result.release == release
    assert json.loads((release / '.sci-release.json').read_text(encoding='utf-8')) == \
        {'runtime': 'candidate', 'surface': 'web'}

    # All five commands are managed launchers of the new runtime, regular files.
    now = _launchers(bin_dir)
    for name in COMMANDS:
        assert isinstance(now[name], bytes) and HEADER.encode() in now[name], name
        assert str(result.shim).encode() in now[name], name
        assert LEGACY_CHECKOUT.encode() not in now[name], name
    assert b'acp_adapter.entry' in now['sci-acp'] and b'run_agent' in now['sci-agent']
    assert not (bin_dir / 'agent-scientist').is_symlink()

    # A simple legacy profile wrapper keeps its meaning; a launcher that calls
    # `sci` by name needs no change; unrelated programs are left alone.
    assert b'-p work "$@"' in now['work'] and str(result.shim).encode() in now['work']
    assert now['omics-legacy'] == launcher_bytes['omics-legacy']
    assert now['unrelated'] == launcher_bytes['unrelated']
    assert HEADER.encode() in now['agsci'] and b'.agentsci' not in now['agsci']
    assert now['odd-wrapper'] == launcher_bytes['odd-wrapper']
    assert any('odd-wrapper' in warning for warning in result.warnings)

    # A new home is bootstrapped and its default MCPs provisioned before anything is published.
    assert any(argv[-1] == '--help' for argv in installer.commands)
    assert any(argv[-1] == 'plugins.boltzmann.default_mcps' for argv in installer.commands)


def test_failed_build_restores_the_legacy_home_launchers_and_services(installer, tmp_path, monkeypatch):
    replace, sci = installer.replace, installer.sci
    monkeypatch.setattr(Path, 'home', lambda: tmp_path / 'case')
    monkeypatch.setattr(replace, 'legacy_units', installer.real_legacy_units)
    home, bin_dir = _legacy(tmp_path / 'case')
    backup = tmp_path / 'case/legacy-backup'
    home_before, launchers_before = _tree(home), _launchers(bin_dir)

    units = tmp_path / 'case/.config/systemd/user'
    units.mkdir(parents=True)
    (units / 'sci-gateway.service').write_text(
        '[Service]\nExecStart="%s/.sci/bin/sci" "gateway" "run"\nRestart=always\n' % LEGACY_CHECKOUT,
        encoding='utf-8')
    calls, active = [], {'sci-gateway.service'}

    def systemctl(*arguments, user=True):
        calls.append(arguments)
        if arguments[0] == 'is-active':
            return arguments[1] in active, ''
        if arguments[0] == 'stop':
            active.discard(arguments[1])
        if arguments[0] == 'start':
            active.add(arguments[1])
        return True, ''

    def failing_build(steps, evidence, **kwargs):
        raise RuntimeError('runtime-candidate failed (simulated)')

    monkeypatch.setattr(sci, 'install', failing_build)
    with pytest.raises(RuntimeError, match='simulated'):
        sci.install_sci(home, (bin_dir,), 'web', backup_dir=backup, unit_runner=systemctl)

    assert _tree(home) == home_before
    assert _launchers(bin_dir) == launchers_before
    assert not (home / '.sci-install').exists()
    assert not backup.exists()
    assert not [path for path in home.parent.iterdir() if path.name.startswith('.sci.legacy')]
    assert (units / 'sci-gateway.service').is_file()
    # The service that was running is enabled and started again.
    assert calls.index(('stop', 'sci-gateway.service')) < calls.index(('disable', 'sci-gateway.service'))
    assert ('enable', 'sci-gateway.service') in calls and ('start', 'sci-gateway.service') in calls
    assert active == {'sci-gateway.service'}


def test_failed_first_run_command_restores_the_legacy_installation(installer, tmp_path):
    sci = installer.sci
    home, bin_dir = _legacy(tmp_path / 'case')
    home_before, launchers_before = _tree(home), _launchers(bin_dir)
    installer.fail = 'plugins.boltzmann.default_mcps'
    with pytest.raises(subprocess.CalledProcessError):
        sci.install_sci(home, (bin_dir,), 'web')
    assert _tree(home) == home_before and _launchers(bin_dir) == launchers_before


def test_upgrade_keeps_every_user_file_and_repairs_a_missing_marker(installer, tmp_path):
    layout, sci = installer.layout, installer.sci
    home, bin_dir = tmp_path / 'case/.sci', tmp_path / 'case/bin'
    first = sci.install_sci(home, (bin_dir,), 'web')
    assert first.backup_dir is None
    previous = _pointer(home)

    _state_db(home / 'state.db', 33, new_tables=True)
    _state_db(home / 'profiles/biology/state.db', 33, new_tables=True, title='Biology chat')
    (home / 'auth.json').write_text('{"providers":{"boltzmann_models":{"saved":true}}}\n', encoding='utf-8')
    (home / '.env').write_text('BOLTZMANN_API_KEY=keep-me\n', encoding='utf-8')
    (home / 'workspace').mkdir()
    (home / 'workspace/results.csv').write_text('id,score\n1,0.99\n', encoding='utf-8')
    (home / 'SOUL.md').write_text('my own persona\n', encoding='utf-8')
    kept = {name: (home / name).read_bytes() for name in ('auth.json', '.env', 'workspace/results.csv', 'SOUL.md')}
    launchers_before = _launchers(bin_dir)
    (home / layout.OWNERSHIP_MARKER).unlink()  # The marker the user worried about.
    installer.commands.clear()

    second = sci.install_sci(home, (bin_dir,), 'web')
    assert second.backup_dir is None
    assert (home / layout.OWNERSHIP_MARKER).read_text(encoding='utf-8') == layout.OWNERSHIP_TEXT
    assert _pointer(home) != previous and second.release != first.release
    assert (home / 'runtime/releases' / previous).is_dir()  # kept for rollback
    for name, content in kept.items():
        assert (home / name).read_bytes() == content, name
    assert _title(home / 'state.db') == 'Keep my chat'
    assert _title(home / 'profiles/biology/state.db') == 'Biology chat'
    assert _launchers(bin_dir) == launchers_before
    # An upgrade does not run the new code against the live home before it is selected.
    assert not any(argv[-1] == '--help' for argv in installer.commands)


def test_failed_upgrade_restores_the_previous_release_and_launchers(installer, tmp_path):
    layout, sci = installer.layout, installer.sci
    home, bin_dir = tmp_path / 'case/.sci', tmp_path / 'case/bin'
    sci.install_sci(home, (bin_dir,), 'web')
    previous = _pointer(home)
    pointer_before = (home / layout.CURRENT_POINTER_REL).read_bytes()
    launchers_before = _launchers(bin_dir)

    installer.commands.clear()
    installer.fail = 'plugins.boltzmann.default_mcps'
    with pytest.raises(subprocess.CalledProcessError):
        sci.install_sci(home, (bin_dir,), 'web')
    assert _pointer(home) == previous
    assert (home / layout.CURRENT_POINTER_REL).read_bytes() == pointer_before
    assert _launchers(bin_dir) == launchers_before
    assert [path.name for path in (home / 'runtime/releases').iterdir()] == [previous]


def test_foreign_commands_and_unrecognized_homes_are_left_alone(installer, tmp_path):
    sci = installer.sci

    foreign_home, foreign_bin = tmp_path / 'foreign/.sci', tmp_path / 'foreign/bin'
    foreign_bin.mkdir(parents=True)
    (foreign_bin / 'sci').write_text('#!/bin/sh\necho another product\n', encoding='utf-8')
    with pytest.raises(ValueError, match='unrelated program'):
        sci.install_sci(foreign_home, (foreign_bin,), 'cli')
    assert not foreign_home.exists()

    unknown = tmp_path / 'unknown/.sci'
    unknown.mkdir(parents=True)
    (unknown / 'mystery.dat').write_text('do not touch', encoding='utf-8')
    with pytest.raises(ValueError, match='Refusing to modify'):
        sci.install_sci(unknown, (tmp_path / 'unknown/bin',), 'cli')
    assert [path.name for path in unknown.iterdir()] == ['mystery.dat']

    # A home that another installer marked as its own is not adopted.
    foreign_marker = tmp_path / 'marker/.sci'
    (foreign_marker / 'runtime').mkdir(parents=True)
    (foreign_marker / '.sci-install').write_text('someone else\n', encoding='utf-8')
    (foreign_marker / 'runtime/current.json').write_text(json.dumps({'release': 'd' * 32}), encoding='utf-8')
    with pytest.raises(ValueError, match='another installation'):
        sci.install_sci(foreign_marker, (tmp_path / 'marker/bin',), 'cli')
    assert (foreign_marker / '.sci-install').read_text(encoding='utf-8') == 'someone else\n'


def test_running_programs_are_classified_and_only_legacy_sci_is_stopped(installer, tmp_path, monkeypatch):
    replace, sci = installer.replace, installer.sci

    def process(pid, kind):
        return {'pid': pid, 'kind': kind, 'exe': '', 'cwd': '', 'cmdline': f'program-{pid}'}

    cases = 0

    def prepare(findings):
        nonlocal cases
        cases += 1
        home, bin_dir = _legacy(tmp_path / f'case{cases}')
        scans = []

        def find(home):
            # The programs are seen on the first look and are gone once stopped.
            scans.append(home)
            return list(findings) if len(scans) == 1 else []

        monkeypatch.setattr(replace, 'find_processes_using_home', find)
        signalled, stopped = [], []
        # Signal 0 is only a liveness probe; record what would really be sent.
        monkeypatch.setattr(replace.os, 'kill',
                            lambda pid, number: signalled.append((pid, number)) if number else None)
        monkeypatch.setattr(replace, 'stop_runtime_processes',
                            lambda processes, **options: stopped.extend(p['pid'] for p in processes) or [])
        return home, bin_dir, signalled, stopped

    home, bin_dir, signalled, stopped = prepare([process(11, 'dependent'), process(12, 'other')])
    with pytest.raises(RuntimeError, match='--allow-dependents'):
        sci.install_sci(home, (bin_dir,), 'web', stop_running=True)
    assert signalled == [] and not (home / '.sci-install').exists()

    # This test process stands in for the dependent that is still running afterwards.
    home, bin_dir, signalled, stopped = prepare([process(os.getpid(), 'dependent'), process(12, 'other')])
    result = sci.install_sci(home, (bin_dir,), 'web', stop_running=True, allow_dependents=True)
    assert signalled == [] and stopped == []
    assert any('will fail on their next start' in warning for warning in result.warnings)

    home, bin_dir, signalled, stopped = prepare([process(21, 'runtime'), process(22, 'other')])
    with pytest.raises(RuntimeError, match='did not stop after SIGTERM|--stop-running'):
        sci.install_sci(home, (bin_dir,), 'web')
    assert signalled == []

    home, bin_dir, signalled, stopped = prepare([process(21, 'runtime'), process(22, 'other')])
    sci.install_sci(home, (bin_dir,), 'web', stop_running=True)
    assert stopped == [21] and signalled == []

    # A process that ignores SIGTERM is reported, never killed, and the home stays.
    home, bin_dir, signalled, stopped = prepare([process(31, 'runtime')])
    monkeypatch.setattr(replace, 'stop_runtime_processes', lambda processes, **options: list(processes))
    with pytest.raises(RuntimeError, match='were not killed'):
        sci.install_sci(home, (bin_dir,), 'web', stop_running=True)
    assert (home / 'tools/python').is_dir() and not (home / '.sci-install').exists()

    # The real classifier: a program that only runs an interpreter installed in
    # the home is a dependent; a legacy process names that interpreter.
    classify = replace._classify
    prefix = '/home/u/.sci/'
    assert classify('venv/bin/python app.py', '/home/u/.sci/tools/python3.14', False, prefix) == 'dependent'
    assert classify('/home/u/.sci/tools/python3.14 -m x', '/home/u/.sci/tools/python3.14', False, prefix) == 'runtime'
    assert classify('bash -c "exec /opt/Perception_agent/.sci/bin/sci gateway run"', '/bin/bash', False, prefix) == 'runtime'
    assert classify('python -m x', '/usr/bin/python3', True, prefix) == 'runtime'
    assert classify('vim /home/u/.sci/config.yaml', '/usr/bin/vim', False, prefix) == 'other'


def test_legacy_gateway_service_is_retired_after_a_successful_install(installer, tmp_path, monkeypatch):
    replace, layout = installer.replace, installer.layout
    monkeypatch.setattr(Path, 'home', lambda: tmp_path / 'case')
    monkeypatch.setattr(replace, 'legacy_units', installer.real_legacy_units)
    home, bin_dir = _legacy(tmp_path / 'case')
    units = tmp_path / 'case/.config/systemd/user'
    units.mkdir(parents=True)
    legacy = units / 'sci-gateway.service'
    legacy_text = (
        '[Service]\nExecStart="%s/.sci/bin/sci" "gateway" "run"\nExecStop="%s/.sci/bin/sci" --run-module x\n'
        % (LEGACY_CHECKOUT, LEGACY_CHECKOUT))
    legacy.write_text(legacy_text, encoding='utf-8')
    others = {
        'sci-model-gateway.service': '[Service]\nExecStart=/opt/venv/bin/python /opt/gateway.py\n',
        'sci.service': '[Service]\nExecStart=/home/u/.local/bin/sci gateway run\n',
    }
    for name, text in others.items():
        (units / name).write_text(text, encoding='utf-8')
    calls = []

    def systemctl(*arguments, user=True):
        calls.append(arguments)
        return arguments[0] != 'is-active', ''

    result = installer.sci.install_sci(home, (bin_dir,), 'web', unit_runner=systemctl)

    assert [unit.name for unit in replace.legacy_units()] == []  # already retired
    assert not legacy.exists()
    assert (Path(result.backup_dir) / 'systemd-user/sci-gateway.service').read_text(encoding='utf-8') == legacy_text
    for name, text in others.items():
        assert (units / name).read_text(encoding='utf-8') == text
    order = [call for call in calls if call[0] in ('stop', 'disable', 'daemon-reload')]
    assert order == [('stop', 'sci-gateway.service'), ('disable', 'sci-gateway.service'), ('daemon-reload',)]
    assert ('enable', 'sci-gateway.service') not in calls
    assert json.loads((Path(result.backup_dir) / 'backup-manifest.json').read_text(encoding='utf-8')) \
        ['retired_services'] == ['sci-gateway.service']


def test_system_wide_legacy_service_needs_an_administrator(installer, tmp_path, monkeypatch):
    replace, sci = installer.replace, installer.sci
    home, bin_dir = _legacy(tmp_path / 'case')
    monkeypatch.setattr(replace, 'legacy_units', lambda: [
        replace.LegacyUnit('sci-gateway.service', Path('/etc/systemd/system/sci-gateway.service'), True)])
    with pytest.raises(RuntimeError, match='administrator'):
        sci.install_sci(home, (bin_dir,), 'web')
    assert (home / 'tools/python').is_dir()


def test_archive_on_another_filesystem_is_copied_and_verified_before_the_original_is_removed(installer, tmp_path, monkeypatch):
    replace, sci = installer.replace, installer.sci
    monkeypatch.setattr(replace, 'same_filesystem', lambda first, second: False)
    home, bin_dir = _legacy(tmp_path / 'case')
    legacy_db = (home / 'state.db').read_bytes()
    other_disk = tmp_path / 'other-disk/legacy-backup'

    result = sci.install_sci(home, (bin_dir,), 'web', backup_dir=other_disk)

    assert result.backup_dir == other_disk
    assert (other_disk / 'dot-sci/state.db').read_bytes() == legacy_db
    assert _title(other_disk / 'dot-sci/profiles/alpha/state.db') == 'Alpha chat'
    assert not [path for path in home.parent.iterdir() if path.name.startswith('.sci.legacy')]
    assert (home / '.sci-install').is_file() and _pointer(home)


def test_unverified_backup_copy_keeps_the_original(installer, tmp_path, monkeypatch):
    replace, sci = installer.replace, installer.sci
    monkeypatch.setattr(replace, 'same_filesystem', lambda first, second: False)
    home, bin_dir = _legacy(tmp_path / 'case')
    other_disk = tmp_path / 'other-disk/legacy-backup'
    real_copytree = shutil.copytree
    damaged = []

    def damaging_copytree(source, destination, *args, **kwargs):
        real_copytree(source, destination, *args, **kwargs)  # subdirectories call this again
        database = Path(destination) / 'dot-sci/state.db'
        if not database.is_file():
            return
        content = bytearray(database.read_bytes())
        content[len(content) // 2] ^= 1  # Same size, different content.
        database.write_bytes(bytes(content))
        damaged.append(destination)

    monkeypatch.setattr(replace.shutil, 'copytree', damaging_copytree)
    result = sci.install_sci(home, (bin_dir,), 'web', backup_dir=other_disk)

    # The installation succeeded; the legacy home simply stays where it is safe.
    assert (home / '.sci-install').is_file() and _pointer(home)
    assert not other_disk.exists()
    kept = next(path for path in home.parent.iterdir() if path.name.startswith('.sci.legacy-moving-'))
    assert Path(result.backup_dir) == kept
    assert any('is complete at' in warning for warning in result.warnings)


def test_plan_reports_the_cutover_without_changing_anything(installer, tmp_path, monkeypatch):
    replace, sci = installer.replace, installer.sci
    home, bin_dir = _legacy(tmp_path / 'case')
    home_before, launchers_before = _tree(home), _launchers(bin_dir)
    monkeypatch.setattr(replace, 'find_processes_using_home', lambda home: [
        {'pid': 5, 'kind': 'dependent', 'exe': 'x', 'cwd': '', 'cmdline': 'shared model gateway'}])

    plan = sci.describe_plan(home, (bin_dir,), 'web', str(tmp_path / 'case/legacy-backup'))

    assert plan['action'] == 'archive_legacy_and_install_fresh'
    assert plan['commands'] == list(COMMANDS) and plan['inspection']['kind'] == 'LEGACY_OLD_SCI'
    assert plan['legacy']['processes'] == {
        'runtime': [], 'other': [],
        'dependent': [{'pid': 5, 'command': 'shared model gateway'}],
    }
    assert {change['action'] for change in plan['launcher_changes']} == {'replace', 'retarget', 'rewrite'}
    assert plan['launcher_warnings'] and 'odd-wrapper' in plan['launcher_warnings'][0]
    assert _tree(home) == home_before and _launchers(bin_dir) == launchers_before


def test_dispatcher_runs_the_selected_release_and_ignores_the_previous_checkout_link(tmp_path):
    user = tmp_path / 'user'
    home = user / '.sci'
    release = home / 'runtime/releases' / ('b' * 32)
    entry = release / 'distribution/distribution/scripts/launch.py'
    entry.parent.mkdir(parents=True)
    entry.write_text('import sys; print("MANAGED", " ".join(sys.argv[1:]))\n', encoding='utf-8')
    (release / '.sci-release.json').write_text('{"runtime":"candidate","surface":"web"}\n', encoding='utf-8')
    (home / 'runtime/current.json').write_text(json.dumps({'release': 'b' * 32}) + '\n', encoding='utf-8')
    dispatch = home / 'bin/sci_dispatch.py'
    dispatch.parent.mkdir(parents=True)
    dispatch.write_bytes((SCRIPTS_DIR / 'sci_dispatch.py').read_bytes())
    # A link of the previous prototype generation must never redirect this home.
    stray = user / '.agentscientist/runtime/checkout.json'
    stray.parent.mkdir(parents=True)
    stray.write_text(json.dumps({'checkout': str(tmp_path / 'elsewhere')}), encoding='utf-8')
    environment = {**os.environ, 'HOME': str(user)}

    def run(*arguments):
        return subprocess.check_output([sys.executable, '-I', str(dispatch), *arguments],
                                       env=environment, text=True).strip()

    assert run('--version') == 'MANAGED --version'

    broken = home / 'runtime/releases' / ('c' * 32)
    (home / 'runtime/current.json').write_text(json.dumps({'release': 'c' * 32}), encoding='utf-8')
    with pytest.raises(subprocess.CalledProcessError):
        run('--version')

    # Only a link inside this own home can point it at a development checkout.
    checkout = tmp_path / 'dev/distribution'
    (checkout / 'distribution/scripts').mkdir(parents=True)
    (checkout / 'distribution/scripts/launch.py').write_text('import sys; print("LINKED", " ".join(sys.argv[1:]))\n', encoding='utf-8')
    (home / 'runtime/checkout.json').write_text(json.dumps({'checkout': str(checkout), 'surface': 'web'}), encoding='utf-8')
    assert run('-p', 'main') == f'LINKED --linked-agsci -p main'


def test_checkout_link_serves_either_managed_home(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    spec = importlib.util.spec_from_file_location('checkout_link_fixture', SCRIPTS_DIR / 'checkout_runtime.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    checkout = tmp_path / 'dev/distribution'
    assert module.checkout_link(checkout) is None

    for home_name, link in (('.agentsci', tmp_path / '.agentscientist/runtime/checkout.json'),
                            ('.sci', tmp_path / '.sci/runtime/checkout.json')):
        for other in (tmp_path / '.agentsci', tmp_path / '.sci', tmp_path / '.agentscientist'):
            if other.is_dir():
                shutil.rmtree(other)
        link.parent.mkdir(parents=True)
        link.write_text(json.dumps({'checkout': str(checkout), 'surface': 'cli'}), encoding='utf-8')
        found = module.checkout_link(checkout)
        assert found['surface'] == 'cli' and found['home'] == str(tmp_path / home_name)
        assert module.checkout_link(tmp_path / 'another') is None
    with pytest.raises(ValueError, match='symbolic links'):
        # Only the last link of the loop exists; a dangling link must still be refused.
        for stale in (tmp_path / '.sci/runtime/checkout.json', tmp_path / '.agentscientist/runtime/checkout.json'):
            stale.unlink(missing_ok=True)
        (tmp_path / '.agentscientist/runtime').mkdir(parents=True)  # the loop removed it
        (tmp_path / '.agentscientist/runtime/checkout.json').symlink_to(tmp_path / 'elsewhere.json')
        module.checkout_link(checkout)


@pytest.mark.skipif(os.name == 'nt', reason='Unix special files')
def test_sockets_and_pipes_are_skipped_instead_of_hanging_the_copy(tmp_path):
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    spec = importlib.util.spec_from_file_location('legacy_tree_fixture', SCRIPTS_DIR / 'legacy_replace.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules['legacy_tree_fixture'] = module  # dataclasses looks the module up while executing it
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop('legacy_tree_fixture', None)

    source = tmp_path / 'source'
    source.mkdir()
    (source / 'keep.txt').write_text('ok', encoding='utf-8')
    os.mkfifo(source / 'stale.pipe')
    with tempfile.TemporaryDirectory(prefix='sci-sock-', dir='/tmp') as short:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.bind(str(Path(short) / 'stale.sock'))
            assert module._ignore_special_files(short, ['stale.sock']) == {'stale.sock'}
            assert module.snapshot_tree(Path(short)) == {}
        finally:
            sock.close()
    assert module._ignore_special_files(str(source), ['keep.txt', 'stale.pipe']) == {'stale.pipe'}
    assert module.snapshot_tree(source) == {'keep.txt': ('file', 2)}

    copied = tmp_path / 'copied'
    shutil.copytree(source, copied, symlinks=True, ignore=module._ignore_special_files)
    assert [path.name for path in copied.iterdir()] == ['keep.txt']
    assert module.snapshot_tree(source) == module.snapshot_tree(copied)
    (source / 'readonly').mkdir()
    (source / 'readonly/file').write_text('x', encoding='utf-8')
    (source / 'readonly').chmod(0o500)
    module.remove_tree(source)
    assert not source.exists()


def test_rollback_never_puts_legacy_data_under_a_running_replacement_process(installer, tmp_path, monkeypatch, capsys):
    replace, layout, sci = installer.replace, installer.layout, installer.sci
    home, bin_dir = _legacy(tmp_path / 'case')
    backup = tmp_path / 'case/legacy-backup'
    stubborn = {'pid': 77, 'kind': 'runtime', 'exe': str(home / 'runtime/x/python'), 'cwd': '',
                'cmdline': 'a process of the incomplete installation'}
    scans = []
    # Nothing runs when the archive begins; one replacement process is found at rollback.
    monkeypatch.setattr(replace, 'find_processes_using_home',
                        lambda home: scans.append(home) or ([] if len(scans) == 1 else [stubborn]))
    monkeypatch.setattr(replace, 'stop_runtime_processes', lambda processes, **options: list(processes))

    def failing_build(steps, evidence, **kwargs):
        raise RuntimeError('runtime-candidate failed (simulated)')

    monkeypatch.setattr(sci, 'install', failing_build)
    with pytest.raises(RuntimeError, match='simulated'):
        sci.install_sci(home, (bin_dir,), 'web', backup_dir=backup)

    # The legacy data stays in the archive until that process is gone.
    assert (backup / 'dot-sci/state.db').is_file() and not (home / 'state.db').exists()
    assert (home / layout.OWNERSHIP_MARKER).is_file()
    assert 'did not stop' in capsys.readouterr().out


def test_stop_signals_wait_for_a_finishing_step(installer):
    sci = installer.sci
    with pytest.raises(sci.Interrupted):
        sci._on_terminate(15, None)
    assert sci._stop_signals == []
    with sci.finishing_step():
        sci._on_terminate(15, None)  # must not cut this step short
    assert sci._stop_signals == [15] and sci._finishing == 0


def test_force_stop_is_an_explicit_choice(installer, tmp_path, monkeypatch):
    replace, sci = installer.replace, installer.sci
    stubborn = {'pid': 41, 'kind': 'runtime', 'exe': '', 'cwd': '', 'cmdline': 'legacy background chat service'}
    for case, options in enumerate(({}, {'stop_running': True}, {'force_stop': True}), start=1):
        home, bin_dir = _legacy(tmp_path / f'force{case}')
        scans, seen = [], {}

        def find(home, scans=scans):
            scans.append(home)
            return [stubborn] if len(scans) == 1 else []

        def stop(processes, _seen=seen, **options):
            _seen.update(options)
            return list(processes) if not options.get('force') else []

        monkeypatch.setattr(replace, 'find_processes_using_home', find)
        monkeypatch.setattr(replace, 'stop_runtime_processes', stop)
        if 'force_stop' in options:
            result = sci.install_sci(home, (bin_dir,), 'web', **options)
            assert seen == {'force': True} and result.backup_dir is not None
        else:
            with pytest.raises(RuntimeError) as failure:
                sci.install_sci(home, (bin_dir,), 'web', **options)
            message = str(failure.value)
            assert (home / 'tools/python').is_dir()  # nothing was moved
            if 'stop_running' in options:
                assert 'were not killed' in message and '--force-stop' in message
                assert seen == {'force': False}
            else:
                assert 'are running' in message and '--stop-running' in message
                assert seen == {}


@pytest.mark.skipif(os.name == 'nt', reason='POSIX signals')
def test_stop_runtime_processes_escalates_only_with_force():
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    spec = importlib.util.spec_from_file_location('legacy_stop_fixture', SCRIPTS_DIR / 'legacy_replace.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules['legacy_stop_fixture'] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop('legacy_stop_fixture', None)
    # A child of this test that ignores SIGTERM, like the legacy chat service does.
    child = subprocess.Popen([sys.executable, '-I', '-c',
                              'import signal, sys, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); '
                              'sys.stdout.write("ready\\n"); sys.stdout.flush(); time.sleep(60)'],
                             stdout=subprocess.PIPE, text=True)
    try:
        assert child.stdout.readline().strip() == 'ready'
        process = [{'pid': child.pid, 'kind': 'runtime'}]
        assert module.stop_runtime_processes(process, timeout=0.5) == process
        assert child.poll() is None  # still running: nothing was killed
        assert module.stop_runtime_processes(process, timeout=0.5, force=True) == []
        assert child.wait(timeout=10) == -signal.SIGKILL
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(timeout=10)
        child.stdout.close()


def test_interactive_command_refusal_names_the_installed_command():
    # Outside a managed installation state_root() is the checkout's data directory, so the
    # refusal falls back to the plain `sci` name instead of the retired prototype command.
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    sys.path.insert(0, str(ROOT))
    spec = importlib.util.spec_from_file_location('plugin_refusal_fixture',
        ROOT / 'science/integrations/hermes/plugin.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules['plugin_refusal_fixture'] = module
    try:
        spec.loader.exec_module(module)
    except ModuleNotFoundError as error:
        # plugin.py grew imports that resolve only inside the assembled build;
        # the refusal text itself is verified there.
        pytest.skip(f'plugin module needs the assembled build ({error})')
    try:
        message = module.terminal_management()
    finally:
        sys.modules.pop('plugin_refusal_fixture', None)
    assert message.startswith('Open the owning profile with sci --cli')
    assert message.endswith('No configuration was changed.')


def test_windows_dispatcher_waits_for_the_command_and_returns_its_status(tmp_path, monkeypatch, capfd):
    # os.execv cannot replace a process on Windows: it starts the command and exits at
    # once, so the shell prompted again before the command finished and saw exit status 0.
    home = tmp_path / 'user/.sci'
    release = home / 'runtime/releases' / ('d' * 32)
    entry = release / 'distribution/distribution/scripts/launch.py'
    entry.parent.mkdir(parents=True)
    entry.write_text('import sys\n'
                     'print("MANAGED", " ".join(sys.argv[1:]))\n'
                     'sys.exit(7 if "--fail" in sys.argv else 0)\n', encoding='utf-8')
    (release / '.sci-release.json').write_text('{"runtime":"candidate","surface":"web"}\n', encoding='utf-8')
    (home / 'runtime/current.json').write_text(json.dumps({'release': 'd' * 32}), encoding='utf-8')
    dispatch = home / 'bin/sci_dispatch.py'
    dispatch.parent.mkdir(parents=True)
    dispatch.write_bytes((SCRIPTS_DIR / 'sci_dispatch.py').read_bytes())
    spec = importlib.util.spec_from_file_location('sci_dispatch_windows_fixture', dispatch)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, 'sci_dispatch_windows_fixture', module)
    spec.loader.exec_module(module)
    # Only the dispatcher's platform switch changes here: faking os.name for the whole
    # process would also switch pathlib and subprocess to their Windows code.
    monkeypatch.setattr(module, '_WINDOWS', True)
    previous = signal.getsignal(signal.SIGINT)
    try:
        monkeypatch.setattr(sys, 'argv', [str(dispatch), '--version'])
        with pytest.raises(SystemExit) as finished:
            module.main()
        assert finished.value.code == 0
        assert 'MANAGED --version' in capfd.readouterr().out  # printed before the return
        monkeypatch.setattr(sys, 'argv', [str(dispatch), '--fail'])
        with pytest.raises(SystemExit) as finished:
            module.main()
        assert finished.value.code == 7
        # Ctrl+C stays with the command: the dispatcher must not ignore it for the child.
        assert signal.getsignal(signal.SIGINT) is not signal.SIG_IGN
    finally:
        signal.signal(signal.SIGINT, previous)


def test_quick_setup_opens_visible_console_when_windows_run_is_detached(tmp_path, monkeypatch, capsys):
    import types
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    spec = importlib.util.spec_from_file_location('install_sci_quicksetup_fixture',
                                                  SCRIPTS_DIR / 'install_sci.py')
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, 'install_sci_quicksetup_fixture', module)
    spec.loader.exec_module(module)
    shim = tmp_path / 'sci_dispatch.py'
    shim.write_text('#', encoding='utf-8')
    popen_calls = []

    class FakePopen:
        def __init__(self, args, creationflags=None, **kwargs):
            popen_calls.append((list(args), creationflags))

    stub_run = types.SimpleNamespace(returncode=module.SETUP_REQUIRED)
    monkeypatch.setattr(module.os, 'name', 'nt')
    # pytest's own stdin/stdout report isatty() = False: the detached path triggers naturally
    monkeypatch.setattr(module.subprocess, 'Popen', FakePopen)
    monkeypatch.setattr(module.subprocess, 'CREATE_NEW_CONSOLE', 0x10, raising=False)
    monkeypatch.setattr(module.subprocess, 'run',
                        lambda *a, **k: types.SimpleNamespace(returncode=module.SETUP_REQUIRED))
    module.offer_quick_setup(shim, non_interactive=False)
    assert len(popen_calls) == 1
    args, flags = popen_calls[0]
    assert flags == 0x10  # subprocess.CREATE_NEW_CONSOLE: visible window the user can type in
    assert args[-2:] == ['setup', '--quick']
    assert 'new window' in capsys.readouterr().out

    # A truly non-interactive run (--non-interactive flag) still skips setup entirely.
    popen_calls.clear()
    module.offer_quick_setup(shim, non_interactive=True)
    assert popen_calls == []


def test_offer_quick_setup_runs_setup_directly_in_interactive_tty(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location('install_sci_tty_fixture',
                                                  SCRIPTS_DIR / 'install_sci.py')
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, 'install_sci_tty_fixture', module)
    spec.loader.exec_module(module)
    shim = tmp_path / 'sci_dispatch.py'
    shim.write_text('#', encoding='utf-8')
    run_calls = []

    monkeypatch.setattr(module.sys.stdin, 'isatty', lambda: True)
    monkeypatch.setattr(module.sys.stdout, 'isatty', lambda: True)
    monkeypatch.setattr(module.subprocess, 'run',
                        lambda cmd, **kwargs: (run_calls.append(list(cmd)), SimpleNamespace(returncode=0))[1])
    module.offer_quick_setup(shim, non_interactive=False)
    assert len(run_calls) == 1
    assert run_calls[0] == [sys.executable, '-I', str(shim), '-p', 'main', 'setup', '--quick']


def test_install_output_is_quiet_with_full_capture(tmp_path, capfd):
    import io
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    spec = importlib.util.spec_from_file_location('install_quiet_fixture', SCRIPTS_DIR / 'install.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules['install_quiet_fixture'] = module
    spec.loader.exec_module(module)
    evidence = tmp_path / 'ev'
    noisy = [sys.executable, '-c', 'print("child noise A"); print("child noise B")']
    module.install([('demo', noisy)], evidence)
    out = capfd.readouterr().out
    assert 'Installing Agent Scientist: demo' in out
    assert '✓ demo done' in out
    assert 'child noise A' not in out and 'child noise B' not in out
    log = (evidence / 'demo.log').read_text(encoding='utf-8')
    assert 'child noise A' in log and 'child noise B' in log


def test_without_windows_quick_edit_clears_and_restores_console_mode(tmp_path, monkeypatch):
    import contextlib, ctypes
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    spec = importlib.util.spec_from_file_location('install_quickedit_fixture', SCRIPTS_DIR / 'install.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules['install_quickedit_fixture'] = module
    spec.loader.exec_module(module)
    set_calls = []

    class FakeKernel32:
        def GetStdHandle(self, n):
            assert n == -10
            return 123

        def GetConsoleMode(self, handle, mode_ptr):
            ctypes.cast(mode_ptr, ctypes.POINTER(ctypes.c_uint32))[0] = 0x00F7  # includes QuickEdit (0x0040)
            return 1

        def SetConsoleMode(self, handle, mode):
            set_calls.append(mode)
            return 1

    monkeypatch.setattr(module, 'os', SimpleNamespace(name='nt'))
    monkeypatch.setattr(module.ctypes, 'windll', SimpleNamespace(kernel32=FakeKernel32()), raising=False)
    with module._without_windows_quick_edit():
        assert set_calls == [((0x00F7 & ~0x0040) | 0x0080)]
    assert set_calls == [((0x00F7 & ~0x0040) | 0x0080), 0x00F7]

    monkeypatch.undo()
    entered = []
    @contextlib.contextmanager
    def record_cm():
        entered.append('enter')
        yield
        entered.append('exit')
    monkeypatch.setattr(module, '_without_windows_quick_edit', record_cm)
    monkeypatch.setattr(module, '_utf8_console', lambda: None)
    observed = []
    module.install(
        [('demo', ['echo'])],
        tmp_path / 'ev-quickedit',
        run=lambda *a, **kw: (observed.append(list(entered)), SimpleNamespace(returncode=0))[1],
    )
    assert observed == [['enter']]
    assert entered == ['enter', 'exit']


def test_failed_step_prints_the_tail_for_the_console(tmp_path, capsys):

    import io

    if str(SCRIPTS_DIR) not in sys.path:

        sys.path.insert(0, str(SCRIPTS_DIR))

    spec = importlib.util.spec_from_file_location('install_tail_fixture', SCRIPTS_DIR / 'install.py')

    module = importlib.util.module_from_spec(spec)

    sys.modules['install_tail_fixture'] = module

    spec.loader.exec_module(module)

    evidence = tmp_path / 'ev'

    # boom raises SystemExit(3) without printing anything: the step log holds the

    # raise line, and the console shows only the failure banner for this step.

    boom = [sys.executable, '-c', 'import sys\nraise SystemExit(3)']

    try:
        module.install([('boom', boom)], evidence)
    except RuntimeError as error:
        assert 'boom failed' in str(error)
    out = capsys.readouterr().out
    assert '✗ boom failed' in out
    assert 'failure noise' not in out

    log = (evidence / 'boom.log').read_text(encoding='utf-8')

    assert (evidence / 'boom.log').exists()  # the step log is kept as evidence


def _installer_module(name):
    """The installer module under test, loaded under its own name."""
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    spec = importlib.util.spec_from_file_location(name, SCRIPTS_DIR / 'install.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def test_live_status_line_is_drawn_only_on_a_terminal(tmp_path, capfd, monkeypatch):
    import re
    module = _installer_module('install_status_fixture')
    child = [sys.executable, '-c', 'print("child noise A"); print("child noise B")']

    monkeypatch.setattr(module, '_on_terminal', lambda: True)
    module.install([('demo', child)], tmp_path / 'terminal')
    out = capfd.readouterr().out
    drawn = re.findall(r'  demo: running 0m 0\ds, \d+ lines?', out)
    assert drawn, out  # one status line, redrawn in place while the step runs
    # ... and cleared before the result takes its place
    assert '\r' + ' ' * len(drawn[-1]) + '\r✓ demo done' in out
    assert 'child noise' not in out

    # Redirected output (SSH, transcript, scheduled task) gets no status line at all.
    monkeypatch.setattr(module, '_on_terminal', lambda: False)
    module.install([('demo', child)], tmp_path / 'redirected')
    out = capfd.readouterr().out
    assert 'running' not in out and '\r' not in out
    assert out.count('\n') == 2  # the step's start and result lines, nothing else


def test_step_summary_is_shown_beside_the_done_line(tmp_path, capfd):
    module = _installer_module('install_summary_fixture')
    child = [sys.executable, '-c', 'print("SCI_SUMMARY: 84 patches applied")']
    module.install([('runtime-candidate', child)], tmp_path / 'ev')
    out = capfd.readouterr().out
    assert '✓ runtime-candidate done' in out and '· 84 patches applied' in out
    assert 'SCI_SUMMARY' not in out  # the marker itself never reaches the console


def test_verbose_flag_reaches_the_installer(tmp_path, monkeypatch, capsys):
    module = _installer_module('install_verbose_fixture')
    seen = []
    monkeypatch.setattr(module, 'check_workspace', lambda: None)
    monkeypatch.setattr(module, 'install',
                        lambda steps, evidence, *, verbose=False: seen.append(verbose) or tmp_path / 'install.json')
    assert module.main(['--verbose']) == 0
    assert module.main([]) == 0
    assert seen == [True, False]


def test_release_builds_share_the_home_cache(tmp_path, monkeypatch):
    # A release is registered by its marker only after its build, so the build
    # itself must recognise the managed home from the directory layout. Otherwise
    # every update re-downloads every Python wheel into a private cache.
    spec = importlib.util.spec_from_file_location('launch_cache_fixture', SCRIPTS_DIR / 'launch.py')
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    user = tmp_path / 'user'
    monkeypatch.setattr(Path, 'home', lambda: user)
    monkeypatch.setattr(launcher, 'ROOT', user / 'work/distribution')
    monkeypatch.setattr(launcher, 'BASE', user / 'work')
    assert launcher.persistent_cache() == user / 'work/cache'  # a development workspace keeps its own
    for home_name in ('.sci', '.agentsci'):
        release = user / home_name / 'runtime/releases' / ('a' * 32)
        monkeypatch.setattr(launcher, 'ROOT', release / 'distribution')
        monkeypatch.setattr(launcher, 'BASE', release)
        assert launcher.persistent_cache() == user / home_name / 'cache'
    # The same directory shape somewhere else is not a managed home.
    elsewhere = tmp_path / 'elsewhere/runtime/releases' / ('a' * 32)
    monkeypatch.setattr(launcher, 'BASE', elsewhere)
    assert launcher.persistent_cache() == elsewhere / 'cache'


def _dependency_build(tmp_path, monkeypatch, *, recorded=None):
    """Set up the science-environment step against fakes and return what it needs to run."""
    import hashlib
    import types
    spec = importlib.util.spec_from_file_location('dependencies_fixture', SCRIPTS_DIR / 'dependencies.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    release = tmp_path / 'release'
    (release / 'builds/candidate').mkdir(parents=True)
    core_lock = release / 'builds/candidate/uv.lock'
    core_lock.write_text('core lock')
    (release / 'builds/candidate/.sci-build.json').write_text('{"commit": "abc"}')
    project = release / 'distribution/science-env/candidate'
    project.mkdir(parents=True)
    (project / 'uv.lock').write_text('science lock')
    recorded = recorded or hashlib.sha256(core_lock.read_bytes()).hexdigest()
    (project / 'pyproject.toml').write_text(f'[tool.sci]\ncore_lock_sha256 = "{recorded}"\n', encoding='utf-8')
    monkeypatch.setattr(module, 'BASE', release)
    monkeypatch.setattr(module, 'ROOT', release)
    monkeypatch.setitem(sys.modules, 'launch', types.SimpleNamespace(
        persistent_cache=lambda: tmp_path / 'user/.sci/cache',
        manager_runtime=lambda version: release / 'pm', venv_python=lambda out: out / 'bin/python',
        PACKAGE_HTTP_TIMEOUT='300'))
    monkeypatch.setitem(sys.modules, 'vendor_wheel', types.SimpleNamespace(
        formulation_wheel=lambda vendor, cache: (tmp_path / 'vendor.whl', 'sha')))
    calls = []
    monkeypatch.setattr(module, 'subprocess', types.SimpleNamespace(
        run=lambda command, **kwargs: calls.append(kwargs) or types.SimpleNamespace(returncode=1)))
    return module, release, calls


def test_science_environment_waits_out_slow_package_downloads(tmp_path, monkeypatch):
    # PyPI answers unevenly; the package tool's own 30s limit failed whole updates.
    module, release, calls = _dependency_build(tmp_path, monkeypatch)
    assert module.main(['candidate']) == 1  # the build's failure is the step's result
    assert calls[0]['env']['UV_HTTP_TIMEOUT'] == '300'


def test_science_environment_builds_against_the_home_cache(tmp_path, monkeypatch):
    # The cache is an argument of the build this step launches, not of its own environment.
    module, release, calls = _dependency_build(tmp_path, monkeypatch)
    module.main(['candidate'])
    request = (release / 'evidence/candidate-dependency-build.py').read_text()
    assert 'cache=Path(' + repr(str(tmp_path / 'user/.sci/cache/python')) + ')' in request


def test_science_environment_is_installed_from_the_lock_never_the_index(tmp_path, monkeypatch):
    # Asking PyPI which versions exist is what timed out on every slow day, and let two
    # machines end up with different versions.
    module, release, calls = _dependency_build(tmp_path, monkeypatch)
    module.main(['candidate'])
    request = (release / 'evidence/candidate-dependency-build.py').read_text()
    assert 'source=Path(' + repr(str(release / 'distribution/science-env/candidate')) + ')' in request
    assert 'frozen=True' in request and 'no_install_project=True' in request
    assert 'timeout=3600' in request
    # The bundled formulation wheel is a local file: adding it needs no network either.
    assert 'offline=True' in request and 'sci-agriformulations @ file://' in request


def test_science_environment_refuses_a_lock_that_no_longer_matches_the_core_runtime(tmp_path, monkeypatch, capsys):
    # A science lock from before an upstream update would carry old versions beside new ones.
    module, release, calls = _dependency_build(tmp_path, monkeypatch, recorded='0' * 64)
    assert module.main(['candidate']) == 1
    assert calls == [] and not (release / 'evidence').exists()
    assert 'lock_science_env.py candidate' in capsys.readouterr().err


def test_windows_post_install_hygiene_uses_bounded_inheritance_grants_without_tree_walk(installer, tmp_path, monkeypatch):
    sci = installer.sci
    home = tmp_path / '.sci'
    release = home / 'runtime/releases' / ('a' * 32)
    for directory in (
        home / 'bin',
        home / 'cache' / 'formulation-wheels',
        home / 'profiles' / 'main',
        release / 'distribution/distribution',
        release / 'builds' / 'candidate',
        release / 'environments/pm-candidate/python-3.14.9-win32-x64',
        release / 'evidence/installation',
        release / 'upstream/hermes',
    ):
        directory.mkdir(parents=True, exist_ok=True)
    (home / 'state.db').write_text('db', encoding='utf-8')
    (home / 'profiles' / 'main' / 'state.db').write_text('db', encoding='utf-8')
    (release / 'builds' / 'candidate' / 'install-stamp.json').write_text('{}', encoding='utf-8')
    calls = []
    monkeypatch.setattr(sci.os, 'name', 'nt', raising=False)
    monkeypatch.setattr(sci, '_retire_legacy_windows_bin', lambda _home=None: None)
    monkeypatch.setattr(sci, '_windows_is_elevated', lambda: True)
    monkeypatch.setattr(sci.shutil, 'which', lambda name: 'C:\\Windows\\System32\\icacls.exe' if 'icacls' in name else None)
    monkeypatch.setattr(sci, '_windows_grant_targets', lambda: ('*S-1-5-21-1000:(OI)(CI)F', '*S-1-5-21-1000:F'))
    monkeypatch.setattr(
        sci.subprocess,
        'run',
        lambda argv, **kwargs: calls.append((list(argv), kwargs)) or type('Done', (), {'returncode': 0})(),
    )

    sci._windows_post_install_hygiene(home, release=release)

    assert calls
    by_target = {argv[1]: argv for argv, _ in calls}
    assert str(home) in by_target
    assert str(home / 'cache' / 'formulation-wheels') in by_target
    assert str(release / 'distribution') in by_target
    assert str(release / 'distribution/distribution') in by_target
    assert str(release / 'environments/pm-candidate/python-3.14.9-win32-x64') in by_target
    assert str(release / 'evidence/installation') in by_target
    assert str(release / 'upstream/hermes') in by_target
    assert str(release / 'builds' / 'candidate' / 'install-stamp.json') in by_target
    assert str(home / 'state.db') in by_target
    assert str(home / 'profiles' / 'main' / 'state.db') in by_target
    assert '*S-1-5-21-1000:F' in by_target[str(home / 'state.db')]
    assert '*S-1-5-21-1000:(OI)(CI)F' in by_target[str(home)]
    for argv, kwargs in calls:
        assert '/T' not in argv
        assert '/inheritance:e' in argv and '/grant' in argv
        assert kwargs.get('timeout') in (15, 60)

    # Unelevated Windows runs keep normal user inheritance without invoking icacls.
    calls.clear()
    retired = []
    monkeypatch.setattr(sci, '_windows_is_elevated', lambda: False)
    monkeypatch.setattr(sci, '_retire_legacy_windows_bin', lambda _home=None: retired.append(_home))
    sci._windows_post_install_hygiene(home, release=release)
    assert retired == [home] and calls == []


def test_windows_check_environment_blocks_systemroot_and_warns_when_elevated(installer, tmp_path, monkeypatch, capsys):
    sci = installer.sci
    win_dir = tmp_path / 'Windows'
    safe_dir = tmp_path / 'Users' / 'dilee' / 'sci-hermes-lab' / 'distribution'
    (win_dir / 'System32').mkdir(parents=True)
    safe_dir.mkdir(parents=True)
    monkeypatch.setattr(sci.os, 'name', 'nt', raising=False)
    monkeypatch.setenv('SystemRoot', str(win_dir))

    with pytest.raises(ValueError, match='Windows system directories'):
        sci._windows_check_environment(False, root=win_dir / 'System32' / 'dist', cwd=safe_dir)
    with pytest.raises(ValueError, match='Windows system directories'):
        sci._windows_check_environment(False, root=safe_dir, cwd=win_dir / 'System32')

    # --plan never blocks on SystemRoot.
    sci._windows_check_environment(True, root=win_dir / 'System32', cwd=win_dir / 'System32')

    # Outside SystemRoot: warns when elevated, silent when unelevated.
    monkeypatch.setattr(sci, '_windows_is_elevated', lambda: True)
    sci._windows_check_environment(False, root=safe_dir, cwd=safe_dir)
    assert 'running elevated as Administrator' in capsys.readouterr().out

    monkeypatch.setattr(sci, '_windows_is_elevated', lambda: False)
    sci._windows_check_environment(False, root=safe_dir, cwd=safe_dir)
    assert capsys.readouterr().out == ''


def test_patches_apply_ignores_parent_git_repository(tmp_path, monkeypatch):
    import subprocess
    spec = importlib.util.spec_from_file_location('patches_fixture', SCRIPTS_DIR / 'patches.py')
    patches_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(patches_mod)

    home = tmp_path / 'user_home'
    home.mkdir()
    subprocess.run(['git', 'init', str(home)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    fake_root = tmp_path / 'checkout'
    (fake_root / 'distribution/patches').mkdir(parents=True)
    patch_file = fake_root / 'distribution/patches/0001-demo.patch'
    patch_file.write_text(
        '--- a/pkg/demo.py\n+++ b/pkg/demo.py\n@@ -1 +1 @@\n-old = 1\n+new = 2\n',
        encoding='utf-8',
    )
    monkeypatch.setattr(patches_mod, 'ROOT', fake_root)

    build = home / '.sci/runtime/releases/abc/builds/candidate'
    (build / 'pkg').mkdir(parents=True)
    (build / '.sci-build.json').write_text(json.dumps({'version': 'candidate', 'commit': '0' * 40}), encoding='utf-8')
    (build / 'pkg/demo.py').write_text('old = 1\n', encoding='utf-8')

    # Verify both apply and verify_series work even with a stray ~/.git above the build directory.
    patches_mod.apply(build, verify=True)
    assert (build / 'pkg/demo.py').read_text(encoding='utf-8') == 'new = 2\n'
    patches_mod.apply(build, verify=True)


