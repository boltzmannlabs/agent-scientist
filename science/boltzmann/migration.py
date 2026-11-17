"""Explicit copy-only state rehearsal. Existing installations are never migration targets."""
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
from ruamel.yaml import YAML
from .host import prototype_root, profile_scope, atomic_json_write

DIRECTORIES = ('skills', 'subagents', 'subagent-runs', 'plugin-data', 'memories', 'sessions')
FILES = ('config.yaml', 'SOUL.md', 'MEMORY.md', 'USER.md', 'state.db')


def plan(source, destination):
    source = Path(source).expanduser().absolute()
    destination = Path(destination).expanduser().absolute()
    root = prototype_root() / 'data'
    if source.is_symlink() or not source.is_dir():
        raise ValueError('Source must be an explicit regular installation-data directory.')
    if not destination.resolve().is_relative_to(root) or destination == root:
        raise PermissionError('Migration destination must be inside prototype data.')
    if destination.exists() or destination.is_relative_to(source):
        raise FileExistsError('Use a new destination outside the source tree.')
    wal = source / 'state.db-wal'
    if wal.exists() and wal.stat().st_size:
        raise ValueError('Close the source runtime and checkpoint its database before this offline copy. '
                         'Migration never opens or checkpoints a live source database.')
    selected = [source / name for name in (*DIRECTORIES, *FILES) if (source / name).exists()]
    paths = [p for item in selected for p in ([item, *item.rglob('*')] if item.is_dir() else [item])]
    if any(p.is_symlink() or not (p.is_dir() or p.is_file()) for p in paths):
        raise ValueError('Migration stopped: source contains symlinks or non-regular files.')
    return {'source': str(source), 'destination': str(destination),
            'entries': [p.name for p in selected],
            'bytes': sum(p.stat().st_size for p in paths if p.is_file()),
            'credentials': 'Excluded: .env, auth.json, credential stores and runtime locks',
            'warning': 'Copied authorization fingerprints remain unchanged and do not authorize the new home. '
                       'Running or unresolved remote jobs remain unresolved; nothing is resubmitted.'}


def apply(source, destination):
    summary = plan(source, destination)
    source, destination = Path(summary['source']), Path(summary['destination'])
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = Path(tempfile.mkdtemp(prefix='.sci-migration-', dir=destination.parent))
    try:
        for name in summary['entries']:
            if name == 'state.db':
                # Immutable reading avoids even creating source WAL/SHM files. Only a stopped,
                # checkpointed source is accepted; the source database is never repaired here.
                with sqlite3.connect((source / name).as_uri() + '?mode=ro&immutable=1', uri=True) as src:
                    with sqlite3.connect(temporary / name) as dst:
                        src.backup(dst)
            elif (source / name).is_dir():
                shutil.copytree(source / name, temporary / name)
            else:
                shutil.copy2(source / name, temporary / name)
        for path in [temporary, *temporary.rglob('*')]:
            path.chmod(0o700 if path.is_dir() else 0o600)
        config_path = temporary / 'config.yaml'
        yaml = YAML()
        config = yaml.load(config_path.read_text()) if config_path.exists() else {}
        config = config or {}
        config.setdefault('terminal', {})['cwd'] = str(destination / 'workspace')
        plugins = config.setdefault('plugins', {})
        enabled = plugins.setdefault('enabled', [])
        if 'boltzmann' not in enabled:
            enabled.append('boltzmann')
        # Existing SCI-specific selections are retained as data for reviewed migration.
        with config_path.open('w') as stream:
            yaml.dump(config, stream)
        (temporary / 'workspace').mkdir(mode=0o700)
        with profile_scope(temporary):
            from .receipt_store import ReceiptStore
            migrated = ReceiptStore().migrate()
        atomic_json_write(temporary / 'sci-migration.json', {**summary, 'receipts_migrated': migrated},
                          mode=0o600, fsync_dir=True)
        # A sibling staging directory makes publication atomic on this filesystem.
        os.rename(temporary, destination)
        return {**summary, 'receipts_migrated': migrated, 'published': True}
    except Exception as exc:
        raise RuntimeError(f'Migration did not publish. Recoverable staging directory: {temporary}. '
                           'The source was not modified.') from exc
