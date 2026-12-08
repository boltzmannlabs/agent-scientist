"""Recoverable, profile-owned preparation; never publish a cancelled installation."""
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
import json
import tempfile

from plugins.boltzmann.specialists.store import Specialist, validate_name
from utils import atomic_json_write


def directory(owner, name):
    validate_name(name)
    root = Path(owner) / 'subagent-installations'
    target = root / sha256(name.encode()).hexdigest()
    if root.is_symlink() or target.is_symlink():
        raise ValueError('Package preparation cannot use symbolic links.')
    return target


def read(owner, name):
    path = directory(owner, name) / 'setup.json'
    if path.is_symlink():
        raise ValueError('Package preparation record cannot be a symbolic link.')
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding='utf-8'))
    if data['name'] != name:
        raise ValueError('Package preparation identity differs; saved specialists are unchanged.')
    sources = Path(data['sources'])
    if not sources.resolve().is_relative_to(directory(owner, name).resolve()) or sources.is_symlink():
        raise ValueError('Retained package sources must stay in the owning profile.')
    data['prepared'] = {key: Specialist.parse(raw) for key, raw in data['prepared'].items()}
    return data


def write(owner, data):
    root = directory(owner, data['name'])
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    payload = {**data, 'prepared': {key: asdict(item) for key, item in data['prepared'].items()}}
    atomic_json_write(root / 'setup.json', payload, mode=0o600)


def begin(owner, name, root_id, rows, source):
    from science_layer.subagent_package_schema import validate
    from science_layer.subagent_package_io import seal
    previous = read(owner, name)
    if previous and previous['digests'] == {key: row['digest'] for key, row in rows.items()}:
        return previous
    from science_layer.subagent_package_catalog import package
    from contextlib import ExitStack
    root = directory(owner, name)
    # Different versions keep their prior preparation for inspection; no working
    # installation or approved software is deleted to start an update.
    generation = sha256(json.dumps({k: v['digest'] for k, v in rows.items()}, sort_keys=True).encode()).hexdigest()
    sources = root / generation
    with ExitStack() as stack:
        for key, row in rows.items():
            destination = sources / key
            if not destination.exists():
                source_root = stack.enter_context(package(key, rows=rows))
                _, files, _ = validate(source_root)
                sources.mkdir(parents=True, exist_ok=True, mode=0o700)
                with tempfile.TemporaryDirectory(dir=sources, prefix='.prepare-') as temporary:
                    stage = Path(temporary) / key
                    stage.mkdir(mode=0o700)
                    for relative, content in files.items():
                        target = stage / relative
                        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                        target.write_bytes(content)
                    seal(stage)
                    stage.rename(destination)
            _, _, digest = validate(destination, require_lock=True)
            if digest != row['digest']:
                raise ValueError('Retained package source changed; existing installations are unchanged.')
    data = {'name': name, 'root_id': root_id, 'source': source, 'sources': str(sources),
            'digests': {key: row['digest'] for key, row in rows.items()},
            'prepared': {key: item for key, item in (previous or {}).get('prepared', {}).items()
                         if key in rows and item.package_info.get('digest') == rows[key]['digest']}}
    write(owner, data)
    return data


def inventory(owner):
    root = Path(owner) / 'subagent-installations'
    if root.is_symlink():
        raise ValueError('Package preparation cannot use symbolic links.')
    records = []
    for path in sorted(root.glob('*/setup.json')):
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            records.append(read(owner, data['name']))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise ValueError(f'Cannot read retained package setup {path}: {exc}') from exc
    return records


def finish(owner, name):
    path = directory(owner, name) / 'setup.json'
    path.unlink(missing_ok=True)  # Approved private setup and source generations remain.
