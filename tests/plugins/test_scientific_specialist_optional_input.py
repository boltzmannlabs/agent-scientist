"""Real modal-to-store contracts from original SCI commit 159146332d."""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from plugins.boltzmann.host import profile_scope, update_config
from plugins.boltzmann.specialists.store import Specialist, load, save
from science_layer.specialist_commands import dispatch
from science_layer.specialist_editor_state import SpecialistUI, drafts
from science_layer.skill_add import Cancelled
from science_layer.skill_add_status import WizardInputTimeout


def adapter(answers):
    replies = iter(answers); questions = []
    def clarify(batch):
        question = batch[0]; questions.append(question)
        value = next(replies)
        if callable(value): value = value(question)
        if isinstance(value, dict): return value
        return {'outcome': 'submitted', 'answers': {question['qid']: value}}
    cli = SimpleNamespace(agent=SimpleNamespace(system_prompt='frozen-prefix', tools=[{'name': 'original'}]),
        _app=SimpleNamespace(is_running=True), _clarify_callback=clarify,
        conversation_history=[{'role': 'user', 'content': 'Retained turn'}])
    ui = SpecialistUI(cli); ui.show = lambda text: None
    return cli, ui, questions


def test_optional_blanks_keep_saved_values_and_missing_cancelled_input_stays_distinct(science_home):
    homes = [science_home / 'a', science_home / 'b']
    for home in homes:
        home.mkdir()
        with profile_scope(home):
            update_config(lambda cfg: cfg.update(plugins={'enabled': ['boltzmann']}))
            save(Specialist('reviewer', 'Original purpose', output='Original output', instructions='Saved instructions'))
    for home in (homes[0], homes[1], homes[0]):
        with profile_scope(home):
            previous = load('reviewer')
            cli, ui, questions = adapter(['Edit purpose/output', 'New purpose', None,
                'References', 'Add file/folder/URL', None, 'Done', 'Additional instructions',
                'Replace instructions', None, 'Save and enable for the next conversation'])
            dispatch(cli, '/Update_subagent reviewer', ui)
            item = load('reviewer')
            assert (item.purpose, item.output, item.instructions, item.sources) == (
                'New purpose', previous.output, 'Saved instructions', ())
            assert len([q for q in questions if q['question'].startswith('Expected output')]) == 1
            cli, ui, _ = adapter(['Edit purpose/output', None, 'Changed output', 'Save and enable for the next conversation'])
            dispatch(cli, '/Update_subagent reviewer', ui)
            assert load('reviewer').purpose == 'New purpose' and load('reviewer').output == 'Changed output'
            assert cli.agent.system_prompt == 'frozen-prefix' and cli.agent.tools == [{'name': 'original'}]
            assert cli.conversation_history == [{'role': 'user', 'content': 'Retained turn'}]
    _, ui, questions = adapter([{'outcome': 'submitted', 'answers': {}}, None, 'required'])
    assert ui.ask('Required') == 'required' and len(questions) == 3
    _, ui, questions = adapter([{'outcome': 'submitted', 'answers': {}}, None])
    assert ui.ask('Optional', allow_blank=True) == '' and len(questions) == 2
    _, ui, _ = adapter([None, 'Keep'])
    assert ui.choose('Closed menu', ['Keep', 'Cancel']) == 'Keep'
    for outcome, expected in (('cancelled', Cancelled), ('skipped', Cancelled), ('timed_out', WizardInputTimeout)):
        _, ui, _ = adapter([{'outcome': outcome, 'answers': {'specialist': None}}])
        with pytest.raises(expected): ui.ask('Optional', allow_blank=True)


def test_instruction_navigation_stays_in_draft_until_save_and_pastes_expand(science_home):
    from hermes_cli.cli_stream_mixin import CLIStreamMixin
    original = save(Specialist('reviewer', 'Review', tools=('read_file',), output='Report',
        instructions='Original instructions', instruction_source=str(science_home / 'original.md')))
    markdown = science_home / 'replacement.md'; markdown.write_text('# Review\nCite the supplied evidence.')
    path = science_home / 'subagents/reviewer.json'
    cases = [
        ('Keep current instructions', None, original.instructions, original.instruction_source),
        ('Back', None, original.instructions, original.instruction_source),
        ('Done', None, original.instructions, original.instruction_source),
        ('Replace instructions', None, original.instructions, original.instruction_source),
        ('Append instructions', None, original.instructions, original.instruction_source),
        ('Append instructions', 'Also cite sources.', original.instructions + '\n\nAlso cite sources.', ''),
        ('Replace instructions', 'Use a table.', 'Use a table.', ''),
        ('Replace instructions', str(markdown), markdown.read_text(), str(markdown)),
        ('Append instructions', str(markdown), original.instructions + '\n\n' + markdown.read_text(), ''),
        ('Clear instructions', None, '', ''),
    ]
    for action, value, expected, source in cases:
        current = load('reviewer')
        save(replace(current, instructions=original.instructions, instruction_source=original.instruction_source),
            expected_revision=current.revision)
        before = path.read_bytes()
        def consent(question):
            assert question['question'] == 'Review specialist' and path.read_bytes() == before
            return 'Save and enable for the next conversation'
        replies = ['Additional instructions', action]
        if action in ('Replace instructions', 'Append instructions'): replies.append(value)
        cli, ui, questions = adapter([*replies, consent])
        dispatch(cli, '/Update_subagent reviewer', ui)
        item = load('reviewer')
        assert (item.instructions, item.instruction_source) == (expected, source)
        assert (item.purpose, item.output, item.tools) == (original.purpose, original.output, original.tools)
        menu = next(q for q in questions if q['question'].startswith('Additional instructions:'))
        assert menu['choices'] == ['Keep current instructions', 'Replace instructions', 'Append instructions',
                                   'Clear instructions', 'Back', 'Done', 'Cancel']
        assert cli.agent.system_prompt == 'frozen-prefix' and cli.agent.tools == [{'name': 'original'}]
    pasted = science_home / 'paste.txt'; pasted.write_text('First instruction.\nSecond instruction.')
    cli, ui, _ = adapter(['Additional instructions',
        f'[Pasted text #1: 2 lines → {science_home / "missing.txt"}]',
        f'[Pasted text #2: 2 lines → {pasted}]', 'Save and enable for the next conversation'])
    cli._expand_paste_references = lambda text: CLIStreamMixin._expand_paste_references(cli, text)
    dispatch(cli, '/Update_subagent reviewer', ui)
    assert load('reviewer').instructions == pasted.read_text() and '[Pasted text #' not in path.read_text()
    before = path.read_bytes()
    for outcome in ('Cancel', {'outcome': 'cancelled', 'answers': {}},
                    {'outcome': 'timed_out', 'answers': {'specialist': None}}):
        cli, ui, _ = adapter(['Additional instructions', 'Append instructions', 'Unsaved note',
                              'Additional instructions', outcome])
        dispatch(cli, '/Update_subagent reviewer', ui)
        assert path.read_bytes() == before
        assert drafts(cli)['reviewer'][0].instructions == pasted.read_text() + '\n\nUnsaved note'
    resumed, _, _ = adapter(['Resume draft', 'Additional instructions', 'Done', 'Save and enable for the next conversation'])
    cli._clarify_callback = resumed._clarify_callback
    dispatch(cli, '/Update_subagent reviewer', ui)
    assert not drafts(cli) and load('reviewer').instructions == pasted.read_text() + '\n\nUnsaved note'
