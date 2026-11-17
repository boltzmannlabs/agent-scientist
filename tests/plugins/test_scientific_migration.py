"""Upgrade rehearsals preserve retained state and leave the source unchanged."""
import hashlib
import json
from pathlib import Path
import pytest
from plugins.boltzmann import migration


def digest_tree(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}


def test_copy_migration_is_explicit_private_and_preserves_unrelated_state(science_home):
    from hermes_state import SessionDB
    src = science_home / 'old'; src.mkdir()
    (src / '.env').write_text('BOLTZMANN_API_KEY=private-not-copied\n')
    (src / 'config.yaml').write_text('terminal:\n  backend: local\n')
    state = src / 'plugin-data/agent-plugin-boltzmann-07d90381/state.json'
    state.parent.mkdir(parents=True)
    key = 'upload:' + 'a' * 64
    value = {'authorization': 'unchanged-authorization', 'unrelated': {'keep': True}, key: {'valid': True}}
    state.write_text(json.dumps(value))
    db = SessionDB(db_path=src/'state.db'); db.create_session('retained', 'cli')
    db.append_message('retained', 'user', 'Preserve the full conversation')
    db.close()
    original = digest_tree(src)
    target = science_home / 'rehearsal'
    assert migration.plan(src, target)['credentials'] and not target.exists()
    result = migration.apply(src, target)
    assert result['receipts_migrated'] == 1
    assert digest_tree(src) == original and not (target/'.env').exists()
    copied = json.loads((target/state.relative_to(src)).read_text())
    assert copied == {k:v for k,v in value.items() if k != key}
    db = SessionDB(db_path=target/'state.db', read_only=True)
    try: assert db.get_messages('retained')[0]['content'] == 'Preserve the full conversation'
    finally: db.close()
    assert (target/'sci-migration.json').stat().st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError):migration.apply(src,target)


def test_migration_refuses_external_destinations_and_symlinks(science_home):
    src=science_home/'legacy'; src.mkdir()
    with pytest.raises(PermissionError):migration.plan(src,Path('/tmp/outside-prototype'))
    (src/'skills').mkdir(); (src/'skills/link').symlink_to(science_home/'config.yaml')
    target=science_home/'destination'
    with pytest.raises(ValueError):migration.apply(src,target)
    assert not target.exists()
