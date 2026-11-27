"""Read-only transcript navigation for the classic CLI; no agent or tool execution."""

import json

from .resume_transcript import human_text, safe_text, saved_history


def tool_summary(body):
    """A factual preview, never a claim that a saved tool ran successfully."""
    heading, _, payload = body.partition("\n")
    try:
        data = json.loads(payload)
    except (ValueError, TypeError):
        data = None
    preview = ""
    if isinstance(data, dict):
        if heading.startswith("Call "):
            from agent.display import build_tool_preview
            preview = build_tool_preview(heading.removeprefix("Call "), data, max_len=90) or ""
        elif data.get("error"):
            preview = "error: " + str(data["error"])
    preview = " ".join(preview.split())
    if len(preview) > 90:
        preview = preview[:89] + "…"
    return heading + (" · " + preview if preview else "") + f" · {len(payload):,} chars saved"


class TranscriptView:
    """Keep disclosure state separate from both saved messages and model context."""

    def __init__(self, entries, area):
        self.entries = entries
        self.area = area
        self.expanded = set()
        self.line_entries = []
        self.starts = []
        self.refresh()

    @property
    def selected(self):
        row = self.area.buffer.document.cursor_position_row
        return self.line_entries[min(row, len(self.line_entries) - 1)] if self.line_entries else None

    def refresh(self, selected=0):
        from prompt_toolkit.document import Document
        blocks, self.line_entries, self.starts = [], [], []
        position = 0
        labels = {"user": "● You", "assistant": "☤ Sci", "event": "◈ Event"}
        for index, (role, body) in enumerate(self.entries):
            if role == "tool":
                block = ("▾ " + body if index in self.expanded else "▸ " + tool_summary(body))
            else:
                block = labels[role] + ":\n" + body
            block += "\n\n"
            self.starts.append(position)
            position += len(block)
            self.line_entries.extend([index] * block.count("\n"))
            blocks.append(block)
        text = "".join(blocks) or "No retained conversation text is available."
        cursor = self.starts[selected] if self.starts and selected is not None else 0
        self.area.buffer.set_document(Document(text, cursor_position=cursor), bypass_readonly=True)

    def toggle(self):
        index = self.selected
        if index is not None and self.entries[index][0] == "tool":
            self.expanded.symmetric_difference_update({index})
            self.refresh(index)

    def toggle_all(self):
        tools = {i for i, entry in enumerate(self.entries) if entry[0] == "tool"}
        self.expanded = set() if self.expanded == tools else tools
        self.refresh(self.selected)

    def next_tool(self, direction):
        tools = [i for i, entry in enumerate(self.entries) if entry[0] == "tool"]
        if not tools:
            return
        current = self.selected if self.selected is not None else -1
        candidates = [i for i in tools if (i - current) * direction > 0]
        index = (candidates[0] if direction > 0 else candidates[-1]) if candidates else (
            tools[0] if direction > 0 else tools[-1])
        self.area.buffer.cursor_position = self.starts[index]


def build_transcript_application(entries, *, title="Conversation", **kwargs):
    from prompt_toolkit.application import Application
    from prompt_toolkit.filters import Condition
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.layout import HSplit, Layout, Window
    from prompt_toolkit.layout.controls import FormattedTextControl
    from prompt_toolkit.search import start_search, stop_search
    from prompt_toolkit.widgets import SearchToolbar, TextArea

    search = SearchToolbar()
    area = TextArea(read_only=True, scrollbar=True, wrap_lines=True, search_field=search)
    view = TranscriptView(entries, area)
    kb = KeyBindings()
    reading = Condition(lambda: app.layout.has_focus(area))

    @kb.add("enter", filter=reading)
    def toggle(event):
        view.toggle()

    @kb.add("c-e", filter=reading)
    def toggle_all(event):
        view.toggle_all()

    @kb.add("tab", filter=reading)
    def next_tool(event):
        view.next_tool(1)

    @kb.add("s-tab", filter=reading)
    def previous_tool(event):
        view.next_tool(-1)

    @kb.add("c-f", filter=reading)
    @kb.add("/", filter=reading)
    def find(event):
        start_search(area.control)

    @kb.add("escape", eager=True)
    def back(event):
        if app.layout.has_focus(search):
            stop_search()
        else:
            app.exit()

    @kb.add("q", filter=reading)
    @kb.add("c-o", filter=reading)
    @kb.add("f8", filter=reading)
    @kb.add("c-c")
    def close(event):
        app.exit()

    footer = ("↑↓ PgUp/PgDn: scroll · Ctrl+Home/End: first/last · Tab: next tool · Enter: expand/collapse\n"
              "Ctrl+E: all details · / or Ctrl+F: search visible text · Esc/q: back to chat · Read-only")
    layout = Layout(HSplit([
        Window(FormattedTextControl(title), height=1, style="class:clarify-title"),
        area, search, Window(FormattedTextControl(footer), dont_extend_height=True, wrap_lines=True),
    ]), focused_element=area)
    app = Application(layout=layout, key_bindings=kb, full_screen=True, **kwargs)
    return app, view


def transcript_entries(rows):
    from agent.i18n import t
    from hermes_cli.cli_agent_setup_mixin import _RESUME_EVENT_KEYS

    entries = []
    call_names = {}
    for row in rows:
        kind = row.get('display_kind')
        if kind == 'hidden':
            continue
        if kind in _RESUME_EVENT_KEYS:
            metadata = row.get('display_metadata') or {}
            label = metadata.get('display_text') if kind in ('async_delegation_complete', 'process_complete') else None
            entries.append(('event', safe_text(label or t(_RESUME_EVENT_KEYS[kind]))))
            continue
        role = row.get('role')
        if (body := human_text(row)).strip():
            entries.append((role, body))
        if role == 'assistant':
            for call in row.get('tool_calls') or []:
                function = call.get('function') or {}
                name = function.get('name') or 'unknown'
                if call.get('id'):
                    call_names[call['id']] = name
                args = function.get('arguments', '')
                body = args if isinstance(args, str) else json.dumps(args, ensure_ascii=False, indent=2)
                entries.append(('tool', safe_text(f'Call {name}\n{body}')))
        elif role == 'tool':
            name = row.get('tool_name') or row.get('name') or call_names.get(row.get('tool_call_id'), 'tool')
            output = row.get('content')
            body = output if isinstance(output, str) else json.dumps(output, ensure_ascii=False, indent=2)
            entries.append(('tool', safe_text(f'Result {name}\n{body if output is not None else "[No retained output]"}')))
    return entries


def _busy(cli):
    from hermes_cli.cli_subagent_monitor import modal_prompt_active

    return modal_prompt_active(cli) or any(getattr(cli, flag, False) for flag in (
        '_agent_running', '_command_running', '_sci_wizard_open', '_science_running_worker',
    )) or getattr(getattr(cli, '_side_view', None), 'visible', False)


def transcript_available(cli):
    return not _busy(cli) and not getattr(cli, '_transcript_open', False)


def open_transcript(cli):
    import asyncio
    import sqlite3
    from contextlib import closing
    from prompt_toolkit.application import in_terminal
    from prompt_toolkit.input import create_input
    from plugins.boltzmann.host import get_home

    if not transcript_available(cli):
        return
    parent = cli._app
    if not parent or not parent.is_running:
        return
    cli._transcript_open = True

    def identity():
        return cli._session_db, cli.session_id, get_home()

    owner = identity()

    def interrupted():
        return not parent.is_running or _busy(cli) or identity() != owner

    def before_render(app):
        if interrupted() and not app.is_done:
            app.exit()

    async def run():
        try:
            async with in_terminal():
                if interrupted():
                    return
                entries = transcript_entries(saved_history(cli))
                title = 'Conversation · ' + safe_text(owner[1] or '')
                # Borrow the terminal with a fresh parser so a pending Escape
                # timer from the parent does not consume viewer keystrokes.
                with closing(create_input()) as terminal_input:
                    app, _ = build_transcript_application(
                        entries, title=title, input=terminal_input, output=parent.output,
                        style=parent.style, before_render=before_render, refresh_interval=0.25)
                    await app.run_async()
        except (OSError, RuntimeError, ValueError, sqlite3.Error) as error:
            cli._console_print('Could not open the saved transcript. ' + safe_text(error))
        finally:
            cli._transcript_open = False
            parent.invalidate()

    asyncio.get_running_loop().create_task(run())


def bind_transcript_keys(cli, kb):
    from prompt_toolkit.filters import Condition

    @kb.add('c-o', filter=Condition(lambda: transcript_available(cli)))
    @kb.add('f8', filter=Condition(lambda: transcript_available(cli)))
    def open_view(event):
        open_transcript(cli)
