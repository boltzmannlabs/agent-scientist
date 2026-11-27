"""Durable child grants keep resumed specialists subject to the same permissions."""
from dataclasses import asdict
import hashlib
import json
import time, math
from ..host import get_home, home_key, atomic_json_write, mkdir_private
from .policy import SpecialistPolicy


def path(session_id):
    digest = hashlib.sha256(session_id.encode()).hexdigest()
    return get_home() / 'subagent-grants' / (digest + '.json')


def save(session_id, row):
    policy = row['_policy']
    fields = asdict(policy)
    for key, value in fields.items():
        if isinstance(value, frozenset):
            fields[key] = sorted(value)
    fields.pop('deadline')
    data = {'session_id': session_id, 'row': {k: v for k, v in row.items() if not k.startswith('_')},
            'policy': fields, 'expires_at': (time.time() + max(0, policy.deadline - time.monotonic()) if math.isfinite(policy.deadline) else None)}
    target = path(session_id)
    mkdir_private(target.parent)
    atomic_json_write(target, data, mode=0o600, fsync_dir=True)


def restore(session_id):
    target = path(session_id)
    if not target.exists():
        return None
    if target.is_symlink() or target.stat().st_size > 256_000:
        raise ValueError('Unsafe specialist execution grant.')
    data = json.loads(target.read_text())
    from hermes_constants import hermes_home_key
    for field in ('home', 'execution_home'):
        if data['policy'].get(field):
            data['policy'][field] = hermes_home_key(data['policy'][field])
    if data['session_id'] != session_id or home_key() not in {data['policy']['home'],data['policy'].get('execution_home')}:
        raise PermissionError('Specialist grant belongs to another profile or session.')
    fields = data['policy']
    for key in ('tools', 'skills', 'children', 'unavailable_tools', 'private_tools', 'private_skills', 'owner_tools'):
        fields[key] = frozenset(fields.get(key, ()))
    fields['deadline'] = time.monotonic() + max(0, data['expires_at'] - time.time()) if data['expires_at'] is not None else float('inf')
    if fields.get('assignment'):
        from .assignment import Assignment
        fields['assignment']=Assignment(**fields['assignment'])
    row = data['row']
    row['_policy'] = SpecialistPolicy(**fields)
    return row
