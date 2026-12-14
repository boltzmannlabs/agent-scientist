"""Immutable handoffs and bounded effect evidence for one specialist assignment."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import time
from types import SimpleNamespace
from uuid import uuid4

from plugins.boltzmann.host import get_home, mkdir_private, profile_scope
from utils import atomic_json_write

# Submissions allowed per Boltzmann job in one run when the parent sets no budget. The first
# submission of a job freezes its payload for the rest of the run (see freeze_submission).
DEFAULT_SUBMISSIONS = 1


@dataclass(frozen=True)
class Assignment:
    id: str
    home: str
    request: str
    contract: str

    def context(self):
        contract = json.loads(self.contract)
        budget = (''
                  if contract['max_submissions'] or contract['tool_arguments'] else
                  '\nNo submission budget was set for this assignment, so each Boltzmann job may be submitted '
                  f'{"once" if DEFAULT_SUBMISSIONS == 1 else str(DEFAULT_SUBMISSIONS) + " times"}: the first '
                  'submission of a job fixes its payload for the rest of the run.')
        return ("Original user assignment (inherited unchanged; parent handoffs cannot replace its inputs, "
                "parameters, limits or output requirements):\n" + self.request +
                "\n\nFrozen assignment contract:\n" + self.contract + budget +
                "\nExecute only your assigned part. Wait for dependent results before auditing. "
                "Use the exact returned job IDs and artifact paths, never nearby historical results. "
                "A worker timeout is not evidence that external work did not happen. Reconcile recorded "
                "effects before retrying or reporting no submissions/cost. Do not substitute inputs. "
                "The structured contract above is canonical; a checksum retyped in a parent's prose cannot "
                "replace it. Pass exact paths through artifacts rather than copying checksums into handoffs.")


def current_assignment():
    from plugins.boltzmann.specialists.policy import current_policy
    policy = current_policy()
    assignment = getattr(policy, 'assignment', None)
    return assignment if isinstance(assignment, Assignment) else None


def _rules(contract):
    rules = contract['tool_arguments'].get('boltzmann_submit', [])
    return [rules] if isinstance(rules, dict) else list(rules)


def frozen_rule(contract, job):
    """The payload a job's submissions must match, once one is frozen: a rule with that job's name and a payload."""
    return next((rule for rule in _rules(contract) if rule.get('job_name') == job
                and isinstance(rule.get('experiment_data'), dict) and rule['experiment_data']), None)


def contract_of(assignment):
    """The contract as it stands now: the saved record once the assignment exists, else the one the
    parent handed over. A job's first submission is frozen into the saved record, so readers inside
    a run must look there and not at the copy the run started with."""
    path = _path(assignment)
    try:
        row = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return json.loads(assignment.contract)
    return json.loads(row['contract'])


def freeze_submission(assignment, job, experiment_data):
    """Under the run's default, where the parent set neither budget nor payload: freeze a job's first
    prepared payload as its rule for the rest of the run, with the default budget. A payload already
    frozen is never replaced. Returns the contract as it stands afterwards."""
    from plugins.boltzmann.host import storage_lock
    path = _path(assignment)
    with profile_scope(assignment.home), storage_lock(path):
        row = (json.loads(path.read_text(encoding='utf-8')) if path.exists() else
               {'assignment_id': assignment.id, 'request': assignment.request,
                'contract': assignment.contract, 'effects': {}})
        contract = json.loads(row['contract'])
        if frozen_rule(contract, job) is None:
            contract['tool_arguments']['boltzmann_submit'] = _rules(contract) + [
                {'job_name': job, 'experiment_data': experiment_data}]
            contract['max_submissions'].setdefault(job, DEFAULT_SUBMISSIONS)
            row['contract'] = json.dumps(contract, sort_keys=True, allow_nan=False)
            atomic_json_write(path, row, mode=0o600)
    return contract


def _digest(path):
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def prepare(parent, tasks, contract=None):
    """Run before constructing any child. Independent parallel assignments remain supported."""
    from tools.delegate_tool_results import _CHILD_CONSTRUCTION_LOCK
    with _CHILD_CONSTRUCTION_LOCK:
        return _prepare(parent, tasks, contract)


def _check_resume(assignment, contract):
    """Redundant handoff assertions may confirm saved evidence, never replace it."""
    if set(contract) - {'resume', 'inputs', 'tool_arguments', 'max_submissions'}:
        raise ValueError('Resume accepts the saved assignment ID and optional unchanged input/parameter assertions only.')
    original = json.loads(assignment.contract)
    for key in ('tool_arguments', 'max_submissions'):
        if contract.get(key, {}) not in ({}, original[key]):
            raise ValueError('Resume cannot change saved execution parameters or limits. Pass assignment.resume only.')
    if 'inputs' in contract:
        verified_artifacts(assignment, contract['inputs'])

def _prepare(parent, tasks, contract):
    policy = getattr(parent, '_sci_specialist_policy', None)
    inherited = getattr(policy, 'assignment', None)
    if isinstance(inherited, Assignment):
        if isinstance(contract, dict) and contract.get('resume') == inherited.id:
            _check_resume(inherited, contract)
            parent._sci_specialist_assignment = inherited
            return
        if contract is not None and contract != {'resume': inherited.id} and json.dumps(contract, sort_keys=True) != inherited.contract:
            raise ValueError('Children cannot replace the frozen assignment contract. Return the mismatch to the parent.')
        parent._sci_specialist_assignment = inherited
        return
    request = getattr(parent, '_sci_specialist_user_request', '')
    request = request if isinstance(request, str) else ''
    explicit = re.match(r'\s*Use my saved specialist ([\w-]+) for this assignment through sci_specialist_run\b', request, re.I)
    if explicit and len(tasks) == 1 and not tasks[0].get('specialist'):
        tasks[0]['specialist'] = explicit[1].casefold()
    if not any(task.get('specialist') for task in tasks):
        if explicit:
            raise ValueError(f'This assignment explicitly selects {explicit[1]}. Dispatch that specialist once.')
        if contract is not None:
            raise ValueError('Assignment contracts require specialist. Choose a saved specialist; '
                             'ordinary delegation without an assignment contract is unchanged.')
        return
    snapshot = getattr(parent, '_sci_specialist_snapshot', {})
    selected = {task.get('specialist') for task in tasks}
    for name in selected:
        pending = list(getattr(snapshot.get(name), 'children', ()))
        visited = {name}
        while pending:
            child = pending.pop()
            if child in visited:
                continue
            if child in selected:
                raise ValueError('Do not dispatch a specialist and its descendants in parallel. Start the root '
                                 'specialist once; it delegates its own approved subtasks.')
            visited.add(child)
            pending.extend(getattr(snapshot.get(child), 'children', ()))
    if explicit and (len(tasks) != 1 or tasks[0].get('specialist') != explicit[1].casefold()):
        raise ValueError(f'This assignment explicitly selects {explicit[1]}. Dispatch that specialist once.')
    if contract is not None and any(not task.get('specialist') for task in tasks):
        raise ValueError('All tasks sharing an assignment contract must select a saved specialist.')
    existing = getattr(parent, '_sci_specialist_assignment', None)
    if isinstance(existing, Assignment):
        if contract is None:
            return
    if contract is None:
        from plugins.boltzmann.specialists.inputs import approved_paths
        supplied = approved_paths(SimpleNamespace(sources=(), source_manifest=''), request)
        contract = {'inputs': [path for path in supplied if Path(path).is_file()]}
    if isinstance(contract, dict) and 'resume' in contract:
        identity = contract['resume']
        if isinstance(existing, Assignment):
            if identity == existing.id:
                _check_resume(existing, contract)
                return
            raise ValueError('This turn already owns an assignment. Do not replace it with another assignment ID.')
        if not isinstance(identity, str) or not re.fullmatch(r'[a-f0-9]{32}', identity):
            raise ValueError('resume must name an existing assignment ID from this profile\'s run history.')
        restored = Assignment(identity, str(get_home().resolve()), '', '')
        row = json.loads(_path(restored).read_text(encoding="utf-8-sig"))
        if row['assignment_id'] != identity:
            raise ValueError('Assignment evidence identity does not match.')
        restored = Assignment(identity, restored.home, row['request'], row['contract'])
        _check_resume(restored, contract)
        parent._sci_specialist_assignment = restored
        return
    if not isinstance(contract, dict) or set(contract) - {'inputs', 'tool_arguments', 'max_submissions'}:
        raise ValueError('assignment accepts inputs, tool_arguments and max_submissions only.')
    inputs = contract.get('inputs', [])
    arguments = contract.get('tool_arguments', {})
    limits = contract.get('max_submissions', {})
    if (not isinstance(inputs, list) or not all(isinstance(p, str) for p in inputs)
            or not isinstance(arguments, dict) or not all(isinstance(k, str) and
                (isinstance(v, dict) or isinstance(v, list) and v and all(isinstance(r, dict) for r in v))
                for k, v in arguments.items())
            or not isinstance(limits, dict) or not all(isinstance(k, str) and type(v) is int and v > 0 for k, v in limits.items())):
        raise ValueError('Invalid assignment inputs, tool_arguments or positive submission limits.')
    if limits:
        # A budget may name a job before its payload is known: the specialist's first submission
        # freezes the payload (freeze_submission). A payload given here must still be honoured.
        from science_layer.specialist_children import hierarchy_depth
        from tools.delegate_tool_config import _get_max_spawn_depth, _get_orchestrator_enabled
        for task in tasks:
            item = snapshot.get(task.get('specialist'))
            if item and item.children:
                required = hierarchy_depth(item, snapshot)
                if not _get_orchestrator_enabled() or required > _get_max_spawn_depth():
                    raise ValueError('The reviewed hierarchy exceeds this profile\'s delegation limits. '
                                     'Review Approved children in /Update_subagent before execution; no task started.')
    pinned = {}
    for raw in inputs:
        path = Path(raw).expanduser().resolve(strict=True)
        if not path.is_file() or path.stat().st_size > 256 * 1024 * 1024:
            raise ValueError('Assignment inputs must be regular files of at most 256 MiB.')
        pinned[str(path)] = _digest(path)
    frozen = json.dumps({'inputs': pinned, 'tool_arguments': arguments, 'max_submissions': limits}, sort_keys=True, allow_nan=False)
    if len(frozen) > 64000 or len(request) > 128000:
        raise ValueError('Assignment contract is too large; keep data in input files.')
    if isinstance(existing, Assignment):
        if frozen == existing.contract:
            return
        path = _path(existing)
        from plugins.boltzmann.host import storage_lock
        with storage_lock(path):
            row = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {'effects': {}}
            original = json.loads(existing.contract)
            if original['tool_arguments'] or original['max_submissions'] or any(
                    effect.get('kind') != 'artifact' for effect in row['effects'].values()):
                raise ValueError('This assignment already has a frozen contract. Reuse it; do not change inputs mid-run.')
            if any(pinned.get(p, digest) != digest for p, digest in original['inputs'].items()):
                raise ValueError('A registered input changed. Preserve the original input bytes before continuing.')
            pinned = {**original['inputs'], **pinned}
            frozen = json.dumps({'inputs': pinned, 'tool_arguments': arguments, 'max_submissions': limits},
                                sort_keys=True, allow_nan=False)
            if len(frozen) > 64000:
                raise ValueError('Assignment contract is too large; keep data in input files.')
            assignment = Assignment(existing.id, existing.home, existing.request, frozen)
            if path.exists():
                row['contract'] = frozen
                atomic_json_write(path, row, mode=0o600)
        parent._sci_specialist_assignment = assignment
        return
    assignment = Assignment(uuid4().hex, str(get_home().resolve()), request, frozen)
    parent._sci_specialist_assignment = assignment


def persist(parent):
    """Only validated dispatches create durable assignment records."""
    assignment = getattr(parent, '_sci_specialist_assignment', None)
    if not isinstance(assignment, Assignment):
        return
    path = _path(assignment)
    from plugins.boltzmann.host import storage_lock
    with profile_scope(assignment.home), storage_lock(path):
        if not path.exists():
            atomic_json_write(path, {'assignment_id': assignment.id, 'request': assignment.request,
                                    'contract': assignment.contract, 'effects': {}}, mode=0o600)


def check_arguments(name, arguments):
    assignment = current_assignment()
    if assignment is None:
        return None
    contract = contract_of(assignment)
    expected = contract['tool_arguments'].get(name)
    from plugins.boltzmann.specialists.assignment_bindings import bound_argument
    rows = None

    def matches(expected, actual, path=()):
        nonlocal rows
        if (isinstance(expected, str) and expected.startswith('<') and expected.endswith('>')
                or isinstance(expected, dict) and set(expected) == {'$input'}):
            if rows is None:
                location = _path(assignment)
                rows = list(json.loads(location.read_text())['effects'].values()) if location.exists() else []
            return bound_argument(expected, actual, tool=name, path=path, arguments=arguments,
                                  contract=contract, effects=rows)
        if isinstance(expected, dict):
            return isinstance(actual, dict) and all(k in actual and matches(v, actual[k], (*path, k)) for k, v in expected.items())
        if type(expected) in (int, float) and type(actual) in (int, float):
            return expected == actual
        return type(expected) is type(actual) and expected == actual

    rules = (expected if isinstance(expected, list) else [expected]) if expected is not None else []
    job = arguments.get('job_name')
    if name == 'boltzmann_submit' and job is not None:
        # A frozen payload binds the job it names; another job answers to its own rule.
        rules = [rule for rule in rules if isinstance(rule, dict) and rule.get('job_name') == job]
    if rules and not any(matches(rule, arguments) for rule in rules):
        return 'Tool arguments conflict with the frozen assignment. No action started; preserve the original inputs and parameters.'
    return None


def check_input(path, digest):
    assignment = current_assignment()
    if assignment is None:
        return None
    parent = json.loads(assignment.contract)
    pinned = parent['inputs']
    original = pinned.get(str(Path(path).expanduser().resolve()))
    if original is not None and original != digest:
        return 'A frozen input file changed. Preserve its original bytes and use a new path for derived data. No upload started.'
    if digest in pinned.values():
        return None
    from plugins.boltzmann.specialists.policy import current_policy
    rows = evidence(SimpleNamespace(_sci_specialist_policy=current_policy())).get('recorded_effects', [])
    if any(row.get('kind') == 'artifact' and row.get('sha256') == digest for row in rows):
        # When the parent fixed no tool_arguments (one-pass execution), files prepared during this
        # assignment may be uploaded directly. When tool_arguments were fixed up front, only
        # outputs produced after a confirmed prior job may replace pinned inputs.
        if not parent['tool_arguments'] or any(row.get('terminal_confirmed') is True for row in rows):
            return None
    return 'Upload does not match a frozen input or a recorded result of a confirmed prior step. No upload started.'


def record_artifacts(paths, *, replace_existing=False, **provenance):
    for raw in paths:
        path = Path(raw).expanduser().resolve(strict=True)
        if not path.is_file() or path.stat().st_size > 256 * 1024 * 1024:
            raise ValueError('Artifact cannot be verified within the 256 MiB inspection budget.')
        record_effect('artifact:' + hashlib.sha256(str(path).encode()).hexdigest(), replace_artifact=replace_existing,
                      kind='artifact', path=str(path), sha256=_digest(path), **provenance)


def verified_artifacts(assignment, paths):
    """A handoff can include unchanged frozen inputs and this assignment's recorded outputs."""
    if not isinstance(paths, list) or not all(isinstance(p, str) for p in paths):
        raise ValueError('artifacts must be a list of exact input or output file paths.')
    path = _path(assignment)
    rows = json.loads(path.read_text())['effects'].values() if path.exists() else []
    outputs = {row['path']: row['sha256'] for row in rows if row.get('kind') == 'artifact'}
    # An input recorded again as an artifact cannot replace its original frozen digest.
    outputs.update(json.loads(assignment.contract).get('inputs', {}))
    result = []
    for raw in paths:
        try:
            target = Path(raw).expanduser().resolve(strict=True)
        except OSError as exc:
            raise ValueError(f'Dependent artifact is unavailable: {raw}. Restore this exact file before delegation.') from exc
        if str(target) not in outputs:
            raise ValueError(f'Dependent artifact is not a frozen input or recorded output of this assignment: {target}. '
                             'Pass its recorded exact path; do not substitute historical files.')
        if not target.is_file() or _digest(target) != outputs[str(target)]:
            raise ValueError(f'Dependent artifact bytes changed: {target}. Restore the original bytes; '
                             'keep the remaining verified paths in artifacts.')
        result.append(str(target))
    return tuple(result)


def artifact_snapshot(paths):
    return tuple((path, _digest(Path(path))) for path in paths)


def _path(assignment):
    root = Path(assignment.home) / 'subagent-runs'
    if root.is_symlink():
        raise ValueError('Assignment evidence directory must not be a symbolic link.')
    with profile_scope(assignment.home):
        mkdir_private(root)
    path = root / f'assignment-{assignment.id}.json'
    if path.is_symlink():
        raise ValueError('Assignment evidence must not be a symbolic link.')
    return path


def record_effect(identity, *, replace_artifact=False, **facts):
    """Only explicit, credential-free facts supplied by the executing adapter belong here."""
    assignment = current_assignment()
    if assignment is None:
        return
    from plugins.boltzmann.host import storage_lock
    path = _path(assignment)
    with profile_scope(assignment.home), storage_lock(path):
        row = json.loads(path.read_text()) if path.exists() else {'assignment_id': assignment.id,
            'request': assignment.request, 'contract': assignment.contract, 'effects': {}}
        previous = row['effects'].get(identity, {})
        if previous.get('kind') == 'artifact' and previous.get('sha256') != facts.get('sha256'):
            if not replace_artifact or not previous.get('native_write'):
                raise ValueError('A recorded artifact changed. Preserve the original output; write derived data to a new path.')
            facts['previous_sha256'] = [*previous.get('previous_sha256', []), previous['sha256']]
        row['effects'][identity] = {**row['effects'].get(identity, {}), **facts}
        if len(json.dumps(row)) > 1024 * 1024:
            raise ValueError('Assignment evidence reached its 1 MiB limit. Reconcile existing effects before continuing.')
        atomic_json_write(path, row, mode=0o600)


def track_file_result(name, result, **hook):
    """Record the files a tool reports, and the files a command changed while it ran, so a
    hand-off never depends on which tool wrote the file."""
    if name not in {'write_file', 'patch', 'execute_code', 'terminal'} or current_assignment() is None:
        return result
    try:
        data = json.loads(result) if isinstance(result, str) else result
    except ValueError:
        return result
    if not isinstance(data, dict):
        return result
    files = data.get('files_modified')
    if name == 'execute_code':
        if data.get('status') not in {'success', 'error'}:
            return result
    elif data.get('error'):
        return result
    scanned = False
    if not files and name in {'execute_code', 'terminal'}:
        data = _record_changed_files(name, data, hook)
        files = data.get('files_modified')
        scanned = bool(files)
    if not files:
        return result
    if not scanned:
        try:
            if not isinstance(files, list) or not all(isinstance(p, str) and Path(p).is_absolute() for p in files):
                raise ValueError('Return files_modified as a list of absolute output paths.')
            if name == 'execute_code':
                from tools.terminal_tool import _get_env_config
                if _get_env_config()['env_type'] != 'local':
                    raise ValueError('Code output provenance requires files on the owning local filesystem.')
            record_artifacts(files, replace_existing=True, native_write=True,
                             producer_tool=name, producer_status=data.get('status', 'success'))
            data['files_modified'] = files
        except (OSError, ValueError, RuntimeError) as exc:
            data['assignment_evidence_warning'] = ('Tool completed, but artifact evidence failed (' +
                type(exc).__name__ + '). Preserve the file and reconcile before using it downstream. '
                'Return files_modified as absolute paths on the owning local filesystem; do not repeat completed analysis.')
    return json.dumps(data) if isinstance(result, str) else data


def _record_changed_files(name, data, hook):
    """Files a command changed while it ran: found by modification time under the directory it ran
    in and the directories it named. Only on the owning machine, where the files can be verified."""
    from .writes import changed, command_roots
    try:
        from tools import terminal_tool
        environment = terminal_tool._get_env_config()
        if environment['env_type'] != 'local':
            return data
        started = time.time() - max(hook.get('duration_ms') or 0, 0) / 1000 - 0.05
        args = hook.get('args') if isinstance(hook.get('args'), dict) else {}
        session_cwd = None
        task_key = hook.get('task_id') or hook.get('session_id')
        if task_key:
            overrides = getattr(terminal_tool, 'resolve_task_overrides', None)
            if callable(overrides):
                session_cwd = (overrides(task_key) or {}).get('cwd')
            if not session_cwd:
                getter = getattr(terminal_tool, 'get_session_cwd', None)
                if callable(getter):
                    session_cwd = getter(task_key)
        default_cwd = session_cwd or environment.get('cwd') or os.getcwd()
        workdir = args.get('workdir') if name == 'terminal' and isinstance(args.get('workdir'), str) and args.get('workdir').strip() else None
        if workdir:
            wpath = Path(os.path.expanduser(workdir))
            workdir = str((wpath if wpath.is_absolute() else Path(default_cwd) / wpath).resolve())
        result_cwd = data.get('cwd') if name == 'terminal' and isinstance(data.get('cwd'), str) and data.get('cwd').strip() else None
        base_cwd = workdir or result_cwd or default_cwd
        agent_home = Path(get_home()).resolve()
        roots = []
        for candidate in (workdir, result_cwd, default_cwd):
            if not candidate:
                continue
            try:
                resolved = Path(candidate).resolve()
            except OSError:
                continue
            # The agent's own home changes for reasons unrelated to a command; only the places a
            # command writes results into are scanned there.
            expanded = [str(resolved / part) for part in ('workspace', 'outputs')] if resolved == agent_home else [str(resolved)]
            for folder in expanded:
                if folder not in roots:
                    roots.append(folder)
        command = args.get('command', '') if name == 'terminal' else ''
        files = changed([*roots, *command_roots(command, base_cwd)], started, exclude=(str(agent_home),))
        if not files:
            return data
        status = ('success' if data.get('exit_code', 0) == 0 else 'error') if name == 'terminal' else data.get('status', 'success')
        record_artifacts(files, replace_existing=True, native_write=True, producer_tool=name,
                         producer_status=status, discovery='modified_during_call')
        data['files_modified'] = files
    except (OSError, ValueError, RuntimeError) as exc:
        data['assignment_evidence_warning'] = ('Tool completed, but artifact evidence failed (' +
            type(exc).__name__ + '). Preserve the file and reconcile before using it downstream. '
            'Return files_modified as absolute paths on the owning local filesystem; do not repeat completed analysis.')
    return data


def evidence(child):
    policy = getattr(child, '_sci_specialist_policy', None)
    assignment = getattr(policy, 'assignment', None)
    if not isinstance(assignment, Assignment):
        return {}
    try:
        path = _path(assignment)
        row = json.loads(path.read_text()) if path.exists() else {'effects': {}}
        return {'assignment_id': assignment.id, 'recorded_effects': list(row['effects'].values()),
                'recovery_note': 'Assignment-wide evidence, including sibling/descendant work. A timeout or empty '
                                 'record does not prove no remote side effects. Reconcile pending/unknown attempts; '
                                 'never infer zero cost or resubmit from a missing child summary.'}
    except (OSError, ValueError, KeyError) as exc:
        return {'assignment_id': assignment.id, 'evidence_error': type(exc).__name__,
                'recovery_note': 'Effect evidence unavailable. Outcome is unresolved; do not resubmit or claim no side effects.'}
