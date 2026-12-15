"""Install the real pinned route package as a standalone specialist and execute its private tools.

The specialist is the entry point. Its plugin is prepared in the specialist's private home only, the
owning profile gets no workflow for Main (one left by an earlier version is retired), and the
specialist's own answer carries the full verification. No scientific job, retrieval or model runs:
the model and the service answer with controlled responses."""

import json
import shutil
import sys

import httpx
import pytest

from plugins.boltzmann import auth, onboarding, model_client, model_context
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import prototype_root, update_config
from plugins.boltzmann.specialists import runtime
from plugins.boltzmann.specialists.extensions import extension_home
from science_layer.retrosynthesis_package import KEY, REVISION, SOURCE
from science_layer.subagent_package_catalog import install


class UI:
    def __init__(self):
        self.shown = []

    def show(self, text):
        self.shown.append(text)

    def choose(self, text, choices):
        return choices[0]


def _earlier_main_workflow(home, cache):
    """What installing 0.7.0 left in a profile: Main's own copy of the plugin, bound to the specialist."""
    from utils import atomic_json_write

    def change(config):
        plugins = config.setdefault("plugins", {})
        plugins["enabled"] = sorted(set(plugins.get("enabled", [])) | {KEY})
        plugins.setdefault("entries", {})[KEY] = {
            "settings": {
                "enabled": True,
                "backend_python": sys.executable,
                "workflow_specialist_name": "my-proposer",
            }
        }
        cli = config.setdefault("platform_toolsets", {}).setdefault("cli", [])
        if KEY not in cli:
            cli.append(KEY)

    update_config(change)
    shutil.copytree(cache, home / "plugins" / KEY, ignore=shutil.ignore_patterns("__pycache__"))
    atomic_json_write(
        home / "plugins/.install-metadata.json",
        {KEY: {"pinned": True, "revision": "d6da0f7f65e98cf46f77cca184b32ed0a70a4dde", "source": SOURCE}},
        mode=0o600,
    )


def test_installed_route_standalone_executes_real_private_tools_without_a_scientific_job(
    science_home, monkeypatch
):
    from hermes_cli import plugins_cmd as pc
    from hermes_cli.config import read_user_config_raw
    from run_agent import AIAgent
    from hermes_cli.plugins import discover_plugins

    cache = (
        (prototype_root() / "distribution").resolve().parent
        / "cache/subagent-support"
        / REVISION
    )

    def clone(destination, url, revision, subdir=None):
        assert revision == REVISION and url in (SOURCE, SOURCE + ".git")
        shutil.copytree(
            cache, destination, ignore=shutil.ignore_patterns("__pycache__")
        )
        return REVISION

    monkeypatch.setattr(pc, "_clone_plugin_repo", clone)
    monkeypatch.setattr(
        "hermes_cli.plugins_cmd_catalog.raise_if_removed", lambda *a, **k: None
    )

    def sync(*args, plugins=None, **kw):
        from pm.plugin_inputs import StagedUpdate, Selection
        from pm.publication import StagedPlugin, PluginSelection
        from hermes_cli.runtime_state import finish_publication

        if isinstance(plugins, (StagedUpdate, Selection)):
            change = StagedPlugin if isinstance(plugins, StagedUpdate) else PluginSelection
            root = science_home / "runtime-check"
            root.mkdir(exist_ok=True)
            change(dict(plugins.data)).publish(root)
            finish_publication(root)

    monkeypatch.setattr("pm.sync_venv", sync)
    monkeypatch.setattr("pm.client.sync_venv", sync)
    monkeypatch.setattr(
        "science_layer.retrosynthesis_package.prepare_backend",
        lambda home, ui: sys.executable,
    )
    monkeypatch.setattr(
        onboarding,
        "authenticate_api_key",
        lambda key: AuthenticationResult(True, "fixture"),
    )
    monkeypatch.setattr(auth, "validate_api_key", lambda key: True)
    monkeypatch.setattr(
        model_context,
        "model_limits",
        lambda model: model_context.ModelLimits(131072, 4096, "fixture"),
    )
    update_config(
        lambda c: c.update(
            model={"provider": "boltzmann_models", "default": "codex"},
            plugins={"enabled": ["boltzmann"]},
            platform_toolsets={"cli": ["file", "science_specialists"]},
            compression={"enabled": False},
            agent={"auto_recovery_cycles": 0},
            delegation={"max_spawn_depth": 3, "prefix_stagger_seconds": 0},
            auxiliary={"title_generation": {"model_upgrade_enabled": False}},
        )
    )
    onboarding.login(token="route-fixture-key")
    _earlier_main_workflow(science_home, cache)
    ui = UI()
    item = install("route-proposer", science_home, None, ui, name="my-proposer")
    assert item.enabled, item.package_info
    assert (
        len(item.tools) == 7
        and set(item.private_tools) <= set(item.tools)
        and not item.children
    )
    # Main keeps no workflow and no tools of the package's plugin.
    owner = read_user_config_raw(science_home / "config.yaml")
    assert KEY not in owner["plugins"].get("enabled", []) and KEY in owner["plugins"].get("disabled", [])
    assert "workflow_specialist_name" not in owner["plugins"].get("entries", {}).get(KEY, {}).get("settings", {})
    assert KEY not in owner["platform_toolsets"]["cli"]
    assert not (science_home / "plugins" / KEY).exists()
    assert any("retired" in text and "my-proposer" in text for text in ui.shown), ui.shown
    # The specialist's private copy is the prepared one.
    private = extension_home(item)
    plugin = private / "plugins" / KEY
    assert (plugin / "sci-adapter.json").is_file()
    assert 'dependencies = []' in (plugin / "pyproject.toml").read_text()
    settings = read_user_config_raw(private / "config.yaml")["plugins"]["entries"][KEY]["settings"]
    assert settings["enabled"] is True and settings["backend_python"] == sys.executable
    expected = {}
    calls = []

    def respond(request):
        body = json.loads(request.content)
        calls.append(body)
        names = {r["function"]["name"] for r in body.get("tools", [])}
        assert not names & {"terminal", "execute_code", "sci_specialist_run", "read_file"}
        # The specialist's own tools are in its direct list, not behind the search bridge; the job
        # tools come from the owning profile and are not.
        assert {"validate_route_hypotheses", "verify_retrosynthesis_result", "search_route_literature",
                "inspect_target_stereochemistry", "read_retrosynthesis_task"} <= names
        assert not names & {"boltzmann_submit", "boltzmann_status"}
        prior = [r for r in body["messages"] if r["role"] == "tool"]
        if not prior:
            tool = "validate_route_hypotheses"
            args = {
                "raw_response": {
                    "routes": [],
                    "limitations": ["Controlled fixture; no hypotheses."],
                },
                "target": "CCO",
                "requested_count": 1,
                "max_depth": 3,
                "max_total_reactions": 3,
            }
        elif len(prior) == 1:
            validation = json.loads(prior[0]["content"])
            assert validation["status"] == "completed", validation
            expected["validation"] = validation
            # The standalone contract: the full verified routes come back, not a compact receipt.
            tool = "verify_retrosynthesis_result"
            args = {
                "final_response": {
                    "routes": [],
                    "limitations": ["Controlled fixture; no hypotheses."],
                },
                "validation_receipt_id": validation["receipt_id"],
                "target": "CCO",
                "compact_handoff": False,
            }
        else:
            verified = json.loads(prior[-1]["content"])
            assert verified["status"] == "completed", verified
            expected["verified"] = verified
            tool = None
            message = {"role": "assistant", "content": json.dumps(verified)}
        if tool:
            call = {"name": tool, "arguments": args}
            message = {
                "role": "assistant",
                "tool_calls": [
                    {
                        "id": "route-" + str(len(calls)),
                        "type": "function",
                        "function": {"name": call["name"], "arguments": json.dumps(call["arguments"])},
                    }
                ],
            }
        return httpx.Response(
            200,
            json={
                "id": "route-fixture",
                "object": "chat.completion",
                "created": 1,
                "model": body["model"],
                "choices": [
                    {
                        "index": 0,
                        "message": message,
                        "finish_reason": "tool_calls" if tool else "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 100,
                    "completion_tokens": 20,
                    "total_tokens": 120,
                },
            },
        )

    original = model_client.BoltzmannClient.__init__

    def initialize(self, **kw):
        kw["http_client"] = httpx.Client(transport=httpx.MockTransport(respond))
        original(self, **kw)

    monkeypatch.setattr(model_client.BoltzmannClient, "__init__", initialize)
    discover_plugins(force=True)
    parent = AIAgent(
        provider="boltzmann_models",
        model="codex",
        api_key="route-fixture-key",
        enabled_toolsets=["file", "science_specialists"],
        platform="cli",
        quiet_mode=True,
        skip_memory=True,
        skip_context_files=True,
        skip_background_review=True,
        max_tokens=2048,
        max_iterations=8,
    )
    try:
        parent._current_turn_id = "route-private"
        request = "Verify an empty hypothesis result for CCO; no job, retrieval or scientific submission."
        parent._sci_specialist_user_request = request
        result = json.loads(runtime.run(item.name, request, delivery="final", parent_agent=parent))
        assert len(calls) == 3, result
        assert result["results"][0]["status"] == "completed", result
        # What Main receives is the specialist's own full verification.
        answer = json.loads(result["results"][0]["summary"])
        assert answer == expected["verified"]
        assert answer["result"]["status"] == "verified_hypotheses" and isinstance(answer["receipt_id"], str)
        # Every tool call left its receipt in the specialist's private plugin state.
        receipts = [path for path in private.rglob("receipts") if path.is_dir()]
        assert len(receipts) == 1 and receipts[0].is_relative_to(private)
        assert len(list(receipts[0].glob("*.json"))) == 2
        # The recorded run, not a pasted summary, is what identifies who produced the answer.
        from plugins.boltzmann.specialists.runs import history

        records = [row for row in history() if row.get("run_id") == result["run_id"]]
        assert len(records) == 1
        monkeypatch.syspath_prepend(str(plugin))
        from retro_specialists.native_pipeline import _authoritative_result

        entry = dict(result["results"][0], run_id=result["run_id"])
        checked = _authoritative_result(entry, history(), records[0]["goal"], item.name)
        assert checked["provider"] == "boltzmann_models" and checked["model"] == "codex"
        assert checked["specialist"] == item.name and checked["identity_source"] == "native_run_record"
        with pytest.raises(ValueError, match="authoritative run"):
            _authoritative_result(entry, history(), request, item.name)
    finally:
        parent.close()
