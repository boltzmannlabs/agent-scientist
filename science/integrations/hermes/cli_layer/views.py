"""Profile-owned view/draft state; sessions remain in Hermes's native database."""
import json
import sqlite3
import time
from pathlib import Path
from plugins.boltzmann.host import get_home,storage_lock,atomic_json_write


class HistoryNotReady(RuntimeError):
    """The native owner has not made the target's retained history readable yet."""


def read():
    path=get_home()/'sci-views.json'
    if path.is_symlink():raise ValueError('View state must not be a symlink.')
    if not path.exists():return {'side_sessions':[],'drafts':{}}
    value=json.loads(path.read_text())
    if not isinstance(value,dict):raise ValueError('Invalid view state.')
    return value


def save_view(kind,session_id,draft='',*,owner=None):
    home=get_home()
    with storage_lock(home/'sci-views.json'):
        state=read();state[kind+'_session']=session_id
        if kind=='side' and session_id not in state.setdefault('side_sessions',[]):state['side_sessions'].append(session_id)
        if kind=='side' and owner:state.setdefault('side_owners',{})[session_id]=owner
        state.setdefault('drafts',{})[session_id]=draft
        state['draft_'+kind]=draft
        atomic_json_write(home/'sci-views.json',state,mode=0o600,fsync_dir=True)


def request(target_home,kind,session_id=None,seed=''):
    home=get_home();target=Path(target_home).resolve()
    from plugins.boltzmann.host import prototype_root
    if not target.is_relative_to(prototype_root()/'data'):raise PermissionError('Target is outside the prototype.')
    atomic_json_write(home/'sci-next-view.json',{'home':str(target),'view':kind,'session':session_id,'seed':seed},mode=0o600,fsync_dir=True)


def human_sessions(rows):
    sides=set(read().get('side_sessions',[]))
    def is_main(row):
        config=row.get('model_config') or {}
        if isinstance(config,str):config=json.loads(config)
        return row.get('id',row.get('session_id')) not in sides and not config.get('_side_from')
    return [row for row in rows if is_main(row)]


def latest(home,kind='main'):
    from plugins.boltzmann.host import profile_scope
    with profile_scope(home):
        state=read();saved=state.get(kind+'_session')
        path=Path(home)/'state.db'
        if not path.exists():
            if saved:raise HistoryNotReady('The saved history database is missing.')
            return None
        from hermes_state import SessionDB
        db=SessionDB(db_path=path,read_only=True)
        try:
            deadline=time.monotonic()+2
            while True:
                try:
                    if saved and db.get_session(saved):return saved
                    if kind=='side':return None
                    rows=human_sessions(db.list_sessions_rich(limit=20,order_by_last_active=True))
                    return rows[0]['id'] if rows else None
                except sqlite3.OperationalError as error:
                    if not any(str(error).lower().startswith(prefix) for prefix in ('no such table:','no such column:','no such index:')):raise
                    if time.monotonic()>=deadline:
                        raise HistoryNotReady('The native owner has not finished preparing the history schema: '+str(error)) from error
                    # Profile bootstrap publishes its schema in several DDL
                    # steps. Retry SELECTs on the SAME reader; never repair or
                    # create a second writer against its initializing store.
                    time.sleep(.05)
        finally:db.close()
