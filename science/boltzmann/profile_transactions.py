"""Recoverable publication of reviewed profile settings and their credentials."""
from hashlib import sha256
from pathlib import Path
import json,re,uuid
from .host import get_home,mkdir_private,storage_lock,atomic_json_write,atomic_write_bytes

_ALLOWED={'config.yaml','SOUL.md','.env','plugin-data/agent-plugin-boltzmann-07d90381/state.json'}
_LIMIT=16*1024*1024

def digest(data):return sha256(data).hexdigest() if data is not None else None

def credential_update(data, secrets):
    lines = (data or b'').decode('utf-8').splitlines()
    for name, value in secrets.items():
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name) or not isinstance(value, str):
            raise ValueError('Invalid credential slot.')
        assignment = re.compile(rf'^\s*(?:export\s+)?{re.escape(name)}\s*=')
        lines = [line for line in lines if not assignment.match(line)]
        lines.append(f'{name}={json.dumps(value)}')
    return ('\n'.join(lines) + '\n').encode()

def read(path):
    if path.is_symlink():raise ValueError('Profile update files cannot be symbolic links.')
    if not path.exists():return None
    if path.stat().st_size>_LIMIT:raise ValueError('Profile update file exceeds 16 MiB.')
    return path.read_bytes()

def _recover(home):
    completed=0
    for manifest in sorted((home/'profile-transactions').glob('*/manifest.json')):
        if manifest.is_symlink():raise ValueError('Unsafe profile transaction journal.')
        row=json.loads(read(manifest))
        if row.get('home')!=str(home):raise ValueError('Profile transaction belongs to another home.')
        for index,item in enumerate(row['files']):
            if item['name'] not in _ALLOWED:raise ValueError('Unexpected profile transaction destination.')
            target=home/item['name']
            with storage_lock(target):
                if 'authorization_patch' in item:
                    state=json.loads(read(target) or b'{}');patch=item['authorization_patch']
                    if state.get('authorization')==patch['value']:continue
                    if state.get('authorization')!=patch['previous']:raise ValueError('Authorization changed during profile publication; review the retained journal.')
                    state['authorization']=patch['value'];payload=(json.dumps(state,indent=2)+'\n').encode()
                else:
                    current=digest(read(target))
                    if current==item['new']:continue
                    if current!=item['old']:
                        raise ValueError(f'Profile update conflicts with a later edit: {target}. Retained journal: {manifest.parent}. No conflicting file was overwritten.')
                    payload=read(manifest.parent/f'{index}.new')
                    if payload is None or digest(payload)!=item['new']:raise ValueError('Incomplete profile update journal; retained for recovery.')
                mkdir_private(target.parent)
                atomic_write_bytes(target,payload,mode=0o600,fsync_dir=True)
        # Keep the receipt, but remove temporary credential copies after the whole group is durable.
        receipt=manifest.parent/'completed.json'
        atomic_json_write(receipt,{'home':str(home),'files':[item['name'] for item in row['files']]},mode=0o600,fsync_dir=True)
        manifest.unlink()
        for path in manifest.parent.glob('*.new'):path.unlink()
        completed+=1
    return completed


def recover():
    home=get_home()
    with storage_lock(home/'profile-update'):return _recover(home)


def publish(replacements,expected):
    home=get_home()
    if set(replacements)-_ALLOWED:raise ValueError('Unexpected profile update destination.')
    with storage_lock(home/'profile-update'):
        _recover(home)
        for name in replacements:
            if read(home/name)!=expected.get(name):
                raise ValueError('Profile settings or credentials changed during review. Reopen the editor; nothing was overwritten.')
        directory=home/'profile-transactions'/uuid.uuid4().hex;mkdir_private(directory)
        files=[]
        for index,(name,data) in enumerate(replacements.items()):
            if len(data)>_LIMIT:raise ValueError('Profile update exceeds its size limit.')
            atomic_write_bytes(directory/f'{index}.new',data,mode=0o600,fsync_dir=True)
            item={'name':name,'old':digest(expected.get(name)),'new':digest(data)}
            if name.endswith('/state.json'):
                item['authorization_patch']={'previous':json.loads(expected.get(name) or b'{}').get('authorization'),'value':json.loads(data)['authorization']}
            files.append(item)
        atomic_json_write(directory/'manifest.json',{'home':str(home),'files':files},mode=0o600,fsync_dir=True)
        try:_recover(home)
        except (OSError,ValueError) as error:
            raise ValueError(f'Profile publication needs recovery. Journal retained at {directory}; restart this prototype profile to recover. {error}') from error
