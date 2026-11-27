"""Renaming updates the current chat's title within its owning profile."""

from types import SimpleNamespace


def test_rename_persists_in_the_current_profile_and_preserves_chat_history(science_home, monkeypatch):
    from hermes_cli import gateway_plugin_commands
    from hermes_cli.commands import resolve_command
    from hermes_state import SessionDB
    from plugins.boltzmann.host import profile_scope
    from science_layer.cli import ScientistCLI
    from science_layer.views import conversation_rows

    monkeypatch.setattr(gateway_plugin_commands, 'observe', lambda *args, **kwargs: True)
    messages = []
    cli = ScientistCLI.__new__(ScientistCLI)
    cli.session_id = 'chat'
    cli._slash_metrics_surface = None
    cli._pending_title = None
    cli._console_print = messages.append
    cli._app = SimpleNamespace(is_running=True)
    cli._agent_running = False
    assert resolve_command('/ReNaMe').name == 'rename'

    a, b = (science_home / name for name in ('a', 'b'))
    for home in (a, b):
        home.mkdir()
        with profile_scope(home), SessionDB(home / 'state.db') as db:
            db.create_session('chat', 'cli', system_prompt='Original system prompt')
            db.append_message('chat', 'user', 'Original message')

    for home, command, title in (
        (a, '/ReNaMe "Profile A renamed"', 'Profile A renamed'),
        (b, '/rename', 'Profile B renamed'),
        (a, '/rename', 'Profile A renamed'),
    ):
        with profile_scope(home), SessionDB(home / 'state.db') as db:
            cli._session_db = db
            before = db.get_messages_as_conversation('chat')

            def answer(questions):
                [question] = questions
                if home == a:
                    return {'outcome': 'cancelled'}
                return {'outcome': 'submitted', 'answers': {question['qid']: title}}

            cli._clarify_callback = answer
            assert cli.process_command(command)
            assert db.get_session_title('chat') == title
            assert not db.set_auto_title('chat', 'Automatic title', source=db.TITLE_SOURCE_LLM)
            assert db.get_messages_as_conversation('chat') == before
            assert db.get_session('chat')['system_prompt'] == 'Original system prompt'
        with profile_scope(home), SessionDB(home / 'state.db', read_only=True) as reader:
            assert [row['title'] for row in conversation_rows(reader, title, 10)] == [title]
    assert messages[-1] == 'Rename cancelled. Conversation unchanged.'
