"""SCI terminal controls and isolated rendering for temporary side chats."""

import asyncio
from concurrent.futures import Future
from contextlib import closing, suppress
from queue import Empty
from threading import Event
from time import time
import uuid

from agent.memory_provider import spawn_context_thread
from hermes_cli.gateway_client import GatewayRPCError
from hermes_cli.cli_transcript_routing import output_scope
from tools.ansi_strip import sanitize_display_text, strip_unicode_tags

from .resume_picker import SessionPicker


class SideController:
    def __init__(self, cli, view, number):
        self.cli, self.view, self.number = cli, view, number
        self.owner = cli.session_id
        self.store = cli._session_db
        self.sid = 'side-' + uuid.uuid4().hex
        self.title = f'Side {number}'
        self._title_set = False
        self.ready, self.closed = Event(), Event()
        self.outcome = 'opening'
        self.running = False
        self.opened = False
        self.turn = None
        self.ui = view.surface
        self.ui._app = cli._app
        self.ui.session_id = self.sid
        self.ui._parent_side_controller = self

    @property
    def active(self):
        return self.view.visible

    def _call(self, action, **params):
        return self.store.call('plugin.boltzmann.side', session_id=self.owner,
                               side_id=self.sid, action=action, **params)

    def open(self):
        def run():
            try:
                self._call('open')
                self.opened = True
                if not self.running:
                    self.outcome = 'ready'
            except Exception as exc:
                self._failed(exc, opening=True)
            finally:
                self.ready.set()
                self.view.refresh()
        spawn_context_thread(run, name='sci-side-open').start()

    def emit(self, text):
        self.view.append(str(text), alive=lambda: not self.closed.is_set())

    def _failed(self, error, *, opening=False):
        self.outcome = 'failed'
        if (opening and isinstance(error, GatewayRPCError)
                and (error.code == -32601 or error.data.get('reason') == 'unknown_method')):
            self.emit('This gateway does not provide /side. Restart the SCI prototype gateway, '
                      'then open a new /side. No model request was sent.')
            return
        detail = error.data.get('detail') if isinstance(getattr(error, 'data', None), dict) else None
        self.emit('Side request stopped. ' + sanitize_display_text(str(detail or error))
                  + ' No automatic retry.')

    def rename(self, title):
        from hermes_state import SessionDB

        if self.closed.is_set():
            return
        try:
            title = SessionDB.sanitize_title(title)
        except ValueError as exc:
            self.emit(str(exc))
            return
        if not title:
            self.emit('Enter a non-empty conversation name.')
            return
        self.title, self._title_set = title, True
        self.emit(f'Side renamed to {title}.')

    def submit(self, text, images=()):
        if not self._can_receive():
            return False
        attached = [*self.ui._attached_images, *images]
        self.ui._attached_images.clear()
        return self._enqueue(text, attached)

    def _can_receive(self):
        if self.closed.is_set():
            return False
        if self.ready.is_set() and not self.opened:
            self.emit('This side could not open. Use /side to start a new one.')
            return False
        return True

    def _enqueue(self, text, attached):
        if self.closed.is_set():
            return False
        self.ui._pending_input.put((text, attached))
        if self.running:
            self.ui._refresh_queue_dock()
        else:
            self._start_next()
        return True

    def _start_next(self):
        if self.closed.is_set() or self.running:
            return
        try:
            text, attached = self.ui._pending_input.get_nowait()
        except Empty:
            return
        self.ui._refresh_queue_dock()
        visible_text = sanitize_display_text(strip_unicode_tags(text))
        if not self._title_set and (label := ' '.join(visible_text.split())):
            self.title, self._title_set = label[:70], True
        self._set_running(True)
        self.turn = turn = Future()
        self.emit(self.view.user_message(visible_text or '[attached image]'))

        def run():
            response = None
            try:
                self.ready.wait()
                if not self.opened or self.closed.is_set():
                    return
                with output_scope(self.emit):
                    content = self.ui._chat_route_images(text, attached)
                if not self.closed.is_set():
                    result = self._call('start', content=content)
                    turn.set_result(result.get('turn_id'))
                    response = self._receive()
            except Exception as exc:
                self._failed(exc)
            finally:
                if not turn.done():
                    turn.set_result(None)
                self.view.dispatch(lambda: self._finish_turn(response))
        self.worker = spawn_context_thread(run, name='sci-side-input')
        self.worker.start()

    def _finish_turn(self, response):
        if self.closed.is_set():
            return
        self.turn = None
        self._set_running(False)
        self.view.set_preview('', alive=lambda: not self.closed.is_set())
        if response is not None:
            for text in response.get('followups', ()):
                self.ui._pending_input.put((text, []))
            self._start_next()

    def steer(self, text):
        if not text:
            self.emit('Usage: /steer <message>')
            return
        if not self._can_receive():
            return
        turn = self.turn
        if turn is None:
            self._enqueue(text, [])
            return

        def run():
            turn_id = turn.result()
            if self.closed.is_set():
                return
            if not turn_id:
                self.emit('Side steering is unavailable. Reopen the side with the updated gateway.')
                return
            try:
                accepted = self._call('steer', turn_id=turn_id, text=text)['accepted']
            except Exception as exc:
                self.emit('Side steering was not confirmed. ' + sanitize_display_text(str(exc)))
                return
            if accepted:
                self.emit('Steering sent to this side at the next safe boundary.')
            else:
                self.view.dispatch(lambda: self._enqueue(text, []))

        spawn_context_thread(run, name='sci-side-steer').start()

    def _set_running(self, running):
        from agent.i18n import t

        self.running = self.ui._agent_running = running
        now = time()
        if running:
            self.outcome = 'working'
            self.ui._prompt_start_time = now
            self.ui._spinner_text = t('cli.chat.initializing_agent')
        else:
            self.ui._prompt_duration = now - self.ui._prompt_start_time
            self.ui._prompt_start_time = None
            self.ui._last_turn_finished_at = now
            self.ui._spinner_text = ''
        self.view.refresh()

    def _receive(self):
        from cli import _DIM, _RST
        from agent.display import tool_row_emoji

        preview = ''
        tool_count = 0
        while not self.closed.is_set():
            frame = self._call('poll')
            self.ui._spinner_text = ''
            for tool in frame['tools'][tool_count:]:
                self.emit(f'  {_DIM}┊ {tool_row_emoji(tool)} {sanitize_display_text(tool)}{_RST}')
            tool_count = len(frame['tools'])
            if frame['text'] != preview:
                preview = frame['text']
                rendered = self.view.assistant_preview(sanitize_display_text(preview)) if preview else ''
                self.view.set_preview(rendered, alive=lambda: not self.closed.is_set())
            if (prompt := frame.get('prompt')) and self.active:
                self._answer(prompt)
            if not frame['running']:
                self.view.set_preview('', alive=lambda: not self.closed.is_set())
                result = frame.get('response') or {}
                self.outcome = 'failed' if result.get('failed') else 'ready'
                if answer := result.get('text'):
                    self.emit(self.view.assistant_reply(sanitize_display_text(answer)))
                elif result.get('failed'):
                    self.emit('Side request stopped before a reply. No automatic retry.')
                return result
            self.closed.wait(0.2)

    def _answer(self, prompt):
        with output_scope(self.emit):
            if prompt['kind'] == 'clarify':
                answer = self.ui._clarify_callback(prompt['payload'])
            else:
                command, description = prompt['payload']
                answer = self.ui._approval_callback(command, description,
                                                    allow_permanent=False, allow_session=False)
        if not self.closed.is_set():
            self._call('answer', prompt_id=prompt['id'], answer=answer)

    def close(self):
        if self.closed.is_set():
            return
        self.closed.set()
        # Drop queued messages and their image references with the side.
        while not self.ui._pending_input.empty():
            self.ui._pending_input.get_nowait()
        self.ui._should_exit = True
        self.ui._withdraw_gateway_modal('clarify')
        if state := self.ui._approval_state:
            state['response_queue'].put('deny')
        self.view.clear()
        if self.active:
            self.view.select(False)
        deck = self.cli._side_deck
        deck.sides.pop(self.sid, None)
        if self.cli._side_view is self.view:
            self.cli._side_view = None
        if self.cli._side_controller is self:
            self.cli._side_controller = next(reversed(deck.sides.values()), None)

        def release():
            self.ready.wait()
            # An open reply can time out after the server created the fork.
            # Close by its allocated ID even when acknowledgement was lost.
            with suppress(Exception):
                self._call('close')
        spawn_context_thread(release, name='sci-side-close').start()


class _SidePicker(SessionPicker):
    title = 'Switch side conversation'
    accept_label = 'open'

    def __init__(self, deck):
        self.deck = deck
        super().__init__(deck.cli)

    def refresh(self):
        search = self.search.text.strip().casefold()
        self.rows = [{'id': side.sid, 'title': f'{side.number}. {side.title}',
                      'activity': side.outcome}
                     for side in self.deck.sides.values()
                     if search in f'{side.number}. {side.title}'.casefold()]
        self.more = False
        self.selected = min(self.selected, max(0, len(self.rows) - 1))


class TerminalSides:
    def __init__(self, cli, footer, composer):
        self.cli, self.footer, self.composer = cli, footer, composer
        self.sides = {}
        self.number = 0
        self.picking = False

    def new(self, text='', images=()):
        from .side_view import SideView
        if not self.cli._gateway_session_open:
            self.cli._console_print('Open the main conversation before creating a side.')
            return
        self.number += 1
        controller = SideController(self.cli, SideView(self.cli, self.footer, self.composer), self.number)
        self.sides[controller.sid] = controller
        self.select(controller)
        controller.open()
        if text or images:
            controller.submit(text, images)

    def select(self, side):
        if side.closed.is_set():
            return
        cli = self.cli
        old = cli._side_view
        if old is not None and old is not side.view and old.visible:
            old.select(False, transfer_to=side.view)
        cli._side_controller, cli._side_view = side, side.view
        cli._app.transcript_interceptor = self.capture_parent
        side.view.select(True)

    def capture_parent(self, text):
        view = self.cli._side_view
        return view is not None and view.capture_parent(text)

    def toggle(self):
        side = self.cli._side_controller
        view = self.cli._side_view
        if view is not None and view.visible:
            view.select(False)
        elif side is not None:
            self.select(side)
        else:
            self.cli._console_print('Use /side to open a temporary side conversation.')

    def choose(self):
        from prompt_toolkit.application import in_terminal, set_app
        from prompt_toolkit.input import create_input

        if not self.sides:
            self.cli._console_print('No open sides. Use /side to start one.')
            return
        if self.picking:
            return
        self.picking = True
        app = self.cli._app

        async def pick():
            try:
                with set_app(app):
                    async with in_terminal():
                        with closing(create_input()) as terminal_input:
                            menu = _SidePicker(self).application(input=terminal_input, output=app.output,
                                                                 style=app.style)
                            selected = await menu.run_async()
                if (side := self.sides.get(selected)) is not None:
                    self.select(side)
            finally:
                self.picking = False
        app.create_background_task(pick())

    def close_all(self):
        for side in list(self.sides.values()):
            side.close()


def toggle(cli):
    if deck := getattr(cli, '_side_deck', None):
        deck.toggle()


def busy(cli):
    deck = getattr(cli, '_side_deck', None)
    return (any(side.running for side in tuple(deck.sides.values())) if deck else
            bool(getattr(getattr(cli, '_side_controller', None), 'running', False)))


def command(cli, name, args='', images=()):
    deck = getattr(cli, '_side_deck', None)
    app = getattr(cli, '_app', None)
    if deck is None or app is None or not app.is_running:
        cli._console_print('Side conversations are available in the interactive SCI terminal.')
        return True

    def run():
        if name == '/sides':
            deck.choose()
        else:
            deck.new(args, images)

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if app.loop is loop:
        run()
    else:
        app.loop.call_soon_threadsafe(run)
    return True
