"""SCI presentation at native CLI lifecycle boundaries; no agent or prompt ownership."""
import os
import shlex

from hermes_cli.skin_engine import get_active_skin
from plugins.boltzmann.host import get_home, profile_name_for_home
from .status_bar import StatusBarPresentationMixin
from .activity_layout import ActivityLayoutMixin
from .response_presentation import ResponsePresentationMixin
from .usage_view import UsagePresentationMixin


def science_skin():
    skin = get_active_skin()
    # Early prototype templates used placeholder text to hide inherited artwork.
    return skin.name == 'neon-theme' and skin.banner_logo in ('', 'AGENT SCIENTIST') and not skin.banner_hero.strip()


class PresentationMixin(ActivityLayoutMixin, ResponsePresentationMixin, UsagePresentationMixin, StatusBarPresentationMixin):
    def _tui_prepare_startup_screen(self):
        from .terminal_startup import prepare_screen
        if prepare_screen():
            self._console_print('Starting Agent Scientist…')

    def _tui_print_startup(self):
        from .terminal_appearance import TerminalAppearance
        from .welcome_animation import WelcomeAnimation
        from .theme import activate_product_default
        activate_product_default()
        self._terminal_appearance = TerminalAppearance()
        self._terminal_appearance.apply(get_active_skin())
        self._welcome_animation = WelcomeAnimation() if not self._resumed and science_skin() else None
        return super()._tui_print_startup()

    def _render_science_banner(self, target_console, *, clear: bool = False, animate: bool = False):
        from hermes_cli.cli_info_mixin import banner_plan
        from .banner_art import _agentic_sciences_logo
        from .banner_science import science_welcome_panel
        if clear:
            target_console.clear()
        store, inventory, context, _ = banner_plan(self, target_console)
        inventory = inventory or {}
        tools = inventory.get('tools', [])
        skills = inventory.get('skills_by_category', {})
        if store is None:
            from hermes_cli.banner import load_banner_snapshot
            snapshot = load_banner_snapshot(self.enabled_toolsets) or {}
            tools, skills = snapshot.get('tools', []), snapshot.get('skills_by_category', {})
        if 'skills' not in self.enabled_toolsets:
            skills = {}
        if target_console.width >= 95:
            target_console.print(_agentic_sciences_logo(target_console.width))
            target_console.print()
        setup = self._sci_model_setup()
        params = dict(skin=get_active_skin(), profile=profile_name_for_home(get_home()),
            model_status=setup[0] if setup else None,
            model=self.model, provider=self.provider, cwd=inventory.get('cwd') or str(get_home()/'workspace'),
            tool_count=len(tools), skill_count=sum(len(names) for names in skills.values()),
            context_length=None if setup else inventory.get('context_length') or context,
            context_pinned=bool(inventory.get('context_pinned')),
            yolo=self._is_session_yolo_active(), width=target_console.width, compact=self.compact)
        welcome = getattr(self, '_welcome_animation', None) if animate else None
        if welcome is None or not welcome.capture(target_console, params):
            target_console.print(science_welcome_panel(**params))
        self._print_gateway_tool_warnings(inventory.get('tool_availability_warnings', []))

    def show_banner(self):
        if not science_skin():
            return super().show_banner()
        self._render_science_banner(self.console, clear=True, animate=True)

    def _cmd_clear(self, command):
        from .resume_picker import require_ready
        if getattr(self, '_side_surface', False):
            return super()._cmd_clear(command)
        try:
            require_ready(self)
        except ValueError as error:
            self._console_print(str(error))
            return True
        if self._confirm_destructive_slash(
            'clear',
            'This clears the screen and starts a new session.\n'
            'The current conversation will remain saved.',
            cmd_original=command,
        ) is None:
            return True
        if not getattr(getattr(self, '_app', None), 'is_running', False):
            return super()._cmd_clear(command)
        try:
            require_ready(self)
        except ValueError as error:
            self._console_print(str(error))
            return True
        return self._sci_leave_view(get_home(), 'main', None)

    def _display_resumed_history(self):
        from .resume_transcript import replay
        replay(self)

    def _exit_resume_commands(self, title):
        from plugins.boltzmann.host import managed_command, state_root

        root = state_root()
        cmd = managed_command(root)
        if cmd is None:
            return None
        home = get_home()
        prefix = [cmd]
        if home.parent == root / 'profiles':
            profile = 'profile:main' if home.name == 'main' else home.name
            prefix.extend(('-p', profile))
        commands = [shlex.join([*prefix, '--resume', self.session_id])]
        # The exact ID works in both Windows shells. Title quoting varies by shell.
        if title and os.name != 'nt' and title.isprintable():
            commands.append(shlex.join([*prefix, f'--resume={title}']))
        return commands

    def _tui_set_base_style(self):
        super()._tui_set_base_style()
        if science_skin():
            from importlib.resources import files
            import json
            styles=json.loads(files('science_layer').joinpath('data/terminal-base-style.json').read_text())
            self._tui_style_base.update(styles)

    def _build_tui_style_dict(self):
        from .theme import get_prompt_toolkit_style_overrides
        styles = super()._build_tui_style_dict()
        styles.update(get_prompt_toolkit_style_overrides())
        return styles

    def _apply_tui_skin_style(self):
        from .theme import activate_product_default
        activate_product_default()
        applied = super()._apply_tui_skin_style()
        if appearance := getattr(self, '_terminal_appearance', None):
            appearance.apply(get_active_skin())
        return applied

    def _tui_build_application(self, layout, kb, style):
        app = super()._tui_build_application(layout, kb, style)
        if welcome := getattr(self, '_welcome_animation', None):
            welcome.bind(app)
        return app

    def _dismiss_welcome(self):
        if not getattr(self, '_side_surface', False) and (welcome := getattr(self, '_welcome_animation', None)):
            welcome.dismiss(self)

    def _capture_modal_input_snapshot(self):
        self._dismiss_welcome()
        return super()._capture_modal_input_snapshot()

    def _tui_process_one_input(self, user_input):
        if user_input:
            self._dismiss_welcome()
        return super()._tui_process_one_input(user_input)

    def _tui_shutdown(self):
        try:
            return super()._tui_shutdown()
        finally:
            if welcome := getattr(self, '_welcome_animation', None):
                welcome.stop()
            if (activity := getattr(self, '_terminal_activity', None)) and self._app is not None:
                activity.restore(self._app.output)
            if appearance := getattr(self, '_terminal_appearance', None):
                appearance.restore()

    def _cmd_new(self, command):
        from .resume_picker import require_ready
        if getattr(self, '_side_surface', False):
            return super()._cmd_new(command)
        try:
            require_ready(self)
        except ValueError as error:
            self._console_print(str(error))
            return True
        if self._confirm_destructive_slash('new',
            'This starts a fresh session.\nThe current conversation will remain saved.',
            cmd_original=command) is None:
            return True
        if not getattr(getattr(self, '_app', None), 'is_running', False):
            return super()._cmd_new(command)
        try:
            require_ready(self)
        except ValueError as error:
            self._console_print(str(error))
            return True
        title, _ = self._split_destructive_skip(command)
        session = None
        if title.strip():
            from hermes_cli.main import _create_titled_session
            session = _create_titled_session(title.strip())
            if session is None:
                self._console_print('Could not create the named conversation. Current conversation unchanged.')
                return True
        self._console_print('Starting a fresh runtime for this profile. Saved configuration, tools and code will be reloaded. The departing conversation remains saved; background jobs are not resubmitted.')
        return self._sci_leave_view(get_home(), 'main', session)
