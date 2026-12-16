"""Human resume projection retains complete text while hiding stored tool activity."""
from hermes_cli.cli_agent_setup_mixin import _collect_resume_entries


def test_complete_human_resume_keeps_all_text_without_replaying_tools():
    history=[]
    for i in range(30):
        history.extend([{'role':'user','content':f'question {i} '+'q'*500},
            {'role':'assistant','content':f'answer {i}\n'+'a'*600,'tool_calls':[{'id':'x','type':'function','function':{'name':'terminal','arguments':'{}'}}]},
            {'role':'tool','content':'private diagnostic output','tool_call_id':'x'}])
    history.append({'role':'assistant','content':None,'tool_calls':[{'id':'x','type':'function','function':{'name':'terminal','arguments':'{}'}}]})
    settings={'resume_max_user_chars':0,'resume_max_assistant_chars':0,'resume_max_assistant_lines':0,
        'resume_show_tool_calls':False,'resume_skip_tool_only':True,'resume_show_events':False}
    entries,last,full=_collect_resume_entries(history,settings,lambda x:x)
    assert len(entries)==60
    assert entries[0][1]==history[0]['content'] and entries[-1][1]==history[-3]['content']
    assert all(role in {'user','assistant'} for role,_ in entries)
    assert 'terminal' not in str(entries) and 'private diagnostic output' not in str(entries)
    compact,_,_=_collect_resume_entries(history,{},lambda x:x)
    assert len(compact[0][1])<len(entries[0][1])


def test_empty_resume_is_silent_but_missing_session_is_reported(science_home, capsys):
    from hermes_state import SessionDB
    from science_layer.cli import ScientistCLI

    cli = ScientistCLI.__new__(ScientistCLI)
    cli._resumed = True
    cli.session_id = 'empty-session'
    cli.conversation_history = []
    cli.tool_progress_mode = 'off'
    printed = []
    cli._console_print = printed.append
    with SessionDB(science_home / 'state.db') as db:
        cli._session_db = db
        db.create_session(cli.session_id, 'cli')
        assert not cli._preload_resumed_session()
        assert cli._load_resumed_history_late()
        assert cli.conversation_history == []
        assert db.get_session(cli.session_id)
        captured = capsys.readouterr()
        assert not printed and not captured.out and not captured.err
        cli.session_id = 'missing-session'
        assert not cli._preload_resumed_session()
        assert any('missing-session' in line for line in printed)


def test_saved_history_paints_full_chat_using_live_renderers(science_home, monkeypatch):
    from io import StringIO

    import cli as native
    from hermes_state import SessionDB
    from rich.console import Console
    from science_layer.cli import ScientistCLI

    cli = ScientistCLI.__new__(ScientistCLI)
    cli.resume_display = 'full'
    cli.final_response_markdown = 'render'
    output = StringIO()
    console = Console(file=output, width=80, color_system=None, highlight=False)
    cli._console_print = console.print
    repaint = []
    monkeypatch.setattr(native, '_record_output_history_entry', repaint.append)

    user = '\n'.join(f'Saved user line {n} [literal]' for n in range(24))
    reply = '**Saved assistant answer**\n\n' + ('Answer content.\n\n' * 24) + 'Assistant tail.'
    call = {'id': 'save-only', 'type': 'function',
            'function': {'name': 'saved_tool', 'arguments': '{"private":"tool arguments"}'}}
    with SessionDB(science_home / 'state.db') as db:
        db.create_session('saved-chat', 'cli', system_prompt='frozen system prompt')
        db.append_message('saved-chat', 'user', content=user + '\x1b[2J')
        db.append_message('saved-chat', 'assistant', tool_calls=[call])
        db.append_message('saved-chat', 'tool', content='saved tool result', tool_call_id='save-only')
        db.append_message('saved-chat', 'assistant', content=reply, reasoning='private reasoning')
        db.append_message('saved-chat', 'user', content='hidden internal event', display_kind='hidden')
        model, display = db.get_resume_conversations('saved-chat')
        cli.conversation_history = model
        cli._resume_display_history = display

        live_answer = StringIO()
        Console(file=live_answer, width=80, color_system=None, highlight=False).print(
            cli._build_response_panel(reply, mode=cli.final_response_markdown))
        cli._display_resumed_history()

        rendered = output.getvalue()
        assert '● You: Saved user line 0 [literal]' in rendered
        assert 'Saved user line 23 [literal]' in rendered
        assert live_answer.getvalue() in rendered
        assert len(repaint) == 2
        assert '● You:' in ''.join(repaint[0]())
        assert 'Assistant tail.' in ''.join(repaint[1]())
        for invisible in ('saved tool result', 'tool arguments', 'private reasoning',
                          'hidden internal event', '\x1b[2J', 'Previous conversation'):
            assert invisible not in rendered
        assert db.get_resume_conversations('saved-chat') == (model, display)
        assert db.get_session('saved-chat')['system_prompt'] == 'frozen system prompt'

        cli.resume_display = 'minimal'
        output.truncate(0)
        output.seek(0)
        cli._display_resumed_history()
        assert output.getvalue() == '' and len(repaint) == 2


def test_resumed_user_message_styles_only_label_with_accent(monkeypatch):
    from rich.console import Group
    from rich.text import Text
    from science_layer.cli import ScientistCLI
    import cli as native

    cli = ScientistCLI.__new__(ScientistCLI)
    cli.resume_display = 'full'
    cli.final_response_markdown = 'render'
    cli.conversation_history = [{'role': 'user', 'content': 'tell me about inkling model'}]
    cli._resume_display_history = cli.conversation_history
    printed = []
    cli._console_print = printed.append
    monkeypatch.setattr(native, '_record_output_history_entry', lambda fn: None)

    cli._display_resumed_history()

    assert len(printed) == 1 and isinstance(printed[0], Group)
    label = printed[0].renderables[1]
    assert isinstance(label, Text)
    assert label.plain == '● You: tell me about inkling model'
    assert label.style == ''
    assert len(label.spans) == 1
    assert label.spans[0].start == 0
    assert label.spans[0].end == len('● You:')
    assert label.spans[0].style == f'bold {native._accent_hex()}'
