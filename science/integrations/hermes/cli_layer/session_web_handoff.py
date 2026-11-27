"""Release one web-owned conversation through its existing control endpoint."""

from pathlib import Path
import time

from .skill_add import Cancelled


def prepare_web_resume(session_id, owner, ui, home, current_owner):
    from gateway.control_socket import query_gateway_control
    from hermes_state import SessionDB

    metadata = owner.get('metadata') or {}
    endpoint = metadata.get('chat_control_home')
    version = metadata.get('chat_handoff_version')
    if not isinstance(endpoint, str) or not endpoint or type(version) is not int or version < 2:
        ui.show('This dashboard needs an update for per-chat transfers. Close the chat there, then resume here.')
        return False
    control = Path(endpoint)
    if not control.is_absolute() or control.parent.name != 'runtime' or not control.name.startswith('chat-control-'):
        raise ValueError('The web chat control endpoint is invalid.')

    home = Path(home).resolve()
    with SessionDB(home / 'state.db', read_only=True) as db:
        saved = db.get_session(session_id)
    if saved is None:
        raise ValueError('Conversation is not in this profile’s store.')

    stop_running = stop_sent = False
    deadline = 0.0
    try:
        ui.show('Move only this web chat to the CLI. The dashboard and other chats stay running. '
                'Saved messages are retained. No request will be rerun.')
        if ui.choose('Move this web chat here?', ('Cancel', 'Move this chat to CLI')) != 'Move this chat to CLI':
            raise Cancelled()
        while True:
            current = current_owner()
            if current is None:
                ui.show('The previous owner has released the chat. Opening the saved conversation.')
                return True
            if current != owner:
                raise ValueError('Chat ownership changed. Select the conversation again before moving it.')
            stop_sent |= stop_running
            result = query_gateway_control(control, 'chat.move', timeout=5, params={
                'session_id': owner['session_id'], 'lease_id': owner['lease_id'],
                'profile_home': str(home), 'auth_user_id': saved.get('user_id'), 'stop_running': stop_running,
            })
            if result is None:
                raise RuntimeError('The dashboard did not confirm the chat’s release. Retry /resume.')
            status = result.get('status')
            if status in {'released', 'owner_changed'}:
                if current_owner() is not None:
                    raise ValueError('Another owner still holds this chat. Select it again before resuming.')
                if cancelled := result.get('cancelled_queued', 0):
                    ui.show(f'Cancelled {cancelled} queued message(s) in the web chat.')
                ui.show('Web chat saved and released. Opening here. The dashboard stays running.')
                return True
            if status not in {'needs_stop', 'pending'}:
                raise RuntimeError(result.get('message') or 'The dashboard could not release this chat.')
            if time.monotonic() >= deadline:
                choices = ('Cancel', 'Wait longer') if stop_sent else (
                    'Cancel', 'Wait until finished', 'Stop this chat and move')
                ui.show('This chat still has running work or queued messages. Submitted remote jobs may continue.')
                choice = ui.choose('How should this chat move?', choices)
                if choice == 'Cancel':
                    raise Cancelled()
                stop_running |= choice == 'Stop this chat and move'
                deadline = time.monotonic() + 15
                ui.show('Waiting for the web chat to save and release…')
            time.sleep(1)
    except (Cancelled, KeyboardInterrupt, EOFError):
        ui.show('Move cancelled. ' + ('A stop request may already have reached the web chat.'
                                    if stop_sent else 'The web chat remains with its current owner.'))
        return False
