"""Resolve the selected managed release without relying on the development checkout."""

import json
import os
from pathlib import Path
import re
import sys


def main():
    home = Path(__file__).absolute().parent.parent
    pointer = home / 'runtime/current.json'
    if any(path.is_symlink() for path in (home, pointer.parent, pointer)):
        raise ValueError('The managed home or release pointer is a symbolic link.')
    generation = json.loads(pointer.read_text(encoding='utf-8'))['release']
    if not isinstance(generation, str) or not re.fullmatch(r'[0-9a-f]{32}', generation):
        raise ValueError('Invalid Agent Scientist release identity.')
    release = home / 'runtime/releases' / generation
    entry = release / 'distribution/distribution/scripts/launch.py'
    marker = release / '.agsci-release.json'
    if not marker.is_file() or not entry.is_file() or any(
        path.is_symlink() for path in (entry, *entry.parents, marker)
    ):
        raise ValueError('The selected Agent Scientist release is incomplete.')
    os.execv(sys.executable, [sys.executable, "-I", str(entry), *sys.argv[1:]])


if __name__ == '__main__':
    try:
        main()
    except (KeyError, ValueError, OSError) as error:
        raise SystemExit(f'Could not start agsci. {error}')
