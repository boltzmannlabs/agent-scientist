"""A temporary alternate-screen transcript; the parent's scrollback stays intact."""

import asyncio
from io import StringIO

from prompt_toolkit.document import Document
from prompt_toolkit.filters import Condition
from prompt_toolkit.formatted_text import to_formatted_text
from prompt_toolkit.layout import Window
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.lexers import Lexer
from prompt_toolkit.keys import Keys
from science_layer.side_scroll import SideScrollFrame, TranscriptControl, TranscriptWindow
from science_layer.side_surface import create_surface
from hermes_cli.cli_transcript_routing import output_scope
from science_layer.terminal_links import TerminalANSI
from prompt_toolkit.widgets import TextArea


class _TranscriptLexer(Lexer):
    def __init__(self):
        self.lines = [[]]

    def lex_document(self, document):
        lines = self.lines
        return lambda row: lines[row] if row < len(lines) else []


class SideView:
    def __init__(self, cli, footer, composer):
        self.cli, self.footer, self.composer = cli, footer, composer
        self.visible = False
        self.pending_parent = []
        self.surface = create_surface(cli)
        self.bindings = self.surface._tui_build_key_bindings()
        for binding in self.bindings.bindings:
            binding.handler = self._key_handler(binding.handler)
        side_layout, _ = self.surface._tui_build_layout(self.bindings)
        self.side_composer = self.surface._sci_input
        # Side drafts never enter the on-disk main input history.
        from prompt_toolkit.history import InMemoryHistory
        self.side_composer.buffer.history = InMemoryHistory()
        self.side_buffer = self.side_composer.buffer
        self.lexer = _TranscriptLexer()
        self.transcript = TextArea(read_only=True, focusable=False, scrollbar=True, wrap_lines=True, lexer=self.lexer)
        self.transcript.control = TranscriptControl(self, self.transcript.buffer, self.lexer)
        self.transcript.window = TranscriptWindow(self, self.transcript.control)
        self.copy_status = ""
        self._ansi = ""
        self._preview = ""
        self.follow = True
        self.container = SideScrollFrame(self, [
            Window(FormattedTextControl(self.heading), height=1, style="class:hint"),
            self.transcript,
            side_layout.container,
        ])
        self.container.key_bindings=self.bindings
        self.side_buffer.on_text_changed += self._resume_composing

    def _resume_composing(self, _buffer):
        # A selection belongs to the transcript until the user starts typing again.
        if self.transcript.buffer.selection_state is not None:
            self.transcript.buffer.exit_selection()
            self.container.cancel_drag()
            self.copy_status = ""
        self.follow = True

    def _key_handler(self, callback):
        def handle(event):
            controller = getattr(self.surface, "_parent_side_controller", None)
            with output_scope(controller.emit if controller else None):
                return callback(event)
        return handle

    def heading(self):
        side = self.surface._parent_side_controller
        return (f"Side {side.number} · {side.outcome} · Ctrl+/ or F6: switch · Ctrl+C: close"
                " · /sides: choose · PgUp/PgDn or wheel: scroll") + (
            f" · {self.copy_status}" if self.copy_status else "")

    def copy_text(self, text):
        from hermes_cli.clipboard import is_remote_shell_session, write_clipboard_text

        self.cli._app.clipboard.set_text(text)
        try:
            if is_remote_shell_session() or not write_clipboard_text(text):
                self.cli._write_osc52_clipboard(text)
                self.copy_status = "Copy sent to terminal"
            else:
                self.copy_status = "Copied"
        except Exception:
            self.copy_status = "Copy failed; try Shift+drag and terminal copy"

    def selected_text(self):
        if self.side_buffer.selection_state is not None:
            _, selection = self.side_buffer.document.cut_selection()
            if selection.text:
                return selection.text
        buffer = self.transcript.buffer
        selection = buffer.selection_state
        if selection is None:
            return ""
        # prompt_toolkit highlights both endpoints of the selection.
        start, end = buffer.document.selection_range()
        return buffer.text[start:end + 1]

    def dispatch(self, fn):
        app = self.cli._app
        # All layout/buffer changes belong to the UI loop, including worker replies.
        try:
            here = asyncio.get_running_loop()
        except RuntimeError:
            here = None
        if app.loop is not None and app.loop is not here:
            app.loop.call_soon_threadsafe(fn)
        else:
            fn()

    def refresh(self):
        self.dispatch(self.cli._app.invalidate)

    def append(self, text, *, alive=lambda: True):
        def update():
            if alive():
                self._ansi += text + "\n"
                self._render()
        self.dispatch(update)

    @property
    def chat_width(self):
        # Reserve the transcript's scrollbar column so its border stays on one row.
        return max(1, self.cli._app.output.get_size().columns - 1)

    def _render_chat(self, *items):
        from rich.console import Console
        from prompt_toolkit.output import ColorDepth

        colors = {
            ColorDepth.DEPTH_1_BIT: None,
            ColorDepth.DEPTH_4_BIT: 'standard',
            ColorDepth.DEPTH_8_BIT: '256',
            ColorDepth.DEPTH_24_BIT: 'truecolor',
        }
        buffer = StringIO()
        console = Console(file=buffer, width=self.chat_width, force_terminal=True,
                          color_system=colors[self.cli._app.color_depth], highlight=False)
        for item in items:
            console.print(item)
        return buffer.getvalue().removesuffix("\n")

    def user_message(self, text):
        from .activity_layout import user_message_rule

        return self._render_chat(user_message_rule(), self.surface._format_submitted_user_message_preview(text))

    def assistant_reply(self, text):
        from .response_presentation import assistant_message_panel

        return self._render_chat(assistant_message_panel(
            text, mode=self.surface.final_response_markdown, width=self.chat_width))

    def assistant_preview(self, text):
        from hermes_cli.skin_engine import get_active_skin

        label = get_active_skin().get_branding('response_label', '☤ Sci')
        header = self.surface._stream_response_header(label, width=self.chat_width)
        return header + text

    def set_preview(self, text, *, alive):
        def update():
            if alive():
                self._preview = text
                self._render()
        self.dispatch(update)

    def _render(self):
        lines = [[]]
        for style, body, *_ in to_formatted_text(TerminalANSI(self._ansi + self._preview)):
            for index, part in enumerate(body.split("\n")):
                if index:
                    lines.append([])
                lines[-1].append((style, part))
        self.lexer.lines = lines
        content = "\n".join("".join(part for style, part in line if "[ZeroWidthEscape]" not in style)
                            for line in lines)
        buf = self.transcript.buffer
        selection = buf.selection_state
        cursor = len(content) if self.follow else min(buf.cursor_position, len(content))
        buf.set_document(Document(content, cursor), bypass_readonly=True)
        buf.selection_state = selection
        self.cli._app.invalidate()

    def capture_parent(self, text):
        """Called on the paint loop, so a pending print cannot race a screen switch."""
        if not self.visible:
            return False
        self.pending_parent.append(text)
        return True

    def select(self, visible, *, transfer_to=None):
        def switch():
            if self.visible == visible:
                return
            from cli import _cprint
            from hermes_cli.cli_render import _set_chrome_floor
            app = self.cli._app
            app.renderer.erase()
            self.visible = visible
            app.full_screen = app.renderer.full_screen = visible
            app.layout.focus(self.side_composer if visible else self.composer)
            # Main resize-replay geometry does not describe the alternate screen.
            _set_chrome_floor(None)
            if not visible:
                self.container.cancel_drag()
                pending, self.pending_parent = self.pending_parent, []
                if transfer_to is not None:
                    transfer_to.pending_parent.extend(pending)
                else:
                    with output_scope(None):
                        for text in pending:
                            _cprint(text)
            app.invalidate()
        self.dispatch(switch)

    def clear(self):
        def reset():
            from prompt_toolkit.history import InMemoryHistory
            self.container.cancel_drag()
            self._ansi = self._preview = ""
            self.lexer.lines = [[]]
            self.side_buffer.history = InMemoryHistory()
            self.side_buffer.reset()
            self.surface._attached_images.clear()
            self.transcript.buffer.set_document(Document(""), bypass_readonly=True)
            self.transcript.control.anchor = None
            self.copy_status = ""
            self.follow = True
        self.dispatch(reset)

    def scroll(self, direction, *, amount=None):
        self.transcript.window.move(direction, amount)


def copy_or_close(owner):
    view = owner._side_view
    if text := view.selected_text():
        view.copy_text(text)
        view.refresh()
    else:
        owner._side_controller.close()


def bind_keys(cli, kb):
    from science_layer.side_session import toggle
    # pt_input_extras normalizes CSI-u/modifyOtherKeys onto legacy US (Ctrl+_).
    owner = getattr(cli, "_side_owner", cli)
    kb.add("c-_", eager=True)(lambda event: toggle(owner))
    kb.add("f6", eager=True)(lambda event: toggle(owner))
    visible = Condition(lambda: bool(getattr(owner, "_side_view", None) and owner._side_view.visible))
    kb.add("c-c", filter=visible, eager=True)(lambda event: copy_or_close(owner))
    kb.add("pageup", filter=visible)(lambda event: owner._side_view.scroll(-1))
    kb.add("pagedown", filter=visible)(lambda event: owner._side_view.scroll(1))
    kb.add(Keys.ScrollUp, filter=visible)(lambda event: owner._side_view.scroll(-1, amount=3))
    kb.add(Keys.ScrollDown, filter=visible)(lambda event: owner._side_view.scroll(1, amount=3))
    kb.add("c-home", filter=visible)(lambda event: owner._side_view.transcript.window.move(0, fraction=0))
    kb.add("c-end", filter=visible)(lambda event: owner._side_view.transcript.window.move(0, fraction=1))
