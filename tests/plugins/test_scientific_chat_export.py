"""Human chat export includes retained turns without tool payloads or history mutation."""
from types import SimpleNamespace
from science_layer.chat_export import export_chat


def test_export_uses_complete_native_session_and_profile_owned_destination(science_home):
    from hermes_state import SessionDB
    from plugins.boltzmann.host import profile_scope
    with SessionDB(db_path=science_home/'state.db') as db:
        db.create_session('fixture','cli')
        db.append_messages_batch('fixture',[{'role':'user','content':'Earlier question'},
            {'role':'assistant','content':'Earlier answer'}, {'role':'user','content':'Current question'},
            {'role':'assistant','content':'','tool_calls':[{'id':'t','type':'function','function':{'name':'read_file','arguments':'{}'}}]},
            {'role':'tool','content':'INTERNAL_TOOL_DATA','tool_call_id':'t','name':'read_file'},
            {'role':'assistant','content':'Final answer'}])
        before=db.get_messages('fixture',include_compacted=True)
        cli=SimpleNamespace(_session_db=db,session_id='fixture',_console_print=lambda *a:None)
        path=export_chat(cli,'/export-chat')
        text=path.read_text()
        assert 'Earlier question' in text and 'Earlier answer' in text and 'Final answer' in text
        assert 'INTERNAL_TOOL_DATA' not in text and 'Tool:' not in text
        assert db.get_messages('fixture',include_compacted=True)==before
        other=science_home/'profiles/b';other.mkdir(parents=True)
        with profile_scope(other):
            empty=SimpleNamespace(_session_db=None,session_id='fixture',conversation_history=[],_console_print=lambda *a:None)
            assert export_chat(empty,'/export-chat') is None
            assert not (other/'sessions').exists()
        assert path.is_relative_to(science_home/'sessions/saved') and path.stat().st_mode&0o777==0o600
