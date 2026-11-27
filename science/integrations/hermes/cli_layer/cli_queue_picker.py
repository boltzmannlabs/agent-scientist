"""Edit waiting messages through the owning gateway or the local input queue."""

import asyncio

from agent.i18n import t
from hermes_cli import gateway_queue
from hermes_cli.gateway_client import GatewayClientError, GatewayRPCError
from hermes_cli.gateway_tools_notify import gateway_store
from science_layer.cli_input_queue import PendingEntry, PendingInputQueue, editable_text


class QueueView:
    def __init__(self, cli):
        self.cli = cli
        self.queue = cli._pending_input
        self.session_id = getattr(cli, 'session_id', None)
        self.store = gateway_store(cli)
        self.entries = []
        self.selected_id = None
        self.refresh()

    @property
    def valid(self):
        return (self.cli._pending_input is self.queue
                and getattr(self.cli, 'session_id', None) == self.session_id
                and gateway_store(self.cli) is self.store)

    @property
    def selected(self):
        return next((entry for entry in self.entries if entry.id == self.selected_id), None)

    def refresh(self):
        owned = gateway_queue.published_rows(self.cli, self.store) if self.store is not None else []
        self.remote_editable = {key for key, _, enabled in owned if enabled}
        self.entries = [PendingEntry(key, text) for key, text, _ in owned]
        self.entries.extend(entry for entry in self.queue.snapshot()
                            if not getattr(entry.value, 'admission_id', None))
        if self.selected is None:
            self.selected_id = self.entries[0].id if self.entries else None

    def select(self, delta):
        if self.entries:
            index = next((i for i, row in enumerate(self.entries) if row.id == self.selected_id), 0)
            self.selected_id = self.entries[(index + delta) % len(self.entries)].id

    def text_for_edit(self, entry):
        if entry is None or (isinstance(entry.id, str) and entry.id not in self.remote_editable):
            return None
        return editable_text(entry.value)

    def change(self, target, text):
        if not self.valid:
            raise ValueError(t('cli.queue.picker_changed_session'))
        if not isinstance(target.id, str):
            self.queue.change(target.id, target.value, text)
            return
        current = gateway_queue.published_rows(self.cli, self.store)
        if (target.id, target.value, True) not in current:
            raise ValueError('This message changed or already started. Reopen it before editing.')
        try:
            if text is None:
                applied = gateway_queue.remove_queued(self, self.store, target.id) == 'cancelled'
            else:
                applied = bool(gateway_queue.replace(self, self.store, target.id, text))
        except GatewayRPCError as exc:
            if str(exc) in gateway_queue.STARTED_REFUSALS:
                raise ValueError('This message already started.') from exc
            if exc.code == -32601 or str(exc) == 'unknown_method':
                raise ValueError('Restart the SCI gateway to enable queued-message deletion.') from exc
            raise ValueError(f'The gateway refused the change ({exc}).') from exc
        except GatewayClientError as exc:
            raise ValueError('The gateway did not confirm the change. Reopen the queue to check.') from exc
        if not applied:
            raise ValueError('The message is no longer waiting.')


def build_queue_application(view, **kwargs):
    from prompt_toolkit.application import Application
    from prompt_toolkit.data_structures import Point
    from prompt_toolkit.filters import Condition
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.layout import ConditionalContainer, HSplit, Layout, Window
    from prompt_toolkit.layout.controls import FormattedTextControl
    from prompt_toolkit.widgets import TextArea
    from hermes_cli.cli_subagent_monitor import _clip, modal_prompt_active

    state = {'editing': False, 'deleting': False, 'saving': False, 'target': None, 'notice': ''}
    editor = TextArea(multiline=True, wrap_lines=True, scrollbar=True)

    def listing():
        columns = app.output.get_size().columns
        from hermes_cli.cli_session_dock import _prompt_text
        return [('class:subagent-dock.selected' if entry.id == view.selected_id else '',
                 _clip(f"{'❯' if entry.id == view.selected_id else ' '} {index}. {_prompt_text(entry.value)}", columns) + '\n')
                for index, entry in enumerate(view.entries, 1)] or [('', t('cli.queue.empty'))]

    def cursor():
        index = next((i for i, entry in enumerate(view.entries) if entry.id == view.selected_id), 0)
        return Point(x=0, y=index)

    roster = Window(FormattedTextControl(listing, focusable=True, get_cursor_position=cursor))
    normal = Condition(lambda: not (state['editing'] or state['deleting'] or state['saving']))
    kb = KeyBindings()

    def footer():
        if state['saving']:
            return 'Updating queued message…'
        key = 'picker_save' if state['editing'] else 'picker_delete' if state['deleting'] else 'picker_controls'
        if not state['editing'] and app.output.get_size().columns < 60:
            key += '_compact'
        return _clip(t('cli.queue.' + key), app.output.get_size().columns)

    def finish(text, error=None):
        state['notice'] = (str(error) if error else
                           t('cli.queue.picker_deleted' if text is None else 'cli.queue.picker_saved'))
        state.update(editing=False, deleting=False, saving=False)
        view.refresh()
        if hasattr(view.cli, '_refresh_queue_dock'):
            view.cli._refresh_queue_dock()
        app.layout.focus(roster)
        app.invalidate()

    def apply(text):
        target = state['target']
        if not isinstance(target.id, str):
            try:
                view.change(target, text)
            except ValueError as exc:
                finish(text, exc)
            else:
                finish(text)
            return

        async def update():
            try:
                await asyncio.to_thread(view.change, target, text)
            except ValueError as exc:
                finish(text, exc)
            else:
                finish(text)

        state['saving'] = True
        app.create_background_task(update())

    @kb.add('up', filter=normal)
    def up(event):
        view.select(-1)

    @kb.add('down', filter=normal)
    def down(event):
        view.select(1)

    @kb.add('enter', filter=normal)
    @kb.add('e', filter=normal)
    def edit(event):
        target = view.selected
        text = view.text_for_edit(target)
        if text is not None:
            state.update(editing=True, target=target, notice='')
            editor.text = text
            app.layout.focus(editor)

    @kb.add('c-s', filter=Condition(lambda: state['editing'] and not state['saving']))
    def save(event):
        if editor.text.strip():
            apply(editor.text)

    @kb.add('delete', filter=normal)
    @kb.add('d', filter=normal)
    def delete(event):
        target = view.selected
        if view.text_for_edit(target) is not None:
            state.update(deleting=True, target=target, notice='')

    @kb.add('y', filter=Condition(lambda: state['deleting'] and not state['saving']))
    def confirm_delete(event):
        apply(None)

    @kb.add('n', filter=Condition(lambda: state['deleting'] and not state['saving']))
    @kb.add('escape', eager=True)
    def back(event):
        if state['saving']:
            return
        if state['editing'] or state['deleting']:
            state['editing'] = state['deleting'] = False
            app.layout.focus(roster)
        else:
            app.exit()

    @kb.add('c-c')
    @kb.add('f9', filter=normal)
    def close(event):
        app.exit()

    def before_render(_app):
        if not view.valid or modal_prompt_active(view.cli):
            _app.exit()
        else:
            view.refresh()

    layout = Layout(HSplit([
        Window(FormattedTextControl(lambda: t('cli.queue.pending_header', count=len(view.entries))), height=1),
        ConditionalContainer(roster, filter=~Condition(lambda: state['editing'])),
        ConditionalContainer(editor, filter=Condition(lambda: state['editing'])),
        Window(FormattedTextControl(lambda: state['notice']), height=1),
        Window(FormattedTextControl(footer), height=1),
    ]), focused_element=roster)
    from prompt_toolkit.styles import Style
    from science_layer.theme import get_prompt_toolkit_style_overrides
    kwargs.setdefault('style', Style.from_dict(get_prompt_toolkit_style_overrides()))
    app = Application(layout=layout, key_bindings=kb, full_screen=True, mouse_support=False,
                      refresh_interval=.25, before_render=before_render, **kwargs)
    return app


def open_queue(cli) -> bool:
    from contextlib import closing
    from prompt_toolkit.application import in_terminal
    from prompt_toolkit.input import create_input
    from hermes_cli.cli_subagent_monitor import modal_prompt_active
    from hermes_cli.cli_terminal_mixin import _run_on_app_loop

    app = getattr(cli, '_app', None)
    monitor = getattr(cli, '_subagent_monitor', None)
    if not app or not app.is_running or monitor is None or monitor.opening or modal_prompt_active(cli):
        return False
    if not isinstance(cli._pending_input, PendingInputQueue):
        from cli import _cprint
        _cprint(t('cli.queue.picker_restart'))
        return True
    monitor.opening = True

    async def run():
        try:
            async with in_terminal():
                # A shared input parser lets the suspended composer's Escape
                # flush timer steal the picker's Escape key. Own the parser;
                # in_terminal detaches the composer and restores it on close.
                with closing(create_input()) as picker_input:
                    picker = build_queue_application(QueueView(cli), input=picker_input, output=app.output)
                    monitor.app = picker
                    await picker.run_async()
        finally:
            monitor.app = None
            monitor.opening = False
            cli._invalidate()

    _run_on_app_loop(app, lambda: asyncio.get_running_loop().create_task(run()))
    return True
