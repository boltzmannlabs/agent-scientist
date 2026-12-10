"""Inert source/version checks and maintainer-owned release snapshots."""
import argparse
import base64
import json
from pathlib import Path
import re
import subprocess

from science_layer.subagent_package_schema import validate
from science_layer.subagent_package_graph import resolve_graph
from science_layer.subagent_package_io import LOCK, checksums
from science_layer.subagent_package_review import evidence


def validate_catalog(root, *, base=None, write_snapshot=False, check_snapshot=False):
    root = Path(root).resolve()
    catalog = root / 'science/subagent-catalog'
    snapshot = root / 'science/integrations/hermes/cli_layer/data/subagent_catalog.json'
    def git(*args):
        return subprocess.run(['git', *args], cwd=root, capture_output=True, check=False)
    if base and (not re.fullmatch('[a-f0-9]{40}', base) or git('cat-file', '-e', base + '^{commit}').returncode):
        raise ValueError('--base must identify an existing full Git commit SHA.')
    rows = {}
    for folder in sorted(catalog.iterdir()):
        if not folder.is_dir():
            continue
        manifest, files, digest = validate(folder)
        key = manifest['id']
        if folder.name != key or key in rows:
            raise ValueError('Catalog folder must match its unique package ID: ' + key)
        changed = True
        if base:
            from packaging.version import Version
            import hermes_yaml as yaml
            relative = folder.relative_to(root).as_posix()
            old = git('show', base + ':' + relative + '/manifest.yaml')
            diff = git('diff', '--exit-code', base, '--', relative,
                       ':(exclude)' + relative + '/tests/validation.json',
                       ':(exclude)' + relative + '/tests/*.log',
                       ':(exclude)' + relative + '/' + LOCK)
            if diff.returncode not in (0, 1):
                raise ValueError('Cannot compare package against the PR base: ' + key)
            changed = bool(diff.returncode)
            if old.returncode == 0:
                previous = yaml.safe_load(old.stdout)
                new_version, old_version = Version(manifest['version']), Version(previous['version'])
                if new_version < old_version or changed and new_version == old_version:
                    raise ValueError('Changed published package requires a higher version: ' + key)
        if changed:
            evidence(folder, manifest)
        rows[key] = {'manifest': manifest, 'files': files, 'digest': digest}
    resolve_graph(rows)
    released = {}
    for key, row in rows.items():
        files = dict(row['files'])
        files[LOCK] = (json.dumps(checksums(files), sort_keys=True, indent=2) + '\n').encode()
        released[key] = {'manifest': row['manifest'], 'digest': row['digest'],
                         'files': {name: base64.b64encode(data).decode() for name, data in sorted(files.items())}}
    if write_snapshot:
        from utils import atomic_json_write
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        atomic_json_write(snapshot, released, mode=0o644)
    elif check_snapshot and (not snapshot.is_file() or json.loads(snapshot.read_text(encoding='utf-8-sig')) != released):
        raise ValueError('Release catalog snapshot is stale. Maintainers: run distribution/scripts/validate_subagent_catalog.py --write-snapshot.')
    return {'packages': len(rows), 'snapshot_checked': check_snapshot, 'snapshot_written': write_snapshot,
            'fixtures_executed': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--base')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--write-snapshot', action='store_true')
    group.add_argument('--check-snapshot', action='store_true')
    args = parser.parse_args()
    try:
        result = validate_catalog(args.root, base=args.base, write_snapshot=args.write_snapshot, check_snapshot=args.check_snapshot)
    except (ValueError, OSError) as exc:
        parser.exit(1, str(exc) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
