"""Automatic routing defaults preserve reviewed grants, package edits and frozen prompts.

Parity with original SCI commit 0785ef1866; all state is confined to fresh homes.
"""
from dataclasses import asdict
import json
from types import SimpleNamespace

import pytest


def test_legacy_routing_and_portability_normalize_without_enabling_or_hiding_edits(science_home):
    from plugins.boltzmann.host import profile_scope, update_config
    from plugins.boltzmann.specialists import store, snapshots, runtime
    from science_layer.specialist_commands import _export, _import, dispatch
    from science_layer.subagent_package_install import definition_digest
    assert store.Specialist('new', 'Review evidence').automatic
    homes = [science_home / 'a', science_home / 'b']
    legacy = store.Specialist('legacy', 'Review evidence', automatic=False,
        enabled=False, needs_review=True, tools=('read_file',), children=('worker',),
        sources=('/private-fixture',), timeout_seconds=120,
        package_info={'id': 'fixture-package', 'version': '1.0.0', 'digest': 'fixture-old', 'state': 'ready', 'missing': []})
    raw = {**asdict(legacy), 'package_info': {**legacy.package_info, 'definition_digest': definition_digest(legacy)}}
    for home in homes:
        home.mkdir()
        with profile_scope(home):
            update_config(lambda cfg: cfg.update(plugins={'enabled': ['boltzmann']}))
        directory = home / 'subagents'; directory.mkdir()
        (directory / 'legacy.json').write_text(json.dumps(raw))
    baseline = [(home / 'config.yaml').read_bytes() for home in homes]
    for home in (homes[0], homes[1], homes[0]):
        with profile_scope(home):
            path = home / 'subagents/legacy.json'; before = path.read_bytes()
            item = store.load('legacy')
            assert item.automatic and not item.enabled and item.needs_review
            assert (item.tools, item.children, item.sources, item.timeout_seconds, item.revision) == (
                legacy.tools, legacy.children, legacy.sources, legacy.timeout_seconds, legacy.revision)
            assert item.package_info['definition_digest'] == definition_digest(item)
            assert store.inventory()[0]['legacy'] == item and path.read_bytes() == before
            assert not runtime.available() and not runtime.prompt({'session_id': 'pending-fixture'})
    for bad in (None, 0, 'false'):
        with pytest.raises(ValueError, match='automatic'):
            store.Specialist.parse({**raw, 'automatic': bad})
    assert store.Specialist.parse({key: value for key, value in raw.items() if key != 'automatic'}).automatic
    edited = store.Specialist.parse({**raw, 'purpose': 'A local reviewed customization'})
    assert edited.automatic and edited.package_info['definition_digest'] != definition_digest(edited)
    from science_layer.subagent_package_install import _existing
    from science_layer.skill_add import Cancelled
    class PackageUI:
        def __init__(self): self.options = []
        def show(self, message): pass
        def choose(self, question, choices):
            self.options = choices
            return 'Review managed update' if 'Review managed update' in choices else 'Cancel'
    ui = PackageUI(); normalized = store.Specialist.parse(raw)
    _, previous, _ = _existing(ui, {'legacy': normalized}, 'legacy',
        {'id': 'fixture-package', 'version': '1.1.0'}, 'fixture-new')
    assert previous is normalized and 'Review managed update' in ui.options
    with pytest.raises(Cancelled):
        _existing(ui, {'legacy': edited}, 'legacy', {'id': 'fixture-package', 'version': '1.1.0'}, 'fixture-new')
    assert 'Review managed update' not in ui.options
    with profile_scope(homes[0]):
        direct = store.save(store.Specialist('direct', 'Review supplied data', automatic=False,
            tools=('read_file',), sources=('/private-fixture',), children=('worker',)))
        assert direct.automatic and json.loads((homes[0] / 'subagents/direct.json').read_text())['automatic'] is True
        # An old persisted conversation snapshot is normalized in memory only.
        captured = snapshots.capture('retained-fixture')
        import hashlib
        snapshot = homes[0] / 'specialist-snapshots' / (hashlib.sha256(b'retained-fixture').hexdigest() + '.json')
        persisted = json.loads(snapshot.read_text()); persisted['items']['direct']['automatic'] = False
        snapshot.write_text(json.dumps(persisted)); before = snapshot.read_bytes()
        restored = snapshots.capture('retained-fixture', existing_prompt=True)
        assert restored['direct'].automatic and snapshot.read_bytes() == before
        assert restored['direct'].tools == captured['direct'].tools
        prompt = runtime.prompt({'session_id': 'matching-fixture'})
        assert 'direct:' in prompt and 'Match relevant assignments' in prompt
        assert runtime.prompt({'session_id': 'matching-fixture'}) == prompt
        copied = store.copy_to(direct, homes[1], 'copied')
        assert copied.automatic and copied.needs_review and not copied.enabled
        assert not copied.children and not copied.sources
    class UI:
        def show(self, message): pass
        def choose(self, question, choices): return choices[0]
    portable = science_home / 'portable.json'
    with profile_scope(homes[0]):
        _export(UI(), ['direct', str(portable)])
    assert json.loads(portable.read_text())['automatic'] is True
    # Imports from older clients are normalized without importing their grants.
    portable.write_text(json.dumps(raw))
    with profile_scope(homes[1]):
        _import(UI(), [str(portable), 'imported'])
        dispatch(SimpleNamespace(agent=None), '/subagent duplicate imported duplicated', UI())
        for name in ('imported', 'duplicated'):
            imported = store.load(name)
            assert imported.automatic and imported.needs_review and not imported.enabled
            assert not imported.sources and not imported.children and not imported.extension_id
    assert [(home / 'config.yaml').read_bytes() for home in homes] == baseline


def test_creation_and_update_use_simple_review_without_expanding_saved_grants(science_home, monkeypatch):
    from plugins.boltzmann.host import profile_scope, update_config
    from plugins.boltzmann.specialists import store
    from plugins.boltzmann.specialists.sources import DEFAULT_TOOLS
    from science_layer import specialist_wizard as wizard
    monkeypatch.setattr(wizard, 'choices', lambda cli: ({}, {name: 'Available fixture tool' for name in DEFAULT_TOOLS}))
    homes = [science_home / 'a', science_home / 'b']
    for home in homes:
        home.mkdir()
        with profile_scope(home): update_config(lambda cfg: cfg.update(plugins={'enabled': ['boltzmann']}))
    cli = SimpleNamespace(agent=SimpleNamespace(system_prompt='Frozen prefix', tools=[{'name': 'original'}]),
        conversation_history=[{'role': 'user', 'content': 'Retained conversation'}])
    before = json.dumps([vars(cli.agent), cli.conversation_history], sort_keys=True)
    class UI:
        def __init__(self): self.reviewed = 0; self.messages = []
        def ask(self, question, *args, **kwargs):
            return 'Review supplied evidence' if question.startswith('What is') else 'A cited comparison'
        def show(self, message): self.messages.append(message)
        def choose(self, question, choices):
            assert question == 'Review specialist', question
            assert 'Add capabilities' not in choices and 'Use standard tools' not in choices
            assert 'Edit skills/tools and MCPs' in choices and 'Add for this subagent only' in choices
            self.reviewed += 1
            return 'Save and enable for the next conversation'
    for home in (homes[0], homes[1], homes[0]):
        with profile_scope(home):
            ui = UI(); config_before = (home / 'config.yaml').read_bytes()
            if not store.inventory()[0]:
                created = wizard.edit(cli, ui, name='new-reviewer')
                assert created.automatic and set(created.tools) == DEFAULT_TOOLS
                store.save(store.Specialist('minimal', 'Review existing selections', tools=('read_file',)))
                assert any('/boltzmann_login' in message for message in ui.messages)
            item = store.load('minimal')
            updated = wizard.edit(cli, ui, existing=item)
            assert updated.automatic and updated.enabled and not updated.needs_review
            assert updated.tools == ('read_file',) and updated.skills == item.skills
            assert updated.revision != item.revision
            assert (home / 'config.yaml').read_bytes() == config_before
    assert json.dumps([vars(cli.agent), cli.conversation_history], sort_keys=True) == before
