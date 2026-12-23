"""Unit and integration tests for the persistent_mode plugin."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import threading
import time

import pytest

def _resolve_roots() -> tuple[Path, Path]:
    local = Path(__file__).resolve().parents[2]
    if (local / "science" / "persistent_mode").is_dir():
        return local, local.parent / "builds" / "candidate"
    from plugins.boltzmann.host import prototype_root
    proto = prototype_root()
    return proto / "distribution", proto / "builds" / "candidate"


DIST_ROOT, BUILD_CANDIDATE = _resolve_roots()

if str(DIST_ROOT / "science") not in sys.path:
    sys.path.insert(0, str(DIST_ROOT / "science"))

from persistent_mode.commands import make_command_handler
from persistent_mode.config import PersistentConfig, clamp_budget, resolve_config
from persistent_mode.state import PersistentStore, build_round_prompt
from persistent_mode.tools import build_tool_specs
from persistent_mode.verify import run_verify_command


def _tool_map(store: PersistentStore, *, team_worker=None):
    return {spec["name"]: spec["handler"] for spec in build_tool_specs(store, team_worker=team_worker)}


def test_config_resolution_and_clamping(monkeypatch):
    monkeypatch.setenv("SCI_PERSISTENT_MAX_ROUNDS", "25")
    monkeypatch.setenv("SCI_PERSISTENT_MAX_TEAM_AGENTS", "999")
    cfg = resolve_config()
    assert cfg.default_max_rounds == 25
    assert cfg.max_team_agents == 64  # hard ceiling
    assert clamp_budget(100, default=20, ceiling=25) == 25
    assert clamp_budget(-5, default=20, ceiling=25) == 1
    assert clamp_budget(None, default=20, ceiling=25) == 20


def test_lifecycle_and_budget_guardrails(tmp_path):
    cfg = PersistentConfig(default_max_rounds=3, default_max_minutes=10, max_consecutive_errors=2, max_team_agents=4)
    store = PersistentStore(storage_dir=tmp_path, config=cfg)

    # Start clamps model-supplied budgets to configured ceilings
    state, err = store.start("s1", "Run benchmark suite", max_rounds=99, max_minutes=999, max_agents=50, now=1000.0)
    assert err is None and state is not None
    assert state.status == "active"
    assert state.max_rounds == 3
    assert state.max_minutes == 10
    assert state.max_agents == 4
    assert state.round_number == 1

    # Duplicate start rejected while active
    dup, dup_err = store.start("s1", "Second objective", now=1001.0)
    assert dup is None and dup_err is not None

    # Advance rounds until round-limit pauses
    s, cont, reason = store.advance_round("s1", now=1010.0)
    assert cont is True and s.round_number == 2 and reason is None
    s, cont, reason = store.advance_round("s1", now=1020.0)
    assert cont is True and s.round_number == 3 and reason is None
    s, cont, reason = store.advance_round("s1", now=1030.0)
    assert cont is False and s.status == "paused" and reason == "round-limit"

    # Resume refused when round budget exhausted
    resumed, r_err = store.resume("s1", now=1040.0)
    assert resumed is None and "round budget" in (r_err or "")

    # Stop succeeds from paused
    stopped, s_err = store.stop("s1", reason="done-testing")
    assert s_err is None and stopped is not None and stopped.status == "stopped"


def test_restart_safety_pauses_active_run_in_new_process(tmp_path):
    store1 = PersistentStore(storage_dir=tmp_path)
    state, err = store1.start("s-restart", "Long calculation", now=2000.0)
    assert err is None and state is not None

    # Simulate a previous process PID on disk
    disk_file = tmp_path / "s-restart.json"
    raw = json.loads(disk_file.read_text(encoding="utf-8"))
    raw["pid"] = os.getpid() + 99999
    disk_file.write_text(json.dumps(raw), encoding="utf-8")

    # Fresh store instance loads from disk -> must pause as "restarted"
    store2 = PersistentStore(storage_dir=tmp_path)
    loaded = store2.get("s-restart")
    assert loaded.status == "paused"
    assert loaded.pause_reason == "restarted"


def test_consecutive_errors_auto_pause(tmp_path):
    cfg = PersistentConfig(max_consecutive_errors=2)
    store = PersistentStore(storage_dir=tmp_path, config=cfg)
    store.start("s-err", "Investigate error handling")

    s1 = store.record_tool_outcome("s-err", failed=True)
    assert s1 is not None and s1.status == "active" and s1.consecutive_errors == 1

    # Success resets error counter
    s2 = store.record_tool_outcome("s-err", failed=False)
    assert s2 is not None and s2.consecutive_errors == 0

    # Two consecutive errors pause the run
    store.record_tool_outcome("s-err", failed=True)
    s3 = store.record_tool_outcome("s-err", failed=True)
    assert s3 is not None and s3.status == "paused"
    assert "consecutive-errors" in (s3.pause_reason or "")


def test_operator_verify_gate_pass_fail_and_infra_error(tmp_path):
    store = PersistentStore(storage_dir=tmp_path)
    cmd = make_command_handler(store)
    tools = _tool_map(store)

    # Start via tool, configure verify command via operator slash command ONLY
    start_res = json.loads(tools["persistent_start"]({"objective": "Verify gate test"}, session_id="s-ver"))
    assert start_res["ok"] is True

    # 1. Failing verification (non-zero exit) keeps run active
    out = cmd("verify python3 -c \"import sys; sys.stderr.write('boom'); sys.exit(2)\"", session_id="s-ver")
    assert "Set operator-only verification command" in out
    fin_fail = json.loads(tools["persistent_finish"]({"summary": "Attempt 1"}, session_id="s-ver"))
    assert fin_fail["ok"] is False
    assert fin_fail["verified"] is False
    assert fin_fail["verify"]["status"] == "failed"
    assert "boom" in fin_fail["verify"]["stderr"]
    assert store.get("s-ver").status == "active"

    # 2. Missing binary (exit 127) -> verify-failed pauses run
    cmd("verify __nonexistent_verify_binary_xyz__", session_id="s-ver")
    fin_missing = json.loads(tools["persistent_finish"]({"summary": "Attempt 2"}, session_id="s-ver"))
    assert fin_missing["ok"] is False
    assert fin_missing["verify"]["status"] == "verify-failed"
    assert store.get("s-ver").status == "paused"
    assert store.get("s-ver").pause_reason == "verify-failed"

    # 3. Operator fixes verify command, resumes, and finish passes on exit 0
    cmd("verify python3 -c \"print('all-green')\"", session_id="s-ver")
    assert "Resumed" in cmd("resume", session_id="s-ver")
    fin_ok = json.loads(tools["persistent_finish"]({"summary": "All checks pass"}, session_id="s-ver"))
    assert fin_ok["ok"] is True
    assert fin_ok["verified"] is True
    assert fin_ok["state"]["status"] == "done"
    assert "all-green" in fin_ok["verify"]["stdout"]


def test_verify_command_timeout():
    res = run_verify_command("python3 -c \"import time; time.sleep(3)\"", timeout_seconds=0.5)
    assert res.status == "verify-failed"
    assert res.timed_out is True


def test_interruptible_wait_wakes_early_on_pause(tmp_path):
    store = PersistentStore(storage_dir=tmp_path)
    tools = _tool_map(store)
    store.start("s-wait", "Wait test")

    def _pause_soon():
        time.sleep(0.12)
        store.pause("s-wait", reason="operator-interrupt")

    t = threading.Thread(target=_pause_soon, daemon=True)
    t.start()
    start_ts = time.monotonic()
    res = json.loads(tools["persistent_wait"]({"seconds": 5, "reason": "polling"}, session_id="s-wait"))
    elapsed = time.monotonic() - start_ts
    t.join(timeout=2.0)

    assert res["ok"] is True
    assert res["woke_early"] is True
    assert elapsed < 1.5
    assert res["state"]["status"] == "paused"


def test_persistent_team_budget_and_read_only(tmp_path):
    cfg = PersistentConfig(max_team_agents=3, max_parallel_agents=2)
    store = PersistentStore(storage_dir=tmp_path, config=cfg)
    store.start("s-team", "Analyze 2 datasets")

    def fake_worker(task):
        assert task["read_only"] is True
        return {"id": task["id"], "ok": True, "needs_attention": False, "report": f"checked:{task['prompt']}"}

    tools = _tool_map(store, team_worker=fake_worker)
    res1 = json.loads(
        tools["persistent_team"](
            {"tasks": [{"id": "a", "prompt": "check A"}, {"id": "b", "prompt": "check B"}]},
            session_id="s-team",
        )
    )
    assert res1["ok"] is True
    assert res1["needs_attention"] is False
    assert res1["agents_left"] == 1
    assert [r["id"] for r in res1["reports"]] == ["a", "b"]

    # Exceeding remaining budget (1 left, asking for 2) must be rejected
    res2 = json.loads(
        tools["persistent_team"](
            {"tasks": [{"id": "c", "prompt": "C"}, {"id": "d", "prompt": "D"}]},
            session_id="s-team",
        )
    )
    assert res2["ok"] is False
    assert res2["agents_left"] == 1


def test_slash_command_parsing(tmp_path):
    store = PersistentStore(storage_dir=tmp_path)
    cmd = make_command_handler(store)

    assert "IDLE" in cmd("status", session_id="s-cmd")
    out = cmd("start -r 12 -m 30 -a 5 Optimize ligand docking pipeline", session_id="s-cmd")
    assert "Started persistent mode" in out
    st = store.get("s-cmd")
    assert st.max_rounds == 12
    assert st.max_minutes == 30
    assert st.max_agents == 5
    assert st.objective == "Optimize ligand docking pipeline"
    assert "<persistent_round>" in build_round_prompt(st)

    assert "Cleared" in cmd("verify off", session_id="s-cmd")
    assert "Paused" in cmd("pause waiting for wet-lab", session_id="s-cmd")
    assert "Resumed" in cmd("resume", session_id="s-cmd")
    assert "Stopped" in cmd("stop done", session_id="s-cmd")


def test_candidate_build_plugin_discovery_and_registration():
    plugin_dir = BUILD_CANDIDATE / "plugins" / "persistent_mode"
    assert (plugin_dir / "plugin.yaml").is_file(), "Run sync_edges.py candidate first"
    assert (plugin_dir / "__init__.py").is_file()

    if str(BUILD_CANDIDATE) not in sys.path:
        sys.path.insert(0, str(BUILD_CANDIDATE))

    from hermes_cli.plugins_manifest import parse_manifest_file

    manifest = parse_manifest_file(plugin_dir / "plugin.yaml", plugin_dir, "builtin", "plugins.")
    assert manifest is not None
    assert manifest.name == "persistent_mode"
    assert manifest.manifest_version == 2
    assert len(manifest.provides_tools) == 8

    # Register against a lightweight fake PluginContext mirroring PluginContext's exact API
    registered_tools = []
    registered_commands = []
    registered_hooks = []
    registered_prompts = []

    class _FakeCtx:
        def get_config(self, key, default=None):
            return default

        def register_tool(self, name, toolset, schema, handler, **kwargs):
            registered_tools.append((name, toolset, schema, handler))

        def register_command(self, name, handler, **kwargs):
            registered_commands.append((name, handler, kwargs))

        def register_hook(self, hook_name, callback, **kwargs):
            registered_hooks.append((hook_name, callback))

        def register_system_prompt_section(self, id, content, **kwargs):
            registered_prompts.append((id, content, kwargs))

    import persistent_mode

    persistent_mode.register(_FakeCtx())
    assert len(registered_tools) == 8
    assert {name for name, *_ in registered_tools} == set(manifest.provides_tools)
    assert [name for name, *_ in registered_commands] == ["persistent"]
    assert {h for h, _ in registered_hooks} == {
        "pre_verify",
        "post_tool_call",
        "agent_loop_stopped",
        "on_session_reset",
        "on_session_end",
    }
    assert [pid for pid, *_ in registered_prompts] == ["persistent_mode"]


def test_default_enable_helpers_and_opt_out():
    from persistent_mode.defaults import _is_explicitly_disabled, _needs_default_enable, enable_in_config

    # Existing standard profile -> needs default enable
    cfg = {"plugins": {"enabled": ["boltzmann"]}, "platform_toolsets": {"cli": ["hermes-cli", "boltzmann"]}}
    assert _needs_default_enable(cfg) is True
    enable_in_config(cfg)
    assert "persistent_mode" in cfg["plugins"]["enabled"]
    assert "persistent_mode" in cfg["platform_toolsets"]["cli"]
    assert _needs_default_enable(cfg) is False

    # Opt-out via plugins.disabled is respected
    opt_out = {"plugins": {"enabled": ["boltzmann"], "disabled": ["persistent_mode"]}}
    assert _is_explicitly_disabled(opt_out) is True
    assert _needs_default_enable(opt_out) is False

    # Minimal test profile with cli=['file'] keeps cli untouched
    minimal = {"plugins": {"enabled": ["boltzmann"]}, "platform_toolsets": {"cli": ["file"]}}
    enable_in_config(minimal)
    assert minimal["platform_toolsets"]["cli"] == ["file"]
    assert "persistent_mode" in minimal["plugins"]["enabled"]

