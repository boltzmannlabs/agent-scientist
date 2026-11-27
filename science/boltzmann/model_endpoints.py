"""Retire only the shipped private gateway; preserve reviewed custom endpoints."""

LEGACY_BASE_URL = 'http://100.87.197.84:8010/v1'
PUBLIC_BASE_URL = 'https://sciagent.boltzmann.co.in/v1'
PROVIDER_NAMES = ('boltzmann_models', 'boltzmann-models')


def canonical_endpoint(value):
    normalized = str(value).strip().rstrip('/')
    return PUBLIC_BASE_URL if normalized == LEGACY_BASE_URL else value


def migrate_endpoints(config):
    changed = []

    def update(route, path):
        if isinstance(route, dict):
            value = route.get('base_url')
            if isinstance(value, str) and value.strip().rstrip('/') == LEGACY_BASE_URL:
                route['base_url'] = PUBLIC_BASE_URL
                changed.append(path + '.base_url')

    model = config.get('model')
    if isinstance(model, dict) and model.get('provider') in PROVIDER_NAMES:
        update(model, 'model')
    for name in PROVIDER_NAMES:
        update((config.get('providers') or {}).get(name), 'providers.' + name)
    for name, route in (config.get('auxiliary') or {}).items():
        if isinstance(route, dict) and route.get('provider') in PROVIDER_NAMES:
            update(route, 'auxiliary.' + name)
    return changed


def migrate_saved_endpoints():
    from hermes_cli.config import _CONFIG_LOCK, atomic_config_replace
    from .host import get_home, read_config, storage_lock

    path = get_home() / 'config.yaml'
    with storage_lock(path), _CONFIG_LOCK:
        config = read_config()
        changed = migrate_endpoints(config)
        if changed:
            atomic_config_replace(path, config)
    return changed
