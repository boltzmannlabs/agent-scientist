"""Install or upgrade the managed Agent Scientist runtime (~/.sci) and its commands.

The mode is selected by a fail-closed inspection of the home directory:

* Legacy old-SCI ~/.sci: it is moved aside once, never deleted, together with
  its launchers and gateway service. A fresh installation is then built and
  published. Any failure restores the legacy installation as it was.
* Existing Agent Scientist ~/.sci: upgraded in place. Chats, profiles, logins,
  memories and files are not touched. A new runtime release is added under
  runtime/releases and selected through runtime/current.json; the previous
  release stays available for rollback.
* Unknown or ambiguous ~/.sci: nothing is modified.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import uuid

from install import install, plan as build_plan
from install_layout import (
    CURRENT_POINTER_REL,
    DISPATCH_REL,
    MANAGED_COMMANDS,
    OWNERSHIP_MARKER,
    OWNERSHIP_TEXT,
    PRIMARY_COMMAND,
    RELEASE_MARKER,
    RELEASES_REL,
    atomic_write,
    checked_path,
    command_filename,
    launcher_dirs as default_launcher_dirs,
    managed_home,
    plan_launchers,
    restore_file,
    snapshot_file,
    validate_launcher_dirs,
)
import legacy_replace
from legacy_replace import (
    PROCESS_DETECTION,
    HomeInspection,
    HomeKind,
    LegacyArchive,
    ProcessKind,
    UnitController,
    describe_processes,
    inspect_home,
)

ROOT = Path(__file__).resolve().parents[2]
SETUP_REQUIRED = 3  # science_layer.install_status
SOURCE_DIRS = ('bin', 'distribution', 'science', 'tests', 'ui')
SOURCE_FILES = (
    'README.md',
    'LICENSE',
    'pyproject.toml',
    'install-prototype.sh',
    'install-prototype.ps1',
    'install-sci.sh',
    'install-sci.ps1',
    'install-agsci.sh',
    'install-agsci.ps1',
)
IGNORE = shutil.ignore_patterns(
    '.git', '.venv', '__pycache__', '*.pyc', 'node_modules',
    'native', 'native-baseline', '.pytest_cache', '.DS_Store',
)
ACTION_BY_KIND = {
    HomeKind.EMPTY: 'fresh_install',
    HomeKind.LEGACY_OLD_SCI: 'archive_legacy_and_install_fresh',
    HomeKind.MANAGED_NEW: 'upgrade_in_place_keeping_all_user_data',
    HomeKind.UNKNOWN_AMBIGUOUS: 'refuse_nothing_is_modified',
}


class Interrupted(RuntimeError):
    """The installer received SIGTERM or SIGHUP: unwind so a legacy home is restored."""


def say(message: str) -> None:
    try:
        print(message, flush=True)
    except OSError:
        # The terminal may already be gone; the installation must still unwind cleanly.
        pass


def terminate_descendants(*, timeout: float = 10.0) -> None:
    """Stop build helpers that outlive an interrupted installation (Linux)."""
    if not os.path.isdir('/proc'):
        return
    parents: dict[int, int] = {}
    for entry in os.listdir('/proc'):
        if not entry.isdigit():
            continue
        try:
            with open(f'/proc/{entry}/status', encoding='utf-8') as stream:
                parents[int(entry)] = int(next(line.split()[1] for line in stream if line.startswith('PPid:')))
        except (OSError, StopIteration, ValueError, IndexError):
            continue
    family = {os.getpid()}
    while True:
        children = {pid for pid, parent in parents.items() if parent in family} - family
        if not children:
            break
        family |= children
    targets = family - {os.getpid()}

    def alive() -> list[int]:
        remaining = []
        for pid in targets:
            try:
                os.kill(pid, 0)
                remaining.append(pid)
            except ProcessLookupError:
                pass
            except OSError:
                remaining.append(pid)
        return remaining

    for pid in targets:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    deadline = time.monotonic() + timeout
    while alive() and time.monotonic() < deadline:
        time.sleep(0.2)
    for pid in alive():
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


_finishing = 0  # > 0 while a step must not be cut in half
_stop_signals: list[int] = []


def _on_terminate(signum, _frame):
    if _finishing:
        # Half a backup or half a restore would lose data, so the step completes.
        say(f'Received signal {signum}. This step finishes first; the installation stops afterwards.')
        _stop_signals.append(signum)
        return
    raise Interrupted(f'the installer received signal {signum}')


@contextmanager
def finishing_step():
    """Defer stop signals until the step is complete."""
    global _finishing
    _finishing += 1
    try:
        yield
    finally:
        _finishing -= 1


def stage_source(destination: Path) -> None:
    for name in SOURCE_DIRS:
        shutil.copytree(ROOT / name, destination / name, ignore=IGNORE)
    for name in SOURCE_FILES:
        source = ROOT / name
        if source.is_file():
            shutil.copy2(source, destination / name)
    # Patches are applied with git apply against LF sources: a Windows clone may
    # hold them as CRLF, so they land normalized no matter how it checked them out.
    for patch in sorted((destination / 'distribution' / 'patches').rglob('*.patch')):
        data = patch.read_bytes()
        if b'\r' in data:
            patch.write_bytes(data.replace(b'\r\n', b'\n'))


def release_steps(release: Path, version: str, surface: str):
    destination = release / 'distribution'
    return [
        (
            name,
            [
                str(destination / Path(arg).relative_to(ROOT))
                if arg.startswith(str(ROOT) + os.sep)
                else arg
                for arg in argv
            ],
        )
        for name, argv in build_plan(version, surface)
        if name != 'web-typecheck'
    ]


def _mkdir_user(path: Path, *, parents: bool = True, exist_ok: bool = True) -> None:
    """Create a private user directory without triggering CPython 3.13+ protected DACLs on Windows."""
    if os.name == 'nt':
        path.mkdir(parents=parents, exist_ok=exist_ok)
    else:
        path.mkdir(parents=parents, exist_ok=exist_ok, mode=0o700)


def trim_release_build_artifacts(release: Path) -> list[str]:
    """Remove build-only trees from a verified release (never needed at runtime).

    After `web-build`, `verify-source`, and `verify-cli` succeed, compiled UI assets
    already live in `builds/<runtime>/sci-web-dist`, and the pinned upstream reference
    lives once in `~/.sci/cache/upstream/hermes`. Removing build-only directories saves
    ~900 MB per release without touching any runtime code or Python environments.
    """
    removed: list[str] = []
    targets = (
        release / 'distribution' / 'ui' / 'node_modules',
        release / 'distribution' / 'ui' / 'web' / 'node_modules',
        release / 'distribution' / 'ui' / 'apps' / 'shared' / 'node_modules',
        release / 'distribution' / 'ui' / 'apps' / 'ui' / 'node_modules',
        release / 'upstream',
        release / 'cache',
    )
    for target in targets:
        if target.is_symlink() or not target.is_dir():
            continue
        try:
            legacy_replace.remove_tree(target)
            removed.append(target.relative_to(release).as_posix())
        except OSError:
            pass
    return removed


def build_release(
    home: Path,
    surface: str,
    *,
    verbose: bool = False,
    release: Path | None = None,
) -> tuple[Path, str, Path]:
    """Assemble a complete release inside the home. The release is not selected yet.

    The build verifies itself in an isolated scratch state (verify-source and
    verify-cli), so it never opens the user's conversations.
    """
    lock = json.loads((ROOT / 'distribution/upstream.lock.yaml').read_text(encoding='utf-8'))
    version = lock['selected']
    if release is None:
        release = checked_path(checked_path(home / RELEASES_REL) / uuid.uuid4().hex)
    else:
        release = checked_path(release)
    _mkdir_user(release / 'distribution')
    if os.name != 'nt':
        home.chmod(0o700)
    stage_source(release / 'distribution')
    shared_reference = checked_path(home / 'cache' / 'upstream' / 'hermes')
    previous_fast_verify = os.environ.get('SCI_INSTALL_FAST_VERIFY')
    previous_runtime_only = os.environ.get('SCI_INSTALL_RUNTIME_ONLY')
    previous_upstream_ref = os.environ.get('SCI_UPSTREAM_REFERENCE')
    os.environ['SCI_INSTALL_FAST_VERIFY'] = '1'
    os.environ['SCI_INSTALL_RUNTIME_ONLY'] = '1'
    os.environ['SCI_UPSTREAM_REFERENCE'] = str(shared_reference)
    try:
        journal = install(release_steps(release, version, surface), release / 'evidence/installation', verbose=verbose)
    finally:
        for key, prev in (
            ('SCI_INSTALL_FAST_VERIFY', previous_fast_verify),
            ('SCI_INSTALL_RUNTIME_ONLY', previous_runtime_only),
            ('SCI_UPSTREAM_REFERENCE', previous_upstream_ref),
        ):
            if prev is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = prev
    trim_release_build_artifacts(release)
    return release, version, journal


def publish_release(
    home: Path,
    launcher_plan,
    release: Path,
    version: str,
    surface: str,
    *,
    fresh_home: bool,
) -> None:
    """Select the verified release and point every SCI command at it."""
    pointer = checked_path(home / CURRENT_POINTER_REL)
    shim = checked_path(home / DISPATCH_REL)
    entry = release / 'distribution/distribution/scripts/launch.py'
    atomic_write(release / RELEASE_MARKER, json.dumps({'runtime': version, 'surface': surface}) + '\n')

    def provision_mcp(command):
        say('Setting up ToolUniverse, PubMed, ClinicalTrials.gov, Open Targets, and g:Profiler.')
        subprocess.run(command, check=True)

    if fresh_home:
        # First run inside the new home: creates its configuration, skills and workspace.
        subprocess.run([sys.executable, str(entry), '--help'], check=True, stdout=subprocess.DEVNULL)
        provision_mcp([sys.executable, str(entry), '-p', 'main', '--run-module', 'plugins.boltzmann.default_mcps'])

    _mkdir_user(shim.parent)
    atomic_write(shim, (ROOT / 'distribution/scripts' / DISPATCH_REL.name).read_text(encoding='utf-8'))
    previous_pointer = snapshot_file(pointer)
    written: list[tuple[Path, dict | None]] = []
    try:
        atomic_write(pointer, json.dumps({'release': release.name, 'surface': surface}) + '\n')
        for change in launcher_plan.changes:
            written.append((change.path, snapshot_file(change.path)))
            atomic_write(change.path, change.contents, 0o755)
        if not fresh_home:
            # An upgrade keeps the live home untouched until the new release is
            # the selected one. Only then does the new code prepare its MCPs.
            provision_mcp([sys.executable, '-I', str(shim), '-p', 'main', '--run-module',
                           'plugins.boltzmann.default_mcps'])
    except BaseException:
        for path, snapshot in reversed(written):
            try:
                restore_file(path, snapshot)
            except OSError:
                pass
        try:
            restore_file(pointer, previous_pointer)
        except OSError:
            pass
        raise


@dataclass(frozen=True)
class InstallResult:
    home: Path
    shim: Path
    release: Path
    backup_dir: Path | None
    inspection: HomeInspection
    launcher_plan: object
    warnings: tuple[str, ...]


def _repair_marker(home: Path) -> None:
    marker = home / OWNERSHIP_MARKER
    if marker.exists() or marker.is_symlink():
        if marker.is_symlink() or not marker.is_file() \
                or marker.read_text(encoding='utf-8') != OWNERSHIP_TEXT:
            raise ValueError(f'{home} belongs to another installation. Its marker {marker} was not written here.')
        return
    atomic_write(marker, OWNERSHIP_TEXT)


def selected_release(home: Path) -> str | None:
    """Name of the release the SCI commands currently start."""
    pointer = home / CURRENT_POINTER_REL
    if not pointer.is_file() or pointer.is_symlink():
        return None
    try:
        name = json.loads(pointer.read_text(encoding='utf-8')).get('release')
    except (OSError, ValueError):
        return None
    return name if isinstance(name, str) and name else None


def keep_failure_evidence(home: Path, release: Path) -> Path | None:
    """Keep a failed build's logs after its release folder is removed."""
    source = release / 'evidence/installation'
    kept = home / 'runtime/last-failed-installation'
    try:
        if not source.is_dir():
            return None
        if kept.exists() or kept.is_symlink():
            legacy_replace.remove_tree(kept)
        shutil.copytree(source, kept)
        return kept
    except OSError:
        return None


def _is_windows_legacy_shim(name: str, *, include_cmd: bool = True) -> bool:
    lower = name.lower()
    exact = {'sci.exe', 'sci.bat', 'sci.ps1', 'sci.exe__main.py'}
    if include_cmd:
        exact.add('sci.cmd')
    if lower in exact:
        return True
    prefixes = ('agent-sci', 'agent-scientist', 'agsci', 'sci-acp', 'sci-agent')
    if any(lower == p or lower.startswith(p + '-') or lower.startswith(p + '_') for p in prefixes):
        return include_cmd
    if any(lower.startswith(p) and (lower.endswith('.exe') or lower.endswith('.bat') or lower.endswith('.ps1') or lower.endswith('.exe__main.py')) for p in prefixes):
        return True
    return include_cmd and any(lower.startswith(p) and lower.endswith('.cmd') for p in prefixes)


def _retire_legacy_windows_bin(home: Path | None = None) -> None:
    locations: list[tuple[Path, Path, bool]] = []
    local_appdata = os.environ.get('LOCALAPPDATA')
    if local_appdata:
        old_home = Path(local_appdata) / 'sci'
        locations.append((old_home / 'bin', old_home / 'bin.legacy-migrated', True))
    user_local_bin = Path.home() / '.local' / 'bin'
    locations.append((user_local_bin, Path.home() / '.local' / 'bin.legacy-migrated', True))
    if home is not None:
        locations.append((home / 'bin', home / 'bin.legacy-migrated', False))
    for old_bin, migrated_dir, include_cmd in locations:
        try:
            if not old_bin.is_dir():
                continue
            entries = list(old_bin.iterdir())
            candidates = [
                entry for entry in entries
                if _is_windows_legacy_shim(entry.name, include_cmd=include_cmd)
                and (entry.is_file() or (entry.is_symlink() and not entry.is_dir()))
            ]
            if not candidates:
                continue
            migrated_dir.mkdir(parents=True, exist_ok=True)
            for entry in candidates:
                dest = migrated_dir / entry.name
                try:
                    entry.replace(dest)
                except OSError:
                    try:
                        shutil.move(str(entry), str(dest))
                    except OSError:
                        continue
        except OSError:
            pass


def _windows_grant_targets() -> tuple[str, str] | None:
    try:
        whoami = shutil.which('whoami') or shutil.which('whoami.exe')
        if whoami:
            out = subprocess.check_output([whoami, '/user', '/fo', 'csv', '/nh'], text=True,
                                          stderr=subprocess.DEVNULL, timeout=5).strip()
            parts = [part.strip().strip('"') for part in out.split(',')]
            if len(parts) >= 2 and parts[-1].startswith('S-1-'):
                sid = parts[-1]
                return f'*{sid}:(OI)(CI)F', f'*{sid}:F'
    except (OSError, subprocess.SubprocessError):
        pass
    user = os.environ.get('USERNAME')
    domain = os.environ.get('USERDOMAIN')
    principal = f'{domain}\\{user}' if domain and user else user
    return (f'{principal}:(OI)(CI)F', f'{principal}:F') if principal else None


def _windows_grant_target() -> str | None:
    targets = _windows_grant_targets()
    return targets[0] if targets else None


def _windows_is_elevated() -> bool:
    if os.name != 'nt':
        return False
    try:
        import ctypes
        from ctypes import wintypes

        advapi32 = ctypes.windll.advapi32
        kernel32 = ctypes.windll.kernel32
        TOKEN_QUERY = 0x0008
        TokenElevation = 20
        token = wintypes.HANDLE()
        if not advapi32.OpenProcessToken(kernel32.GetCurrentProcess(), TOKEN_QUERY, ctypes.byref(token)):
            return False
        try:
            elevation = wintypes.DWORD()
            returned = wintypes.DWORD()
            if advapi32.GetTokenInformation(
                token, TokenElevation, ctypes.byref(elevation), ctypes.sizeof(elevation), ctypes.byref(returned)
            ):
                return bool(elevation.value)
        finally:
            kernel32.CloseHandle(token)
    except (AttributeError, OSError, ValueError):
        pass
    return False


def _windows_check_environment(plan_only: bool, *, root: Path | None = None, cwd: Path | None = None) -> None:
    if os.name != 'nt' or plan_only:
        return
    win_root = (os.environ.get('SystemRoot') or 'C:\\Windows').replace('\\', '/').rstrip('/').lower()
    for candidate in (root or ROOT.resolve(), cwd or Path.cwd().resolve()):
        norm = str(candidate).replace('\\', '/').rstrip('/').lower()
        if norm == win_root or norm.startswith(win_root + '/'):
            raise ValueError(
                'Do not run or clone Agent Scientist inside Windows system directories (such as System32). '
                'Clone into your user folder instead, e.g. %USERPROFILE%\\sci-hermes-lab\\distribution.'
            )
    if _windows_is_elevated():
        say(
            'Warning: running elevated as Administrator. A normal (non-Administrator) PowerShell is '
            'recommended; permissions will be adjusted automatically for your user account.'
        )


def _windows_post_install_hygiene(home: Path, release: Path | None = None) -> None:
    if os.name != 'nt':
        return
    _retire_legacy_windows_bin(home)
    if not _windows_is_elevated():
        return
    icacls = shutil.which('icacls.exe') or shutil.which('icacls')
    if not icacls:
        return
    resolved = _windows_grant_targets()
    if resolved is None:
        return
    dir_grant, file_grant = resolved
    dir_targets = [
        home,
        home / 'bin',
        home / '.runtime',
        home / '.runtime' / 'gateway-locks',
        home / 'runtime',
        home / 'logs',
        home / 'profiles',
        home / 'skills',
        home / 'workspace',
        home / 'state',
        home / 'cache' / 'formulation-wheels',
    ]
    file_targets: list[Path] = []
    if release is not None:
        dir_targets.extend([
            release,
            release / 'distribution' / 'distribution',
            release / 'builds',
            release / 'environments',
            *(p for p in sorted((release / 'environments').glob('pm-*/*')) if p.is_dir()),
            release / 'evidence' / 'installation',
            release / 'upstream' / 'hermes',
            release / 'distribution',
        ])
        file_targets.extend(sorted((release / 'builds').glob('*/install-stamp.json')))
    local_appdata = os.environ.get('LOCALAPPDATA')
    if local_appdata:
        bootstrap_py = Path(local_appdata) / 'agent-scientist' / 'python-bootstrap'
        if bootstrap_py.is_dir():
            dir_targets.append(bootstrap_py)
    for parent in [home, *(sorted((home / 'profiles').iterdir()) if (home / 'profiles').is_dir() else ())]:
        if not parent.is_dir():
            continue
        if parent != home:
            dir_targets.append(parent)
            if (parent / '.runtime').is_dir():
                dir_targets.append(parent / '.runtime')
        try:
            for child in parent.iterdir():
                if child.is_file() and not child.is_symlink():
                    file_targets.append(child)
        except OSError:
            pass
    for target in dir_targets:
        if target.is_dir():
            try:
                subprocess.run([icacls, str(target), '/inheritance:e', '/grant', dir_grant, '/C', '/Q'],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False, timeout=60)
            except (OSError, subprocess.SubprocessError):
                pass
    for target in file_targets:
        try:
            subprocess.run([icacls, str(target), '/inheritance:e', '/grant', file_grant, '/C', '/Q'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False, timeout=15)
        except (OSError, subprocess.SubprocessError):
            pass


def _windows_release_in_use_via_python(env_python: Path, target: Path) -> bool:
    code = (
        'import os, sys, psutil\n'
        'needle = sys.argv[1].lower()\n'
        'needle_sep = needle.rstrip(os.sep) + os.sep\n'
        'err = getattr(psutil, "Error", OSError)\n'
        'for proc in psutil.process_iter():\n'
        '    try: exe = (proc.exe() or "").lower()\n'
        '    except (err, OSError): exe = ""\n'
        '    try: cwd = (proc.cwd() or "").lower()\n'
        '    except (err, OSError): cwd = ""\n'
        '    try: cmd = " ".join(proc.cmdline() or ()).lower()\n'
        '    except (err, OSError): cmd = ""\n'
        '    if needle_sep in cmd or exe.startswith(needle_sep) or cwd == needle or cwd.startswith(needle_sep):\n'
        '        sys.exit(2)\n'
        'sys.exit(0)\n'
    )
    try:
        done = subprocess.run([str(env_python), '-c', code, str(target)],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
        return done.returncode != 0
    except (OSError, subprocess.SubprocessError):
        return True


def _release_in_use(release: Path) -> bool:
    """True when a running process was started from this release."""
    prefix = str(release)
    if os.path.isdir('/proc'):
        for entry in os.listdir('/proc'):
            if not entry.isdigit():
                continue
            try:
                cmdline = Path(f'/proc/{entry}/cmdline').read_bytes().replace(b'\0', b' ').decode('utf-8', 'replace')
                exe = os.readlink(f'/proc/{entry}/exe')
                cwd = os.readlink(f'/proc/{entry}/cwd')
            except OSError:
                continue
            if prefix in cmdline or exe.startswith(prefix) or cwd == prefix or cwd.startswith(prefix + os.sep):
                return True
        return False
    try:
        import psutil
    except ImportError:
        return os.name == 'nt'
    psutil_error = getattr(psutil, 'Error', OSError)
    norm = str.lower if os.name == 'nt' else (lambda s: s)
    needle = norm(prefix)
    needle_sep = needle + os.sep
    for proc in psutil.process_iter():
        try:
            exe = norm(proc.exe() or '')
        except (psutil_error, OSError):
            exe = ''
        try:
            cwd = norm(proc.cwd() or '')
        except (psutil_error, OSError):
            cwd = ''
        try:
            cmdline = norm(' '.join(proc.cmdline() or ()))
        except (psutil_error, OSError):
            cmdline = ''
        if needle in cmdline or exe.startswith(needle) or cwd == needle or cwd.startswith(needle_sep):
            return True
    return False


def prune_releases(home: Path, keep: set[str], *, in_use=None) -> tuple[list[str], list[str], list[str]]:
    """Remove the releases an update has superseded.

    The selected release and the one selected before it stay, so the update can be
    rolled back. Every other folder under runtime/releases goes: releases published
    by earlier updates, and a build that crashed before it could clean up after
    itself (never published). A folder a running process still uses is kept, and so
    is an unpublished folder touched in the last hour: another install may be
    building it right now. Returns (removed, kept, not removed).
    """
    removed: list[str] = []
    kept: list[str] = []
    failed: list[str] = []
    in_use = in_use or _release_in_use
    releases = home / RELEASES_REL
    if not releases.is_dir() or releases.is_symlink():
        return removed, kept, failed
    for path in sorted(releases.iterdir()):
        if path.name in keep or path.is_symlink() or not path.is_dir():
            continue
        try:
            building = not (path / RELEASE_MARKER).is_file() and time.time() - path.stat().st_mtime < 3600
        except OSError:
            continue
        if building or in_use(path):
            kept.append(path.name)
            continue
        try:
            legacy_replace.remove_tree(path)
            removed.append(path.name)
        except OSError:
            failed.append(path.name)
    return removed, kept, failed


def _build_in_use_checker(release: Path | None, version: str | None = None):
    if os.name != 'nt' or release is None:
        return None
    try:
        import psutil  # noqa: F401
        return None
    except ImportError:
        pass
    for candidate in sorted((release / 'environments').glob('*-science-*/Scripts/python.exe')):
        if candidate.is_file():
            return lambda p, py=candidate: _windows_release_in_use_via_python(py, p)
    if version:
        env_py = release / 'environments' / version / 'Scripts' / 'python.exe'
        if env_py.is_file():
            return lambda p, py=env_py: _windows_release_in_use_via_python(py, p)
    return None


def sweep_superseded_releases(home: Path, *, in_use=None) -> tuple[list[str], list[str], list[str]]:
    """Remove every non-active release folder under `home` that is no longer in use.

    Fail-closed: if no active release is recorded in `runtime/current.json`, nothing is removed.
    """
    current = selected_release(home)
    if not current:
        return [], [], []
    release = home / RELEASES_REL / current
    checker = in_use if in_use is not None else _build_in_use_checker(release if release.is_dir() else None)
    return prune_releases(home, {current}, in_use=checker)


def install_sci(
    home: Path,
    launcher_dirs: tuple[Path, ...],
    surface: str,
    *,
    backup_dir: Path | None = None,
    stop_running: bool = False,
    force_stop: bool = False,
    allow_dependents: bool = False,
    verbose: bool = False,
    keep_previous: bool = False,
    unit_runner=None,
) -> InstallResult:
    """Install or upgrade Agent Scientist at `home` and publish every SCI command."""
    home = Path(home)
    launcher_dirs = tuple(Path(directory) for directory in launcher_dirs)
    stop_running = stop_running or force_stop  # --force-stop implies --stop-running
    checked_path(home)
    validate_launcher_dirs(launcher_dirs)
    launcher_plan = plan_launchers(launcher_dirs, home / DISPATCH_REL)
    warnings = list(launcher_plan.warnings)

    # Every refusal happens here, before anything is moved or written.
    inspection = inspect_home(home, launcher_dirs)
    if inspection.kind == HomeKind.UNKNOWN_AMBIGUOUS:
        raise ValueError(inspection.detail)
    if inspection.kind == HomeKind.MANAGED_NEW:
        _repair_marker(home)

    archive = None
    if inspection.kind == HomeKind.LEGACY_OLD_SCI:
        say(f'Legacy SCI installation found at {home}. It is archived before the fresh installation.')
        archive = LegacyArchive(
            home, launcher_dirs, launcher_plan, backup_dir=backup_dir, stop_running=stop_running,
            force_stop=force_stop, allow_dependents=allow_dependents,
            units=UnitController(unit_runner) if unit_runner is not None else UnitController(),
            reporter=say,
        )
        archive.begin()

    release = None
    selected = False
    previous = None
    try:
        if archive is not None or inspection.kind == HomeKind.EMPTY:
            _mkdir_user(home)
            if os.name != 'nt':
                home.chmod(0o700)
            atomic_write(home / OWNERSHIP_MARKER, OWNERSHIP_TEXT, exclusive=True)
        else:
            say(inspection.detail)
        previous = selected_release(home)
        release = checked_path(checked_path(home / RELEASES_REL) / uuid.uuid4().hex)
        release, version, journal = build_release(home, surface, verbose=verbose, release=release)
        say(f'Verified release {release.name} is ready. Selecting it and publishing the SCI commands.')
        publish_release(home, launcher_plan, release, version, surface,
                        fresh_home=inspection.kind != HomeKind.MANAGED_NEW)
        selected = True
    except BaseException:
        terminate_descendants()
        if release is not None and not selected:
            # This release was never selected, so nothing depends on it. Its log
            # stays: it names the failed step and the cause after the folder is gone.
            kept = keep_failure_evidence(home, release)
            if kept is not None:
                say(f'Build log kept at {kept}')
            if release.exists() or release.is_symlink():
                try:
                    legacy_replace.remove_tree(release)
                except OSError:
                    pass
        if archive is not None:
            with finishing_step():
                problems = archive.rollback()
            if problems:
                say('The legacy installation needs manual attention (see above).')
        raise

    backup = None
    if archive is not None:
        with finishing_step():
            outcome = archive.commit()
        backup = Path(outcome['backup_dir'])
        warnings.extend(outcome['warnings'])
    _windows_post_install_hygiene(home, release=release)
    in_use_checker = _build_in_use_checker(release, version)
    keep_set = {name for name in (release.name, previous if keep_previous else None) if name}
    removed, kept, not_removed = prune_releases(home, keep_set, in_use=in_use_checker)
    for name in removed:
        say(f'Removed superseded release {name}.')
    for name in kept:
        say(f'Kept old release folder {name}: it is still in use or being built.')
    for name in not_removed:
        say(f'Could not remove old release folder {name}; it can be deleted by hand.')
    return InstallResult(home, home / DISPATCH_REL, release, backup, inspection, launcher_plan, tuple(warnings))


def offer_quick_setup(shim: Path, *, non_interactive: bool) -> None:
    retry = f'Run {PRIMARY_COMMAND} setup --quick when you are ready.'
    if non_interactive:
        say(retry)
        return
    interactive = sys.stdin.isatty() and sys.stdout.isatty()
    if not interactive and os.name == 'nt':
        # The installer ran without a console of its own (scheduled task, SSH,
        # hidden window): pop a visible console so Quick Setup can be completed
        # interactively, like a double-click install would.
        try:
            subprocess.Popen([sys.executable, '-I', str(shim), '-p', 'main', 'setup', '--quick'],
                             creationflags=subprocess.CREATE_NEW_CONSOLE,
                             cwd=str(shim.parent))
            say('Quick Setup opened in a new window — sign in to Boltzmann there.')
        except OSError as error:
            say(f'Could not open the Quick Setup window. {error} {retry}')
        return
    if not interactive:
        say(retry)
        return
    launcher = [sys.executable, '-I', str(shim), '-p', 'main']
    try:
        result = subprocess.run([*launcher, 'setup', '--quick'], check=False)
        if result.returncode:
            say(f'Quick Setup ended with exit {result.returncode}. {retry}')
    except KeyboardInterrupt:
        say(f'\nQuick Setup interrupted. {retry}')
    except OSError as error:
        say(f'Could not open Quick Setup. {error} {retry}')


def describe_plan(home: Path, launcher_dirs: tuple[Path, ...], surface: str, backup_dir: str | None) -> dict:
    """Everything the installation would do, without writing anything."""
    inspection = inspect_home(home, launcher_dirs)
    plan = {
        'home': str(home),
        'runtime': str(home / RELEASES_REL),
        'launcher_dirs': [str(directory) for directory in launcher_dirs],
        'commands': [command_filename(name) for name, _ in MANAGED_COMMANDS],
        'launcher_interpreter': sys.executable,
        'surface': surface,
        'action': ACTION_BY_KIND[inspection.kind],
        'inspection': inspection.to_dict(),
        'process_detection': PROCESS_DETECTION,
    }
    try:
        validate_launcher_dirs(launcher_dirs)
        launchers = plan_launchers(launcher_dirs, home / DISPATCH_REL)
    except ValueError as error:
        plan['launcher_error'] = str(error)
        launchers = None
    if launchers is not None:
        plan['launcher_changes'] = [
            {'path': str(change.path), 'action': change.action, 'detail': change.detail}
            for change in launchers.changes
        ]
        plan['launcher_warnings'] = list(launchers.warnings)
    if inspection.kind == HomeKind.LEGACY_OLD_SCI:
        processes = legacy_replace.find_processes_using_home(home)
        destination = Path(backup_dir).expanduser().absolute() if backup_dir \
            else home.parent / '.sci.legacy-<timestamp>'
        plan['legacy'] = {
            'processes': {
                kind: [{'pid': p['pid'], 'command': p['cmdline'][:120]}
                       for p in processes if p['kind'] == kind]
                for kind in (ProcessKind.RUNTIME, ProcessKind.DEPENDENT, ProcessKind.OTHER)
            },
            'services': [unit.name + (' (system-wide)' if unit.system else '') for unit in legacy_replace.legacy_units()],
            'backup_dir': str(destination),
            'backup_by_instant_rename': legacy_replace.same_filesystem(home, destination.parent),
        }
    return plan


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--surface', choices=('cli', 'web', 'desktop'), default='web')
    parser.add_argument('--plan', action='store_true', help='Show what would happen without writing anything.')
    parser.add_argument('--backup-dir', default=None,
                        help='Where the legacy ~/.sci is archived. Default: ~/.sci.legacy-<timestamp> '
                             '(instant rename). Use a directory on another filesystem when disk space is tight.')
    parser.add_argument('--stop-running', action='store_true',
                        help='Stop legacy SCI processes gracefully and leave unrelated programs running.')
    parser.add_argument('--force-stop', action='store_true',
                        help='Also stop legacy SCI processes that ignore the graceful request (after 30 seconds). '
                             'Implies --stop-running.')
    parser.add_argument('--allow-dependents', action='store_true',
                        help='Continue although other programs use an interpreter inside the legacy home.')
    parser.add_argument('--non-interactive', '--no-setup', action='store_true',
                        help='Install without opening Quick Setup.')
    parser.add_argument('--verbose', action='store_true',
                        help='Stream every build line to the console instead of the quiet one-line-per-step view.')
    parser.add_argument('--keep-previous', action='store_true',
                        help='Keep the previous release folder on disk for manual rollback instead of pruning it.')
    args = parser.parse_args(argv)
    home = managed_home()
    launcher_dirs = default_launcher_dirs(home)

    if args.plan:
        print(json.dumps(describe_plan(home, launcher_dirs, args.surface, args.backup_dir), indent=2))
        return 0
    try:
        _windows_check_environment(args.plan)
    except ValueError as error:
        say(f'\nAgent Scientist installation stopped. {error}')
        return 1
    if sys.version_info < (3, 11):
        parser.error('Python 3.11 or newer is required.')
    if not shutil.which('git'):
        parser.error('Git is required to install the pinned Hermes runtime.')

    # Heavy downloads persist across releases: a rerun must not repeat gigabytes.
    persistent = home / 'cache'
    os.environ.setdefault('npm_config_store_dir', str(persistent / 'pnpm-store'))
    os.environ.setdefault('UV_CACHE_DIR', str(persistent / 'uv'))
    for name in ('SIGTERM', 'SIGHUP'):
        number = getattr(signal, name, None)
        if number is not None:
            signal.signal(number, _on_terminate)
    try:
        result = install_sci(
            home, launcher_dirs, args.surface,
            verbose=args.verbose,
            backup_dir=Path(args.backup_dir) if args.backup_dir else None,
            stop_running=args.stop_running or args.force_stop,
            force_stop=args.force_stop,
            allow_dependents=args.allow_dependents,
            keep_previous=args.keep_previous,
        )
    except Interrupted as error:
        say(f'\nAgent Scientist installation stopped. {error}')
        return 1
    except KeyboardInterrupt:
        say('\nAgent Scientist installation stopped. Interrupted.')
        return 130
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        say(f'\nAgent Scientist installation stopped. {error}')
        return 1

    primary = launcher_dirs[0] / command_filename(PRIMARY_COMMAND)
    say(f'\nAgent Scientist is installed. Launch with {primary}.')
    say('Commands: ' + ', '.join(command for command, _ in MANAGED_COMMANDS))
    for change in result.launcher_plan.changes:
        if change.action in ('retarget', 'rewrite'):
            say(f'  {change.path}: now starts this runtime ({change.detail})')
    say(f'Home: {result.home}')
    say(f'Release: {result.release.name} ({args.surface})')
    if result.backup_dir is not None:
        say(f'Legacy SCI archived at: {result.backup_dir}')
        if os.name == 'nt':
            say('To restore it: move its dot-sci directory back to %USERPROFILE%\\.sci.')
        else:
            say('To restore it: move its dot-sci directory back to ~/.sci and copy local-bin back to ~/.local/bin.')
    say(f'Installation record: {result.release / "evidence/installation/install.json"}')
    path_entries = os.environ.get('PATH', '').split(os.pathsep)
    if os.name == 'nt':
        norm_entries = {entry.rstrip('\\/').lower() for entry in path_entries}
        in_path = str(launcher_dirs[0]).rstrip('\\/').lower() in norm_entries
    else:
        in_path = str(launcher_dirs[0]) in path_entries
    if not in_path and not (os.name == 'nt' and os.environ.get('SCI_INSTALLER_MANAGES_PATH') == '1'):
        say(f'Note: add {launcher_dirs[0]} to your PATH to use the {PRIMARY_COMMAND} command.')
    for warning in result.warnings:
        say(f'Warning: {warning}')
    try:
        origin = subprocess.check_output(['git', '-C', str(ROOT), 'remote', 'get-url', 'origin'],
                                         text=True, stderr=subprocess.DEVNULL).strip()
        try:
            branch = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', '--abbrev-ref', 'HEAD'],
                                             text=True, stderr=subprocess.DEVNULL).strip()
        except (OSError, subprocess.CalledProcessError):
            branch = ''
        if not branch or branch == 'HEAD':
            branch = 'main'
        try:
            commit = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', '--short', 'HEAD'],
                                             text=True, stderr=subprocess.DEVNULL).strip()
        except (OSError, subprocess.CalledProcessError):
            commit = ''
        source_record = {'url': origin, 'branch': branch}
        if commit:
            source_record['commit'] = commit
        atomic_write(home / 'update-source.json',
                     json.dumps(source_record, indent=2) + '\n')
    except (OSError, subprocess.CalledProcessError):
        pass  # a checkout without an origin simply records nothing
    if _stop_signals:
        say('A stop signal was received during the final backup step. The installation is complete; '
            'Quick Setup was skipped.')
        _windows_post_install_hygiene(home, release=None)
        return 0
    offer_quick_setup(result.shim, non_interactive=args.non_interactive)
    _windows_post_install_hygiene(home, release=None)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
