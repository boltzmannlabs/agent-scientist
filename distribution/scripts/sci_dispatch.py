"""Resolve the selected managed Agent Scientist release under ~/.sci."""

import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys


def _release_marker(release: Path) -> Path | None:
    for name in ('.sci-release.json', '.agsci-release.json'):
        marker = release / name
        if marker.is_file() and not marker.is_symlink():
            return marker
    return None


_WINDOWS = os.name == 'nt'


def _start(command: list[str]) -> None:
    """Hand over to the selected release's launcher."""
    if not _WINDOWS:
        os.execv(sys.executable, command)
    # Windows cannot replace a process: os.execv starts the command and exits at
    # once, so the shell prompts again before the command has finished and never
    # sees its exit status. Wait for the command instead. The command handles
    # Ctrl+C itself, so this process only notes the interrupt and keeps waiting.
    signal.signal(signal.SIGINT, lambda *_: None)
    raise SystemExit(subprocess.call(command))


def main():
    home = Path(__file__).absolute().parent.parent

    # Optional per-home dev checkout link ONLY when explicitly placed inside this home.
    linked = home / 'runtime/checkout.json'
    if linked.exists():
        if any(path.is_symlink() for path in (home, linked.parent, linked)):
            raise ValueError('The checkout link cannot use symbolic links.')
        checkout = Path(json.loads(linked.read_text(encoding='utf-8'))['checkout'])
        entry = checkout / 'distribution/scripts/launch.py'
        if not checkout.is_absolute() or checkout.resolve() != checkout or not entry.is_file():
            raise ValueError('The linked Agent Scientist checkout is unavailable.')
        _start([sys.executable, '-E', '-s', str(entry), '--linked-agsci', *sys.argv[1:]])

    pointer = home / 'runtime/current.json'
    if any(path.is_symlink() for path in (home, pointer.parent, pointer)):
        raise ValueError('The managed home or release pointer is a symbolic link.')
    generation = json.loads(pointer.read_text(encoding='utf-8'))['release']
    if not isinstance(generation, str) or not re.fullmatch(r'[0-9a-f]{32}', generation):
        raise ValueError('Invalid Agent Scientist release identity.')
    release = home / 'runtime/releases' / generation
    entry = release / 'distribution/distribution/scripts/launch.py'
    marker = _release_marker(release)
    if marker is None or not entry.is_file() or any(
        path.is_symlink() for path in (entry, *entry.parents, marker)
    ):
        raise ValueError('The selected Agent Scientist release is incomplete.')
    _start([sys.executable, '-E', '-s', str(entry), *sys.argv[1:]])


if __name__ == '__main__':
    try:
        main()
    except (KeyError, ValueError, OSError) as error:
        raise SystemExit(f'Could not start sci. {error}')
