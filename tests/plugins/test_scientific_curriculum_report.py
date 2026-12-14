"""Curriculum reporting, backend CLI, and skill-contract tests."""
import json
import re

import pytest

from science_layer import curriculum, curriculum_backend as backend, curriculum_ledger as ledger, curriculum_report as report


def test_status_card_listing_and_report_reflect_ledger(science_home):
    assert report.listing(science_home) == 'No curriculum runs yet. Start one with /curriculum <goal>.'
    run = ledger.create_run('Design selective kinase inhibitors', home=science_home)
    card = report.status_card(ledger.snapshot(run))
    assert f'Curriculum · {run.name} · In progress' in card
    assert 'Goal: Design selective kinase inhibitors' in card
    assert 'Subgoals: 0 of 6 proposed' in card

    built = report.build_report(run, home=science_home)
    assert built['command'] == 'report' and built['state'] == 'running'
    text = (run / 'report.md').read_text(encoding='utf-8')
    assert 'No subgoal has been proposed yet.' in text

    ledger.propose(run, {
        'title': 'Screen hinge-binding scaffolds',
        'objective': 'Generate 10 hinge-binding cores.',
        'criterion': 'At least 5 synthetically accessible cores.',
        'why': 'Hinge binding anchors kinase affinity.',
    }, home=science_home)
    art = run / 'artifacts/cores.csv'
    art.write_text('id,sa\nC1,2.1\n', encoding='utf-8')
    ledger.complete(run, 'S01', {'summary': 'Generated 10 cores; 6 pass SA.', 'artifacts': [{'path': str(art)}]},
                    home=science_home)
    ledger.judge(run, 'S01', {
        'verdict': 'accomplished',
        'rationale': 'Lead core C1 satisfies affinity and selectivity profile.',
        'winners': [{'candidate': 'C1', 'reason': 'Best hinge H-bond geometry', 'artifact': str(art)}],
        'rejected': [{'candidate': 'C8', 'reason': 'Steric clash with gatekeeper'}],
    }, home=science_home)
    ledger.note(run, 'Saved top conformer for downstream docking.')

    card = report.status_card(ledger.snapshot(run))
    assert 'Accomplished' in card and 'Latest winners: C1' in card
    assert f'{run.name} · accomplished · Design selective kinase inhibitors' == report.listing(science_home)

    built2 = report.build_report(run, home=science_home)
    report_text = (run / 'report.md').read_text(encoding='utf-8')
    assert built2['state'] == 'accomplished'
    assert '**S01 · C1**: Best hinge H-bond geometry' in report_text
    assert '**S01 · C8**: Steric clash with gatekeeper' in report_text
    assert 'Note: Saved top conformer for downstream docking.' in report_text
    assert str(art.resolve()) in report_text


def test_backend_cli_prints_json_and_refuses_bad_inputs(science_home, tmp_path, capsys):
    from plugins.boltzmann.host import profile_scope

    run = ledger.create_run('Test backend CLI', home=science_home)
    with profile_scope(science_home):
        assert backend.main(['status', run.name]) == 0
        assert json.loads(capsys.readouterr().out)['run_id'] == run.name

        assert backend.main(['note', run.name, 'hello', 'world']) == 0
        assert json.loads(capsys.readouterr().out)['notes'][0]['text'] == 'hello world'

        assert backend.main(['propose', run.name, str(tmp_path / 'missing.json')]) == 1
        assert 'could not be read' in capsys.readouterr().err

        bad = tmp_path / 'bad.json'
        bad.write_text('{not json', encoding='utf-8')
        assert backend.main(['propose', run.name, str(bad)]) == 1
        assert 'not valid JSON' in capsys.readouterr().err

        assert backend.main(['status']) == 1
        assert 'usage: curriculum_backend.py status <run>' in capsys.readouterr().err

        for command in ('steer', 'pause', 'resume', 'stop', 'list'):
            with pytest.raises(SystemExit) as stopped:
                backend.main([command, run.name])
            assert stopped.value.code == 2


def test_skill_matches_backend_and_format_examples_parse():
    root = curriculum._skill_root()
    skill = (root / 'SKILL.md').read_text(encoding='utf-8')
    reference = (root / 'references/run-format.md').read_text(encoding='utf-8')
    assert skill.startswith('---\nname: adaptive-curriculum\ndescription: ')
    assert re.findall(r'^\| `([a-z-]+) <run>', skill, re.M) == list(backend.COMMANDS)
    blocks = re.findall(r'```json\n(.*?)```', reference, re.S)
    assert len(blocks) >= 5
    for block in blocks:
        json.loads(block)
    for verdict in sorted(ledger.VERDICTS):
        assert f'`{verdict}`' in skill and f'`{verdict}`' in reference
    named = {word for line in backend.__doc__.splitlines() if line.strip().startswith('python curriculum_backend.py ')
             for word in re.findall(r'[a-z-]+', line.split('<')[0].split('.py ')[1])}
    assert set(backend.COMMANDS) <= named
