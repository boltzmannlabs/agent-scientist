"""Real installed contribution roles execute native children with controlled model responses."""

import json

import httpx

from plugins.boltzmann import auth, onboarding, model_client, model_context
from plugins.boltzmann.authentication import AuthenticationResult
from plugins.boltzmann.host import profile_scope, update_config
from plugins.boltzmann.specialists import runtime, store
from science_layer.subagent_package_catalog import CATALOG
from science_layer.subagent_package_catalog import install


class UI:
    def show(self, value):
        pass

    def choose(self, question, choices):
        return choices[0]


def test_antibody_lead_coordinates_all_five_roles_and_keeps_execution_in_main(
    science_home, monkeypatch
):
    from run_agent import AIAgent
    from tools.registry import registry, invalidate_check_fn_cache
    from model_tools import discover_builtin_tools
    from hermes_cli.plugins import discover_plugins
    from plugins.boltzmann.specialists.runs import history

    discover_builtin_tools()
    for name in ("web_search", "web_extract"):
        monkeypatch.setattr(registry.get_entry(name), "check_fn", lambda: True)
    invalidate_check_fn_cache()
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
    calls = []
    expected = {}

    def respond(request):
        body = json.loads(request.content)
        calls.append(body)
        assert (
            request.headers["Authorization"]
            == "Bearer migration-" + expected["profile"]
        )
        names = {r["function"]["name"] for r in body.get("tools", [])}
        assert "boltzmann_submit" not in names
        user = next(
            r["content"] for r in reversed(body["messages"]) if r["role"] == "user"
        )
        prior = [r for r in body["messages"] if r["role"] == "tool"]
        tool = None
        args = None
        if "WORKER_MIGRATION" in user:
            if not prior:
                tool, args = "read_file", {"path": str(expected["input"])}
            else:
                assert expected["marker"] in json.dumps(prior)
                message = {
                    "role": "assistant",
                    "content": "WORKER_VERIFIED " + expected["marker"],
                }
        elif "COORD_MIGRATION" in user and len(prior) < len(expected["workers"]):
            tool, args = (
                "sci_specialist_run",
                {
                    "specialist": expected["workers"][len(prior)],
                    "task": "WORKER_MIGRATION Verify exact fixture "
                    + str(expected["input"]),
                    "artifacts": [str(expected["input"])],
                    "delivery": "intermediate",
                },
            )
        elif "COORD_MIGRATION" in user:
            assert json.dumps(prior).count("WORKER_VERIFIED") >= len(
                expected["workers"]
            )
            message = {
                "role": "assistant",
                "content": "COORDINATED " + expected["marker"],
            }
        elif not prior:
            tool, args = (
                "sci_specialist_run",
                {
                    "specialist": expected["coordinator"],
                    "task": "COORD_MIGRATION Review with all approved roles",
                    "artifacts": [str(expected["input"])],
                    "delivery": "intermediate",
                },
            )
        else:
            assert "COORDINATED" in json.dumps(prior)
            message = {
                "role": "assistant",
                "content": "ANTIBODY_RESEARCH "
                + expected["marker"]
                + "; scientific execution stays with Main.",
            }
        if tool:
            if tool not in names:
                args, tool = {"name": tool, "arguments": args}, "tool_call"
            message = {
                "role": "assistant",
                "tool_calls": [
                    {
                        "id": "migration-" + str(len(calls)),
                        "type": "function",
                        "function": {"name": tool, "arguments": json.dumps(args)},
                    }
                ],
            }
        return httpx.Response(
            200,
            json={
                "id": "migration-" + str(len(calls)),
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
    for label in ("a", "b", "a"):
        home = science_home / label
        home.mkdir(exist_ok=True)
        with profile_scope(home):
            update_config(
                lambda c: c.update(
                    model={"provider": "boltzmann_models", "default": "codex"},
                    plugins={"enabled": ["boltzmann"]},
                    platform_toolsets={
                        "cli": [
                            "file",
                            "skills",
                            "terminal",
                            "web",
                            "science_specialists",
                        ]
                    },
                    compression={"enabled": False},
                    delegation={
                        "max_spawn_depth": 4,
                        "orchestrator_enabled": True,
                        "prefix_stagger_seconds": 0,
                    },
                    auxiliary={"title_generation": {"model_upgrade_enabled": False}},
                )
            )
            onboarding.login(token="migration-" + label)
            if not store.inventory()[0]:
                install(
                    "antibody-specialist",
                    home,
                    None,
                    UI(),
                    name="antibody-research",
                )
            nodes = store.inventory()[0]
            expected.update(
                profile=label,
                input=home / "approved.txt",
                marker="OWNING_PROFILE_" + label,
                coordinator=next(
                    n.name
                    for n in nodes.values()
                    if n.package_info["id"] == "monoclonal-research-coordinator"
                ),
                workers=[n.name for n in nodes.values() if not n.children],
            )
            expected["input"].write_text(expected["marker"])
            discover_plugins(force=True)
            parent = AIAgent(
                provider="boltzmann_models",
                model="codex",
                api_key="migration-" + label,
                enabled_toolsets=["file", "science_specialists"],
                platform="cli",
                quiet_mode=True,
                skip_memory=True,
                skip_context_files=True,
                skip_background_review=True,
                max_tokens=512,
                max_iterations=12,
            )
            try:
                parent._current_turn_id = "migration-antibody"
                parent._sci_specialist_user_request = "LEAD_MIGRATION Review " + str(
                    expected["input"]
                )
                value = json.loads(
                    runtime.run(
                        "antibody-research",
                        parent._sci_specialist_user_request,
                        parent_agent=parent,
                    )
                )
                assert "ANTIBODY_RESEARCH " + expected["marker"] in json.dumps(value), (
                    value
                )
                recent = [
                    r
                    for r in history()
                    if r.get("parent_session_id") == parent.session_id
                    or r.get("specialist") in nodes
                ]
                assert {r["specialist"] for r in recent} >= set(nodes)
                assert all(r["status"] == "completed" for r in recent), recent
                assert "scientific execution stays with Main" in runtime.exact_report(
                    "rewrite",
                    session_id=parent.session_id,
                    turn_id="migration-antibody",
                )
            finally:
                parent.close()


def test_readonly_roles_and_postrun_structured_advice_use_the_native_dispatch(
    science_home, monkeypatch
):
    from run_agent import AIAgent
    from hermes_cli.plugins import discover_plugins
    from plugins.boltzmann.specialists.runs import history
    from importlib.util import spec_from_file_location, module_from_spec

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
            delegation={"max_spawn_depth": 3, "prefix_stagger_seconds": 0},
            auxiliary={"title_generation": {"model_upgrade_enabled": False}},
        )
    )
    onboarding.login(token="migration-readonly")
    expected = {}

    def respond(request):
        body = json.loads(request.content)
        tools = {r["function"]["name"] for r in body.get("tools", [])}
        assert not tools & {
            "terminal",
            "execute_code",
            "write_file",
            "sci_specialist_run",
            "boltzmann_submit",
        }
        if not any(r["role"] == "tool" for r in body["messages"]):
            message = {
                "role": "assistant",
                "tool_calls": [
                    {
                        "id": "read-evidence",
                        "type": "function",
                        "function": {
                            "name": "read_file",
                            "arguments": json.dumps({"path": str(expected["path"])}),
                        },
                    }
                ],
            }
            finish = "tool_calls"
        else:
            message = {"role": "assistant", "content": expected["reply"]}
            finish = "stop"
        return httpx.Response(
            200,
            json={
                "id": "readonly-fixture",
                "object": "chat.completion",
                "created": 1,
                "model": body["model"],
                "choices": [{"index": 0, "message": message, "finish_reason": finish}],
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
    monkeypatch.setattr(__import__("sys"), "dont_write_bytecode", True)
    monkeypatch.syspath_prepend(str(CATALOG / "postrun-workflow-reviewer"))
    spec = spec_from_file_location(
        "migration_structured_gate",
        CATALOG / "postrun-workflow-reviewer/workflow_gate.py",
    )
    gate = module_from_spec(spec)
    spec.loader.exec_module(gate)
    for key in (
        "enzyme-method",
        "enzyme-recovery",
        "enzyme-evaluator",
        "postrun-workflow-reviewer",
    ):
        item = install(key, science_home, None, UI())
        assert item.enabled and item.tools == ("read_file",)
        schema = None
        if key == "postrun-workflow-reviewer":
            expected["path"] = CATALOG / key / "tests/replacement/packet.json"
            packet, parents, options = gate.prepare(
                expected["path"], gate.sha(expected["path"])
            )
            schema = gate.decision_schema(packet, options)
            decision = gate.load(expected["path"].parent / "expected.json")
            expected["reply"] = json.dumps(decision)
        else:
            expected["path"] = science_home / (key + ".txt")
            expected["path"].write_text("Synthetic evidence; read-only advice only.")
            expected["reply"] = "READ_ONLY_REVIEW " + key
        discover_plugins(force=True)
        parent = AIAgent(
            provider="boltzmann_models",
            model="codex",
            api_key="migration-readonly",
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
            parent._current_turn_id = key
            parent._sci_specialist_user_request = (
                "Review the exact approved evidence " + str(expected["path"])
            )
            result = json.loads(
                runtime.run(
                    key,
                    parent._sci_specialist_user_request,
                    output_schema=schema,
                    parent_agent=parent,
                )
            )
            assert (
                expected["reply"] in json.dumps(result)
                or key == "postrun-workflow-reviewer"
            ), result
            assert result["results"][0]["status"] == "completed", result
            if schema:
                parsed = json.loads(result["results"][0]["summary"])
                assert (
                    gate.screen(parsed, schema, options, parents)[
                        "execution_authorized"
                    ]
                    is False
                )
            assert any(
                row["specialist"] == key and row["status"] == "completed"
                for row in history()
            )
        finally:
            parent.close()
