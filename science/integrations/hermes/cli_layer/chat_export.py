"""SCI's human-only export, rendered from native retained conversation storage."""
import shlex
from pathlib import Path
from plugins.boltzmann.host import get_home,atomic_write_bytes
from hermes_cli.session_export import render_sessions_export


def export_chat(cli,command):
    try:
        args=shlex.split(command)
        if len(args)>2:raise ValueError('Usage: /export-chat [output.md]')
        db=getattr(cli,'_session_db',None)
        session_id=getattr(cli,'session_id',None)
        session=db.export_session(session_id,include_compacted=True) if db and session_id else None
        if session is None:session={'id':session_id or 'chat','messages':getattr(cli,'conversation_history',[]) or []}
        messages=[]
        for message in session.get('messages',[]):
            if message.get('role') not in {'user','assistant'}:continue
            content=message.get('content')
            if isinstance(content,list):content='\n'.join(part['text'] for part in content if isinstance(part,dict) and isinstance(part.get('text'),str))
            if isinstance(content,str) and content.strip():messages.append({**message,'content':content})
        if not messages:raise ValueError('There are no saved user/assistant messages to export.')
        if len(args)==2:target=Path(args[1]).expanduser().absolute()
        else:
            safe=''.join(c for c in str(session_id or 'chat') if c.isalnum() or c in '-_')
            target=get_home()/'sessions/saved'/('sci_chat_'+safe+'.md')
        if target.is_symlink():raise ValueError('Export destination cannot be a symbolic link.')
        target.parent.mkdir(parents=True,exist_ok=True)
        rendered=render_sessions_export([{**session,'messages':messages}],fmt='markdown')
        atomic_write_bytes(target,rendered.encode(),mode=0o600,fsync_dir=True)
        cli._console_print('Chat exported to '+str(target))
        return target
    except (ValueError,OSError,RuntimeError) as error:
        cli._console_print('Chat export failed: '+str(error))
        return None
