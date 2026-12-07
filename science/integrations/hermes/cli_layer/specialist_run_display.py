"""Readable local run receipts; rendering never probes workers or scientific services."""
from datetime import datetime, timezone
from io import StringIO
import json
import math
import re
import shutil
import time

from rich import box
from rich.console import Console, Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from tools.ansi_strip import sanitize_display_text


def _result(row):
    """Both native delegation envelopes and earlier flat receipts remain readable."""
    result = row.get('result') or {}
    entries = result.get('results') or []
    if not entries:
        return result
    detail = {**result, **entries[0]}
    detail['summary'] = '\n\n'.join(str(entry['summary']) for entry in entries if entry.get('summary'))
    return detail


def _task(row):
    # The dispatch token binds permissions; it is not part of the user's task.
    return re.sub(r'^\[SCI specialist [0-9a-f]{32}\]\s*', '', str(row.get('goal') or 'No task recorded'))


def _text(value):
    return Text(sanitize_display_text(str(value)))


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _timestamp(value):
    if not _number(value):
        return 'Not recorded'
    try:
        return datetime.fromtimestamp(value, timezone.utc).astimezone().strftime('%d %b %Y %H:%M %Z')
    except (OSError, ValueError, OverflowError):
        return 'Not recorded'


def _elapsed(row):
    result = _result(row)
    duration = result.get('duration_seconds')
    started, finished = row.get('started_at'), row.get('finished_at')
    if not _number(duration) and _number(started):
        if _number(finished):
            duration = finished - started
        elif row.get('status') == 'running':
            duration = time.time() - started
    if not _number(duration) or duration < 0:
        return 'Not recorded'
    seconds = int(duration)
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    return (f'{hours}h {minutes:02}m {seconds:02}s' if hours else
            f'{minutes}m {seconds:02}s' if minutes else f'{seconds}s')


def _state(row):
    status = str(row.get('status') or 'unknown').replace('_', ' ').capitalize()
    outcome = _result(row).get('task_outcome')
    if outcome in {'blocked', 'incomplete', 'failed'}:
        status += '\nTask: ' + outcome
    return _text(status)


def _width(cli):
    output = getattr(getattr(cli, '_app', None), 'output', None)
    return output.get_size().columns if output is not None else shutil.get_terminal_size((100, 24)).columns


def _render(ui, cli, content):
    buffer = StringIO()
    console = Console(file=buffer, width=_width(cli), color_system=None, force_terminal=False,
                      highlight=False, markup=False)
    console.print(content)
    ui.show(buffer.getvalue().rstrip())


def history_view(cli, ui, rows, page, *, running_only=False, status=False):
    from science_layer.profile_label import profile_label
    pages = max(1, (len(rows) + 9) // 10)
    if page > pages:
        raise ValueError(f'Page {page} is unavailable. There are {pages} page(s). Use /subagent history 1.')
    first, last = (page - 1) * 10, min(page * 10, len(rows))
    parts = [_text(f'Specialist runs: {len(rows)} · Page {page}/{pages}' +
                   (f' · Showing {first + 1}–{last}' if rows else ''))]
    if not rows:
        parts.append(_text('No running subagents in this profile.' if running_only else
                           'No saved subagent runs in this profile.'))
    elif _width(cli) >= 90:
        table = Table(box=box.SIMPLE_HEAD, expand=True, show_edge=False, padding=(0, 1))
        table.add_column('Run ID', no_wrap=True)
        table.add_column('Specialist / Task', ratio=1)
        table.add_column('Status', no_wrap=True)
        table.add_column('Started / Duration')
        for row in rows[first:last]:
            goal = _text(' '.join(_task(row).split()))
            goal.no_wrap, goal.overflow = True, 'ellipsis'
            table.add_row(_text(row['run_id']), Group(_text(row['specialist']), goal), _state(row),
                          Group(_text(_timestamp(row.get('started_at'))), _text(_elapsed(row))))
        parts.append(table)
    else:
        for row in rows[first:last]:
            preview = ' '.join(_task(row).split())
            if len(preview) > 100:
                preview = preview[:99].rstrip() + '…'
            parts.extend([Text(''), _text(row['specialist']),
                          _text('Run: ' + row['run_id']), _state(row), _text('Task: ' + preview),
                          _text('Started: ' + _timestamp(row.get('started_at'))),
                          _text('Duration: ' + _elapsed(row))])
    if rows:
        parts.extend([Text(''), _text('Details: /subagent status <run-id>')])
    if running_only and pages > 1:
        parts.append(_text('Browse all saved runs: /subagent history'))
    elif page < pages:
        parts.append(_text(f'Next page: /subagent history {page + 1}'))
    if page > 1:
        parts.append(_text(f'Previous page: /subagent history {page - 1}'))
    if any(row.get('status') == 'unknown' for row in rows[first:last]):
        parts.append(_text('Unknown means no live worker is recorded here; remote work may still be running.'))
    parts.extend([Text(''), _text('Local run records; live progress from the existing runtime. No scientific service was queried.')])
    title = 'Subagent status' if status else 'Subagent history'
    _render(ui, cli, Panel(Group(*parts), title=_text(f'{title} · {profile_label()}'), padding=(0, 1)))


def status_view(cli, ui, row):
    from science_layer.profile_label import profile_label
    result = _result(row)
    metadata = Table.grid(padding=(0, 2), expand=True)
    metadata.add_column(style='bold')
    metadata.add_column(ratio=1, overflow='fold')
    for label, value in (
        ('Specialist', row.get('specialist')), ('Run ID', row.get('run_id')),
        ('Execution status', row.get('status', 'unknown')), ('Task outcome', result.get('task_outcome')),
        ('Started', _timestamp(row.get('started_at'))), ('Finished', _timestamp(row.get('finished_at'))),
        ('Duration', _elapsed(row)), ('Model', result.get('model') or row.get('model') or 'Not recorded'),
        ('Provider', result.get('provider') or row.get('provider') or 'Not recorded'),
        ('Exit reason', result.get('exit_reason')), ('Delivery', row.get('delivery_state')),
    ):
        if value is not None:
            metadata.add_row(_text(label), _text(value))
    parts = [metadata]
    progress = row.get('progress') or {}
    if progress:
        parts.extend([Text(''), Text('Current progress', style='bold'),
                      _text(' · '.join(f'{label}: {progress[key]}' for key, label in
                                     (('current_tool', 'Tool'), ('iteration', 'Iteration'), ('tool_count', 'Tool calls'))
                                     if progress.get(key) is not None))])
    for label, value in (
        ('Task', _task(row)),
        ('Notice', row.get('note') or ('No live worker is recorded here; remote work may still be running.'
                                      if row.get('status') == 'unknown' else None)),
        ('Error', result.get('error')), ('Failure reason', result.get('failure_reason')),
        ('Output validation', result.get('schema_note')), ('Validation errors', result.get('schema_errors')),
        ('Result', result.get('summary') or 'No saved result is available.'),
        ('Report artifacts', result.get('report_artifacts')), ('Handoff warning', result.get('handoff_warning')),
        ('Transcript', row.get('transcript') or result.get('live_transcript') or 'Not retained'),
    ):
        if value:
            if not isinstance(value, str):
                value = json.dumps(value, indent=2, ensure_ascii=False)
            parts.extend([Text(''), Text(label, style='bold'), _text(value)])
    context = {label: row[key] for key, label in (('parent_run_id', 'Parent run'), ('root_run_id', 'Root run'),
               ('parent_session_id', 'Parent conversation'), ('session_id', 'Conversation'),
               ('origin_turn_id', 'Original turn'), ('assignment_id', 'Assignment'))
               if row.get(key)}
    if context:
        parts.extend([Text(''), Text('Saved context', style='bold')])
        parts.extend(_text(f'{label}: {value}') for label, value in context.items())
    parts.extend([Text(''), _text(f'Complete saved record: /subagent status {row["run_id"]} --json'),
                  _text('Local run records; live progress from the existing runtime. No scientific service was queried.')])
    _render(ui, cli, Panel(Group(*parts), title=_text(f'Subagent status · {profile_label()}'), padding=(0, 1)))
