"""Read-only run navigation through the CLI's existing keyboard selector."""
import json

from plugins.boltzmann.host import get_home
from science_layer.skill_add import Cancelled
from science_layer.specialist_run_display import _elapsed, _result, _state, _task, _text, _timestamp, status_view


def _matches(rows, query):
    return [row for row in rows if query in ' '.join(str(value or '') for value in
            (row.get('run_id'), row.get('specialist'), _task(row), row.get('status'),
             _result(row).get('task_outcome'))).casefold()]


def read_runs(cli, ui, *, running_only=False):
    """Read only owning-profile receipts; gateway progress uses its existing session authority."""
    from plugins.boltzmann.specialists.runs import history
    active = None
    database = getattr(cli, '_session_db', None)
    if database is not None and hasattr(database, 'call') and getattr(cli, 'session_id', None):
        try:
            active = database.call('subagent.list', session_id=cli.session_id, timeout=5)['subagents']
        except (ValueError, OSError) as error:
            active = []
            ui.show('Live progress is unavailable. Showing saved records; unresolved work remains unknown. '
                    'Refresh to retry. ' + str(error))
    rows = history(active=active)
    return [row for row in rows if row['status'] == 'running'] if running_only else rows


def _details(cli, ui, row):
    status_view(cli, ui, row)
    while True:
        action = ui.choose(f'Run {row["run_id"]}',
                           ['Back to history', 'Complete saved record (JSON)', 'Close history'])
        if action == 'Back to history':
            return True
        if action == 'Close history':
            return False
        ui.show(json.dumps(row, indent=2, ensure_ascii=False))


def browse_runs(cli, ui, rows, *, running_only=False, status=False):
    from science_layer.profile_label import profile_label
    owner = get_home().resolve()
    page, query = 1, ''
    title = 'Subagent status' if status else 'Subagent history'
    try:
        while True:
            if get_home().resolve() != owner:
                ui.show('History closed because the active profile changed.')
                return
            matches = _matches(rows, query)
            pages = max(1, (len(matches) + 9) // 10)
            page = min(page, pages)
            current = matches[(page - 1) * 10:page * 10]
            labels, display_rows = {}, {}
            for row in current:
                full_goal = ' '.join(_text(_task(row)).plain.split())
                goal = full_goal
                if len(goal) > 70:
                    goal = goal[:69].rstrip() + '…'
                state = _state(row).plain.replace('\n', ' · ')
                label = (f'{row["run_id"]} · {row["specialist"]} · '
                         f'{state} · {_elapsed(row)} — {goal}')
                labels[_text(label).plain] = row
                display_rows[_text(label).plain] = {
                    'cells': [row['run_id'], row['specialist'] + '\n' + full_goal,
                              _state(row).plain, _timestamp(row.get('started_at')) + '\n' + _elapsed(row)],
                    'compact': [row['run_id'] + ' · ' + row['specialist'], state + ' · ' + _elapsed(row), full_goal],
                }
            controls = (['Next page'] if page < pages else [])
            if page > 1:
                controls.append('Previous page')
            controls.extend(['Search', 'Refresh'])
            if query:
                controls.append('Clear search')
            controls.extend([*labels, 'Close'])
            heading = (f'{title} · {profile_label()} · {len(rows)} runs · '
                       f'{len(matches)} matches · Page {page}/{pages}. '
                       'Choose a run for details. Saved records and runtime progress; no scientific service is queried.')
            if query:
                heading += ' Search: ' + _text(query).plain
            if not matches:
                heading += ' No matching runs.'
            table = {'title': f'{title} · {profile_label()}',
                     'summary': f'{len(rows)} runs · {len(matches)} matches · Page {page}/{pages}' +
                                (' · Search: ' + query if query else ''),
                     'columns': [('Run ID', 15), ('Specialist / Task', None), ('Status', 18), ('Started / Duration', 24)],
                     'rows': display_rows}
            choice = ui.choose(heading, controls, table=table)
            if choice == 'Close':
                return
            if choice in labels:
                if not _details(cli, ui, labels[choice]):
                    return
                continue
            actions = {
                'Next page': lambda: (rows, page + 1, query),
                'Previous page': lambda: (rows, page - 1, query),
                'Search': lambda: (rows, 1, ui.ask('Search specialist, run ID, status or task (blank for all):',
                                                 allow_blank=True).casefold()),
                'Clear search': lambda: (rows, 1, ''),
                'Refresh': lambda: (read_runs(cli, ui, running_only=running_only), page, query),
            }
            rows, page, query = actions[choice]()
    except (Cancelled, KeyboardInterrupt, EOFError):
        return
