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


def validate_home(target_home):
    from plugins.boltzmann.host import owns_home
    target=Path(target_home).resolve()
    if not owns_home(target):raise PermissionError('Target is owned by another installation.')
    return target


def transition(target_home,kind,session_id=None,seed='',*,move=None):
    target=validate_home(target_home)
    return {'home':str(target),'view':kind,'session':session_id,'seed':seed,'move':move}


def request(target_home,kind,session_id=None,seed='',*,transition_id=None,move=None):
    import os
    transition_home = os.environ.get('SCI_TRANSITION_HOME') if transition_id else None
    home=validate_home(transition_home) if transition_home else get_home()
    if transition_id is not None:
        import re
        if not isinstance(transition_id,str) or not re.fullmatch(r'[0-9a-f]{32}',transition_id):
            raise ValueError('Invalid view transition identity.')
    filename=f'sci-next-view-{transition_id}.json' if transition_id else 'sci-next-view.json'
    atomic_json_write(home/filename,transition(target_home,kind,session_id,seed,move=move),mode=0o600,fsync_dir=True)


def human_sessions(rows):
    sides=set(read().get('side_sessions',[]))
    def is_main(row):
        config=row.get('model_config') or {}
        if isinstance(config,str):config=json.loads(config)
        return row.get('id',row.get('session_id')) not in sides and not config.get('_side_from')
    return [row for row in rows if is_main(row)]


def conversation_rows(store, query, limit, *, sources=('cli', 'web'), exclude_session_id=None):
    """List saved conversations, including named drafts and durable queued input."""
    from hermes_state_sessions import INTERNAL_LISTING_SOURCES

    rows = []
    batch_size = min(200, max(50, limit))
    offset = 0
    while len(rows) < limit:
        batch = store.list_sessions_rich(
            sources=list(sources), limit=batch_size, offset=offset,
            exclude_sources=list(INTERNAL_LISTING_SOURCES), search_query=query.strip() or None,
            order_by_last_active=True, compact_rows=True, skip_launch_stubs=True,
        )
        rows.extend(row for row in human_sessions(batch) if row['id'] != exclude_session_id)
        if len(batch) < batch_size:
            break
        offset += len(batch)
    return rows[:limit]


def latest(home,kind='main'):
    from hermes_cli.gateway_session_store import SurfaceLabelReader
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
            reader = SurfaceLabelReader(db)
            deadline=time.monotonic()+2
            while True:
                try:
                    if kind=='side':
                        return saved if saved and db.get_session(saved) else None
                    rows=conversation_rows(reader, '', 1, sources=('cli',))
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
