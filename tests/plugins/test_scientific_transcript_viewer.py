"""The disclosure viewer reads real retained records without modifying the chat."""

import asyncio
from types import SimpleNamespace

from hermes_cli.gateway_session_store import GatewaySessionStore
from hermes_state import SessionDB
from plugins.boltzmann.host import profile_scope
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput
from science_layer.resume_transcript import saved_history
from science_layer.transcript_viewer import build_transcript_application, transcript_entries


def test_viewer_discloses_saved_tool_details_and_stays_in_active_profile(science_home):
    homes = [science_home / name for name in ('a', 'b')]
    for home in homes:
        home.mkdir()
        with SessionDB(home / 'state.db') as db:
            db.create_session('same-id', 'cli')
            db.append_messages_batch('same-id', [
                {'role': 'user', 'content': 'Question from ' + home.name},
                {'role': 'assistant', 'content': None, 'reasoning': 'PRIVATE_REASONING',
                 'tool_calls': [{'id': 't', 'type': 'function',
                                 'function': {'name': 'read_file', 'arguments': '{"path":"fixture.txt"}'}}]},
                {'role': 'tool', 'tool_call_id': 't', 'content': 'RETAINED_RESULT_' + home.name + '\x1b[2J'},
                {'role': 'assistant', 'content': 'Answer from ' + home.name},
                {'role': 'user', 'content': 'HIDDEN_ROW', 'display_kind': 'hidden'},
            ])

    async def inspect(home):
        with profile_scope(home):
            reader = GatewaySessionStore(connection=SimpleNamespace(final=False))
            cli = SimpleNamespace(_session_db=reader, session_id='same-id', conversation_history=[])
            try:
                before = reader.get_messages(cli.session_id)
                entries = transcript_entries(saved_history(cli))
                assert [role for role, _ in entries] == ['user', 'tool', 'tool', 'assistant']
                assert entries[0][1] == 'Question from ' + home.name
                result = 'RETAINED_RESULT_' + home.name
                assert entries[2][1] == 'Result read_file\n' + result
                assert 'PRIVATE_REASONING' not in repr(entries) and 'HIDDEN_ROW' not in repr(entries)
                with create_pipe_input() as pipe:
                    app, view = build_transcript_application(entries, input=pipe, output=DummyOutput())
                    assert result not in view.area.text
                    assert '▸ Result read_file' in view.area.text
                    pipe.send_text('\t\t\rq')
                    await asyncio.wait_for(app.run_async(), 5)
                    assert result in view.area.text
                assert before == reader.get_messages(cli.session_id)
                assert not cli.conversation_history
            finally:
                reader.close_reader()

    for home in (homes[0], homes[1], homes[0]):
        asyncio.run(inspect(home))
