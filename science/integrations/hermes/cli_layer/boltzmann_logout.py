"""Explicitly clear the active prototype profile's Boltzmann login."""


def has_local_login_state():
    from plugins.boltzmann.auth import current_key
    from plugins.boltzmann.host import PluginState
    try:
        return bool(current_key() or PluginState('boltzmann').get('authorization', ''))
    except (OSError, RuntimeError, ValueError):
        return False


def _clear_authorization():
    from plugins.boltzmann.host import PluginState, atomic_json_write, storage_lock
    state = PluginState('boltzmann')
    with storage_lock(state.path):
        data = state._read()
        if 'authorization' not in data:
            return False
        del data['authorization']
        atomic_json_write(state.path, data, mode=0o600, fsync_dir=True)
        return True


def _remove_saved_key():
    import os
    import re
    from collections.abc import MutableMapping
    from pathlib import Path
    from plugins.boltzmann.host import get_home, storage_lock, atomic_write_bytes

    home = get_home()
    path = home / '.env'
    if path.is_symlink():
        raise ValueError('Credential file must not be a symbolic link.')
    with storage_lock(path):
        old = path.read_text() if path.exists() else ''
        original_lines = old.splitlines()
        lines = [line for line in original_lines
                 if not re.match(r'^\s*(?:export\s+)?BOLTZMANN_API_KEY\s*=', line)]
        removed = len(lines) != len(original_lines)
        if removed:
            payload = ('\n'.join(lines) + '\n' if lines else '').encode()
            atomic_write_bytes(path, payload, mode=0o600, fsync_dir=True)

    try:
        from agent.secret_scope import current_secret_scope, current_secret_scope_home, serves_routed_profile
        scope = current_secret_scope()
        scope_home = current_secret_scope_home()
        if isinstance(scope, MutableMapping) and scope_home and Path(scope_home).resolve() == home:
            scope.pop('BOLTZMANN_API_KEY', None)
        if not serves_routed_profile():
            os.environ.pop('BOLTZMANN_API_KEY', None)
    except (ImportError, RuntimeError, ValueError):
        pass
    return removed


def run(args='', *, platform=None):
    # Native CLI sessions are authenticated by Hermes as Platform.LOCAL.
    if platform not in {None, 'cli', 'local'}:
        return 'Run /boltzmann_logout in the owning profile terminal. No settings were changed.'
    if args.strip().casefold() not in {'', 'confirm'}:
        return 'Usage: /boltzmann_logout [confirm]'
    if not has_local_login_state():
        return 'Boltzmann is not signed in for this profile. No settings were changed.'
    from plugins.boltzmann.host import get_home, profile_name_for_home
    name = profile_name_for_home(get_home())
    profile = 'main' if name == 'default' else name or 'custom HERMES_HOME'
    if args.strip().casefold() != 'confirm':
        return (f"This removes the saved Boltzmann key from SCI for profile '{profile}'. It does not revoke the key "
                'at Boltzmann or cancel submitted jobs. To proceed, run `/boltzmann_logout confirm`.')
    try:
        _clear_authorization()
    except Exception:
        return 'Could not clear this profile’s Boltzmann authorization. No credentials were changed.'
    try:
        _remove_saved_key()
    except Exception:
        return ('Boltzmann authorization was cleared, but credential cleanup did not finish. '
                'This profile may still contain its key; check /boltzmann_status before retrying.')
    return (f"Signed out of Boltzmann for profile '{profile}'. The key was removed from SCI; revoke it separately "
            'on Boltzmann if needed. Other profiles, provider preferences, job records and downloaded '
            'outputs remain intact. Submitted jobs were not cancelled.')
