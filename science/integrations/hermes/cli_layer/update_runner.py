"""Background update runner for the Agent Scientist web dashboard."""
from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading

from plugins.boltzmann import host
from plugins.boltzmann.host import atomic_json_write

JOB_NAME = 'sci-distribution-update'
_LOCK = threading.Lock()
_JOBS: dict[str, dict] = {}
_LOG_TAIL_LINES = 40
_SAFE_BRANCH_RE = re.compile(r'^[A-Za-z0-9._/-]+$')
_SAFE_URL_RE = re.compile(r'^(?:https?://|git@|ssh://|file://)[^\s]+$')


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _pid_alive(pid: int | None) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _validate_url(url: str | None) -> str | None:
    if url is None:
        return None
    text = str(url).strip()
    if not text:
        return None
    if text.startswith('-') or not _SAFE_URL_RE.match(text):
        raise ValueError('Invalid repository URL.')
    return text


def _validate_branch(branch: str | None) -> str | None:
    if branch is None:
        return None
    text = str(branch).strip()
    if not text:
        return None
    if text.startswith('-') or '..' in text or not _SAFE_BRANCH_RE.match(text):
        raise ValueError('Invalid branch name.')
    return text


def _find_update_managed_script(root: Path) -> Path | None:
    proto = host.prototype_root()
    candidates = [
        proto / 'distribution/distribution/scripts/update_managed.py',
        proto / 'distribution/scripts/update_managed.py',
    ]
    pointer = root / 'runtime' / 'current.json'
    if pointer.is_file():
        try:
            gen = json.loads(pointer.read_text(encoding='utf-8')).get('release')
            if isinstance(gen, str) and re.fullmatch(r'[0-9a-f]{32}', gen):
                candidates.append(root / 'runtime/releases' / gen / 'distribution/distribution/scripts/update_managed.py')
        except (OSError, ValueError):
            pass
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def resolve_update_plan(
    home: Path | None = None,
    *,
    url: str | None = None,
    branch: str | None = None,
) -> dict | None:
    """Resolve how to update this SCI installation, or None if not updateable in place."""
    validated_url = _validate_url(url)
    validated_branch = _validate_branch(branch)
    root = Path(home).resolve() if home is not None else Path(host.state_root()).resolve()

    checkout_file = root / 'runtime' / 'checkout.json'
    if checkout_file.is_file():
        try:
            data = json.loads(checkout_file.read_text(encoding='utf-8'))
            checkout_raw = data.get('checkout') if isinstance(data, dict) else None
        except (OSError, ValueError):
            checkout_raw = None
        if isinstance(checkout_raw, str) and checkout_raw:
            checkout = Path(checkout_raw).resolve()
            sync_script = checkout / 'distribution/scripts/sync_edges.py'
            patches_script = checkout / 'distribution/scripts/patches.py'
            if (checkout / '.git').exists() and sync_script.is_file():
                runner_code = (
                    "import subprocess, sys\n"
                    f"checkout = {str(checkout)!r}\n"
                    f"branch = {validated_branch!r}\n"
                    "pull_cmd = ['git', '-C', checkout, 'pull', '--ff-only']\n"
                    "if branch:\n"
                    "    pull_cmd.extend(['origin', branch])\n"
                    "subprocess.run(pull_cmd, check=True)\n"
                    f"subprocess.run([sys.executable, {str(sync_script)!r}, 'candidate'], cwd=checkout, check=True)\n"
                    f"if {patches_script.is_file()!r}:\n"
                    f"    subprocess.run([sys.executable, {str(patches_script)!r}, 'candidate'], cwd=checkout, check=True)\n"
                )
                return {
                    'mode': 'checkout',
                    'root': root,
                    'cwd': checkout,
                    'cmd': [sys.executable, '-u', '-c', runner_code],
                }

    if (root / 'update-source.json').is_file() or (root / 'runtime' / 'current.json').is_file():
        script = _find_update_managed_script(root)
        if script is not None:
            cmd = [sys.executable, '-u', str(script), '--yes']
            if validated_url:
                cmd.extend(['--url', validated_url])
            if validated_branch:
                cmd.extend(['--branch', validated_branch])
            return {
                'mode': 'managed',
                'root': root,
                'cwd': root,
                'cmd': cmd,
            }
    return None


def can_apply_update(home: Path | None = None) -> bool:
    if os.environ.get('SCI_DISABLE_UPDATE_CHECK') == '1':
        return False
    return resolve_update_plan(home) is not None


def _status_path(root: Path) -> Path:
    return root / 'runtime' / 'dashboard-update-status.json'


def _log_path(root: Path) -> Path:
    return root / 'logs' / 'dashboard-update.log'


def _idle_status(root: Path) -> dict:
    return {
        'ok': True,
        'name': JOB_NAME,
        'status': 'idle',
        'pid': None,
        'mode': None,
        'started_at': None,
        'finished_at': None,
        'exit_code': None,
        'restart_required': False,
        'log_path': str(_log_path(root)),
        'log_tail': [],
        'message': 'No update has been started.',
        'error': None,
    }


def _persist_status(root: Path, snapshot: dict) -> None:
    path = _status_path(root)
    try:
        path.parent.mkdir(parents=True, exist_ok=True) if os.name == 'nt' else path.parent.mkdir(
            parents=True, exist_ok=True, mode=0o700
        )
        atomic_json_write(path, snapshot, mode=0o600, fsync_dir=True)
    except OSError:
        pass


def _snapshot(job: dict) -> dict:
    return {
        'ok': bool(job.get('ok', True)),
        'name': JOB_NAME,
        'status': job['status'],
        'pid': job.get('pid'),
        'mode': job.get('mode'),
        'started_at': job.get('started_at'),
        'finished_at': job.get('finished_at'),
        'exit_code': job.get('exit_code'),
        'restart_required': bool(job.get('restart_required', False)),
        'log_path': job.get('log_path'),
        'log_tail': list(job.get('log_tail', ())),
        'message': job.get('message', ''),
        'error': job.get('error'),
    }


def _invalidate_update_cache(root: Path) -> None:
    try:
        from science_layer import update_check
        update_check._memory_cache.clear()
    except Exception:
        pass
    try:
        (root / 'cache' / 'update-check.json').unlink(missing_ok=True)
    except OSError:
        pass


def get_update_status(home: Path | None = None) -> dict:
    root = Path(home).resolve() if home is not None else Path(host.state_root()).resolve()
    key = str(root)
    with _LOCK:
        job = _JOBS.get(key)
        if job is not None:
            return _snapshot(job)
    path = _status_path(root)
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            if isinstance(data, dict) and data.get('status'):
                if data['status'] == 'running' and not _pid_alive(data.get('pid')):
                    data.update(
                        status='failed',
                        ok=False,
                        finished_at=_utc_now(),
                        error='Previous update process exited unexpectedly.',
                        message='Previous update process is no longer running.',
                    )
                    _persist_status(root, data)
                return data
        except (OSError, ValueError):
            pass
    return _idle_status(root)


def start_background_update(
    home: Path | None = None,
    *,
    url: str | None = None,
    branch: str | None = None,
) -> dict:
    root = Path(home).resolve() if home is not None else Path(host.state_root()).resolve()
    key = str(root)
    plan = resolve_update_plan(root, url=url, branch=branch)
    if plan is None:
        return {
            'ok': False,
            'pid': None,
            'name': JOB_NAME,
            'status': 'unavailable',
            'error': 'managed_distribution',
            'message': 'Use the SCI distribution upgrade procedure. This assembled runtime cannot be updated in place.',
        }

    with _LOCK:
        existing = _JOBS.get(key)
        if existing is not None and existing.get('status') == 'running':
            snap = _snapshot(existing)
            snap['already_running'] = True
            snap['message'] = 'An update is already running in the background.'
            return snap

        log_file = _log_path(root)
        log_file.parent.mkdir(parents=True, exist_ok=True) if os.name == 'nt' else log_file.parent.mkdir(
            parents=True, exist_ok=True, mode=0o700
        )

        env = dict(os.environ)
        env['PYTHONUNBUFFERED'] = '1'
        env['PYTHONIOENCODING'] = 'utf-8'

        proc = subprocess.Popen(
            plan['cmd'],
            cwd=str(plan['cwd']),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding='utf-8',
            errors='replace',
            bufsize=1,
        )
        tail: deque[str] = deque(maxlen=_LOG_TAIL_LINES)
        job = {
            'ok': True,
            'name': JOB_NAME,
            'status': 'running',
            'pid': proc.pid,
            'mode': plan['mode'],
            'started_at': _utc_now(),
            'finished_at': None,
            'exit_code': None,
            'restart_required': False,
            'log_path': str(log_file),
            'log_tail': tail,
            'message': 'Update started in the background.',
            'error': None,
        }
        _JOBS[key] = job
        initial = _snapshot(job)
        _persist_status(root, initial)

    def _watch() -> None:
        last_line = ''
        try:
            with log_file.open('w', encoding='utf-8', errors='replace') as stream:
                if os.name != 'nt':
                    try:
                        log_file.chmod(0o600)
                    except OSError:
                        pass
                if proc.stdout is not None:
                    for raw_line in proc.stdout:
                        stream.write(raw_line)
                        stream.flush()
                        line = raw_line.rstrip('\r\n')
                        if line:
                            last_line = line
                        with _LOCK:
                            tail.append(line)
        except OSError:
            pass
        code = proc.wait()
        finished = _utc_now()
        with _LOCK:
            job['exit_code'] = code
            job['finished_at'] = finished
            if code == 0:
                job['status'] = 'succeeded'
                job['ok'] = True
                job['restart_required'] = True
                job['error'] = None
                job['message'] = 'Update complete. Restart Agent Scientist to use the new release.'
            else:
                job['status'] = 'failed'
                job['ok'] = False
                job['restart_required'] = False
                job['error'] = last_line or f'exit_code={code}'
                job['message'] = f'Update failed (exit {code}). Check {log_file} for details.'
            done_snap = _snapshot(job)
        if code == 0:
            _invalidate_update_cache(root)
        _persist_status(root, done_snap)

    threading.Thread(target=_watch, name='sci-dashboard-update', daemon=True).start()
    return {**initial, 'already_running': False}
