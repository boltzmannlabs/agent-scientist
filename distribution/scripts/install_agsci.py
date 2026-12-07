"""Install a self-contained Agent Scientist release alongside SCI and Hermes."""

import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile
import uuid

from install import install, plan

ROOT = Path(__file__).resolve().parents[2]
SETUP_REQUIRED = 3  # science_layer.install_status
SOURCE_DIRS = ('bin', 'distribution', 'science', 'tests', 'ui')
SOURCE_FILES = ('README.md', 'LICENSE', 'pyproject.toml', 'install-prototype.sh',
                'install-prototype.ps1', 'install-agsci.sh', 'install-agsci.ps1')
IGNORE = shutil.ignore_patterns('.git', '.venv', '__pycache__', '*.pyc', 'node_modules',
                                'native', 'native-baseline', '.pytest_cache', '.DS_Store')


def atomic_write(path, contents, mode=0o600, *, exclusive=False):
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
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
            # Link publishes a complete file without replacing an unrelated command.
            os.link(temporary, path)
        else:
            os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def checked_path(path):
    if any(component.is_symlink() for component in (path, *path.parents)):
        raise ValueError(f'Symbolic-link installation paths are unsupported. {path}')
    return path


def stage_source(destination):
    for name in SOURCE_DIRS:
        shutil.copytree(ROOT / name, destination / name, ignore=IGNORE)
    for name in SOURCE_FILES:
        shutil.copy2(ROOT / name, destination / name)


def public_launcher(shim):
    if os.name == 'nt':
        return (f'@echo off\nREM Agent Scientist managed launcher\n'
                f'"{sys.executable.replace("%", "%%")}" -I "{str(shim).replace("%", "%%")}" %*\n')
    return ('#!/bin/sh\n# Agent Scientist managed launcher\nexec '
            f'{shlex.quote(sys.executable)} -I {shlex.quote(str(shim))} "$@"\n')


def install_agsci(home, public_bin, surface):
    public = checked_path(public_bin / ('agsci.cmd' if os.name == 'nt' else 'agsci'))
    runtime = checked_path(home / 'runtime')
    shim = checked_path(home / 'bin/agsci_dispatch.py')
    pointer = checked_path(runtime / 'current.json')
    command = public_launcher(shim)
    if public.exists() and (not public.is_file() or public.read_text(encoding='utf-8') != command):
        raise ValueError(f'The command path is already occupied. {public}')
    if pointer.exists():
        if not public.exists() or not shim.is_file():
            raise ValueError('The existing installation is incomplete. Restore its agsci launcher before retrying.')
        current = json.loads(pointer.read_text(encoding='utf-8'))
        if current.get('surface') != surface:
            raise ValueError(f"Agent Scientist is already installed with the {current.get('surface')} surface.")
        subprocess.run([sys.executable, '-I', str(shim), '--help'], check=True, stdout=subprocess.DEVNULL)
        print(f'Agent Scientist is already installed. Launch with {public}.')
        return shim
    owner = checked_path(home / '.agsci-install')
    ownership = 'Agent Scientist managed installation\n'
    if owner.exists():
        if not owner.is_file() or owner.read_text(encoding='utf-8') != ownership:
            raise ValueError(f'{home} belongs to another installation.')
    else:
        home.mkdir(parents=True, exist_ok=True, mode=0o700)
        if any(home.iterdir()):
            raise ValueError(f'{home} already contains state. Use the existing installation or an explicit recovery.')
        atomic_write(owner, ownership, exclusive=True)
    lock = json.loads((ROOT / 'distribution/upstream.lock.yaml').read_text(encoding='utf-8'))
    version = lock['selected']
    release = checked_path(runtime / 'releases' / uuid.uuid4().hex)
    destination = release / 'distribution'
    destination.mkdir(parents=True, mode=0o700)
    home.chmod(0o700)
    stage_source(destination)
    journal = install(release_steps(release, version, surface), release / 'evidence/installation')
    publish_release(home, public, release, version, surface, journal)
    return shim


def release_steps(release, version, surface):
    destination = release / 'distribution'
    return [(name, [str(destination / Path(arg).relative_to(ROOT)) if arg.startswith(str(ROOT) + os.sep)
                    else arg for arg in argv]) for name, argv in plan(version, surface)]


def publish_release(home, public, release, version, surface, journal):
    pointer = checked_path(home / 'runtime/current.json')
    shim = checked_path(home / 'bin/agsci_dispatch.py')
    command = public_launcher(shim)
    # A release builds at its permanent path so Python/Node launchers stay valid.
    atomic_write(release / '.agsci-release.json', json.dumps({'runtime': version, 'surface': surface}) + '\n')
    entry = release / 'distribution/distribution/scripts/launch.py'
    subprocess.run([sys.executable, str(entry), '--help'], check=True, stdout=subprocess.DEVNULL)
    print('Setting up ToolUniverse, PubMed, ClinicalTrials.gov, Open Targets, and g:Profiler.', flush=True)
    subprocess.run([sys.executable, str(entry), '-p', 'main', '--run-module',
                    'plugins.boltzmann.default_mcps'], check=True)
    public.parent.mkdir(parents=True, exist_ok=True)
    shim.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    atomic_write(shim, (ROOT / 'distribution/scripts/agsci_dispatch.py').read_text(encoding='utf-8'))
    if public.exists() and (not public.is_file() or public.is_symlink()
                            or public.read_text(encoding='utf-8') != command):
        raise ValueError(f'The command path is already occupied. {public}')
    atomic_write(pointer, json.dumps({'release': release.name, 'surface': surface}) + '\n', exclusive=True)
    try:
        if not public.exists():
            atomic_write(public, command, 0o755, exclusive=True)
    except BaseException:
        pointer.unlink()
        raise
    print(f'Agent Scientist is installed. Launch with {public}.')
    print(f'Home: {home}\nInstallation record: {journal}')


def offer_quick_setup(shim, *, non_interactive):
    retry = 'Run agsci setup --quick when you are ready.'
    if non_interactive or not (sys.stdin.isatty() and sys.stdout.isatty()):
        print(retry)
        return

    # Use the published dispatcher directly, before PATH registration in PowerShell.
    launcher = [sys.executable, '-I', str(shim), '-p', 'main']
    try:
        status = subprocess.run(
            [*launcher, '--run-module', 'science_layer.install_status'], check=False,
        ).returncode
        if status == 0:
            return
        if status != SETUP_REQUIRED:
            print(f'Could not check model setup (exit {status}). {retry}')
            return
        result = subprocess.run([*launcher, 'setup', '--quick'], check=False)
        if result.returncode:
            print(f'Quick Setup ended with exit {result.returncode}. {retry}')
    except KeyboardInterrupt:
        print(f'\nQuick Setup interrupted. {retry}')
    except OSError as error:
        print(f'Could not open Quick Setup. {error} {retry}')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--surface', choices=('cli', 'web', 'desktop'), default='web')
    parser.add_argument('--plan', action='store_true', help='Show the installation paths without writing.')
    parser.add_argument('--non-interactive', '--no-setup', action='store_true',
                        help='Install without opening Quick Setup.')
    args = parser.parse_args(argv)
    home = Path.home() / '.agentsci'
    public_bin = home / 'bin' if os.name == 'nt' else Path.home() / '.local/bin'
    if args.plan:
        print(json.dumps({'home': str(home), 'runtime': str(home / 'runtime'),
                          'launcher_dir': str(public_bin), 'surface': args.surface}, indent=2))
        return 0
    if sys.version_info < (3, 11):
        parser.error('Python 3.11 or newer is required.')
    if not shutil.which('git'):
        parser.error('Git is required to install the pinned Hermes runtime.')
    try:
        shim = install_agsci(home, public_bin, args.surface)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'Agent Scientist installation stopped. {error}\n')
    offer_quick_setup(shim, non_interactive=args.non_interactive)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
