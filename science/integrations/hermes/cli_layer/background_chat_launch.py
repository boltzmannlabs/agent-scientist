"""Connect a terminal to an SCI CLI worker, leaving Hermes as the gateway owner."""

import os
import sys

from .background_chats import (BackgroundServiceTimeout, BackgroundTerminalUnavailable, ensure_server,
                               find_view_worker, request, terminal_environment)
from .session_handoff import StartupReview, _conversation_id
from .skill_add import Cancelled


MOVE_VIEWER = 'Move viewer'
MOVE_QUESTION = "Move this chat's viewer here? Its other terminal will detach; its agent keeps running."
STARTUP_MOVE_QUESTION = 'Move the viewer here? The same task continues; the other terminal disconnects.'


def _live_view(session_id, home):
    worker = find_view_worker(session_id, home)
    if worker:
        return worker, session_id
    logical_id = _conversation_id(home, session_id)
    return (find_view_worker(logical_id, home) if logical_id != session_id else None), logical_id


def review_target(session_id, home, ui, *, question=MOVE_QUESTION):
    from .session_handoff import _current_owner, prepare_resume

    worker, logical_id = _live_view(session_id, home)
    if worker:
        if worker['attached']:
            if ui.choose(question, ('Cancel', MOVE_VIEWER)) != MOVE_VIEWER:
                raise Cancelled()
        return {'worker': worker['id'], 'viewer': worker['viewer_id']}
    owner = _current_owner(home, session_id, logical_id)
    if owner is None:
        return None
    if owner['surface'] == 'web' and prepare_resume(session_id, ui, home=home):
        return None
    if owner['surface'] != 'web':
        ui.show('This chat is open in a terminal without viewer handoff. Disconnect in that '
                'terminal, then resume here.')
    raise Cancelled()


def _classic_target(arguments):
    args = list(arguments)
    while args and args[0] in ('--cli', 'chat'):
        args.pop(0)
    if not args:
        return ''
    if len(args) == 2 and args[0] == '--resume' and args[1]:
        return args[1]
    if len(args) == 1 and args[0].startswith('--resume='):
        return args[0].split('=', 1)[1] or None
    return None


def _resolve_session(home, target):
    from hermes_state import SessionDB

    if not (home / 'state.db').is_file():
        raise ValueError('Conversation not found in this profile.')
    with SessionDB(home / 'state.db', read_only=True) as db:
        session = db.get_session(target)
        resolved = session['id'] if session else db.resolve_session_by_title(target)
        if not resolved and target.startswith('local-'):
            resolved = db.resolve_session_id(target)
        if resolved:
            return db.get_compression_tip(resolved) or resolved
    raise ValueError('Conversation not found in this profile.')


def launch_interactive(options, arguments, home):
    """Return None when this command belongs to the foreground native CLI."""
    target = _classic_target(arguments)
    if (target is None or not options.sci_transition_id
            or options.sci_background_worker or options.sci_no_daemon
            or options.sci_view != 'main' or options.sci_seed
            or not (sys.stdin.isatty() and sys.stdout.isatty())):
        return None
    from . import views
    from .background_chat_terminal import attach

    try:
        session = _resolve_session(home, target) if target else None
        move = None
        if options.sci_move_worker:
            move = {'worker': options.sci_move_worker, 'viewer': options.sci_move_viewer}
        elif session:
            move = review_target(session, home, StartupReview(), question=STARTUP_MOVE_QUESTION)

        if move:
            worker, target_view = _live_view(session, home)
            if not worker or worker['id'] != move['worker']:
                raise ValueError('The reviewed chat worker changed. Select the chat again.')
            result = attach(move['worker'], home=home, expected_viewer=move['viewer'], view_session=target_view)
        else:
            size = os.get_terminal_size()
            try:
                if ensure_server(home) is False:
                    print("An earlier release still owns the background chat service. "
                          "Opening this chat in the foreground with the selected release.", flush=True)
                    return None
            except BackgroundServiceTimeout:
                if target:
                    raise
                # Preflight timed out before any start request was sent. Only a
                # fresh chat can enter the normal foreground path safely here.
                print("The background chat service is busy. Opening a foreground SCI chat.", flush=True)
                return None
            try:
                worker = request('start', home=home, session_id=session, cols=size.columns,
                                 rows=size.lines, terminal_env=terminal_environment())
            except BackgroundTerminalUnavailable as error:
                if target:
                    raise
                print(f"Background terminal unavailable ({error}). Opening a foreground SCI chat.", flush=True)
                return None
            result = attach(worker['id'], home=home)

        if result:
            views.request(result['home'], result['view'], result.get('session'), result.get('seed', ''),
                          move=result.get('move'), transition_id=options.sci_transition_id)
    except (Cancelled, KeyboardInterrupt, EOFError):
        print('Connection cancelled.', flush=True)
    except (OSError, RuntimeError, ValueError) as error:
        print(f'Could not connect to the chat. {error}', file=sys.stderr, flush=True)
        return 1
    return 0
