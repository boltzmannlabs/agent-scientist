"""Output cards use native session/profile authorization and file transport."""
import asyncio
from pathlib import Path
from fastapi import APIRouter,Request
from hermes_cli.web_routers import files

router=APIRouter()

@router.get('/outputs/list')
async def list_outputs(request:Request,path:str='.',profile:str|None=None,session_id:str|None=None):
    session=await files._fs_owned_session(session_id,profile)
    remote=await asyncio.to_thread(files._remote_fs_backend,path,profile)
    target=path if remote is not None else str(await files._fs_download_path(path,profile,session_id,session=session))
    result=await files.fs_list(target,request,profile)
    if result.get('error'):
        from fastapi import HTTPException
        raise HTTPException(404 if result['error']=='ENOENT' else 403,'Output directory is unavailable in this conversation.')
    return {'read_only':True,'root':None,'locked_root':None,'can_change_path':True,
        'path':target,'parent':None if target in {'/','.'} else str(Path(target).parent),
        'entries':[{'name':entry['name'],'path':entry['path'],'is_directory':entry['isDirectory'],
                    'size':None,'mtime':0,'mime_type':None} for entry in result['entries']]}

@router.get('/outputs/read')
async def read_output(request:Request,path:str,profile:str|None=None,session_id:str|None=None):
    response=await files.fs_read_data_url(path,request,profile,session_id)
    import json,base64
    from fastapi.responses import JSONResponse
    value=json.loads(response.body) if isinstance(response,JSONResponse) else response
    data=value['dataUrl'];mime=data[5:].split(';',1)[0]
    size=len(base64.b64decode(data.split(',',1)[1]))
    return {'name':path.replace('\\','/').rsplit('/',1)[-1],'path':path,'size':size,
            'mime_type':mime,'data_url':data}
