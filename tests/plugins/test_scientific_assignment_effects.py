"""Specialist scientific writes preserve task identity across branches and failures."""
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from dataclasses import replace
import json
from pathlib import Path
from threading import Barrier
import time
from types import SimpleNamespace

import pytest

from plugins.boltzmann.specialists.assignment import evidence, prepare, record_artifacts, verified_artifacts
from plugins.boltzmann.specialists.policy import SpecialistPolicy, specialist_scope
from plugins.boltzmann import preflight, tools
from plugins.boltzmann.receipt_store import ReceiptStore
from plugins.boltzmann.host import profile_scope


@pytest.mark.parametrize('outcome', ['accepted', 'unknown', 'exception'])
def test_real_upload_submit_handlers_reject_substitution_and_racing_replays_across_profiles(science_home, monkeypatch, outcome):
    tmp_path=science_home
    monkeypatch.setattr(Path, 'home', lambda: tmp_path)
    monkeypatch.setattr(tools, 'require_authorized', lambda: None)
    monkeypatch.setattr(tools, 'current_key', lambda: 'fixture-key')
    monkeypatch.setattr(preflight, 'current_key', lambda: 'fixture-key')
    monkeypatch.setattr(tools, 'time', SimpleNamespace(sleep=lambda _: None))
    uploads, submissions = [], []
    def upload(*args, **kwargs):
        uploads.append(args)
        return f'fixture/upload-{len(uploads)}.xyz'
    monkeypatch.setattr(tools, 'file_upload', upload)
    homes = [tmp_path / 'a', tmp_path / 'b']
    seen_assignments = []
    for home in (homes[0], homes[1], homes[0]):
        home.mkdir(exist_ok=True)
        with profile_scope(home):
            source = home / 'water.xyz'
            original = '3\nwater\nO 0 0 0\nH 0 0 1\nH 0 1 0\n'
            source.write_text(original)
            parent = SimpleNamespace(_sci_specialist_user_request='Use this exact water file once.', _sci_specialist_snapshot={})
            prepare(parent, [{'specialist': 'worker'}], {'inputs': [str(source)],
                'tool_arguments': {'boltzmann_submit': {'job_name': 'Single_Point_Energy',
                    'experiment_data': {'charge': 0, 'method': 'B3LYP',
                                        'molecule_path': {'$input': str(source)} if outcome == 'accepted'
                                        else '<reference returned by the validated upload>'}}},
                'max_submissions': {'Single_Point_Energy': 1}})
            assignment = parent._sci_specialist_assignment
            policy = SpecialistPolicy('worker', str(home), 'r', frozenset(), frozenset(), frozenset(),
                                      ('worker',), time.monotonic() + 60, assignment=assignment)
            # A job outside the budget the parent set is refused before any upload, whichever copy
            # of the contract the run holds: the saved record is what counts. A job inside the
            # budget needs no payload rule of its parent's (test_scientific_default_job_budget.py).
            outside = json.loads(assignment.contract)
            outside['tool_arguments'] = {}
            with specialist_scope(replace(policy, assignment=replace(assignment, contract=json.dumps(outside)))):
                before_upload = len(uploads)
                rejected = json.loads(tools.handle_boltzmann_upload(local_path=str(source), job_name='Random_Antibody_Generation',
                    input_field='molecule_path', allow_partial_validation=True))
                assert rejected['uploaded'] is False and len(uploads) == before_upload
            with specialist_scope(policy):
                start = len(uploads)
                source.write_text(original.replace('H 0 0 1', 'H 0 0 2'))
                blocked = json.loads(tools.handle_boltzmann_upload(local_path=str(source), job_name='Single_Point_Energy',
                    input_field='molecule_path', allow_partial_validation=True))
                assert blocked['status'] == 'not_started' and len(uploads) == start
                source.write_text(original)
                first = json.loads(tools.handle_boltzmann_upload(local_path=str(source), job_name='Single_Point_Energy',
                    input_field='molecule_path', allow_partial_validation=True))
                # Reproduce a pre-upgrade assignment: upload receipt exists, but
                # the old implementation never recorded future-argument bindings.
                location = home / 'subagent-runs' / f'assignment-{assignment.id}.json'
                stored = json.loads(location.read_text())
                stored['effects'] = {key: row for key, row in stored['effects'].items() if row.get('kind') != 'input_binding'}
                from utils import atomic_json_write
                atomic_json_write(location, stored, mode=0o600)
                restored = SimpleNamespace(_sci_specialist_user_request='Recover the assignment.', _sci_specialist_snapshot={})
                prepare(restored, [{'specialist': 'worker'}], {'resume': assignment.id})
                uploaded_count = len(uploads)
                with specialist_scope(replace(policy, assignment=restored._sci_specialist_assignment)):
                    reused = json.loads(tools.handle_boltzmann_upload(local_path=str(source), job_name='Single_Point_Energy',
                        input_field='molecule_path', allow_partial_validation=True))
                assert reused['reused'] and reused['s3_path'] == first['s3_path'] and len(uploads) == uploaded_count
                objects = [reused, json.loads(tools.handle_boltzmann_upload(local_path=str(source), job_name='Single_Point_Energy',
                    input_field='molecule_path', allow_partial_validation=True))]
                assert all(row['status'] == 'uploaded' for row in objects)
                assert objects[0]['s3_path'] != objects[1]['s3_path']
                def payload(obj):
                    return {'task_name': 'water', 'molecule_path': obj['s3_path'], 'method': 'B3LYP',
                            'basis': 'def2-TZVP', 'charge': 0, 'spin_multiplicity': '1', 'dispersion': 'D3BJ'}
                wrong = payload(objects[0]); wrong['charge'] = 1
                from plugins.boltzmann.specialists.policy import check_call
                with specialist_scope(replace(policy, tools=frozenset({'boltzmann_submit'}))):
                    assert check_call('boltzmann_submit', {'job_name': 'Single_Point_Energy', 'experiment_data': payload(objects[0])}) is None
                    assert check_call('boltzmann_submit', {'job_name': 'Single_Point_Energy', 'experiment_data': {
                        **payload(objects[0]), 'molecule_path': 'unrelated/file.xyz'}}) is not None
                assert json.loads(tools.handle_boltzmann_submit(job_name='Single_Point_Energy', experiment_data=wrong,
                    experiment_name='fixture', allow_partial_validation=True))['submitted'] is False
                before = len(submissions)
                def submit(*args, **kwargs):
                    # Both durable records exist BEFORE even this controlled external action.
                    effects = evidence(SimpleNamespace(_sci_specialist_policy=policy))['recorded_effects']
                    attempts = [row for row in effects if row.get('kind') != 'input_binding']
                    assert len(attempts) == 1 and attempts[0]['state'] == 'unknown'
                    assert any(r['kind'] == 'submission' and r['state'] == 'unknown'
                               for r in ReceiptStore().inspect()['records'])
                    submissions.append(args)
                    if outcome == 'exception':
                        raise ConnectionError('controlled transport loss after possible acceptance')
                    return 'fixture-job' if outcome == 'accepted' else None
                monkeypatch.setattr(tools, 'submit_request', submit)
                barrier = Barrier(2)
                def run(obj):
                    barrier.wait(5)
                    return json.loads(tools.handle_boltzmann_submit(job_name='Single_Point_Energy', experiment_data=payload(obj),
                        experiment_name='different-label-' + obj['receipt_id'], allow_partial_validation=True))
                with ThreadPoolExecutor(2) as pool:
                    futures = [pool.submit(copy_context().run, run, obj) for obj in objects]
                    results = [future.result(10) for future in futures]
                assert len(submissions) == before + 1
                assert sum(row['status'] == 'not_started' for row in results) == 1
                assert any(row['status'] == ('accepted' if outcome == 'accepted' else 'unknown') for row in results)
                # A restart-style fresh store still rejects the reserved work.
                again = json.loads(tools.handle_boltzmann_submit(job_name='Single_Point_Energy', experiment_data=payload(objects[0]),
                    experiment_name='another-name', allow_partial_validation=True))
                assert again['status'] == 'not_started' and len(submissions) == before + 1
                restored = SimpleNamespace(_sci_specialist_user_request='Recover the previous assignment.', _sci_specialist_snapshot={})
                prepare(restored, [{'specialist': 'worker'}], {'resume': assignment.id})
                assert restored._sci_specialist_assignment == assignment
                with specialist_scope(replace(policy, assignment=restored._sci_specialist_assignment)):
                    resumed = json.loads(tools.handle_boltzmann_submit(job_name='Single_Point_Energy',
                        experiment_data=payload(objects[0]), experiment_name='resumed', allow_partial_validation=True))
                    assert resumed['status'] == 'not_started' and len(submissions) == before + 1
                facts = evidence(SimpleNamespace(_sci_specialist_policy=policy))
                assert facts['assignment_id'] == assignment.id
                attempts = [row for row in facts['recorded_effects'] if row.get('kind') != 'input_binding']
                assert len(attempts) == 1
                assert attempts[0]['doc_id'] == ('fixture-job' if outcome == 'accepted' else None)
                seen_assignments.append(assignment.id)
                assert all(row.get('assignment_id') not in seen_assignments[:-1]
                           for row in ReceiptStore().inspect()['records'] if row.get('assignment_id') and home == homes[1])
    assert len(submissions) == 3


def test_retention_cleanup_does_not_reset_a_resumed_assignment_submission_limit(science_home,monkeypatch):
    from plugins.boltzmann import receipt_store as receipts,assignment_evidence
    now=[10000]
    monkeypatch.setattr(receipts,'time',SimpleNamespace(time=lambda:now[0]))
    parent=SimpleNamespace(_sci_specialist_user_request='One fixture attempt only.',_sci_specialist_snapshot={})
    prepare(parent,[{'specialist':'worker'}],{'tool_arguments':{'boltzmann_submit':{
        'job_name':'fixture','experiment_data':{'value':1}}},'max_submissions':{'fixture':1}})
    assignment=parent._sci_specialist_assignment
    policy=SpecialistPolicy('worker',str(science_home),'r',frozenset(),frozenset(),frozenset(),
        ('worker',),float('inf'),assignment=assignment)
    with specialist_scope(policy):
        store=ReceiptStore()
        attempt=store.begin_submission('fixture',[],'fixture',payload={'value':1})
        assignment_evidence.save(attempt,required=True,job_name='fixture',state='accepted',doc_id='fixture-job')
        store.accept_submission(attempt,'fixture-job')
        store.observe('fixture','fixture-job',{'job_name':'fixture','doc_id':'fixture-job',
            'status':'completed','job_terminal_confirmed':True})
        now[0]+=receipts.RETENTION_SECONDS+1
        store.cleanup()
        assert not store.inspect()['records']
    restored=SimpleNamespace(_sci_specialist_snapshot={})
    prepare(restored,[{'specialist':'worker'}],{'resume':assignment.id})
    with specialist_scope(replace(policy,assignment=restored._sci_specialist_assignment)):
        with pytest.raises(receipts.ReceiptStorageError,match='submission limit'):
            ReceiptStore().begin_submission('fixture',[],'replay',payload={'value':1})
