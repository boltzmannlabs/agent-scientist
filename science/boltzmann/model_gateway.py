"""Boltzmann model routes use only their owning profile's approved credential."""
from pathlib import Path
from contextlib import contextmanager
from urllib.parse import urlsplit
from .host import get_home, read_config, profile_scope
from .model_endpoints import PUBLIC_BASE_URL, PROVIDER_NAMES, migrate_endpoints
PROVIDER='boltzmann_models'
DEFAULT_BASE_URL=PUBLIC_BASE_URL
LOGIN_REQUIRED='You are not authorized to use Boltzmann models in this profile. Run /boltzmann_login.'
# The model a new conversation starts with. Its gateway route has no reasoning control: the
# gateway runs Inkling at its lowest effort and strips reasoning from replies.
DEFAULT_MODEL='inkling'
DEFAULT_EFFORT='medium'
MODEL_CACHE_TTL_SECONDS=180
# Gateway aliases whose route takes a chosen reasoning effort.
REASONING_MODELS=('discoveryrsi',)

def reasoning_efforts(model):
    return ('low','medium','high') if model in REASONING_MODELS else ()

def save_login_default():
    from .auth import available,current_key
    from .host import update_config
    with owner_scope():
        if not available():raise PermissionError(LOGIN_REQUIRED)
        key,base=current_key(),endpoint()
        if DEFAULT_MODEL not in (catalog_models() or []):
            return f'Model default unchanged: {DEFAULT_MODEL} is unavailable in the gateway catalog. Choose a model under Models.'
        def change(config):
            if not available() or current_key()!=key or endpoint()!=base:
                raise ValueError('Boltzmann login changed while selecting its default.')
            config['model']={'provider':PROVIDER,'default':DEFAULT_MODEL,'base_url':base,'api_mode':'chat_completions'}
            if reasoning_efforts(DEFAULT_MODEL):
                config.setdefault('agent',{})['reasoning_effort']=DEFAULT_EFFORT
            catalog=config.get('model_catalog') or {}
            if 'excluded_providers' in catalog:
                catalog['excluded_providers']=[p for p in catalog['excluded_providers'] if p not in PROVIDER_NAMES]
            for name in PROVIDER_NAMES:
                entry=(config.get('providers') or {}).get(name)
                if isinstance(entry,dict) and entry.get('enabled') is False:entry['enabled']=True
        update_config(change)
    effort=f' · {DEFAULT_EFFORT} effort.' if reasoning_efforts(DEFAULT_MODEL) else '.'
    return f'New-conversation default: {PROVIDER} / {DEFAULT_MODEL}{effort}'

def owner_home():
    from .specialists.policy import current_policy
    from .specialists.extensions import setup_model_owner
    policy=current_policy()
    if policy and policy.execution_home and str(get_home())==policy.execution_home:
        return Path(policy.home)
    return setup_model_owner(get_home()) or get_home()

@contextmanager
def owner_scope(expected=None):
    home=owner_home()
    if expected is not None and home!=Path(expected).resolve():
        raise PermissionError('This client belongs to another profile. '+LOGIN_REQUIRED)
    with profile_scope(home):yield home

def endpoint():
    config=read_config()
    migrate_endpoints(config)
    model=config.get('model') or {}
    selected=model.get('base_url') if model.get('provider') in PROVIDER_NAMES else None
    providers=config.get('providers') or {}
    value=next((providers[name].get('base_url') for name in PROVIDER_NAMES
                if isinstance(providers.get(name),dict) and providers[name].get('base_url')),None) or selected or DEFAULT_BASE_URL
    value=value.strip().rstrip('/');parsed=urlsplit(value)
    if parsed.scheme not in {'http','https'} or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError('Boltzmann endpoint must be HTTP(S) without credentials, query or fragment.')
    return value

def catalog_models(*,force_refresh=False,timeout=8.0):
    """Use native discovery/cache with the owning profile's authorized credential."""
    from .auth import available,current_key
    from providers import get_provider_profile
    from providers.base import ProviderProfile
    from hermes_cli.models import cached_fetch_api_models
    from hermes_cli.model_switch_providers import _NativePickerModelList

    with owner_scope():
        if not available():return []
        key,base=current_key(),endpoint()
        profile=get_provider_profile(PROVIDER)
        def fetch():
            models=ProviderProfile.fetch_models(profile,api_key=key,base_url=base,timeout=timeout)
            if models is None:return None
            return _NativePickerModelList(dict.fromkeys(name for name in models if isinstance(name,str) and name.strip()))
        models=cached_fetch_api_models(
            key,base,timeout=timeout,force_refresh=force_refresh,
            fetch_models=fetch,ttl_seconds=MODEL_CACHE_TTL_SECONDS)
        if not available() or current_key()!=key or endpoint()!=base:return []
        return models

def credentials(*,strict=False):
    from .auth import available,current_key
    with owner_scope():
        if not available():
            if strict:raise PermissionError(LOGIN_REQUIRED)
            key=''
        else:key=current_key()
        return {'provider':PROVIDER,'api_key':key,'base_url':endpoint(),'source':'profile Boltzmann authorization'}

def setup_model(current_model=''):
    from .auth import available, require_authorized
    from .authentication import VerificationUnavailable
    from .host import update_config
    from .onboarding import finish_login, verify_and_save
    from hermes_cli.auth_model_picker import note_model_choice_saved
    from hermes_cli.model_setup_flows_common import _pick_model_or_prompt

    with owner_scope():
        try:
            if available():
                require_authorized()
            else:
                result = verify_and_save()
                print(finish_login(result))
                if not result.authenticated:
                    return False
        except (KeyboardInterrupt, EOFError):
            print('Boltzmann sign-in cancelled.')
            return False
        except (PermissionError, VerificationUnavailable) as error:
            print(error)
            return False

        models = catalog_models(force_refresh=True)
        if not models:
            print('No Boltzmann models could be loaded. Check this profile’s authorization and gateway connectivity.')
            return False
        selected = _pick_model_or_prompt(models, 'Model name: ', current_model=current_model)
        if selected not in models:
            return False
        update_config(lambda config: config.update(model={
            'provider': PROVIDER, 'default': selected, 'base_url': endpoint(), 'api_mode': 'chat_completions',
        }))
        note_model_choice_saved()
        return True


def latest_gateway_usage():
    """A response footer must not make a separate account request or invent metadata."""
    from .auth import available,current_key
    from .model_response import latest_response
    with owner_scope() as home:
        return latest_response(home,endpoint(),current_key()) if available() else None

def account_usage():
    from .auth import available,current_key
    from .account_snapshot import AccountUsageSnapshot
    from .authentication import AUTHENTICATE_URL
    from .nodeapi_helpers import authenticate_api_key
    from datetime import datetime,timezone
    with owner_scope() as home:
        if not available():return None
        key=current_key()
        snapshot=latest_gateway_usage()
        if snapshot is not None:return snapshot
        result=authenticate_api_key(key)
    details=()
    if result.authenticated:
        details=tuple(line for line in (
            f'Email: {result.email}' if result.email else '',
            f'Available credits: {result.credits:,.2f}' if result.credits is not None else 'Available credits: not provided',
            f'Frozen credits: {result.frozen_credits:,.2f}' if result.frozen_credits is not None else 'Frozen credits: not provided') if line)
    return AccountUsageSnapshot(provider=PROVIDER,source=AUTHENTICATE_URL,fetched_at=datetime.now(timezone.utc),
        title='Boltzmann account',details=details,
        unavailable_reason=None if details else 'Account balance unavailable; verify /boltzmann_login.')
