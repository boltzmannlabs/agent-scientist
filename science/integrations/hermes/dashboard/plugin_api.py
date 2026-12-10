"""SCI dashboard routes; the native host supplies profile scope and authentication."""
import configparser
import json
import os
from pathlib import Path
import re
import time
import urllib.parse
import urllib.request

from fastapi import APIRouter,HTTPException
from plugins.boltzmann.catalog import catalog_rows
from plugins.boltzmann.auth import available
from plugins.boltzmann.profiles import list_profiles
from plugins.boltzmann.model_gateway import account_usage
router=APIRouter()

DEFAULT_UPDATE_URL='https://github.com/boltzmannlabs/Agent-Scientist.git'
_UPDATE_CACHE_TTL=300.0
_update_cache:dict[tuple[str,str,str],tuple[float,dict]]={}
_GITHUB_REPO_RE=re.compile(r'^(?:https?://github\.com/|git@github\.com:|ssh://git@github\.com/)([^/]+)/([^/]+?)(?:\.git)?/?$')


def _parse_github_repo(url:str|None)->tuple[str,str]|None:
    if not url:
        return None
    match=_GITHUB_REPO_RE.match(url.strip())
    if not match:
        return None
    return match.group(1),match.group(2)


def _resolve_git_dir(checkout:Path)->Path|None:
    git_path=checkout/'.git'
    if git_path.is_dir():
        return git_path
    if git_path.is_file():
        text=git_path.read_text(encoding='utf-8').strip()
        if text.startswith('gitdir:'):
            target=Path(text[7:].strip())
            return target if target.is_absolute() else (checkout/target).resolve()
    return None


def _git_head_and_origin(checkout:Path)->tuple[str|None,str,str]:
    url=DEFAULT_UPDATE_URL
    branch='main'
    commit=None
    git_dir=_resolve_git_dir(checkout)
    if not git_dir:
        return commit,url,branch
    config_path=git_dir/'config'
    if config_path.is_file():
        parser=configparser.ConfigParser()
        try:
            parser.read(config_path,encoding='utf-8')
            if parser.has_option('remote "origin"','url'):
                url=parser.get('remote "origin"','url').strip() or url
        except (OSError,configparser.Error):
            pass
    head_path=git_dir/'HEAD'
    if not head_path.is_file():
        return commit,url,branch
    head_text=head_path.read_text(encoding='utf-8').strip()
    if head_text.startswith('ref:'):
        ref=head_text[4:].strip()
        branch=ref[len('refs/heads/'):] if ref.startswith('refs/heads/') else ref.rsplit('/',1)[-1]
        ref_file=git_dir/ref
        if ref_file.is_file():
            commit=ref_file.read_text(encoding='utf-8').strip() or None
        elif (git_dir/'packed-refs').is_file():
            for line in (git_dir/'packed-refs').read_text(encoding='utf-8').splitlines():
                if not line or line.startswith(('#','^')):
                    continue
                parts=line.split(' ',1)
                if len(parts)==2 and parts[1].strip()==ref:
                    commit=parts[0].strip() or None
                    break
    elif head_text:
        commit=head_text
    return commit,url,branch


def _resolve_update_source()->tuple[str|None,str,str|None,str]:
    from plugins.boltzmann.host import state_root
    try:
        root=state_root()
    except (OSError,ValueError):
        return None,'main',None,''
    checkout_file=root/'runtime'/'checkout.json'
    if checkout_file.is_file():
        try:
            data=json.loads(checkout_file.read_text(encoding='utf-8'))
            checkout=data.get('checkout') if isinstance(data,dict) else None
            if isinstance(checkout,str) and checkout:
                commit,url,branch=_git_head_and_origin(Path(checkout))
                return url,branch,commit,'git pull'
        except (OSError,ValueError):
            pass
    source_file=root/'update-source.json'
    if source_file.is_file():
        try:
            data=json.loads(source_file.read_text(encoding='utf-8'))
            if isinstance(data,dict):
                url=data.get('url') or DEFAULT_UPDATE_URL
                branch=data.get('branch') or 'main'
                commit=data.get('commit') if isinstance(data.get('commit'),str) else None
                return url,branch,commit,'sci update'
        except (OSError,ValueError):
            pass
    return None,'main',None,''


def _check_remote_commits(url:str,branch:str,installed_commit:str,update_command:str,*,force:bool=False)->dict:
    parsed=_parse_github_repo(url)
    if not parsed:
        return {'behind':None,'update_available':False,'update_command':update_command,
                'message':'Remote update checks are only supported for GitHub repositories.'}
    cache_key=(url,branch,installed_commit)
    now=time.monotonic()
    if not force:
        cached=_update_cache.get(cache_key)
        if cached and now-cached[0]<_UPDATE_CACHE_TTL:
            return dict(cached[1])
    owner,repo=parsed
    compare_spec=f'{urllib.parse.quote(installed_commit,safe="")}...{urllib.parse.quote(branch,safe="")}'
    api_url=f'https://api.github.com/repos/{urllib.parse.quote(owner,safe="")}/{urllib.parse.quote(repo,safe="")}/compare/{compare_spec}'
    request=urllib.request.Request(
        api_url,
        headers={'Accept':'application/vnd.github+json','User-Agent':'agent-scientist'},
    )
    try:
        with urllib.request.urlopen(request,timeout=4.0) as response:
            payload=json.loads(response.read().decode('utf-8'))
        ahead_by=payload.get('ahead_by') if isinstance(payload,dict) else None
        if not isinstance(ahead_by,int) or isinstance(ahead_by,bool):
            raise ValueError('Invalid compare payload')
    except (OSError,ValueError):
        return {'behind':None,'update_available':False,'update_command':update_command,
                'message':'Could not reach the remote repository to check for updates.'}
    if ahead_by>0:
        suffix='s' if ahead_by!=1 else ''
        result={'behind':ahead_by,'update_available':True,'update_command':update_command,
                'message':f'Update available ({ahead_by} new commit{suffix}). Run `{update_command}` to update.'}
    else:
        result={'behind':0,'update_available':False,'update_command':update_command,
                'message':'Up to date.'}
    _update_cache[cache_key]=(now,result)
    return dict(result)


@router.get('/distribution/update/check')
def distribution_update_status(force:bool=False):
    try:metadata=json.loads((Path(__file__).resolve().parents[3]/'.sci-build.json').read_text())
    except (OSError,ValueError) as error:
        raise HTTPException(503,'SCI build metadata is unavailable. Rebuild this independent distribution before checking its version.') from error
    base={'install_method':'sci-distribution','current_version':metadata['distribution_version'],
          'runtime_release':metadata['release'],'runtime_commit':metadata['commit'],
          'behind':None,'update_available':False,'can_apply':False,'update_command':'',
          'message':'Updates are managed by the SCI distribution and reviewed Hermes pins. No published release feed is configured for this prototype.'}
    url,branch,installed_commit,update_command=_resolve_update_source()
    if update_command:
        base['update_command']=update_command
    if os.environ.get('SCI_DISABLE_UPDATE_CHECK')=='1' or not installed_commit or not _parse_github_repo(url):
        return base
    remote=_check_remote_commits(url,branch,installed_commit,update_command,force=force)
    base.update(remote)
    return base


@router.post('/distribution/update')
def distribution_update_refusal():
    return {'ok':False,'pid':None,'name':'sci-distribution-update','error':'managed_distribution',
        'message':'Use the SCI distribution upgrade procedure. This assembled runtime cannot be updated in place.'}

@router.get('/catalog')
def catalog(query:str=''):
    return {'authorized':available(),'tools':catalog_rows(query=query)}

@router.get('/profiles')
def profiles():
    return {'profiles':list_profiles()}

@router.get('/account')
def account():
    snapshot=account_usage()
    return {'provider':'boltzmann_models','details':list(snapshot.details) if snapshot else [],
            'available':snapshot is not None,'authorization':available()}


@router.get('/science/options')
def science_options():
    from plugins.boltzmann.profile_api import options
    return options()

@router.post('/science/discover')
def science_discover(body:dict):
    from plugins.boltzmann.services import discover
    try:return discover(**body)
    except (ValueError,OSError,PermissionError) as error:raise HTTPException(400,str(error)) from error

@router.post('/science')
def science_create(body:dict):
    from plugins.boltzmann.profile_api import create
    try:return create(body)
    except (ValueError,OSError,PermissionError) as error:raise HTTPException(400,str(error)) from error

@router.post('/login')
def boltzmann_login(body:dict):
    from plugins.boltzmann.onboarding import connect
    if not isinstance(body.get('api_key'),str) or not body['api_key'].strip():raise HTTPException(400,'Enter a Boltzmann API key.')
    try:
        result,message=connect(token=body['api_key'])
        return {'message':message,'authorized':result.authenticated,'ok':result.authenticated}
    except (ValueError,OSError,PermissionError) as error:raise HTTPException(400,str(error)) from error


@router.get('/status')
def account_status(verify:bool=False):
    from plugins.boltzmann.auth import current_key
    from plugins.boltzmann.nodeapi_helpers import authenticate_api_key
    key=current_key()
    authorized=bool(key and available())
    result={'authorized':authorized,'verified':False,
        'message':'Account connected. Check status to refresh credits.' if authorized else 'Connect your Boltzmann account to enable scientific tools.'}
    if verify and authorized:
        receipt=authenticate_api_key(key)
        if current_key()!=key or not available():
            return {'authorized':False,'verified':False,'message':'Login changed during verification. Check status again.'}
        result.update(verified=receipt.authenticated,message=receipt.message)
        if receipt.authenticated:
            result.update(email=receipt.email,credits=receipt.credits,frozen_credits=receipt.frozen_credits)
    return result


@router.get('/tools')
def scientific_tools(query:str=''):
    import json
    from plugins.boltzmann.catalog import registry_path
    registry=json.loads(registry_path().read_text())
    tools=registry['tools'].values() if isinstance(registry['tools'],dict) else registry['tools']
    definitions={tool['display_name']:tool.get('description','') for tool in tools}
    return {'tools':[dict(row,section=row['domain'],description=definitions.get(row['name']) or 'See the scientific workflow contract for required inputs and outputs.') for row in catalog_rows(query=query)],
        'notice':'Catalog visibility does not grant execution permission. '+('Authorized for this profile.' if available() else 'Connect this profile before running Boltzmann tools.')}

from plugins.boltzmann.dashboard.output_api import router as output_router
router.include_router(output_router)
