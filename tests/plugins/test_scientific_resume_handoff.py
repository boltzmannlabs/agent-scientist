"""Real CLI lease owners make moving a saved chat profile-scoped and exclusive."""

import os
import subprocess
import sys
from pathlib import Path

import pytest


_OWNER = '''
import os
import signal
from pathlib import Path
from hermes_cli.active_sessions import try_acquire_active_session
from hermes_state import SessionDB

home = Path(os.environ['HERMES_HOME'])
db = SessionDB(db_path=home/'state.db')
db.create_session('saved-chat', 'cli', system_prompt='preserved cached prompt')
db.append_message('saved-chat', 'user', content='saved question')
lease, refusal = try_acquire_active_session(session_id='saved-chat', surface='cli', config={})
assert lease and not refusal
def close(*_):
    db.append_message('saved-chat', 'assistant', content='saved during graceful close')
    db.close()
    raise SystemExit(0)
signal.signal(signal.SIGTERM, signal.SIG_IGN if '--wait-for-force' in __import__('sys').argv else close)
print('READY', flush=True)
while True:
    signal.pause()
'''


@pytest.mark.platforms('posix')
@pytest.mark.parametrize('force', [False, True], ids=['graceful', 'force-after-timeout'])
def test_move_requires_confirmation_and_releases_only_the_reviewed_profile(science_home, monkeypatch, force):
    import selectors

    from hermes_cli.active_sessions import active_session_registry_snapshot, try_acquire_active_session
    from hermes_state import SessionDB
    from science_layer import session_handoff as handoff

    if force:
        monkeypatch.setattr(handoff, '_WAIT_SECONDS', 2)

    class Review:
        def __init__(self, *choices):
            self.choices = iter(choices)
            self.messages = []
            self.prompts = []

        def show(self, text):
            self.messages.append(text)

        def choose(self, question, choices):
            self.prompts.append((question, choices))
            choice = next(self.choices)
            assert choice in choices
            return choice

    def start_owner(home, slow=False):
        home.mkdir()
        process = subprocess.Popen([sys.executable, '-c', _OWNER, *(['--wait-for-force'] if slow else [])],
            cwd=Path(__file__).resolve().parents[3], env={**os.environ, 'HERMES_HOME': str(home)},
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        owners.append(process)
        return process

    def wait_until_ready(process):
        with selectors.DefaultSelector() as ready:
            ready.register(process.stdout, selectors.EVENT_READ)
            assert ready.select(90), 'The test owner did not register its lease.'
            assert process.stdout.readline() == b'READY\n'

    a, b = science_home/'a', science_home/'b'
    owners = []
    try:
        previous, unrelated = start_owner(a, slow=force), start_owner(b)
        for process in owners:
            wait_until_ready(process)
        original = active_session_registry_snapshot(a, strict=True)
        assert len(original) == 1 and original[0]['pid'] == previous.pid
        cancelled = Review('Cancel')
        assert not handoff.prepare_resume('saved-chat', cancelled, home=a)
        assert cancelled.prompts == [('Move this chat here?', ('Cancel', handoff.MOVE))]
        assert any('process alive (this does not mean a model request is running)' in line
                   for line in cancelled.messages)
        assert previous.poll() is None
        assert active_session_registry_snapshot(a, strict=True) == original

        accepted = Review(handoff.MOVE, *([handoff.FORCE] if force else []))
        assert handoff.prepare_resume('saved-chat', accepted, home=a)
        if force:
            assert accepted.prompts[-1] == ('How should recovery continue?', ('Cancel', handoff.WAIT, handoff.FORCE))
        else:
            assert len(accepted.prompts) == 1 and previous.wait(timeout=5) == 0
        lease, refusal = try_acquire_active_session(session_id='saved-chat', surface='cli',
                                                    config={}, registry_home=a)
        assert lease and not refusal
        try:
            assert active_session_registry_snapshot(b, strict=True)[0]['pid'] == unrelated.pid
            assert unrelated.poll() is None
            assert active_session_registry_snapshot(a, strict=True)[0]['pid'] == os.getpid()
            with SessionDB(db_path=a/'state.db', read_only=True) as db:
                expected = ['saved question'] if force else ['saved question', 'saved during graceful close']
                assert [row['content'] for row in db.get_messages('saved-chat')] == expected
                assert db.get_session('saved-chat')['system_prompt'] == 'preserved cached prompt'
        finally:
            lease.release()
    finally:
        for process in owners:
            if process.poll() is None:
                process.kill()
            process.communicate(timeout=10)


def test_two_launchers_can_request_different_chats_in_the_same_profile(science_home):
    import json
    from uuid import uuid4

    from science_layer import views

    requests = {uuid4().hex: 'saved-first', uuid4().hex: 'saved-second'}
    for owner, session in requests.items():
        views.request(science_home, 'main', session, transition_id=owner)
    for owner, session in requests.items():
        request = json.loads((science_home / f'sci-next-view-{owner}.json').read_text())
        assert request['session'] == session and request['home'] == str(science_home)
    assert not (science_home / 'sci-next-view.json').exists()


def test_startup_resume_picker_keeps_cancel_as_the_default_in_keyboard_fallback(science_home, monkeypatch):
    from prompt_toolkit.application import create_app_session
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput

    from science_layer import background_chat_launch as launch
    from science_layer.session_handoff import StartupReview
    from science_layer.skill_add import Cancelled

    monkeypatch.setitem(sys.modules, 'curses', None)
    monkeypatch.setattr(sys.stdin, 'isatty', lambda: True)
    monkeypatch.setattr(sys.stdout, 'isatty', lambda: True)
    worker = {'id': 'saved-worker', 'attached': True, 'viewer_id': 'old-terminal'}
    monkeypatch.setattr(launch, 'find_view_worker', lambda session, home: worker)

    with create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):
        pipe.send_text('\r')
        with pytest.raises(Cancelled):
            launch.review_target('saved', science_home, StartupReview(), question=launch.STARTUP_MOVE_QUESTION)
        pipe.send_text('\x1b[A\r')
        assert launch.review_target('saved', science_home, StartupReview(), question=launch.STARTUP_MOVE_QUESTION) == {
            'worker': 'saved-worker', 'viewer': 'old-terminal',
        }


def test_startup_resume_picker_can_choose_by_label_in_text_fallback(monkeypatch, capsys):
    from hermes_cli import curses_ui as menus
    from science_layer.background_chat_launch import STARTUP_MOVE_QUESTION
    from science_layer.session_handoff import StartupReview
    from science_layer.skill_add import Cancelled

    monkeypatch.setitem(sys.modules, 'curses', None)
    monkeypatch.setattr(sys.stdin, 'isatty', lambda: True)
    monkeypatch.setattr(sys.stdout, 'isatty', lambda: False)
    replies = iter(('MoVe ViEwEr', '2'))

    def reply(prompt, *, portable_cancel):
        assert portable_cancel
        assert 'option label' in prompt
        return next(replies)

    monkeypatch.setattr(menus, '_read_numbered_input', reply)
    choices = ('Cancel', 'Move viewer')
    assert StartupReview().choose(STARTUP_MOVE_QUESTION, choices) == 'Move viewer'
    output = capsys.readouterr().out
    assert STARTUP_MOVE_QUESTION in output
    assert output.index('○ Move viewer') < output.index('○ Cancel')
    with pytest.raises(Cancelled):
        StartupReview().choose(STARTUP_MOVE_QUESTION, choices)


def test_resume_move_uses_the_classic_inline_question_card(science_home, monkeypatch):
    from types import SimpleNamespace

    from science_layer import session_handoff
    from science_layer.cli import ScientistCLI

    cli = ScientistCLI.__new__(ScientistCLI)
    cli._app = SimpleNamespace(is_running=True)
    cli._clarify_state = None

    def display(questions):
        state = {'questions': questions, 'answers': {}, 'answer_meta': {}}
        cli._clarify_state = state
        cli._clarify_batch_set_active(state, 0)
        try:
            fragments = cli._get_clarify_display_fragments()
        finally:
            cli._clarify_state = None
        text = ''.join(part for _, part in fragments)
        assert text.startswith('╭─ Sci Agent needs your input ')
        assert 'Move this chat here?' in text
        assert ('class:clarify-selected',) == tuple(
            style for style, part in fragments if '◉ Cancel' in part)
        assert '○ Close previous window and resume here' in text
        assert '↑/↓ choose · Enter confirm · Esc cancel' in text
        assert 'Other' not in text
        return {'outcome': 'cancelled', 'answers': {}}

    def review(_, ui, *, home):
        assert home == science_home
        from science_layer.skill_add import Cancelled

        with pytest.raises(Cancelled):
            ui.choose('Move this chat here?', ('Cancel', session_handoff.MOVE))
        return False

    cli._clarify_callback = display
    monkeypatch.setattr(session_handoff, 'prepare_resume', review)
    assert not cli._sci_prepare_resume('saved-chat', science_home)
