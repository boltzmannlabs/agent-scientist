"""Fail-closed classification and the legacy ~/.sci replacement transaction.

This module never deletes user data on its own initiative. A confirmed legacy
home is moved aside, the caller installs the replacement, and only a successful
installation lets the archive be relocated to its final backup directory. Any
failure restores the legacy home, its launchers and its services as they were.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import sqlite3
import stat
import subprocess
import sys
import time
import uuid

from install_layout import (
    CURRENT_POINTER_REL,
    DISPATCH_REL,
    LEGACY_TRAMPOLINE,
    OWNERSHIP_MARKER,
    OWNERSHIP_TEXT,
    PREVIOUS_DISPATCH_REL,
    PREVIOUS_OWNERSHIP_MARKER,
    RELEASES_REL,
    LauncherPlan,
    atomic_write,
    command_filename,
    is_legacy_sci_launcher,
    restore_file,
    snapshot_file,
)

# The new architecture started at Hermes schema 32. A legacy SCI home predates it.
NEW_ARCH_MIN_SCHEMA_VERSION = 32
NEW_ARCH_TABLES = frozenset({'runtime_epoch', 'session_admissions', 'worker_executions', 'worker_receipts'})
# Only directories the new architecture does not create as well (it also has
# `installs`, `environments` and `cache` in a managed home).
LEGACY_DIR_MARKERS = ('tools', 'venvs', 'science-env', 'science-bioservices-env')
LEGACY_FILE_MARKERS = (Path('plugins/boltzmann/receipt_store.py'), Path('plugins/boltzmann/receipt_cli.py'))


class HomeKind:
    EMPTY = 'EMPTY'
    MANAGED_NEW = 'MANAGED_NEW'
    LEGACY_OLD_SCI = 'LEGACY_OLD_SCI'
    UNKNOWN_AMBIGUOUS = 'UNKNOWN_AMBIGUOUS'


class ProcessKind:
    RUNTIME = 'runtime'      # Legacy SCI processes; --stop-running stops them.
    DEPENDENT = 'dependent'  # Other programs using an interpreter inside the home.
    OTHER = 'other'          # Editors, viewers and transfers that only reference it.


# 'proc' on Linux, 'psutil' elsewhere when installed, otherwise 'unavailable'.
PROCESS_DETECTION = 'proc' if os.path.isdir('/proc') else 'unavailable'


@dataclass(frozen=True)
class HomeInspection:
    kind: str
    home: Path
    new_signals: tuple[str, ...] = field(default_factory=tuple)
    legacy_signals: tuple[str, ...] = field(default_factory=tuple)
    state_db_schema: int | None = None
    incomplete_managed: bool = False
    detail: str = ''

    def to_dict(self) -> dict:
        return {
            'kind': self.kind,
            'home': str(self.home),
            'new_signals': list(self.new_signals),
            'legacy_signals': list(self.legacy_signals),
            'state_db_schema': self.state_db_schema,
            'incomplete_managed': self.incomplete_managed,
            'detail': self.detail,
        }


def _read_database_version(db_path: Path) -> tuple[int | None, bool]:
    """Read the schema version and table names without creating WAL or SHM files."""
    if db_path.is_symlink() or not db_path.is_file():
        return None, False
    try:
        connection = sqlite3.connect(db_path.absolute().as_uri() + '?mode=ro&immutable=1', uri=True)
        try:
            row = connection.execute('SELECT MAX(version) FROM schema_version').fetchone()
            version = int(row[0]) if row and row[0] is not None else None
            tables = {name for (name,) in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        finally:
            connection.close()
    except (sqlite3.Error, ValueError, OSError, TypeError):
        return None, False
    return version, bool(tables & NEW_ARCH_TABLES)


def inspect_home(home: Path, launcher_dirs: Iterable[Path] = ()) -> HomeInspection:
    """Classify an installation home using several independent signals.

    A home is LEGACY_OLD_SCI only when it has no new-architecture signal at
    all and at least one confirmed legacy fingerprint. Any single
    new-architecture signal makes it MANAGED_NEW, so user data is never
    archived or replaced because one marker file went missing. Anything else
    that is not empty is UNKNOWN_AMBIGUOUS and must not be modified.
    """
    home = Path(home)
    if not home.exists() and not home.is_symlink():
        return HomeInspection(HomeKind.EMPTY, home, detail='Home directory does not exist yet.')
    if home.is_symlink() or not home.is_dir():
        return HomeInspection(HomeKind.UNKNOWN_AMBIGUOUS, home, detail=f'{home} exists and is not a regular directory.')
    try:
        entries = list(home.iterdir())
    except OSError as error:
        return HomeInspection(HomeKind.UNKNOWN_AMBIGUOUS, home, detail=f'Cannot read {home}: {error}')
    if not entries:
        return HomeInspection(HomeKind.EMPTY, home, detail='Home directory is empty.')

    new_signals: list[str] = []
    legacy_signals: list[str] = []

    # 1. Ownership markers written by this installer or by the previous prototype.
    for name in (OWNERSHIP_MARKER, PREVIOUS_OWNERSHIP_MARKER):
        marker = home / name
        if marker.is_symlink() or not marker.exists():
            continue
        try:
            if marker.is_file() and marker.read_text(encoding='utf-8') == OWNERSHIP_TEXT:
                new_signals.append(f'ownership:{name}')
            else:
                new_signals.append(f'ownership_unrecognized:{name}')
        except OSError:
            new_signals.append(f'ownership_unreadable:{name}')

    # 2. Runtime layout of the managed architecture.
    if (home / CURRENT_POINTER_REL).exists():
        new_signals.append('runtime/current.json')
    releases = home / RELEASES_REL
    if releases.is_symlink():
        new_signals.append('runtime/releases')
    elif releases.is_dir():
        try:
            if any(child.is_dir() and (release_marker(child) is not None or (child / 'builds').is_dir())
                   for child in releases.iterdir()):
                new_signals.append('runtime/releases/*')
        except OSError:
            new_signals.append('runtime/releases')
    for relative in (DISPATCH_REL, PREVIOUS_DISPATCH_REL):
        if (home / relative).is_file():
            new_signals.append(relative.as_posix())

    # 3. Conversation database schema, read-only. The main home and named
    #    profiles share one generation, so one database is enough evidence.
    schema_version, has_new_tables = _read_database_version(home / 'state.db')
    if schema_version is None and not has_new_tables and (home / 'profiles').is_dir():
        for candidate in sorted((home / 'profiles').glob('*/state.db'))[:5]:
            schema_version, has_new_tables = _read_database_version(candidate)
            if schema_version is not None or has_new_tables:
                break
    if schema_version is not None and (schema_version >= NEW_ARCH_MIN_SCHEMA_VERSION or has_new_tables):
        new_signals.append(f'state.db:schema={schema_version}')

    # 4. Confirmed legacy old-SCI fingerprints.
    for name in LEGACY_DIR_MARKERS:
        if (home / name).is_dir():
            legacy_signals.append(f'dir:{name}')
    for relative in LEGACY_FILE_MARKERS:
        if (home / relative).is_file():
            legacy_signals.append(f'file:{relative.as_posix()}')
    if schema_version is not None and not has_new_tables and schema_version < NEW_ARCH_MIN_SCHEMA_VERSION:
        legacy_signals.append(f'state.db:legacy_schema={schema_version}')
    has_state = (home / 'state.db').is_file() or (home / 'profiles').is_dir()
    if has_state:
        for directory in launcher_dirs:
            launcher = Path(directory) / command_filename('sci')
            if launcher.exists() and is_legacy_sci_launcher(launcher):
                legacy_signals.append(f'launcher:{launcher}')
                break

    if new_signals:
        complete = any(s.startswith('ownership:') for s in new_signals) and 'runtime/current.json' in new_signals
        detail = ('Existing Agent Scientist installation detected. Chats, profiles, logins and files '
                  'are preserved; only the runtime release is updated.')
        if not complete:
            detail += ' Its bookkeeping is incomplete, so the installer also repairs the missing markers.'
        return HomeInspection(HomeKind.MANAGED_NEW, home, tuple(new_signals), tuple(legacy_signals),
                              schema_version, not complete, detail)
    if legacy_signals:
        return HomeInspection(HomeKind.LEGACY_OLD_SCI, home, (), tuple(legacy_signals), schema_version,
                              detail='Confirmed legacy SCI installation. It is archived before the fresh installation.')
    return HomeInspection(HomeKind.UNKNOWN_AMBIGUOUS, home, (), (), schema_version,
                          detail=f'{home} contains files that are neither a legacy SCI installation nor an '
                                 'Agent Scientist installation. Refusing to modify it; move it aside or choose '
                                 'another backup location.')


def release_marker(release_dir: Path) -> Path | None:
    for name in ('.sci-release.json', '.agsci-release.json'):
        marker = release_dir / name
        if marker.is_file():
            return marker
    return None


# ---------------------------------------------------------------- processes

def _own_process_ancestors() -> set[int]:
    """PIDs of this process and its parents: the installer and the shell running it."""
    excluded = set()
    pid = os.getpid()
    while pid > 1 and pid not in excluded:
        excluded.add(pid)
        try:
            with open(f'/proc/{pid}/status', encoding='utf-8') as stream:
                pid = int(next(line.split()[1] for line in stream if line.startswith('PPid:')))
        except (OSError, StopIteration, ValueError, IndexError):
            break
    return excluded


def _environment_targets(environ: str, target: str, prefix: str) -> bool:
    for item in environ.split('\0'):
        if item.startswith(('SCI_HOME=', 'HERMES_HOME=')):
            value = item.split('=', 1)[1].rstrip(os.sep)
            if value == target or value.startswith(prefix):
                return True
    return False


def _classify(cmdline: str, exe: str, env_hit: bool, prefix: str) -> str:
    if env_hit or LEGACY_TRAMPOLINE.search(cmdline):
        return ProcessKind.RUNTIME
    if exe.startswith(prefix):
        # A legacy process names its interpreter inside the home. A program
        # that merely runs an interpreter installed there does not.
        return ProcessKind.RUNTIME if prefix in cmdline else ProcessKind.DEPENDENT
    return ProcessKind.OTHER


def _linux_processes(target: str, prefix: str, excluded: set[int]) -> list[dict]:
    found = []
    for entry in os.listdir('/proc'):
        if not entry.isdigit() or int(entry) in excluded:
            continue
        pid = int(entry)
        try:
            cmdline = Path(f'/proc/{pid}/cmdline').read_bytes().replace(b'\0', b' ').decode('utf-8', 'replace').strip()
        except OSError:
            continue
        if not cmdline:
            continue
        # Each field is read on its own: other users' processes hide some of them.
        exe = cwd = environ = ''
        for name, reader in (('exe', os.readlink), ('cwd', os.readlink)):
            try:
                value = reader(f'/proc/{pid}/{name}')
            except OSError:
                value = ''
            if name == 'exe':
                exe = value[:-len(' (deleted)')] if value.endswith(' (deleted)') else value
            else:
                cwd = value
        try:
            environ = Path(f'/proc/{pid}/environ').read_bytes().decode('utf-8', 'replace')
        except OSError:
            environ = ''
        env_hit = _environment_targets(environ, target, prefix)
        if env_hit or exe.startswith(prefix) or cwd == target or cwd.startswith(prefix) or prefix in cmdline \
                or LEGACY_TRAMPOLINE.search(cmdline):
            found.append({'pid': pid, 'exe': exe, 'cwd': cwd, 'cmdline': cmdline[:200],
                          'kind': _classify(cmdline, exe, env_hit, prefix)})
    return found


def _psutil_processes(target: str, prefix: str, excluded: set[int]) -> list[dict]:
    global PROCESS_DETECTION
    try:
        import psutil
    except ImportError:
        return []
    PROCESS_DETECTION = 'psutil'
    norm = str.lower if os.name == 'nt' else (lambda s: s)
    norm_target = norm(target)
    norm_prefix = norm(prefix)
    found = []
    for process in psutil.process_iter(['pid', 'exe', 'cwd', 'cmdline']):
        pid = process.info['pid']
        if pid in excluded:
            continue
        try:
            raw_cmdline = ' '.join(process.info.get('cmdline') or []).strip()
            cmdline = norm(raw_cmdline)
            exe = norm(process.info.get('exe') or '')
            cwd = norm(process.info.get('cwd') or '')
            if not raw_cmdline:
                continue
            try:
                environ = process.environ()
            except (psutil.Error, OSError):
                environ = {}
            env_hit = any(
                norm(str(environ.get(key) or '')).rstrip(os.sep) == norm_target
                or norm(str(environ.get(key) or '')).startswith(norm_prefix)
                for key in ('SCI_HOME', 'HERMES_HOME')
            )
        except (psutil.Error, OSError):
            continue
        if env_hit or exe.startswith(norm_prefix) or cwd == norm_target or cwd.startswith(norm_prefix) or norm_prefix in cmdline \
                or LEGACY_TRAMPOLINE.search(raw_cmdline):
            found.append({'pid': pid, 'exe': exe, 'cwd': cwd, 'cmdline': raw_cmdline[:200],
                          'kind': _classify(raw_cmdline, exe, env_hit, norm_prefix)})
    return found


def _windows_cim_processes(target: str, prefix: str, excluded: set[int]) -> list[dict]:
    global PROCESS_DETECTION
    ps = shutil.which('powershell.exe') or shutil.which('powershell') or shutil.which('pwsh')
    if not ps:
        return []
    script = (
        "Get-CimInstance Win32_Process | ForEach-Object { "
        "[PSCustomObject]@{ pid = $_.ProcessId; exe = $_.ExecutablePath; cmdline = $_.CommandLine } "
        "} | ConvertTo-Json -Compress"
    )
    try:
        raw = subprocess.check_output([ps, '-NoProfile', '-Command', script], text=True,
                                      stderr=subprocess.DEVNULL, timeout=15)
        rows = json.loads(raw) if raw.strip() else []
    except (OSError, subprocess.SubprocessError, ValueError):
        return []
    if isinstance(rows, dict):
        rows = [rows]
    PROCESS_DETECTION = 'windows-cim'
    norm_prefix = prefix.lower()
    found = []
    for row in rows:
        try:
            pid = int(row.get('pid') or 0)
        except (TypeError, ValueError):
            continue
        if pid <= 0 or pid in excluded:
            continue
        raw_cmdline = str(row.get('cmdline') or '').strip()
        raw_exe = str(row.get('exe') or '').strip()
        cmdline = raw_cmdline.lower()
        exe = raw_exe.lower()
        if exe.startswith(norm_prefix) or norm_prefix in cmdline or LEGACY_TRAMPOLINE.search(raw_cmdline):
            found.append({'pid': pid, 'exe': exe, 'cwd': '', 'cmdline': raw_cmdline[:200],
                          'kind': _classify(raw_cmdline or raw_exe, exe, False, norm_prefix)})
    return found


def find_processes_using_home(home: Path) -> list[dict]:
    """List running programs that execute from, are scoped to, or reference `home`."""
    target = str(Path(home).absolute())
    prefix = target.rstrip(os.sep) + os.sep
    excluded = _own_process_ancestors()
    if os.path.isdir('/proc'):
        return _linux_processes(target, prefix, excluded)
    found = _psutil_processes(target, prefix, excluded)
    if not found and os.name == 'nt' and PROCESS_DETECTION != 'psutil':
        return _windows_cim_processes(target, prefix, excluded)
    return found


def _is_alive(pid: int) -> bool:
    if os.name == 'nt':
        import ctypes
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        try:
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
            if not handle:
                return False
            try:
                exit_code = ctypes.c_uint32()
                if kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                    return exit_code.value == STILL_ACTIVE
                return True
            finally:
                kernel32.CloseHandle(handle)
        except (AttributeError, OSError, ValueError):
            return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True
    if os.path.isdir('/proc'):
        # A process that exited but was not reaped yet by its parent still answers above.
        try:
            with open(f'/proc/{pid}/status', encoding='utf-8') as stream:
                for line in stream:
                    if line.startswith('State:'):
                        return not line.split()[1].startswith('Z')
                    if line.startswith('Tgid:'):
                        break
        except FileNotFoundError:
            return False
        except OSError:
            return True
    return True


def stop_runtime_processes(processes: Iterable[dict], *, timeout: float = 30.0, force: bool = False) -> list[dict]:
    """Ask legacy processes to terminate and return those still alive afterwards.

    Only RUNTIME processes may be passed here. Without `force` nothing is
    killed: a process that ignores SIGTERM is reported so its owner can stop it.
    The legacy background chat service is such a process.
    """
    remaining = [process for process in processes]
    for process in remaining:
        try:
            os.kill(process['pid'], signal.SIGTERM)
        except OSError:
            pass
    deadline = time.monotonic() + timeout
    while True:
        remaining = [process for process in remaining if _is_alive(process['pid'])]
        if not remaining or time.monotonic() >= deadline:
            break
        time.sleep(0.25)
    if remaining and force:
        # The grace period is over; these processes were asked to stop and did not.
        kill_sig = getattr(signal, 'SIGKILL', signal.SIGTERM)
        for process in remaining:
            try:
                os.kill(process['pid'], kill_sig)
            except OSError:
                pass
        deadline = time.monotonic() + 10.0
        while True:
            remaining = [process for process in remaining if _is_alive(process['pid'])]
            if not remaining or time.monotonic() >= deadline:
                break
            time.sleep(0.25)
    return remaining


def describe_processes(lead: str, processes: list[dict]) -> str:
    shown = ', '.join(f"pid {p['pid']}: {p['cmdline'][:70]}" for p in processes[:5])
    more = '' if len(processes) <= 5 else f', and {len(processes) - 5} more'
    return f'{len(processes)} {lead}: {shown}{more}.'


# ------------------------------------------------------------- filesystem

def _is_special_file(path: Path) -> bool:
    """Sockets, FIFOs and devices: they cannot be copied and are skipped."""
    try:
        mode = path.lstat().st_mode
    except OSError:
        return False
    return not (stat.S_ISREG(mode) or stat.S_ISDIR(mode) or stat.S_ISLNK(mode))


def _ignore_special_files(directory: str, names: list[str]) -> set[str]:
    base = Path(directory)
    return {name for name in names if _is_special_file(base / name)}


def remove_tree(path: Path) -> None:
    def retry_writable(function, target, error):
        # Legacy homes contain read-only directories, and Windows trees can
        # contain read-only files that unlink refuses until writable.
        try:
            target_path = Path(target)
            for directory in (target_path, target_path.parent):
                if directory.is_dir() and not directory.is_symlink() \
                        and not os.access(directory, os.R_OK | os.W_OK | os.X_OK):
                    os.chmod(directory, os.stat(directory).st_mode | 0o700)
            if not target_path.is_symlink() and not target_path.is_dir():
                os.chmod(target_path, stat.S_IWRITE | stat.S_IREAD)
            function(target)
        except OSError:
            raise error

    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=retry_writable)
    else:
        shutil.rmtree(path, onerror=lambda function, target, info: retry_writable(function, target, info[1]))


def snapshot_tree(root: Path) -> dict[str, tuple]:
    """Relative path -> file size or link target, for every regular file and link."""
    snapshot: dict[str, tuple] = {}
    for directory, dirnames, filenames in os.walk(root, followlinks=False):
        base = Path(directory)
        for name in filenames:
            path = base / name
            try:
                info = path.lstat()
                relative = path.relative_to(root).as_posix()
                if stat.S_ISREG(info.st_mode):
                    snapshot[relative] = ('file', info.st_size)
                elif stat.S_ISLNK(info.st_mode):
                    snapshot[relative] = ('link', os.readlink(path))
            except OSError:
                continue
        for name in dirnames:
            path = base / name
            try:
                if path.is_symlink():
                    snapshot[path.relative_to(root).as_posix()] = ('link', os.readlink(path))
            except OSError:
                continue
    return snapshot


def database_digests(root: Path) -> dict[str, str]:
    """SHA-256 of every conversation database file below `root`, keyed by relative path."""
    digests = {}
    for directory, _dirnames, filenames in os.walk(root, followlinks=False):
        for name in filenames:
            if not name.startswith('state.db'):
                continue
            path = Path(directory) / name
            try:
                if not stat.S_ISREG(path.lstat().st_mode):
                    continue
                digest = hashlib.sha256()
                with path.open('rb') as stream:
                    for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
                        digest.update(block)
            except OSError:
                continue
            digests[path.relative_to(root).as_posix()] = digest.hexdigest()
    return digests


def database_findings(root: Path) -> list[str]:
    """SQLite quick_check of each archived conversation database. Never writes."""
    findings = []
    profiles = root / 'profiles'
    databases = [root / 'state.db', *sorted(profiles.glob('*/state.db'))] if profiles.is_dir() else [root / 'state.db']
    for database in databases:
        if database.is_symlink() or not database.is_file():
            continue
        try:
            connection = sqlite3.connect(database.absolute().as_uri() + '?mode=ro&immutable=1', uri=True)
            try:
                row = connection.execute('PRAGMA quick_check').fetchone()
            finally:
                connection.close()
        except sqlite3.Error as error:
            findings.append(f'{database.relative_to(root)} could not be checked ({error})')
            continue
        if not row or row[0] != 'ok':
            findings.append(f'{database.relative_to(root)} failed quick_check ({row[0] if row else "no result"})')
    return findings


def estimate_directory_bytes(path: Path) -> int:
    total = 0
    seen: set[tuple[int, int]] = set()
    for directory, _dirnames, filenames in os.walk(path, followlinks=False):
        for name in filenames:
            try:
                info = (Path(directory) / name).lstat()
            except OSError:
                continue
            if not stat.S_ISREG(info.st_mode) or (info.st_dev, info.st_ino) in seen:
                continue
            seen.add((info.st_dev, info.st_ino))
            total += info.st_size
    return total


def same_filesystem(first: Path, second: Path) -> bool:
    def device(path: Path) -> int:
        probe = path.absolute()
        while not probe.exists() and probe != probe.parent:
            probe = probe.parent
        return probe.stat().st_dev
    return device(first) == device(second)


def check_disk_space(target: Path, required_bytes: int) -> None:
    probe = target.absolute()
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    free = shutil.disk_usage(probe).free
    if free < required_bytes:
        raise OSError(
            f'Insufficient disk space at {probe}: {free / 1024 ** 3:.2f} GiB free, '
            f'{required_bytes / 1024 ** 3:.2f} GiB needed. Choose a backup directory on another filesystem.'
        )


# ---------------------------------------------------------------- services

@dataclass(frozen=True)
class LegacyUnit:
    name: str
    path: Path
    system: bool


def default_systemctl(*arguments: str, user: bool = True) -> tuple[bool, str]:
    """Run systemctl when it is available. Returns (ok, output) and never raises."""
    executable = shutil.which('systemctl')
    if not executable:
        return False, 'systemctl is not available'
    command = [executable, *(('--user',) if user else ()), *arguments]
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as error:
        return False, str(error)
    return done.returncode == 0, (done.stdout + done.stderr).strip()


def legacy_units() -> list[LegacyUnit]:
    """systemd units whose Exec lines start the legacy SCI trampolines."""
    units = []
    locations = (
        (Path.home() / '.config/systemd/user', False),
        (Path('/etc/systemd/user'), True),
        (Path('/etc/systemd/system'), True),
    )
    for directory, system in locations:
        try:
            candidates = sorted(directory.glob('*.service'))
        except OSError:
            continue
        for path in candidates:
            if path.is_symlink():
                continue
            try:
                text = path.read_text(encoding='utf-8', errors='replace')
            except OSError:
                continue
            if any(line.lstrip().startswith('Exec') and LEGACY_TRAMPOLINE.search(line)
                   for line in text.splitlines()):
                units.append(LegacyUnit(path.name, path, system))
    return units


class UnitController:
    """Legacy services through systemctl. Tests inject a fake runner."""

    def __init__(self, run: Callable[..., tuple[bool, str]] = default_systemctl):
        self._run = run

    def active(self, names: Iterable[str]) -> list[str]:
        return [name for name in names if self._run('is-active', name)[0]]

    def stop(self, names: Iterable[str]) -> list[str]:
        return [name for name in names if not self._run('stop', name)[0]]

    def start(self, names: Iterable[str]) -> list[str]:
        return [name for name in names if not self._run('start', name)[0]]

    def disable(self, names: Iterable[str]) -> list[str]:
        return [name for name in names if not self._run('disable', name)[0]]

    def enable(self, names: Iterable[str]) -> list[str]:
        return [name for name in names if not self._run('enable', name)[0]]

    def reload(self) -> tuple[bool, str]:
        return self._run('daemon-reload')


# ------------------------------------------------------------ transaction

@dataclass
class LegacyArchive:
    """Move a confirmed legacy home aside and keep it restorable until commit.

    begin()   stop what runs from the home, stop its services, rename the home
              to a sibling directory and copy the launchers that will change.
    rollback() put everything back exactly. Call it after any failed install.
    commit()  only now relocate the archive to its backup directory, verify the
              copy, retire the legacy services and write the backup manifest.
    """

    home: Path
    launcher_dirs: tuple[Path, ...]
    launcher_plan: LauncherPlan
    backup_dir: Path | None = None
    stop_running: bool = False
    force_stop: bool = False
    allow_dependents: bool = False
    units: UnitController = field(default_factory=UnitController)
    same_fs: Callable[[Path, Path], bool] | None = None
    reporter: Callable[[str], None] = print

    active: bool = False
    inspection: HomeInspection | None = None
    stopped_processes: list[dict] = field(default_factory=list)
    dependents_left: list[dict] = field(default_factory=list)
    launcher_snapshots: dict[Path, dict] = field(default_factory=dict)
    staging: Path | None = None
    final: Path | None = None
    archived_home: Path | None = None
    unit_paths: dict[str, Path] = field(default_factory=dict)
    was_active: list[str] = field(default_factory=list)

    def begin(self) -> None:
        if self.active:
            raise RuntimeError('The legacy archive has already begun.')
        home = self.home
        self.inspection = inspect_home(home, self.launcher_dirs)
        if self.inspection.kind != HomeKind.LEGACY_OLD_SCI:
            raise RuntimeError(f'Refused legacy archive for {home}: classification is '
                               f'{self.inspection.kind} ({self.inspection.detail})')

        processes = find_processes_using_home(home)
        by_kind = {kind: [p for p in processes if p['kind'] == kind]
                   for kind in (ProcessKind.RUNTIME, ProcessKind.DEPENDENT, ProcessKind.OTHER)}
        if by_kind[ProcessKind.DEPENDENT] and not self.allow_dependents:
            raise RuntimeError(describe_processes(
                'program(s) use an interpreter installed inside the home but are not SCI', by_kind[ProcessKind.DEPENDENT])
                + ' They stop working once it is replaced. Give them their own runtime first, or rerun '
                  'with --allow-dependents.')
        if by_kind[ProcessKind.OTHER] and not self.stop_running:
            raise RuntimeError(describe_processes('program(s) reference the home', by_kind[ProcessKind.OTHER])
                               + ' Close them, or rerun with --stop-running to leave them running.')
        if by_kind[ProcessKind.RUNTIME] and not self.stop_running:
            raise RuntimeError(describe_processes('legacy SCI process(es) are running', by_kind[ProcessKind.RUNTIME])
                               + ' Stop them, or rerun with --stop-running to stop them gracefully.')

        self.dependents_left = by_kind[ProcessKind.DEPENDENT]
        unit_names = self._stop_services()
        try:
            if by_kind[ProcessKind.RUNTIME]:
                self.reporter(describe_processes('Stopping legacy SCI processes', by_kind[ProcessKind.RUNTIME]))
                alive = stop_runtime_processes(by_kind[ProcessKind.RUNTIME], force=self.force_stop)
                if alive:
                    advice = ' Stop them yourself, then retry.' if self.force_stop \
                        else ' Stop them yourself, then retry, or rerun with --force-stop.'
                    raise RuntimeError(describe_processes(
                        'legacy SCI process(es) did not stop after SIGTERM and were not killed', alive) + advice)
                # A service or a session may have started something meanwhile.
                again = [p for p in find_processes_using_home(home)
                         if p['kind'] in (ProcessKind.RUNTIME, ProcessKind.DEPENDENT)
                         and not (p['kind'] == ProcessKind.DEPENDENT and self.allow_dependents)]
                if again:
                    raise RuntimeError(describe_processes('program(s) started again from the home', again)
                                       + ' Stop them, then retry.')
            self.stopped_processes = by_kind[ProcessKind.RUNTIME]
            self._move_home_aside()
        except BaseException:
            self._restore_services()
            raise

    def _stop_services(self) -> list[str]:
        found = legacy_units()
        system_units = sorted(unit.name for unit in found if unit.system)
        if system_units:
            raise RuntimeError('System-wide legacy SCI services need an administrator: '
                               + ', '.join(system_units) + '. Stop and disable each with '
                               '"sudo systemctl disable --now <unit>", then retry.')
        names = [unit.name for unit in found if not unit.system]
        if names:
            # Stopped and disabled before anything else: systemd would restart a
            # stopped gateway (Restart=always), and an enabled unit would start
            # the legacy runtime against the new home at the next login.
            self.unit_paths = {unit.name: unit.path for unit in found if not unit.system}
            self.was_active = self.units.active(names)
            failed = self.units.stop(names) or self.units.disable(names)
            if failed:
                self._restore_services()
                raise RuntimeError('Could not stop or disable legacy service(s): ' + ', '.join(failed))
            self.reporter(f'Legacy service(s) stopped and disabled: {", ".join(names)}')
        return names

    def _restore_services(self) -> list[str]:
        problems = []
        if self.unit_paths:
            failed = self.units.enable(self.unit_paths) or self.units.start(self.was_active)
            if failed:
                problems.append('Could not restore legacy service(s): ' + ', '.join(failed))
            self.units.reload()
        return problems

    def _move_home_aside(self) -> None:
        home = self.home
        stamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
        final = Path(self.backup_dir).expanduser().absolute() if self.backup_dir \
            else home.parent / f'.sci.legacy-{stamp}'
        if final == home or final.is_relative_to(home):
            raise ValueError(f'The backup directory cannot be inside {home}: {final}')
        if final.is_symlink() or (final.exists() and (not final.is_dir() or any(final.iterdir()))):
            raise FileExistsError(f'The backup directory already exists and is not empty: {final}')
        # Rename to a sibling when the backup lives on another filesystem, so the
        # move stays atomic and the copy happens only after the installation worked.
        staging = final if (self.same_fs or same_filesystem)(home, final.parent) \
            else home.parent / f'.sci.legacy-moving-{stamp}-{uuid.uuid4().hex[:8]}'
        staging.mkdir(parents=True, exist_ok=True, mode=0o700)
        archived_home = staging / 'dot-sci'
        try:
            os.rename(home, archived_home)
        except OSError:
            self._discard(staging)
            raise
        self.active = True
        self.staging, self.final, self.archived_home = staging, final, archived_home
        # Every launcher that the installation will change is copied before the first write.
        copies = staging / 'local-bin'
        copies.mkdir(mode=0o700)
        for change in self.launcher_plan.changes:
            path = change.path
            snapshot = snapshot_file(path)
            if snapshot is None:
                continue
            self.launcher_snapshots[path] = snapshot
            copy = copies / path.name
            if copy.exists() or copy.is_symlink():
                copy = copies / f'{path.parent.name}-{path.name}'
            if snapshot['kind'] == 'symlink':
                os.symlink(snapshot['target'], copy)
            else:
                shutil.copy2(path, copy)
        self.reporter(f'Legacy home moved aside to {archived_home}')

    def rollback(self) -> list[str]:
        """Restore the legacy home, its launchers and its services. Returns problems."""
        if not self.active:
            return []
        self.active = False
        problems = []
        for path, snapshot in self.launcher_snapshots.items():
            try:
                restore_file(path, snapshot)
            except OSError as error:
                problems.append(f'Could not restore launcher {path}: {error}')
        home = self.home
        present = home.exists() or home.is_symlink()
        blockers = self._stop_replacement_processes(home) if present else []
        problems.extend(blockers)
        if blockers:
            # Restoring the legacy data under running new-architecture processes
            # would let them open it, so it stays where it is until they are gone.
            problems.append(f'The legacy home is complete at {self.archived_home}. Stop the programs above, '
                            f'remove {home}, then move it back.')
        else:
            if present:
                if self._created_by_installer(home):
                    # Windows antivirus briefly locks freshly written .git pack files,
                    # so a removal that fails is retried before giving up.
                    last_error: OSError | None = None
                    for _attempt in range(3):
                        try:
                            remove_tree(home)
                            last_error = None
                            break
                        except OSError as remove_error:
                            last_error = remove_error
                            time.sleep(2)
                    if last_error is not None:
                        problems.append(f'Could not remove the incomplete installation {home}: {last_error}')
                else:
                    problems.append(f'{home} was not removed because it does not carry the installer marker.')
            if not home.exists():
                try:
                    os.rename(self.archived_home, home)
                except OSError as error:
                    problems.append(f'The legacy home is complete at {self.archived_home}; '
                                    f'move it back to {home} ({error}).')
        if self.archived_home.exists():
            try:
                self._discard(self.staging, keep={'dot-sci'})
            except OSError as error:
                problems.append(f'Could not remove {self.staging}: {error}')
        else:
            self._discard(self.staging)
        problems.extend(self._restore_services())
        if problems:
            self.reporter('Rollback needs attention:\n  ' + '\n  '.join(problems))
        else:
            self.reporter('Legacy SCI restored. Nothing was changed.')
        return problems

    @staticmethod
    def _stop_replacement_processes(home: Path) -> list[str]:
        """Nothing of the incomplete installation may keep running on the restored home.

        New-architecture code that stays alive would find the legacy database at
        the same path afterwards and could upgrade it behind the user's back.
        """
        running = [p for p in find_processes_using_home(home) if p['kind'] == ProcessKind.RUNTIME]
        if not running:
            return []
        alive = stop_runtime_processes(running, timeout=15.0)
        if not alive:
            return []
        return [describe_processes('program(s) of the incomplete installation did not stop', alive)
                + ' Stop them before using the restored installation: they must not open its data.']

    @staticmethod
    def _created_by_installer(home: Path) -> bool:
        marker = home / OWNERSHIP_MARKER
        try:
            return marker.is_file() and not marker.is_symlink() \
                and marker.read_text(encoding='utf-8') == OWNERSHIP_TEXT
        except OSError:
            return False

    @staticmethod
    def _discard(directory: Path, keep: frozenset[str] = frozenset()) -> None:
        """Remove a directory the archive created, except names listed in `keep`."""
        if not directory.is_dir():
            return
        for child in directory.iterdir():
            if child.name not in keep:
                remove_tree(child)
        if not any(directory.iterdir()):
            directory.rmdir()

    def commit(self) -> dict:
        """Finish after a successful installation. Problems are reported as warnings."""
        if not self.active:
            raise RuntimeError('The legacy archive is not active.')
        warnings = []
        location = self.staging
        if self.staging != self.final:
            problem = self._relocate()
            if problem:
                warnings.append(problem)
            else:
                location = self.final
        self.active = False
        try:
            warnings.extend(f'Archived database {finding}.' for finding in database_findings(location / 'dot-sci'))
        except OSError as error:
            warnings.append(f'The archived databases could not be checked: {error}')
        warnings.extend(self._retire_services(location / 'systemd-user'))
        still_running = [p for p in self.dependents_left if _is_alive(p['pid'])]
        if still_running:
            warnings.append(describe_processes(
                'program(s) still run on an interpreter that was inside the legacy home and will fail on their next start',
                still_running))
        manifest = {
            'archived_at_utc': datetime.now(timezone.utc).isoformat(),
            'original_home': str(self.home),
            'archived_home': str(location / 'dot-sci'),
            'backed_up_launchers': str(location / 'local-bin'),
            'restore': f'Move "{location / "dot-sci"}" back to "{self.home}" and copy the launchers from '
                       f'"{location / "local-bin"}" to their original directories.',
            'inspection': self.inspection.to_dict(),
            'launchers': [{'path': str(change.path), 'action': change.action, 'detail': change.detail}
                          for change in self.launcher_plan.changes],
            'stopped_processes': [p['pid'] for p in self.stopped_processes],
            'retired_services': sorted(self.unit_paths),
            'launchers_left_for_review': list(self.launcher_plan.warnings),
        }
        try:
            atomic_write(location / 'backup-manifest.json', json.dumps(manifest, indent=2) + '\n')
        except OSError as error:
            warnings.append(f'Could not write the backup manifest: {error}')
        return {'backup_dir': str(location), 'warnings': warnings, 'manifest': manifest}

    def _relocate(self) -> str | None:
        """Copy the archive to its backup directory, verify, then drop the sibling."""
        created = False
        try:
            check_disk_space(self.final, estimate_directory_bytes(self.staging))
            self.final.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            created = True
            before = snapshot_tree(self.staging)
            shutil.copytree(self.staging, self.final, symlinks=True,
                            ignore=_ignore_special_files, ignore_dangling_symlinks=True)
            if snapshot_tree(self.final) != before:
                raise RuntimeError('the copy does not match the original')
            digests = database_digests(self.staging)
            if database_digests(self.final) != digests:
                raise RuntimeError('a copied conversation database does not match the original')
        except (OSError, RuntimeError) as error:
            if created and self.final.exists():
                self._discard(self.final)
            self.reporter(f'Backup copy to {self.final} failed ({error}). The legacy home is unchanged '
                          f'at {self.staging}.')
            return f'The legacy home could not be moved to {self.final} ({error}). It is complete at {self.staging}.'
        try:
            # Only now, with the copy verified, is the original removed.
            remove_tree(self.staging)
        except OSError as error:
            self.reporter(f'The legacy home is archived at {self.final}; the original at {self.staging} '
                          f'could not be removed ({error}).')
            return (f'The legacy home is archived and verified at {self.final}, but the original could not be '
                    f'removed from {self.staging} ({error}). Delete it after checking the backup.')
        self.reporter(f'Legacy home archived and verified at {self.final}')
        return None

    def _retire_services(self, archive_dir: Path) -> list[str]:
        warnings = []
        if not self.unit_paths:
            return warnings
        archive_dir.mkdir(mode=0o700, exist_ok=True)
        for name, path in self.unit_paths.items():
            try:
                if not path.is_file():
                    continue
                copy = archive_dir / name
                shutil.copy2(path, copy)
                if copy.read_bytes() != path.read_bytes():
                    raise OSError('the archived copy differs')
                path.unlink()
            except OSError as error:
                warnings.append(f'Legacy service {name} is still installed: {error}')
        ok, output = self.units.reload()
        if not ok:
            warnings.append(f'Run "systemctl --user daemon-reload": {output}')
        return warnings
