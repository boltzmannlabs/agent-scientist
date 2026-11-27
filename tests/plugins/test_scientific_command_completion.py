"""SCI plugin hints retain native input behavior and active-profile boundaries."""

from types import SimpleNamespace
import pytest


@pytest.mark.asyncio
async def test_native_input_adds_supported_hints_without_mutating_sessions(science_home, monkeypatch):
    from prompt_toolkit.application import create_app_session
    from prompt_toolkit.completion import CompleteEvent, ThreadedCompleter
    from prompt_toolkit.document import Document
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput
    from plugins.boltzmann.host import get_home, profile_scope
    from science_layer.cli import ScientistCLI
    from science_layer.command_completion import COMMAND_ARGUMENTS, ScientistCommandCompleter
    from science_layer.specialist_commands import USAGE
    from science_layer.subagent_package_commands import USAGE as PACKAGE_USAGE
    from agent.i18n import t
    from science_layer.command_visibility import command_labels
    from io import StringIO
    from rich.console import Console
    import cli as native_cli

    cli = ScientistCLI.__new__(ScientistCLI)
    cli.agent = SimpleNamespace(system_prompt='frozen-prefix', tools=[{'name': 'unchanged'}])
    cli._history_file = science_home / 'history.txt'
    cli._command_blocks_input = False
    cli._sudo_state = cli._secret_state = cli._connection_state = None
    cli._tui_placeholder_text = lambda: 'Keep native placeholder'
    cli._get_tui_prompt_fragments = lambda: [('class:prompt', '❯ ')]
    changes = []
    cli._tui_on_text_changed = lambda buffer: changes.append(buffer.text)
    cli.config = {}
    cli._console_print = lambda *args: None
    output = StringIO()
    monkeypatch.setattr(native_cli, 'ChatConsole', lambda: Console(file=output, color_system=None, width=120))
    monkeypatch.setattr(native_cli, '_session_skill_commands', lambda cli: {})
    monkeypatch.setattr(native_cli, 'get_skill_bundles', lambda: {})
    homes = [science_home / 'a', science_home / 'b']
    for home in homes:
        home.mkdir()
        (home / 'config.yaml').write_text('fixture: unchanged\n')
    before = [(home / 'config.yaml').read_bytes() for home in homes]
    monkeypatch.setattr(cli, '_command_available',
                        lambda command: command != '/history' and
                        not (get_home() == homes[1] and command == '/subagent'))
    original_description = t('slash.login.description')
    with command_labels(), create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):
        area = cli._tui_build_input_area()
        assert isinstance(area.buffer.completer, ThreadedCompleter)
        completer = area.buffer.completer.completer
        assert isinstance(completer, ScientistCommandCompleter)
        completer.native._skill_commands_provider = lambda: {}
        completer.native._skill_bundles_provider = lambda: {}
        completer.native._plugin_commands_provider = lambda: {'subagent': 'Manage specialists'}
        for home in (homes[0], homes[1], homes[0]):
            with profile_scope(home):
                def hints(text):
                    return list(completer.get_completions(Document(text), CompleteEvent()))
                login = next(row for row in hints('/log') if row.display_text == '/login')
                description = t('slash.login.description')
                assert login.display_meta_text == description
                assert 'provider' in description.lower() and 'Nous' not in description
                palette = next(row for row in cli._build_command_palette_entries() if row[0] == '/login')
                assert palette[2] == description
                output.seek(0); output.truncate()
                cli.show_help('login')
                assert description in output.getvalue() and 'Nous' not in output.getvalue()
                assert any(row.display_text == '/rename' for row in hints('/ren'))
                assert any(row[0] == '/rename' for row in cli._build_command_palette_entries())
                rows = hints('/subagent ')
                if home == homes[1]:
                    assert rows == [] and hints('/subagent') == []
                    continue
                actions = [row.text for row in rows]
                assert actions == [name for name, _ in COMMAND_ARGUMENTS['/subagent']]
                assert all(action in USAGE + PACKAGE_USAGE for action in actions)
                assert {'run', 'show', 'status', 'history', 'stop', 'steer'} <= set(actions)
                assert hints('/subagent run researcher describe a protein') == []
                assert hints('/history ') == []
                assert all(row.display_text != '/history' for row in hints('/his'))
                assert hints('/heartbeat ')
                for text in ('/subagent', '/subagent st'):
                    area.buffer.set_document(Document(text))
                    completion = next(row for row in hints(area.text) if row.display_text == 'status')
                    area.buffer.apply_completion(completion)
                    assert area.text == '/subagent status' and changes[-1] == area.text
                assert area.buffer.auto_suggest.get_suggestion(
                    area.buffer, Document('/subagent sh')).text == 'ow'
        assert area.buffer.history is not None
        assert len(area.control.input_processors) >= 2
    assert [(home / 'config.yaml').read_bytes() for home in homes] == before
    assert cli.agent.system_prompt == 'frozen-prefix'
    assert cli.agent.tools == [{'name': 'unchanged'}]
    assert t('slash.login.description') == original_description


def test_instruction_shortcuts_stay_hidden_from_native_completion_and_ghosts(science_home):
    from prompt_toolkit.auto_suggest import AutoSuggest, Suggestion
    from prompt_toolkit.buffer import Buffer
    from prompt_toolkit.completion import CompleteEvent
    from prompt_toolkit.document import Document
    from hermes_cli.commands_completion import SlashCommandCompleter
    from science_layer.command_completion import ScientistCommandAutoSuggest, ScientistCommandCompleter

    native = SlashCommandCompleter(
        skill_commands_provider=lambda: {
            '/boltzmann:tools': {'description': 'Execution instructions'},
            '/boltzmann-random-antibody-generation': {'description': 'Workflow'},
            '/boltzmann-enzyme-generation': {'description': 'Workflow'},
        },
        skill_bundles_provider=lambda: {},
        plugin_commands_provider=lambda: {'boltzmann_tools': 'Scientific catalog'})
    completer = ScientistCommandCompleter(native, lambda command: True)
    rows = list(completer.get_completions(Document('/boltzmann'), CompleteEvent()))
    assert {row.display_text for row in rows} == {'/boltzmann_tools'}
    assert '/boltzmann:tools' in native._iter_skill_commands()

    class HistoricalSuggestion(AutoSuggest):
        tail = ':tools'
        def get_suggestion(self, buffer, document):
            return Suggestion(self.tail)

    history = HistoricalSuggestion()
    autosuggest = ScientistCommandAutoSuggest(history, completer)
    for tail in (':tools', '-random-antibody-generation', '-enzyme-generation'):
        history.tail = tail
        assert autosuggest.get_suggestion(Buffer(), Document('/boltzmann')) is None
    history.tail = ':tools'
    assert autosuggest.get_suggestion(Buffer(), Document('ordinary text')).text == ':tools'
