"""SCI management commands remain discoverable without Boltzmann authentication."""
from types import SimpleNamespace
import pytest
from science_layer.service_add import queue_request


def test_unconfigured_profile_lists_scientific_management_commands(science_home):
    from hermes_cli.plugins import discover_plugins,get_plugin_manager
    discover_plugins(force=True)
    commands=get_plugin_manager()._plugin_commands
    assert {'activate','update_profile','update_subagent','subagent','add_tool','add_mcp','add_skill','export-chat','boltzmann_login','boltzmann_status'}<=set(commands)
    from plugins.boltzmann import account_status
    assert '/boltzmann_login' in account_status()


def test_add_service_queues_native_turn_only_and_preserves_draft():
    messages=[];draft=SimpleNamespace(text='existing draft')
    cli=SimpleNamespace(_console_print=messages.append,_app=SimpleNamespace(current_buffer=draft),_pending_agent_seed=None,
                        _prefill_input_buffer=lambda value:setattr(draft,'text',value))
    queue_request(cli,'','MCP server')
    assert draft.text=='existing draft' and cli._pending_agent_seed is None
    queue_request(cli,'https://example.test/mcp','MCP server')
    assert cli._pending_agent_seed.startswith('add this MCP server: https://example.test/mcp\n')
    queue_request(cli,'add the locally supplied parser','tool')
    assert cli._pending_agent_seed.startswith('add this tool: add the locally supplied parser\n')


@pytest.mark.parametrize('setup_request', [
    'togo',
    'https://example.test/mcp',
    'add this MCP server: togo',
    'togo; inspect only, do not install or connect yet',
])
def test_mcp_slash_handoff_preserves_setup_intent_and_user_constraints(setup_request):
    from science_layer.cli import ScientistCLI
    cli=ScientistCLI.__new__(ScientistCLI)
    cli._pending_agent_seed=None
    draft=SimpleNamespace(text='existing draft')
    cli._app=SimpleNamespace(current_buffer=draft)

    seed=cli._tui_run_slash_input('/add_mcp '+setup_request)

    prefix='add this MCP server: '
    expected=setup_request if setup_request.startswith(prefix) else prefix+setup_request
    assert seed.splitlines()[0]==expected
    assert 'official' in seed.lower() and 'verify' in seed.lower()
    assert cli._pending_agent_seed is None and draft.text=='existing draft'
    assert 'agent' not in cli.__dict__


@pytest.mark.parametrize('setup_request', [
    'rdkit',
    'https://example.test/tool',
    'add this tool: rdkit',
    'add the locally supplied parser',
    '"/tmp/local tool"; inspect only, do not install or execute yet',
])
def test_tool_slash_handoff_preserves_setup_intent_and_constraints(setup_request):
    from science_layer.cli import ScientistCLI
    cli=ScientistCLI.__new__(ScientistCLI)
    cli._pending_agent_seed=None
    draft=SimpleNamespace(text='existing draft')
    cli._app=SimpleNamespace(current_buffer=draft)

    seed=cli._tui_run_slash_input('/add_tool '+setup_request)

    prefix='add this tool: '
    expected=setup_request if setup_request.startswith(prefix) else prefix+setup_request
    assert seed.splitlines()[0]==expected
    assert 'official' in seed.lower() and 'verify' in seed.lower()
    assert cli._pending_agent_seed is None and draft.text=='existing draft'
    assert 'agent' not in cli.__dict__


@pytest.mark.parametrize(('source','menu_choice'), [
    ('statistical-analysis', None),
    ('https://example.test/skill', None),
    ('"C:\\Users\\Test\\my skills\\SKILL.md"', None),
    ('statistical-analysis; inspect only, do not install yet', None),
    ('"/tmp/my skills/SKILL.md"', 'Provide a file/folder'),
    ('https://example.test/skill', 'Paste a link'),
    (None, 'Cancel'),
])
def test_skill_source_uses_native_handoff_and_cancellation_leaves_no_request(source,menu_choice):
    from science_layer.cli import ScientistCLI
    from science_layer.skill_add_status import status_for
    cli=ScientistCLI.__new__(ScientistCLI)
    cli._pending_agent_seed=None
    draft=SimpleNamespace(text='existing draft')
    cli._app=SimpleNamespace(current_buffer=draft,is_running=True)
    answers=iter([menu_choice,source])
    questions=[]
    def clarify(entries):
        questions.extend(entries)
        return {'outcome':'submitted','answers':{'skill_add':next(answers)}}
    cli._clarify_callback=clarify

    command='/add_skill' if menu_choice else '/add_skill '+source
    seed=cli._tui_run_slash_input(command)

    assert cli._pending_agent_seed is None and draft.text=='existing draft'
    assert 'agent' not in cli.__dict__
    if source is None:
        assert seed is None and status_for(cli).phase=='CANCELLED'
    else:
        assert seed is not None
        assert seed.splitlines()[0]=='add this skill: '+source
        assert status_for(cli).phase=='HANDED TO AGENT'
    expected_questions=(1 if source is None else 2) if menu_choice else 0
    assert len(questions)==expected_questions


def test_retired_history_is_hidden_only_in_the_scientific_cli(science_home,monkeypatch):
    import cli as native_module
    from cli import HermesCLI
    from science_layer.cli import ScientistCLI
    from hermes_cli.commands_completion import SlashCommandCompleter,SlashCommandAutoSuggest
    from prompt_toolkit.document import Document
    from prompt_toolkit.completion import CompleteEvent
    monkeypatch.setattr(native_module,'_session_skill_commands',lambda cli:{})
    science=ScientistCLI.__new__(ScientistCLI);native=HermesCLI.__new__(HermesCLI)
    for target in (science,native):target._fast_command_available=lambda:False
    for target,history_visible in ((science,False),(native,True),(science,False)):
        completer=SlashCommandCompleter(command_filter=target._command_available,
            skill_commands_provider=lambda:{},plugin_commands_provider=lambda:{})
        document=Document('/his')
        names={row.text for row in completer.get_completions(document,CompleteEvent())}
        assert ('history' in names)==history_visible
        palette={name for name,*rest in target._build_command_palette_entries()}
        assert ('/history' in palette)==history_visible and '/resume' in palette
        suggestion=SlashCommandAutoSuggest(completer=completer).get_suggestion(None,document)
        assert (suggestion is not None)==history_visible
        assert target._command_available('/resume')
    messages=[];science._console_print=messages.append
    assert science.process_command('/history') is True and '/resume' in messages[-1]
