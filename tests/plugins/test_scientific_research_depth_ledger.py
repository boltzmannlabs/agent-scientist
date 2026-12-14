"""A research-depth run is a contract and a ledger that code checks: the baseline comes first, every
result carries evidence the gate can read back, hit or miss is judged against the charter, and the
run stops by itself when a stop condition is met."""
import json
import re
from pathlib import Path

import pytest

from science_layer import research_depth_backend as backend
from science_layer import research_depth_ledger as ledger
from science_layer import research_depth_report as report

HEADINGS = ('What is now known', 'Counterevidence and misses', 'Where the edge is', 'What blocks the next layer', 'Next step')


def charter(**changes):
    base = {'question': 'Can a designed antibody beat the interface confidence of 0.88 against PD-L1?',
            'edge': {'strongest_known': 'H05L05, interface confidence 0.88',
                     'not_shown_yet': 'Whether a second round built on its interface residues scores higher'},
            'baseline': {'metric': 'ipSAE', 'value': 0.88, 'source': 'ipsae_H05L05.csv'},
            'target': {'metric': 'ipSAE', 'operator': '>=', 'value': 0.92},
            'evidence_required': ['score file from the prediction job'],
            'allowed': {'tools': [], 'jobs': 'ask'},
            'budget': {'experiments': 4, 'consecutive_misses': 3},
            'evidence_kind': 'computational'}
    return {**base, **changes}


def scores(home, name='scores.csv', candidate='H07L07', value=0.913):
    path = home / name
    path.write_text(f'candidate,ipsae\n{candidate},{value}\n', encoding='utf-8')
    return str(path)


def plan(**changes):
    return {'hypothesis': 'Seeding on the interface residues raises the score.',
            'method': 'Design ten candidates seeded with the interface, then predict each complex.',
            'serves': 'It tests whether the interface residues carry the score.', 'builds_on': 'baseline', **changes}


def started(home, **changes):
    """A run whose baseline is stated, ready for its first experiment."""
    run = ledger.create_run(charter(**changes), home=home)
    ledger.baseline(run, {'known': 'H05L05 reaches an interface confidence of 0.88.'}, home=home)
    return run


def measured(home, run, value, candidate='H07L07', name=None, unit='ipSAE'):
    name = name or f'{candidate}-{value}.csv'
    return {'value': value, 'unit': unit, 'learned': f'The best score is now {value}.',
            'evidence': [{'path': scores(home, name, candidate, value), 'locator': f'csv:candidate={candidate}:ipsae'}]}


def test_a_charter_is_checked_before_any_run_exists(science_home):
    assert ledger.charter_problems({}) == [
        'the question is required', 'the edge needs the strongest known result', 'the edge needs what nobody has shown yet',
        'the target needs a metric, an operator and a value, or a checklist',
        'name at least one kind of evidence every result must carry',
        'the budget needs a whole number of experiments between 1 and 200',
        'the budget needs a whole number of consecutive misses between 1 and 50',
        'allowed.jobs must be "ask" (confirm every job with the user) or "budget" (jobs inside the budget are approved)',
        'evidence_kind must be "computational" or "experimental"']
    assert ledger.charter_problems(charter()) == []
    wrong = charter(target={'metric': 'ipSAE', 'operator': '<', 'value': 0.5})
    assert 'the baseline and the target must use the same metric' not in ledger.charter_problems(wrong)
    wrong['baseline']['metric'] = 'DDG'
    assert 'the baseline and the target must use the same metric' in ledger.charter_problems(wrong)
    with pytest.raises(ValueError, match='the question is required'):
        ledger.create_run({'question': ''}, home=science_home)
    assert not (science_home / 'outputs').exists()


def test_the_run_opens_with_its_charter_and_waits_for_the_baseline(science_home):
    run = ledger.create_run({**charter(), 'session_id': 's1'}, home=science_home)
    assert run.parent == science_home / 'outputs/research-depth' and (run.stat().st_mode & 0o777) == 0o700
    for name in ledger.RUN_FILES:
        assert (run / name).is_file(), name
    snap = ledger.snapshot(run)
    assert snap['state'] == 'running' and snap['run_id'] == run.name and snap['charter']['session_id'] == 's1'
    assert snap['charter']['version'] == 1 and snap['next'].startswith('state the baseline')
    assert snap['counts'] == {'started': 0, 'finished': 0, 'open': 0, 'hits': 0, 'misses': 0, 'inconclusive': 0,
                              'learned': 0, 'consecutive_misses': 0, 'budget': 4, 'budget_left': 4}
    with pytest.raises(ValueError, match='state the baseline in plain words'):
        ledger.begin(run, plan(), home=science_home)
    with pytest.raises(ValueError, match='say what is known'):
        ledger.baseline(run, {'known': ' '}, home=science_home)
    with pytest.raises(ValueError, match='baseline source: evidence file not found'):
        ledger.baseline(run, {'known': 'Known.', 'sources': [str(science_home / 'nope.csv')]}, home=science_home)
    snap = ledger.baseline(run, {'known': 'H05L05 scores 0.88.'}, home=science_home)
    assert snap['baseline']['stated']['known'] == 'H05L05 scores 0.88.' and snap['next'].startswith('begin the next')
    events = [json.loads(line)['event'] for line in (run / 'ledger.jsonl').read_text().splitlines()]
    assert events == ['run.created', 'state', 'baseline.stated']
    with pytest.raises(ValueError, match='is not a research-depth run'):
        ledger.snapshot(science_home)


def test_an_experiment_needs_evidence_the_gate_can_read_back(science_home):
    run = started(science_home)
    with pytest.raises(ValueError) as refused:
        ledger.begin(run, {'hypothesis': 'x', 'method': 'y'}, home=science_home)
    assert 'how this experiment sharpens the question is required' in str(refused.value)
    with pytest.raises(ValueError, match='builds_on'):
        ledger.begin(run, plan(builds_on='E09'), home=science_home)
    snap = ledger.begin(run, plan(), home=science_home)
    assert snap['open'] == 'E01' and snap['counts']['budget_left'] == 3 and snap['chain'] is None
    with pytest.raises(ValueError, match='still open'):
        ledger.begin(run, plan(), home=science_home)
    good = scores(science_home)
    entry = {'path': good, 'locator': 'csv:candidate=H07L07:ipsae'}
    with pytest.raises(ValueError, match='not read back'):
        ledger.finish(run, 'E01', {'value': 0.913, 'evidence': [{'path': good}], 'learned': 'x'}, home=science_home)
    with pytest.raises(ValueError, match='evidence file not found'):
        ledger.finish(run, 'E01', {'value': 1.0, 'evidence': [{'path': str(science_home / 'missing.csv')}], 'learned': 'x'},
                      home=science_home)
    with pytest.raises(ValueError, match='could not be read'):
        ledger.finish(run, 'E01', {'value': 1.0, 'evidence': [{'path': good, 'locator': 'json:rows'}], 'learned': 'x'},
                      home=science_home)
    with pytest.raises(ValueError, match="the locators read \\['H07L07'\\], not 0.913"):
        ledger.finish(run, 'E01', {'value': 0.913, 'evidence': [{'path': good, 'locator': 'csv:candidate=H07L07:candidate'}],
                                   'learned': 'x'}, home=science_home)
    with pytest.raises(ValueError, match='do not declare the outcome'):
        ledger.finish(run, 'E01', {'value': 0.913, 'outcome': 'hit', 'evidence': [entry], 'learned': 'x'}, home=science_home)
    with pytest.raises(ValueError, match='a measured value is required'):
        ledger.finish(run, 'E01', {'evidence': [entry], 'learned': 'x'}, home=science_home)
    with pytest.raises(ValueError, match='plain words'):
        ledger.finish(run, 'E01', {'value': 0.913, 'evidence': [entry]}, home=science_home)
    assert len(ledger.snapshot(run)['experiments']) == 1 and ledger.snapshot(run)['open'] == 'E01'
    with pytest.raises(ValueError, match='there is no experiment E02'):
        ledger.finish(run, 'E02', {'value': 0.913, 'evidence': [entry], 'learned': 'x'}, home=science_home)
    with pytest.raises(ValueError, match='private file'):
        private = science_home / '.env'
        private.write_text('TOKEN=1', encoding='utf-8')
        ledger.finish(run, 'E01', {'outcome': 'inconclusive', 'blocker': 'b', 'evidence': [{'path': str(private)}]}, home=science_home)
    link = science_home / 'looks-like-a-result.csv'
    link.symlink_to(private)
    with pytest.raises(ValueError, match='private file'):
        ledger.finish(run, 'E01', {'value': 1.0, 'evidence': [{'path': str(link), 'locator': 'json:/'}], 'learned': 'x'}, home=science_home)
    with pytest.raises(ValueError, match='evidence must be a list'):
        ledger.finish(run, 'E01', {'outcome': 'inconclusive', 'blocker': 'b', 'evidence': str(good)}, home=science_home)
    with pytest.raises(ValueError, match='say what is known'):
        ledger.baseline(run, 'not an object', home=science_home)


def test_hit_or_miss_is_judged_here_and_a_met_target_closes_the_run(science_home):
    run = started(science_home)
    ledger.begin(run, plan(), home=science_home)
    result = ledger.finish(run, 'E01', measured(science_home, run, 0.91), home=science_home)
    assert result['outcome'] == 'miss' and result['decision_required'] and result['forced'] is None
    with pytest.raises(ValueError, match='no decision yet'):
        ledger.begin(run, plan(builds_on='E01'), home=science_home)
    with pytest.raises(ValueError, match='a decision needs its reason'):
        ledger.decide(run, 'E01', {'decision': 'go_deeper', 'next': 'again'}, home=science_home)
    with pytest.raises(ValueError, match='name the next experiment'):
        ledger.decide(run, 'E01', {'decision': 'go_deeper', 'reason': 'closer'}, home=science_home)
    ledger.decide(run, 'E01', {'decision': 'go_deeper', 'reason': 'closer on the same scaffold',
                               'next': 'narrow the seeds to three residues'}, home=science_home)
    with pytest.raises(ValueError, match='already has the decision'):
        ledger.decide(run, 'E01', {'decision': 'reject', 'reason': 'late'}, home=science_home)
    with pytest.raises(ValueError, match='go one layer deeper'):
        ledger.begin(run, plan(builds_on='baseline'), home=science_home)
    ledger.begin(run, plan(builds_on='E01'), home=science_home)
    with pytest.raises(ValueError, match='this measurement is already recorded as E01'):
        ledger.finish(run, 'E02', measured(science_home, run, 0.91), home=science_home)   # the same cell again
    result = ledger.finish(run, 'E02', measured(science_home, run, 0.93, 'H09L09'), home=science_home)
    assert result['outcome'] == 'hit' and result['forced'] == 'stop_target' and result['state'] == 'completed'
    snap = ledger.snapshot(run)
    assert snap['target_met'] and snap['best'] == {'value': 0.93, 'unit': 'ipSAE', 'experiment': 'E02'}
    assert snap['stop_reason'] == 'the target is met: ipSAE 0.93 against >= 0.92'
    assert [d['decision'] for d in snap['decisions']] == ['go_deeper', 'stop_target']
    assert [d['by'] for d in snap['decisions']] == ['agent', 'gate']
    with pytest.raises(ValueError, match='the run is completed'):
        ledger.begin(run, plan(builds_on='E02'), home=science_home)
    with pytest.raises(ValueError, match='cannot resume a run that is completed; steer it'):
        ledger.change_state(run, 'resume', home=science_home)
    views = [json.loads(line) for line in (run / 'experiments.jsonl').read_text().splitlines()]
    assert [row['outcome'] for row in views] == ['miss', 'hit'] and views[1]['evidence'][0]['reads'] == '0.93'


def test_misses_in_a_row_and_the_budget_stop_the_run_by_themselves(science_home):
    run = started(science_home, budget={'experiments': 3, 'consecutive_misses': 2})
    ledger.begin(run, plan(), home=science_home)
    ledger.finish(run, 'E01', measured(science_home, run, 0.80, name='a.csv'), home=science_home)
    ledger.decide(run, 'E01', {'decision': 'go_deeper', 'reason': 'r', 'next': 'n'}, home=science_home)
    ledger.begin(run, plan(builds_on='E01'), home=science_home)
    result = ledger.finish(run, 'E02', measured(science_home, run, 0.85, name='b.csv'), home=science_home)
    assert result['outcome'] == 'miss' and result['forced'] == 'stop_misses' and result['state'] == 'stopped'
    assert ledger.snapshot(run)['counts']['consecutive_misses'] == 2
    with pytest.raises(ValueError, match='the run is stopped'):
        ledger.begin(run, plan(builds_on='E02'), home=science_home)
    with pytest.raises(ValueError, match='cannot stop a run that is stopped'):
        ledger.change_state(run, 'stop', home=science_home)

    run = started(science_home, budget={'experiments': 2, 'consecutive_misses': 5})
    ledger.begin(run, plan(), home=science_home)
    ledger.finish(run, 'E01', measured(science_home, run, 0.80, name='c.csv'), home=science_home)
    ledger.decide(run, 'E01', {'decision': 'follow_up', 'reason': 'r', 'next': 'n'}, home=science_home)
    with pytest.raises(ValueError, match='the question it answers'):
        ledger.begin(run, plan(kind='analysis', builds_on='E01'), home=science_home)
    ledger.begin(run, plan(kind='analysis', question='Which residues make the contacts?', builds_on='E01'), home=science_home)
    contacts = science_home / 'contacts.csv'
    contacts.write_text('residue,distance\nH3:31,3.8\n', encoding='utf-8')
    result = ledger.finish(run, 'E02', {'outcome': 'learned', 'evidence': [{'path': str(contacts)}],
                                        'learned': 'H3:31 makes every contact.'}, home=science_home)
    assert result['outcome'] == 'learned' and result['forced'] == 'stop_exhausted' and result['state'] == 'exhausted'
    with pytest.raises(ValueError, match='cannot resume a run that is exhausted; steer it to extend the budget'):
        ledger.change_state(run, 'resume', home=science_home)
    reopened = ledger.request_steer(run, 'allow two more experiments', home=science_home)
    assert reopened['state'] == 'running' and reopened['pending_steers'] == ['S01']
    with pytest.raises(ValueError, match='apply the steer before the next experiment'):
        ledger.begin(run, plan(builds_on='E02'), home=science_home)
    snap = ledger.apply_steer(run, {'steer': 'S01', 'summary': 'Allowed two more, as asked.',
                                    'changes': {'budget': {'experiments': 4, 'consecutive_misses': 5}}}, home=science_home)
    assert snap['charter']['version'] == 2 and snap['counts']['budget_left'] == 2 and snap['pending_steers'] == []
    assert json.loads((run / 'charter.json').read_text())['budget']['experiments'] == 4
    # a budget cut to what is already spent keeps the run from resuming until the user gives room
    ledger.change_state(run, 'pause', home=science_home)
    ledger.request_steer(run, 'cap it at the two already run', home=science_home)
    ledger.apply_steer(run, {'steer': 'S02', 'summary': 'Capped, as asked.',
                             'changes': {'budget': {'experiments': 2, 'consecutive_misses': 5}}}, home=science_home)
    ledger.change_state(run, 'pause', home=science_home)
    with pytest.raises(ValueError, match='the budget is spent: extend it first'):
        ledger.change_state(run, 'resume', home=science_home)
    assert ledger.snapshot(run)['counts']['budget_left'] == 0
    ledger.request_steer(run, 'one more', home=science_home)
    ledger.apply_steer(run, {'steer': 'S03', 'summary': 'One more, as asked.',
                             'changes': {'budget': {'experiments': 3, 'consecutive_misses': 5}}}, home=science_home)
    assert ledger.begin(run, plan(builds_on='E02'), home=science_home)['open'] == 'E03'


def test_an_inconclusive_experiment_names_its_blocker_and_can_block_the_run(science_home):
    run = started(science_home)
    ledger.begin(run, plan(), home=science_home)
    with pytest.raises(ValueError, match='is open: finish it as inconclusive'):
        ledger.block(run, 'no credits', home=science_home)
    with pytest.raises(ValueError, match='names what blocked it'):
        ledger.finish(run, 'E01', {'outcome': 'inconclusive'}, home=science_home)
    result = ledger.finish(run, 'E01', {'outcome': 'inconclusive', 'blocker': 'Job 8f21 failed twice.',
                                        'evidence': []}, home=science_home)
    assert result['outcome'] == 'inconclusive' and result['decision_required']
    assert ledger.snapshot(run)['counts']['consecutive_misses'] == 0          # a failure is not a miss
    with pytest.raises(ValueError, match='revise'):
        ledger.decide(run, 'E01', {'decision': 'revise', 'reason': 'r'}, home=science_home)
    snap = ledger.decide(run, 'E01', {'decision': 'stop_blocked', 'reason': 'No prediction credits left.'}, home=science_home)
    assert snap['state'] == 'blocked' and snap['blocker'] == 'No prediction credits left.'
    with pytest.raises(ValueError, match='the run is blocked'):
        ledger.begin(run, plan(builds_on='E01'), home=science_home)
    assert ledger.change_state(run, 'resume', 'credits added', home=science_home)['state'] == 'running'
    assert ledger.snapshot(run)['blocker'] is None      # a blocker belongs to the blocked state alone
    events = (run / 'ledger.jsonl').read_text()
    ledger.change_state(run, 'resume', home=science_home)            # an interrupted run still says running
    assert (run / 'ledger.jsonl').read_text() == events
    ledger.change_state(run, 'pause', home=science_home)
    with pytest.raises(ValueError, match='the run is paused'):
        ledger.begin(run, plan(builds_on='E01'), home=science_home)
    ledger.change_state(run, 'stop', 'enough', home=science_home)
    ledger.change_state(run, 'resume', home=science_home)
    assert ledger.snapshot(run)['state'] == 'running'
    ledger.block(run, 'the tool is down', home=science_home)
    assert ledger.snapshot(run)['blocker'] == 'the tool is down'


def test_decide_records_what_the_agent_chose_and_reject_ends_the_run(science_home):
    run = started(science_home)
    ledger.begin(run, plan(), home=science_home)
    ledger.finish(run, 'E01', measured(science_home, run, 0.70, name='d.csv'), home=science_home)
    with pytest.raises(ValueError, match='must be one of'):
        ledger.decide(run, 'E01', {'decision': 'stop_target', 'reason': 'r'}, home=science_home)
    snap = ledger.decide(run, 'E01', {'decision': 'revise', 'reason': 'the scaffold matters after all',
                                      'hypothesis': 'A different scaffold carries the interface better.'}, home=science_home)
    assert snap['state'] == 'running' and snap['chain'] == 'E01'
    ledger.begin(run, plan(hypothesis='A different scaffold carries the interface.', builds_on='E01'), home=science_home)
    ledger.finish(run, 'E02', measured(science_home, run, 0.60, name='e.csv'), home=science_home)
    snap = ledger.decide(run, 'E02', {'decision': 'reject', 'reason': 'The second scaffold scored lower still.'}, home=science_home)
    assert snap['state'] == 'rejected' and snap['stop_reason'].startswith('The second scaffold')
    with pytest.raises(ValueError, match='cannot resume a run that is rejected; steer it'):
        ledger.change_state(run, 'resume', home=science_home)
    assert report.status_card(ledger.snapshot(run)).splitlines()[0].endswith('Hypothesis rejected')


def test_analysis_tangents_and_notes_stay_in_the_run(science_home):
    run = started(science_home)
    ledger.park(run, 'What about a different antigen?', home=science_home)
    ledger.note(run, 'Closest work: the run of 2026-12-07.', home=science_home)
    with pytest.raises(ValueError, match='kind must be'):
        ledger.begin(run, plan(kind='survey'), home=science_home)
    ledger.begin(run, plan(kind='analysis', question='Which residues contact PD-L1?'), home=science_home)
    table = science_home / 'contacts.csv'
    table.write_text('residue,distance\nH3:31,3.8\nH3:32,3.9\n', encoding='utf-8')
    with pytest.raises(ValueError, match='"learned" or "inconclusive"'):
        ledger.finish(run, 'E01', {'outcome': 'hit', 'evidence': [{'path': str(table)}], 'learned': 'x'}, home=science_home)
    with pytest.raises(ValueError, match='needs its evidence files'):
        ledger.finish(run, 'E01', {'outcome': 'learned', 'learned': 'x'}, home=science_home)
    with pytest.raises(ValueError, match='plain words'):
        ledger.finish(run, 'E01', {'outcome': 'learned', 'evidence': [{'path': str(table)}]}, home=science_home)
    result = ledger.finish(run, 'E01', {'outcome': 'learned', 'evidence': [{'path': str(table), 'locator': 'csv:rows'}],
                                        'learned': 'Two residues make every contact.'}, home=science_home)
    assert result['outcome'] == 'learned' and result['decision_required']
    assert result['counts']['learned'] == 1 and result['counts']['hits'] == result['counts']['misses'] == 0
    snap = ledger.decide(run, 'E01', {'decision': 'follow_up', 'reason': 'r', 'next': 'n'}, home=science_home)
    assert [item['text'] for item in snap['tangents']] == ['What about a different antigen?']
    assert json.loads((run / 'parked-tangents.json').read_text())[0]['text'].startswith('What about')
    assert json.loads((run / 'evidence.jsonl').read_text().splitlines()[0])['reads'] == 2


def test_a_checklist_target_needs_an_answer_and_a_file_for_every_condition(science_home):
    conditions = ['Three candidates score above 0.90', 'A structure file exists for each']
    run = started(science_home, target={'checklist': conditions}, baseline={})
    ledger.begin(run, plan(), home=science_home)
    table = science_home / 'many.csv'
    table.write_text('candidate,ipsae\nA,0.91\nB,0.93\nC,0.95\n', encoding='utf-8')
    with pytest.raises(ValueError, match='needs "checklist"'):
        ledger.finish(run, 'E01', {'value': 0.93, 'evidence': [{'path': str(table)}], 'learned': 'x'}, home=science_home)
    with pytest.raises(ValueError, match='needs "met": true or false'):
        ledger.finish(run, 'E01', {'checklist': {conditions[0]: {'met': True, 'evidence': str(table)}}, 'learned': 'x'}, home=science_home)
    with pytest.raises(ValueError, match='met condition'):
        ledger.finish(run, 'E01', {'checklist': {conditions[0]: {'met': True}, conditions[1]: {'met': False}}, 'learned': 'x'},
                      home=science_home)
    result = ledger.finish(run, 'E01', {'checklist': {conditions[0]: {'met': True, 'evidence': str(table)},
                                                        conditions[1]: {'met': False, 'note': 'two lack a file'}},
                                        'learned': 'Three clear the bar; two lack structures.'}, home=science_home)
    assert result['outcome'] == 'miss' and result['decision_required'] and result['best'] is None
    ledger.decide(run, 'E01', {'decision': 'follow_up', 'reason': 'r', 'next': 'n'}, home=science_home)
    ledger.begin(run, plan(builds_on='E01'), home=science_home)
    result = ledger.finish(run, 'E02', {'checklist': {conditions[0]: {'met': True, 'evidence': str(table)},
                                                        conditions[1]: {'met': True, 'evidence': str(table)}},
                                        'learned': 'Every condition holds.'}, home=science_home)
    assert result['outcome'] == 'hit' and result['forced'] == 'stop_target'
    with pytest.raises(ValueError, match='already finished'):
        ledger.finish(run, 'E02', {}, home=science_home)
    assert ledger.snapshot(run)['target_met']


def test_a_moved_target_inherits_no_hit_judged_against_the_old_one(science_home):
    from science_layer import research_depth_report as report
    run = started(science_home)
    ledger.begin(run, plan(), home=science_home)
    ledger.finish(run, 'E01', measured(science_home, run, 0.93, name='hit.csv'), home=science_home)
    assert ledger.snapshot(run)['target_met'] and ledger.snapshot(run)['best']['value'] == 0.93
    ledger.request_steer(run, 'Make the target 0.95.', home=science_home)
    ledger.apply_steer(run, {'steer': 'S01', 'summary': 'Raised, as asked.',
                             'changes': {'target': {'metric': 'ipSAE', 'operator': '>=', 'value': 0.95}}}, home=science_home)
    snap = ledger.snapshot(run)
    assert snap['state'] == 'running' and not snap['target_met']
    assert snap['stop_reason'] is None and snap['state_reason'] == 'steer S01'      # a reopened run has not stopped
    assert snap['best'] == {'value': 0.93, 'unit': 'ipSAE', 'experiment': 'E01'}     # same metric: still the best so far
    assert snap['next'].startswith('begin the next experiment')
    report.build_report(run, home=science_home)
    assert 'E01 met the target as it stood before the user moved it.' in (run / 'report.md').read_text()
    # a steer that changes the metric leaves nothing to compare with
    ledger.change_state(run, 'pause', home=science_home)
    ledger.request_steer(run, 'Use mean pLDDT instead.', home=science_home)
    ledger.apply_steer(run, {'steer': 'S02', 'summary': 'Switched, as asked.',
                             'changes': {'target': {'metric': 'mean pLDDT', 'operator': '>=', 'value': 0.93},
                                         'baseline': {}}}, home=science_home)
    snap = ledger.snapshot(run)
    assert snap['best'] is None and not snap['target_met'] and snap['charter']['version'] == 3
    report.build_report(run, home=science_home)
    assert 'nothing has been measured on its metric yet. E01 met the target' in (run / 'report.md').read_text()
    # the same candidate in the new metric is another measurement, judged against the new target
    ledger.begin(run, plan(builds_on='E01'), home=science_home)
    result = ledger.finish(run, 'E02', measured(science_home, run, 0.941, 'H09L09', 'plddt.csv', unit='mean pLDDT'),
                           home=science_home)
    assert result['outcome'] == 'hit' and result['forced'] == 'stop_target'
    assert ledger.snapshot(run)['best'] == {'value': 0.941, 'unit': 'mean pLDDT', 'experiment': 'E02'}


def test_the_charter_changes_only_for_a_steer_from_the_user(science_home):
    run = started(science_home)
    with pytest.raises(ValueError, match='there is no steer'):
        ledger.apply_steer(run, {'steer': 'S01', 'summary': 's'}, home=science_home)
    with pytest.raises(ValueError, match='say what should change'):
        ledger.request_steer(run, ' ', home=science_home)
    ledger.request_steer(run, 'Raise the target to 0.95 and allow six experiments.', home=science_home)
    with pytest.raises(ValueError, match='say how the steer was applied'):
        ledger.apply_steer(run, {'steer': 'S01'}, home=science_home)
    with pytest.raises(ValueError, match='cannot be amended'):
        ledger.apply_steer(run, {'steer': 'S01', 'summary': 's', 'changes': {'run_id': 'x'}}, home=science_home)
    with pytest.raises(ValueError, match='amended charter is not valid'):
        ledger.apply_steer(run, {'steer': 'S01', 'summary': 's', 'changes': {'target': {'metric': 'ipSAE'}}}, home=science_home)
    snap = ledger.apply_steer(run, {'steer': 'S01', 'summary': 'Raised the target and the budget, as asked.',
                                    'changes': {'target': {'metric': 'ipSAE', 'operator': '>=', 'value': 0.95},
                                                'budget': {'experiments': 6, 'consecutive_misses': 3}}}, home=science_home)
    assert snap['charter']['version'] == 2 and snap['charter']['target']['value'] == 0.95 and snap['counts']['budget'] == 6
    assert [(v['version'], v['steer']) for v in snap['charter_versions']] == [(1, None), (2, 'S01')]
    assert snap['charter_versions'][1]['changes']['target']['from']['value'] == 0.92
    assert json.loads((run / 'charter.json').read_text())['version'] == 2
    with pytest.raises(ValueError, match='already applied'):
        ledger.apply_steer(run, {'steer': 'S01', 'summary': 'again'}, home=science_home)
    assert ledger.snapshot(run)['pending_steers'] == []
