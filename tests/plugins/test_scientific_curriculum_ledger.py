"""Curriculum ledger contract tests: goal creation, adaptive subgoal loop, gates, steers, and states."""
import json
from datetime import datetime
from pathlib import Path

import pytest

from science_layer import curriculum_ledger as ledger


def proposal(**changes):
    base = {
        'title': 'Generate baseline peptide scaffolds',
        'objective': 'Sample 12 diverse linear peptide sequences (12-20 aa).',
        'criterion': 'At least 10 valid sequences with physicochemical properties.',
        'why': 'Creates an initial candidate pool before optimizing anticancer selectivity.',
    }
    return {**base, **changes}


def artifact_file(home: Path, name: str = 'candidates.csv', text: str = 'id,score\nP1,0.9\n') -> str:
    path = home / name
    path.write_text(text, encoding='utf-8')
    return str(path)


def test_goal_validation_and_run_creation(science_home):
    assert ledger.goal_problems({'goal': '', 'budget': {'subgoals': 0, 'consecutive_failures': 99}, 'jobs': 'nope'}) == [
        'the goal is required',
        'the budget needs a whole number of subgoals between 1 and 50',
        'the budget needs a whole number of consecutive failures between 1 and 20',
        'jobs must be "ask" (confirm every job with the user) or "budget" (jobs inside the budget are approved)',
    ]
    with pytest.raises(ValueError, match='the goal is required'):
        ledger.create_run('   ', home=science_home)
    assert not (science_home / 'outputs').exists()

    run = ledger.create_run('Design peptides with anticancer activity', session_id='s1', home=science_home)
    assert run.parent == science_home / 'outputs/curriculum'
    assert (run.stat().st_mode & 0o777) == 0o700
    assert (run / 'inbox').is_dir() and (run / 'artifacts').is_dir()
    for name in ledger.RUN_FILES:
        assert (run / name).is_file(), name
    snap = ledger.snapshot(run)
    assert snap['state'] == 'running'
    assert snap['goal']['budget'] == {'subgoals': 6, 'consecutive_failures': 3}
    assert snap['goal']['jobs'] == 'ask'
    assert snap['goal']['session_id'] == 's1'
    assert not snap['goal_accomplished']


def test_same_second_runs_keep_monotonic_order(science_home, monkeypatch):
    stamp = datetime(2026, 12, 14, 10, 0, 0).astimezone()
    real = ledger.new_run_id
    monkeypatch.setattr(ledger, 'new_run_id', lambda now=None: real(stamp))
    first = ledger.create_run('First goal', home=science_home)
    second = ledger.create_run('Second goal', home=science_home)
    assert first.name[:15] == second.name[:15] and first.name < second.name
    assert ledger.list_runs(science_home) == [first, second]
    assert ledger.find_run('latest', home=science_home) == second
    with pytest.raises(ValueError, match='matches several runs'):
        ledger.find_run(first.name[:15], home=science_home)


def test_subgoal_loop_gates_and_accomplishment(science_home):
    run = ledger.create_run('Design D2 dopamine receptor binders', home=science_home)
    ledger.propose(run, proposal(), home=science_home)
    with pytest.raises(ValueError, match='S01 is still open'):
        ledger.propose(run, proposal(title='Second'), home=science_home)

    art1 = artifact_file(run / 'artifacts', 's01.csv')
    ledger.complete(run, 'S01', {'summary': 'Generated 12 initial scaffolds.', 'artifacts': [{'path': art1}]},
                    home=science_home)
    with pytest.raises(ValueError, match='S01 has no judgment yet'):
        ledger.propose(run, proposal(title='Second'), home=science_home)
    with pytest.raises(ValueError, match='next_direction'):
        ledger.judge(run, 'S01', {'verdict': 'passed', 'rationale': 'Good pool.'}, home=science_home)

    res1 = ledger.judge(run, 'S01', {
        'verdict': 'passed',
        'rationale': '10 valid scaffolds generated.',
        'winners': [{'candidate': 'P1', 'reason': 'Strong amphipathic motif', 'artifact': art1}],
        'rejected': [{'candidate': 'P9', 'reason': 'Low net charge'}],
        'next_direction': 'Optimize around P1',
    }, home=science_home)
    assert res1['verdict'] == 'passed' and res1['state'] == 'running' and not res1['goal_accomplished']

    ledger.propose(run, proposal(title='Optimize P1 analogs'), home=science_home)
    snap = ledger.snapshot(run)
    assert snap['subgoals'][-1]['builds_on'] == 'S01'
    art2 = artifact_file(run / 'artifacts', 's02.csv')
    ledger.complete(run, 'S02', {'summary': 'Top analog passes selectivity checks.', 'artifacts': [{'path': art2}]},
                    home=science_home)
    res2 = ledger.judge(run, 'S02', {
        'verdict': 'accomplished',
        'rationale': 'Lead candidate meets all criteria with verified files.',
        'winners': [{'candidate': 'P1-opt', 'reason': 'Best score and selectivity', 'artifact': art2}],
    }, home=science_home)
    assert res2['state'] == 'accomplished' and res2['goal_accomplished'] is True
    assert ledger.snapshot(run)['latest_winners'][0]['candidate'] == 'P1-opt'


def test_private_files_symlinks_and_accomplished_without_artifacts_are_rejected(science_home):
    run = ledger.create_run('Find selective enzyme mutations', home=science_home)
    ledger.propose(run, proposal(), home=science_home)

    private = science_home / '.env'
    private.write_text('API_KEY=secret', encoding='utf-8')
    link = science_home / 'safe-looking.csv'
    link.symlink_to(private)

    with pytest.raises(ValueError, match='private file'):
        ledger.complete(run, 'S01', {'summary': 'Done', 'artifacts': [{'path': str(private)}]}, home=science_home)
    with pytest.raises(ValueError, match='private file'):
        ledger.complete(run, 'S01', {'summary': 'Done', 'artifacts': [{'path': str(link)}]}, home=science_home)
    with pytest.raises(ValueError, match='at least one verified artifact'):
        ledger.complete(run, 'S01', {'summary': 'Done', 'artifacts': []}, home=science_home)

    # Inconclusive subgoals cannot be judged passed or accomplished, and accomplished needs recorded artifacts.
    ledger.complete(run, 'S01', {'outcome': 'inconclusive', 'blocker': 'Missing tool key', 'artifacts': []},
                    home=science_home)
    with pytest.raises(ValueError, match='can only be judged "failed" or "stop_blocked"'):
        ledger.judge(run, 'S01', {'verdict': 'accomplished', 'rationale': 'Fake win'}, home=science_home)
    with pytest.raises(ValueError, match='can only be judged "failed" or "stop_blocked"'):
        ledger.judge(run, 'S01', {'verdict': 'passed', 'rationale': 'Fake pass', 'next_direction': 'Go'},
                     home=science_home)
    ledger.judge(run, 'S01', {'verdict': 'failed', 'rationale': 'Blocked by missing key'}, home=science_home)

    # Even with a normally completed subgoal, judging accomplished without artifacts in evidence fails.
    ledger.propose(run, proposal(title='Retry'), home=science_home)
    art = artifact_file(run / 'artifacts', 'ok.csv')
    ledger.complete(run, 'S02', {'summary': 'Ran check.', 'artifacts': [{'path': art}]}, home=science_home)
    with pytest.raises(ValueError, match='private file'):
        ledger.judge(run, 'S02', {
            'verdict': 'accomplished',
            'rationale': 'Done',
            'winners': [{'candidate': 'X', 'reason': 'Good', 'artifact': str(link)}],
        }, home=science_home)


def test_cannot_accomplish_without_recorded_artifacts_and_gate_stops(science_home):
    # Direct check: _validate_judgment refuses accomplished when snap['evidence'] is empty.
    fake_snap = {
        'subgoals': [{'id': 'S01', 'state': 'completed'}],
        'evidence': [],
        'counts': {'budget_left': 5},
    }
    problems, _, _ = ledger._validate_judgment(fake_snap, 'S01', {'verdict': 'accomplished', 'rationale': 'Done'})
    assert any('without at least one recorded artifact' in p for p in problems)

    run = ledger.create_run('Test stop rules', budget={'subgoals': 3, 'consecutive_failures': 2}, home=science_home)
    ledger.propose(run, proposal(), home=science_home)
    art = artifact_file(run / 'artifacts', 'a.csv')
    ledger.complete(run, 'S01', {'summary': 'Attempt 1', 'artifacts': [{'path': art}]}, home=science_home)
    ledger.judge(run, 'S01', {'verdict': 'failed', 'rationale': 'Low quality'}, home=science_home)
    assert ledger.snapshot(run)['counts']['consecutive_failures'] == 1

    ledger.propose(run, proposal(title='Attempt 2'), home=science_home)
    ledger.complete(run, 'S02', {'summary': 'Attempt 2', 'artifacts': [{'path': art}]}, home=science_home)
    res2 = ledger.judge(run, 'S02', {'verdict': 'failed', 'rationale': 'Still failed'}, home=science_home)
    assert res2['forced'] == 'stop_failures' and res2['state'] == 'stopped'

    # Reopen via steer, extend failures, and verify budget exhaustion closes as exhausted.
    ledger.request_steer(run, 'Raise consecutive failures and finish budget', home=science_home)
    ledger.apply_steer(run, {
        'steer': 'ST01',
        'summary': 'Allow up to 5 consecutive failures.',
        'changes': {'budget': {'subgoals': 3, 'consecutive_failures': 5}},
    }, home=science_home)
    ledger.propose(run, proposal(title='Attempt 3'), home=science_home)
    ledger.complete(run, 'S03', {'summary': 'Attempt 3', 'artifacts': [{'path': art}]}, home=science_home)
    res3 = ledger.judge(run, 'S03', {'verdict': 'partial', 'rationale': 'Partial progress'}, home=science_home)
    assert res3['forced'] == 'stop_exhausted' and res3['state'] == 'exhausted'


def test_steer_amends_goal_resets_accomplished_and_state_transitions(science_home):
    run = ledger.create_run('Original goal', home=science_home)
    ledger.propose(run, proposal(), home=science_home)
    with pytest.raises(ValueError, match='is open: complete it as inconclusive'):
        ledger.block(run, 'No credits', home=science_home)

    art = artifact_file(run / 'artifacts', 'out.csv')
    ledger.complete(run, 'S01', {'summary': 'Done', 'artifacts': [{'path': art}]}, home=science_home)
    ledger.judge(run, 'S01', {'verdict': 'accomplished', 'rationale': 'Goal met'}, home=science_home)
    assert ledger.snapshot(run)['goal_accomplished'] is True

    # Steer reopens an accomplished run and changing goal resets goal_accomplished.
    ledger.request_steer(run, 'Expand goal to test oral stability too', home=science_home)
    snap = ledger.snapshot(run)
    assert snap['state'] == 'running' and snap['pending_steers'] == ['ST01']

    with pytest.raises(ValueError, match='cannot be amended'):
        ledger.apply_steer(run, {'steer': 'ST01', 'summary': 'bad', 'changes': {'run_id': 'x'}}, home=science_home)

    ledger.apply_steer(run, {
        'steer': 'ST01',
        'summary': 'Updated goal for oral stability.',
        'changes': {'goal': 'Original goal plus oral stability', 'jobs': 'budget'},
    }, home=science_home)
    snap = ledger.snapshot(run)
    assert snap['goal_accomplished'] is False
    assert snap['goal']['version'] == 2 and snap['goal']['jobs'] == 'budget'
    assert json.loads((run / 'goal.json').read_text())['goal'] == 'Original goal plus oral stability'
    with pytest.raises(ValueError, match='already applied'):
        ledger.apply_steer(run, {'steer': 'ST01', 'summary': 'again'}, home=science_home)

    # Pause, resume, interruption resume (idempotent on running), and stop.
    ledger.change_state(run, 'pause', 'break', home=science_home)
    with pytest.raises(ValueError, match='the run is paused'):
        ledger.propose(run, proposal(title='Paused'), home=science_home)
    ledger.change_state(run, 'resume', 'back', home=science_home)
    before = (run / 'ledger.jsonl').read_text(encoding='utf-8')
    ledger.change_state(run, 'resume', home=science_home)
    assert (run / 'ledger.jsonl').read_text(encoding='utf-8') == before
    ledger.change_state(run, 'stop', 'finished', home=science_home)
    assert ledger.snapshot(run)['state'] == 'stopped'
