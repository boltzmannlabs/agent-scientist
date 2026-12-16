"""Paint the native display history with the same renderers as live SCI chat."""

from rich.console import Group
from rich.text import Text

from .activity_layout import USER_MESSAGE_LABEL, user_message_rule


def saved_history(cli):
    """Read the full display history through the profile's native session reader."""
    db = getattr(cli, '_session_db', None)
    session_id = getattr(cli, 'session_id', None)
    conversations = db.get_resume_conversations(session_id) if db and session_id else None
    return (conversations and conversations[1]) or getattr(cli, 'conversation_history', []) or []


def safe_text(text):
    from agent.redact import redact_sensitive_text
    from tools.ansi_strip import sanitize_display_text

    return redact_sensitive_text(sanitize_display_text(str(text)))


def human_text(row):
    from agent.context_compressor import ContextCompressor
    from agent.message_metadata import withheld_prompt_text
    from cli import _strip_reasoning_tags
    from hermes_cli.cli_agent_setup_mixin import _RESUME_EVENT_KEYS, _user_display_text

    role = row.get('role')
    kind = row.get('display_kind')
    if role not in ('user', 'assistant') or kind == 'hidden' or kind in _RESUME_EVENT_KEYS:
        return ''
    # The display read also serves legacy rows with handoffs stored as user or
    # assistant messages. Keep any real turn that shares a row with the summary.
    row = ContextCompressor._strip_context_summary_handoff_message(row)
    if row is None or ContextCompressor._is_synthetic_compression_user_turn(row):
        return ''
    text = _user_display_text(row.get('content'))
    if role == 'user':
        text = withheld_prompt_text(row) or text
    else:
        text = _strip_reasoning_tags(text)
    return safe_text(text)


def replay(cli):
    history = getattr(cli, '_resume_display_history', cli.conversation_history)
    if not history or cli.resume_display == 'minimal':
        return

    from cli import _accent_hex, _record_output_history_entry, _suspend_output_history

    mode = cli.final_response_markdown

    def render(role, body):
        if role == 'assistant':
            return cli._build_response_panel(body, mode=mode)
        label = Text()
        label.append(USER_MESSAGE_LABEL, style=f'bold {_accent_hex()}')
        label.append(f' {body}')
        return Group(user_message_rule(), label)

    for row in history:
        body = human_text(row)
        if not body.strip():
            continue
        role = row['role']
        _record_output_history_entry(
            lambda role=role, body=body: cli._render_resume_history_panel_lines(render(role, body)))
        with _suspend_output_history():
            cli._console_print(render(role, body))
