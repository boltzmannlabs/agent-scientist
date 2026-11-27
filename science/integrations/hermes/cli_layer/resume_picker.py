"""Searchable resume view; identities stay separate from display labels."""

import asyncio
from contextlib import closing

from prompt_toolkit.application import Application, get_app, in_terminal, set_app
from prompt_toolkit.data_structures import Point
from prompt_toolkit.input import create_input
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import HSplit, Layout, Window
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.widgets import TextArea

from hermes_cli.timefmt import relative_time
from tools.ansi_strip import sanitize_display_text
from . import views


class SessionPicker:
    title = "Resume conversation"
    accept_label = "resume"

    def __init__(self, cli):
        self.cli = cli
        self.limit = 50
        self.selected = 0
        self.rows = []
        self.search = TextArea(height=1, multiline=False, prompt="Search: ", style="class:input-area")
        self.search.buffer.on_text_changed += self._search_changed
        self.control = FormattedTextControl(self.fragments, get_cursor_position=lambda: Point(0, self.selected))
        self.window = Window(self.control, height=lambda: min(12, max(1, get_app().output.get_size().rows - 9)), wrap_lines=False, always_hide_cursor=True)
        self.refresh()

    def refresh(self):
        self.rows = views.conversation_rows(self.cli._session_db, self.search.text, self.limit + 1)
        self.more = len(self.rows) > self.limit
        self.rows = self.rows[:self.limit]
        self.selected = min(self.selected, max(0, len(self.rows) - 1))

    def _search_changed(self, _):
        self.selected, self.limit = 0, 50
        self.refresh()

    def move(self, delta):
        target = max(0, self.selected + delta)
        if target >= len(self.rows) and self.more:
            self.limit += 50
            self.refresh()
        self.selected = min(target, max(0, len(self.rows) - 1))

    def fragments(self):
        if not self.rows:
            return [("class:hint", "  No conversations found")]
        parts = []
        for index, row in enumerate(self.rows):
            age = row.get("activity") or relative_time(row.get("last_active"), session_id=row["id"])
            title = " ".join(sanitize_display_text(str(row.get("title") or "Untitled")).split())
            style = "class:clarify-selected" if index == self.selected else "class:clarify-choice"
            parts.append((style, self._table_row(title, age, '◉' if index == self.selected else '○') + "\n"))
        return parts

    @staticmethod
    def _table_row(title, activity, marker=" "):
        from rich.cells import set_cell_size
        columns = get_app().output.get_size().columns
        if columns < 60:
            return f"{marker} {set_cell_size(title, max(1, columns - 3))}"
        return f"{marker} {set_cell_size(title, columns - 17)}  {activity:<12}"

    def heading(self):
        return [("class:clarify-question", self._table_row("Conversation", "Activity"))]

    def application(self, *, input=None, output=None, style=None, before_render=None):
        kb = KeyBindings()
        for key, delta in (("up", -1), ("down", 1), ("pageup", -10), ("pagedown", 10)):
            kb.add(key)(lambda event, step=delta: self.move(step))

        @kb.add("enter")
        def choose(event):
            if self.rows:
                event.app.exit(result=self.rows[self.selected]["id"])

        @kb.add("escape", eager=True)
        @kb.add("c-c")
        def cancel(event):
            event.app.exit(result=None)

        from science_layer.profile_label import profile_label
        layout = HSplit([
            Window(FormattedTextControl([("class:clarify-title", f"{self.title} · {profile_label()}")]), height=1),
            self.search,
            Window(FormattedTextControl(self.heading), height=1),
            self.window,
            Window(FormattedTextControl([("class:clarify-hint", f"↑/↓ navigate · type to search · Enter {self.accept_label} · Esc cancel")]), height=1),
        ])
        return Application(layout=Layout(layout, focused_element=self.search), key_bindings=kb,
                           full_screen=False, erase_when_done=True, input=input, output=output,
                           style=style, before_render=before_render, refresh_interval=0.25)


def choose_session(cli):
    """Borrow the existing terminal on its event loop; the caller is the command worker."""
    parent = cli._app

    async def run():
        with set_app(parent):
            return await show()

    async def show():
        async with in_terminal():
            picker = SessionPicker(cli)
            def before_render(app):
                if not parent.is_running and not app.is_done:
                    app.exit(result=None)
            # The parent may still have an Escape-flush timer pending. A fresh
            # parser prevents that timer from consuming this picker's keystrokes.
            with closing(create_input()) as terminal_input:
                app = picker.application(input=terminal_input, output=parent.output,
                                         style=parent.style, before_render=before_render)
                return await app.run_async()

    # Slash commands execute in the CLI worker, never block the UI loop on itself.
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop is parent.loop:
        raise RuntimeError("Resume selection must run in the CLI command worker.")
    return asyncio.run_coroutine_threadsafe(run(), parent.loop).result()


def choose(cli):
    """Use SCI's picker without turning selection into a model clarification."""
    import sqlite3
    if not getattr(cli,'_session_db',None):
        cli._console_print('Saved conversation store unavailable; current session unchanged.')
        return None
    if not getattr(getattr(cli,'_app',None),'is_running',False):
        cli._console_print('Open the interactive CLI to browse conversations, or use /resume <session ID or title>.')
        return None
    try:
        selected=choose_session(cli)
    except (KeyboardInterrupt,EOFError):selected=None
    except (OSError,RuntimeError,ValueError,sqlite3.Error) as error:
        cli._console_print('Could not read saved conversations. Current session unchanged. '+str(error))
        return None
    if selected is None:cli._console_print('Conversation selection cancelled; current session unchanged.')
    return selected


def require_ready(cli):
    from queue import Queue
    from .side_session import busy
    if (getattr(cli,'_agent_running',False) or busy(cli)
            or getattr(cli,'_science_running_worker',None)):
        raise ValueError('Finish or explicitly cancel the running work before switching.')
    pending=getattr(cli,'_pending_input',None)
    if isinstance(pending,Queue) and not pending.empty():
        raise ValueError('Queued messages belong to this conversation. Let them finish, or use /queue list and /queue clear before switching conversations or profiles.')
