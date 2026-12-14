"""The ledger of a research-depth run: its charter, its replay and the gates between steps.

Every function here takes the run folder as a Path. `snapshot` rebuilds the run's state from the
append-only ledger; the mutating functions check the snapshot, append one event and rewrite the
derived files. Nothing else may write into a run folder.
"""
from __future__ import annotations

import csv
import fcntl
import json
import math
import os
import re
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = 'sci-research-depth/1'
STATES = {'running', 'paused', 'completed', 'rejected', 'stopped', 'exhausted', 'blocked'}
ENDING = {'completed', 'rejected', 'stopped', 'exhausted', 'blocked'}
CONTINUING = {'go_deeper', 'follow_up', 'revise'}              # decided by the agent
CHOSEN = CONTINUING | {'reject', 'stop_blocked'}                # decided by the agent
FORCED = {'stop_target', 'stop_misses', 'stop_exhausted'}       # decided by the gate
OPERATORS = {'>': lambda a, b: a > b, '>=': lambda a, b: a >= b, '<': lambda a, b: a < b, '<=': lambda a, b: a <= b}
TEXT_LIMIT = 800                                                # characters allowed in one free-text field
RUN_FILES = ('charter.json', 'ledger.jsonl', 'status.json', 'experiments.jsonl', 'decisions.jsonl',
             'evidence.jsonl', 'parked-tangents.json')
# Never accepted as evidence, whatever a result claims to be.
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


def _number(value: Any) -> float | None:
    """A finite number, or None for anything else (booleans included)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if math.isfinite(value) else None


def _atomic_write(path: Path, data: bytes, mode: int = 0o600) -> None:
    from plugins.boltzmann.host import atomic_write_bytes
    atomic_write_bytes(Path(path), data, mode=mode, fsync_dir=True)


def _write_json(path: Path, value: Any) -> None:
    _atomic_write(Path(path), json.dumps(value, indent=1, ensure_ascii=False).encode('utf-8') + b'\n')


def _transient_write(path: Path, data: bytes) -> None:
    """Replace a derived file in one step, without making it durable.

    The file is rebuilt from the ledger, so nothing is lost if the last write is missing after a
    crash. On a slow disk one durable write costs more than the whole command, and a command writes
    five of these files.
    """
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
    """Where the profile's research-depth runs live."""
    return Path(home or _home()).resolve() / 'outputs' / 'research-depth'


def new_run_id(now: datetime | None = None) -> str:
    return f'{(now or datetime.now().astimezone()):%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}'


def is_run(path: Path) -> bool:
    path = Path(path)
    return (path / 'charter.json').is_file() and (path / 'ledger.jsonl').is_file()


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
            raise ValueError(f'{path} is not a research-depth run')
        return path.resolve()
    runs = list_runs(home)
    if not runs:
        raise ValueError('no research-depth run exists yet; start one with /research_depth')
    ref = str(ref or 'latest')
    if ref == 'latest':
        return runs[-1]
    hits = [p for p in runs if p.name == ref or p.name.startswith(ref)]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        raise ValueError(f'no run matches {ref!r}; runs: ' + ', '.join(p.name for p in runs[-5:]))
    raise ValueError(f'{ref!r} matches several runs: ' + ', '.join(p.name for p in hits))


# --------------------------------------------------------------------- charter

def _target(charter: dict[str, Any]) -> dict[str, Any]:
    target = charter.get('target')
    return target if isinstance(target, dict) else {}


def numeric_target(charter: dict[str, Any]) -> bool:
    return _number(_target(charter).get('value')) is not None


def checklist_target(charter: dict[str, Any]) -> bool:
    return bool(_checklist(charter))


def charter_problems(charter: dict[str, Any]) -> list[str]:
    """Everything missing or inconsistent in a charter, as messages for the person writing it."""
    problems: list[str] = []

    def need(condition: Any, message: str) -> None:
        if not condition:
            problems.append(message)

    question = _text(charter.get('question'))
    need(bool(question), 'the question is required')
    need(len(question) <= TEXT_LIMIT, f'the question must be one sentence of at most {TEXT_LIMIT} characters')
    edge = charter.get('edge') if isinstance(charter.get('edge'), dict) else {}
    for key, label in (('strongest_known', 'the strongest known result'), ('not_shown_yet', 'what nobody has shown yet')):
        need(bool(_text(edge.get(key))), f'the edge needs {label}')
        need(len(_text(edge.get(key))) <= TEXT_LIMIT, f'{label} is longer than {TEXT_LIMIT} characters')

    target = charter.get('target') if isinstance(charter.get('target'), dict) else {}
    value = _number(target.get('value'))
    items = target.get('checklist')
    need(value is not None or (isinstance(items, list) and bool(items)),
         'the target needs a metric, an operator and a value, or a checklist')
    need(not (value is not None and items), 'the target is either a number or a checklist, not both')
    if value is not None:
        need(target.get('operator') in OPERATORS, 'the target operator must be one of > >= < <=')
        need(bool(_text(target.get('metric'))), 'the target needs a metric')
        baseline = charter.get('baseline') if isinstance(charter.get('baseline'), dict) else {}
        if _number(baseline.get('value')) is not None:
            need(_text(baseline.get('metric')) == _text(target.get('metric')),
                 'the baseline and the target must use the same metric')
            need(_text(baseline.get('source')), 'a baseline value needs its source: the file or run it comes from')
    if isinstance(items, list):
        need(all(_text(item) for item in items), 'every checklist item must be text')
        need(len([i for i in items if _text(i)]) <= 12, 'a checklist holds at most twelve conditions')

    required = charter.get('evidence_required')
    need(isinstance(required, list) and bool([r for r in required or [] if _text(r)]),
         'name at least one kind of evidence every result must carry')
    budget = charter.get('budget') if isinstance(charter.get('budget'), dict) else {}
    experiments = budget.get('experiments')
    need(isinstance(experiments, int) and not isinstance(experiments, bool) and 1 <= experiments <= 200,
         'the budget needs a whole number of experiments between 1 and 200')
    misses = budget.get('consecutive_misses')
    need(isinstance(misses, int) and not isinstance(misses, bool) and 1 <= misses <= 50,
         'the budget needs a whole number of consecutive misses between 1 and 50')
    allowed = charter.get('allowed') if isinstance(charter.get('allowed'), dict) else {}
    need(allowed.get('jobs') in {'ask', 'budget'},
         'allowed.jobs must be "ask" (confirm every job with the user) or "budget" (jobs inside the budget are approved)')
    need(charter.get('evidence_kind') in {'computational', 'experimental'},
         'evidence_kind must be "computational" or "experimental"')
    return problems


def _checklist(charter: dict[str, Any]) -> list[str]:
    items = _target(charter).get('checklist')
    return [item for item in items if _text(item)] if isinstance(items, list) else []


def judged_target(charter: dict[str, Any]) -> dict[str, Any]:
    """The target as a result is judged against and remembers, so a later steer cannot redate a hit."""
    target = _target(charter)
    if _number(target.get('value')) is not None:
        return {'metric': _text(target.get('metric')), 'operator': target['operator'], 'value': float(target['value'])}
    return {'checklist': _checklist(charter)}


# --------------------------------------------------------------------- replay

def _read_ledger(run: Path) -> list[dict[str, Any]]:
    path = Path(run) / 'ledger.jsonl'
    events: list[dict[str, Any]] = []
    if not path.is_file():
        raise ValueError(f'{path.parent} is not a research-depth run: ledger.jsonl is missing')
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


def target_met(result: dict[str, Any], charter: dict[str, Any]) -> bool:
    """Whether a finished result satisfies the charter's target; judged here, never by the agent."""
    value = _number(result.get('value'))
    target = charter['target']
    if _number(target.get('value')) is not None:
        return value is not None and OPERATORS[target['operator']](value, float(target['value']))
    met = result.get('checklist') or {}
    items = _checklist(charter)
    return bool(items) and all((met.get(item) or {}).get('met') is True for item in items)


def snapshot(run: Path) -> dict[str, Any]:
    """Everything true about a run right now, rebuilt from its ledger."""
    run = Path(run)
    charter: dict[str, Any] = {}
    versions: list[dict[str, Any]] = []
    state, blocker, stop_reason, chain = 'running', None, None, None
    state_reason, findings = '', None
    baseline_stated = None
    experiments: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    decisions: list[dict[str, Any]] = []
    tangents: list[dict[str, Any]] = []
    notes: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    steers: dict[str, dict[str, Any]] = {}
    streak = 0
    for event in _read_ledger(run):
        kind, data, at = event.get('event'), event.get('data') or {}, event.get('at')
        if kind == 'run.created':
            charter = data['charter']
            versions.append({'version': charter['version'], 'at': at, 'steer': None, 'reason': 'run created', 'changes': {}})
        elif kind == 'charter.amended':
            charter = data['charter']
            versions.append({'version': charter['version'], 'at': at, 'steer': data.get('steer'),
                             'reason': data.get('reason', ''), 'changes': data.get('changes') or {}})
        elif kind == 'baseline.stated':
            baseline_stated = {'known': data.get('known', ''), 'sources': data.get('sources') or [], 'at': at}
        elif kind == 'steer.requested':
            steers[data['id']] = {'id': data['id'], 'message': data.get('message', ''), 'at': at, 'applied': None}
        elif kind == 'steer.applied':
            if data.get('id') in steers:
                steers[data['id']]['applied'] = {'at': at, 'summary': data.get('summary', '')}
            chain = None
        elif kind == 'experiment.started':
            experiments[data['id']] = {'id': data['id'], **(data.get('plan') or {}), 'started': at, 'state': 'open'}
            order.append(data['id'])
            chain = None
        elif kind == 'experiment.finished':
            entry = experiments[data['id']]
            entry.update({'state': 'finished', 'finished': at, **(data.get('result') or {})})
            for item in entry.get('evidence') or []:
                evidence.append({'experiment': data['id'], **item})
            for item in (entry.get('checklist') or {}).values():
                if item.get('evidence'):
                    evidence.append({'experiment': data['id'], 'path': item.get('evidence'), 'kind': 'checklist'})
            if entry.get('outcome') == 'hit':
                streak = 0
            elif entry.get('outcome') == 'miss':
                streak += 1
        elif kind == 'decision':
            decisions.append({'experiment': data.get('experiment'), 'decision': data.get('decision'),
                              'by': data.get('by', 'agent'), 'reason': data.get('reason', ''),
                              'next': data.get('next', ''), 'hypothesis': data.get('hypothesis', ''), 'at': at})
            experiments[data['experiment']]['decision'] = data['decision']
            if data.get('decision') in CONTINUING:
                chain = data['experiment']
        elif kind == 'tangent.parked':
            tangents.append({'at': at, 'text': data.get('text', '')})
        elif kind == 'note':
            notes.append({'at': at, 'text': data.get('text', '')})
        elif kind == 'findings.saved':
            findings = {'words': data.get('words'), 'at': at}
        elif kind == 'state':
            state = data.get('to')
            state_reason = data.get('reason', '')
            stop_reason = data.get('reason', '') if state in ENDING else None   # a reopened run has not stopped
            blocker = data.get('reason', '') if state == 'blocked' else None
    rows = [experiments[identifier] for identifier in order]
    current = judged_target(charter)
    # Only results judged against the target as it stands now count: a steer may have moved it.
    met = [row for row in rows if row.get('outcome') == 'hit' and row.get('judged') == current]
    measured = [row for row in rows if _number(row.get('value')) is not None
                and (row.get('judged') or {}).get('metric') == current.get('metric')]
    best = None
    if measured:
        better = min if current.get('operator') in ('<', '<=') else max
        top = better(measured, key=lambda row: float(row['value']))
        best = {'value': float(top['value']), 'unit': _text(top.get('unit')), 'experiment': top['id']}
    budget = charter.get('budget') or {}
    open_ids = [row['id'] for row in rows if row['state'] == 'open']
    undecided = [row['id'] for row in rows if row['state'] == 'finished' and not row.get('decision')]
    pending_steers = [s['id'] for s in steers.values() if s['applied'] is None]
    counts = {'started': len(rows), 'finished': len(rows) - len(open_ids), 'open': len(open_ids),
              'hits': sum(1 for r in rows if r.get('outcome') == 'hit'), 'misses': sum(1 for r in rows if r.get('outcome') == 'miss'),
              'inconclusive': sum(1 for r in rows if r.get('outcome') == 'inconclusive'),
              'learned': sum(1 for r in rows if r.get('outcome') == 'learned'),
              'consecutive_misses': streak, 'budget': budget.get('experiments', 0),
              'budget_left': max(0, int(budget.get('experiments', 0)) - len(rows))}
    snap = {'schema': SCHEMA, 'run_id': run.name, 'folder': str(run.resolve()), 'state': state,
            'blocker': blocker, 'stop_reason': stop_reason, 'state_reason': state_reason,
            'charter': charter, 'charter_versions': versions,
            'baseline': {**({} if not isinstance(charter.get('baseline'), dict) else charter['baseline']),
                         'stated': baseline_stated},
            'counts': counts, 'experiments': rows, 'decisions': decisions, 'tangents': tangents, 'notes': notes,
            'evidence': evidence, 'steers': list(steers.values()), 'pending_steers': pending_steers,
            'open': open_ids[0] if open_ids else None, 'pending_decision': undecided[0] if undecided else None,
            'best': best, 'target_met': bool(met), 'chain': chain,
            'last_decision': decisions[-1] if decisions else None, 'findings': findings, 'updated': _now()}
    snap['next'] = _next_step(snap)
    return snap


def _next_step(snap: dict[str, Any]) -> str:
    """What the run waits for, in one line."""
    if snap['state'] != 'running':
        if snap.get('findings') is None:
            return (f"the run is {snap['state']}: save the findings (findings), then build the report; "
                    'the user can resume or steer it')
        return f"the run is {snap['state']}: build the report if it is not current; the user can resume or steer it"
    if snap['pending_steers']:
        return f"apply the user's steer {snap['pending_steers'][0]} (apply-steer) before anything else"
    if snap['open']:
        return f"finish {snap['open']} (finish); its result needs evidence files"
    if snap['pending_decision']:
        return f"decide {snap['pending_decision']} (decide)"
    if (snap['baseline'].get('stated') or {}).get('known') is None:
        return 'state the baseline in plain words (baseline)'
    if snap['counts']['budget_left'] <= 0:
        return 'the budget is spent: save findings, then build the report'
    return 'begin the next experiment (begin' + (f', building on {snap["chain"]}' if snap['chain'] else '') + ')'


# ------------------------------------------------------------------- reading values back

def _pointer(document: Any, pointer: str) -> Any:
    for token in str(pointer).strip('/').split('/'):
        if not token:
            continue
        token = token.replace('~1', '/').replace('~0', '~')
        document = document[int(token)] if isinstance(document, list) else document[token]
    return document


def read_locator(path: Path, locator: str) -> Any:
    """The value a locator points at inside an evidence file.

      csv:rows                              number of data rows
      csv:rows:<column>=<value>             number of rows whose column equals the value
      csv:row[<n>]:<column>                 data row n, counting from 1
      csv:<column>=<value>:<value column>   first row whose column equals the value
      csv:<column>~<text>:<value column>    first row whose column contains the text
      json:<pointer>                        the value at a JSON pointer inside the file
    """
    path = Path(path)
    kind, _, query = str(locator).partition(':')
    try:
        if kind == 'json':
            return _pointer(json.loads(path.read_text(encoding='utf-8')), query)
        if kind == 'csv':
            with path.open(newline='', encoding='utf-8-sig') as handle:
                return _csv_value(list(csv.DictReader(handle)), query)
    except (KeyError, IndexError, ValueError, TypeError, csv.Error) as error:
        raise ValueError(f'locator {locator!r} could not be read in {path.name}: {error}') from error
    raise ValueError(f'locator {locator!r} must start with csv: or json:')


def _csv_value(rows: list[dict[str, str]], query: str) -> Any:
    if query == 'rows':
        return len(rows)
    column, _, rest = query.partition(':')
    if column == 'rows':
        field, _, value = rest.partition('=')
        return sum(1 for row in rows if row.get(field, '') == value)
    if column.startswith('row['):
        return rows[int(column[4:-1]) - 1][rest]
    rule, _, value_column = query.rpartition(':')
    field, operator, target = re.split(r'([=~])', rule, maxsplit=1)
    for row in rows:
        cell = row.get(field, '')
        if (operator == '=' and cell.strip() == target) or (operator == '~' and target in cell):
            return row.get(value_column)
    return None


def _same_number(found: Any, value: float) -> bool:
    try:
        return math.isclose(float(found), value, rel_tol=1e-6, abs_tol=1e-9)
    except (TypeError, ValueError):
        return False


def evidence_problem(path: Any) -> str | None:
    """Why a file cannot be evidence, or None when it can."""
    name = _text(path)
    if not name:
        return 'an evidence entry needs a path'
    file = Path(name).expanduser()
    try:
        shown = file.resolve()              # a link named like a result must not smuggle a private file
    except OSError:
        shown = file
    if shown.name in PRIVATE_NAMES or shown.name.startswith('.env') or PRIVATE_FOLDERS & set(shown.parts):
        return f'{shown.name} is a private file, not evidence'
    if not file.is_file():
        return f'evidence file not found: {file}'
    return None


# --------------------------------------------------------------------- writing

AMENDABLE = {'question', 'edge', 'baseline', 'target', 'evidence_required', 'allowed', 'budget', 'evidence_kind'}
TRANSITIONS = {'pause': ({'running'}, 'paused'),
               'resume': ({'running', 'paused', 'blocked', 'stopped'}, 'running'),   # running: after an interruption
               'stop': ({'running', 'paused', 'blocked'}, 'stopped')}
FORCED_STATE = {'stop_target': 'completed', 'stop_misses': 'stopped', 'stop_exhausted': 'exhausted'}


@contextmanager
def locked(run: Path):
    """One writer at a time for a run."""
    run = Path(run)
    if not is_run(run):
        raise ValueError(f'{run} is not a research-depth run')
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
    descriptor = os.open(run / 'ledger.jsonl', os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    with os.fdopen(descriptor, 'a', encoding='utf-8') as handle:
        handle.write(line + '\n')
        handle.flush()
        os.fsync(handle.fileno())


def write_views(run: Path) -> dict[str, Any]:
    """Rebuild every derived file of the run from its ledger, and return the snapshot.

    Only the ledger and the charter are made durable; these files are all rebuilt from them.
    """
    snap = snapshot(run)

    def dumps(value: Any) -> bytes:
        return json.dumps(value, indent=1, ensure_ascii=False).encode('utf-8') + b'\n'

    _transient_write(run / 'status.json', dumps(snap))
    for name, rows in (('experiments.jsonl', snap['experiments']), ('decisions.jsonl', snap['decisions']),
                       ('evidence.jsonl', snap['evidence'])):
        _transient_write(run / name, ''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in rows).encode('utf-8'))
    _transient_write(run / 'parked-tangents.json', dumps(snap['tangents']))
    return snap


def _entry(snap: dict[str, Any], identifier: Any) -> dict[str, Any] | None:
    return next((row for row in snap['experiments'] if row['id'] == str(identifier)), None)


def _set_state(run: Path, snap: dict[str, Any], to: str, by: str, reason: str) -> None:
    if snap['state'] != to:
        _append(run, 'state', {'from': snap['state'], 'to': to, 'by': by, 'reason': reason})


def create_run(charter: dict[str, Any], home=None) -> Path:
    """Open a run folder for a charter that passes `charter_problems`."""
    fields = {key: value for key, value in charter.items() if key not in {'schema', 'run_id', 'created', 'version'}}
    charter = {'schema': SCHEMA, 'run_id': new_run_id(), 'created': _now(), 'version': 1, **fields}
    problems = charter_problems(charter)
    if problems:
        raise ValueError('; '.join(problems))
    root = runs_root(home)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    run = root / charter['run_id']
    # Ids sort by creation time; among runs opened in the same second, the newest must still sort last.
    for _ in range(50):
        if not any(other.name >= run.name for other in root.iterdir() if other.name[:15] == run.name[:15]):
            break
        charter['run_id'] = run_id = new_run_id()
        run = root / run_id
    if run.exists():
        raise ValueError(f'run {run.name} already exists')
    run.mkdir(mode=0o700)
    (run / 'inbox').mkdir(mode=0o700)
    (run / 'evidence').mkdir(mode=0o700)
    _append(run, 'run.created', {'charter': charter})
    _write_json(run / 'charter.json', charter)
    _append(run, 'state', {'from': 'new', 'to': 'running', 'by': 'user', 'reason': 'run created'})
    write_views(run)
    return run


def baseline(run, data, home=None) -> dict[str, Any]:
    """State what is known, in plain words, before anything is built on it."""
    run = find_run(run, home)
    data = data if isinstance(data, dict) else {}
    known = _text(data.get('known'))
    if not known:
        raise ValueError('say what is known in plain words (known)')
    if len(known) > 4 * TEXT_LIMIT:
        raise ValueError(f'the baseline statement is longer than {4 * TEXT_LIMIT} characters')
    sources = []
    for item in data.get('sources') or []:
        problem = evidence_problem(item)
        if problem:
            raise ValueError(f'baseline source: {problem}')
        sources.append(str(Path(item).expanduser().resolve()))
    with locked(run):
        _append(run, 'baseline.stated', {'known': known, 'sources': sources})
        return write_views(run)


def _plan(snap: dict[str, Any], plan: Any) -> tuple[list[str], dict[str, Any]]:
    """Check a plan against the run, and bring it to the form the ledger keeps."""
    problems: list[str] = []
    add = problems.append
    charter = snap['charter']
    plan = plan if isinstance(plan, dict) else {}
    if snap['state'] != 'running':
        add(f"the run is {snap['state']}: resume it before starting an experiment")
    if snap['open']:
        add(f"experiment {snap['open']} is still open: finish it first")
    elif snap['pending_decision']:
        add(f"experiment {snap['pending_decision']} has no decision yet: decide before the next experiment")
    if snap['pending_steers']:
        add(f"the user steered this run ({snap['pending_steers'][0]}): apply the steer before the next experiment")
    if not (snap['baseline'].get('stated') or {}).get('known'):
        add('state the baseline in plain words before the first experiment (baseline)')
    if snap['counts']['budget_left'] <= 0:
        add(f"the budget of {snap['counts']['budget']} experiments is spent; the user can extend it with steer")
    kind = _text(plan.get('kind')) or 'target'
    if kind not in {'target', 'analysis'}:
        add('kind must be "target" (it measures the charter target) or "analysis" (it informs the next design)')
    elif kind == 'target' and not (numeric_target(charter) or checklist_target(charter)):
        add('the charter has no target to measure against')
    fields: dict[str, str] = {}
    for key, label in (('hypothesis', 'the hypothesis'), ('method', 'the method'),
                       ('serves', 'how this experiment sharpens the question')):
        fields[key] = _text(plan.get(key))
        if not fields[key]:
            add(f'{label} is required')
        elif len(fields[key]) > TEXT_LIMIT:
            add(f'{label} is longer than {TEXT_LIMIT} characters')
    fields['criterion'] = _text(plan.get('criterion'))
    fields['question'] = _text(plan.get('question'))
    if kind == 'analysis' and not fields['question']:
        add('an analysis experiment needs the question it answers (question)')
    known = {row['id'] for row in snap['experiments']}
    builds_on = _text(plan.get('builds_on')) or (snap['chain'] or 'baseline')
    if builds_on != 'baseline' and builds_on not in known:
        add(f'builds_on {builds_on!r} is not an experiment of this run')
    if snap['chain'] and builds_on != snap['chain']:
        add(f"the last decision continues {snap['chain']}, so builds_on must be {snap['chain']}: "
            'go one layer deeper before going wider, and park other ideas (park)')
    return problems, {'kind': kind, **fields, 'builds_on': builds_on}


def begin(run, plan: dict[str, Any], home=None) -> dict[str, Any]:
    """Open the next experiment of a run; the plan says which earlier result it builds on."""
    run = find_run(run, home)
    with locked(run):
        problems, plan = _plan(snapshot(run), plan)
        if problems:
            raise ValueError('; '.join(problems))
        _append(run, 'experiment.started', {'id': f"E{snapshot(run)['counts']['started'] + 1:02d}", 'plan': plan})
        return write_views(run)


def _result(snap: dict[str, Any], identifier: Any, result: Any) -> tuple[list[str], dict[str, Any], dict[str, Any] | None]:
    """Check a result against the run; the returned entry is the experiment it belongs to."""
    problems: list[str] = []
    add = problems.append
    entry = _entry(snap, identifier)
    if entry is None:
        return [f'there is no experiment {identifier} in this run'], {}, None
    if entry['state'] != 'open':
        return [f'experiment {identifier} is already finished'], {}, entry
    result = result if isinstance(result, dict) else {}
    kept: dict[str, Any] = {}
    items = result.get('evidence')
    if items and not isinstance(items, list):
        add('evidence must be a list of objects, each with a path')
        items = []
    for item in items or []:
        if not isinstance(item, dict):
            add('every evidence entry is an object with a path')
            continue
        problem = evidence_problem(item.get('path'))
        if problem:
            add(problem)
            continue
        record = {'path': str(Path(item['path']).expanduser().resolve()),
                  'kind': _text(item.get('kind')) or 'result', 'note': _text(item.get('note'))}
        locator = _text(item.get('locator'))
        if locator:
            try:
                record['reads'] = read_locator(record['path'], locator)
            except (OSError, ValueError) as error:
                add(str(error))
                continue
            record['locator'] = locator
        kept.setdefault('evidence', []).append(record)
    kept['evidence'] = kept.get('evidence', [])
    learned = _text(result.get('learned'))
    if len(learned) > TEXT_LIMIT:
        add(f'what was learned is longer than {TEXT_LIMIT} characters')
    kept.update({'learned': learned, 'caveats': _text(result.get('caveats'))})
    charter = snap['charter']
    declared = _text(result.get('outcome'))
    if entry.get('kind', 'target') == 'analysis':
        if declared not in {'learned', 'inconclusive'}:
            add('an analysis experiment ends with outcome "learned" or "inconclusive"')
        kept['outcome'] = declared or 'inconclusive'
        if declared == 'learned' and not kept['evidence']:
            add('an analysis that learned something needs its evidence files')
    elif declared == 'inconclusive':
        kept['outcome'] = 'inconclusive'            # nothing could be measured; the blocker says why
    elif numeric_target(charter):
        value = _number(result.get('value'))
        if value is None:
            add('a measured value is required (value); if none could be measured, '
                'report "outcome": "inconclusive" with a blocker')
        else:
            if declared in {'hit', 'miss'}:
                add('do not declare the outcome: hit or miss is judged here, against the charter target')
            seen = [record['reads'] for record in kept['evidence'] if 'reads' in record]
            if not any(_same_number(found, value) for found in seen):
                if seen:
                    add(f'the locators read {seen[:3]}, not {value}: point at the entry that holds {value}, '
                        'or save it as a plain number in a file under evidence/ and point at that')
                else:
                    add(f'the value {value} was not read back from any evidence file: give the evidence entry '
                        'that holds it a locator (csv:... or json:...)')
            repeated = [row['id'] for row in snap['experiments'] if _same_measurement(row, value, kept['evidence'])]
            if repeated:
                add(f'this measurement is already recorded as {repeated[0]}: a repeated experiment is not a new result')
            kept.update({'value': value, 'unit': _text(result.get('unit'))})
    elif checklist_target(charter):
        answers = result.get('checklist')
        if not isinstance(answers, dict):
            add('a checklist target needs "checklist": {condition: {"met": true or false, "evidence": a file}}')
        else:
            kept['checklist'] = {}
            for condition in _checklist(charter):
                answer = answers.get(condition)
                answer = answer if isinstance(answer, dict) else {}
                if not isinstance(answer.get('met'), bool):
                    add(f'the checklist condition "{condition}" needs "met": true or false')
                    continue
                record = {'met': answer['met'], 'note': _text(answer.get('note'))}
                if answer['met']:
                    problem = evidence_problem(answer.get('evidence'))
                    if problem:
                        add(f'met condition "{condition}": {problem}')
                        continue
                    record['evidence'] = str(Path(answer['evidence']).expanduser().resolve())
                kept['checklist'][condition] = record
    blocker = _text(result.get('blocker'))
    if kept.get('outcome') == 'inconclusive':
        kept['blocker'] = blocker
        if not blocker:
            add('an inconclusive experiment names what blocked it (blocker)')
    elif not learned:
        add('say what is now known, in plain words (learned)')
    return problems, kept, entry


def _same_measurement(row: dict[str, Any], value: float, evidence: list[dict[str, Any]]) -> bool:
    """Whether a finished experiment already holds this value, read from the same place."""
    sources = {(record.get('path'), record.get('locator')) for record in evidence if record.get('locator')}
    before = _number(row.get('value'))
    return (before is not None and math.isclose(before, value) and bool(sources)
            and any((record.get('path'), record.get('locator')) in sources for record in row.get('evidence') or []))


def _forced(snap: dict[str, Any], identifier: str) -> tuple[str, str] | None:
    """The decision the gate makes by itself once an experiment is finished."""
    entry, charter = _entry(snap, identifier), snap['charter']
    target = charter['target']
    if entry['outcome'] == 'hit':
        shown = (f"{_text(target.get('metric')) or 'the metric'} {entry.get('value')} against "
                 f"{target.get('operator')} {target.get('value')}") if _number(target.get('value')) is not None else 'every condition is met'
        return 'stop_target', f'the target is met: {shown}'
    misses = snap['counts']['consecutive_misses']
    if entry['outcome'] == 'miss' and misses >= charter['budget']['consecutive_misses']:
        return 'stop_misses', f'{misses} misses in a row'
    if snap['counts']['budget_left'] <= 0:
        return 'stop_exhausted', f"the budget of {charter['budget']['experiments']} experiments is spent"
    return None


def finish(run, identifier, result: dict[str, Any], home=None) -> dict[str, Any]:
    """Close an experiment with its evidence; hit or miss is judged here, then the stop rules run."""
    run = find_run(run, home)
    with locked(run):
        snap = snapshot(run)
        problems, result, entry = _result(snap, identifier, result)
        if problems:
            raise ValueError('; '.join(problems))
        if entry.get('kind', 'target') != 'analysis' and result.get('outcome') != 'inconclusive':
            result['outcome'] = 'hit' if target_met(result, snap['charter']) else 'miss'
        result['judged'] = judged_target(snap['charter'])
        _append(run, 'experiment.finished', {'id': entry['id'], 'result': result})
        snap = snapshot(run)
        forced = _forced(snap, entry['id'])
        if forced:
            decision, reason = forced
            _append(run, 'decision', {'experiment': entry['id'], 'decision': decision, 'by': 'gate', 'reason': reason})
            _set_state(run, snapshot(run), FORCED_STATE[decision], 'gate', reason)
        snap = write_views(run)
        return {'experiment': entry['id'], 'outcome': result.get('outcome'), 'forced': forced and forced[0],
                'decision_required': forced is None, 'state': snap['state'], 'counts': snap['counts'],
                'best': snap['best'], 'next': snap['next']}


def _decision(snap: dict[str, Any], identifier: Any, decision: Any) -> tuple[list[str], dict[str, Any], dict[str, Any] | None]:
    problems: list[str] = []
    add = problems.append
    entry = _entry(snap, identifier)
    decision = decision if isinstance(decision, dict) else {}
    if entry is None:
        return [f'there is no experiment {identifier} in this run'], {}, None
    if entry['state'] != 'finished':
        return [f'experiment {identifier} is not finished: finish it first'], {}, entry
    if entry.get('decision'):
        return [f'experiment {identifier} already has the decision {entry["decision"]}'], {}, entry
    name = _text(decision.get('decision'))
    if name not in CHOSEN:
        add(f'decision must be one of {sorted(CHOSEN)}')
    reason = _text(decision.get('reason'))
    if not reason:
        add('a decision needs its reason (reason)')
    elif len(reason) > TEXT_LIMIT:
        add(f'the reason is longer than {TEXT_LIMIT} characters')
    hypothesis = _text(decision.get('hypothesis'))
    if name == 'revise' and not hypothesis:
        add('a revised hypothesis needs its new wording (hypothesis)')
    following = _text(decision.get('next'))
    if name in {'go_deeper', 'follow_up'} and not following:
        add('name the next experiment in one sentence (next)')
    kept = {'experiment': entry['id'], 'decision': name, 'by': 'agent', 'reason': reason,
            'next': following, 'hypothesis': hypothesis}
    return problems, kept, entry


def decide(run, identifier, decision: dict[str, Any], home=None) -> dict[str, Any]:
    """Record what the agent decided after an experiment: continue on the same line, revise, reject or stop."""
    run = find_run(run, home)
    with locked(run):
        problems, decision, _ = _decision(snapshot(run), identifier, decision)
        if problems:
            raise ValueError('; '.join(problems))
        _append(run, 'decision', decision)
        snap = snapshot(run)
        if decision['decision'] == 'reject':
            _set_state(run, snap, 'rejected', 'agent', decision['reason'])
        elif decision['decision'] == 'stop_blocked':
            _set_state(run, snap, 'blocked', 'agent', decision['reason'])
        return write_views(run)


def park(run, text: str, home=None) -> dict[str, Any]:
    """Put an idea aside for the end of the run instead of chasing it."""
    text = _text(text)
    if not text:
        raise ValueError('name the tangent in a few words')
    run = find_run(run, home)
    with locked(run):
        _append(run, 'tangent.parked', {'text': text[:TEXT_LIMIT]})
        return write_views(run)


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
            raise ValueError(f"experiment {snap['open']} is open: finish it as inconclusive with the blocker, "
                             'then decide stop_blocked')
        if snap['state'] != 'running':
            raise ValueError(f"the run is {snap['state']}: nothing to block")
        _set_state(run, snap, 'blocked', 'agent', text[:TEXT_LIMIT])
        return write_views(run)


def change_state(run, action: str, reason: str = '', home=None) -> dict[str, Any]:
    """pause, resume or stop a run, by the user."""
    run = find_run(run, home)
    if action not in TRANSITIONS:
        raise ValueError(f'unknown state change {action!r}')
    with locked(run):
        snap = snapshot(run)
        allowed, target = TRANSITIONS[action]
        if snap['state'] not in allowed:
            hint = ('; steer it with a new target to reopen it' if snap['state'] in {'completed', 'rejected'}
                    else '; steer it to extend the budget' if snap['state'] == 'exhausted' else '')
            raise ValueError(f'cannot {action} a run that is {snap["state"]}{hint}')
        if action == 'resume' and snap['counts']['budget_left'] <= 0 and not snap['target_met']:
            raise ValueError('the budget is spent: extend it first, for example '
                             f'/research_depth steer {run.name} allow four more experiments')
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
        identifier = f'S{len(snap["steers"]) + 1:02d}'
        _append(run, 'steer.requested', {'id': identifier, 'message': message[:8 * TEXT_LIMIT]})
        snap = snapshot(run)
        if snap['state'] != 'running':
            _set_state(run, snap, 'running', 'user', f'steer {identifier}')
        return write_views(run)


def apply_steer(run, data: dict[str, Any], home=None) -> dict[str, Any]:
    """Fold an applied steer into the charter; the charter changes only here, and only for a steer."""
    run = find_run(run, home)
    data = data if isinstance(data, dict) else {}
    identifier, summary = _text(data.get('steer')), _text(data.get('summary'))
    changes = data.get('changes') or {}
    if not isinstance(changes, dict):
        raise ValueError('changes must be an object of charter fields')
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
            raise ValueError(f"experiment {snap['open']} is open: finish it before applying the steer")
        unknown = sorted(set(changes) - AMENDABLE)
        if unknown:
            raise ValueError(f'the charter fields {unknown} cannot be amended')
        charter = {**snap['charter'], **changes, 'version': snap['charter']['version'] + 1}
        problems = charter_problems(charter)
        if problems:
            raise ValueError('the amended charter is not valid: ' + '; '.join(problems))
        before = snap['charter']
        _append(run, 'charter.amended', {'steer': identifier, 'reason': steer['message'],
                                         'changes': {key: {'from': before.get(key), 'to': changes[key]} for key in sorted(changes)},
                                         'charter': charter})
        _write_json(run / 'charter.json', charter)
        _append(run, 'steer.applied', {'id': identifier, 'summary': summary, 'changes': sorted(changes)})
        return write_views(run)
