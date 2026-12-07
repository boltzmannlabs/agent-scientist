"""Run inspection keeps native choices, owning-profile records and conversation snapshots."""
from copy import deepcopy
import json
from types import SimpleNamespace

from prompt_toolkit.application import create_app_session
from prompt_toolkit.data_structures import Size
from prompt_toolkit.output import DummyOutput
from rich.cells import cell_len

from plugins.boltzmann.host import profile_scope
from plugins.boltzmann.specialists import runtime
from science_layer.specialist_commands import dispatch


def receipt(home, index, status='completed', *, nested=True):
    entry = {'status': status, 'exit_reason': 'completed' if status == 'completed' else 'error',
             'summary': f'Exact report from {home.name}: [red]literal output[/red]\nEND OF REPORT',
             'duration_seconds': 125, 'live_transcript': str(home/'cache/worker.log')}
    if index == 0:
        entry.update(status='failed', task_outcome='incomplete', error='Required evidence missing',
                     failure_reason='missing_evidence')
    row = {'run_id': f'sa-0-{index:08x}', 'specialist': 'reviewer-'+home.name,
           'goal': f'Only {home.name}: reviewed task {index}', 'status': entry['status'],
           'started_at': 1793770787+index, 'finished_at': 1793770912+index,
           'model': 'fixture-model', 'provider': 'fixture-provider', 'assignment_id': 'fixture-assignment',
           'result': {'results': [entry], 'report_artifacts': [str(home/'report.md')]} if nested else entry}
    runtime._receipt(row)
    return row


def files(home):
    return {str(p.relative_to(home)): p.read_bytes() for p in home.rglob('*') if p.is_file()}


def terminal(width=120, *, interactive=False):
    output = DummyOutput()
    output.get_size = lambda: Size(rows=24, columns=width)
    return SimpleNamespace(_app=SimpleNamespace(is_running=interactive, output=output),
        _agent_running=False, _clarify_freetext=False, compact=False,
        agent=SimpleNamespace(system_prompt='frozen-prefix', tools=[{'name': 'existing'}]),
        conversation_history=[{'role': 'user', 'content': 'Keep my context'}])


def test_history_and_status_are_readable_read_only_and_scoped_a_b_a(science_home, monkeypatch):
    from tools import delegate_tool_registry
    monkeypatch.setattr(delegate_tool_registry, 'list_active_subagents', lambda: [])
    homes = [science_home/name for name in ('a', 'b')]
    for home, count in zip(homes, (12, 1)):
        home.mkdir()
        with profile_scope(home):
            for index in range(count):
                receipt(home, index, nested=index != 1)
            # This is the native wrapper's durable running receipt, not only
            # the older queued format. A missing worker must remain unresolved.
            for index in (count, count+1):
                runtime._receipt({'run_id': f'sa-0-{index:08x}', 'specialist': 'live-'+home.name,
                    'goal': 'Inspect approved fixture', 'status': 'running', 'started_at': 1793771787+index})
    class UI:
        def __init__(self): self.messages=[]
        def show(self, value): self.messages.append(value)
    for home, count in ((homes[0], 12), (homes[1], 1), (homes[0], 12)):
        with profile_scope(home):
            before=files(home)
            cli=terminal(); baseline=deepcopy((vars(cli.agent), cli.conversation_history))
            calls=[]
            def call(method, **params):
                calls.append((method, params))
                assert method == 'subagent.list' and params['session_id'] == 'owning-conversation'
                return {'subagents': [{'subagent_id': f'sa-0-{count:08x}', 'last_tool': 'read_file',
                    'tool_count': 3, 'status': 'running'}]}
            cli._session_db=SimpleNamespace(call=call); cli.session_id='owning-conversation'
            def show(command):
                ui=UI(); assert dispatch(cli, command, ui=ui)
                return '\n'.join(ui.messages)
            history=show('/subagent history')
            assert f'Specialist runs: {count+2}' in history and 'Subagent history' in history
            assert '"run_id"' not in history and 'worker.log' not in history
            assert ('Page 1/2' if count == 12 else 'Page 1/1') in history
            if count == 12:
                assert sum(f'sa-0-{i:08x}' in history for i in range(count+2)) == 10
                assert 'Showing 11–14' in show('/subagent history 2')
            for width in (40, 80, 142):
                cli._app.output.get_size=lambda: Size(rows=24, columns=width)
                detail=show('/subagent status sa-0-00000000')
                for label in ('Execution status', 'Task outcome', 'Result', 'Error', 'Transcript'):
                    assert label in detail
                plain=' '.join(line.strip('│ ') for line in detail.splitlines())
                assert 'END OF REPORT' in plain and '[red]literal output[/red]' in plain
                assert 'fixture-model' in detail and 'fixture-provider' in detail and '2m 05s' in detail
                assert '"results"' not in detail
                assert all(cell_len(line) <= width for line in detail.splitlines())
                overview=show('/subagent status')
                assert 'Unknown' in overview and 'Running' in overview
                if count == 1:
                    assert 'incomplete' in overview
                assert all(cell_len(line) <= width for line in overview.splitlines())
            cli._app.output.get_size=lambda: Size(rows=24, columns=120)
            live=show(f'/subagent status sa-0-{count:08x}')
            assert 'Current progress' in live and 'read_file' in live and 'Tool calls: 3' in live
            unresolved=show(f'/subagent status sa-0-{count+1:08x}')
            assert 'not proof a remote job stopped' in ' '.join(line.strip('│ ') for line in unresolved.splitlines())
            raw=json.loads(show('/subagent status sa-0-00000000 --json'))
            assert raw['result']['results'][0]['summary'].endswith('END OF REPORT')
            assert 'Specify a run ID' in show('/subagent status --json')
            assert 'Usage:' in show('/subagent history 1 unexpected')
            assert 'Page must be at least 1' in show('/subagent history 0')
            assert 'Usage:' in show('/subagent history invalid')
            assert 'Run not found in this profile' in show('/subagent status missing')
            def unavailable(*args, **kwargs):
                raise ValueError('Controlled runtime unavailable')
            cli._session_db.call=unavailable
            fallback=show(f'/subagent status sa-0-{count:08x}')
            assert 'Live progress is unavailable' in fallback and 'unknown' in fallback
            assert calls and files(home) == before
            assert baseline == (vars(cli.agent), cli.conversation_history)
    empty=science_home/'empty'; empty.mkdir()
    with profile_scope(empty):
        ui=UI();dispatch(terminal(40), '/subagent history', ui=ui)
        assert 'No saved subagent runs' in '\n'.join(ui.messages)


def test_browser_pages_search_refresh_and_native_table_keep_selection_and_cache(science_home, monkeypatch):
    from science_layer.pickers import PickerMixin
    from tools import delegate_tool_registry
    monkeypatch.setattr(delegate_tool_registry, 'list_active_subagents', lambda: [])
    homes=[science_home/name for name in ('a', 'b')]
    for home in homes:
        home.mkdir()
        with profile_scope(home):
            for index in range(12): receipt(home, index)
    def select(run_id):
        return lambda q: next(c for c in q['choices'] if c.startswith(run_id+' ·'))
    for home in (homes[0], homes[1], homes[0]):
        with profile_scope(home):
            steps=['Next page', select('sa-0-00000001'), 'Back to history', 'Previous page',
                   'Search', 'incomplete', select('sa-0-00000000'), 'Complete saved record (JSON)',
                   'Back to history', 'Clear search', 'Refresh', 'Close']
            cli=terminal(interactive=True); baseline=deepcopy((vars(cli.agent), cli.conversation_history))
            messages=[]; questions=[]; pending=list(steps)
            monkeypatch.setattr('cli._cprint', messages.append)
            def answer(batch):
                q,=batch;questions.append(q)
                step=pending.pop(0)
                choice=step(q) if callable(step) else step
                if step is None: return {'outcome': 'cancelled', 'answers': {}}
                if q['choices']: assert choice in q['choices']
                if 'table' in q:
                    original=deepcopy(q)
                    cli._clarify_state={'questions': [q], 'choices': q['choices'], 'answers': {},
                        'selected': q['choices'].index(choice), 'active': 0, 'allow_other': False}
                    for width in (40, 80, 142):
                        cli._app.output.get_size=lambda: Size(rows=24, columns=width)
                        with create_app_session(output=cli._app.output):
                            fragments=PickerMixin._get_clarify_display_fragments(cli)
                        rendered=''.join(text for _,text in fragments)
                        assert 'Subagent history' in rendered or 'Subagent status' in rendered
                        assert 'needs your input' not in rendered and 'Esc close' in rendered
                        assert all(cell_len(line) <= width for line in rendered.splitlines())
                        assert len(rendered.splitlines()) <= 18
                        if width == 142:
                            assert 'Run ID' in rendered and 'Specialist / Task' in rendered
                            assert 'Started / Duration' in rendered
                        if choice in q['table']['rows']:
                            assert choice.split(' ·')[0] in rendered
                            assert any(style == 'class:clarify-selected' for style, _ in fragments)
                        assert q == original and cli._clarify_state['answers'] == {}
                return {'outcome': 'submitted', 'answers': {q['qid']: choice}}
            cli._clarify_callback=answer
            before=files(home)
            dispatch(cli, '/subagent history')
            assert not pending and len(questions) == len(steps)
            assert len(messages) == 3
            assert 'sa-0-00000001' in messages[0] and 'sa-0-00000000' in messages[1]
            assert json.loads(messages[2])['result']['results'][0]['summary'].startswith('Exact report from '+home.name)
            headings=[q['question'] for q in questions if q.get('table')]
            assert 'Page 2/2' in headings[1] and 'Page 2/2' in headings[2]
            assert any('1 matches' in q and 'Search: incomplete' in q for q in headings)
            assert baseline == (vars(cli.agent), cli.conversation_history) and before == files(home)
            # Esc closes inspection quietly; a running model keeps a static
            # snapshot rather than allowing a second modal to claim its input.
            for command in ('/subagent history', '/subagent status'):
                pending[:]=[None]; messages.clear(); dispatch(cli, command)
                assert not pending and not messages
            cli._agent_running=True
            dispatch(cli, '/subagent history')
            assert not pending and 'current model turn finishes' in messages[-1]
            cli._agent_running=False
            cli._app.is_running=False
            dispatch(cli, '/subagent history 2')
            assert 'Page 2/2' in messages[-1]
            assert files(home) == before
