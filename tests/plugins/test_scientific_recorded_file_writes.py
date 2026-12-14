"""A file a specialist writes through the terminal is recorded like any other output.

Until now only files written with the file tool, or reported by executed code, were recorded, so
a file written from the terminal could not be handed to the next specialist. Files a command
changes while it runs are found by modification time under the directory it ran in and the
directories it named."""
import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from plugins.boltzmann.specialists.assignment import (
    evidence, persist, prepare, track_file_result, verified_artifacts)
from plugins.boltzmann.specialists.policy import SpecialistPolicy, specialist_scope
from plugins.boltzmann.specialists.writes import changed, command_roots
from plugins.boltzmann.host import profile_scope


@pytest.fixture
def project(science_home, monkeypatch, tmp_path):
    folder = tmp_path / 'project'
    (folder / 'data').mkdir(parents=True)
    monkeypatch.setenv('TERMINAL_CWD', str(folder))
    monkeypatch.setattr(Path, 'home', lambda: science_home)
    with profile_scope(science_home):
        parent = SimpleNamespace(_sci_specialist_user_request='Count the sequences and write the table.',
                                _sci_specialist_snapshot={})
        prepare(parent, [{'specialist': 'worker'}])
        persist(parent)
        assignment = parent._sci_specialist_assignment
    worker = SpecialistPolicy('worker', str(science_home), 'r', frozenset(), frozenset(), frozenset(),
                             ('worker',), float('inf'), assignment=assignment)
    return folder, assignment, worker


def terminal(command, * , before=0.03, after=0.03, write=None, exit_code=0):
    """Run a recorded terminal call around *write*, which creates or changes files."""
    started = time.time()
    time.sleep(before)
    if write:
        write()
    time.sleep(after)
    result = json.dumps({'output': 'done', 'exit_code': exit_code, 'error': None})
    return json.loads(track_file_result('terminal', result, duration_ms=int((time.time() - started) * 1000) + 120,
                                      args={'command': command}, session_id='session'))


def artifacts(worker):
    return [row for row in evidence(SimpleNamespace(_sci_specialist_policy=worker))['recorded_effects']
            if row.get('kind') == 'artifact']


def test_a_file_written_from_the_terminal_is_recorded_and_can_be_handed_over(project):
    folder, assignment, worker = project
    table = folder / 'data' / 'counts.csv'
    with specialist_scope(worker):
        result = terminal('python count.py', write=lambda: table.write_text('name,count\nheavy,16\n'))
        assert result['files_modified'] == [str(table)]
        assert verified_artifacts(assignment, [str(table)]) == (str(table),)
    recorded = artifacts(worker)
    assert [(row['path'], row['producer_tool'], row['producer_status'], row['discovery']) for row in recorded] == [
        (str(table), 'terminal', 'success', 'modified_during_call')]


def test_only_files_changed_while_the_command_ran_are_recorded(project):
    folder, assignment, worker = project
    old = folder / 'data' / 'old.csv'
    old.write_text('earlier work\n')
    earlier = time.time() - 60
    os.utime(old, (earlier, earlier))
    untouched = folder / 'data' / 'untouched.csv'
    untouched.write_text('never changed\n')
    os.utime(untouched, (earlier, earlier))
    fresh = folder / 'data' / 'new.csv'
    with specialist_scope(worker):
        result = terminal('python count.py', write=lambda: fresh.write_text('fresh\n'))
    assert result['files_modified'] == [str(fresh)]
    assert [row['path'] for row in artifacts(worker)] == [str(fresh)]


def test_a_directory_the_command_names_is_covered_even_outside_the_working_directory(project, tmp_path):
    folder, assignment, worker = project
    elsewhere = tmp_path / 'elsewhere'
    elsewhere.mkdir()
    report = elsewhere / 'report.md'
    with specialist_scope(worker):
        result = terminal(f'python count.py --out {elsewhere}', write=lambda: report.write_text('# report\n'))
    assert result['files_modified'] == [str(report)]
    assert verified_artifacts(assignment, [str(report)]) == (str(report),)


def test_a_file_outside_every_scanned_directory_is_not_recorded(project, tmp_path):
    folder, _, worker = project
    elsewhere = tmp_path / 'elsewhere'
    elsewhere.mkdir()
    report = elsewhere / 'report.md'
    with specialist_scope(worker):
        result = terminal('python count.py', write=lambda: report.write_text('# report\n'))
    assert 'files_modified' not in result
    assert artifacts(worker) == []


def test_a_symbolic_link_is_never_followed(project, tmp_path):
    folder, _, worker = project
    other = tmp_path / 'other'
    other.mkdir()
    (folder / 'link').symlink_to(other, target_is_directory=True)
    with specialist_scope(worker):
        result = terminal('python count.py', write=lambda: (other / 'hidden.csv').write_text('x\n'))
    assert 'files_modified' not in result


def test_a_failed_command_still_records_what_it_wrote(project):
    folder, _, worker = project
    partial = folder / 'data' / 'partial.csv'
    with specialist_scope(worker):
        result = terminal('python count.py', write=lambda: partial.write_text('half\n'), exit_code=1)
    assert result['files_modified'] == [str(partial)]
    assert artifacts(worker)[0]['producer_status'] == 'error'


def test_a_file_changed_by_a_later_command_keeps_its_history_and_a_later_change_is_detected(project):
    folder, assignment, worker = project
    out = folder / 'data' / 'out.csv'
    with specialist_scope(worker):
        terminal('python step1.py', write=lambda: out.write_text('v1\n'))
        terminal('python step2.py', write=lambda: out.write_text('v1\nv2\n'))
    recorded = artifacts(worker)
    assert len(recorded) == 1 and recorded[0]['previous_sha256']
    assert verified_artifacts(assignment, [str(out)]) == (str(out),)
    out.write_text('changed behind the run\n')
    with pytest.raises(ValueError, match='bytes changed'):
        verified_artifacts(assignment, [str(out)])


def test_code_that_reports_its_files_is_recorded_as_before_without_a_scan(project, monkeypatch):
    folder, assignment, worker = project
    from plugins.boltzmann.specialists import writes
    monkeypatch.setattr(writes, 'changed', lambda *args, **kwargs: pytest.fail('no scan is wanted'))
    report = folder / 'data' / 'reported.csv'
    report.write_text('r\n')
    with specialist_scope(worker):
        result = json.loads(track_file_result('execute_code', json.dumps({'status': 'success', 'files_modified': [str(report)]})))
    assert result['files_modified'] == [str(report)]
    assert verified_artifacts(assignment, [str(report)]) == (str(report),)
    assert artifacts(worker)[0]['producer_tool'] == 'execute_code'
    assert 'discovery' not in artifacts(worker)[0]


def test_command_roots_are_the_directories_a_command_names(tmp_path):
    data = tmp_path / 'data'
    data.mkdir()
    (data / 'in.pdb').write_text('ATOM\n')
    assert command_roots(f'python run.py {data}/in.pdb --n 3', str(tmp_path)) == [str(data)]
    assert command_roots('ls /tmp /var/log /usr/share', str(tmp_path)) == []
    assert command_roots('curl https://example.com/a/b/c.csv', str(tmp_path)) == []
    scratch = Path('/dev/shm') / 'scratch-directory-for-this-test'
    scratch.mkdir(exist_ok=True)
    assert command_roots(f'cp x {scratch}', str(tmp_path)) == [str(scratch)]  # shared memory is a scratch place
    assert command_roots('python run.py --n 3', str(tmp_path)) == []


def test_terminal_workdir_and_result_cwd_are_scanned(project, tmp_path):
    _, assignment, worker = project
    alt = tmp_path / 'alt_workdir'
    alt.mkdir()
    out1 = alt / 'from_workdir.csv'
    cd_dir = tmp_path / 'cd_target'
    cd_dir.mkdir()
    out2 = cd_dir / 'from_cd.csv'
    with specialist_scope(worker):
        started = time.time()
        time.sleep(0.03)
        out1.write_text('a,b\n1,2\n')
        res1 = json.loads(track_file_result(
            'terminal', json.dumps({'output': 'ok', 'exit_code': 0, 'error': None}),
            duration_ms=int((time.time() - started) * 1000) + 120,
            args={'command': 'python write.py', 'workdir': str(alt)}, session_id='session'))
        assert res1['files_modified'] == [str(out1)]
        assert verified_artifacts(assignment, [str(out1)]) == (str(out1),)

        started = time.time()
        time.sleep(0.03)
        out2.write_text('c,d\n3,4\n')
        res2 = json.loads(track_file_result(
            'terminal', json.dumps({'output': 'ok', 'exit_code': 0, 'error': None, 'cwd': str(cd_dir)}),
            duration_ms=int((time.time() - started) * 1000) + 120,
            args={'command': 'cd ../cd_target && python write.py'}, session_id='session'))
        assert res2['files_modified'] == [str(out2)]
        assert verified_artifacts(assignment, [str(out2)]) == (str(out2),)


def test_scanning_parent_of_agent_home_skips_internal_state_files(science_home, monkeypatch):
    monkeypatch.setenv('TERMINAL_CWD', str(science_home.parent))
    monkeypatch.setattr(Path, 'home', lambda: science_home.parent)
    with profile_scope(science_home):
        parent = SimpleNamespace(_sci_specialist_user_request='Write a result in the parent directory.',
                                _sci_specialist_snapshot={})
        prepare(parent, [{'specialist': 'worker'}])
        persist(parent)
        assignment = parent._sci_specialist_assignment
        worker = SpecialistPolicy('worker', str(science_home), 'r', frozenset(), frozenset(), frozenset(),
                                 ('worker',), float('inf'), assignment=assignment)
        out = science_home.parent / 'top_output.csv'
        internal = science_home / 'logs' / 'agent.log'
        internal.parent.mkdir(parents=True, exist_ok=True)
        with specialist_scope(worker):
            def write_both():
                out.write_text('x\n')
                internal.write_text('internal log\n')
            result = terminal('python run.py', write=write_both)
        assert str(out) in result.get('files_modified', [])
        assert str(internal) not in result.get('files_modified', [])


def test_the_scan_is_bounded(tmp_path):
    for index in range(5):
        (tmp_path / f'f{index}.txt').write_text('x' * index)
    assert len(changed([str(tmp_path)], time.time() - 3600)) == 5
    assert changed([str(tmp_path)], time.time() + 3600) == []
