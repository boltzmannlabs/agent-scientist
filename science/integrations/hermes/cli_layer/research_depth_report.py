"""What a research-depth run says about itself: the status card, the findings, the report and the
bundle `/explain_video` reads. Every fact here comes from the ledger; the agent supplies only the
findings, and those are checked for shape and length before they are used.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

try:
    from science_layer import research_depth_ledger as ledger
except ImportError:                      # run as a plain script from the source folder
    import research_depth_ledger as ledger

STATE_WORDS = {'running': 'In progress', 'paused': 'Paused', 'completed': 'Target met',
               'rejected': 'Hypothesis rejected', 'stopped': 'Stopped', 'exhausted': 'Budget spent',
               'blocked': 'Blocked'}
EVIDENCE_WORDS = {'computational': 'Computational evidence only; nothing here was validated at the bench',
                  'experimental': 'Includes experimental evidence; each result names what it cites'}
DECISION_WORDS = {'go_deeper': 'go deeper', 'follow_up': 'decisive follow-up', 'revise': 'revise the hypothesis',
                  'reject': 'reject the hypothesis', 'stop_target': 'stop: target met',
                  'stop_misses': 'stop: too many misses in a row', 'stop_exhausted': 'stop: budget spent',
                  'stop_blocked': 'stop: blocked'}
# The synthesis an agent writes must carry these second-level headings, each with text under it.
HEADINGS = ('What is now known', 'Counterevidence and misses', 'Where the edge is',
            'What blocks the next layer', 'Next step')
FINDING_WORD_CAP = 600


def baseline_text(charter: dict[str, Any]) -> str:
    baseline = charter.get('baseline') if isinstance(charter.get('baseline'), dict) else {}
    value = ledger._number(baseline.get('value'))
    if value is not None:
        source = f" ({ledger._text(baseline.get('source'))})" if ledger._text(baseline.get('source')) else ''
        return f"{ledger._text(baseline.get('metric'))} {value}{source}"
    return ledger._text(baseline.get('statement')) or 'none stated before this run'


def target_text(charter: dict[str, Any]) -> str:
    target = charter['target']
    if ledger._number(target.get('value')) is not None:
        return f"{ledger._text(target.get('metric')) or 'the metric'} {target['operator']} {target['value']}"
    items = ledger._checklist(charter)
    return f"{len(items)} conditions, each needing evidence: " + '; '.join(items)


def _result_text(row: dict[str, Any]) -> str:
    outcome = row.get('outcome')
    if outcome == 'inconclusive':
        return 'inconclusive'
    if outcome == 'learned':
        return 'learned'
    if ledger._number(row.get('value')) is not None:
        unit = ledger._text(row.get('unit'))
        return f"{row['value']}{' ' + unit if unit else ''}, {'target met' if outcome == 'hit' else 'target not met'}"
    met = [item for item, answer in (row.get('checklist') or {}).items() if answer.get('met')]
    return f"{len(met)} of {len(row.get('checklist') or {})} conditions met, {'target met' if outcome == 'hit' else 'target not met'}"


def _files(row: dict[str, Any]) -> list[str]:
    files = [record.get('path') for record in row.get('evidence') or [] if record.get('path')]
    files += [answer.get('evidence') for answer in (row.get('checklist') or {}).values() if answer.get('evidence')]
    return list(dict.fromkeys(files))


def status_card(snap: dict[str, Any]) -> str:
    """The run in a dozen lines, for the terminal."""
    charter, counts = snap['charter'], snap['counts']
    state = STATE_WORDS.get(snap['state'], snap['state'])
    lines = [f"Research depth · {snap['run_id']} · {state}",
             f"Question: {charter['question']}",
             f"Baseline: {baseline_text(charter)}",
             f"Target: {target_text(charter)}",
             f"Budget: {counts['started']} of {counts['budget']} experiments started · "
             f"{counts['consecutive_misses']} of {charter['budget']['consecutive_misses']} misses in a row · "
             f"{counts['hits']} met the target, {counts['misses']} missed, "
             f"{counts['inconclusive']} inconclusive, {counts['learned']} analysis"]
    best = snap['best']
    lines.append('Best so far: ' + (f"{best['value']}{' ' + best['unit'] if best['unit'] else ''} "
                                    f"({best['experiment']})" if best else 'nothing measured'))
    lines.append('Next: ' + snap['next'])
    why = (snap['blocker'] or snap['state_reason']) if snap['state'] != 'running' else None
    if why:
        lines.append(f"{state} because: {why}")
    if snap['pending_steers']:
        lines.append('Steer waiting to be applied: ' + ', '.join(snap['pending_steers']))
    if snap['tangents']:
        lines.append(f"Parked tangents: {len(snap['tangents'])}")
    lines.append(f"Folder: {snap['folder']}")
    return '\n'.join(lines)


def listing(home=None) -> str:
    runs = ledger.list_runs(home)
    if not runs:
        return 'No research-depth run in this profile yet. Start one with /research_depth.'
    return '\n'.join(f"{run.name} · {STATE_WORDS.get(snap['state'], snap['state']).lower()} · {snap['charter']['question']}"
                     for run in runs for snap in (ledger.snapshot(run),))


# ------------------------------------------------------------------- findings

def _sections(text: str) -> dict[str, str]:
    sections: dict[str, str] = {}
    heading = None
    for line in text.splitlines():
        if line.startswith('## '):
            heading = line[3:].strip()
            sections[heading] = ''
        elif heading is not None:
            sections[heading] += line + '\n'
    return sections


def findings_problems(text: str) -> list[str]:
    """Why a synthesis cannot be used: a missing or empty section, or more words than the cap."""
    sections = _sections(text)
    problems = []
    for heading in HEADINGS:
        if heading not in sections:
            problems.append(f'the findings need a section "## {heading}"')
        elif not sections[heading].strip():
            problems.append(f'the section "{heading}" is empty')
    words = len(re.findall(r"[\w'-]+", text))
    if words > FINDING_WORD_CAP:
        problems.append(f'the findings run to {words} words and the cap is {FINDING_WORD_CAP}: '
                        'if the report would be shorter and say more after dropping half its directions, drop them')
    return problems


def findings_sections(run: Path) -> dict[str, str] | None:
    path = Path(run) / 'findings.md'
    if not path.is_file():
        return None
    return _sections(path.read_text(encoding='utf-8'))


def save_findings(run, path, home=None) -> dict[str, Any]:
    """Take the agent's synthesis once it has the required shape; the facts stay in the ledger."""
    run = ledger.find_run(run, home)
    source = Path(path).expanduser()
    try:
        text = source.read_text(encoding='utf-8')
    except OSError as error:
        raise ValueError(f'the findings file could not be read: {error}') from error
    problems = findings_problems(text)
    if problems:
        raise ValueError('; '.join(problems))
    words = len(re.findall(r"[\w'-]+", text))
    with ledger.locked(run):
        ledger._append(run, 'findings.saved', {'words': words})
        ledger._atomic_write(run / 'findings.md', text.strip().encode('utf-8') + b'\n')
        snap = ledger.write_views(run)                 # status.json must agree with the ledger from now on
        return {'command': 'findings', 'path': str((run / 'findings.md').resolve()), 'words': words,
                'state': snap['state'], 'next': snap['next']}


# --------------------------------------------------------------------- report

def _cell(text: Any, limit: int = 180) -> str:
    line = ' '.join(ledger._text(text).split())
    if len(line) > limit:
        line = line[:limit - 1].rstrip() + '…'
    return line.replace('|', '\\|') or '—'


def _known_from_ledger(snap: dict[str, Any]) -> str:
    """What the ledger alone supports, when no synthesis was written."""
    charter = snap['charter']
    target = ledger._target(charter)
    done = [row for row in snap['experiments'] if row['state'] == 'finished']
    if not done:
        return 'Nothing has been shown yet: no experiment has finished.'
    hits = [row for row in done if row.get('outcome') == 'hit' and row.get('judged') == ledger.judged_target(charter)]
    moved = [row['id'] for row in done if row.get('outcome') == 'hit' and row not in hits]
    files = ', '.join(f'`{name}`' for name in dict.fromkeys(name for row in hits for name in _files(row))) or 'no file'
    if hits:
        row = hits[-1]
        if ledger._number(row.get('value')) is not None:
            return (f"{ledger._text(row.get('unit')) or ledger._text(target.get('metric'))} reached {row['value']} in "
                    f"{row['id']}, which meets the target ({target_text(charter)}). Evidence: {files}.")
        return f"Every condition of the target is met, last in {row['id']}. Evidence: {files}."
    learned = ' '.join(f"{row['id']}: {ledger._text(row.get('learned'))}" for row in done
                       if row.get('outcome') == 'miss' and ledger._text(row.get('learned')))
    earlier = f" {', '.join(moved)} met the target as it stood before the user moved it." if moved else ''
    best = snap['best']
    if best is None:
        blockers = '; '.join(f"{row['id']}: {row.get('blocker')}" for row in done if row.get('outcome') == 'inconclusive')
        return (f"The target ({target_text(charter)}) has not been met, and nothing has been measured on its metric yet."
                f"{earlier} {blockers}").strip()
    return (f"The target ({target_text(charter)}) has not been met. The best result is {best['value']} "
            f"({best['experiment']}), against a baseline of {baseline_text(charter)}. "
            f"What the misses rule out: {learned or 'nothing is recorded'}").strip() + earlier


def _edge_from_ledger(snap: dict[str, Any]) -> str:
    if snap['state'] == 'running':
        return ('The edge has not moved yet: the run is in progress and the target is '
                f"{'met' if snap['target_met'] else 'not met'}.")
    why = snap['stop_reason'] or snap['blocker'] or ''
    return f"The edge has {'moved' if snap['target_met'] else 'not moved'}: the run is {STATE_WORDS.get(snap['state'], snap['state']).lower()}" + (
        f' because {why}' if why else '') + '.'


def build_report(run, home=None) -> dict[str, Any]:
    """Write report.md from the ledger and the findings; the first section is always what is now known."""
    run = ledger.find_run(run, home)
    snap = ledger.snapshot(run)
    charter = snap['charter']
    findings = findings_sections(run)
    lines = [f"# Research depth · {charter['question']}", '',
             f"Run `{snap['run_id']}` · **{STATE_WORDS.get(snap['state'], snap['state'])}** · "
             f"charter version {charter['version']} · {EVIDENCE_WORDS[charter['evidence_kind']]}.", '',
             '## What is now known that was not before', '']
    lines += [findings['What is now known'].strip() if findings else _known_from_ledger(snap), '']
    budget = charter['budget']
    lines += ['## The question and its edge', '',
              f"- Question: {charter['question']}",
              f"- Strongest known result before this run: {charter['edge']['strongest_known']}",
              f"- Not shown before this run: {charter['edge']['not_shown_yet']}",
              f"- Baseline: {baseline_text(charter)}",
              f"- Target: {target_text(charter)}",
              f"- The run stops when the target is met, after {budget['consecutive_misses']} misses in a row, "
              f"when the budget of {budget['experiments']} experiments is spent, or when the user stops it.",
              f"- Evidence every result must carry: {'; '.join(charter['evidence_required'])}"]
    stated = snap['baseline'].get('stated') or {}
    if stated.get('known'):
        lines.append(f"- The baseline in plain words: {stated['known']}")
    lines += ['', '## What was tried', '']
    if not snap['experiments']:
        lines.append('No experiment has been recorded yet.')
    else:
        lines += ['| # | Builds on | Hypothesis or question | Result | Decision | Evidence |', '|---|---|---|---|---|---|']
        for row in snap['experiments']:
            decision = row.get('decision')
            shown = (f"{DECISION_WORDS[decision]} ({'by the gate' if decision in ledger.FORCED else 'chosen'})"
                     if decision else 'open' if row['state'] == 'open' else 'awaiting its decision')
            names = ', '.join(f'`{Path(name).name}`' for name in _files(row)) or '—'
            lines.append(f"| {row['id']} | {row.get('builds_on')} | {_cell(row.get('hypothesis') or row.get('question'))} "
                         f"| {_result_text(row)} | {shown} | {names} |")
    lines += ['', '## Counterevidence and misses', '']
    if findings:
        lines += [findings['Counterevidence and misses'].strip(), '']
    hard = [row for row in snap['experiments'] if row.get('outcome') in {'miss', 'inconclusive'}]
    lines += ([f"- {row['id']}, {_result_text(row)}: {ledger._text(row.get('learned')) or ledger._text(row.get('blocker'))}"
               for row in hard] or ['- Nothing has missed or failed yet.'])
    if snap['tangents']:
        lines += ['', '## Parked tangents', ''] + [f"- {item['text']}" for item in snap['tangents']]
    lines += ['', '## Where the edge is, and what blocks the next layer', '']
    if findings:
        lines += [findings['Where the edge is'].strip(), '', findings['What blocks the next layer'].strip()]
    else:
        lines.append(_edge_from_ledger(snap))
    lines += ['', '## Next step', '',
              findings['Next step'].strip() if findings else 'Not written yet: the run is still in progress.', '',
              '## Provenance', '',
              f"- Run folder: `{snap['folder']}`",
              f"- Charter versions: " + ', '.join(
                  f"v{version['version']}" + (f" (steer {version['steer']})" if version.get('steer') else '')
                  for version in snap['charter_versions'])]
    for version in snap['charter_versions']:
        if version.get('steer'):
            lines.append(f"  - v{version['version']}: {version['reason']}")
    files = list(dict.fromkeys(record['path'] for record in snap['evidence'] if record.get('path')))
    if files:
        lines.append('- Evidence files:')
        lines += [f"  - `{name}`" for name in files]
    text = '\n'.join(lines).rstrip() + '\n'
    with ledger.locked(run):
        ledger._transient_write(run / 'report.md', text.encode('utf-8'))
        ledger.write_views(run)                       # the report is part of the run's current files
    return {'command': 'report', 'path': str((run / 'report.md').resolve()),
            'words': len(re.findall(r"[\w'-]+", text)), 'state': snap['state']}


# ---------------------------------------------------------------- video bundle

def video_bundle(run, session_id=None, request: str = '') -> dict[str, Any]:
    """An evidence bundle in the form `/explain_video` reads, holding the run's own files."""
    run = ledger.find_run(run)
    snap = ledger.snapshot(run)
    charter = snap['charter']
    sources = [str((run / name).resolve()) for name in
               ('charter.json', 'status.json', 'experiments.jsonl', 'decisions.jsonl', 'evidence.jsonl',
                'parked-tangents.json', 'findings.md', 'report.md') if (run / name).is_file()]
    sources += [name for name in dict.fromkeys(record['path'] for record in snap['evidence'] if record.get('path'))
                if Path(name).is_file()]
    digest = [{'record': 'charter', **charter},
              {'record': 'counts', **snap['counts'], 'state': snap['state'], 'target_met': snap['target_met']},
              *[{'record': 'experiment', **{key: row.get(key) for key in (
                  'id', 'kind', 'builds_on', 'hypothesis', 'question', 'method', 'outcome', 'value', 'unit', 'judged',
                  'learned', 'blocker', 'decision', 'evidence', 'checklist')}} for row in snap['experiments']],
              {'record': 'decisions', 'decisions': snap['decisions']},
              {'record': 'tangents', 'tangents': [item['text'] for item in snap['tangents']]}]
    return {'schema_version': 1, 'session_id': session_id,
            'scope_start': charter['question'], 'scope_end': f'research-depth run {run.name}',
            'target_seconds': None, 'request': request, 'sources': sources, 'research_run': str(run.resolve()),
            'evidence': [{'role': 'tool', 'tool': 'research_depth', 'message_id': None,
                          'text': json.dumps(record, ensure_ascii=False)} for record in digest]}
