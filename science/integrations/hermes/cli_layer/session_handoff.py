"""Review the active owner before handing a saved conversation to the CLI."""

import os
from pathlib import Path
import signal
import sqlite3
import sys
import time

import psutil

from .skill_add import Cancelled

MOVE = 'Close previous window and resume here'
WAIT = 'Wait longer'
FORCE = 'Force close old CLI'
_SUSPENDED = (psutil.STATUS_STOPPED, psutil.STATUS_TRACING_STOP)
_WAIT_SECONDS = 15


def _conversation_id(home, session_id):
    """Use the gateway's verified lineage mapping for compressed sessions."""
    path = Path(home) / 'state.db'
    if not path.is_file():
        return session_id
    from hermes_state import SessionDB
    from hermes_state_local import local_lineage_owner

    with SessionDB(db_path=path, read_only=True) as db, db._read_ctx() as conn:
        return local_lineage_owner(conn, session_id)


def _owner_process(owner):
    pid, started = owner['pid'], owner.get('process_start_time')
    if not started:
        raise ValueError('The previous process cannot be identified safely. Close it in its original terminal.')
    process = psutil.Process(pid)
    if abs(process.create_time() - float(started)) >= 0.001:
        raise ValueError('The previous process identity could not be verified. Retry from its original terminal.')
    return process


def _current_owner(home, session_id, logical_id):
    from hermes_cli.active_sessions import active_session_registry_snapshot

    owners = [row for row in active_session_registry_snapshot(home, strict=True)
              if row['session_id'] in {session_id, logical_id}]
    if len(owners) > 1:
        raise ValueError('More than one owner is recorded. Close those windows before resuming.')
    return owners[0] if owners else None


def _describe_owner(owner):
    try:
        process = _owner_process(owner)
        state = process.status()
        terminal = (process.terminal() or 'no attached terminal') if os.name == 'posix' else 'terminal details unavailable'
        if state in _SUSPENDED:
            label = 'suspended (Ctrl+Z pauses SCI; it does not close it)'
        elif state == psutil.STATUS_ZOMBIE:
            label = 'exited; retry resume to recover the saved conversation'
        else:
            label = 'process alive (this does not mean a model request is running)'
        return f'Owner: {label}; PID {process.pid}; {terminal}.'
    except (psutil.Error, ValueError, TypeError, KeyError):
        return 'Owner state could not be verified. The session lease will still be checked.'


def _close_reviewed_window(home, owner, *, force=False):
    from hermes_cli.active_sessions import _FileLock, _lease_paths, _read_entries

    state, lock = _lease_paths(registry_home=home)
    with _FileLock(lock):
        entries = _read_entries(state, strict=True)
        if owner not in entries or sum(row['pid'] == owner['pid'] for row in entries) != 1:
            raise ValueError('Chat ownership changed during review or the owner has other chats. Retry resume.')
        process = _owner_process(owner)
        if owner['surface'] != 'cli' or process.pid == os.getpid() or process.uids().real != os.getuid():
            raise ValueError('Close this chat in its owning application before resuming here.')
        if force:
            process.kill()
            return process
        stopped = process.status() in _SUSPENDED
        process.send_signal(signal.SIGTERM)
        if stopped:
            # A suspended terminal must run its graceful shutdown handler.
            process.send_signal(signal.SIGCONT)
    return process


def _wait_for_exit(process, ui):
    started = time.monotonic()
    while (remaining := _WAIT_SECONDS - (time.monotonic() - started)) > 0:
        try:
            process.wait(timeout=min(2, remaining))
            return True
        except psutil.TimeoutExpired:
            ui.show(f'Closing previous SCI window: {int(time.monotonic() - started)}s elapsed…')
    return False


def prepare_resume(session_id, ui, *, home):
    """Review the prior owner. The destination still has to claim the native lease."""
    stop_requested = False
    try:
        logical_id = _conversation_id(home, session_id)
        owner = _current_owner(home, session_id, logical_id)
        if owner is None:
            return True
        ui.show(_describe_owner(owner))
        if owner['surface'] == 'web':
            from .session_web_handoff import prepare_web_resume

            return prepare_web_resume(session_id, owner, ui, home,
                                      lambda: _current_owner(home, session_id, logical_id))
        if owner['surface'] == 'side':
            ui.show('This side chat is open in its parent CLI. Use Ctrl+/ there to view it. '
                    'Ctrl+Q closes its view.')
            return False
        if owner['surface'] != 'cli' or os.name != 'posix' or owner['pid'] == os.getpid():
            ui.show('Close this chat in its owning application, then resume it here.')
            return False
        ui.show('Moving this chat closes the entire previous CLI and can interrupt its local turn '
                'and background work. Saved messages are retained. Submitted remote jobs may continue.')
        if ui.choose('Move this chat here?', ('Cancel', MOVE)) != MOVE:
            raise Cancelled()
        if _current_owner(home, session_id, logical_id) is None:
            return True
        process = _close_reviewed_window(home, owner)
        stop_requested = True
        if not _wait_for_exit(process, ui):
            if _current_owner(home, session_id, logical_id) is None:
                return True
            ui.show('The previous CLI still owns this chat. Force closing it can lose unsaved '
                    'output and leave running jobs behind.')
            choice = ui.choose('How should recovery continue?', ('Cancel', WAIT, FORCE))
            if choice == 'Cancel':
                raise Cancelled()
            if _current_owner(home, session_id, logical_id) is None:
                return True
            if choice == FORCE:
                _close_reviewed_window(home, owner, force=True)
            if choice not in (WAIT, FORCE) or not _wait_for_exit(process, ui):
                ui.show('The previous CLI still owns this chat. Retry after it exits.')
                return False
    except (Cancelled, KeyboardInterrupt, EOFError):
        ui.show('Move cancelled. ' + ('The request to close the previous CLI was already sent.'
                                    if stop_requested else 'The current chat remains open.'))
        return False
    except psutil.NoSuchProcess:
        return True  # The native lease claim still checks for a replacement owner.
    except (OSError, RuntimeError, ValueError, sqlite3.Error, psutil.Error) as error:
        ui.show(f'Could not move this chat safely. {error}')
        return False
    ui.show('Previous CLI exited. Opening the saved conversation. No request will be rerun.')
    return True


class StartupReview:
    """Use the shared standalone menu before the live composer starts."""

    def show(self, text):
        print(text, flush=True)

    def choose(self, title, choices):
        from hermes_cli.curses_ui import curses_single_select

        actions = [choice for choice in choices if choice != 'Cancel']
        index = curses_single_select(title, actions, default_index=len(actions), classic=True)
        if index is None:
            raise Cancelled()
        return actions[index]


def offer_startup_resume(session_id, *, home):
    if sys.stdin.isatty() and sys.stdout.isatty():
        try:
            return prepare_resume(session_id, StartupReview(), home=home)
        except (KeyboardInterrupt, EOFError):
            return False
    return False
