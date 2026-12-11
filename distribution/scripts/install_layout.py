"""Single source of truth for the managed Agent Scientist (~/.sci) layout.

Only definitions and small filesystem helpers live here. Installer policy is in
install_sci.py; the legacy replacement transaction is in legacy_replace.py.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import re
import shlex
import stat
import sys
import time
from tempfile import NamedTemporaryFile

HOME_DIR_NAME = '.sci'
# Previous prototype generation. It is recognized so that its state is never
# mistaken for a legacy installation and its launcher can be retargeted.
PREVIOUS_HOME_DIR_NAME = '.agentsci'

OWNERSHIP_MARKER = '.sci-install'
PREVIOUS_OWNERSHIP_MARKER = '.agsci-install'
OWNERSHIP_TEXT = 'Agent Scientist managed installation\n'

RELEASE_MARKER = '.sci-release.json'
PREVIOUS_RELEASE_MARKER = '.agsci-release.json'
CURRENT_POINTER_REL = Path('runtime/current.json')
RELEASES_REL = Path('runtime/releases')
DISPATCH_REL = Path('bin/sci_dispatch.py')
PREVIOUS_DISPATCH_REL = Path('bin/agsci_dispatch.py')

PRIMARY_COMMAND = 'sci'
MANAGED_LAUNCHER_HEADER = 'Agent Scientist managed launcher'

# Public commands of this runtime and the fixed arguments each one dispatches.
# sci-acp and sci-agent keep the meaning of the legacy commands: the ACP stdio
# server and the legacy runner, both native entry points of the pinned runtime.
MANAGED_COMMANDS = (
    ('sci', ()),
    ('agent-sci', ()),
    ('agent-scientist', ()),
    ('sci-acp', ('--run-module', 'acp_adapter.entry')),
    ('sci-agent', ('--run-module', 'run_agent')),
)
MANAGED_COMMAND_NAMES = frozenset(name for name, _ in MANAGED_COMMANDS)

# `agsci` was the previous prototype's command. A fresh installation never
# creates it. An existing managed `agsci` launcher is retargeted to this
# runtime so that no command keeps starting a previous generation.
ALIAS_COMMANDS = ('agsci',)

# Legacy old-SCI trampolines: <checkout>/.sci/bin/{sci,agent-sci,sci-acp,sci-agent}.
LEGACY_TRAMPOLINE = re.compile(
    r'[\\/]\.sci[\\/]bin[\\/](?:sci|agent-sci|sci-acp|sci-agent)(?![\w.-])'
)
# A whole command word: <any path>/.sci/bin/sci or agent-sci and nothing else.
_LEGACY_TRAMPOLINE_WORD = re.compile(r'^(?:[^|&;<>()\n]*[\\/])?\.sci[\\/]bin[\\/](?:sci|agent-sci)$')
_LEGACY_LAUNCHER_MARKERS = ('sci_cli.main', 'sci_cli._launchers', 'Perception_agent')


def managed_home() -> Path:
    return Path.home() / HOME_DIR_NAME


def launcher_dirs(home: Path) -> tuple[Path, ...]:
    """Directories that hold this runtime's launchers, primary first."""
    if os.name == 'nt':
        return (home / 'bin', Path.home() / '.local' / 'bin')
    return (Path.home() / '.local' / 'bin',)


def report_only_launcher_dirs() -> tuple[Path, ...]:
    """Legacy launchers can also be system-wide; they need an administrator."""
    return (Path('/usr/local/bin'),) if os.name != 'nt' else ()


def command_filename(name: str) -> str:
    return f'{name}.cmd' if os.name == 'nt' else name


def checked_path(path: Path) -> Path:
    if any(component.is_symlink() for component in (path, *path.parents)):
        raise ValueError(f'Symbolic-link installation paths are unsupported. {path}')
    return path


def atomic_write(path: Path, contents: str | bytes, mode: int = 0o600, *, exclusive: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    binary = isinstance(contents, bytes)
    with NamedTemporaryFile(mode='wb' if binary else 'w', encoding=None if binary else 'utf-8',
                            dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            if os.name != 'nt' or mode != 0o600:
                os.chmod(temporary, mode)
            stream.write(contents)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        if exclusive:
            os.link(temporary, path)
        else:
            for attempt in range(6):
                try:
                    os.replace(temporary, path)
                    break
                except PermissionError:
                    if os.name != 'nt' or attempt == 5:
                        raise
                    time.sleep(0.05 * (attempt + 1))
    finally:
        temporary.unlink(missing_ok=True)


def launcher_script(shim: Path, extra_args: tuple[str, ...] = (), *, python_exe: str | None = None) -> str:
    exe = python_exe or sys.executable
    if os.name == 'nt':
        quoted = ''.join(f' "{arg.replace("%", "%%")}"' for arg in extra_args)
        return (
            f'@echo off\n'
            f'REM {MANAGED_LAUNCHER_HEADER}\n'
            f'"{exe.replace("%", "%%")}" -I "{str(shim).replace("%", "%%")}"{quoted} %*\n'
        )
    prefix = ' '.join(shlex.quote(arg) for arg in extra_args)
    tail = f' {prefix} "$@"' if prefix else ' "$@"'
    return (
        f'#!/bin/sh\n'
        f'# {MANAGED_LAUNCHER_HEADER}\n'
        f'exec {shlex.quote(exe)} -I {shlex.quote(str(shim))}{tail}\n'
    )


def release_marker_path(release_dir: Path) -> Path | None:
    for name in (RELEASE_MARKER, PREVIOUS_RELEASE_MARKER):
        candidate = release_dir / name
        if candidate.exists():
            return candidate
    return None


def ownership_marker_path(home: Path) -> Path | None:
    for name in (OWNERSHIP_MARKER, PREVIOUS_OWNERSHIP_MARKER):
        candidate = home / name
        if candidate.exists():
            return candidate
    return None


def is_managed_launcher(path: Path) -> bool:
    """Return True for a regular launcher file written by an Agent Scientist installer."""
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        return False
    try:
        text = path.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return False
    return MANAGED_LAUNCHER_HEADER in text


def is_legacy_sci_launcher(path: Path, _seen: frozenset[Path] = frozenset()) -> bool:
    """Return True for a launcher or link known to start the legacy SCI runtime."""
    path = Path(path)
    if path in _seen:
        return False
    if path.is_symlink():
        try:
            target = os.readlink(path)
        except OSError:
            return False
        if not os.path.isabs(target) and not any(sep in target for sep in ('/', '\\')):
            # Legacy installs publish `agent-scientist -> agent-sci`.
            return target in MANAGED_COMMAND_NAMES or is_legacy_sci_launcher(path.parent / target, _seen | {path})
        return bool(LEGACY_TRAMPOLINE.search(target)) or any(m in target for m in _LEGACY_LAUNCHER_MARKERS)
    if not path.is_file():
        return False
    try:
        text = path.read_text(encoding='utf-8', errors='replace')
    except OSError:
        return False
    if MANAGED_LAUNCHER_HEADER in text:
        return False
    return bool(LEGACY_TRAMPOLINE.search(text)) or any(m in text for m in _LEGACY_LAUNCHER_MARKERS)


@dataclass(frozen=True)
class LegacyWrapper:
    """A user launcher of the form `exec <...>/.sci/bin/sci ARGS "$@"`."""

    path: Path
    arguments: tuple[str, ...]


def snapshot_file(path: Path) -> dict | None:
    """Capture a launcher exactly as it is now so a rollback can put it back."""
    path = Path(path)
    if path.is_symlink():
        try:
            return {'kind': 'symlink', 'target': os.readlink(path)}
        except OSError:
            return None
    if path.is_file():
        try:
            return {'kind': 'file', 'bytes': path.read_bytes(), 'mode': stat.S_IMODE(path.stat().st_mode)}
        except OSError:
            return None
    return None


def restore_file(path: Path, snapshot: dict | None) -> None:
    """Restore a launcher. No snapshot means it did not exist before."""
    path = Path(path)
    if snapshot is None:
        path.unlink(missing_ok=True)
    elif snapshot['kind'] == 'symlink':
        path.unlink(missing_ok=True)
        os.symlink(snapshot['target'], path)
    else:
        atomic_write(path, snapshot['bytes'], snapshot['mode'])


def parse_legacy_wrapper(path: Path) -> LegacyWrapper | None:
    """Recognize a simple legacy profile wrapper such as `sci -p work`.

    Only that exact single-command shape is rewritten. A launcher with shell
    expansions or several commands returns None and is left for manual review.
    """
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        return None
    try:
        text = path.read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError):
        return None
    if MANAGED_LAUNCHER_HEADER in text:
        return None
    command = None
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        if command is not None:
            return None
        command = stripped
    if command is None or not command.startswith('exec '):
        return None
    try:
        tokens = shlex.split(command)
    except ValueError:
        return None
    if len(tokens) < 3 or not _LEGACY_TRAMPOLINE_WORD.fullmatch(tokens[1]) or tokens[-1] != '$@':
        return None
    arguments = tuple(tokens[2:-1])
    if any('$' in argument or '`' in argument for argument in arguments):
        return None
    return LegacyWrapper(path, arguments)


@dataclass(frozen=True)
class LauncherChange:
    path: Path
    contents: str
    action: str  # install | replace | retarget | rewrite
    detail: str


@dataclass(frozen=True)
class LauncherPlan:
    changes: tuple[LauncherChange, ...]
    warnings: tuple[str, ...]


def validate_launcher_dirs(launcher_dirs: tuple[Path, ...]) -> None:
    """Refuse to overwrite any command that belongs to an unrelated program."""
    for directory in launcher_dirs:
        if directory.exists():
            checked_path(directory)
        for name in MANAGED_COMMAND_NAMES:
            path = directory / command_filename(name)
            if not path.exists() and not path.is_symlink():
                continue
            if is_managed_launcher(path) or is_legacy_sci_launcher(path):
                continue
            raise ValueError(f'The command path is already occupied by an unrelated program. {path}')


def plan_launchers(launcher_dirs: tuple[Path, ...], shim: Path) -> LauncherPlan:
    """Compute every launcher write without touching the filesystem."""
    changes: list[LauncherChange] = []
    warnings: list[str] = []
    seen: set[Path] = set()
    for position, directory in enumerate(launcher_dirs):
        primary = position == 0
        if not primary and not directory.is_dir():
            continue
        for name, arguments in MANAGED_COMMANDS:
            path = directory / command_filename(name)
            if path in seen:
                continue
            seen.add(path)
            exists = path.exists() or path.is_symlink()
            if primary or exists:
                action = 'replace' if exists else 'install'
                changes.append(LauncherChange(path, launcher_script(shim, arguments), action, name))
        for name in ALIAS_COMMANDS:
            path = directory / command_filename(name)
            if path in seen:
                continue
            seen.add(path)
            if is_managed_launcher(path):
                changes.append(LauncherChange(path, launcher_script(shim), 'retarget', name))
            elif path.exists() or path.is_symlink():
                warnings.append(f'Left {path} untouched: it is not an Agent Scientist launcher.')
        if not directory.is_dir():
            continue
        for path in sorted(directory.iterdir()):
            if path in seen or path.is_dir():
                continue
            wrapper = parse_legacy_wrapper(path)
            if wrapper is not None:
                detail = f'{path.name} {shlex.join(wrapper.arguments)}'.strip()
                changes.append(LauncherChange(path, launcher_script(shim, wrapper.arguments), 'rewrite', detail))
            elif not is_managed_launcher(path) and is_legacy_sci_launcher(path):
                warnings.append(
                    f'{path} still starts the legacy SCI runtime and has an unrecognized format. '
                    'Review or remove it before using that installation.'
                )
    for directory in report_only_launcher_dirs():
        if not directory.is_dir():
            continue
        for name in sorted(MANAGED_COMMAND_NAMES):
            path = directory / name
            try:
                legacy = path.is_file() and is_legacy_sci_launcher(path)
            except OSError:
                legacy = False
            if legacy:
                warnings.append(
                    f'{path} is a system-wide legacy SCI launcher. An administrator must remove or '
                    'replace it; it takes precedence when it precedes {0} in PATH.'.format(
                        launcher_dirs[0] if launcher_dirs else '~/.local/bin'
                    )
                )
    return LauncherPlan(tuple(changes), tuple(warnings))
