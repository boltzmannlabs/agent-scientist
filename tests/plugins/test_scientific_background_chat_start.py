"""The wait for a starting background chat service follows the process, not a fixed clock.

The first start after a reboot reads the runtime from a cold disk and can take longer than the
old fixed deadline; that deadline killed the healthy start and reported a failure each time."""
import subprocess
import sys
import time

import pytest


def sleeper(seconds, ignore_term=False):
    code = 'import signal, time\n'
    if ignore_term:
        code += 'signal.signal(signal.SIGTERM, signal.SIG_IGN)\n'
    code += f'time.sleep({seconds})\n'
    return subprocess.Popen([sys.executable, '-c', code])


def answering_after(seconds, answer):
    """A service record that appears only after the given delay."""
    at = time.monotonic() + seconds
    return lambda home: answer if time.monotonic() >= at else None


def test_a_slow_but_healthy_start_is_waited_for_not_killed(science_home, monkeypatch, capsys):
    from science_layer import background_chats as chats
    child = sleeper(60)
    try:
        # Answers after 17 s: past the old fixed 15 s deadline, well inside the real budget.
        monkeypatch.setattr(chats, 'read_server', answering_after(17, {'pid': child.pid}))
        monkeypatch.setattr(chats, 'request', lambda action, **params: {'chats': []})
        started = time.monotonic()
        assert chats._await_start(child, science_home, science_home) is True
        assert time.monotonic() - started >= 16
        assert child.poll() is None, 'the healthy start must not have been stopped'
        assert 'Still starting the background chat service' in capsys.readouterr().out
    finally:
        child.kill()
        child.wait()


def test_a_start_that_exits_is_reported_with_its_log(science_home, monkeypatch):
    from science_layer import background_chats as chats
    child = subprocess.Popen([sys.executable, '-c', 'raise SystemExit(3)'])
    monkeypatch.setattr(chats, 'read_server', lambda home: None)
    with pytest.raises(RuntimeError, match='failed to start') as caught:
        chats._await_start(child, science_home, science_home)
    assert 'service.log' in str(caught.value)


def test_a_hung_start_is_stopped_and_says_so(science_home, monkeypatch):
    from science_layer import background_chats as chats
    # Alive but doing no work, and it ignores a plain stop request.
    child = sleeper(120, ignore_term=True)
    try:
        monkeypatch.setattr(chats, 'read_server', lambda home: None)
        monkeypatch.setattr(chats, '_START_STALLED_AFTER', 2)
        monkeypatch.setattr(chats, '_STOP_GRACE', 1)
        with pytest.raises(RuntimeError, match=r'gave up after no progress for \d+ seconds; its startup process was stopped'):
            chats._await_start(child, science_home, science_home)
        assert child.poll() is not None, 'a hung start must really have been stopped'
    finally:
        if child.poll() is None:
            child.kill()
        child.wait()


def test_the_overall_budget_ends_a_start_that_never_answers(science_home, monkeypatch):
    from science_layer import background_chats as chats
    # Always working, so only the budget can end it.
    child = subprocess.Popen([sys.executable, '-c', 'while True: pass'])
    try:
        monkeypatch.setattr(chats, 'read_server', lambda home: None)
        monkeypatch.setattr(chats, '_START_BUDGET', 3)
        monkeypatch.setattr(chats, '_START_STALLED_AFTER', 60)
        with pytest.raises(RuntimeError, match=r'gave up after \d+ seconds elapsed'):
            chats._await_start(child, science_home, science_home)
        assert child.poll() is not None
    finally:
        if child.poll() is None:
            child.kill()
        child.wait()


def test_ensure_server_waits_through_the_following_wait(science_home, monkeypatch):
    from science_layer import background_chats as chats

    class Child:
        pid = 1

    monkeypatch.setattr(chats, 'read_server', lambda home: None)
    monkeypatch.setattr(chats.subprocess, 'Popen', lambda *args, **kwargs: Child())
    called = []
    monkeypatch.setattr(chats, '_await_start', lambda child, home, root: called.append(home) or 'waited')
    assert chats.ensure_server(science_home) == 'waited'
    assert called == [science_home]
