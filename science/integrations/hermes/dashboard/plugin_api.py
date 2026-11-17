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
    from plugins.boltzmann.onboarding import verify_and_save,login_message
    if not isinstance(body.get('api_key'),str) or not body['api_key'].strip():raise HTTPException(400,'Enter a Boltzmann API key.')
    try:
        result=verify_and_save(token=body['api_key'])
        return {'message':login_message(result),'authorized':result.authenticated}
    except (ValueError,OSError,PermissionError) as error:raise HTTPException(400,str(error)) from error
