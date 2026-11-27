"""Human chat export includes retained turns without tool payloads or history mutation."""
from types import SimpleNamespace
from science_layer.chat_export import export_chat


def test_export_uses_complete_native_session_and_profile_owned_destination(science_home):
    from agent.context_compressor import SUMMARY_PREFIX
    from hermes_cli.gateway_session_store import GatewaySessionStore
    from hermes_state import SessionDB
    from plugins.boltzmann.host import profile_scope

    def unexpected_rpc(*args, **kwargs):
        raise AssertionError('Reading saved chat must not make a gateway request')

    reader = GatewaySessionStore(connection=SimpleNamespace(final=False, call=unexpected_rpc))
    with SessionDB(db_path=science_home/'state.db') as db:
        db.create_session('fixture','cli',model='fixture-model')
        db.set_session_title('fixture', 'Saved experiment')
        db.append_messages_batch('fixture',[{'role':'user','content':'Earlier question'},
            {'role':'assistant','content':'Earlier answer', 'reasoning':'PRIVATE_REASONING'},
            {'role':'user','content':'Hidden notice','display_kind':'hidden'},
            {'role':'user','content':'Current question\x1b[2J'},
            {'role':'assistant','content':'','tool_calls':[{'id':'t','type':'function','function':{'name':'read_file','arguments':'{"path":"INTERNAL_TOOL_ARGS"}'}}]},
            {'role':'tool','content':'INTERNAL_TOOL_DATA','tool_call_id':'t','name':'read_file'},
            {'role':'assistant','content':'Final answer'}])
        tail = db.get_messages_as_conversation('fixture')[-4:]
        db.archive_and_compact('fixture', [
            {'role':'user','content':f'{SUMMARY_PREFIX}\nPRIVATE_SUMMARY'}, *tail,
        ], watermark=db.get_active_message_watermark('fixture'), tail_count=len(tail))
        before=db.get_messages('fixture',include_compacted=True)
        cli=SimpleNamespace(_session_db=reader,session_id='fixture',_console_print=lambda *a:None)
        try:
            path=export_chat(cli,'/export-chat')
        finally:
            reader.close_reader()
        text=path.read_text()
        assert text.startswith('# Saved experiment\n') and '- Model: `fixture-model`' in text
        assert '## You — ' in text and '## Sci Agent — ' in text
        assert 'Earlier question' in text and 'Earlier answer' in text and 'Final answer' in text
        assert 'Current question' in text and text.count('Final answer')==1
        for hidden in ('INTERNAL_TOOL_DATA','INTERNAL_TOOL_ARGS','PRIVATE_REASONING','PRIVATE_SUMMARY','Hidden notice','\x1b'):
            assert hidden not in text
        assert db.get_messages('fixture',include_compacted=True)==before
        other=science_home/'profiles/b';other.mkdir(parents=True)
        with profile_scope(other):
            empty=SimpleNamespace(_session_db=None,session_id='fixture',conversation_history=[],_console_print=lambda *a:None)
            assert export_chat(empty,'/export-chat') is None
            assert not (other/'sessions').exists()
        assert path.is_relative_to(science_home/'sessions/saved') and path.stat().st_mode&0o777==0o600
