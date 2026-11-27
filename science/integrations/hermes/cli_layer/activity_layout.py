"""SCI's classic activity/composer layout over the native CLI controllers."""
import time
from rich.markup import escape as _escape
from agent.i18n import t
from prompt_toolkit.layout import Window


USER_MESSAGE_LABEL = '● You:'


def user_message_rule():
    from rich.rule import Rule
    from hermes_cli.skin_engine import get_active_skin

    return Rule(style=get_active_skin().get_color("session_border"))


class ActivityLayoutMixin:
    def _init_display_options(self, verbose, compact):
        super()._init_display_options(verbose, compact)
        # SCI owns its terminal presentation; do not inherit a changed upstream
        # UI default or rewrite a profile's saved settings to select it.
        from hermes_cli.cli_modern_layout import set_active
        self._modern_layout = False
        set_active(False)

    def _build_tui_layout_children(
        self, *, sudo_widget, secret_widget, connection_widget=None,
        approval_widget, slash_confirm_widget=None, clarify_widget,
        model_picker_widget=None, command_palette_widget=None, spinner_widget=None,
        spacer, status_bar, input_rule_top, image_bar, input_area, input_rule_bot,
        voice_status_bar, completions_menu,
    ):
        # The original SCI order: activity above the input, status below it.
        # Additional SCI/native widgets retain their own visibility/ownership.
        ordered = [
            Window(height=0),
            getattr(getattr(self, '_welcome_animation', None), 'widget', None),
            sudo_widget, secret_widget, connection_widget, approval_widget,
            slash_confirm_widget, clarify_widget, model_picker_widget,
            command_palette_widget, spinner_widget, spacer,
            *self._get_extra_tui_widgets(),
            getattr(self, '_pet_widget', None),
            getattr(self, '_stash_panel_widget', None),
            getattr(self, '_subagent_dock_widget', None),
            input_rule_top, image_bar, input_area, input_rule_bot,
            voice_status_bar, status_bar, completions_menu,
        ]
        return [item for item in ordered if item is not None]

    def _tui_placeholder_text(self):
        hint = super()._tui_placeholder_text()
        if self.busy_input_mode == 'queue' and hint == t('cli.tui.placeholder_busy'):
            return 'Enter queues · /steer guides this turn · Ctrl+C stops'
        return hint

    def _get_tui_prompt_fragments(self):
        fragments = super()._get_tui_prompt_fragments()
        if self._secret_state and not self._sudo_state:
            return [('class:secret-prompt' if style == 'class:sudo-prompt' else style, text)
                    for style, text in fragments]
        return fragments

    def _print_user_message_preview(self, user_input: str) -> None:
        """Render a user message using the normal chat scrollback style."""
        from cli import ChatConsole
        from tools.process_registry_notifications import TimelineNotification
        if isinstance(user_input, TimelineNotification):
            from gateway.warning_notifications import render_notification
            render_notification(lambda: ChatConsole().print(f"[dim]◈ {_escape(user_input.display_text)}[/dim]"),
                                platform="cli", diagnostic=user_input.notification_category == "diagnostic")
            return
        ChatConsole().print(user_message_rule())
        ChatConsole().print(self._format_submitted_user_message_preview(str(user_input or "")))

    def _format_submitted_user_message_preview(self, user_input: str) -> str:
        """Format the submitted user-message scrollback preview."""
        from cli import _accent_hex, datetime
        ts_suffix = (
            f" [dim]{datetime.now().strftime(getattr(self, 'timestamp_format', '%H:%M'))}[/]"
            if getattr(self, "show_timestamps", False) else "")
        lines = user_input.split("\n")
        if len(lines) <= 1:
            return f"[bold {_accent_hex()}]{USER_MESSAGE_LABEL}[/] {_escape(user_input)}{ts_suffix}"

        first_lines = max(1, int(getattr(self, "user_message_preview_first_lines", 2)))
        last_lines = max(0, int(getattr(self, "user_message_preview_last_lines", 2)))
        head = lines[:first_lines]
        tail_count = min(last_lines, max(0, len(lines) - len(head)))
        tail = lines[-tail_count:] if tail_count else []
        hidden_middle_count = len(lines) - len(head) - len(tail)
        if hidden_middle_count < 0:
            hidden_middle_count = 0
            tail = []

        preview_lines = [f"[bold {_accent_hex()}]{USER_MESSAGE_LABEL}[/] {_escape(head[0])}{ts_suffix}"]
        preview_lines.extend(_escape(line) for line in head[1:])
        if hidden_middle_count > 0:
            key = "cli.stream.preview_more_lines_one" if hidden_middle_count == 1 else "cli.stream.preview_more_lines_other"
            preview_lines.append(f"[dim]{_escape(t(key, count=hidden_middle_count))}[/]")
        preview_lines.extend(_escape(line) for line in tail)
        return "\n".join(preview_lines)

    def _tui_spinner_loop(self):
        from .background_chats import publish_cli_state
        from .terminal_activity import TerminalActivity
        self._terminal_activity = TerminalActivity()
        while not self._should_exit:
            if not self._app:
                time.sleep(0.1)
                continue
            if self._app.is_running:
                publish_cli_state(self)
                self._app.loop.call_soon_threadsafe(self._terminal_activity.update, self)
            monitor = getattr(self, '_subagent_monitor', None)
            if monitor is not None:
                monitor.tick()
            side = getattr(self, '_side_controller', None)
            if self._command_running or (side and side.active and side.running):
                self._invalidate(min_interval=0.1)
                time.sleep(0.1)
            else:
                # Native turn events refresh main activity. An idle CLI must not
                # repaint its conversation simply to animate a terminal tab.
                time.sleep(0.2)
