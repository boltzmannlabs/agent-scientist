"""Boltzmann model routes use only their owning profile's approved credential."""
from pathlib import Path
from contextlib import contextmanager
from urllib.parse import urlsplit
from .host import get_home, read_config, profile_scope
PROVIDER='boltzmann_models'
MODELS=('qwen','discoveryrsi','glm','codex')
DEFAULT_BASE_URL='http://100.87.197.84:8010/v1'
LOGIN_REQUIRED='You are not authorized to use Boltzmann models in this profile. Run /boltzmann_login.'

def owner_home():
    from .specialists.policy import current_policy
    policy=current_policy()
    if policy and policy.execution_home and str(get_home())==policy.execution_home:
        return Path(policy.home)
    return get_home()

@contextmanager
def owner_scope(expected=None):
    home=owner_home()
    if expected is not None and home!=Path(expected).resolve():
        raise PermissionError('This client belongs to another profile. '+LOGIN_REQUIRED)
    with profile_scope(home):yield home

def endpoint():
    config=read_config()
    model=config.get('model') or {}
    selected=model.get('base_url') if model.get('provider')==PROVIDER else None
    value=selected or config.get('providers',{}).get(PROVIDER,{}).get('base_url') or DEFAULT_BASE_URL
    value=value.strip().rstrip('/');parsed=urlsplit(value)
    if parsed.scheme not in {'http','https'} or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError('Boltzmann endpoint must be HTTP(S) without credentials, query or fragment.')
    return value

def credentials(*,strict=False):
    from .auth import available,current_key
    with owner_scope():
        if not available():
            if strict:raise PermissionError(LOGIN_REQUIRED)
            key=''
        else:key=current_key()
        return {'provider':PROVIDER,'api_key':key,'base_url':endpoint(),'source':'profile Boltzmann authorization'}

def setup_model(current_model=''):
    from .auth import require_authorized
    from .host import update_config
    require_authorized()
    from hermes_cli.config import read_user_config_raw
    from hermes_cli.model_setup_flows_common import _pick_model_or_prompt
    selected=_pick_model_or_prompt(list(MODELS),'Model name: ',current_model=current_model)
    if selected not in MODELS:return False
    update_config(lambda c:c.update(model={'provider':PROVIDER,'default':selected,'base_url':endpoint(),'api_mode':'chat_completions'}))
    return True

def account_usage():
    from .auth import available,current_key
    from .model_response import latest_response
    return latest_response(get_home(),endpoint(),current_key()) if available() else None
