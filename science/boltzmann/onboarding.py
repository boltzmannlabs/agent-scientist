"""Masked, profile-specific login; scientific operations never run during verification."""
from pathlib import Path
from .auth import KEY_NAME, authorize_saved_key, current_key, fingerprint
from .authentication import PLATFORM_URL
from .nodeapi_helpers import authenticate_api_key
from .host import get_home, save_secret, update_config, storage_lock


def register_skills(ctx):
    ctx.register_skill('tools',Path(__file__).parent/'skills/boltzmann-tools/SKILL.md',
        description='Scientific Boltzmann catalog, contracts and authorized execution.')


def enable_toolset():
    def change(config):
        plugins=config.setdefault('plugins',{})
        plugins['enabled']=list(dict.fromkeys([*plugins.get('enabled',[]),'boltzmann']))
        plugins['disabled']=[x for x in plugins.get('disabled',[]) if x!='boltzmann']
        selections=config.setdefault('platform_toolsets',{}).setdefault('cli',['hermes-cli'])
        if 'boltzmann' not in selections:selections.append('boltzmann')
        science=config.get('science')
        if isinstance(science,dict) and not science.get('modules'):science['modules']=['*']
    update_config(change)


def verify_and_save(*, token=None):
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


def login_message(result):
    if not result.authenticated:return result.message
    return result.account_summary()+'\nBoltzmann tools authorized for this profile. Start /new to load them; current conversation unchanged.'


def login(*, token=None):
    return login_message(verify_and_save(token=token))


def add_boltzmann(ctx, raw_args='', **kwargs):
    if raw_args.strip():
        return 'Usage: /boltzmann_login or /add_boltzmann. Enter keys only in the masked prompt.'
    try:
        return login()
    except (EOFError,KeyboardInterrupt):
        return 'Boltzmann login cancelled.'
