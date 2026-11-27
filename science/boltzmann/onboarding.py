"""Masked, profile-specific login; scientific operations never run during verification."""
from pathlib import Path
from .auth import KEY_NAME, authorize_saved_key, current_key, fingerprint
from .authentication import PLATFORM_URL
from .nodeapi_helpers import authenticate_api_key
from .host import get_home, save_secret, update_config, storage_lock

MANAGED_MESSAGE = 'Boltzmann setup is unavailable in a managed installation. Contact your administrator.'


def _managed_refusal():
    from hermes_cli.config import is_managed
    if is_managed():
        from .authentication import AuthenticationResult
        return AuthenticationResult(False, MANAGED_MESSAGE)


def register_skills(ctx):
    ctx.register_skill('tools',Path(__file__).parent/'skills/boltzmann-tools/SKILL.md',
        description='Scientific Boltzmann catalog, contracts and authorized execution.')


def enable_toolset():
    from .profile_boltzmann import enable
    update_config(enable)


def verify_and_save(*, token=None):
    if refused := _managed_refusal():
        return refused
    print(f'Get your Boltzmann API key by logging in here: {PLATFORM_URL}')
    if token is None:
        from hermes_cli.secret_prompt import masked_secret_prompt
        token=masked_secret_prompt('Boltzmann API key: ')
    result=authenticate_api_key(token)
    if not result.authenticated:
        return result
    # Concurrent callers cannot authorize a key different from the verified one.
    with storage_lock(get_home()/'boltzmann-login'):
        verified=fingerprint(token.strip())
        save_secret(KEY_NAME,token.strip())
        enable_toolset()
        authorize_saved_key(expected_fingerprint=verified)
    from hermes_cli.plugins import discover_plugins
    discover_plugins(force=True)  # Registration changes; existing agents keep frozen prompt/tool snapshots.
    return result


def finish_login(result,*,include_account=True):
    """Finalize runtime activation after publishing a verified profile credential."""
    if not result.authenticated:return result.message
    from .gateway_activation import refresh_workflow
    notice=refresh_workflow()
    account=result.account_summary()+'\n' if include_account else ''
    return account+'Boltzmann tools authorized for this profile. Start /new to load them; current conversation unchanged.'+ ('\n'+notice if notice else '')


def login(*, token=None):
    return finish_login(verify_and_save(token=token))

def connect(*,token=None,include_account=True):
    """Interactive surfaces select a default only on the first authorized connection."""
    if refused := _managed_refusal():
        return refused, refused.message
    from .auth import available
    was_connected=available()
    result=verify_and_save(token=token)
    message=finish_login(result,include_account=include_account)
    if result.authenticated and not was_connected:
        from .model_gateway import save_login_default
        try:message+='\n'+save_login_default()
        except (OSError,ValueError,RuntimeError):
            message+='\nBoltzmann is connected, but its model default could not be saved. Choose a model under Models.'
    return result,message


def add_boltzmann(ctx, raw_args='', **kwargs):
    if raw_args.strip():
        return 'Usage: /boltzmann_login. Enter keys only in the masked prompt.'
    try:
        return login()
    except (EOFError,KeyboardInterrupt):
        return 'Boltzmann login cancelled.'
