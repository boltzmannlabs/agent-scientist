"""Check local model configuration for the installer's Quick Setup handoff."""


def model_configured():
    from hermes_cli.auth import _openrouter_auto_detected, get_auth_status, has_usable_secret
    from hermes_cli.config import get_env_value_prefer_dotenv, load_config_readonly, split_model_config_default
    from hermes_cli.providers import normalize_provider
    from hermes_cli.runtime_provider_custom import named_custom_provider_config_path
    from plugins.boltzmann.auth import available
    from plugins.boltzmann.model_endpoints import PROVIDER_NAMES

    config = load_config_readonly()
    model = config.get('model')
    if isinstance(model, str):
        model = {'default': model}
    if not isinstance(model, dict):
        return False
    default, pinned = split_model_config_default(model.get('default'))
    if not default:
        return False
    provider = normalize_provider(pinned or model.get('provider') or '')
    if provider in PROVIDER_NAMES:
        # The starter config selects Boltzmann even before the user authorizes it.
        return available()
    if provider in {'', 'auto'}:
        from hermes_cli.main import _has_any_provider_configured

        return _has_any_provider_configured()
    if provider == 'openrouter':
        return _openrouter_auto_detected(get_env_value_prefer_dotenv)
    if provider == 'custom' and model.get('base_url'):
        return True
    if named_custom_provider_config_path(provider, config):
        return True
    return has_usable_secret(model.get('api_key')) or bool(get_auth_status(provider).get('logged_in'))


if __name__ == '__main__':
    raise SystemExit(0 if model_configured() else 3)
