"""What a curriculum run says about itself: the status card, run listing, and report.md.

Every fact here comes from the append-only ledger via `curriculum_ledger.snapshot`.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

try:
    from science_layer import curriculum_ledger as ledger
except ImportError:                      # run as a plain script from the source folder
    import curriculum_ledger as ledger

STATE_WORDS = {
    'running': 'In progress',
    'paused': 'Paused',
    'accomplished': 'Accomplished',
    'stopped': 'Stopped',
    'exhausted': 'Budget spent',
    'blocked': 'Blocked',
}
VERDICT_WORDS = {
    'passed': 'passed',
    'partial': 'partial progress',
    'failed': 'failed',
    'accomplished': 'goal accomplished',
    'stop_blocked': 'blocked',
}


def _cell(text: Any, limit: int = 180) -> str:
    line = ' '.join(ledger._text(text).split())
    if len(line) > limit:
        line = line[:limit - 1].rstrip() + '…'
    return line.replace('|', '\\|') or '—'


def _files(row: dict[str, Any]) -> list[str]:
    files = [record.get('path') for record in row.get('artifacts') or [] if record.get('path')]
    for winner in row.get('winners') or []:
        if winner.get('artifact'):
            files.append(winner['artifact'])
    return list(dict.fromkeys(files))


def status_card(snap: dict[str, Any]) -> str:
    """Compact terminal status card for a curriculum run."""
    spec, counts = snap['goal'], snap['counts']
    state = STATE_WORDS.get(snap['state'], snap['state'])
    lines = [
        f"Curriculum · {snap['run_id']} · {state}",
        f"Goal: {spec['goal']}",
        f"Subgoals: {counts['proposed']} of {counts['budget']} proposed · "
        f"{counts['consecutive_failures']} of {spec['budget']['consecutive_failures']} failures in a row · "
        f"{counts['passed']} passed, {counts['partial']} partial, "
        f"{counts['failed']} failed, {counts['inconclusive']} inconclusive",
    ]
    if snap['subgoals']:
        latest = snap['subgoals'][-1]
        verdict = VERDICT_WORDS.get(latest.get('verdict') or '', latest.get('verdict') or latest['state'])
        lines.append(f"Latest subgoal: {latest['id']} · {latest.get('title', '')} ({verdict})")
    if snap['latest_winners']:
        shown = ', '.join(item['candidate'] for item in snap['latest_winners'][:4])
        lines.append(f"Latest winners: {shown}")
    lines.append('Next: ' + snap['next'])
    why = (snap['blocker'] or snap['state_reason']) if snap['state'] != 'running' else None
    if why:
        lines.append(f"{state} because: {why}")
    if snap['pending_steers']:
        lines.append('Steer waiting to be applied: ' + ', '.join(snap['pending_steers']))
    lines.append(f"Folder: {snap['folder']}")
    return '\n'.join(lines)


def listing(home=None) -> str:
    runs = ledger.list_runs(home)
    if not runs:
        return 'No curriculum runs yet. Start one with /curriculum <goal>.'
    return '\n'.join(
        f"{run.name} · {STATE_WORDS.get(snap['state'], snap['state']).lower()} · {snap['goal']['goal']}"
        for run in runs for snap in (ledger.snapshot(run),)
    )


def build_report(run, home=None) -> dict[str, Any]:
    """Write report.md strictly from the ledger snapshot and return metadata."""
    run = ledger.find_run(run, home)
    snap = ledger.snapshot(run)
    spec, counts = snap['goal'], snap['counts']
    state = STATE_WORDS.get(snap['state'], snap['state'])
    lines = [
        f"# Curriculum · {spec['goal']}",
        '',
        f"Run `{snap['run_id']}` · **{state}** · goal version {spec['version']} · "
        f"{counts['proposed']} of {counts['budget']} subgoals used.",
        '',
        '## Goal',
        '',
        f"- Goal: {spec['goal']}",
        f"- Jobs policy: {spec['jobs']}",
        f"- Budget: up to {spec['budget']['subgoals']} subgoals · stop after "
        f"{spec['budget']['consecutive_failures']} failures in a row",
        '',
        '## Status and Outcome',
        '',
    ]
    if snap['goal_accomplished']:
        last = snap['judgments'][-1] if snap['judgments'] else {}
        lines.append(f"The goal was accomplished in {last.get('subgoal', 'the final subgoal')}: "
                     f"{last.get('rationale', snap['stop_reason'] or 'verified with recorded artifacts.')}")
    elif snap['state'] == 'running':
        lines.append(f"The curriculum run is in progress. Next: {snap['next']}.")
    else:
        why = snap['stop_reason'] or snap['blocker'] or snap['state_reason']
        lines.append(f"The run ended as **{state.lower()}**" + (f": {why}." if why else '.'))

    lines += ['', '## Subgoal Progression', '']
    if not snap['subgoals']:
        lines.append('No subgoal has been proposed yet.')
    else:
        lines += ['| # | Builds on | Subgoal | Verdict | Rationale | Artifacts |', '|---|---|---|---|---|---|']
        for row in snap['subgoals']:
            verdict = row.get('verdict')
            shown = VERDICT_WORDS.get(verdict, verdict) if verdict else row['state']
            names = ', '.join(f'`{Path(name).name}`' for name in _files(row)) or '—'
            lines.append(
                f"| {row['id']} | {row.get('builds_on', 'start')} | {_cell(row.get('title'))} "
                f"| {shown} | {_cell(row.get('rationale') or row.get('summary') or row.get('blocker'))} | {names} |"
            )

    lines += ['', '## Winning Candidates and Key Outputs', '']
    winners = [
        (row['id'], winner)
        for row in snap['subgoals']
        for winner in (row.get('winners') or [])
    ]
    if winners:
        for subgoal_id, winner in winners:
            artifact = f" (`{winner['artifact']}`)" if winner.get('artifact') else ''
            lines.append(f"- **{subgoal_id} · {winner['candidate']}**: {winner['reason']}{artifact}")
    else:
        lines.append('No winning candidates recorded yet.')

    rejected = [
        (row['id'], item)
        for row in snap['subgoals']
        for item in (row.get('rejected') or [])
    ]
    if rejected:
        lines += ['', '## Rejected Candidates and Lessons', '']
        for subgoal_id, item in rejected:
            lines.append(f"- **{subgoal_id} · {item['candidate']}**: {item['reason']}")

    if snap['notes'] or snap['steers']:
        lines += ['', '## Notes and Steers', '']
        for note in snap['notes']:
            lines.append(f"- Note: {note['text']}")
        for steer in snap['steers']:
            applied = f" → {steer['applied']['summary']}" if steer.get('applied') else ' (pending)'
            lines.append(f"- Steer {steer['id']}: {steer['message']}{applied}")

    lines += ['', '## Evidence Files', '']
    files = list(dict.fromkeys(record['path'] for record in snap['evidence'] if record.get('path')))
    if files:
        lines += [f"- `{name}`" for name in files]
    else:
        lines.append('No artifact files recorded yet.')

    text = '\n'.join(lines).rstrip() + '\n'
    with ledger.locked(run):
        ledger._transient_write(run / 'report.md', text.encode('utf-8'))
        ledger.write_views(run)
    return {
        'command': 'report',
        'path': str((run / 'report.md').resolve()),
        'words': len(re.findall(r"[\w'-]+", text)),
        'state': snap['state'],
    }
