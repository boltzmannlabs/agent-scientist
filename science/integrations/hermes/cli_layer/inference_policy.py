"""SCI's LLM-only sharing policy, consumed through the distribution entry point."""
from functools import wraps


def active(config=None):
    from hermes_constants import get_hermes_home,get_default_hermes_root
    from plugins.boltzmann.host import prototype_root
    from hermes_cli.config import read_user_config_raw
    home=get_hermes_home().resolve()
    if not home.is_relative_to(prototype_root()/'data'):return False
    root=get_default_hermes_root(home=home)
    # The effective reader may be serving native last-known-good recovery. Re-reading
    # a broken root file here would defeat that contract, including for non-SCI homes.
    raw=config if config is not None and root.resolve()==home else read_user_config_raw(root/'config.yaml')
    return raw.get('plugins',{}).get('entries',{}).get('boltzmann',{}).get('settings',{}).get('shared_inference') is True


def config_view(config,*,home=None):
    from hermes_constants import get_hermes_home
    if home is not None and home.resolve()!=get_hermes_home().resolve():
        from plugins.boltzmann.host import profile_scope,prototype_root
        if not home.resolve().is_relative_to(prototype_root()/'data'):return config
        with profile_scope(home):return config_view(config)
    from plugins.boltzmann.host import prototype_root
    if not get_hermes_home().resolve().is_relative_to(prototype_root()/'data'):
        return config
    # Service-owned credentials and transports must not become named custom routes.
    # The service reads its endpoint settings from raw config; preserve native revocation.
    from providers import get_provider_profile
    entries=config.get('providers') or {}
    owned=[name for name in entries if (profile:=get_provider_profile(name)) is not None
           and getattr(profile,'credential_scope','shared')=='profile']
    if owned:
        config={**config,'providers':dict(entries)}
        for name in owned:
            row=entries[name]
            if isinstance(row,dict) and row.get('enabled') is False:
                config['providers'][name]={'enabled':False}
            else:
                config['providers'].pop(name,None)
    if not active(config):return config
    from .shared_llm import provider_config
    return provider_config(config)


def with_credentials(function):
    @wraps(function)
    def run(*args,**kwargs):
        if not active():return function(*args,**kwargs)
        from .shared_llm import with_shared_credentials
        return with_shared_credentials(function)(*args,**kwargs)
    return run


def publish(provider,**kwargs):
    if not active():return
    from .shared_provider_lifecycle import publish as save
    save(provider,**kwargs)


def enforce_access(provider):
    if not active():return
    from hermes_cli.runtime_provider import frozen_runtime_config
    from plugins.boltzmann.host import read_config
    from .shared_provider_lifecycle import enforce_runtime_access
    with frozen_runtime_config(config_view(read_config())):
        enforce_runtime_access(provider)


def credential(provider):
    if not active() or provider!='openai-codex':return None
    from .auth_codex_shared import external_credentials
    return external_credentials(read_only=True)


def runtime_override(provider,*,explicit_api_key=None,explicit_base_url=None):
    if explicit_api_key or explicit_base_url:return None
    result=credential(provider)
    return {'provider':provider,'api_mode':'codex_responses',**result} if result else None


def login(provider,args,*,force_new=False):
    if not active() or provider!='openai-codex':return False
    from . import auth_codex_shared as codex
    from hermes_cli import auth
    from hermes_cli.auth_codex import _codex_base_url
    kind,credentials=codex.choose_credentials(args,force_new=force_new)
    if kind=='external':
        codex.link_external(credentials['home'],expected_token=credentials['api_key'])
    elif kind=='fresh':
        auth._save_codex_tokens(credentials['tokens'],credentials.get('last_refresh'))
    auth._update_config_for_provider(provider,_codex_base_url())
    publish(provider,preferred_token=credentials.get('api_key') or credentials.get('tokens',{}).get('access_token',''))
    print('Codex authentication verified. Shared login available across profiles.')
    return True


def add_credential(provider,args,pool):
    if not active() or provider!='openai-codex':return False
    from .auth_codex_shared import add_credential as add
    return add(args,pool)


def before_request(agent):
    if getattr(agent,'api_mode',None)!='codex_responses':return
    result=credential(agent.provider)
    if result is None:return
    from openai import OpenAI
    if not isinstance(agent.client,OpenAI):
        raise RuntimeError('The linked Codex login requires the supported OpenAI response transport.')
    agent.api_key=result['api_key']
    agent.client.api_key=result['api_key']


def load():
    import sys
    return sys.modules[__name__]
