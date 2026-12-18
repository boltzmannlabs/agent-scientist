"""A video handoff freezes only reviewed evidence in the owning profile."""
import json
from types import SimpleNamespace

from plugins.boltzmann.host import profile_scope
from science_layer import explain_video


class UI:
    def __init__(self, *answers): self.answers=iter(answers); self.messages=[]
    def choose(self, title, choices):
        answer=next(self.answers)
        return answer(title,choices) if callable(answer) else answer
    def ask(self, *_args):return next(self.answers)
    def show(self, message):self.messages.append(message)


def test_reviewed_range_and_profile_round_trip_preserve_history(science_home, monkeypatch):
    rows=[{'id':1,'role':'user','content':'Unrelated old research'},
          {'id':2,'role':'assistant','content':'Unrelated finding'},
          {'id':3,'role':'user','content':'Generate candidate antibodies'},
          {'id':4,'role':'tool','tool_name':'boltzmann_status','content':'{"job_id":"fixture-job","output":"/tmp/fixture.pdb"}'},
          {'id':5,'role':'user','content':'Predict their solubility'},
          {'id':6,'role':'assistant','content':'Prediction results need verification against the output file.'}]
    monkeypatch.setattr(explain_video,'saved_history',lambda cli:rows)
    homes=[science_home/'a',science_home/'b']
    for h in homes:h.mkdir()
    original=json.dumps(rows)
    for h in [homes[0],homes[1],homes[0]]:
        with profile_scope(h):
            cli=SimpleNamespace(session_id='same-id',_agent_running=False,_pending_agent_seed=None)
            ui=UI(lambda _,c:c[0], '120 seconds',lambda _,c:c[1],lambda _,c:c[0],'Generate video')
            path=explain_video.run(cli,ui=ui)
            assert path.is_relative_to(h/'outputs/research-videos')
            bundle=json.loads(path.read_text())
            assert [r['message_id'] for r in bundle['evidence']]==[3,4,5,6]
            assert bundle['target_seconds']==120 and bundle['session_id']=='same-id'
            assert bundle['conclusion']=={'text':'Prediction results need verification against the output file.','origin':'session'}
            assert bundle['dashboard'] is False and 'not to show the dashboard' in cli._pending_agent_seed
            assert str(path) in cli._pending_agent_seed and 'Do not rerun scientific jobs' in cli._pending_agent_seed
            assert any('Generate candidate antibodies' in m for m in ui.messages)
    assert json.dumps(rows)==original
    assert not (science_home/'outputs').exists()


def test_cancellation_queues_nothing_and_manual_boundary_is_respected(science_home,monkeypatch):
    from science_layer.skill_add import Cancelled
    rows=[{'id':1,'role':'user','content':'First workflow'}, {'id':2,'role':'user','content':'Second workflow'}]
    monkeypatch.setattr(explain_video,'saved_history',lambda cli:rows)
    cli=SimpleNamespace(session_id='fixture',_agent_running=False,_pending_agent_seed=None)
    class CancelUI(UI):
        def choose(self,*args):raise Cancelled()
    assert explain_video.run(cli,ui=CancelUI()) is None
    assert cli._pending_agent_seed is None and not (science_home/'outputs').exists()
    ui=UI(lambda _,c:c[1],lambda _,c:c[1], '60 seconds',lambda _,c:c[1],lambda _,c:c[0],'Generate video')
    original=explain_video.run
    monkeypatch.setattr(explain_video, 'run', lambda instance, command: original(instance, command, ui=ui))
    from science_layer.cli import ScientistCLI
    from cli import HermesCLI
    native=ScientistCLI.__new__(ScientistCLI)
    native.__dict__.update(cli.__dict__)
    cli=native
    seed=HermesCLI._tui_run_slash_input(cli, '/explain_video')
    assert seed and 'evidence.json' in seed and cli._pending_agent_seed is None
    path=next((science_home/'outputs/research-videos').glob('*/evidence.json'))
    assert [r['message_id'] for r in json.loads(path.read_text())['evidence']]==[2]
    assert 'sci-explainer/2' in seed and 'script-protocol.md' in seed and ' film ' in seed
    assert 'case_study_manifest' not in seed


def test_viewer_reviews_own_session_before_receiving_generation_seed(science_home, monkeypatch):
    from gateway import session_detached, session_plugin_rpc, session_server_requests
    from tui_gateway.command_discovery import command_catalog

    assert '/explain_video' in dict(command_catalog()['pairs'])
    live = SimpleNamespace(event_stream=object(), route='fixture-route')
    rows = [{'role': 'user', 'id': 1, 'content': 'Explain this numerical result'}]

    def history(session_id):
        assert session_id == 'fixture'
        return [], rows

    runner = SimpleNamespace(_is_session_running=lambda key: False)
    authority = SimpleNamespace(sessions={'fixture': live}, runner=runner,
                                db=SimpleNamespace(get_resume_conversations=history))
    ref = SimpleNamespace(session_id='fixture')
    monkeypatch.setattr(session_detached, 'running_key', lambda *_args: 'fixture-route')
    monkeypatch.setattr(session_plugin_rpc, 'plugin_rpc_invocation',
                        lambda: (SimpleNamespace(authority=authority), ref, None))
    confirm = False

    def answer(stream, session_id, method, payload, **_):
        assert stream is live.event_stream and session_id == 'fixture' and method == 'clarify'
        question = payload['questions'][0]
        if 'Generate video' in question['choices']:
            assert 'Explain this numerical result' in question['question']
            value = 'Generate video' if confirm else 'Cancel'
        else:
            value = question['choices'][0]
        return {'answers': {'video': value}, 'outcome': 'submitted'}

    monkeypatch.setattr(session_server_requests, 'ask_viewer_result', answer)
    assert explain_video.review_from_viewer({}, session_id='fixture')['seed'] is None
    assert not (science_home / 'outputs').exists()
    confirm = True
    result = explain_video.review_from_viewer({'direction': 'Focus on the result'}, session_id='fixture')
    bundle = next((science_home / 'outputs/research-videos').glob('*/evidence.json'))
    assert str(bundle) in result['seed']
    assert json.loads(bundle.read_text())['request'] == 'Focus on the result'
    assert json.loads(bundle.read_text())['dashboard'] is True and 'chose to show the dashboard' in result['seed']


def test_the_conclusion_comes_from_the_session_or_the_user_and_is_never_invented(science_home, monkeypatch):
    rows=[{'id':1,'role':'user','content':'Design binders for the target'},
          {'id':2,'role':'assistant','content':'## Results\nScore 0.88.\n\n## Conclusion\nThe lead binder is predicted to bind, but binding is unmeasured.\nLet me know if you want more.'},
          {'id':3,'role':'assistant','content':'Would you like me to continue?'}]
    propose=explain_video.proposed_conclusion
    assert propose([rows[1]])=='The lead binder is predicted to bind, but binding is unmeasured.'   # under its heading
    assert propose([{'role':'assistant','text':'Scores differ. Overall, the two candidates differ by a wide margin.'}])=='Overall, the two candidates differ by a wide margin.'
    assert propose([{'role':'assistant','text':'The run finished early. Prediction results need verification against the output file.'}])=='Prediction results need verification against the output file.'
    assert propose([rows[2]]) is None and propose([rows[0]]) is None and propose([]) is None   # an offer is not a conclusion
    closing='The lead binder is predicted to bind, but binding is unmeasured.'
    monkeypatch.setattr(explain_video,'saved_history',lambda cli:rows[:2])
    with profile_scope(science_home):
        def make(answers, history=None):
            if history is not None:
                monkeypatch.setattr(explain_video,'saved_history',lambda cli:history)
            cli=SimpleNamespace(session_id='c',_agent_running=False,_pending_agent_seed=None)
            ui=UI(lambda _,c:c[0], '30 seconds', lambda _,c:c[1], *answers)
            return cli, explain_video.run(cli,ui=ui)
        cli,path=make([lambda _,c:c[0],'Generate video'])                        # the session's own
        assert json.loads(path.read_text())['conclusion']=={'text':closing,'origin':'session'}
        assert f'in exactly these words: "{closing}"' in cli._pending_agent_seed and 'contradict it' in cli._pending_agent_seed
        cli,path=make([lambda _,c:c[2],'Generate video'])                        # skip keeps it
        assert json.loads(path.read_text())['conclusion']=={'text':closing,'origin':'session'}
        cli,path=make([lambda _,c:c[1],"  The user's   own\nconclusion. ",'Generate video'])   # typed by the user
        assert json.loads(path.read_text())['conclusion']=={'text':"The user's own conclusion.",'origin':'user'}
        assert 'in exactly these words: "The user\'s own conclusion."' in cli._pending_agent_seed
        cli,path=make([lambda _,c:c[0],'Generate video'], history=[rows[0], rows[2]])   # nothing to propose
        assert json.loads(path.read_text())['conclusion']=={'text':None,'origin':'agent'}
        assert 'State the conclusion in story.conclusion' in cli._pending_agent_seed
    cli=SimpleNamespace(session_id='c',_agent_running=False,_pending_agent_seed=None)
    ui=UI(lambda _,c:c[0],'30 seconds',lambda _,c:c[1],'Write my own conclusion','   ','Generate video')
    assert explain_video.run(cli,ui=ui) is None and cli._pending_agent_seed is None            # an empty conclusion is refused


def test_tui_gateway_dispatches_plugin_video_review(science_home, monkeypatch):
    from contextlib import nullcontext
    from gateway import session_plugin_rpc
    from hermes_cli import plugin_rpc
    from tui_gateway import server as tui_server
    from tui_gateway import server_requests as tui_requests

    rows = [{'role': 'user', 'id': 1, 'content': 'Explain this numerical result'}]
    db = SimpleNamespace(get_resume_conversations=lambda sid: ([], rows) if sid == 'durable-key' else ([], []))
    session = {'session_key': 'durable-key', 'history': [], 'running': False, 'profile_home': str(science_home)}
    monkeypatch.setattr(session_plugin_rpc, 'plugin_rpc_invocation', lambda: None)
    monkeypatch.setattr(tui_server, '_session_profile_runtime_scope', lambda _s: nullcontext())
    monkeypatch.setattr(tui_server, '_session_db', lambda _s: nullcontext(db))
    monkeypatch.setitem(tui_server._sessions, 'tui-live', session)
    monkeypatch.setattr(
        plugin_rpc,
        'plugin_rpc_handler',
        lambda method: explain_video.review_from_viewer if method == 'plugin.boltzmann.video.review' else None,
    )

    def answer(method, sid, payload, **_):
        assert method == 'clarify' and sid == 'tui-live'
        question = payload['questions'][0]
        value = 'Generate video' if 'Generate video' in question['choices'] else question['choices'][0]
        return {'answers': {'video': value}, 'outcome': 'submitted'}

    monkeypatch.setattr(tui_requests, 'send', answer)

    submitted = []

    class ImmediatePool:
        def submit(self, fn):
            submitted.append(fn)
            fn()
            return SimpleNamespace(add_done_callback=lambda cb: cb(None))

    written = []
    monkeypatch.setattr(tui_server, '_pool', ImmediatePool())
    response = tui_server.dispatch(
        {'jsonrpc': '2.0', 'id': 7, 'method': 'plugin.boltzmann.video.review',
         'params': {'session_id': 'tui-live', 'direction': 'Highlight kinetics'}},
        transport=SimpleNamespace(write=written.append, close=lambda: None),
    )
    assert response is None and len(submitted) == 1 and len(written) == 1
    result = written[0]['result']
    bundle = next((science_home / 'outputs/research-videos').glob('*/evidence.json'))
    assert str(bundle) in result['seed']
    assert json.loads(bundle.read_text())['request'] == 'Highlight kinetics'
    assert json.loads(bundle.read_text())['dashboard'] is True

    missing = tui_server.handle_request(
        {'jsonrpc': '2.0', 'id': 8, 'method': 'plugin.boltzmann.nonexistent', 'params': {'session_id': 'tui-live'}},
    )
    assert missing['error']['code'] == -32601
