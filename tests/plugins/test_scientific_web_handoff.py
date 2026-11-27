"""Explicit web handoff saves history before a second backend can acquire its writer lease."""

import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from types import SimpleNamespace

import pytest

from hermes_cli.active_sessions import active_session_registry_snapshot, try_acquire_active_session
from hermes_state import SessionDB
from tui_gateway import server
from tui_gateway.methods_session_release import release_session
from tui_gateway.transport import bind_transport, _current_transport
from tui_gateway.turn_marker import record_turn_start, read_turn_marker


class Peer:
    _closed = False

    def __init__(self):
        self.frames = []

    def write(self, frame):
        self.frames.append(frame)
        return True


@pytest.fixture
def chats(tmp_path, monkeypatch):
    root = tmp_path / ".sci"
    root.mkdir()
    for name in ("a", "b"):
        (root / "profiles" / name).mkdir(parents=True)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("HERMES_HOME", str(root))
    monkeypatch.setattr(server, "_hermes_home", root)
    monkeypatch.setattr(server, "_sessions", {})
    transport = Peer()
    token = bind_transport(transport)
    resources = []

    def create(name="a"):
        home = root / "profiles" / name
        home.mkdir(parents=True, exist_ok=True)
        (home / "config.yaml").write_text("{}")
        db = SessionDB(home / "state.db")
        key = "chat-" + str(len(resources))
        db.create_session(key, "web", model="fixture")
        record_turn_start(home, key, "Never rerun the stopped request")
        saved = False

        def persist(messages):
            nonlocal saved
            assert not lease.released, "writer ownership must outlast persistence"
            if not saved:
                db.append_messages_batch(key, messages)
                saved = True

        agent = SimpleNamespace(
            session_id=key, model="fixture", _session_messages=[
                {"role": "user", "content": "Keep my question"},
                {"role": "assistant", "content": "Keep my answer"}],
            _persist_session=persist, _flush_messages_to_session_db=lambda _: True,
            close=lambda: None)
        session = {
            "session_key": key, "profile_home": str(home), "source": "web",
            "history_lock": threading.RLock(), "history": [], "agent": agent,
            "transport": transport, "active_session_lease": None, "running": False,
        }
        server._sessions[key] = session
        lease, error = server._claim_active_session_slot(key, live_session_id=key, surface="web", profile_home=home)
        assert error is None
        session["active_session_lease"] = lease
        resources.append((db, lease))
        return key, home, session, db, lease

    yield create
    _current_transport.reset(token)
    for db, lease in resources:
        lease.release()
        db.close()


_PEER = """
import json, sys, time, os
from pathlib import Path
from hermes_cli.active_sessions import try_acquire_active_session
from hermes_state import SessionDB
home, key, mode = sys.argv[1:]
if mode == 'cli':
    from science_layer.session_handoff import prepare_resume
    class Review:
        def __init__(self, decision):
            self.decision = decision
        def show(self, text):
            pass
        def choose(self, title, choices):
            assert title == 'Move this web chat here?'
            assert choices == ('Cancel', 'Move this chat to CLI')
            return self.decision
    assert not prepare_resume(key, Review('Cancel'), home=Path(home))
    denied, error = try_acquire_active_session(session_id=key, surface='cli', config={}, registry_home=home)
    assert denied is None and error.reason == 'SESSION_NOT_OWNED'
    assert prepare_resume(key, Review('Move this chat to CLI'), home=Path(home))
    lease, error = try_acquire_active_session(session_id=key, surface='cli', config={}, registry_home=home)
    assert lease and not error
    try:
        with SessionDB(Path(home) / 'state.db', read_only=True) as db:
            print('RESULT ' + json.dumps({'messages': db.get_messages(key)}), file=sys.__stdout__)
    finally:
        lease.release()
    sys.exit(0)
if mode in {'move', 'wait'}:
    from tui_gateway import server
    server._hermes_home = Path(home)
    owner = server._methods['session.ownership']('inspect', {'session_id': key})['result']
    assert owner['status'] == 'elsewhere' and owner['movable'], owner
    params = {'session_id': key, 'owner_lease_id': owner['lease_id']}
    assert 'error' in server._methods['session.move']('cancel', params)
    if mode == 'wait':
        from tui_gateway import session_handoff
        entry = session_handoff.ownership(params)
        assert entry['metadata']['chat_handoff_version'] >= 2
        legacy_entry = {**entry, 'metadata': {**entry['metadata'], 'chat_handoff_version': 1}}
        inspect_owner = session_handoff.ownership
        session_handoff.ownership = lambda _: legacy_entry
        try:
            refused = server._methods['session.move']('legacy', {**params, 'confirm': True})
            assert 'needs an update' in refused['error']['message'], refused
        finally:
            session_handoff.ownership = inspect_owner
        # Omitting the stop flag is non-destructive, including on the real dispatch path.
        default = server.handle_request({'id': 'default', 'method': 'session.move', 'params': {**params, 'confirm': True}})
        assert default['result']['status'] == 'pending', default
        result = server._methods['session.move']('wait', {**params, 'confirm': True, 'stop_running': False})
        assert result['result']['status'] == 'pending', result
        print('RESULT ' + json.dumps({'waiting': True}), file=sys.__stdout__)
        sys.exit(0)
    for attempt in range(20):
        result = server._methods['session.move']('move', {**params, 'confirm': True})
        assert 'error' not in result, result
        if result['result']['status'] == 'released':
            break
        time.sleep(0.1)
    else:
        raise AssertionError('Owner never released')
    from hermes_cli.active_sessions import active_session_registry_snapshot
    resumed = server._methods['session.resume']('resume', {
        'session_id': key, 'source': 'web', 'lazy': True, 'claim_ownership': True})
    assert 'error' not in resumed, resumed
    sid = resumed['result']['session_id']
    assert server._sessions[sid]['active_session_lease'] is not None
    assert any(entry['pid'] == os.getpid() for entry in active_session_registry_snapshot(home, strict=True))
    db = SessionDB(Path(home) / 'state.db')
    print('RESULT ' + json.dumps({'messages': db.get_messages(key)}), file=sys.__stdout__)
    db.close()
    server._methods['session.close']('close', {'session_id': sid})
    sys.exit(0)
lease, error = try_acquire_active_session(session_id=key, surface='web', config={},
    registry_home=home, metadata={'live_session_id':'second-backend'})
if error:
    print('RESULT ' + json.dumps({'blocked': getattr(error, 'reason', '')}), file=sys.__stdout__)
else:
    try:
        db = SessionDB(Path(home) / 'state.db')
        print('RESULT ' + json.dumps({'messages': db.get_messages(key)}), file=sys.__stdout__)
        db.close()
    finally:
        lease.release()
"""


def _peer(home, key, mode="probe"):
    env = {**os.environ, "HERMES_HOME": str(home), "PYTHONPATH": str(Path(__file__).resolve().parents[2])}
    result = subprocess.run([sys.executable, "-c", _PEER, str(home), key, mode],
                            env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    results = [line.removeprefix("RESULT ") for line in result.stdout.splitlines() if line.startswith("RESULT ")]
    assert len(results) == 1, result.stdout
    return json.loads(results[0])


def test_handoff_between_backends_keeps_history_and_profile_isolation(chats):
    release = release_session
    for name in ("a", "b", "a"):
        key, home, session, db, lease = chats(name)
        assert _peer(home, key)["blocked"] == "SESSION_NOT_OWNED"
        # Neither a foreign profile nor an unattached transport may stop this writer.
        assert "error" in release("wrong-profile", {"session_id": key, "profile": "b" if name == "a" else "a"})
        token = bind_transport(SimpleNamespace(_closed=False))
        try:
            assert "error" in release("wrong-viewer", {"session_id": key, "profile": name})
        finally:
            _current_transport.reset(token)
        assert not lease.released and key in server._sessions
        assert read_turn_marker(home, key) is not None
        messages = _peer(home, key, mode="move")["messages"]
        assert lease.released and key not in server._sessions
        assert read_turn_marker(home, key) is None
        assert [m["content"] for m in messages] == ["Keep my question", "Keep my answer"]
        assert not active_session_registry_snapshot(home, strict=True)


def test_cli_move_only_releases_the_selected_browser_chat(chats):
    key, home, _, _, lease = chats()
    other, _, _, _, other_lease = chats()
    messages = _peer(home, key, mode='cli')['messages']
    assert [message['content'] for message in messages] == ['Keep my question', 'Keep my answer']
    assert lease.released and key not in server._sessions
    assert not other_lease.released and other in server._sessions


def test_second_web_peer_cannot_mirror_or_submit_without_reviewed_move(chats, monkeypatch):
    key, home, session, db, lease = chats()
    original_transport = session["transport"]
    destination = Peer()
    agent = session["agent"]
    session["running"] = True
    queued = {"text": "Keep this follow-up", "transport": original_transport}
    session["queued_prompt"] = queued
    session["queued_prompts"] = [{"text": "Keep this too", "transport": original_transport}]
    monkeypatch.setattr(server, "_interrupt_session_turn", lambda *args: pytest.fail("Control transfer interrupted the agent"))
    from tui_gateway import server_requests
    question = server_requests.ServerRequest(key, "approval", {"command": "fixture"})
    monkeypatch.setitem(server_requests._open, question.id, question)
    token = bind_transport(destination)
    try:
        params = {"session_id": key, "profile": "a", "source": "web"}
        owner = server._methods["session.ownership"]("inspect", params)["result"]
        assert owner["status"] == "elsewhere" and owner["lease_id"] == lease.lease_id
        resume_saved = server._resume_saved_session
        monkeypatch.setattr(server, "_resume_saved_session", lambda *args: pytest.fail("Foreign peer hydrated the chat"))
        refused = server._methods["session.resume"]("old-client", params)
        assert refused["error"]["data"]["ownership"]["status"] == "elsewhere"
        assert server._reattach_refusal("send", key, session)["error"]["code"] == 4090
        assert session["transport"] is original_transport
        assert not server._session_transport_contains(session, destination)
        assert not lease.released
        assert owner["transfer_kind"] == "take_control"
        move_params = {**params, "owner_lease_id": lease.lease_id, "owner_control_token": owner["control_token"], "confirm": True}
        moved = server._methods["session.move"]("move", move_params)
        assert moved["result"]["status"] == "transferred"
        assert not lease.released and server._sessions[key] is session
        assert session["agent"] is agent and session["running"] and not session.get("_closing")
        assert read_turn_marker(home, key) is not None
        assert queued["text"] == "Keep this follow-up" and queued["transport"] is destination
        assert session["queued_prompts"][0]["transport"] is destination
        assert not server._session_transport_contains(session, original_transport)
        assert server._session_transport_contains(session, destination)
        monkeypatch.setattr(server, "_resume_saved_session", resume_saved)
        resumed = server._methods["session.resume"]("resume-live", {**params, "lazy": True, "auto_continue": False})
        assert resumed["result"]["session_id"] == key and resumed["result"]["running"]
        assert server._sessions[key]["agent"] is agent
        assert server_requests.open_requests(key)[0]["id"] == question.id
        assert server_requests.resolve_response({"id": question.id, "result": {"choice": "once"}}, original_transport) is False
        assert not question.event.is_set()
        monkeypatch.setattr(server, "_session_uses_compute_host", lambda _: True)
        session["_compute_host_open_request"] = {"id": "host-question"}
        # Returning control rotates the token while keeping the same process/writer lease.
        back = bind_transport(original_transport)
        try:
            assert server._relay_compute_host_response({"id": "host-question", "result": {"choice": "once"}}) is False
            assert session["_compute_host_open_request"]["id"] == "host-question"
            assert "error" in server._lock_compute_host_clarify("lock", "host-question", "q1", "yes")
            # The trusted, still-running turn can create controllable children after a transfer.
            runtime_token = server._current_runtime_session_record.set(session)
            try:
                from tools.delegate_tool_registry import _capture_gateway_steer_authority, _subagent_transport_matches
                child_transport, child_owner = _capture_gateway_steer_authority(key)
                assert child_owner is session
                assert _subagent_transport_matches({"owner_transport": child_transport, "owner_session_record": child_owner}, destination)
                assert not _subagent_transport_matches({"owner_transport": child_transport, "owner_session_record": child_owner}, original_transport)
            finally:
                server._current_runtime_session_record.reset(runtime_token)
            for method in ("session.close", "session.interrupt", "model.options"):
                refused = server.handle_request({"id": "retired", "method": method, "params": {"session_id": key}})
                assert "error" in refused
            latest = server._methods["session.ownership"]("inspect", params)["result"]
            returned = server._methods["session.move"]("back", {**move_params, "owner_control_token": latest["control_token"]})
            assert returned["result"]["status"] == "transferred"
        finally:
            _current_transport.reset(back)
        stale = server._methods["session.move"]("stale", move_params)
        assert "error" in stale and session["web_owner_transport"] is original_transport
        assert server_requests.resolve_response({"id": question.id, "result": {"choice": "once"}}, original_transport)
        assert question.event.is_set()
    finally:
        _current_transport.reset(token)


@pytest.mark.parametrize("failure", ["flush", "release"])
def test_stop_waits_for_worker_and_keeps_lease_on_failures(chats, monkeypatch, failure):
    key, home, session, db, lease = chats()
    release = release_session
    params = {"session_id": key, "profile": "a"}
    settled = threading.Event()
    thread = threading.Thread(target=lambda: settled.wait(timeout=30))
    thread.start()
    session["_run_thread"] = thread
    session["running"] = True
    session["queued_prompt"] = {"text": "Cancelled visibly", "transport": session["transport"]}
    session["queued_prompts"] = [{"text": "Also cancelled", "transport": session["transport"]}]
    interrupts = []
    monkeypatch.setattr(server, "_interrupt_session_turn", lambda *args: interrupts.append(args))
    try:
        assert _peer(home, key, mode="wait")["waiting"]
        assert not interrupts and not session.get("_closing")
        assert release(1, params)["result"]["status"] == "needs_stop"
        assert not interrupts and not session.get("_closing")
        assert session["queued_prompt"]["text"] == "Cancelled visibly"
        assert release(2, {**params, "stop_running": True})["result"]["status"] == "pending"
        assert len(interrupts) == 1 and not lease.released
        assert server._ensure_active_session_slot(key, session) is not None
        assert _peer(home, key)["blocked"] == "SESSION_NOT_OWNED"
    finally:
        settled.set()
        thread.join(timeout=5)
        session["running"] = False
    if failure == "flush":
        session["agent"]._flush_messages_to_session_db = lambda _: False
    else:
        original = lease.release
        monkeypatch.setattr(lease, "release", lambda: (_ for _ in ()).throw(OSError("fixture locked")))
    assert "error" in release(3, params)
    assert key in server._sessions and not lease.released
    if failure == "flush":
        assert server._pop_session_by_id(key) is None
        assert key in server._sessions and not lease.released
    assert _peer(home, key)["blocked"] == "SESSION_NOT_OWNED"
    if failure == "flush":
        session["agent"]._flush_messages_to_session_db = lambda _: True
    else:
        monkeypatch.setattr(lease, "release", original)
    result = release(4, params)["result"]
    assert result["status"] == "released" and result["cancelled_queued"] == 2
    notices = [frame["params"]["payload"]["message"] for frame in session["transport"].frames
               if frame.get("method") == "event" and frame["params"]["type"] == "notice"]
    assert any("cancelled 2" in notice for notice in notices)
    assert lease.released


@pytest.fixture(autouse=True)
def science_home():
    yield
