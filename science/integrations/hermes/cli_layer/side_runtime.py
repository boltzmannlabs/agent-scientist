"""Connection-owned, in-memory forks of native CLI conversations."""

from contextlib import suppress
from copy import deepcopy
from dataclasses import replace
import json
import logging
import re
from threading import Condition, Lock
import uuid

from agent.conversation_fork import BOUNDARY, completed_snapshot, pending_context
from agent.interrupt_scope import InterruptScope, bind_interrupt_scope

logger = logging.getLogger(__name__)
_ACTION_FIELDS = {
    'open': set(), 'start': {'content'}, 'poll': set(), 'close': set(),
    'answer': {'prompt_id', 'answer'}, 'steer': {'turn_id', 'text'},
}
_CANCELLED = {'answers': {}, 'outcome': 'cancelled'}


def fork_context(messages):
    # Only a complete model prefix becomes messages. An unfinished turn can
    # inform the side but cannot revive an in-flight tool call.
    history = completed_snapshot(messages)
    tail = pending_context(messages[len(history):])
    return history, BOUNDARY + tail[:8000]


def _snapshot(authority, ref):
    resident = authority.agent(ref)
    messages = list(getattr(resident, '_session_messages', None) or [])
    if not messages:
        from gateway.session_local_recovery import transcript_target
        target = transcript_target(authority, ref)
        messages = authority.db.get_messages_as_conversation(target) if target else []
    history, boundary = fork_context(messages)
    return history, boundary, resident


def _freeze_policy(policy, authority):
    from gateway.session_policy import FOLLOW_ADOPTED
    if not policy.follows_profile:
        return policy
    config, model = policy.effective(authority, secrets=False)
    toolsets = tuple(policy.current_toolsets(config))
    config.pop(FOLLOW_ADOPTED, None)
    request = json.loads(policy.request_json)
    request.pop('follow_profile_config', None)
    return replace(policy, config_json=json.dumps(config), model=model,
                   toolsets=toolsets, request_json=json.dumps(request))


def _validate_content(content):
    if isinstance(content, str):
        if content.strip():
            return
    elif isinstance(content, list) and content:
        for part in content:
            if not isinstance(part, dict):
                break
            if part.get('type') == 'text' and isinstance(part.get('text'), str):
                continue
            image = part.get('image_url')
            url = image.get('url') if isinstance(image, dict) else None
            if (part.get('type') == 'image_url' and isinstance(url, str)
                    and re.fullmatch(r'data:image/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+', url)):
                continue
            break
        else:
            return
    raise ValueError('Side input must be text or an attached image.')


class SideTurn:
    """A single fork with its own agent, tools, pending prompt and response buffer."""

    def __init__(self, authority, live, policy, sid, loop, history, boundary, resident):
        self.authority, self.live, self.policy, self.sid, self.loop = authority, live, policy, sid, loop
        self.history, self.boundary = history, boundary
        self.parent_prompt = getattr(resident, '_cached_system_prompt', None)
        self.parent_model = getattr(resident, 'model', None)
        self.parent_provider = getattr(resident, 'provider', None)
        # Copy only prompt/route data. The fork never owns a reference to the parent agent.
        self.state = Condition()
        self.interrupt = InterruptScope()
        self.agent = None
        self.running = self.closed = False
        self.prompt = None
        self.response = None
        self.text = ''
        self.tools = []
        self.turn_id = None
        self.steering_agent = None
        self.steering = {}

    def start(self, content):
        from agent.memory_provider import spawn_context_thread
        _validate_content(content)
        self.authority._require_admission_open()
        with self.state:
            if self.closed or self.running:
                raise ValueError('This side is closed or already running.')
            self.running = True
            self.turn_id = turn_id = uuid.uuid4().hex
            self.response, self.text, self.tools = None, '', []
            ledger = self.authority.__dict__.setdefault('_side_agents', {})
            thread = spawn_context_thread(self._run, args=(content,), name=self.sid)
            ledger[thread] = [self]
            try:
                thread.start()
            except BaseException:
                ledger.pop(thread, None)
                self.running = False
                self.turn_id = None
                raise
        self._update_count()
        return turn_id

    def steer(self, turn_id, text):
        if not isinstance(turn_id, str) or not isinstance(text, str) or not text.strip():
            raise ValueError('Steering requires a turn ID and message.')
        with self.state:
            if self.closed or self.turn_id != turn_id:
                return False
            ticket = uuid.uuid4().hex
            if self.steering_agent is not None and not self.steering_agent.steer(text, ticket=ticket):
                return False
            self.steering[ticket] = text
            return True

    def _finish_steering(self):
        # If the last tool/model boundary already passed, preserve each steer as
        # a separate next-turn prompt. Tickets distinguish delivered from buffered.
        agent = self.steering_agent
        followups = [text for ticket, text in self.steering.items()
                     if agent is None or agent.withdraw_steer(ticket)]
        self.turn_id = self.steering_agent = None
        self.steering.clear()
        return followups

    def _update_count(self):
        from gateway.session_runtime_workers import persist_work_count
        with suppress(RuntimeError):
            self.loop.call_soon_threadsafe(persist_work_count, self.authority)

    def _delta(self, text):
        with self.state:
            if text and not self.closed:
                self.text = (self.text + text)[-128_000:]

    def _tool(self, _call_id, name, _args):
        with self.state:
            if not self.closed and len(self.tools) < 80:
                self.tools.append(name)

    def _ask(self, kind, payload, default, timeout):
        with self.state:
            if self.closed or self.prompt is not None:
                return default
            prompt = self.prompt = {'id': uuid.uuid4().hex, 'kind': kind, 'payload': payload}
            self.state.wait_for(lambda: self.closed or 'answer' in prompt, timeout=timeout)
            self.prompt = None
            return default if self.closed else prompt.get('answer', default)

    def _clarify(self, questions):
        return self._ask('clarify', list(questions), _CANCELLED, 300)

    def _approve(self, command, description, **_):
        # Approval here is for one request, scoped to this fork's tool identity.
        return self._ask('approval', [command, description], 'deny', 300)

    def answer(self, prompt_id, answer):
        with self.state:
            prompt = self.prompt
            if self.closed or prompt is None or prompt['id'] != prompt_id or 'answer' in prompt:
                return False
            if prompt['kind'] == 'approval' and answer not in ('once', 'deny', 'timeout'):
                raise ValueError('Invalid side approval.')
            if prompt['kind'] == 'clarify' and (not isinstance(answer, dict)
                    or answer.get('outcome') not in ('submitted', 'cancelled', 'timed_out')
                    or not isinstance(answer.get('answers'), dict)):
                raise ValueError('Invalid side clarification.')
            prompt['answer'] = answer
            self.state.notify_all()
            return True

    def poll(self):
        with self.state:
            prompt = self.prompt
            return {'running': self.running, 'text': self.text,
                    'response': self.response, 'tools': list(self.tools),
                    'prompt': dict(prompt) if prompt and 'answer' not in prompt else None}

    def _content(self, content):
        if self.boundary is None:
            return content
        prefix = self.boundary + '\n\n'
        if isinstance(content, str):
            return prefix + content
        return [{'type': 'text', 'text': prefix}, *content]

    def _run_turn(self, content):
        from agent.background_review import _bg_review_skip_secret
        from agent.thread_scoped_output import thread_scoped_silence
        from gateway.session_tui_side import _side_agent, _side_scope
        from tools.skills_tool import bind_turn_secret_capture
        from tools.terminal_tool import set_approval_callback, set_sudo_password_callback

        with _side_scope(self.authority, self.policy, self.sid), thread_scoped_silence():
            if self.closed:
                return
            if self.agent is None:
                agent = _side_agent(
                    self.authority, self.policy, self.live, self.sid,
                    session_db=None, skip_memory=True, skip_background_review=True,
                    checkpoints_enabled=False, stream_delta_callback=self._delta,
                    tool_start_callback=self._tool, clarify_callback=self._clarify)
                agent._persist_disabled = True
                agent.compression_in_place = True
                if (agent.model, agent.provider) == (self.parent_model, self.parent_provider):
                    agent._cached_system_prompt = self.parent_prompt
                with self.state:
                    self.agent = agent
                    if self.closed:
                        return
            with self.state:
                if self.closed:
                    return
                self.steering_agent = self.agent
                for ticket, text in self.steering.items():
                    self.agent.steer(text, ticket=ticket)
            set_approval_callback(self._approve)
            set_sudo_password_callback(lambda: '')
            try:
                with bind_turn_secret_capture(_bg_review_skip_secret), bind_interrupt_scope(self.interrupt):
                    result = self.agent.run_conversation(user_message=self._content(content),
                                                         conversation_history=self.history,
                                                         task_id=self.sid)
            finally:
                set_sudo_password_callback(None)
                set_approval_callback(None)
            failed = result.get('failed') or result.get('interrupted') or not result.get('completed', True)
            message = str(result.get('final_response') or '')[-128_000:]
            with self.state:
                if not self.closed:
                    if not failed:
                        self.history = result.get('messages') or self.history
                        self.boundary = None
                    self.response = {'text': message, 'failed': bool(failed)}

    def _run(self, content):
        from threading import current_thread
        try:
            self._run_turn(content)
        except Exception:
            logger.exception('Side turn failed in %s', self.sid)
            with self.state:
                if not self.closed:
                    self.response = {'text': '', 'failed': True}
        finally:
            with self.state:
                followups = self._finish_steering()
                if self.response is not None and followups:
                    self.response['followups'] = followups
                self.running = False
                if self.closed:
                    self._release()
            self.authority._side_agents.pop(current_thread(), None)
            self._update_count()

    def hard_interrupt(self, message=None):
        with self.state:
            self.closed = True
            self.history, self.boundary, self.parent_prompt = [], None, None
            self.prompt, self.response, self.text, self.tools = None, None, '', []
            self.state.notify_all()
            if not self.running:
                self._release()
                return
        self.interrupt.cancel(message or 'Side conversation closed', tool_reason=None)

    def _release(self):
        from gateway.session_tui_side import _side_scope
        agent, self.agent = self.agent, None
        if agent is None:
            return
        try:
            with _side_scope(self.authority, self.policy, self.sid):
                agent.close()
        except Exception:
            # Even if the runtime is retiring or its workspace is gone, release
            # owned clients. The fork can never be used again.
            logger.warning('Could not close side agent %s in its scope', self.sid, exc_info=True)
            with suppress(Exception):
                agent.release_clients()


class SideDeck:
    def __init__(self):
        self.lock = Lock()
        self.sides = {}
        self.closed = False

    def open(self, parent, sid, make):
        with self.lock:
            if self.closed or (parent, sid) in self.sides:
                raise ValueError('This side has already been opened or disconnected.')
            self.sides[parent, sid] = make()

    def get(self, parent, sid, *, remove=False):
        with self.lock:
            key = parent, sid
            return self.sides.pop(key, None) if remove else self.sides.get(key)

    def close(self):
        with self.lock:
            self.closed = True
            sides, self.sides = self.sides, {}
        for side in sides.values():
            side.hard_interrupt()


def side_rpc(params, *, session_id):
    from gateway.session_busy_controls import authorize
    from gateway.session_plugin_rpc import connection_resources, plugin_rpc_invocation
    from gateway.session_policy import policy_for_source

    connection, ref, loop = plugin_rpc_invocation()
    action, sid = params.get('action'), params.get('side_id')
    fields = {'session_id', 'profile', 'action', 'side_id'}
    if (not session_id or not isinstance(action, str) or action not in _ACTION_FIELDS
            or set(params) - fields - _ACTION_FIELDS[action]
            or not isinstance(sid, str) or not re.fullmatch(r'side-[0-9a-f]{32}', sid)):
        raise ValueError('Invalid side request.')
    authorize(connection, ref, params, 'session:submit')
    if action != 'close' and session_id not in connection.subscriptions:
        raise ValueError('Open the owning main chat before using its sides.')
    authority = connection.authority
    deck = connection_resources(connection, 'sci-sides', SideDeck)
    if action == 'open':
        authority._require_admission_open()

        def make():
            live = authority.sessions[session_id]
            policy = policy_for_source(authority.runner, live.source)
            if policy is None or policy.safe_mode or policy.ignore_user_config:
                raise ValueError('This conversation does not support side chats.')
            policy = _freeze_policy(policy, authority)
            return SideTurn(authority, live, policy, sid, loop, *_snapshot(authority, ref))

        deck.open(session_id, sid, make)
        return {'opened': True}
    side = deck.get(session_id, sid, remove=action == 'close')
    if action == 'close':
        if side is not None:
            side.hard_interrupt()
        return {'closed': True}
    if side is None:
        raise ValueError('This temporary side is no longer available. Use /side to open a new one.')
    if action == 'start':
        return {'started': True, 'turn_id': side.start(params.get('content'))}
    if action == 'steer':
        return {'accepted': side.steer(params.get('turn_id'), params.get('text'))}
    if action == 'answer':
        prompt = side.poll()['prompt']
        if prompt is None or prompt['id'] != params.get('prompt_id'):
            return {'accepted': False}
        authorize(connection, ref, params, 'session:approve' if
                  prompt['kind'] == 'approval' else 'session:respond')
        return {'accepted': side.answer(params.get('prompt_id'), params.get('answer'))}
    return side.poll()
