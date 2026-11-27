"""Web side chats fork a running parent's route and context without owning its turn."""

from copy import deepcopy
import json
from pathlib import Path
import threading
from types import SimpleNamespace

import pytest

from agent.secret_scope import get_secret
from hermes_constants import get_hermes_home
from hermes_state import SessionDB
from tui_gateway import server


@pytest.mark.parametrize(("built", "saved"), [(True, True), (False, True), (True, False)])
def test_side_snapshot_and_model_switch_stay_in_owning_profile(tmp_path, monkeypatch, built, saved):
    root = tmp_path / ".sci"
    homes = {"default": root, **{name: root / "profiles" / name for name in ("a", "b")}}
    for name, home in homes.items():
        home.mkdir(parents=True, exist_ok=True)
        (home / "config.yaml").write_text(json.dumps({"model": {"default": "profile-model", "provider": "custom:fixture"}}))
        (home / ".env").write_text(f"SIDE_FIXTURE_KEY={name}-key\n")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("HERMES_HOME", str(root))
    monkeypatch.setattr(server, "_hermes_home", root)
    monkeypatch.setattr(server, "_sessions", {})
    monkeypatch.setattr(server, "_served_profile_homes", set())
    dbs = {name: SessionDB(home / "state.db") for name, home in homes.items()}
    monkeypatch.setattr(server, "_get_db", lambda: dbs["default"])
    scoped_builds = []
    monkeypatch.setattr(server, "_schedule_agent_build", lambda sid: scoped_builds.append(
        (sid, get_hermes_home(), get_secret("SIDE_FIXTURE_KEY"))))
    monkeypatch.setattr(server, "_schedule_session_cap_enforcement", lambda: None)
    monkeypatch.setattr(server, "_register_session_cwd", lambda _: None)
    from hermes_cli.model_switch import ModelSwitchResult
    monkeypatch.setattr("hermes_cli.model_switch.switch_model", lambda **kw: ModelSwitchResult(
        success=True, new_model=kw["raw_input"], target_provider=kw["explicit_provider"],
        base_url="https://fixture.invalid/v1", api_mode="chat_completions"))
    try:
        for name in ("default", "a", "b", "a"):
            home, db = homes[name], dbs[name]
            key = "same-parent-key"
            if saved and db.get_session(key) is None:
                db.create_session(key, "web", model="parent-model")
                db.append_messages_batch(key, [
                    {"role": "user", "content": f"Completed question for {name}"},
                    {"role": "assistant", "content": "Completed answer"},
                    {"role": "user", "content": "Current task is still running"},
                    {"role": "assistant", "content": "", "tool_calls": [{"id": "pending", "type": "function", "function": {"name": "fixture", "arguments": "{}"}}]},
                ])
            history = (db.get_messages_as_conversation(key, repair_alternation=False) if saved else
                       [{"role": "user", "content": "Current task is still running"}])
            route = {"model": "parent-model", "provider": "custom:fixture",
                     "base_url": "https://fixture.invalid/v1", "api_mode": "chat_completions"}
            agent = SimpleNamespace(**route, session_id=key, _cached_system_prompt="Frozen parent prompt",
                                    reasoning_config={"effort": "low"}, service_tier=None) if built else None
            parent = {"agent": agent, "session_key": key, "profile_home": None if name == "default" else str(home),
                      "history": history, "history_lock": threading.Lock(), "running": True,
                      "cwd": str(tmp_path), "source": "web", "model_override": deepcopy(route),
                      "create_reasoning_override": {"effort": "low"}, "transport": server._stdio_transport}
            server._sessions["parent"] = parent
            before = deepcopy(history)
            config_before = (home / "config.yaml").read_bytes()
            response = server.handle_request({"id": "side", "method": "session.branch_stored", "params": {
                "profile": name, "source": "web", "parent_session_id": "parent",
                "side_conversation": True, "close_on_disconnect": False}})
            assert "result" in response, response
            result = response["result"]
            child = server._sessions[result["session_id"]]
            assert result["info"]["model"] == route["model"]
            assert result["info"]["provider"] == route["provider"]
            assert result["messages_omitted"] and "messages" not in result
            kwargs = server._deferred_build_agent_kwargs(child, None)
            assert kwargs["model_override"] == route
            assert kwargs["reasoning_config_override"] == {"effort": "low"}
            persisted = db.get_session(result["stored_session_id"])
            assert SessionDB.session_gateway_runtime(persisted) == {k: route[k] for k in ("provider", "base_url", "api_mode")}
            assert scoped_builds[-1][1:] == (home, f"{name}-key")
            assert child["close_on_disconnect"] is False
            rows = db.get_messages_as_conversation(result["stored_session_id"], repair_alternation=False)
            assert rows[0]["role"] == "system" and "Side conversation boundary" in rows[0]["content"]
            assert "Current task is still running" in rows[0]["content"]
            assert [m["role"] for m in rows[1:]] == (["user", "assistant"] if saved else [])
            assert all(not m.get("tool_calls") for m in rows)
            switched = server.handle_request({"id": "switch", "method": "config.set", "params": {
                "session_id": result["session_id"], "profile": name, "key": "model",
                "value": "side-model --provider custom:fixture", "confirm_expensive_model": True}})
            assert "result" in switched, switched
            assert child["model_override"]["model"] == "side-model"
            assert parent["model_override"] == route and parent["running"] is True
            assert parent["history"] == before
            if saved:
                assert db.get_messages_as_conversation(key, repair_alternation=False) == before
            else:
                assert db.get_session(key) is None
            assert (home / "config.yaml").read_bytes() == config_before
            if agent:
                assert agent.model == "parent-model" and agent._cached_system_prompt == "Frozen parent prompt"
            other = "b" if name == "a" else "a"
            refused = server.handle_request({"id": "foreign", "method": "session.branch_stored", "params": {
                "profile": other, "parent_session_id": "parent", "side_conversation": True}})
            assert "error" in refused
    finally:
        for db in dbs.values():
            db.close()


@pytest.fixture(autouse=True)
def science_home():
    yield
