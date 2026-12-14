"""Files a command changed on the owning machine, found by modification time.

The record of a specialist's outputs used to depend on the tool. A file written with the file
tool, or one that executed code reported, was recorded; a file written from the terminal was
not, so it could not be handed to the next specialist. After a tool that can write, the
directories it could have written to are scanned for files modified while it ran.

The scan is bounded and never follows a symbolic link: it visits a fixed number of directory
entries for a limited time and reports a limited number of files.
"""
from collections import deque
import os
import re
import time
from pathlib import Path

SKIP = frozenset({'.git', 'node_modules', '__pycache__', '.venv', 'venv', '.cache', '.mypy_cache',
                  '.pytest_cache', '.ruff_cache'})
ENTRY_BUDGET = 40_000  # directory entries visited per scan
FILE_BUDGET = 200  # files reported per scan
BYTE_BUDGET = 1 << 30  # bytes hashed per scan
TIME_BUDGET = 5.0  # seconds per scan
FILE_LIMIT = 256 * 1024 * 1024  # the largest artifact an assignment can verify
SYSTEM_ROOTS = frozenset({'/', '/tmp'})  # exactly these: other processes write there too
BROAD_SYSTEM = ('/var', '/usr', '/etc', '/dev', '/proc', '/sys', '/run', '/opt')  # and everything below …
SHARED_MEMORY = '/dev/shm'  # … except this one: a common place for scratch directories
_PATH_LIKE = re.compile(r'[/.~]')


def _broad_system(root):
    """A system place other processes write to, where a command's outputs cannot be told apart."""
    under = [place for place in BROAD_SYSTEM if root.is_relative_to(Path(place))]
    return bool(under) and not (under == ['/dev'] and root.is_relative_to(Path(SHARED_MEMORY)))


def command_roots(command, cwd, *, limit=8):
    """Directories a command names: one that exists, or the existing parent of a file it names.
    Broad system places are left out, because other processes write there."""
    home = str(Path.home().resolve())
    roots = []
    for piece in re.split(r'\s+', command or '')[1:]:
        token = piece.strip('\'"`')
        token = re.split(r'[=;|&<>]', token)[-1]
        token = re.sub(r':[0-9]+$', '', token)  # sed-style addresses
        if not token or not _PATH_LIKE.search(token):
            continue
        try:
            path = Path(os.path.expanduser(token))
            path = (path if path.is_absolute() else Path(cwd) / path).resolve()
        except OSError:
            continue
        if path.is_dir():
            candidates = [path]
        else:
            candidates = [path.parent]
        for root in candidates:
            if (str(root) in SYSTEM_ROOTS or root == Path(home) or root == Path(cwd).resolve()
                    or str(root) in roots or len(root.parts) < 3 or _broad_system(root)
                    or not root.is_dir()):
                continue
            roots.append(str(root))
            if len(roots) >= limit:
                return roots
    return roots


def changed(roots, started, *, exclude=()):
    """Regular files under *roots* whose modification time is not before *started* (epoch seconds).
    Walks breadth-first so shallow writes are found before large subtrees exhaust the budget, and
    returns smallest files first so the byte budget goes to many files rather than one."""
    found, seen, entries = [], set(), 0
    excluded = set()
    for place in exclude:
        if not place:
            continue
        try:
            excluded.add(str(Path(place).resolve()))
        except OSError:
            continue
    deadline = time.monotonic() + TIME_BUDGET
    queue = deque()
    for root in roots:
        if not root:
            continue
        try:
            resolved = str(Path(root).resolve())
        except OSError:
            continue
        if resolved not in seen:
            seen.add(resolved)
            queue.append(resolved)

    while queue and len(found) < FILE_BUDGET and entries <= ENTRY_BUDGET and time.monotonic() <= deadline:
        folder = queue.popleft()
        try:
            with os.scandir(folder) as listing:
                for entry in listing:
                    entries += 1
                    if entries > ENTRY_BUDGET or len(found) >= FILE_BUDGET or time.monotonic() > deadline:
                        break
                    try:
                        if entry.is_symlink():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            if entry.name not in SKIP and entry.path not in excluded and entry.path not in seen:
                                seen.add(entry.path)
                                queue.append(entry.path)
                            continue
                        if not entry.is_file(follow_symlinks=False):
                            continue
                        info = entry.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if info.st_mtime >= started and info.st_size <= FILE_LIMIT:
                        found.append((info.st_size, entry.path))
        except OSError:
            continue
    files, total = [], 0
    for size, path in sorted(found):
        if total + size > BYTE_BUDGET:
            break
        total += size
        files.append(path)
    return sorted(files)
