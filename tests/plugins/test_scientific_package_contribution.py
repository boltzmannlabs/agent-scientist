"""Contribution checks accept simple local evidence and never execute package code."""
import json
import subprocess

import pytest
import hermes_yaml as yaml

from science_layer.subagent_catalog_validate import validate_catalog


def package(repo, name, children=()):
    root = repo / 'science/subagent-catalog' / name
    (root / 'tests').mkdir(parents=True)
    manifest = dict(schema_version=2, id=name, name=name, version='1.0.0', authors=['Fixture author'], license='MIT',
        description='Inspect synthetic data', sci_requires='>=0', instructions='instructions.md', output='Fixture counts',
        tools=['sci_specialist_run'] if children else ['read_file'], skills=[], dependencies=[], references=[],
        limits={'max_iterations': 5, 'timeout_seconds': 0}, platforms=['any'],
        fixtures=[{'input': 'tests/input.csv', 'expected': 'tests/expected.json'}],
        children=[{'role': key, 'package': key, 'version': '>=1,<2'} for key in children])
    (root / 'manifest.yaml').write_text(yaml.safe_dump(manifest))
    (root / 'instructions.md').write_text('Inspect the approved table.')
    (root / 'tests/input.csv').write_text('value\n1\n')
    (root / 'tests/expected.json').write_text('{"rows":1}')
    (root / 'tests/validation.json').write_text(json.dumps({'package_id': name, 'package_version': '1.0.0',
        'local': {'status': 'passed', 'environment': 'Controlled fixture', 'checks': ['Inspected actual output']},
        'integrated': {'status': 'pending'}}))
    # A validator must never import or execute a contributor's fixture script.
    (root / 'tests/never_execute.py').write_text('raise RuntimeError("CONTRIBUTOR_CODE_EXECUTED")')
    return root


def git(repo, *args):
    return subprocess.check_output(['git', '-C', str(repo), *args], text=True).strip()


def test_source_checks_and_release_snapshot_need_no_integrated_receipt(science_home, monkeypatch):
    repo = science_home / 'contribution'; repo.mkdir()
    git(repo, 'init', '-q')
    git(repo, 'config', 'user.name', 'Fixture')
    git(repo, 'config', 'user.email', 'fixture@example.test')
    worker = package(repo, 'worker')
    package(repo, 'lead', ['worker'])
    result = validate_catalog(repo, write_snapshot=True)
    assert result['packages'] == 2 and not result['fixtures_executed']
    assert validate_catalog(repo, check_snapshot=True)['snapshot_checked']
    # Validate the emitted artifact through the recipient's real embedded-catalog path.
    import science_layer.subagent_package_catalog as catalog
    monkeypatch.setattr(catalog, 'CATALOG', repo / 'no-source-catalog')
    monkeypatch.setattr(catalog, 'SNAPSHOT', repo / 'science/integrations/hermes/cli_layer/data/subagent_catalog.json')
    with catalog.package('lead') as released:
        from science_layer.subagent_package_schema import validate
        assert validate(released, require_lock=True)[0]['id'] == 'lead'
    git(repo, 'add', '.'); git(repo, 'commit', '-qm', 'Fixture release')
    base = git(repo, 'rev-parse', 'HEAD')
    # Evidence corrections do not force a version bump or another integrated PR.
    path = worker / 'tests/validation.json'
    path.write_text(path.read_text() + '\n')
    validate_catalog(repo, base=base)
    (worker / 'instructions.md').write_text('Changed executable instructions')
    with pytest.raises(ValueError, match='higher version'):
        validate_catalog(repo, base=base)
    manifest = yaml.safe_load((worker / 'manifest.yaml').read_text()); manifest['version'] = '1.1.0'
    (worker / 'manifest.yaml').write_text(yaml.safe_dump(manifest))
    report = json.loads(path.read_text()); report['package_version'] = '1.1.0'; path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match='stale'):
        validate_catalog(repo, base=base, check_snapshot=True)
    validate_catalog(repo, base=base, write_snapshot=True)
    assert validate_catalog(repo, base=base, check_snapshot=True)['packages'] == 2
    # Neither caller needs a dev branch, tested_commit field, or evidence-only PR.
    report['local']['status'] = 'not_run'; path.write_text(json.dumps(report))
    with pytest.raises(ValueError, match='Local validation'):
        validate_catalog(repo)


def test_source_graph_and_portability_rejected_before_any_execution(science_home):
    repo = science_home / 'contribution'; repo.mkdir()
    root = package(repo, 'lead', ['missing-worker'])
    with pytest.raises(ValueError, match='missing child'):
        validate_catalog(repo)
    package(repo, 'missing-worker', ['lead'])
    with pytest.raises(ValueError, match='cycle'):
        validate_catalog(repo)
    (root / '.env').write_text('NEVER_DISTRIBUTE_STATE=example')
    with pytest.raises(ValueError, match='Runtime/hidden state'):
        validate_catalog(repo)
