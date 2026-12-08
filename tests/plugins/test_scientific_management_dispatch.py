"""Guided commands keep explicit consent and let native CLI own a single exit."""
from types import SimpleNamespace
import pytest

from science_layer.cli import ScientistCLI
from science_layer.wizards import Wizard, Cancelled


def test_closed_choices_and_timeouts_never_authorize_or_mutate_conversation(science_home):
    questions=[];messages=[]
    answers=iter([{'outcome':'submitted','answers':{'sci_setup':'other'}},
                  {'outcome':'submitted','answers':{'sci_setup':'Keep'}},
                  {'outcome':'timed_out','answers':{'sci_setup':'Save'}},
                  {'outcome':'cancelled','answers':{'sci_setup':'Save'}}])
    def clarify(rows):
        questions.extend(rows)
        return next(answers)
    agent=SimpleNamespace(system_prompt='Frozen prefix',tools=[{'name':'existing'}])
    cli=SimpleNamespace(_clarify_callback=clarify,_console_print=messages.append,agent=agent,
                        conversation_history=[{'role':'user','content':'Retained'}])
    baseline=(agent.system_prompt,list(agent.tools),list(cli.conversation_history),(science_home/'config.yaml').read_bytes())
    ui=Wizard(cli)
    assert ui.choose('Review', [' Keep ','Cancel'])==' Keep '
    assert all(row['allow_other'] is False for row in questions)
    for _ in range(2):
        with pytest.raises(Cancelled):ui.choose('Save?', ['Save','Cancel'])
    assert 'No pending choice was approved' in messages[-1]
    assert baseline==(agent.system_prompt,agent.tools,cli.conversation_history,(science_home/'config.yaml').read_bytes())


def test_profile_setup_is_separate_from_specialist_review_and_keeps_its_draft(science_home,monkeypatch):
    from science_layer.specialist_editor_state import drafts
    from plugins.boltzmann.specialists import store
    monkeypatch.setattr('science_layer.specialist_wizard.choices',lambda cli:({},{}))
    replies=iter(['Review evidence','Cited comparison','Cancel'])
    messages=[]
    monkeypatch.setattr('cli._cprint',messages.append)
    def clarify(questions):
        row=questions[0];answer=next(replies)
        if row['question']=='Review specialist':
            assert 'Add capabilities' not in row['choices'] and 'Use standard tools' not in row['choices']
            assert 'Edit skills/tools and MCPs' in row['choices'] and 'Add for this subagent only' in row['choices']
        if row['choices']:assert answer in row['choices']
        return {'outcome':'submitted','answers':{row['qid']:answer}}
    cli=ScientistCLI.__new__(ScientistCLI)
    cli._app=SimpleNamespace(is_running=True);cli._agent_running=False
    cli._clarify_callback=clarify;cli._console_print=messages.append
    cli._sci_wizard_open=False;cli._detach_on_exit=False
    cli.agent=SimpleNamespace(system_prompt='Frozen prefix',valid_tool_names={'existing'})
    logins=[]
    def login(args):
        assert not cli._sci_wizard_open
        logins.append(args)
        return True
    cli._sci_login=login
    assert cli.process_command('/Create_subagent nested-reviewer') is True
    assert not cli._sci_wizard_open
    assert 'nested-reviewer' in drafts(cli) and 'nested-reviewer' not in store.inventory()[0]
    assert not logins and any('/boltzmann_login' in text for text in messages)
    assert cli.process_command('/boltzmann_login') is True and logins==['']
    assert 'nested-reviewer' in drafts(cli) and not cli._detach_on_exit
    assert cli.agent.system_prompt=='Frozen prefix' and cli.agent.valid_tool_names=={'existing'}
