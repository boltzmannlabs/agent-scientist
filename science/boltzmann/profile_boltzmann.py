"""Plugin-wide Boltzmann selection for native SCI profiles."""
from .host import get_home, read_config, storage_lock


def selected(config):
    plugins = config.get('plugins', {})
    if ('boltzmann' in plugins.get('disabled', []) or
            'boltzmann' in config.get('agent', {}).get('disabled_toolsets', [])):
        return False
    return ('plugin:boltzmann' in config.get('science', {}).get('services', []) or
            'boltzmann' in config.get('platform_toolsets', {}).get('cli', []))


def enable(config):
    """Publish the full connector after explicit selection and credential setup."""
    plugins = config.setdefault('plugins', {})
    plugins['enabled'] = list(dict.fromkeys([*plugins.get('enabled', []), 'boltzmann']))
    plugins['disabled'] = [name for name in plugins.get('disabled', []) if name != 'boltzmann']
    agent = config.setdefault('agent', {})
    if 'disabled_toolsets' in agent:
        agent['disabled_toolsets'] = [name for name in agent['disabled_toolsets'] if name != 'boltzmann']
    toolsets = config.setdefault('platform_toolsets', {}).setdefault('cli', ['hermes-cli'])
    if 'boltzmann' not in toolsets:
        toolsets.append('boltzmann')
    config.setdefault('science', {})['modules'] = ['*']


def _needs_migration(config):
    if not selected(config):
        return False
    return (config.get('science', {}).get('modules') not in (None, ['*']) or
            'boltzmann' not in config.get('platform_toolsets', {}).get('cli', []) or
            'boltzmann' not in config.get('plugins', {}).get('enabled', []))


def migrate_saved_selection():
    """Repair a previously selected native profile using only its local authorization."""
    from hermes_cli.config import _CONFIG_LOCK, atomic_config_replace, is_managed
    from .auth import available

    home = get_home()
    path = home / 'config.yaml'
    legacy = home / 'science-profile.json'
    if is_managed() or not path.is_file() or path.is_symlink() or legacy.exists() or legacy.is_symlink():
        return False
    if not _needs_migration(read_config()):
        return False
    with storage_lock(home / 'profile-update'), storage_lock(path), _CONFIG_LOCK:
        if any((home / 'profile-transactions').glob('*/manifest.json')):
            return False
        config = read_config()
        if not _needs_migration(config) or not available():
            return False
        enable(config)
        atomic_config_replace(path, config)
        return True
