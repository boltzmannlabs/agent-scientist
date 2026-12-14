"""The ledger of a curriculum run: one goal, adaptive subgoals, and LLM-as-a-Judge gates.

Every function here takes the run folder as a Path. `snapshot` rebuilds the run's state from the
append-only ledger; the mutating functions check the snapshot, append one event and rewrite the
derived files. Nothing else may write into a run folder.
"""
from __future__ import annotations

import fcntl
import json
import os
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = 'sci-curriculum/1'
STATES = {'running', 'paused', 'accomplished', 'stopped', 'exhausted', 'blocked'}
ENDING = {'accomplished', 'stopped', 'exhausted', 'blocked'}
VERDICTS = {'passed', 'partial', 'failed', 'accomplished', 'stop_blocked'}
DEFAULT_BUDGET = {'subgoals': 6, 'consecutive_failures': 3}
DEFAULT_JOBS = 'ask'
AMENDABLE = {'goal', 'budget', 'jobs'}
TEXT_LIMIT = 1600
TITLE_LIMIT = 200
RUN_FILES = ('goal.json', 'ledger.jsonl', 'status.json', 'subgoals.jsonl', 'judgments.jsonl', 'evidence.jsonl')
# Never accepted as evidence or artifacts, whatever a step claims them to be.
PRIVATE_NAMES = {'.env', 'auth.json', 'credentials.json', 'credentials', 'token.json', 'secrets.json',
                 'id_rsa', 'id_ed25519'}
PRIVATE_FOLDERS = {'.ssh', '.gnupg', '.aws'}


def _now() -> str:
    """UTC, always: the terminal and the agent's own processes may run in different time zones."""
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _home():
    from plugins.boltzmann.host import get_home
    return get_home()


def _text(value: Any) -> str:
    return str(value).strip() if isinstance(value, str) else ''


def _atomic_write(path: Path, data: bytes, mode: int = 0o600) -> None:
    from plugins.boltzmann.host import atomic_write_bytes
    atomic_write_bytes(Path(path), data, mode=mode, fsync_dir=True)


def _write_json(path: Path, value: Any) -> None:
    _atomic_write(Path(path), json.dumps(value, indent=1, ensure_ascii=False).encode('utf-8') + b'\n')


def _transient_write(path: Path, data: bytes) -> None:
    """Replace a derived file in one step without making it durable; rebuilt from the ledger."""
    path = Path(path)
    temporary = path.with_name(f'.{path.name}.{os.getpid()}.tmp')
    handle = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(handle, 'wb') as stream:
            stream.write(data)
        os.replace(temporary, path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def runs_root(home=None) -> Path:
    """Where the profile's curriculum runs live."""
    return Path(home or _home()).resolve() / 'outputs' / 'curriculum'


def new_run_id(now: datetime | None = None) -> str:
    return f'{(now or datetime.now().astimezone()):%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}'


def is_run(path: Path) -> bool:
    path = Path(path)
    return (path / 'goal.json').is_file() and (path / 'ledger.jsonl').is_file()


def list_runs(home=None) -> list[Path]:
    root = runs_root(home)
    if not root.is_dir():
        return []
    return sorted((p for p in root.iterdir() if p.is_dir() and is_run(p)), key=lambda p: p.name)


def find_run(ref: str | Path = 'latest', home=None) -> Path:
    """A run folder from its id, a unique prefix of it, a path, or `latest`."""
    if isinstance(ref, Path) or (isinstance(ref, str) and '/' in ref):
        path = Path(ref).expanduser()
        if not is_run(path):
            raise ValueError(f'{path} is not a curriculum run')
        return path.resolve()
    runs = list_runs(home)
    if not runs:
        raise ValueError('no curriculum run exists yet; start one with /curriculum <goal>')
    ref = str(ref or 'latest')
    if ref == 'latest':
        return runs[-1]
    hits = [p for p in runs if p.name == ref or p.name.startswith(ref)]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        raise ValueError(f'no run matches {ref!r}; runs: ' + ', '.join(p.name for p in runs[-5:]))
    raise ValueError(f'{ref!r} matches several runs: ' + ', '.join(p.name for p in hits))


# --------------------------------------------------------------------- validation

def goal_problems(spec: dict[str, Any]) -> list[str]:
    """Everything missing or invalid in a curriculum goal specification."""
    problems: list[str] = []

    def need(condition: Any, message: str) -> None:
        if not condition:
            problems.append(message)

    goal = _text(spec.get('goal'))
    need(bool(goal), 'the goal is required')
    need(len(goal) <= TEXT_LIMIT, f'the goal must be at most {TEXT_LIMIT} characters')

    budget = spec.get('budget') if isinstance(spec.get('budget'), dict) else {}
    subgoals = budget.get('subgoals')
    need(isinstance(subgoals, int) and not isinstance(subgoals, bool) and 1 <= subgoals <= 50,
         'the budget needs a whole number of subgoals between 1 and 50')
    failures = budget.get('consecutive_failures')
    need(isinstance(failures, int) and not isinstance(failures, bool) and 1 <= failures <= 20,
         'the budget needs a whole number of consecutive failures between 1 and 20')

    need(spec.get('jobs') in {'ask', 'budget'},
         'jobs must be "ask" (confirm every job with the user) or "budget" (jobs inside the budget are approved)')
    return problems


def evidence_problem(path: Any) -> str | None:
    """Why a file cannot be recorded as an artifact, or None when it can."""
    name = _text(path)
    if not name:
        return 'an artifact entry needs a path'
    file = Path(name).expanduser()
    try:
        shown = file.resolve()              # a symlink named like a result must not smuggle a private file
    except OSError:
        shown = file
    if shown.name in PRIVATE_NAMES or shown.name.startswith('.env') or PRIVATE_FOLDERS & set(shown.parts):
        return f'{shown.name} is a private file, not an artifact'
    if not file.is_file():
        return f'artifact file not found: {file}'
    return None


# --------------------------------------------------------------------- replay

def _read_ledger(run: Path) -> list[dict[str, Any]]:
    path = Path(run) / 'ledger.jsonl'
    events: list[dict[str, Any]] = []
    if not path.is_file():
        raise ValueError(f'{path.parent} is not a curriculum run: ledger.jsonl is missing')
    for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip():
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError as error:
            raise ValueError(f'{path} line {number} is not valid JSON: {error}') from error
    if not events or events[0].get('event') != 'run.created':
        raise ValueError(f'{path} does not start with run.created')
    return events


def snapshot(run: Path) -> dict[str, Any]:
    """Everything true about a curriculum run right now, rebuilt from its ledger."""
    run = Path(run)
    spec: dict[str, Any] = {}
    versions: list[dict[str, Any]] = []
    state, blocker, stop_reason, state_reason = 'running', None, None, ''
    subgoals: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    judgments: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    notes: list[dict[str, Any]] = []
    steers: dict[str, dict[str, Any]] = {}
    streak = 0
    goal_accomplished = False
    latest_winners: list[dict[str, Any]] = []
    for event in _read_ledger(run):
        kind, data, at = event.get('event'), event.get('data') or {}, event.get('at')
        if kind == 'run.created':
            spec = data['goal']
            versions.append({'version': spec['version'], 'at': at, 'steer': None, 'reason': 'run created', 'changes': {}})
        elif kind == 'goal.amended':
            before_goal = spec.get('goal')
            spec = data['goal']
            if spec.get('goal') != before_goal:
                goal_accomplished = False
            versions.append({'version': spec['version'], 'at': at, 'steer': data.get('steer'),
                             'reason': data.get('reason', ''), 'changes': data.get('changes') or {}})
        elif kind == 'steer.requested':
            steers[data['id']] = {'id': data['id'], 'message': data.get('message', ''), 'at': at, 'applied': None}
        elif kind == 'steer.applied':
            if data.get('id') in steers:
                steers[data['id']]['applied'] = {'at': at, 'summary': data.get('summary', '')}
        elif kind == 'subgoal.proposed':
            subgoals[data['id']] = {'id': data['id'], **(data.get('plan') or {}), 'proposed': at, 'state': 'open'}
            order.append(data['id'])
        elif kind == 'subgoal.completed':
            entry = subgoals[data['id']]
            execution = data.get('execution') or {}
            outcome = execution.get('outcome') or 'completed'
            entry.update({'state': 'inconclusive' if outcome == 'inconclusive' else 'completed',
                          'completed': at, **execution})
            for item in entry.get('artifacts') or []:
                evidence.append({'subgoal': data['id'], **item})
        elif kind == 'subgoal.judged':
            judgment = {'subgoal': data['subgoal'], **(data.get('judgment') or {}), 'at': at}
            judgments.append(judgment)
            entry = subgoals[data['subgoal']]
            entry.update({'verdict': judgment.get('verdict'), 'rationale': judgment.get('rationale', ''),
                          'winners': judgment.get('winners') or [], 'rejected': judgment.get('rejected') or [],
                          'next_direction': judgment.get('next_direction', ''), 'judged_at': at})
            for item in entry.get('winners') or []:
                if item.get('artifact'):
                    evidence.append({'subgoal': data['subgoal'], 'path': item['artifact'],
                                     'note': f"winner {item.get('candidate', '')}".strip()})
            verdict = judgment.get('verdict')
            if verdict in {'passed', 'partial', 'accomplished'}:
                streak = 0
            elif verdict == 'failed':
                streak += 1
            if verdict == 'accomplished':
                goal_accomplished = True
            if judgment.get('winners'):
                latest_winners = [{'subgoal': data['subgoal'], **w} for w in judgment['winners']]
        elif kind == 'note':
            notes.append({'at': at, 'text': data.get('text', '')})
        elif kind == 'state':
            state = data.get('to')
            state_reason = data.get('reason', '')
            stop_reason = data.get('reason', '') if state in ENDING else None
            blocker = data.get('reason', '') if state == 'blocked' else None

    rows = [subgoals[identifier] for identifier in order]
    budget = spec.get('budget') or {}
    open_ids = [row['id'] for row in rows if row['state'] == 'open']
    unjudged = [row['id'] for row in rows if row['state'] in {'completed', 'inconclusive'} and not row.get('verdict')]
    pending_steers = [s['id'] for s in steers.values() if s['applied'] is None]
    counts = {
        'proposed': len(rows),
        'completed': len(rows) - len(open_ids),
        'open': len(open_ids),
        'passed': sum(1 for r in rows if r.get('verdict') == 'passed'),
        'partial': sum(1 for r in rows if r.get('verdict') == 'partial'),
        'failed': sum(1 for r in rows if r.get('verdict') == 'failed'),
        'inconclusive': sum(1 for r in rows if r['state'] == 'inconclusive'),
        'consecutive_failures': streak,
        'budget': budget.get('subgoals', 0),
        'budget_left': max(0, int(budget.get('subgoals', 0)) - len(rows)),
    }
    snap = {
        'schema': SCHEMA,
        'run_id': run.name,
        'folder': str(run.resolve()),
        'state': state,
        'blocker': blocker,
        'stop_reason': stop_reason,
        'state_reason': state_reason,
        'goal': spec,
        'goal_versions': versions,
        'counts': counts,
        'subgoals': rows,
        'judgments': judgments,
        'evidence': evidence,
        'notes': notes,
        'steers': list(steers.values()),
        'pending_steers': pending_steers,
        'open': open_ids[0] if open_ids else None,
        'pending_judgment': unjudged[0] if unjudged else None,
        'last_verdict': judgments[-1] if judgments else None,
        'goal_accomplished': goal_accomplished,
        'latest_winners': latest_winners,
        'updated': _now(),
    }
    snap['next'] = _next_step(snap)
    return snap


def _next_step(snap: dict[str, Any]) -> str:
    """What the curriculum run waits for, in one line."""
    if snap['state'] != 'running':
        return f"the run is {snap['state']}: build the report (report) or resume/steer it"
    if snap['pending_steers']:
        return f"apply the user's steer {snap['pending_steers'][0]} (apply-steer) before anything else"
    if snap['open']:
        return f"complete {snap['open']} (complete); record artifacts and summary"
    if snap['pending_judgment']:
        return f"judge {snap['pending_judgment']} (judge)"
    if snap['counts']['budget_left'] <= 0:
        return 'the subgoal budget is spent: build the report (report)'
    last = snap['subgoals'][-1]['id'] if snap['subgoals'] else 'start'
    return f'propose the next adaptive subgoal (propose, building on {last})'


# --------------------------------------------------------------------- writing

AMEND_TRANSITIONS = {
    'pause': ({'running'}, 'paused'),
    'resume': ({'running', 'paused', 'blocked', 'stopped'}, 'running'),
    'stop': ({'running', 'paused', 'blocked'}, 'stopped'),
}


@contextmanager
def locked(run: Path):
    """One writer at a time for a run."""
    run = Path(run)
    if not is_run(run):
        raise ValueError(f'{run} is not a curriculum run')
    handle = os.open(run / '.lock', os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield
    finally:
        os.close(handle)


def _append(run: Path, event: str, data: dict[str, Any]) -> None:
    ledger = run / 'ledger.jsonl'
    previous = len(ledger.read_text(encoding='utf-8').splitlines()) if ledger.is_file() else 0
    line = json.dumps({'seq': previous + 1, 'at': _now(), 'event': event, 'data': data}, ensure_ascii=False)
    descriptor = os.open(ledger, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    with os.fdopen(descriptor, 'a', encoding='utf-8') as handle:
        handle.write(line + '\n')
        handle.flush()
        os.fsync(handle.fileno())


def write_views(run: Path) -> dict[str, Any]:
    """Rebuild every derived file of the run from its ledger, and return the snapshot."""
    snap = snapshot(run)
    _transient_write(run / 'status.json', json.dumps(snap, indent=1, ensure_ascii=False).encode('utf-8') + b'\n')
    for name, rows in (('subgoals.jsonl', snap['subgoals']),
                       ('judgments.jsonl', snap['judgments']),
                       ('evidence.jsonl', snap['evidence'])):
        _transient_write(run / name, ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows).encode('utf-8'))
    return snap


def _entry(snap: dict[str, Any], identifier: Any) -> dict[str, Any] | None:
    return next((row for row in snap['subgoals'] if row['id'] == str(identifier)), None)


def _set_state(run: Path, snap: dict[str, Any], to: str, by: str, reason: str) -> None:
    if snap['state'] != to:
        _append(run, 'state', {'from': snap['state'], 'to': to, 'by': by, 'reason': reason})


def create_run(goal: str, *, budget: dict[str, int] | None = None, jobs: str = DEFAULT_JOBS,
               session_id: str | None = None, home=None) -> Path:
    """Open a curriculum run folder for a single natural-language goal."""
    spec = {
        'schema': SCHEMA,
        'run_id': new_run_id(),
        'created': _now(),
        'version': 1,
        'goal': _text(goal),
        'budget': dict(budget) if budget is not None else dict(DEFAULT_BUDGET),
        'jobs': jobs,
        'session_id': session_id,
    }
    problems = goal_problems(spec)
    if problems:
        raise ValueError('; '.join(problems))
    root = runs_root(home)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    run = root / spec['run_id']
    # Ids sort by creation time; among runs opened in the same second, the newest must still sort last.
    for _ in range(50):
        if not any(other.name >= run.name for other in root.iterdir() if other.name[:15] == run.name[:15]):
            break
        spec['run_id'] = run_id = new_run_id()
        run = root / run_id
    if run.exists():
        raise ValueError(f'run {run.name} already exists')
    run.mkdir(mode=0o700)
    (run / 'inbox').mkdir(mode=0o700)
    (run / 'artifacts').mkdir(mode=0o700)
    _append(run, 'run.created', {'goal': spec})
    _write_json(run / 'goal.json', spec)
    _append(run, 'state', {'from': 'new', 'to': 'running', 'by': 'user', 'reason': 'run created'})
    write_views(run)
    return run


def _validate_proposal(snap: dict[str, Any], data: Any) -> tuple[list[str], dict[str, Any]]:
    problems: list[str] = []
    add = problems.append
    data = data if isinstance(data, dict) else {}
    if snap['state'] != 'running':
        add(f"the run is {snap['state']}: resume it before proposing a subgoal")
    if snap['open']:
        add(f"subgoal {snap['open']} is still open: complete it first")
    elif snap['pending_judgment']:
        add(f"subgoal {snap['pending_judgment']} has no judgment yet: judge it before proposing the next subgoal")
    if snap['pending_steers']:
        add(f"the user steered this run ({snap['pending_steers'][0]}): apply the steer before proposing a subgoal")
    if snap['counts']['budget_left'] <= 0:
        add(f"the budget of {snap['counts']['budget']} subgoals is spent; the user can extend it with steer")

    title = _text(data.get('title'))
    if not title:
        add('the subgoal title is required (title)')
    elif len(title) > TITLE_LIMIT:
        add(f'the subgoal title is longer than {TITLE_LIMIT} characters')

    fields: dict[str, str] = {'title': title}
    for key, label in (('objective', 'the objective'),
                       ('criterion', 'the success criterion'),
                       ('why', 'why this subgoal bridges toward the goal')):
        fields[key] = _text(data.get(key))
        if not fields[key]:
            add(f'{label} is required ({key})')
        elif len(fields[key]) > TEXT_LIMIT:
            add(f'{label} is longer than {TEXT_LIMIT} characters')

    known = {row['id'] for row in snap['subgoals']}
    default_prev = snap['subgoals'][-1]['id'] if snap['subgoals'] else 'start'
    builds_on = _text(data.get('builds_on')) or default_prev
    if builds_on != 'start' and builds_on not in known:
        add(f'builds_on {builds_on!r} is not a subgoal of this run')
    fields['builds_on'] = builds_on
    return problems, fields


def propose(run, data: dict[str, Any], home=None) -> dict[str, Any]:
    """Propose the next adaptive subgoal toward the final goal."""
    run = find_run(run, home)
    with locked(run):
        snap = snapshot(run)
        problems, plan = _validate_proposal(snap, data)
        if problems:
            raise ValueError('; '.join(problems))
        subgoal_id = f"S{snap['counts']['proposed'] + 1:02d}"
        _append(run, 'subgoal.proposed', {'id': subgoal_id, 'plan': plan})
        return write_views(run)


def _validate_execution(snap: dict[str, Any], identifier: Any, data: Any) -> tuple[list[str], dict[str, Any], dict[str, Any] | None]:
    problems: list[str] = []
    add = problems.append
    entry = _entry(snap, identifier)
    if entry is None:
        return [f'there is no subgoal {identifier} in this run'], {}, None
    if entry['state'] != 'open':
        return [f'subgoal {identifier} is already {entry["state"]}'], {}, entry
    data = data if isinstance(data, dict) else {}

    outcome = _text(data.get('outcome')) or 'completed'
    if outcome not in {'completed', 'inconclusive'}:
        add('outcome must be "completed" or "inconclusive"')

    artifacts_raw = data.get('artifacts')
    if artifacts_raw is not None and not isinstance(artifacts_raw, list):
        add('artifacts must be a list of objects, each with a path')
        artifacts_raw = []
    artifacts: list[dict[str, str]] = []
    for item in artifacts_raw or []:
        if not isinstance(item, dict):
            add('every artifact entry is an object with a path')
            continue
        problem = evidence_problem(item.get('path'))
        if problem:
            add(problem)
            continue
        artifacts.append({'path': str(Path(item['path']).expanduser().resolve()),
                          'note': _text(item.get('note'))})

    summary = _text(data.get('summary'))
    blocker = _text(data.get('blocker'))
    if outcome == 'inconclusive':
        if not blocker:
            add('an inconclusive subgoal must name what blocked it (blocker)')
        elif len(blocker) > TEXT_LIMIT:
            add(f'the blocker is longer than {TEXT_LIMIT} characters')
        if len(summary) > TEXT_LIMIT:
            add(f'the summary is longer than {TEXT_LIMIT} characters')
    else:
        if not summary:
            add('a completed subgoal needs a plain-words summary (summary)')
        elif len(summary) > TEXT_LIMIT:
            add(f'the summary is longer than {TEXT_LIMIT} characters')
        if not artifacts:
            add('a completed subgoal needs at least one verified artifact file (artifacts)')

    kept = {'outcome': outcome, 'summary': summary, 'artifacts': artifacts}
    if outcome == 'inconclusive':
        kept['blocker'] = blocker
    return problems, kept, entry


def complete(run, subgoal_id: str, data: dict[str, Any], home=None) -> dict[str, Any]:
    """Record execution outputs and artifacts for an open subgoal."""
    run = find_run(run, home)
    with locked(run):
        snap = snapshot(run)
        problems, execution, entry = _validate_execution(snap, subgoal_id, data)
        if problems:
            raise ValueError('; '.join(problems))
        _append(run, 'subgoal.completed', {'id': entry['id'], 'execution': execution})
        return write_views(run)


def _validate_judgment(snap: dict[str, Any], identifier: Any, data: Any) -> tuple[list[str], dict[str, Any], dict[str, Any] | None]:
    problems: list[str] = []
    add = problems.append
    entry = _entry(snap, identifier)
    if entry is None:
        return [f'there is no subgoal {identifier} in this run'], {}, None
    if entry['state'] not in {'completed', 'inconclusive'}:
        return [f'subgoal {identifier} is {entry["state"]}: complete it before judging'], {}, entry
    if entry.get('verdict'):
        return [f'subgoal {identifier} already has judgment {entry["verdict"]}'], {}, entry
    data = data if isinstance(data, dict) else {}

    verdict = _text(data.get('verdict'))
    if verdict not in VERDICTS:
        add(f'verdict must be one of {sorted(VERDICTS)}')
    elif entry['state'] == 'inconclusive' and verdict not in {'failed', 'stop_blocked'}:
        add('an inconclusive subgoal can only be judged "failed" or "stop_blocked"')
    elif verdict == 'accomplished' and not snap['evidence']:
        add('cannot judge the goal accomplished without at least one recorded artifact file')

    rationale = _text(data.get('rationale'))
    if not rationale:
        add('a judgment needs its rationale (rationale)')
    elif len(rationale) > TEXT_LIMIT:
        add(f'the rationale is longer than {TEXT_LIMIT} characters')

    def parse_candidates(field: str, *, allow_artifact: bool) -> list[dict[str, str]]:
        raw = data.get(field)
        if raw is None:
            return []
        if not isinstance(raw, list):
            add(f'{field} must be a list of candidate objects')
            return []
        parsed: list[dict[str, str]] = []
        for item in raw:
            if not isinstance(item, dict):
                add(f'every entry in {field} must be an object with candidate and reason')
                continue
            cand = _text(item.get('candidate'))
            why = _text(item.get('reason'))
            if not cand or not why:
                add(f'every entry in {field} needs candidate and reason')
                continue
            record = {'candidate': cand, 'reason': why}
            if allow_artifact and item.get('artifact'):
                problem = evidence_problem(item.get('artifact'))
                if problem:
                    add(f'{field} artifact: {problem}')
                    continue
                record['artifact'] = str(Path(item['artifact']).expanduser().resolve())
            parsed.append(record)
        return parsed

    winners = parse_candidates('winners', allow_artifact=True)
    rejected = parse_candidates('rejected', allow_artifact=False)

    next_direction = _text(data.get('next_direction'))
    if len(next_direction) > TEXT_LIMIT:
        add(f'next_direction is longer than {TEXT_LIMIT} characters')
    if verdict in {'passed', 'partial'} and snap['counts']['budget_left'] > 0 and not next_direction:
        add('name how the next subgoal should adapt from this result (next_direction)')

    kept = {'verdict': verdict, 'rationale': rationale, 'winners': winners, 'rejected': rejected,
            'next_direction': next_direction}
    return problems, kept, entry


def judge(run, subgoal_id: str, data: dict[str, Any], home=None) -> dict[str, Any]:
    """Judge and rank a completed subgoal's outputs; enforce accomplishment and stop gates."""
    run = find_run(run, home)
    with locked(run):
        snap = snapshot(run)
        problems, judgment, entry = _validate_judgment(snap, subgoal_id, data)
        if problems:
            raise ValueError('; '.join(problems))
        _append(run, 'subgoal.judged', {'subgoal': entry['id'], 'judgment': judgment})
        snap = snapshot(run)
        forced: str | None = None
        verdict = judgment['verdict']
        budget = snap['goal']['budget']
        if verdict == 'accomplished':
            _set_state(run, snap, 'accomplished', 'agent', judgment['rationale'])
        elif verdict == 'stop_blocked':
            _set_state(run, snap, 'blocked', 'agent', judgment['rationale'])
        elif verdict == 'failed' and snap['counts']['consecutive_failures'] >= budget['consecutive_failures']:
            reason = f"{snap['counts']['consecutive_failures']} failures in a row"
            _append(run, 'gate.stopped', {'subgoal': entry['id'], 'reason_code': 'stop_failures', 'reason': reason})
            _set_state(run, snap, 'stopped', 'gate', reason)
            forced = 'stop_failures'
        elif snap['counts']['budget_left'] <= 0:
            reason = f"the budget of {budget['subgoals']} subgoals is spent"
            _append(run, 'gate.stopped', {'subgoal': entry['id'], 'reason_code': 'stop_exhausted', 'reason': reason})
            _set_state(run, snap, 'exhausted', 'gate', reason)
            forced = 'stop_exhausted'
        snap = write_views(run)
        return {
            'subgoal': entry['id'],
            'verdict': verdict,
            'forced': forced,
            'state': snap['state'],
            'goal_accomplished': snap['goal_accomplished'],
            'counts': snap['counts'],
            'next': snap['next'],
        }


def note(run, text: str, home=None) -> dict[str, Any]:
    text = _text(text)
    if not text:
        raise ValueError('the note is empty')
    run = find_run(run, home)
    with locked(run):
        _append(run, 'note', {'text': text[:4 * TEXT_LIMIT]})
        return write_views(run)


def block(run, text: str, home=None) -> dict[str, Any]:
    """Stop the run because something outside it blocks the next step."""
    text = _text(text)
    if not text:
        raise ValueError('name the blocker')
    run = find_run(run, home)
    with locked(run):
        snap = snapshot(run)
        if snap['open']:
            raise ValueError(f"subgoal {snap['open']} is open: complete it as inconclusive with the blocker, "
                             'then judge stop_blocked')
        if snap['state'] != 'running':
            raise ValueError(f"the run is {snap['state']}: nothing to block")
        _set_state(run, snap, 'blocked', 'agent', text[:TEXT_LIMIT])
        return write_views(run)


def change_state(run, action: str, reason: str = '', home=None) -> dict[str, Any]:
    """pause, resume or stop a run, by the user."""
    run = find_run(run, home)
    if action not in AMEND_TRANSITIONS:
        raise ValueError(f'unknown state change {action!r}')
    with locked(run):
        snap = snapshot(run)
        allowed, target = AMEND_TRANSITIONS[action]
        if snap['state'] not in allowed:
            hint = ('; steer it with an updated goal to reopen it' if snap['state'] == 'accomplished'
                    else '; steer it to extend the budget' if snap['state'] == 'exhausted' else '')
            raise ValueError(f'cannot {action} a run that is {snap["state"]}{hint}')
        if action == 'resume' and snap['counts']['budget_left'] <= 0 and not snap['goal_accomplished']:
            raise ValueError('the budget is spent: extend it first, for example '
                             f'/curriculum steer {run.name} allow four more subgoals')
        _set_state(run, snap, target, 'user', _text(reason) or f'{action} by the user')
        return write_views(run)


def request_steer(run, message: str, home=None) -> dict[str, Any]:
    """Carry a message from the user into the run; a finished or paused run reopens for it."""
    message = _text(message)
    if not message:
        raise ValueError('say what should change')
    run = find_run(run, home)
    with locked(run):
        snap = snapshot(run)
        identifier = f'ST{len(snap["steers"]) + 1:02d}'
        _append(run, 'steer.requested', {'id': identifier, 'message': message[:8 * TEXT_LIMIT]})
        snap = snapshot(run)
        if snap['state'] != 'running':
            _set_state(run, snap, 'running', 'user', f'steer {identifier}')
        return write_views(run)


def apply_steer(run, data: dict[str, Any], home=None) -> dict[str, Any]:
    """Fold an applied steer into goal.json; the goal spec changes only here, and only for a steer."""
    run = find_run(run, home)
    data = data if isinstance(data, dict) else {}
    identifier, summary = _text(data.get('steer')), _text(data.get('summary'))
    changes = data.get('changes') or {}
    if not isinstance(changes, dict):
        raise ValueError('changes must be an object of goal fields')
    if not summary:
        raise ValueError('say how the steer was applied (summary)')
    with locked(run):
        snap = snapshot(run)
        steer = next((s for s in snap['steers'] if s['id'] == identifier), None)
        if steer is None:
            raise ValueError(f'there is no steer {identifier or "(empty)"} in this run')
        if steer['applied']:
            raise ValueError(f'steer {identifier} was already applied: {steer["applied"]["summary"]}')
        if snap['open']:
            raise ValueError(f"subgoal {snap['open']} is open: complete it before applying the steer")
        unknown = sorted(set(changes) - AMENDABLE)
        if unknown:
            raise ValueError(f'the goal fields {unknown} cannot be amended')
        before = snap['goal']
        spec = {**before, **changes, 'version': before['version'] + 1}
        problems = goal_problems(spec)
        if problems:
            raise ValueError('the amended goal is not valid: ' + '; '.join(problems))
        _append(run, 'goal.amended', {'steer': identifier, 'reason': steer['message'],
                                        'changes': {key: {'from': before.get(key), 'to': changes[key]} for key in sorted(changes)},
                                        'goal': spec})
        _write_json(run / 'goal.json', spec)
        _append(run, 'steer.applied', {'id': identifier, 'summary': summary, 'changes': sorted(changes)})
        return write_views(run)
