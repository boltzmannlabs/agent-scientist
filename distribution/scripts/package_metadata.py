"""Install the owned distribution's discovery metadata into disposable source runtimes."""
import json
import os
import stat
import tempfile
import tomllib


def mark_distribution_owner(target):
    """Keep native stamp provenance; seal disposable code against native updates."""
    path=target/'install-stamp.json'
    if path.is_symlink():
        raise ValueError('Refusing a symlinked install stamp.')
    if not path.exists():
        return False
    mode=stat.S_IMODE(path.stat().st_mode)
    stamp=json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(stamp,dict) or stamp.get('updateMechanism')!='external':
        raise ValueError('SCI requires an external-update install stamp.')
    owner=stamp.get('distribution')
    if owner not in (None,'','sci-distribution'):
        raise ValueError('Refusing to replace another distribution owner.')
    if owner=='sci-distribution':
        return True
    stamp['distribution']='sci-distribution'
    temporary=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=target,
                                         prefix='.sci-stamp-',delete=False) as output:
            temporary=output.name
            json.dump(stamp,output,indent=2);output.write('\n')
            output.flush();os.fsync(output.fileno())
        os.chmod(temporary,mode)
        os.replace(temporary,path)
    finally:
        if temporary is not None and os.path.exists(temporary):
            os.unlink(temporary)
    return True


def write(root,target):
    mark_distribution_owner(target)
    project=tomllib.loads((root/'pyproject.toml').read_text())['project']
    directory=target/('agent_scientist_distribution_prototype-'+project['version']+'.dist-info')
    directory.mkdir(exist_ok=True)
    (directory/'METADATA').write_text('Metadata-Version: 2.1\nName: '+project['name']+'\nVersion: '+project['version']+'\n')
    groups=project.get('entry-points',{})
    (directory/'entry_points.txt').write_text(''.join('['+group+']\n'+''.join(name+' = '+value+'\n' for name,value in entries.items()) for group,entries in groups.items()))
    (directory/'INSTALLER').write_text('sci-distribution-assembly\n')
