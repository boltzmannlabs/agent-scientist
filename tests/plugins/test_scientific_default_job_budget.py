"""A specialist that runs a Boltzmann job needs one dispatch.

With no budget from the parent, each job may be submitted once and the first prepared payload is
frozen for the rest of the run. A budget the parent set still bounds the run, and a payload the
parent fixed up front still cannot be substituted. No request leaves the machine: the transport is
replaced by a recorder."""
import hashlib
import json
from types import SimpleNamespace

import pytest

from plugins.boltzmann import preflight, tools
from plugins.boltzmann.specialists.assignment import contract_of, evidence, persist, prepare
from plugins.boltzmann.specialists.policy import SpecialistPolicy, specialist_scope
from plugins.boltzmann.host import profile_scope

JOB = 'Random_Antibody_Generation'
PAYLOAD = {'n_samples': 20, 'file_format': 'csv'}


@pytest.fixture
def sent(science_home, monkeypatch):
    monkeypatch.setattr(tools, 'require_authorized', lambda: None)
    monkeypatch.setattr(tools, 'current_key', lambda: 'fixture-key')
    monkeypatch.setattr(preflight, 'current_key', lambda: 'fixture-key')
    monkeypatch.setattr(tools, 'time', SimpleNamespace(sleep=lambda _: None))
    submissions = []
    monkeypatch.setattr(tools, 'submit_request', lambda *args, **kwargs: submissions.append(args) or 'fixture-job')
    return submissions


def dispatch(home, contract=None, request='Generate candidate antibodies in one job.'):
    parent = SimpleNamespace(_sci_specialist_user_request=request, _sci_specialist_snapshot={})
    prepare(parent, [{'specialist': 'worker'}], contract)
    persist(parent)
    return parent._sci_specialist_assignment


def policy(home, assignment):
    return SpecialistPolicy('worker', str(home), 'r', frozenset(), frozenset(), frozenset(),
                           ('worker',), float('inf'), assignment=assignment)


def submit(**changes):
    return json.loads(tools.handle_boltzmann_submit(job_name=JOB, experiment_data={**PAYLOAD, **changes},
                                                   experiment_name='fixture', allow_partial_validation=True))


def test_the_first_submission_runs_the_job_and_fixes_its_payload(science_home, sent):
    with profile_scope(science_home):
        assignment = dispatch(science_home)
        worker = policy(science_home, assignment)
        with specialist_scope(worker):
            first = submit()
            assert first['status'] == 'accepted', first
            assert len(sent) == 1
            contract = contract_of(assignment)
            assert contract['max_submissions'] == {JOB: 1}
            assert contract['tool_arguments']['boltzmann_submit'] == [{'job_name': JOB, 'experiment_data': PAYLOAD}]
            # What the parent handed over is history, and stays as it was.
            assert json.loads(assignment.contract) == {'inputs': {}, 'tool_arguments': {}, 'max_submissions': {}}
            changed = submit(n_samples=32)
            assert changed['status'] == 'not_started' and changed['submitted'] is False
            assert 'conflict with the frozen assignment' in changed['error']
            assert submit()['status'] == 'not_started'
            assert len(sent) == 1
            # A restart-style resume inherits the frozen payload and the used-up budget.
            restored = SimpleNamespace(_sci_specialist_snapshot={})
            prepare(restored, [{'specialist': 'worker'}], {'resume': assignment.id})
            with specialist_scope(policy(science_home, restored._sci_specialist_assignment)):
                assert submit(n_samples=32)['status'] == 'not_started'
                assert submit()['status'] == 'not_started'
            assert len(sent) == 1
            attempts = [row for row in evidence(SimpleNamespace(_sci_specialist_policy=worker))['recorded_effects']
                        if row.get('attempt_id')]
            assert len(attempts) == 1 and attempts[0]['state'] == 'accepted'


def test_a_payload_that_fails_validation_is_not_frozen_so_the_corrected_one_runs(science_home, sent):
    with profile_scope(science_home):
        assignment = dispatch(science_home)
        with specialist_scope(policy(science_home, assignment)):
            # A wrong field name is refused by input validation, which must leave nothing frozen.
            wrong = json.loads(tools.handle_boltzmann_submit(job_name=JOB, experiment_data={'num_sequences': 20, 'file_format': 'csv'},
                                                         experiment_name='wrong', allow_partial_validation=True))
            assert wrong['status'] == 'not_started' and 'validation failed' in wrong['error'] and not sent
            assert contract_of(assignment)['tool_arguments'] == {}
            assert submit()['status'] == 'accepted' and len(sent) == 1
            assert contract_of(assignment)['tool_arguments']['boltzmann_submit'] == [{'job_name': JOB, 'experiment_data': PAYLOAD}]


def test_a_second_kind_of_job_also_runs_once_and_keeps_its_own_payload(science_home, sent, monkeypatch):
    def upload(*args, **kwargs):
        return 'fixture/upload-1.xyz'
    monkeypatch.setattr(tools, 'file_upload', upload)
    source = science_home / 'water.xyz'
    source.write_text('3\nwater\nO 0 0 0\nH 0 0 1\nH 1 0 0\n')
    with profile_scope(science_home):
        assignment = dispatch(science_home, request=f'Use this exact water file once: {source}')
        with specialist_scope(policy(science_home, assignment)):
            uploaded = json.loads(tools.handle_boltzmann_upload(local_path=str(source), job_name='Single_Point_Energy',
                                                          input_field='molecule_path', allow_partial_validation=True))
            assert uploaded['status'] == 'uploaded', uploaded

            def energy(**changes):
                payload = {'task_name': 'water', 'molecule_path': uploaded['s3_path'], 'method': 'B3LYP',
                          'basis': 'def2-TZVP', 'charge': 0, 'spin_multiplicity': '1', 'dispersion': 'D3BJ'}
                return json.loads(tools.handle_boltzmann_submit(job_name='Single_Point_Energy', experiment_data={**payload, **changes},
                                                           experiment_name='energy', allow_partial_validation=True))
            assert energy()['status'] == 'accepted', energy()
            assert submit()['status'] == 'accepted' and len(sent) == 2
            assert set(contract_of(assignment)['max_submissions']) == {JOB, 'Single_Point_Energy'}
            # Each job keeps its own payload: a changed one is refused for that job only.
            assert energy(charge=1)['status'] == 'not_started'
            assert submit(n_samples=32)['status'] == 'not_started'
            assert len(sent) == 2


def test_a_budget_the_parent_set_still_bounds_the_run(science_home, sent):
    with profile_scope(science_home):
        assignment = dispatch(science_home, {'max_submissions': {JOB: 1}})
        with specialist_scope(policy(science_home, assignment)):
            assert submit()['status'] == 'accepted' and len(sent) == 1
            assert submit()['status'] == 'not_started'
            other = json.loads(tools.handle_boltzmann_submit(job_name='Single_Point_Energy', experiment_data={'charge': 0},
                                                           experiment_name='fixture', allow_partial_validation=True))
            assert other['status'] == 'not_started' and other['submitted'] is False
            assert 'outside what the parent authorized' in other['error']
            assert len(sent) == 1


def test_a_budget_the_parent_set_allows_that_many_submissions_of_any_payload(science_home, sent):
    with profile_scope(science_home):
        assignment = dispatch(science_home, {'max_submissions': {JOB: 2}})
        with specialist_scope(policy(science_home, assignment)):
            assert submit()['status'] == 'accepted'
            different = json.loads(tools.handle_boltzmann_submit(job_name=JOB, experiment_data={**PAYLOAD, 'file_format': 'fasta'},
                                                               experiment_name='other', allow_partial_validation=True))
            assert different['status'] == 'accepted', different
            third = json.loads(tools.handle_boltzmann_submit(job_name=JOB, experiment_data={**PAYLOAD, 'file_format': 'pdb'},
                                                            experiment_name='third', allow_partial_validation=True))
            assert third['status'] == 'not_started' and len(sent) == 2
            assert contract_of(assignment)['tool_arguments'] == {}  # a budget alone fixes no payload


def test_a_payload_the_parent_fixed_cannot_be_substituted(science_home, sent):
    fixed = {'job_name': JOB, 'experiment_data': PAYLOAD}
    with profile_scope(science_home):
        assignment = dispatch(science_home, {'tool_arguments': {'boltzmann_submit': fixed}, 'max_submissions': {JOB: 1}})
        with specialist_scope(policy(science_home, assignment)):
            assert submit(n_samples=32)['status'] == 'not_started'
            assert submit()['status'] == 'accepted' and len(sent) == 1
            rules = contract_of(assignment)['tool_arguments']['boltzmann_submit']
            assert [rules] if isinstance(rules, dict) else rules == [fixed]


def test_a_file_the_user_named_is_uploaded_and_submitted_in_the_same_run(science_home, sent, monkeypatch):
    uploads = []

    def upload(*args, **kwargs):
        uploads.append(args)
        return f'fixture/upload-{len(uploads)}.xyz'
    monkeypatch.setattr(tools, 'file_upload', upload)
    source = science_home / 'water.xyz'
    original = '3\nwater\nO 0 0 0\nH 0 0 1\nH 1 0 0\n'
    source.write_text(original)
    with profile_scope(science_home):
        assignment = dispatch(science_home, request=f'Use this exact water file once: {source}')
        assert json.loads(assignment.contract)['inputs'] == {str(source): hashlib.sha256(original.encode()).hexdigest()}
        with specialist_scope(policy(science_home, assignment)):
            uploaded = json.loads(tools.handle_boltzmann_upload(local_path=str(source), job_name='Single_Point_Energy',
                                                              input_field='molecule_path', allow_partial_validation=True))
            assert uploaded['status'] == 'uploaded', uploaded
            payload = {'task_name': 'water', 'molecule_path': uploaded['s3_path'], 'method': 'B3LYP',
                       'basis': 'def2-TZVP', 'charge': 0, 'spin_multiplicity': '1', 'dispersion': 'D3BJ'}
            first = json.loads(tools.handle_boltzmann_submit(job_name='Single_Point_Energy', experiment_data=payload,
                                                           experiment_name='fixture', allow_partial_validation=True))
            assert first['status'] == 'accepted', first
            assert len(sent) == 1


def test_a_specialist_prepared_file_can_be_uploaded_and_submitted_in_one_pass(science_home, sent, monkeypatch):
    uploads = []
    monkeypatch.setattr(tools, 'file_upload', lambda *args, **kwargs: uploads.append(args) or f'fixture/upload-{len(uploads)}.xyz')
    prepared = science_home / 'prepared_water.xyz'
    prepared.write_text('3\nwater\nO 0 0 0\nH 0 0 1\nH 1 0 0\n')
    unrecorded = science_home / 'unrelated.xyz'
    unrecorded.write_text('3\nother\nO 0 0 0\nH 0 0 1\nH 0 1 0\n')
    from plugins.boltzmann.specialists.assignment import track_file_result
    with profile_scope(science_home):
        assignment = dispatch(science_home, request='Prepare a water geometry and run Single_Point_Energy.')
        with specialist_scope(policy(science_home, assignment)):
            # Before any file is written, uploading an unrecorded file on disk is refused.
            blocked = json.loads(tools.handle_boltzmann_upload(local_path=str(unrecorded), job_name='Single_Point_Energy',
                                                               input_field='molecule_path', allow_partial_validation=True))
            assert blocked['status'] == 'not_started' and not uploads
            # Writing the file during this run records it as an artifact; uploading it succeeds in one pass.
            track_file_result('write_file', json.dumps({'files_modified': [str(prepared)]}))
            uploaded = json.loads(tools.handle_boltzmann_upload(local_path=str(prepared), job_name='Single_Point_Energy',
                                                                input_field='molecule_path', allow_partial_validation=True))
            assert uploaded['status'] == 'uploaded', uploaded
            # Unrecorded files on disk remain refused even after another artifact exists.
            still_blocked = json.loads(tools.handle_boltzmann_upload(local_path=str(unrecorded), job_name='Single_Point_Energy',
                                                                     input_field='molecule_path', allow_partial_validation=True))
            assert still_blocked['status'] == 'not_started' and len(uploads) == 1
            payload = {'task_name': 'water', 'molecule_path': uploaded['s3_path'], 'method': 'B3LYP',
                       'basis': 'def2-TZVP', 'charge': 0, 'spin_multiplicity': '1', 'dispersion': 'D3BJ'}
            submitted = json.loads(tools.handle_boltzmann_submit(job_name='Single_Point_Energy', experiment_data=payload,
                                                                 experiment_name='fixture', allow_partial_validation=True))
            assert submitted['status'] == 'accepted', submitted
            assert len(sent) == 1


def test_unreadable_evidence_refuses_the_job(science_home, sent):
    with profile_scope(science_home):
        assignment = dispatch(science_home)
        (science_home / 'subagent-runs' / f'assignment-{assignment.id}.json').write_text('{not json')
        with specialist_scope(policy(science_home, assignment)):
            refused = submit()
        assert refused['status'] == 'not_started' and 'Assignment evidence is unreadable' in refused['error']
        assert not sent
