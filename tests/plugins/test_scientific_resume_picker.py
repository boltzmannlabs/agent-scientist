"""SCI's resume UI keeps stable identities, live search and native profile boundaries."""
import asyncio
from queue import Queue
from types import SimpleNamespace

from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

from hermes_state import SessionDB
from plugins.boltzmann.host import profile_scope
from science_layer import resume_picker, views
from science_layer.cli import ScientistCLI
from cli import HermesCLI


def test_picker_reads_cli_and_web_history_through_gateway_reader(science_home):
    from hermes_cli.gateway_session_store import GatewaySessionStore

    with SessionDB(science_home / 'state.db') as db:
        for sid, source, config in (
            ('visible-web', 'web', {}), ('visible-cli', 'cli', {}),
            ('canonical-cli', 'cli', {}), ('side-web', 'web', {'_side_from': 'visible-web'}),
            ('hidden-tool', 'tool', {}), ('hidden-messaging', 'telegram', {}),
        ):
            db.create_session(sid, source, model_config=config)
            db.append_message(sid, 'user', 'Saved history')
        db._write_sql("UPDATE sessions SET source='local', created_source='cli' WHERE id=?", ('canonical-cli',))

    reader = GatewaySessionStore(connection=SimpleNamespace(final=False))
    try:
        cli = SimpleNamespace(_session_db=reader)
        assert {row['id'] for row in views.conversation_rows(reader, '', 25)} == {
            'visible-web', 'visible-cli', 'canonical-cli',
        }
        picker = resume_picker.SessionPicker(cli)
        picker.search.text = 'visible-'
        assert {row['id'] for row in picker.rows} == {'visible-web', 'visible-cli'}
        assert ''.join(text for _, text in picker.fragments()).count('Untitled') == 2
        expected = picker.rows[1]['id']
        with create_pipe_input() as pipe:
            pipe.send_text('\x1b[B\r')
            assert picker.application(input=pipe, output=DummyOutput()).run() == expected
        picker.search.text = 'visible-web'
        assert [row['id'] for row in picker.rows] == ['visible-web']
    finally:
        reader.close_reader()


def test_saved_history_skips_untouched_launches_and_keeps_user_work(science_home):
    from hermes_cli.gateway_session_store import GatewaySessionStore
    from hermes_state_runtime import admit_session_input, begin_runtime_epoch

    with SessionDB(science_home / 'state.db') as db:
        db.create_session('with-message', 'cli')
        db.append_message('with-message', 'user', 'A submitted message')
        db.create_session('named-empty', 'cli')
        db.set_session_title('named-empty', 'Saved for later')
        db.create_session('pinned-empty', 'cli')
        db.set_session_pinned('pinned-empty', True)
        db.create_session('durable-queue', 'cli')
        epoch = begin_runtime_epoch(db, instance_id='test-owner')
        admit_session_input(db, epoch=epoch, principal_id='test-user',
                            session_id='durable-queue', request_id='first-prompt',
                            payload={'text': 'A submitted prompt awaiting execution'})
        db.create_session('blank-cli-launch', 'cli')
        db.create_session('blank-web-launch', 'web')

    reader = GatewaySessionStore(connection=SimpleNamespace(final=False))
    try:
        expected = {'with-message', 'named-empty', 'pinned-empty', 'durable-queue'}
        picker = resume_picker.SessionPicker(SimpleNamespace(_session_db=reader))
        assert {row['id'] for row in picker.rows} == expected
        picker.search.text = 'blank-'
        assert picker.rows == []
        cli = ScientistCLI.__new__(ScientistCLI)
        cli._session_db = reader
        cli.session_id = 'with-message'
        assert {row['id'] for row in cli._list_recent_sessions()} == expected - {cli.session_id}
        assert views.latest(science_home) in expected
    finally:
        reader.close_reader()


def populate(home):
    db=SessionDB(home/'state.db')
    for n in range(65):
        sid=f'{home.name}-chat-{n}'
        db.create_session(sid,'cli',system_prompt='frozen-'+home.name)
        db.set_session_title(sid,f'Conversation {n}')
        db.append_message(sid,'user',content='retained user text')
    for n in range(205):
        sid=f'side-{home.name}-{n}'
        db.create_session(sid,'cli',model_config={'_side_from':'parent'})
        db.append_message(sid,'user',content='side only')
    db.create_session('current','cli');db.set_session_title('current','Current conversation')
    return db


def test_sci_picker_loads_more_searches_and_cancels_with_real_keys_across_a_b_a(science_home):
    homes=[science_home/'a',science_home/'b']
    for home in homes:
        home.mkdir()
        with populate(home):pass
    async def exercise(home):
        with profile_scope(home),SessionDB(home/'state.db') as db:
            cli=SimpleNamespace(_session_db=db,session_id='current')
            picker=resume_picker.SessionPicker(cli)
            assert len(picker.rows)==50 and picker.more
            assert all(not r['id'].startswith('side-') for r in picker.rows)
            picker.move(50)
            assert len(picker.rows)==66 and not picker.more and picker.selected==50
            assert 'current' in {row['id'] for row in picker.rows}
            labels=''.join(text for _,text in picker.fragments())
            assert 'messages' not in labels and f'{home.name}-chat-' not in labels
            assert 'Activity' in ''.join(text for _,text in picker.heading())
            expected=picker.rows[51]['id']
            with create_pipe_input() as pipe:
                app=picker.application(input=pipe,output=DummyOutput())
                pipe.send_text('\x1b[B\r')
                assert await asyncio.wait_for(app.run_async(),5)==expected
            picker.search.text=''
            with create_pipe_input() as pipe:
                app=picker.application(input=pipe,output=DummyOutput())
                pipe.send_text(home.name+'-chat-0\r')
                assert await asyncio.wait_for(app.run_async(),5)==home.name+'-chat-0'
            assert [r['id'] for r in picker.rows]==[home.name+'-chat-0']
            with create_pipe_input() as pipe:
                app=picker.application(input=pipe,output=DummyOutput())
                pipe.send_text('\x1b')
                assert await asyncio.wait_for(app.run_async(),5) is None
            picker.search.text='side-'+home.name
            assert picker.rows==[]
            assert cli.session_id=='current' and db.get_session(home.name+'-chat-0')['system_prompt']=='frozen-'+home.name
    for home in (homes[0],homes[1],homes[0]):asyncio.run(exercise(home))


def test_command_selection_uses_native_resume_and_rejects_pending_work_without_mutating_context(science_home,monkeypatch):
    messages=[];resumes=[];selections=[]
    monkeypatch.setattr(HermesCLI,'_handle_resume_command',lambda cli,command:resumes.append(command))
    cli=ScientistCLI.__new__(ScientistCLI);cli._session_db=object();cli.session_id='current'
    cli._app=SimpleNamespace(is_running=True);cli._console_print=messages.append;cli._agent_running=False
    cli.conversation_history=[{'role':'user','content':'unchanged'}];before=list(cli.conversation_history)
    cli._pending_input=Queue();cli._pending_input.put('unsent message')
    def selected(cli):selections.append(True);return 'chosen-id'
    monkeypatch.setattr(resume_picker,'choose_session',selected)
    ScientistCLI._handle_resume_command(cli,'/resume')
    assert not resumes and not selections and 'Queued messages belong' in messages[-1]
    assert cli._pending_input.get_nowait()=='unsent message'
    ScientistCLI._handle_resume_command(cli,'/resume')
    assert resumes==['/resume chosen-id'] and cli.conversation_history==before and cli.session_id=='current'
    def queued_during_selection(cli):
        cli._pending_input.put('arrived during picker')
        return 'must-not-switch'
    monkeypatch.setattr(resume_picker,'choose_session',queued_during_selection)
    ScientistCLI._handle_resume_command(cli,'/resume')
    assert len(resumes)==1 and cli._pending_input.get_nowait()=='arrived during picker'
    monkeypatch.setattr(resume_picker,'choose_session',lambda cli:None)
    ScientistCLI._handle_sessions_command(cli,'/sessions')
    assert len(resumes)==1 and 'cancelled' in messages[-1] and cli.conversation_history==before
    cli._side_controller=SimpleNamespace(running=True)
    ScientistCLI._handle_resume_command(cli,'/resume direct-id')
    assert len(resumes)==1 and 'Finish or explicitly cancel' in messages[-1]


def test_resume_switch_writes_transition_and_navigates_without_unbound_os(science_home, monkeypatch):
    import json
    import os
    from uuid import uuid4
    from science_layer import background_chats

    messages = []
    tid = uuid4().hex
    cli = ScientistCLI.__new__(ScientistCLI)
    cli.session_id = 'current'
    cli._sci_view = 'main'
    cli._sci_input = None
    cli._sci_transition_id = tid
    cli._sci_managed = False
    cli._agent_running = False
    cli._pending_input = Queue()
    cli._app = SimpleNamespace(is_running=True)
    cli._console_print = messages.append
    monkeypatch.setattr(cli, '_sci_prepare_resume', lambda target, home: True)
    monkeypatch.setenv('HERMES_HOME', str(science_home))

    assert cli._resume_target_override('target-session') is False
    assert cli._detach_on_exit is True
    handoff = science_home / f'sci-next-view-{tid}.json'
    assert handoff.is_file()
    payload = json.loads(handoff.read_text(encoding='utf-8'))
    assert payload['session'] == 'target-session' and payload['home'] == str(science_home.resolve())
    handoff.unlink()

    navigated = []
    monkeypatch.setattr(background_chats, 'request', lambda action, **kwargs: navigated.append((action, kwargs)))
    cli._sci_managed = True
    cli._background_viewer = 'viewer-1'
    assert cli._sci_leave_view(science_home, 'main', 'target-session') is True
    assert navigated == [('navigate', {
        'pid': os.getpid(),
        'viewer_id': 'viewer-1',
        'transition': {'home': str(science_home.resolve()), 'view': 'main', 'session': 'target-session', 'seed': '', 'move': None},
    })]

    other = science_home / 'other-profile'
    other.mkdir()
    monkeypatch.setenv('HERMES_HOME', str(other))
    cli._sci_managed = False
    assert cli._sci_leave_view(science_home, 'main', 'target-session') is True
    assert not handoff.exists()
    assert any('different profile' in m for m in messages)

