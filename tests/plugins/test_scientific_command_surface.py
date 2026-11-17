"""SCI management commands remain discoverable without Boltzmann authentication."""
from types import SimpleNamespace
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
    assert cli._pending_agent_seed=='add this MCP server: https://example.test/mcp'
    queue_request(cli,'add the locally supplied parser','tool')
    assert cli._pending_agent_seed=='add the locally supplied parser'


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
