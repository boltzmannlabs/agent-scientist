"""Markdown export from the same retained conversation used by SCI resume."""

import shlex
import sqlite3
from pathlib import Path

from hermes_cli.session_export import _format_timestamp, _heading_text, _session_title_or_id
from plugins.boltzmann.host import atomic_write_bytes, get_home

from .resume_transcript import human_text, safe_text, saved_history


def render_chat_export(session, messages):
    session_id = session.get('id')
    title = _heading_text(safe_text(_session_title_or_id(session)))
    lines = [f'# {title}', '']
    started = _format_timestamp(session.get('started_at'), session_id)
    for label, value in (('Model', session.get('model')), ('Started', started)):
        if value:
            lines.append(f'- {label}: `{safe_text(value)}`')
    if lines[-1]:
        lines.append('')

    for row, body in messages:
        role = 'You' if row['role'] == 'user' else 'Sci Agent'
        timestamp = _format_timestamp(row.get('timestamp'), session_id)
        suffix = f' — {safe_text(timestamp)}' if timestamp else ''
        lines.extend([f'## {role}{suffix}', '', body, ''])
    return '\n'.join(lines)


def export_chat(cli, command):
    try:
        args = shlex.split(command)
        if len(args) > 2:
            raise ValueError('Usage: /export-chat [output.md]')
        db = getattr(cli, '_session_db', None)
        session_id = getattr(cli, 'session_id', None)
        session = db.get_session(session_id) if db and session_id else None
        messages = [(row, body) for row in saved_history(cli) if (body := human_text(row)).strip()]
        if not messages:
            raise ValueError('There are no saved user/assistant messages to export.')

        if len(args) == 2:
            target = Path(args[1]).expanduser().absolute()
        else:
            safe_id = ''.join(c for c in str(session_id or 'chat') if c.isalnum() or c in '-_')
            target = get_home() / 'sessions' / 'saved' / f'sci_chat_{safe_id}.md'
        if target.is_symlink():
            raise ValueError('Export destination cannot be a symbolic link.')
        target.parent.mkdir(parents=True, exist_ok=True)
        rendered = render_chat_export(session or {'id': session_id or 'chat'}, messages)
        atomic_write_bytes(target, rendered.encode('utf-8'), mode=0o600, fsync_dir=True)
    except (ValueError, OSError, RuntimeError, sqlite3.Error) as error:
        cli._console_print('Chat export failed: ' + str(error))
        return None
    cli._console_print('Chat exported to ' + str(target))
    return target
