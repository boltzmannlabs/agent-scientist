"""Tests for the pure-stdlib legacy /update migration bridge (sci_cli/update_completion.py)."""

from __future__ import annotations

from datetime import datetime
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def _bridge_path() -> Path:
    for parent in Path(__file__).resolve().parents:
        candidate = parent / 'sci_cli' / 'update_completion.py'
        if candidate.is_file():
            return candidate
    from plugins.boltzmann.host import prototype_root

    candidate = prototype_root() / 'distribution' / 'sci_cli' / 'update_completion.py'
    if candidate.is_file():
        return candidate
    raise RuntimeError('sci_cli/update_completion.py not found')


BRIDGE = _bridge_path()


def _load_bridge():
    spec = importlib.util.spec_from_file_location('sci_legacy_update_bridge_fixture', BRIDGE)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(spec.name, None)
    return module


def _assert_run_completion_contract(result: dict, expected_update_id: str, proc_returncode: int) -> None:
    """Mirror the exact assertions made by legacy run_completion()."""
    assert result['schema'] == 1
    assert result['update_id'] == expected_update_id
    assert result['exit_code'] == proc_returncode
    receipt = result.get('receipt')
    if proc_returncode == 0:
        assert isinstance(receipt, dict)
        assert receipt['update_id'] == expected_update_id
        assert receipt['outcome'] == 'success'
        finished_at = receipt.get('finished_at')
        assert isinstance(finished_at, str) and finished_at
        parsed = datetime.fromisoformat(finished_at)
        assert parsed.tzinfo is not None
    else:
        assert receipt is None


def _write_installer_stub(root: Path, *, exit_code: int, record_path: Path | None = None) -> None:
    installer = root / 'distribution' / 'scripts' / 'install_sci.py'
    installer.parent.mkdir(parents=True, exist_ok=True)
    record_literal = repr(str(record_path)) if record_path is not None else 'None'
    installer.write_text(
        f"""import json
import os
from pathlib import Path
import sys

record_target = {record_literal}
if record_target is not None:
    Path(record_target).write_text(
        json.dumps({{
            "argv": sys.argv[1:],
            "cwd": os.getcwd(),
            "env": dict(os.environ),
        }}),
        encoding="utf-8",
    )
print("stub install_sci ran", flush=True)
raise SystemExit({exit_code})
""",
        encoding='utf-8',
    )


def test_bridge_success_with_isolated_interpreter_and_clean_env(tmp_path):
    root = tmp_path / 'checkout'
    root.mkdir()
    observed_path = tmp_path / 'observed_installer.json'
    _write_installer_stub(root, exit_code=0, record_path=observed_path)

    old_home = tmp_path / 'legacy_sci_home'
    old_home.mkdir()
    req_path = tmp_path / 'request.json'
    res_path = tmp_path / 'result.json'
    req_path.write_text(
        json.dumps({
            'schema': 1,
            'source': str(root),
            'home': str(old_home),
            'receipt': {'update_id': 'upd-legacy-001'},
            'windows_resume': None,
            'pm_receipt': {'manager': 'uv', 'status': 'skipped'},
        }),
        encoding='utf-8-sig',
    )

    env = dict(os.environ)
    env.update({
        'PYTHONHOME': str(tmp_path / 'bad-pythonhome'),
        'PYTHONPATH': str(tmp_path / 'bad-pythonpath'),
        'VIRTUAL_ENV': str(tmp_path / 'bad-venv'),
        'SCI_HOME': str(tmp_path / 'bad-sci-home'),
        'HERMES_HOME': str(tmp_path / 'bad-hermes-home'),
        'BRIDGE_PRESERVED_VAR': 'keep-me',
    })

    proc = subprocess.run(
        [
            sys.executable,
            '-I',
            '-S',
            '-u',
            '-X',
            f'pycache_prefix={tmp_path / "bytecode"}',
            str(BRIDGE),
            str(req_path),
            str(res_path),
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert proc.returncode == 0, proc.stderr
    assert 'v0.1' in proc.stdout
    assert 'v0.23.1' in proc.stdout
    assert '~/.sci.legacy-<timestamp>' in proc.stdout
    assert 'stub install_sci ran' in proc.stdout

    observed = json.loads(observed_path.read_text(encoding='utf-8'))
    assert observed['argv'] == ['--non-interactive', '--stop-running']
    assert Path(observed['cwd']).resolve() == root.resolve()
    for stripped_key in ('PYTHONHOME', 'PYTHONPATH', 'VIRTUAL_ENV', 'SCI_HOME', 'HERMES_HOME'):
        assert stripped_key not in observed['env']
    assert observed['env'].get('BRIDGE_PRESERVED_VAR') == 'keep-me'

    result = json.loads(res_path.read_text(encoding='utf-8'))
    _assert_run_completion_contract(result, 'upd-legacy-001', proc.returncode)
    assert result['windows_resume'] is None
    assert result['pm_receipt'] == {'manager': 'uv', 'status': 'skipped'}


def test_bridge_failure_writes_correlated_result_and_recovery_instructions(tmp_path):
    root = tmp_path / 'checkout'
    root.mkdir()
    _write_installer_stub(root, exit_code=2)

    req_path = tmp_path / 'request.json'
    res_path = tmp_path / 'result.json'
    req_path.write_text(
        json.dumps({
            'schema': 1,
            'source': str(root),
            'home': str(tmp_path / 'legacy_home'),
            'receipt': {'update_id': 'upd-legacy-fail-2'},
            'windows_resume': None,
            'pm_receipt': None,
        }),
        encoding='utf-8',
    )

    proc = subprocess.run(
        [sys.executable, '-I', '-S', '-u', str(BRIDGE), str(req_path), str(res_path)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert proc.returncode == 2
    if os.name == 'nt':
        assert 'install-sci.ps1 --stop-running' in proc.stdout
    else:
        assert './install-sci.sh --stop-running' in proc.stdout

    result = json.loads(res_path.read_text(encoding='utf-8'))
    _assert_run_completion_contract(result, 'upd-legacy-fail-2', proc.returncode)
    assert result['windows_resume'] is None
    assert result['pm_receipt'] is None


def test_bridge_unexpected_exception_writes_exit_1_result(tmp_path):
    req_path = tmp_path / 'request.json'
    res_path = tmp_path / 'result.json'
    # Missing required 'source' and 'home' keys triggers an unexpected KeyError.
    req_path.write_text(
        json.dumps({
            'schema': 1,
            'receipt': {'update_id': 'upd-legacy-exc'},
            'pm_receipt': {'manager': 'none'},
        }),
        encoding='utf-8',
    )

    proc = subprocess.run(
        [sys.executable, '-I', '-S', '-u', str(BRIDGE), str(req_path), str(res_path)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert proc.returncode == 1
    result = json.loads(res_path.read_text(encoding='utf-8'))
    _assert_run_completion_contract(result, 'upd-legacy-exc', proc.returncode)
    assert result['windows_resume'] is None
    assert result['pm_receipt'] == {'manager': 'none'}


def test_windows_legacy_bin_cleanup_moves_only_legacy_shims(tmp_path, monkeypatch):
    bridge = _load_bridge()

    old_home = tmp_path / 'LocalAppData' / 'sci'
    managed_home = tmp_path / 'UserProfile' / '.sci'
    old_bin = old_home / 'bin'
    old_bin.mkdir(parents=True)

    legacy_names = (
        'sci.exe',
        'sci.cmd',
        'sci.bat',
        'agent-sci.exe',
        'agent-sci.cmd',
        'agent-scientist.exe',
        'agent-scientist.cmd',
        'SCI.BAT',
    )
    for name in legacy_names:
        (old_bin / name).write_text(f'legacy {name}', encoding='utf-8')

    (old_bin / 'python.exe').write_text('keep me', encoding='utf-8')
    (old_bin / 'custom-tool.cmd').write_text('keep me too', encoding='utf-8')
    (old_bin / 'subdir').mkdir()

    moved = bridge.cleanup_legacy_windows_bin(old_home, managed_home=managed_home)
    migrated_dir = old_home / 'bin.legacy-migrated'

    assert migrated_dir.is_dir()
    assert sorted(p.name for p in moved) == sorted(legacy_names)
    for name in legacy_names:
        assert not (old_bin / name).exists()
        assert (migrated_dir / name).is_file()

    assert (old_bin / 'python.exe').is_file()
    assert (old_bin / 'custom-tool.cmd').is_file()
    assert (old_bin / 'subdir').is_dir()

    # Same-home guard: if old_home resolves to ~/.sci, nothing is moved.
    same_home = tmp_path / 'UserProfile' / '.sci'
    same_bin = same_home / 'bin'
    same_bin.mkdir(parents=True)
    (same_bin / 'sci.cmd').write_text('managed launcher', encoding='utf-8')
    assert bridge.cleanup_legacy_windows_bin(same_home, managed_home=managed_home) == []
    assert (same_bin / 'sci.cmd').is_file()
    assert not (same_home / 'bin.legacy-migrated').exists()

    # Missing bin directory is a safe no-op.
    assert bridge.cleanup_legacy_windows_bin(tmp_path / 'nonexistent', managed_home=managed_home) == []

    # OSError resilience: a locked file does not prevent moving remaining shims.
    locked_home = tmp_path / 'LockedLocalAppData' / 'sci'
    locked_bin = locked_home / 'bin'
    locked_bin.mkdir(parents=True)
    (locked_bin / 'sci.exe').write_text('locked', encoding='utf-8')
    (locked_bin / 'sci.cmd').write_text('unlocked', encoding='utf-8')

    real_replace = Path.replace
    real_move = shutil.move

    def flaky_replace(self: Path, target: Path):
        if self.name == 'sci.exe':
            raise PermissionError('simulated file lock')
        return real_replace(self, target)

    def flaky_move(src: str, dst: str, *args, **kwargs):
        if Path(src).name == 'sci.exe':
            raise PermissionError('simulated file lock')
        return real_move(src, dst, *args, **kwargs)

    monkeypatch.setattr(Path, 'replace', flaky_replace)
    monkeypatch.setattr(shutil, 'move', flaky_move)

    partial = bridge.cleanup_legacy_windows_bin(locked_home, managed_home=managed_home)
    assert [p.name for p in partial] == ['sci.cmd']
    assert (locked_bin / 'sci.exe').is_file()
    assert (locked_home / 'bin.legacy-migrated' / 'sci.cmd').is_file()


def test_windows_installer_command_selection_and_recovery_text(tmp_path, monkeypatch, capsys):
    bridge = _load_bridge()
    root = tmp_path / 'checkout'
    root.mkdir()
    ps1 = root / 'install-sci.ps1'
    ps1.write_text('# stub ps1\n', encoding='utf-8')

    monkeypatch.setattr(
        shutil,
        'which',
        lambda name: 'C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe' if name == 'powershell' else None,
    )
    cmd = bridge.build_installer_command(root, os_name='nt', python_exe='C:\\Python311\\python.exe')
    assert cmd == [
        'C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe',
        '-NoProfile',
        '-ExecutionPolicy',
        'Bypass',
        '-File',
        str(ps1),
        '--non-interactive',
        '--stop-running',
    ]

    monkeypatch.setattr(
        shutil,
        'which',
        lambda name: 'C:\\Program Files\\PowerShell\\7\\pwsh.exe' if name == 'pwsh' else None,
    )
    cmd_pwsh = bridge.build_installer_command(root, os_name='nt', python_exe='C:\\Python311\\python.exe')
    assert cmd_pwsh[0] == 'C:\\Program Files\\PowerShell\\7\\pwsh.exe'

    monkeypatch.setattr(shutil, 'which', lambda name: None)
    cmd_fallback = bridge.build_installer_command(root, os_name='nt', python_exe='C:\\Python311\\python.exe')
    assert cmd_fallback == [
        'C:\\Python311\\python.exe',
        str(root / 'distribution' / 'scripts' / 'install_sci.py'),
        '--non-interactive',
        '--stop-running',
    ]

    bridge._print_recovery_instructions(root, 2, os_name='nt')
    out = capsys.readouterr().out
    assert 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\install-sci.ps1 --stop-running' in out


def test_bridge_clears_windows_resume_on_success_and_preserves_on_failure(tmp_path):
    root_ok = tmp_path / 'checkout_ok'
    root_ok.mkdir()
    _write_installer_stub(root_ok, exit_code=0)

    req_ok = tmp_path / 'request_ok.json'
    res_ok = tmp_path / 'result_ok.json'
    resume_payload = {'profiles': ['default'], 'gateways': [{'profile': 'default'}]}
    req_ok.write_text(
        json.dumps({
            'schema': 1,
            'source': str(root_ok),
            'home': str(tmp_path / 'home_ok'),
            'receipt': {'update_id': 'upd-win-ok'},
            'windows_resume': resume_payload,
            'pm_receipt': None,
        }),
        encoding='utf-8',
    )

    proc_ok = subprocess.run(
        [sys.executable, '-I', '-S', '-u', str(BRIDGE), str(req_ok), str(res_ok)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_ok.returncode == 0, proc_ok.stderr
    result_ok = json.loads(res_ok.read_text(encoding='utf-8'))
    _assert_run_completion_contract(result_ok, 'upd-win-ok', 0)
    assert result_ok['windows_resume'] is None

    root_fail = tmp_path / 'checkout_fail'
    root_fail.mkdir()
    _write_installer_stub(root_fail, exit_code=2)

    req_fail = tmp_path / 'request_fail.json'
    res_fail = tmp_path / 'result_fail.json'
    req_fail.write_text(
        json.dumps({
            'schema': 1,
            'source': str(root_fail),
            'home': str(tmp_path / 'home_fail'),
            'receipt': {'update_id': 'upd-win-fail'},
            'windows_resume': resume_payload,
            'pm_receipt': None,
        }),
        encoding='utf-8',
    )

    proc_fail = subprocess.run(
        [sys.executable, '-I', '-S', '-u', str(BRIDGE), str(req_fail), str(res_fail)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc_fail.returncode == 2
    result_fail = json.loads(res_fail.read_text(encoding='utf-8'))
    _assert_run_completion_contract(result_fail, 'upd-win-fail', 2)
    assert result_fail['windows_resume'] == resume_payload


def test_cleanup_all_legacy_windows_bins_checks_local_appdata_and_spawns_deferred(tmp_path, monkeypatch):
    bridge = _load_bridge()

    managed_home = tmp_path / 'UserProfile' / '.sci'
    managed_bin = managed_home / 'bin'
    managed_bin.mkdir(parents=True)
    (managed_bin / 'sci.cmd').write_text('managed launcher', encoding='utf-8')

    local_appdata = tmp_path / 'AppData' / 'Local'
    legacy_bin = local_appdata / 'sci' / 'bin'
    legacy_bin.mkdir(parents=True)
    locked_exe = legacy_bin / 'sci.exe'
    unlocked_cmd = legacy_bin / 'sci.cmd'
    locked_exe.write_text('locked zipapp', encoding='utf-8')
    unlocked_cmd.write_text('old cmd', encoding='utf-8')

    real_replace = Path.replace
    real_move = shutil.move

    def flaky_replace(self: Path, target: Path):
        if self.name == 'sci.exe':
            raise PermissionError('simulated file lock')
        return real_replace(self, target)

    def flaky_move(src: str, dst: str, *args, **kwargs):
        if Path(src).name == 'sci.exe':
            raise PermissionError('simulated file lock')
        return real_move(src, dst, *args, **kwargs)

    monkeypatch.setattr(Path, 'replace', flaky_replace)
    monkeypatch.setattr(shutil, 'move', flaky_move)

    spawned_calls = []

    def fake_spawn(pairs, *, os_name=None, python_exe=None):
        spawned_calls.append((list(pairs), os_name))
        return True

    monkeypatch.setattr(bridge, '_spawn_deferred_windows_shim_cleanup', fake_spawn)

    # Even when old_home == managed_home (~/.sci), %LOCALAPPDATA%\sci\bin is still retired.
    moved, locked = bridge.cleanup_all_legacy_windows_bins(
        managed_home,
        managed_home=managed_home,
        local_appdata=str(local_appdata),
        os_name='nt',
    )

    assert [p.name for p in moved] == ['sci.cmd']
    assert (managed_bin / 'sci.cmd').is_file()
    assert not (managed_home / 'bin.legacy-migrated').exists()
    assert (local_appdata / 'sci' / 'bin.legacy-migrated' / 'sci.cmd').is_file()

    expected_dest = local_appdata / 'sci' / 'bin.legacy-migrated' / 'sci.exe'
    assert locked == [(locked_exe, expected_dest)]
    assert spawned_calls == [([(locked_exe, expected_dest)], 'nt')]


def test_deferred_windows_shim_cleanup_script_moves_pairs_under_isolated_python(tmp_path):
    bridge = _load_bridge()

    src_dir = tmp_path / 'Local' / 'sci' / 'bin'
    dst_dir = tmp_path / 'Local' / 'sci' / 'bin.legacy-migrated'
    src_dir.mkdir(parents=True)
    src = src_dir / 'sci.exe'
    dst = dst_dir / 'sci.exe'
    src.write_text('legacy exe payload', encoding='utf-8')

    proc = subprocess.run(
        [
            sys.executable,
            '-I',
            '-S',
            '-c',
            bridge._DEFERRED_WINDOWS_SHIM_CLEANUP_SCRIPT,
            json.dumps([[str(src), str(dst)]]),
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert proc.returncode == 0, proc.stderr
    assert not src.exists()
    assert dst.is_file()
    assert dst.read_text(encoding='utf-8') == 'legacy exe payload'
