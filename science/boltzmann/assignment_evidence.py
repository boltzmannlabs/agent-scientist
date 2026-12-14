"""Connect scientific effects to the existing specialist run evidence."""
from plugins.boltzmann.specialists.assignment import (
    check_arguments, contract_of, current_assignment, freeze_submission, frozen_rule, record_effect)
import json
import hashlib
from plugins.boltzmann.specialists.assignment import evidence
from plugins.boltzmann.specialists.policy import current_policy
from types import SimpleNamespace
import time
from .receipt_store import ReceiptStorageError


def _not_started(message, tool):
    return {'error': message, 'status': 'not_started', 'submitted': False,
            **({'uploaded': False} if tool == 'boltzmann_upload' else {})}


def check(tool, arguments):
    assignment = current_assignment()
    if assignment is not None and tool in {'boltzmann_submit', 'boltzmann_upload'}:
        unauthorized = authorize(assignment, tool, arguments)
        if unauthorized:
            return unauthorized
    mismatch = check_arguments(tool, arguments)
    if mismatch:
        return {'error': mismatch, 'status': 'not_started', 'submitted': False, 'safe_to_retry': False}
    return None


def authorize(assignment, tool, arguments):
    """A job runs inside its budget.

    The parent may set that budget, and may fix payloads up front. When it set neither, the run's
    default applies: each job may be submitted once, and its first payload that passes input validation
    is frozen into the assignment (admit_payload). So a specialist that runs a job needs no separate
    planning pass, while a task the parent bounded stays bounded."""
    job = arguments.get('job_name')
    try:
        parent = json.loads(assignment.contract)  # what the parent authorized
        contract = contract_of(assignment)  # includes payloads frozen during this run
    except (OSError, ValueError, KeyError, TypeError) as error:
        return _not_started('Assignment evidence is unreadable (' + type(error).__name__ + '). Preserve '
                           'existing jobs and reconcile it before submitting; no upload or job started.', tool)
    limited = bool(parent['tool_arguments'] or parent['max_submissions'])
    if job not in contract['max_submissions'] and limited:
        return _not_started('This job is outside what the parent authorized for this assignment. Return the '
                           'prepared specification (job_name and experiment_data) to the parent so it can '
                           'dispatch again with a budget for it; no upload or job started.', tool)
    if tool == 'boltzmann_upload' and not contract['inputs'] and not any(row.get('kind') == 'artifact' for row in effects()):
        return {'error': 'No input file is frozen or recorded for this assignment yet. Use a file supplied in the '
                         'request, or write the prepared input file in this run before uploading. No upload started.',
                'status': 'not_started', 'uploaded': False}
    return None


def admit_payload(job, payload):
    """Called once input validation has accepted a payload and before the job is reserved.

    A payload the parent fixed must match. Under the run's default, where the parent fixed none, the
    first accepted payload becomes the job's rule for the rest of the run; a payload that failed validation is never frozen, so a corrected one still goes through."""
    assignment = current_assignment()
    if assignment is None or not isinstance(payload, dict) or not payload:
        return None
    try:
        parent = json.loads(assignment.contract)
        contract = contract_of(assignment)
    except (OSError, ValueError, KeyError, TypeError) as error:
        return _not_started('Assignment evidence is unreadable (' + type(error).__name__ + '). Preserve '
                           'existing jobs and reconcile it before submitting; no upload or job started.', 'boltzmann_submit')
    if not (parent['tool_arguments'] or parent['max_submissions']) and frozen_rule(contract, job) is None:
        try:
            freeze_submission(assignment, job, payload)
        except (OSError, ValueError, RuntimeError, TypeError) as error:
            return _not_started('The job\'s payload could not be recorded in the assignment (' + type(error).__name__ + '); no job started.', 'boltzmann_submit')
    mismatch = check_arguments('boltzmann_submit', {'job_name': job, 'experiment_data': payload})
    if mismatch:
        return {'error': mismatch, 'status': 'not_started', 'submitted': False, 'safe_to_retry': False}
    return None


def stopped():
    from tools.interrupt import is_interrupted
    policy = current_policy()
    return is_interrupted() or (policy is not None and time.monotonic() >= policy.deadline)


def save(attempt, *, required=False, **facts):
    if not attempt or current_assignment() is None:
        return None
    try:
        record_effect(attempt, attempt_id=attempt, **facts)
    except (OSError, ValueError, RuntimeError) as exc:
        message = ('Assignment evidence could not be saved (' + type(exc).__name__ + '). '
                   'Reconcile the reserved receipt and any returned job ID; do not resubmit.')
        if required:
            raise ReceiptStorageError(message) from exc
        return message
    return None


def effects():
    row = evidence(SimpleNamespace(_sci_specialist_policy=current_policy()))
    if row.get('evidence_error'):
        raise ReceiptStorageError('Assignment evidence is unreadable. Preserve existing jobs and reconcile it before continuing.')
    return row.get('recorded_effects', [])


def tracked_job(job, doc):
    assignment = current_assignment()
    if assignment is None or not contract_of(assignment)['max_submissions']:
        return True  # Informational reconciliation may inspect previously submitted jobs.
    return any(row.get('job_name') == job and row.get('doc_id') == doc for row in effects())


def artifact_key(url):
    return hashlib.sha256(url.encode()).hexdigest()


def observe_outputs(job, doc, result):
    if current_assignment() is None or not isinstance(result, dict):
        return None
    references = set()

    def visit(value):
        if isinstance(value, str) and value.startswith(('https://', 'http://')):
            references.add(artifact_key(value))
        elif isinstance(value, dict):
            for item in value.values():
                visit(item)
        elif isinstance(value, list):
            for item in value:
                visit(item)

    visit(result)
    for row in effects():
        if row.get('job_name') == job and row.get('doc_id') == doc:
            return save(row['attempt_id'], artifact_refs=sorted(references))
    return None


def download_origin(url):
    assignment = current_assignment()
    if assignment is None or not contract_of(assignment)['max_submissions']:
        return {}
    for row in effects():
        if artifact_key(url) in row.get('artifact_refs', []):
            return {'job_name': row['job_name'], 'doc_id': row['doc_id']}
    raise ReceiptStorageError('Download is not an output of a job recorded for this assignment. '
                              'Poll the accepted job and use its exact returned artifact reference; no download started.')
