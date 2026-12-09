"""Conversation-owned specialist revisions survive restarts without mutating cached prompts."""
import hashlib,json
from dataclasses import asdict
from ..host import get_home,mkdir_private,atomic_json_write,storage_lock
from . import store


def capture(session_id, *, existing_prompt=False):
    if not session_id:
        raise ValueError('A conversation ID is required to capture specialist permissions.')
    root=get_home()/'specialist-snapshots';mkdir_private(root)
    path=root/(hashlib.sha256(session_id.encode()).hexdigest()+'.json')
    with storage_lock(path):
        if path.exists():
            if path.is_symlink() or path.stat().st_size>8*1024*1024:
                raise ValueError('Unsafe specialist permission snapshot.')
            raw=json.loads(path.read_text())
            if raw['session_id']!=session_id:raise ValueError('Specialist snapshot identity differs.')
            return {name:store.Specialist.parse(value) for name,value in raw['items'].items()}
        items={} if existing_prompt else {name:item for name,item in store.inventory()[0].items() if item.enabled and not item.needs_review}
        raw={'session_id':session_id,'items':{name:asdict(item) for name,item in items.items()}}
        if len(json.dumps(raw).encode())>8*1024*1024:
            raise ValueError('Specialist snapshot exceeds 8 MiB. Reduce saved instruction/reference content.')
        atomic_json_write(path,raw,mode=0o600,fsync_dir=True)
        return items


def saved(session_id):
    """This conversation's captured specialists, or None before its prompt captured them.
    Reads only: never freezes a snapshot for a conversation that has none yet."""
    if not session_id:
        return None
    path=get_home()/'specialist-snapshots'/(hashlib.sha256(session_id.encode()).hexdigest()+'.json')
    return capture(session_id) if path.is_file() else None
