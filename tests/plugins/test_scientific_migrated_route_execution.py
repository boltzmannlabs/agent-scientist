"""Install the real pinned route package and execute its five-tool private native child."""

import json
import shutil
import sys

import httpx

from plugins.boltzmann import auth, onboarding, model_client, model_context
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import prototype_root, update_config
from plugins.boltzmann.specialists import runtime, store
from plugins.boltzmann.specialists.extensions import extension_home
from science_layer.retrosynthesis_package import KEY, SOURCE, REVISION
from science_layer.subagent_package_catalog import install


class UI:
    def show(self, text):
        pass

    def choose(self, text, choices):
        return choices[0]


def test_installed_route_executes_real_private_receipt_tools_without_a_scientific_job(
    science_home, monkeypatch
):
    from hermes_cli import plugins_cmd as pc
    from hermes_cli.config import read_user_config_raw
    from pm.plugin_inputs import StagedUpdate, Selection
    import pm, pm.client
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
        from pm.publication import StagedPlugin, PluginSelection
        from hermes_cli.runtime_state import finish_publication

        if isinstance(plugins, (StagedUpdate, Selection)):
            change = (
                StagedPlugin if isinstance(plugins, StagedUpdate) else PluginSelection
            )(dict(plugins.data))
            root = science_home / "runtime-check"
            root.mkdir(exist_ok=True)
            change.publish(root)
            finish_publication(root)

    monkeypatch.setattr(pm, "sync_venv", sync)
    monkeypatch.setattr(pm.client, "sync_venv", sync)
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
    item = install(
        "route-proposer", science_home, None, UI(), name="my-proposer"
    )
    assert item.enabled, item.package_info
    assert (
        len(item.tools) == 5
        and set(item.tools) == set(item.private_tools)
        and not item.children
    )
    private = extension_home(item)
    config = read_user_config_raw(science_home / "config.yaml")
    assert (
        config["plugins"]["entries"][KEY]["settings"]["workflow_specialist_name"]
        == item.name
    )
    expected = {}
    calls = []

    def respond(request):
        body = json.loads(request.content)
        calls.append(body)
        names = {r["function"]["name"] for r in body.get("tools", [])}
        assert not names & {
            "boltzmann_submit",
            "terminal",
            "execute_code",
            "sci_specialist_run",
            "read_file",
        }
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
            tool = "verify_retrosynthesis_result"
            args = {
                "final_response": {
                    "routes": [],
                    "limitations": ["Controlled fixture; no hypotheses."],
                },
                "validation_receipt_id": validation["receipt_id"],
                "target": "CCO",
                "compact_handoff": True,
            }
        else:
            receipt = json.loads(prior[-1]["content"])
            assert receipt["status"] == "completed", receipt
            message = {"role": "assistant", "content": json.dumps(receipt)}
            tool = None
        if tool:
            if tool not in names:
                args, tool = {"name": tool, "arguments": args}, "tool_call"
            message = {
                "role": "assistant",
                "tool_calls": [
                    {
                        "id": "route-" + str(len(calls)),
                        "type": "function",
                        "function": {"name": tool, "arguments": json.dumps(args)},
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
        enabled_toolsets=["file", "science_specialists", KEY],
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
        parent._sci_specialist_user_request = "Verify an empty hypothesis result for CCO; no job, retrieval or scientific submission."
        result = json.loads(
            runtime.run(
                item.name,
                parent._sci_specialist_user_request,
                delivery="intermediate",
                parent_agent=parent,
            )
        )
        assert len(calls) == 3, result
        assert result["results"][0]["status"] == "completed", result
        envelope = json.loads(result["results"][0]["summary"])
        assert set(envelope) == {"status", "receipt_id", "response_sha256"}, envelope
        # Receipt resolution uses package identity, exact private grants and the owning profile.
        owner_plugin = science_home / "plugins" / KEY
        monkeypatch.syspath_prepend(str(owner_plugin))
        from retro_specialists.portable_acceptance import resolve_specialist_state

        from plugins.boltzmann.specialists.runs import history
        from retro_specialists.native_pipeline import _authoritative_result

        entry = dict(
            result["results"][0], run_id=result["run_id"], specialist=item.name
        )
        checked = _authoritative_result(
            entry, history(), parent._sci_specialist_user_request, item.name
        )
        assert checked["provider"] == "boltzmann_models" and checked["model"] == "codex"
        state = resolve_specialist_state(item.name)
        assert state.is_relative_to(private) and (state / "receipts").is_dir()
        from plugins.boltzmann.host import profile_scope
        import pytest

        other = science_home / "isolated-other-profile"
        other.mkdir()
        with profile_scope(other):
            with pytest.raises((ValueError, FileNotFoundError)):
                resolve_specialist_state(item.name)
            assert not store.inventory()[0]
        assert resolve_specialist_state(item.name) == state
    finally:
        parent.close()
