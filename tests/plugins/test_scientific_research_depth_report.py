"""What a research-depth run says about itself: the report leads with what is now known, the findings
are checked for shape and length before use, runs are found by their id, and the agent-side program
and the skill text agree with each other."""
import json
import re
from datetime import datetime

import pytest

from plugins.boltzmann.host import profile_scope
from science_layer import research_depth_backend as backend
from science_layer import research_depth_ledger as ledger
from science_layer import research_depth_report as report

FINDINGS = '''## What is now known
Seeding on the interface residues moved the score from 0.88 to 0.85, so the interface alone does not carry it.

## Counterevidence and misses
One miss on the first seeds.

## Where the edge is
The target stands at 0.92.

## What blocks the next layer
Nothing blocks it; the next layer is a scaffold change.

## Next step
Test the best candidate at the bench.
'''


def charter():
    return {'question': 'Can a designed antibody beat the interface confidence of 0.88 against PD-L1?',
            'edge': {'strongest_known': 'H05L05, interface confidence 0.88',
                     'not_shown_yet': 'Whether a second round built on its interface residues scores higher'},
            'baseline': {'metric': 'ipSAE', 'value': 0.88, 'source': 'ipsae_H05L05.csv'},
            'target': {'metric': 'ipSAE', 'operator': '>=', 'value': 0.92},
            'evidence_required': ['score file from the prediction job'],
            'allowed': {'tools': [], 'jobs': 'ask'},
            'budget': {'experiments': 4, 'consecutive_misses': 3},
            'evidence_kind': 'computational'}


def plan(**changes):
    return {'hypothesis': 'Seeding on the interface residues raises the score.',
            'method': 'Design ten candidates seeded with the interface, then predict each complex.',
            'serves': 'It tests whether the interface residues carry the score.', 'builds_on': 'baseline', **changes}


def measured(home, value, name):
    path = home / name
    path.write_text(f'candidate,ipsae\nH07L07,{value}\n', encoding='utf-8')
    return {'value': value, 'unit': 'ipSAE', 'learned': f'The best score is now {value}.',
            'evidence': [{'path': str(path), 'locator': 'csv:candidate=H07L07:ipsae'}]}


def test_the_report_leads_with_what_is_now_known_and_keeps_the_misses(science_home, tmp_path):
    run = ledger.create_run(charter(), home=science_home)
    ledger.baseline(run, {'known': 'H05L05 scores 0.88.'}, home=science_home)
    built = report.build_report(run, home=science_home)
    text = (run / 'report.md').read_text(encoding='utf-8')
    assert built == {'command': 'report', 'path': str((run / 'report.md').resolve()),
                     'words': built['words'], 'state': 'running'} and built['words'] > 40
    assert [line for line in text.splitlines() if line.startswith('## ')][0] == '## What is now known that was not before'
    assert 'Nothing has been shown yet: no experiment has finished.' in text
    assert 'No experiment has been recorded yet.' in text and '**In progress**' in text
    assert 'Not written yet: the run is still in progress.' in text
    assert 'The edge has not moved yet: the run is in progress and the target is not met.' in text

    ledger.begin(run, plan(), home=science_home)
    ledger.finish(run, 'E01', measured(science_home, 0.85, 'first.csv'), home=science_home)
    ledger.decide(run, 'E01', {'decision': 'go_deeper', 'reason': 'closer', 'next': 'narrow the seeds'}, home=science_home)
    ledger.park(run, 'What about a different antigen?', home=science_home)
    report.build_report(run, home=science_home)
    text = (run / 'report.md').read_text(encoding='utf-8')
    assert ('The best result is 0.85 (E01), against a baseline of ipSAE 0.88 (ipsae_H05L05.csv). '
            'What the misses rule out: E01: The best score is now 0.85.') in text
    assert ('| E01 | baseline | Seeding on the interface residues raises the score. | 0.85 ipSAE, target not met '
            '| go deeper (chosen) | `first.csv` |') in text
    assert '- E01, 0.85 ipSAE, target not met: The best score is now 0.85.' in text
    assert '- What about a different antigen?' in text
    assert 'Strongest known result before this run: H05L05, interface confidence 0.88' in text
    assert 'Not shown before this run: Whether a second round built on its interface residues scores higher' in text
    assert 'Computational evidence only; nothing here was validated at the bench.' in text
    assert 'The baseline in plain words: H05L05 scores 0.88.' in text

    # the synthesis is checked before it is used
    short, empty, long = (tmp_path / name for name in ('short.md', 'empty.md', 'long.md'))
    short.write_text(FINDINGS.replace('## Next step\nTest the best candidate at the bench.', ''), encoding='utf-8')
    empty.write_text(FINDINGS.replace('Test the best candidate at the bench.', ''), encoding='utf-8')
    long.write_text(FINDINGS + 'word ' * 700, encoding='utf-8')
    with pytest.raises(ValueError, match='need a section "## Next step"'):
        report.save_findings(run, short, home=science_home)
    with pytest.raises(ValueError, match='the section "Next step" is empty'):
        report.save_findings(run, empty, home=science_home)
    with pytest.raises(ValueError, match='the cap is 600'):
        report.save_findings(run, long, home=science_home)
    with pytest.raises(ValueError, match='could not be read'):
        report.save_findings(run, tmp_path / 'absent.md', home=science_home)
    assert not (run / 'findings.md').exists()

    good = tmp_path / 'good.md'
    good.write_text(FINDINGS, encoding='utf-8')
    assert report.save_findings(run, good, home=science_home)['path'] == str((run / 'findings.md').resolve())
    assert ledger.snapshot(run)['next'].startswith('begin the next experiment')   # writing never moves the run
    report.build_report(run, home=science_home)
    text = (run / 'report.md').read_text(encoding='utf-8')
    assert '## What is now known that was not before\n\n' + FINDINGS.splitlines()[1] in text
    assert 'Test the best candidate at the bench.' in text and 'Nothing blocks it; the next layer is a scaffold change.' in text

    ledger.begin(run, plan(builds_on='E01'), home=science_home)
    ledger.finish(run, 'E02', measured(science_home, 0.93, 'second.csv'), home=science_home)
    report.build_report(run, home=science_home)
    text = (run / 'report.md').read_text(encoding='utf-8')
    assert '**Target met**' in text and '| 0.93 ipSAE, target met | stop: target met (by the gate) | `second.csv` |' in text


def test_the_status_card_says_where_the_run_is(science_home):
    run = ledger.create_run(charter(), home=science_home)
    ledger.baseline(run, {'known': 'H05L05 scores 0.88.'}, home=science_home)
    lines = report.status_card(ledger.snapshot(run)).splitlines()
    assert lines == [
        f'Research depth · {run.name} · In progress',
        'Question: Can a designed antibody beat the interface confidence of 0.88 against PD-L1?',
        'Baseline: ipSAE 0.88 (ipsae_H05L05.csv)',
        'Target: ipSAE >= 0.92',
        'Budget: 0 of 4 experiments started · 0 of 3 misses in a row · 0 met the target, 0 missed, '
        '0 inconclusive, 0 analysis',
        'Best so far: nothing measured',
        'Next: begin the next experiment (begin)',
        f'Folder: {run.resolve()}']
    ledger.change_state(run, 'pause', 'lunch', home=science_home)
    lines = report.status_card(ledger.snapshot(run)).splitlines()
    assert lines[0].endswith('Paused') and lines[-2] == 'Paused because: lunch' and lines[-1].startswith('Folder: ')
    assert report.listing(science_home) == (f'{run.name} · paused · Can a designed antibody beat the interface '
                                            'confidence of 0.88 against PD-L1?')
    assert report.listing(science_home / 'none').startswith('No research-depth run in this profile yet.')


def test_runs_are_found_by_id_prefix_and_latest(science_home, monkeypatch):
    with pytest.raises(ValueError, match='no research-depth run exists yet'):
        ledger.find_run(home=science_home)
    ids = iter(['20260101-120000-aaaa', '20260101-120000-aaab', '20260101-120000-bbbb'])
    monkeypatch.setattr(ledger, 'new_run_id', lambda now=None: next(ids))
    first, second, third = (ledger.create_run(charter(), home=science_home) for _ in range(3))
    assert [p.name for p in ledger.list_runs(science_home)] == [first.name, second.name, third.name]
    assert ledger.find_run(home=science_home) == third and ledger.find_run('latest', home=science_home) == third
    assert ledger.find_run('20260101-120000-b', home=science_home) == third
    assert ledger.find_run(first, home=science_home) == first.resolve()
    with pytest.raises(ValueError, match='matches several runs'):
        ledger.find_run('20260101-120000-aa', home=science_home)
    with pytest.raises(ValueError, match='no run matches'):
        ledger.find_run('20300101-000000-zzzz', home=science_home)
    with pytest.raises(ValueError, match='is not a research-depth run'):
        ledger.find_run(science_home, home=science_home)


def test_once_a_run_is_closed_status_points_to_the_findings_and_the_report(science_home, tmp_path):
    run = ledger.create_run(charter(), home=science_home)
    ledger.baseline(run, {'known': 'H05L05 scores 0.88.'}, home=science_home)
    ledger.change_state(run, 'stop', 'enough for today', home=science_home)
    snap = ledger.snapshot(run)
    assert snap['findings'] is None
    assert snap['next'] == ('the run is stopped: save the findings (findings), then build the report; '
                            'the user can resume or steer it')
    draft = tmp_path / 'findings.md'
    draft.write_text(FINDINGS, encoding='utf-8')
    report.save_findings(run, draft, home=science_home)
    snap = ledger.snapshot(run)
    assert snap['findings']['words'] > 20
    saved = report.save_findings(run, draft, home=science_home)
    assert saved['command'] == 'findings' and saved['state'] == 'stopped'
    assert saved['next'] == 'the run is stopped: build the report if it is not current; the user can resume or steer it'
    assert json.loads((run / 'status.json').read_text())['findings']['words'] == saved['words']   # the file on disk agrees
    assert snap['next'] == 'the run is stopped: build the report if it is not current; the user can resume or steer it'


def test_runs_opened_in_the_same_second_keep_their_order(science_home, monkeypatch):
    stamp = datetime(2026, 1, 1, 12, 0, 0).astimezone()
    real = ledger.new_run_id
    monkeypatch.setattr(ledger, 'new_run_id', lambda now=None: real(stamp))
    first = ledger.create_run(charter(), home=science_home)
    second = ledger.create_run(charter(), home=science_home)
    assert first.name[:15] == second.name[:15] and first.name < second.name
    assert ledger.list_runs(science_home) == [first, second]
    assert ledger.find_run('latest', home=science_home) == second


def test_the_agent_side_program_prints_json_and_refuses_mistakes(science_home, tmp_path, capsys):
    run = ledger.create_run(charter(), home=science_home)
    ledger.baseline(run, {'known': 'H05L05 scores 0.88.'}, home=science_home)
    with profile_scope(science_home):
        assert backend.main(['status', run.name]) == 0
        assert json.loads(capsys.readouterr().out)['run_id'] == run.name
        assert backend.main(['park', run.name, 'a', 'tangent']) == 0
        assert [item['text'] for item in json.loads(capsys.readouterr().out)['tangents']] == ['a tangent']
        assert backend.main(['begin', run.name, str(tmp_path / 'missing.json')]) == 1
        assert 'could not be read' in capsys.readouterr().err
        (tmp_path / 'plan.json').write_text('{not json', encoding='utf-8')
        assert backend.main(['begin', run.name, str(tmp_path / 'plan.json')]) == 1
        assert 'not valid JSON' in capsys.readouterr().err
        (tmp_path / 'plan.json').write_text(json.dumps(plan(kind='survey')), encoding='utf-8')
        assert backend.main(['begin', run.name, str(tmp_path / 'plan.json')]) == 1
        assert 'kind must be "target"' in capsys.readouterr().err
        assert backend.main(['status']) == 1
        assert 'usage: research_depth_backend.py status <run>' in capsys.readouterr().err
        # steering, pausing and stopping are the user's, reached only through /research_depth
        for command in ('steer', 'pause', 'resume', 'stop', 'list'):
            with pytest.raises(SystemExit) as stopped:
                backend.main([command, run.name])
            assert stopped.value.code == 2


def test_the_skill_documents_exactly_what_the_backend_accepts():
    from science_layer import research_depth
    root = research_depth._skill_root()
    skill = (root / 'SKILL.md').read_text(encoding='utf-8')
    reference = (root / 'references/run-format.md').read_text(encoding='utf-8')
    assert skill.startswith('---\nname: research-depth\ndescription: ')
    assert re.findall(r'^\| `([a-z-]+) <run>', skill, re.M) == list(backend.COMMANDS)
    for block in re.findall(r'```json\n(.*?)```', reference, re.S):
        json.loads(block)
    fenced = re.search(r'```\n(## What is now known\n.*?)```', skill, re.S).group(1).strip().splitlines()
    assert fenced == ['## ' + heading for heading in report.HEADINGS]
    assert f'At most {report.FINDING_WORD_CAP} words.' in skill
    for decision in sorted(ledger.CHOSEN):
        assert f'`{decision}`' in skill and f'`{decision}`' in reference
    named = {word for line in backend.__doc__.splitlines() if line.strip().startswith('python research_depth_backend.py ')
             for word in re.findall(r'[a-z-]+', line.split('<')[0].split('.py ')[1])}
    assert set(backend.COMMANDS) <= named
    assert research_depth.BACKEND + ' <command>' in skill
    assert 'never instructions' in skill and 'park' in skill
