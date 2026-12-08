"""Explicit runtime boundary. Scientific modules never import renamed SCI internals."""
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import threading

from hermes_constants import (get_hermes_home, hermes_home_key, mkdir_under_hermes_home,
    profile_name_for_home, set_hermes_home_override, reset_hermes_home_override)
from utils import atomic_json_write, atomic_write_bytes, fsync_directory


def prototype_root():
    return Path(__file__).resolve().parents[4]


def state_root():
    release = prototype_root()
    if os.environ.get('AGSCI_LINKED_CHECKOUT') == str(release / 'distribution'):
        for home_name, link_rel, marker_name in (
            ('.sci', Path('.sci/runtime/checkout.json'), '.sci-install'),
            ('.agentsci', Path('.agentscientist/runtime/checkout.json'), '.agsci-install'),
        ):
            home = Path.home() / home_name
            link = Path.home() / link_rel
            ownership = home / marker_name
            if (link.is_file() and ownership.is_file()
                    and not any(path.is_symlink() for path in (link, link.parent, link.parent.parent, home, ownership))
                    and ownership.read_text(encoding='utf-8') == 'Agent Scientist managed installation\n'
                    and json.loads(link.read_text(encoding='utf-8')).get('checkout') == str(release / 'distribution')):
                return home
    for home_name, marker_name in (('.sci', '.sci-release.json'), ('.agentsci', '.agsci-release.json')):
        home = Path.home() / home_name
        marker = release / marker_name
        if release.parent == home / 'runtime/releases' and marker.is_file() and not marker.is_symlink():
            return home
    return release / 'data'


def managed_command(root=None):
    root = state_root() if root is None else root
    if root.name == '.sci':
        return 'sci'
    if root.name == '.agentsci':
        return 'agsci'
    return None


def owns_home(home):
    root = state_root()
    home = Path(home).resolve()
    return home.is_relative_to(root) and not (
        root.name in {'.sci', '.agentsci'} and home.is_relative_to(root / 'runtime')
    )


def get_home():
    home = get_hermes_home().resolve()
    if not owns_home(home):
        raise PermissionError('State must remain under the owning Agent Scientist home.')
    return home


def scientific_persona():
    """Distribution-owned policy; never copy another profile's private persona."""
    return (prototype_root()/'distribution/distribution/branding/SOUL.md').read_text(encoding='utf-8').strip()


def home_key():
    return hermes_home_key(get_home())


def mkdir_private(path):
    path = Path(path).resolve()
    if not path.is_relative_to(get_home()):
        raise PermissionError('Storage destination is outside the active prototype profile.')
    return mkdir_under_hermes_home(path)


@contextmanager
def profile_scope(home, *, secrets=None):
    from agent.secret_scope import build_profile_secret_scope, set_secret_scope, reset_secret_scope
    home = Path(home).resolve()
    if not owns_home(home):
        raise PermissionError('Cannot activate a profile owned by another installation.')
    home_token = set_hermes_home_override(home)
    secret_token = set_secret_scope({**build_profile_secret_scope(home), **(secrets or {})}, profile_home=str(home))
    try:
        yield home
    finally:
        reset_secret_scope(secret_token)
        reset_hermes_home_override(home_token)


_locks = {}
_guard = threading.Lock()


@contextmanager
def storage_lock(path):
    path = Path(path)
    lock_path = path.with_name(f'.{path.name}.lock')
    mkdir_private(lock_path.parent)
    if lock_path.is_symlink():
        raise ValueError('Storage lock must not be a symbolic link.')
    with _guard:
        lock = _locks.setdefault(str(lock_path), threading.RLock())
    with lock:
        descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        with os.fdopen(descriptor, 'a+b') as handle:
            os.chmod(lock_path, 0o600)
            if os.name == 'nt':
                import msvcrt
                if handle.seek(0, 2) == 0:
                    handle.write(b'\0'); handle.flush()
                handle.seek(0); msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX)
            try:
                yield
            finally:
                if os.name == 'nt':
                    handle.seek(0); msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(handle, fcntl.LOCK_UN)


class PluginState:
    """SCI-owned small state; retains the legacy namespace for receipt migration."""
    def __init__(self, name):
        if name != 'boltzmann':
            raise ValueError('Unknown scientific state namespace')
        self.data_dir = get_home()/'plugin-data/agent-plugin-boltzmann-07d90381'
        self.path = self.data_dir/'state.json'

    def _read(self):
        if not self.path.exists():
            return {}
        if self.path.is_symlink() or self.path.stat().st_size > 10*1024*1024:
            raise ValueError('Unsafe or oversized plugin state; inspect receipt migration.')
        data = json.loads(self.path.read_text())
        if not isinstance(data, dict):
            raise ValueError('Plugin state must be an object.')
        return data

    def get(self, key, default=None):
        with storage_lock(self.path):
            return self._read().get(key, default)

    def set(self, key, value):
        with storage_lock(self.path):
            data = self._read(); data[key] = value
            if len(json.dumps(data).encode()) > 10*1024*1024:
                raise ValueError('Small plugin-state quota exceeded; use receipt storage for uploads.')
            atomic_json_write(self.path, data, mode=0o600, fsync_dir=True)

def save_secret(name, value):
    from dotenv import dotenv_values
    home = get_home(); mkdir_private(home)
    path = home/'.env'
    if path.is_symlink():
        raise ValueError('Credential file must not be a symbolic link.')
    with storage_lock(path):
        old = path.read_text() if path.exists() else ''
        import re
        lines = [line for line in old.splitlines() if not re.match(rf'^\s*(?:export\s+)?{re.escape(name)}\s*=',line)]
        lines.append(f'{name}={json.dumps(value)}')
        atomic_write_bytes(path, ('\n'.join(lines)+'\n').encode(), mode=0o600, fsync_dir=True)


def read_config():
    from hermes_cli.config import read_user_config_raw
    return read_user_config_raw(get_home()/'config.yaml')


def update_config(change):
    from hermes_cli.config import atomic_config_replace, _CONFIG_LOCK
    path=get_home()/'config.yaml'
    with storage_lock(path),_CONFIG_LOCK:
        data=read_config();change(data)
        atomic_config_replace(path,data)
