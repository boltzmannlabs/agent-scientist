"""Shared remote commit check for managed and checkout Agent Scientist installs."""
from __future__ import annotations

import configparser
import json
import os
from pathlib import Path
import re
import time
import urllib.parse
import urllib.request

DEFAULT_UPDATE_URL = 'https://github.com/boltzmannlabs/Agent-Scientist.git'
_UPDATE_CACHE_TTL = 300.0
_GITHUB_REPO_RE = re.compile(r'^(?:https?://github\.com/|git@github\.com:|ssh://git@github\.com/)([^/]+)/([^/]+?)(?:\.git)?/?$')
_memory_cache: dict[tuple[str, str, str], tuple[float, dict]] = {}


def parse_github_repo(url: str | None) -> tuple[str, str] | None:
    if not url:
        return None
    match = _GITHUB_REPO_RE.match(url.strip())
    if not match:
        return None
    return match.group(1), match.group(2)


def _resolve_git_dir(checkout: Path) -> Path | None:
    git_path = checkout / '.git'
    if git_path.is_dir():
        return git_path
    if git_path.is_file():
        text = git_path.read_text(encoding='utf-8').strip()
        if text.startswith('gitdir:'):
            target = Path(text[7:].strip())
            return target if target.is_absolute() else (checkout / target).resolve()
    return None


def _git_head_and_origin(checkout: Path) -> tuple[str | None, str, str]:
    url = DEFAULT_UPDATE_URL
    branch = 'main'
    commit = None
    git_dir = _resolve_git_dir(checkout)
    if not git_dir:
        return commit, url, branch
    config_path = git_dir / 'config'
    if config_path.is_file():
        parser = configparser.ConfigParser()
        try:
            parser.read(config_path, encoding='utf-8')
            if parser.has_option('remote "origin"', 'url'):
                url = parser.get('remote "origin"', 'url').strip() or url
        except (OSError, configparser.Error):
            pass
    head_path = git_dir / 'HEAD'
    if not head_path.is_file():
        return commit, url, branch
    head_text = head_path.read_text(encoding='utf-8').strip()
    if head_text.startswith('ref:'):
        ref = head_text[4:].strip()
        branch = ref[len('refs/heads/'):] if ref.startswith('refs/heads/') else ref.rsplit('/', 1)[-1]
        ref_file = git_dir / ref
        if ref_file.is_file():
            commit = ref_file.read_text(encoding='utf-8').strip() or None
        elif (git_dir / 'packed-refs').is_file():
            for line in (git_dir / 'packed-refs').read_text(encoding='utf-8').splitlines():
                if not line or line.startswith(('#', '^')):
                    continue
                parts = line.split(' ', 1)
                if len(parts) == 2 and parts[1].strip() == ref:
                    commit = parts[0].strip() or None
                    break
    elif head_text:
        commit = head_text
    return commit, url, branch


def _default_state_root() -> Path | None:
    try:
        from plugins.boltzmann.host import state_root
        return Path(state_root())
    except Exception:
        pass
    candidate = Path.home() / '.sci'
    if candidate.is_dir():
        return candidate
    return None


def resolve_update_source(home: Path | None = None) -> tuple[str | None, str, str | None, str]:
    root = Path(home) if home is not None else _default_state_root()
    if root is None:
        return None, 'main', None, ''
    checkout_file = root / 'runtime' / 'checkout.json'
    if checkout_file.is_file():
        try:
            data = json.loads(checkout_file.read_text(encoding='utf-8'))
            checkout = data.get('checkout') if isinstance(data, dict) else None
            if isinstance(checkout, str) and checkout:
                commit, url, branch = _git_head_and_origin(Path(checkout))
                return url, branch, commit, 'git pull'
        except (OSError, ValueError):
            pass
    source_file = root / 'update-source.json'
    if source_file.is_file():
        try:
            data = json.loads(source_file.read_text(encoding='utf-8'))
            if isinstance(data, dict):
                url = data.get('url') or DEFAULT_UPDATE_URL
                branch = data.get('branch') or 'main'
                commit = data.get('commit') if isinstance(data.get('commit'), str) else None
                return url, branch, commit, 'sci update'
        except (OSError, ValueError):
            pass
    return None, 'main', None, ''


def _read_disk_cache(cache_file: Path, key: dict[str, str], now: float) -> dict | None:
    try:
        payload = json.loads(cache_file.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict) or payload.get('key') != key:
        return None
    checked_at = payload.get('checked_at')
    if not isinstance(checked_at, (int, float)) or now - float(checked_at) >= _UPDATE_CACHE_TTL:
        return None
    result = payload.get('result')
    return dict(result) if isinstance(result, dict) else None


def _write_disk_cache(cache_file: Path, key: dict[str, str], now: float, result: dict) -> None:
    try:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(
            json.dumps({'key': key, 'checked_at': now, 'result': result}) + '\n',
            encoding='utf-8',
        )
    except OSError:
        pass


def check_sci_updates(
    *,
    home: Path | None = None,
    force: bool = False,
    passive: bool = False,
    timeout: float = 4.0,
) -> dict:
    """Compare installed SCI source commit against the configured GitHub branch."""
    if os.environ.get('SCI_DISABLE_UPDATE_CHECK') == '1' or (passive and 'PYTEST_CURRENT_TEST' in os.environ):
        return {'supported': False, 'behind': None, 'update_available': False, 'updateAvailable': False,
                'commits': [], 'reason': 'disabled'}
    root = Path(home) if home is not None else _default_state_root()
    url, branch, installed_commit, update_command = resolve_update_source(root)
    parsed = parse_github_repo(url)
    if not installed_commit or not parsed:
        return {'supported': False, 'behind': None, 'update_available': False, 'updateAvailable': False,
                'update_command': update_command, 'commits': [],
                'message': 'Remote update checks are only supported for GitHub repositories.' if url and not parsed else ''}

    cache_key = (url or '', branch, installed_commit)
    disk_key = {'url': url or '', 'branch': branch, 'commit': installed_commit}
    cache_file = (root / 'cache' / 'update-check.json') if root is not None else None
    now_wall = time.time()
    now_mono = time.monotonic()
    if not force:
        cached_mem = _memory_cache.get(cache_key)
        if cached_mem and now_mono - cached_mem[0] < _UPDATE_CACHE_TTL:
            return dict(cached_mem[1])
        if cache_file is not None:
            cached_disk = _read_disk_cache(cache_file, disk_key, now_wall)
            if cached_disk is not None:
                _memory_cache[cache_key] = (now_mono, cached_disk)
                return dict(cached_disk)

    owner, repo = parsed
    compare_spec = f'{urllib.parse.quote(installed_commit, safe="")}...{urllib.parse.quote(branch, safe="")}'
    api_url = (
        f'https://api.github.com/repos/{urllib.parse.quote(owner, safe="")}/'
        f'{urllib.parse.quote(repo, safe="")}/compare/{compare_spec}'
    )
    request = urllib.request.Request(
        api_url,
        headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'agent-scientist'},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode('utf-8'))
        ahead_by = payload.get('ahead_by') if isinstance(payload, dict) else None
        if not isinstance(ahead_by, int) or isinstance(ahead_by, bool):
            raise ValueError('Invalid compare payload')
    except (OSError, ValueError):
        return {'supported': False, 'behind': None, 'update_available': False, 'updateAvailable': False,
                'branch': branch, 'currentSha': installed_commit, 'update_command': update_command, 'commits': [],
                'message': 'Could not reach the remote repository to check for updates.'}

    if ahead_by > 0:
        suffix = 's' if ahead_by != 1 else ''
        msg = f'Update available ({ahead_by} new commit{suffix}). Run `{update_command}` to update.'
    else:
        msg = 'Up to date.'
    result = {
        'supported': True,
        'behind': ahead_by,
        'update_available': ahead_by > 0,
        'updateAvailable': ahead_by > 0,
        'branch': branch,
        'currentSha': installed_commit,
        'update_command': update_command,
        'commits': [],
        'message': msg,
    }
    _memory_cache[cache_key] = (now_mono, result)
    if cache_file is not None:
        _write_disk_cache(cache_file, disk_key, now_wall, result)
    return dict(result)
