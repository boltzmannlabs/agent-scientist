"""Pure-stdlib legacy /update migration bridge for Agent Scientist v0.1 checkouts.

Every shipped version of legacy boltzmannlabs/Agent-Scientist invokes:
    <root>/sci_cli/update_completion.py <request.json> <result.json>
using ``sys.executable -I -S -u -X pycache_prefix=...`` right after updating the
working tree. Because of ``-I -S``, this script MUST depend strictly on the
Python standard library with no third-party imports or ``site`` assumptions.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import traceback
from typing import Any

ENV_KEYS_TO_STRIP = (
    'PYTHONHOME',
    'PYTHONPATH',
    'VIRTUAL_ENV',
    'SCI_HOME',
    'HERMES_HOME',
)

_WINDOWS_EXACT_SHIMS = frozenset({'sci.exe', 'sci.cmd', 'sci.bat', 'sci.ps1', 'sci.exe__main.py'})
_WINDOWS_PREFIX_SHIMS = ('agent-sci', 'agent-scientist', 'agsci', 'sci-acp', 'sci-agent')


def _say(message: str) -> None:
    try:
        print(message, flush=True)
    except OSError:
        pass


def build_clean_env(
    base_env: dict[str, str] | None = None,
    *,
    os_name: str | None = None,
) -> dict[str, str]:
    """Return a copy of the environment without legacy Python/SCI home overrides."""
    env = dict(os.environ if base_env is None else base_env)
    platform_name = os.name if os_name is None else os_name
    if platform_name == 'nt':
        strip_upper = {key.upper() for key in ENV_KEYS_TO_STRIP}
        for key in [existing for existing in env if existing.upper() in strip_upper]:
            env.pop(key, None)
    else:
        for key in ENV_KEYS_TO_STRIP:
            env.pop(key, None)
    return env


def build_installer_command(
    root: Path,
    *,
    os_name: str | None = None,
    python_exe: str | None = None,
) -> list[str]:
    """Build the managed installer command for the current platform."""
    platform_name = os.name if os_name is None else os_name
    executable = sys.executable if python_exe is None else python_exe
    install_py = root / 'distribution' / 'scripts' / 'install_sci.py'

    if platform_name == 'nt':
        install_ps1 = root / 'install-sci.ps1'
        ps = shutil.which('powershell') or shutil.which('pwsh')
        if ps and install_ps1.is_file():
            return [
                ps,
                '-NoProfile',
                '-ExecutionPolicy',
                'Bypass',
                '-File',
                str(install_ps1),
                '--non-interactive',
                '--stop-running',
            ]
    return [
        executable,
        str(install_py),
        '--non-interactive',
        '--stop-running',
    ]


def _is_legacy_windows_shim(name: str) -> bool:
    lower = name.lower()
    if lower in _WINDOWS_EXACT_SHIMS:
        return True
    return lower.startswith(_WINDOWS_PREFIX_SHIMS)


_DEFERRED_WINDOWS_SHIM_CLEANUP_SCRIPT = """
import json, os, shutil, sys, time
pairs = json.loads(sys.argv[1])
for _ in range(60):
    pending = []
    for src, dst in pairs:
        if not os.path.exists(src):
            continue
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            os.replace(src, dst)
        except OSError:
            try:
                shutil.move(src, dst)
            except OSError:
                pending.append((src, dst))
    if not pending:
        break
    pairs = pending
    time.sleep(0.5)
""".strip()


def _cleanup_single_windows_bin(
    old_home: Path,
    target_home: Path,
) -> tuple[list[Path], list[tuple[Path, Path]]]:
    """Move legacy Windows CLI shims out of one old_home/bin into bin.legacy-migrated."""
    try:
        if old_home.resolve() == target_home.resolve():
            return [], []
    except OSError:
        return [], []

    old_bin = old_home / 'bin'
    try:
        if not old_bin.is_dir():
            return [], []
        entries = list(old_bin.iterdir())
    except OSError:
        return [], []

    candidates = [
        entry
        for entry in entries
        if _is_legacy_windows_shim(entry.name)
        and (entry.is_file() or (entry.is_symlink() and not entry.is_dir()))
    ]
    if not candidates:
        return [], []

    migrated_dir = old_home / 'bin.legacy-migrated'
    try:
        migrated_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        return [], []

    moved: list[Path] = []
    locked: list[tuple[Path, Path]] = []
    for entry in candidates:
        dest = migrated_dir / entry.name
        try:
            entry.replace(dest)
            moved.append(dest)
        except OSError:
            try:
                shutil.move(str(entry), str(dest))
                moved.append(dest)
            except OSError:
                locked.append((entry, dest))
    return moved, locked


def cleanup_legacy_windows_bin(
    old_home: Path,
    *,
    managed_home: Path | None = None,
) -> list[Path]:
    """Move stale legacy Windows CLI shims out of old_home/bin after migration.

    On Windows, legacy installs often lived under %LOCALAPPDATA%\\sci with
    %LOCALAPPDATA%\\sci\\bin on PATH. Moving those shims into
    old_home/bin.legacy-migrated prevents them from shadowing the newly
    installed %USERPROFILE%\\.sci\\bin\\sci.cmd.
    """
    target_home = managed_home if managed_home is not None else (Path.home() / '.sci')
    moved, _ = _cleanup_single_windows_bin(old_home, target_home)
    return moved


def _spawn_deferred_windows_shim_cleanup(
    pairs: list[tuple[Path, Path]],
    *,
    os_name: str | None = None,
    python_exe: str | None = None,
) -> bool:
    """Spawn a detached stdlib worker on Windows to retry moving locked legacy shims."""
    platform_name = os.name if os_name is None else os_name
    if not pairs or platform_name != 'nt':
        return False
    executable = sys.executable if python_exe is None else python_exe
    payload = json.dumps([[str(src), str(dst)] for src, dst in pairs])
    creationflags = (
        getattr(subprocess, 'DETACHED_PROCESS', 0)
        | getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0)
        | getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    )
    try:
        subprocess.Popen(
            [executable, '-I', '-S', '-c', _DEFERRED_WINDOWS_SHIM_CLEANUP_SCRIPT, payload],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            creationflags=creationflags,
        )
        return True
    except OSError:
        return False


def cleanup_all_legacy_windows_bins(
    old_home: Path,
    *,
    managed_home: Path | None = None,
    local_appdata: str | None = None,
    schedule_deferred: bool = True,
    os_name: str | None = None,
) -> tuple[list[Path], list[tuple[Path, Path]]]:
    """Clean legacy shims from both old_home and %LOCALAPPDATA%\\sci, deferring locked files."""
    target_home = managed_home if managed_home is not None else (Path.home() / '.sci')
    effective_local_appdata = os.environ.get('LOCALAPPDATA') if local_appdata is None else local_appdata

    homes: list[Path] = [old_home]
    if effective_local_appdata:
        homes.append(Path(effective_local_appdata) / 'sci')

    seen: set[Path] = set()
    moved: list[Path] = []
    locked: list[tuple[Path, Path]] = []
    for candidate_home in homes:
        try:
            key = candidate_home.resolve()
        except OSError:
            key = candidate_home
        if key in seen:
            continue
        seen.add(key)
        home_moved, home_locked = _cleanup_single_windows_bin(candidate_home, target_home)
        moved.extend(home_moved)
        locked.extend(home_locked)

    if schedule_deferred and locked:
        _spawn_deferred_windows_shim_cleanup(locked, os_name=os_name)
    return moved, locked


def _normalize_exit_code(rc: int | None, *, os_name: str | None = None) -> int:
    if rc == 0:
        return 0
    if rc is None:
        return 1
    platform_name = os.name if os_name is None else os_name
    code = int(rc)
    if platform_name != 'nt' and (code < 0 or code > 255):
        if code < 0:
            code = (128 + (-code)) & 0xFF
        else:
            code = code & 0xFF
        return code or 1
    return code or 1


def write_result_atomic(result_path: Path, payload: dict[str, Any]) -> None:
    """Atomically write the completion result JSON via a temporary sibling file."""
    result_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = result_path.with_name(f'.{result_path.name}.{os.getpid()}.tmp')
    encoded = json.dumps(payload, indent=2) + '\n'
    try:
        tmp_path.write_text(encoded, encoding='utf-8')
        tmp_path.replace(result_path)
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _print_recovery_instructions(root: Path, exit_code: int, *, os_name: str | None = None) -> None:
    platform_name = os.name if os_name is None else os_name
    _say(f'\nAutomatic migration failed (exit code {exit_code}). To finish upgrading manually, run:')
    if platform_name == 'nt':
        _say(f'  cd /d "{root}"')
        _say('  powershell -NoProfile -ExecutionPolicy Bypass -File .\\install-sci.ps1 --stop-running')
    else:
        _say(f'  cd {shlex.quote(str(root))} && ./install-sci.sh --stop-running')


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    if len(args) < 2:
        print('Usage: update_completion.py <request.json> <result.json>', file=sys.stderr, flush=True)
        return 1

    request_path = Path(args[0])
    result_path = Path(args[1])

    update_id: Any = None
    windows_resume: Any = None
    pm_receipt: Any = None
    exit_code = 1
    receipt: dict[str, Any] | None = None

    try:
        request = json.loads(request_path.read_text(encoding='utf-8-sig'))
        if isinstance(request, dict):
            windows_resume = request.get('windows_resume')
            pm_receipt = request.get('pm_receipt')
            req_receipt = request.get('receipt')
            if isinstance(req_receipt, dict):
                update_id = req_receipt.get('update_id')

        root = Path(request['source']).expanduser()
        update_id = request['receipt']['update_id']
        old_home = Path(request['home']).expanduser()

        _say('Upgrading from legacy Agent Scientist v0.1 to the new managed v0.23.1 architecture under ~/.sci.')
        _say('Your existing ~/.sci directory will be safely archived to ~/.sci.legacy-<timestamp> (nothing will be deleted).')

        env = build_clean_env()
        command = build_installer_command(root)
        proc = subprocess.run(command, cwd=str(root), env=env, check=False)
        rc = proc.returncode

        if rc == 0:
            if os.name == 'nt':
                cleanup_all_legacy_windows_bins(old_home)
            windows_resume = None
            exit_code = 0
            receipt = {
                'update_id': update_id,
                'finished_at': datetime.now(timezone.utc).isoformat(),
                'outcome': 'success',
            }
        else:
            exit_code = _normalize_exit_code(rc)
            receipt = None
            _print_recovery_instructions(root, exit_code)
    except KeyboardInterrupt:
        _say('\nLegacy update migration interrupted.')
        exit_code = 130
        receipt = None
    except Exception as exc:
        _say(f'\nUnexpected error during legacy update migration: {exc}')
        traceback.print_exc()
        exit_code = 1
        receipt = None
    finally:
        write_result_atomic(
            result_path,
            {
                'schema': 1,
                'update_id': update_id,
                'exit_code': exit_code,
                'receipt': receipt,
                'windows_resume': windows_resume,
                'pm_receipt': pm_receipt,
            },
        )

    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())
