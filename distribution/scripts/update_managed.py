"""Update a managed Agent Scientist installation from its source repository.

`sci update` pulls the latest source into ~/.sci/cache/source and re-runs the
installer from that pulled source: a new release is built beside the running
one and selected atomically; conversations, profiles and logins are kept and
the running process switches on its next launch.
"""
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
import sys

HOME = Path.home() / '.sci'
SOURCE = HOME / 'cache' / 'source'
RECORD = HOME / 'update-source.json'
DEFAULT_URL = 'https://github.com/boltzmannlabs/Agent-Scientist.git'
DEFAULT_BRANCH = 'main'
VALID_SURFACES = ('cli', 'web', 'desktop')


def record():
    try:
        data = json.loads(RECORD.read_text(encoding='utf-8'))
        if isinstance(data, dict) and data.get('url'):
            return data
    except (OSError, ValueError):
        pass
    return None


def save_record(url, branch, commit=None):
    RECORD.parent.mkdir(parents=True, exist_ok=True) if os.name == 'nt' else RECORD.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    entry = {'url': url, 'branch': branch}
    if commit:
        entry['commit'] = commit  # what this updater last installed successfully
    RECORD.write_text(json.dumps(entry, indent=2) + '\n', encoding='utf-8')
    if os.name != 'nt':
        try:
            RECORD.chmod(0o600)
        except OSError:
            pass


def git(source, *args, check=True):
    prefix = ['-c', 'core.longpaths=true', '-c', 'core.autocrlf=false'] if os.name == 'nt' else []
    done = subprocess.run(['git', *prefix, '-C', str(source), *args], text=True,
                          capture_output=True)
    if check and done.returncode:
        detail = (done.stderr or done.stdout).strip()
        raise RuntimeError(detail.splitlines()[-1] if detail else f'git {args[0]} failed')
    return done


def head(source):
    return git(source, 'rev-parse', '--short', 'HEAD').stdout.strip()


def installed_commit():
    """The source commit the last successful update installed. The install stamp
    cannot answer this: its commit is the pinned upstream Hermes revision, which
    is identical for every build of a version, not this repository's commit."""
    recorded = record()
    commit = (recorded or {}).get('commit')
    return commit if isinstance(commit, str) and commit else None


def ensure_source(url, branch):
    """Clone once, then track the branch tip. The cache clone is ours: every
    later run fetches the branch and resets to it, never merges."""
    fresh = False
    if (SOURCE / '.git').is_dir():
        current = git(SOURCE, 'remote', 'get-url', 'origin').stdout.strip()
        if current.rstrip('/') != url.rstrip('/'):
            git(SOURCE, 'remote', 'set-url', 'origin', url)
    else:
        if SOURCE.exists():
            shutil.rmtree(SOURCE)
        SOURCE.parent.mkdir(parents=True, exist_ok=True) if os.name == 'nt' else SOURCE.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        print(f'Cloning {url} ...', flush=True)
        clone_flags = ['-c', 'core.longpaths=true', '-c', 'core.autocrlf=false'] if os.name == 'nt' else []
        subprocess.run(['git', *clone_flags, 'clone', '--depth', '1', '--branch', branch,
                        '--single-branch', url, str(SOURCE)], check=True)
        fresh = True
    if not fresh:
        git(SOURCE, 'fetch', '--depth', '1', 'origin', branch)
        git(SOURCE, 'reset', '--hard', 'FETCH_HEAD')
        git(SOURCE, 'clean', '-fdx')
    return head(SOURCE)


def installed_surface():
    """The surface recorded in runtime/current.json, if present and valid."""
    pointer = HOME / 'runtime' / 'current.json'
    try:
        data = json.loads(pointer.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    surface = data.get('surface') if isinstance(data, dict) else None
    return surface if surface in VALID_SURFACES else None


def install(non_interactive, *, keep_previous=False):
    installer = SOURCE / 'distribution' / 'scripts' / 'install_sci.py'
    if not installer.is_file():
        raise RuntimeError('the pulled source has no installer; repository layout changed')
    print('Building and installing the new release (existing data is kept) ...', flush=True)
    argv = [sys.executable, str(installer), '--non-interactive']
    surface = installed_surface()
    if surface:
        argv.extend(['--surface', surface])
    if keep_previous:
        argv.append('--keep-previous')
    done = subprocess.run(argv)
    return done.returncode


def sweep_old_releases():
    """Remove previously-locked superseded release folders that are no longer in use."""
    try:
        import install_sci as _installer
    except ImportError:
        scripts_dir = str(Path(__file__).resolve().parent)
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        try:
            import install_sci as _installer
        except ImportError:
            return [], [], []
    return _installer.sweep_superseded_releases(HOME)


def status():
    recorded = record()
    if not recorded:
        print('No source repository recorded yet. Run `sci update` once and it will ask for the repository URL.')
        return 0
    print(f'Source: {recorded["url"]} (branch {recorded.get("branch", DEFAULT_BRANCH)})')
    if (SOURCE / '.git').is_dir():
        print(f'Update cache: {SOURCE} at {head(SOURCE)}')
    else:
        print('Update cache: not fetched yet.')
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default=None, help='Source repository (recorded after the first run).')
    parser.add_argument('--branch', default=None)
    parser.add_argument('--status', action='store_true', help='Show the recorded source and cache state.')
    parser.add_argument('--pull-only', action='store_true', help='Fetch the source without installing.')
    parser.add_argument('--force', action='store_true',
                        help='Rebuild even when the pulled source matches the running release.')
    parser.add_argument('--keep-previous', action='store_true',
                        help='Keep the previous release folder on disk for rollback after updating.')
    parser.add_argument('--clean', action='store_true',
                        help='Remove superseded old release folders that are no longer in use, without updating.')
    parser.add_argument('--yes', action='store_true', help='Never prompt (non-interactive).')
    args = parser.parse_args(argv)

    if not (HOME / 'install-stamp-home').exists() and not (HOME / '.sci-install').exists() \
            and not (HOME / 'runtime' / 'current.json').exists():
        print(f'{HOME} is not a managed Agent Scientist installation; nothing to update.')
        return 1
    if (HOME / 'runtime' / 'checkout.json').exists():
        print('This installation runs a development checkout (runtime/checkout.json): '
              'update it with git pull in the checkout; sci update does not apply.')
        return 1
    if args.status:
        return status()
    if args.clean:
        removed, kept, not_removed = sweep_old_releases()
        for name in removed:
            print(f'Removed superseded release {name}.', flush=True)
        for name in kept:
            print(f'Kept old release folder {name}: it is still in use or being built.', flush=True)
        for name in not_removed:
            print(f'Could not remove old release folder {name}; it can be deleted by hand.', flush=True)
        if not removed and not kept and not not_removed:
            print('No superseded releases to remove.', flush=True)
        return 0

    recorded = record()
    url = args.url or (recorded or {}).get('url') or DEFAULT_URL
    branch = args.branch or (recorded or {}).get('branch') or DEFAULT_BRANCH
    first_prompt = False
    if not args.url and not recorded:
        if not args.yes and sys.stdin.isatty():
            answer = input(f'Source repository [{url}]: ').strip()
            url = answer or url
        first_prompt = True

    print(f'Updating from {url} (branch {branch}) ...', flush=True)
    commit = ensure_source(url, branch)
    print(f'Source at {commit}.', flush=True)

    prev_url = (recorded or {}).get('url') or ''
    prev_branch = (recorded or {}).get('branch') or DEFAULT_BRANCH
    changed = bool(recorded) and (prev_url.rstrip('/') != url.rstrip('/') or prev_branch != branch)
    if first_prompt:
        save_record(url, branch)
    elif args.url or (args.branch and changed):
        keep_commit = None if (changed and not args.pull_only) else installed_commit()
        save_record(url, branch, keep_commit)

    if args.pull_only:
        print('Source fetched. Run `sci update` again without --pull-only to install it.')
        return 0
    if not args.force and not changed:
        running = installed_commit()
        if running and (running == commit or running.startswith(commit) or commit.startswith(running)):
            if not args.keep_previous:
                removed, _, _ = sweep_old_releases()
                for name in removed:
                    print(f'Removed superseded release {name}.', flush=True)
            print(f'Already on {commit}; nothing to update.', flush=True)
            return 0
    code = install(non_interactive=args.yes, keep_previous=args.keep_previous) if args.keep_previous else install(non_interactive=args.yes)
    if code:
        # The installer removed its unfinished release, so nothing is half-installed;
        # packages it downloaded stay in the shared cache for the next attempt.
        print('\nThe update did not complete. The previous release is still in use, so `sci` keeps working.',
              flush=True)
        print('Nothing is half-installed. Packages already downloaded are kept: '
              'run `sci update` again to continue from them.', flush=True)
        return code
    save_record(url, branch, commit)
    print('\nUpdate installed. Restart Agent Scientist (or reopen the dashboard) to switch to it.', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
