"""SCI dashboard routes; the native host supplies profile scope and authentication."""
from fastapi import APIRouter,HTTPException
from plugins.boltzmann.catalog import catalog_rows
from plugins.boltzmann.auth import available
from plugins.boltzmann.profiles import list_profiles
from plugins.boltzmann.model_gateway import account_usage
router=APIRouter()


@router.get('/distribution/update/check')
def distribution_update_status():
    import json
    from pathlib import Path
    try:metadata=json.loads((Path(__file__).resolve().parents[3]/'.sci-build.json').read_text())
    except (OSError,ValueError) as error:
        raise HTTPException(503,'SCI build metadata is unavailable. Rebuild this independent distribution before checking its version.') from error
    return {'install_method':'sci-distribution','current_version':metadata['distribution_version'],
        'runtime_release':metadata['release'],'runtime_commit':metadata['commit'],
        'behind':None,'update_available':False,'can_apply':False,'update_command':'',
        'message':'Updates are managed by the SCI distribution and reviewed Hermes pins. No published release feed is configured for this prototype.'}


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
