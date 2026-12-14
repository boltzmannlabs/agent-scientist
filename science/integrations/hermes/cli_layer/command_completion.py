"""SCI plugin argument hints inside the native slash-command dropdown."""

from prompt_toolkit.auto_suggest import AutoSuggest, Suggestion
from prompt_toolkit.completion import Completer, Completion, ThreadedCompleter

from .command_visibility import show_skill_shortcut


# Plugin commands are outside Hermes' builtin SUBCOMMANDS registry. Keep their
# argument metadata at the integration boundary, not in the upstream runtime.
COMMAND_ARGUMENTS = {
    '/subagent': (
        ('run', 'Run a saved specialist'),
        ('show', 'Read a saved specialist definition'),
        ('edit', 'Review and edit a specialist'),
        ('copy', 'Copy to another profile for review'),
        ('duplicate', 'Duplicate with a new name'),
        ('export', 'Export a reviewed definition'),
        ('import', 'Import a definition for review'),
        ('package', 'Manage specialist packages'),
        ('catalog', 'Browse the package catalog'),
        ('enable', 'Enable a reviewed specialist'),
        ('disable', 'Disable a specialist'),
        ('delete', 'Delete a saved specialist'),
        ('status', 'Inspect specialist runs'),
        ('history', 'Browse completed specialist runs'),
        ('stop', 'Stop an owned live run'),
        ('steer', 'Send guidance to an owned live run'),
    ),
    '/add_skill': (('status', 'Inspect the current skill draft'),
                   ('retry', 'Continue a recoverable draft')),
    '/capabilities': (('search', 'Search this profile\'s capabilities'),
                      ('setup', 'Set up missing scientific integrations')),
    '/boltzmann_tools': (('search', 'Search the scientific tool catalog'),),
    '/research_depth': (('start', 'Plan and start an investigation'),
                        ('status', 'Where a run is'),
                        ('list', 'Every run of this profile'),
                        ('steer', 'Carry a message into a run'),
                        ('resume', 'Continue a paused, stopped or blocked run'),
                        ('pause', 'Hold a run'),
                        ('stop', 'End a run'),
                        ('report', 'Write the report from the ledger'),
                        ('video', 'Hand the run to /explain_video')),
    '/curriculum': (('start', 'Start an adaptive subgoal curriculum from one goal'),
                    ('status', 'Where a run is'),
                    ('list', 'Every curriculum run of this profile'),
                    ('steer', 'Carry a message into a run'),
                    ('resume', 'Continue a paused, stopped or blocked run'),
                    ('pause', 'Hold a run'),
                    ('stop', 'End a run'),
                    ('report', 'Write report.md from the ledger')),
}


def _argument_context(document):
    text = document.text_before_cursor
    if not text.startswith('/'):
        return None
    parts = text.split(maxsplit=1)
    command = parts[0].lower()
    if command not in COMMAND_ARGUMENTS:
        return None
    partial = parts[1] if len(parts) > 1 else ''
    # Names, assignments and search queries remain free text after the action.
    if any(c.isspace() for c in partial):
        return None
    return command, partial, not any(c.isspace() for c in text)


class ScientistCommandCompleter(Completer):
    def __init__(self, native, command_available):
        self.native = native
        self.command_available = command_available

    def argument_completions(self, document):
        context = _argument_context(document)
        if context is None:
            return None
        command, partial, needs_space = context
        if not self.command_available(command):
            return []
        lowered = partial.lower()
        return [Completion((' ' if needs_space else '') + name,
                           start_position=-len(partial), display=name,
                           display_meta=description)
                for name, description in COMMAND_ARGUMENTS[command]
                if name.startswith(lowered) and name != lowered]

    def get_completions(self, document, complete_event):
        arguments = self.argument_completions(document)
        if arguments is not None:
            yield from arguments
            return
        for completion in self.native.get_completions(document, complete_event):
            label = completion.display_text
            if not show_skill_shortcut(label):
                continue
            if label.startswith('/') and not self.command_available(label):
                continue
            if label == '/login':
                # Native completion can retain a label imported before plugin
                # language packs load. Resolve SCI's shared description now.
                from hermes_cli.commands import resolve_command
                completion = Completion(completion.text, start_position=completion.start_position,
                    display=completion.display, display_meta=resolve_command('login').describe(),
                    style=completion.style, selected_style=completion.selected_style)
            yield completion


class ScientistCommandAutoSuggest(AutoSuggest):
    def __init__(self, native, completer):
        self.native = native
        self.completer = completer

    def get_suggestion(self, buffer, document):
        arguments = self.completer.argument_completions(document)
        if arguments is not None:
            for completion in arguments:
                consumed = -completion.start_position
                return Suggestion(completion.text[consumed:])
            return None
        suggestion = self.native.get_suggestion(buffer, document) if self.native else None
        if suggestion and document.text_before_cursor.startswith('/'):
            completed = document.text_before_cursor + suggestion.text
            for token in completed.split():
                if not token.startswith('/'):
                    continue
                if not show_skill_shortcut(token):
                    return None
                if token.casefold() == '/boltzmann_logout' and not has_logout_state():
                    return None
        return suggestion


def has_logout_state():
    from .boltzmann_logout import has_local_login_state
    return has_local_login_state()


def configure_command_completion(input_area, cli):
    """Retain native threading, history, input processors and change handlers."""
    threaded = input_area.buffer.completer
    native = threaded.completer if isinstance(threaded, ThreadedCompleter) else threaded
    completer = ScientistCommandCompleter(native, cli._command_available)
    input_area.buffer.completer = ThreadedCompleter(completer)
    input_area.buffer.auto_suggest = ScientistCommandAutoSuggest(
        input_area.buffer.auto_suggest, completer)
    return input_area
