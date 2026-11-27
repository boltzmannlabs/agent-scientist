"""New SCI profiles use the native retention sweep with profile-local settings."""

import importlib.util
import json
import time

from hermes_state import SessionDB
from plugins.boltzmann import profiles
from plugins.boltzmann.host import profile_scope, prototype_root, update_config


def test_existing_home_keeps_its_policy_and_new_home_gets_sci_defaults(science_home):
    path = prototype_root() / 'distribution/distribution/scripts/launch.py'
    spec = importlib.util.spec_from_file_location('retention_launcher', path)
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)

    existing = science_home / 'config.yaml'
    before = existing.read_bytes()
    launcher.initialize(science_home)
    assert existing.read_bytes() == before

    fresh = science_home / 'fresh'
    launcher.initialize(fresh)
    assert json.loads((fresh / 'config.yaml').read_text())['sessions'] == {
        'auto_prune': True, 'retention_days': 90,
    }

    legacy = science_home / 'config-missing'
    legacy.mkdir()
    with SessionDB(legacy / 'state.db') as db:
        db.create_session('legacy', 'cli')
    launcher.initialize(legacy)
    assert not json.loads((legacy / 'config.yaml').read_text()).get('sessions', {}).get('auto_prune')
    with SessionDB(legacy / 'state.db', read_only=True) as db:
        assert db.get_session('legacy')


def test_native_cleanup_only_removes_expired_ended_unpinned_chats_in_enabled_profile(science_home, monkeypatch):
    import hermes_state
    from gateway.run import _housekeeping_state_db_maintenance

    # The runner pins the database path to its outer test home. Re-enable the
    # native scoped resolver for these two independently allocated test homes.
    monkeypatch.setattr(hermes_state, 'DEFAULT_DB_PATH', hermes_state._IMPORT_DEFAULT_DB_PATH)
    a, b = profiles.create('cleanup-a'), profiles.create('cleanup-b')
    with profile_scope(b):
        update_config(lambda cfg: cfg['sessions'].update(auto_prune=False))
    now = time.time()
    for home in (a, b):
        with SessionDB(home / 'state.db') as db:
            for sid, days, ended in (('expired', 91, True), ('pinned', 91, True),
                                      ('active', 91, False), ('recent', 89, True)):
                db.create_session(sid, 'cli')
                db.append_message(sid, 'user', 'fixture')
                when = now - days * 86400
                if ended:
                    db.end_session(sid, 'test')
                db._write_sql('UPDATE messages SET timestamp=? WHERE session_id=?', (when, sid))
                db._write_sql('UPDATE sessions SET started_at=?, ended_at=?, last_activity_at=? WHERE id=?',
                              (when, when if ended else None, when, sid))
            db.set_session_pinned('pinned', True)

    for home, should_prune in ((a, True), (b, False), (a, True)):
        with profile_scope(home):
            _housekeeping_state_db_maintenance()
            with SessionDB(home / 'state.db', read_only=True) as db:
                assert (db.get_session('expired') is None) == should_prune
                assert all(db.get_session(sid) for sid in ('active', 'pinned', 'recent'))
