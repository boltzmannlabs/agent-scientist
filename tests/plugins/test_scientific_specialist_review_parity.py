"""Specialist review remains profile-local and never grants settings before saving."""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from plugins.boltzmann.host import profile_scope, read_config, update_config
from plugins.boltzmann.specialists import store
from science_layer.specialist_commands import dispatch
from science_layer.specialist_editor_state import drafts


class Modal:
    def __init__(self, answers):
        self.answers = iter(answers)
        self.messages = []
        self.questions = []

    def __call__(self, questions):
        question = questions[0]
        if question['question'] == 'Review specialist':
            assert 'Add capabilities' not in question['choices'] and 'Use standard tools' not in question['choices']
            assert 'Edit skills/tools and MCPs' in question['choices'] and 'Add for this subagent only' in question['choices']
        self.questions.append(question)
        answer = next(self.answers)
        if callable(answer):
            answer = answer(question)
        if question['choices']:
            assert answer in question['choices'], (answer, question)
        return {'outcome': 'submitted', 'answers': {question['qid']: answer}}


def test_real_modal_creation_draft_sources_and_update_picker_stay_profile_local(science_home, monkeypatch):
    monkeypatch.setattr('science_layer.specialist_wizard.choices', lambda cli: ({}, {}))
    cli = SimpleNamespace(_app=SimpleNamespace(is_running=True), agent=SimpleNamespace(
        system_prompt='Cached prompt', valid_tool_names={'existing_tool'}, _specialist_snapshot={}),
        messages=[{'role': 'user', 'content': 'Existing turn'}])
    snapshot = (cli.agent.system_prompt, set(cli.agent.valid_tool_names), dict(cli.agent._specialist_snapshot),
                list(cli.messages))
    instructions = science_home / 'instructions.md'
    instructions.write_text('# Review evidence\nKeep row identifiers and cite source documents.\n')
    reference = science_home / 'reference.txt'
    reference.write_text('Original reference snapshot.')
    modal = Modal(['Create specialist', 'reviewer', str(instructions), 'Cited comparison',
                   'References', 'Add file/folder/URL', str(reference), 'Cancel'])
    cli._clarify_callback = modal
    monkeypatch.setattr('cli._cprint', modal.messages.append)
    dispatch(cli, '/UpDaTe_SuBaGeNt')
    assert not store.inventory()[0]
    assert drafts(cli)['reviewer'][0].sources == (str(reference),)
    assert drafts(cli)['reviewer'][0].instructions == instructions.read_text()
    modal.answers = iter(['Resume draft', 'Save and enable for the next conversation'])
    dispatch(cli, '/Create_subagent reviewer')
    saved = store.load('reviewer')
    assert saved.enabled and saved.automatic and not saved.needs_review
    assert saved.source_documents[0]['text'] == reference.read_text()
    assert not drafts(cli)
    assert any('Current prompt/tools unchanged' in message for message in modal.messages)

    homes = [science_home / 'owner-a', science_home / 'owner-b']
    for home in homes:
        home.mkdir()
        with profile_scope(home):
            for number in range(7):
                store.save(store.Specialist(f'reviewer-{number}', f'Only {home.name}', enabled=number != 6))
    for home in (homes[0], homes[1], homes[0]):
        with profile_scope(home):
            before = {name: item.revision for name, item in store.inventory()[0].items()}
            modal.answers = iter(['Next page', f'reviewer-6 [disabled] — Only {home.name}', 'Cancel'])
            dispatch(cli, '/Update_subagent')
            assert before == {name: item.revision for name, item in store.inventory()[0].items()}
            assert set(drafts(cli)) == {'reviewer-6'}
            modal.answers = iter(['Search', 'reviewer-6', f'reviewer-6 [disabled] — Only {home.name}',
                                  'Resume draft', 'Save and enable for the next conversation'])
            dispatch(cli, '/subagent edit')
            assert store.load('reviewer-6').enabled and not drafts(cli)
            item = store.load('reviewer-6')
            store.save(replace(item, enabled=False), expected_revision=item.revision)
    assert snapshot == (cli.agent.system_prompt, cli.agent.valid_tool_names, cli.agent._specialist_snapshot, cli.messages)


@pytest.mark.parametrize('failure', ['definition-conflict', 'settings-write'])
def test_reviewed_hierarchy_settings_follow_successful_definition_save(science_home, monkeypatch, failure):
    from science_layer import specialist_children
    cli = SimpleNamespace(_app=SimpleNamespace(is_running=True), agent=None)
    worker = store.save(store.Specialist('worker', 'Review supplied evidence'))
    leader = store.save(store.Specialist('leader', 'Coordinate evidence review', children=(worker.name,)))
    update_config(lambda cfg: cfg.update(delegation={'max_spawn_depth': 1, 'orchestrator_enabled': False}))
    original_limits = dict(read_config()['delegation'])
    applications = []
    apply = specialist_children.apply_limits

    def apply_after_save(depth):
        applications.append(depth)
        assert store.load(leader.name).revision != leader.revision
        if failure == 'settings-write':
            raise OSError('Fixture configuration is read-only')
        apply(depth)

    monkeypatch.setattr(specialist_children, 'apply_limits', apply_after_save)

    def save_choice(question):
        if failure == 'definition-conflict':
            store.save(replace(leader, purpose='Concurrent edit'), expected_revision=leader.revision)
        return 'Save and enable for the next conversation'

    modal = Modal([save_choice, 'Enable reviewed hierarchy', 'Cancel'])
    cli._clarify_callback = modal
    monkeypatch.setattr('cli._cprint', modal.messages.append)
    dispatch(cli, '/Update_subagent leader')
    assert read_config()['delegation'] == original_limits
    if failure == 'definition-conflict':
        assert not applications
        assert store.load('leader').purpose == 'Concurrent edit'
        assert drafts(cli)['leader'][1].revision == leader.revision
        assert any('Could not save' in message for message in modal.messages)
    else:
        assert applications == [2]
        assert not drafts(cli)
        assert store.load('leader').purpose == leader.purpose
        assert any('nested delegation settings could not be saved' in message for message in modal.messages)
