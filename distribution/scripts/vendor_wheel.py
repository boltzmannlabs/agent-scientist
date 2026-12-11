"""Build the reviewed portable formulation wheel without mutating its source artifact."""
from pathlib import Path
import base64
import copy
import csv
import hashlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import zipfile


def _formulation_identity(vendor: Path) -> tuple[dict, Path, Path, bytes]:
    manifest = json.loads((vendor / 'manifest.json').read_text(encoding='utf-8'))
    source = vendor / manifest['wheel']
    if hashlib.sha256(source.read_bytes()).hexdigest() != manifest['sha256']:
        raise ValueError('Bundled formulation package checksum does not match its manifest.')
    patch = vendor / manifest['distribution_patch']
    patch_bytes = patch.read_bytes().replace(b'\r\n', b'\n')
    identity = {
        'source_sha256': manifest['sha256'],
        'patch_sha256': hashlib.sha256(patch_bytes).hexdigest(),
        'version': manifest['distribution_version'],
    }
    return identity, source, manifest, patch_bytes


def formulation_input_sha256(vendor: Path) -> str:
    """Platform-independent SHA-256 of the formulation wheel inputs."""
    identity, _, _, _ = _formulation_identity(vendor)
    return hashlib.sha256(json.dumps(identity, sort_keys=True).encode('utf-8')).hexdigest()


def formulation_wheel(vendor: Path, cache: Path):
    identity, source, manifest, patch_bytes = _formulation_identity(vendor)
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode('utf-8')).hexdigest()
    target = cache / 'formulation-wheels' / digest
    target.mkdir(parents=True, exist_ok=True) if os.name == 'nt' else target.mkdir(parents=True, exist_ok=True, mode=0o700)
    wheel = target / ('sci_agriformulations-' + identity['version'] + '-py3-none-any.whl')
    receipt = target / 'build.json'
    if wheel.is_file() and receipt.is_file():
        try:
            saved = json.loads(receipt.read_text())
        except (OSError, ValueError):
            saved = {}
        if isinstance(saved, dict) and all(saved.get(k) == v for k, v in identity.items()) and saved.get('wheel_sha256') == hashlib.sha256(wheel.read_bytes()).hexdigest():
            return wheel, saved['wheel_sha256']
    with tempfile.TemporaryDirectory(prefix='reviewed-formulation-', dir=target) as temporary:
        scratch = Path(temporary); member = scratch / 'agri_tool/storage.py'; member.parent.mkdir()
        # Line endings are normalized on both sides (a Windows clone may carry the
        # patch as CRLF, the archived source may hold either), and the patch applies
        # with autocrlf off, so the built wheel is byte-identical on every platform.
        with zipfile.ZipFile(source) as original:
            source_bytes = original.read('agri_tool/storage.py').replace(b'\r\n', b'\n')
            member.write_bytes(source_bytes)
            normalized = scratch / 'normalized.patch'
            normalized.write_bytes(patch_bytes)
            git_env = {k: v for k, v in os.environ.items() if k not in {'GIT_DIR', 'GIT_WORK_TREE'}}
            git_env['GIT_CEILING_DIRECTORIES'] = str(scratch.resolve().parent)
            subprocess.run(['git', '-c', 'core.autocrlf=false', 'apply', '--ignore-whitespace', '--whitespace=nowarn', '--check', str(normalized.resolve())], cwd=scratch, env=git_env, check=True)
            subprocess.run(['git', '-c', 'core.autocrlf=false', 'apply', '--ignore-whitespace', '--whitespace=nowarn', str(normalized.resolve())], cwd=scratch, env=git_env, check=True)
            updated = member.read_bytes().replace(b'\r\n', b'\n'); compile(updated, 'agri_tool/storage.py', 'exec')
            old_prefix='sci_agriformulations-'+manifest['version']+'.dist-info/'
            new_prefix='sci_agriformulations-'+identity['version']+'.dist-info/'
            rows=[];output=scratch/wheel.name
            with zipfile.ZipFile(output,'w') as built:
                for info in original.infolist():
                    name=info.filename
                    if name==old_prefix+'RECORD': continue
                    payload=original.read(name)
                    if name=='agri_tool/storage.py':payload=updated
                    if name==old_prefix+'METADATA':
                        text=payload.decode()
                        text=text.replace('Version: '+manifest['version']+'\n','Version: '+identity['version']+'\n',1)
                        text=text.replace('\n\n','\nRequires-Dist: psutil>=5.9,<8\n\n',1)
                        payload=text.encode()
                    name=name.replace(old_prefix,new_prefix,1) if name.startswith(old_prefix) else name
                    cloned=copy.copy(info);cloned.filename=name;built.writestr(cloned,payload)
                    checksum=base64.urlsafe_b64encode(hashlib.sha256(payload).digest()).rstrip(b'=').decode()
                    rows.append((name,'sha256='+checksum,str(len(payload))))
                record=new_prefix+'RECORD';rows.append((record,'',''))
                content=io.StringIO(newline='');csv.writer(content,lineterminator='\n').writerows(rows)
                info=copy.copy(original.getinfo(old_prefix+'RECORD'));info.filename=record
                built.writestr(info,content.getvalue().encode())
        if os.name == 'nt':
            tmp_wheel = wheel.with_suffix('.whl.tmp')
            shutil.copyfile(output, tmp_wheel)
            os.replace(tmp_wheel, wheel)
        else:
            output.chmod(0o600);os.replace(output,wheel)
    wheel_sha=hashlib.sha256(wheel.read_bytes()).hexdigest()
    pending=receipt.with_suffix('.json.tmp')
    pending.write_text(json.dumps({**identity,'wheel_sha256':wheel_sha},indent=2)+'\n')
    if os.name != 'nt':
        pending.chmod(0o600)
    os.replace(pending,receipt)
    return wheel,wheel_sha
