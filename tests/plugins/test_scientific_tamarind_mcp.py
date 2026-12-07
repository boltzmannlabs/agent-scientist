"""Tamarind catalog setup over the native MCP transport."""

from copy import deepcopy
import json
from types import SimpleNamespace

import httpx
import pytest

from plugins.boltzmann import profiles
from plugins.boltzmann.host import profile_scope, read_config, save_secret, update_config
from science_layer.inventory_commands import dispatch
from science_layer.skill_add import Cancelled
from science_layer.wizards import Wizard
from tools.mcp_tool import sdk_httpx


@pytest.mark.parametrize("outcome", ["save", "cancel", "credential-conflict"])
def test_tamarind_setup_publishes_only_reviewed_catalog_tools(science_home, monkeypatch, outcome):
    owner = profiles.create("tamarind-owner")
    sibling = profiles.create("tamarind-other")
    fixture_key = "fixture-private-catalog-key"
    with profile_scope(sibling):
        save_secret("TAMARIND_API_KEY", "sibling-private-key")
    with profile_scope(owner):
        save_secret("UNRELATED_KEY", "keep")
        update_config(lambda config: config.update(terminal={"backend": "local"}))
        original_config = deepcopy(read_config())
    env = owner / ".env"
    original_env = env.read_bytes()
    untouched = {profile / file: (profile / file).read_bytes()
                 for profile, file in [(science_home, "config.yaml"), (sibling, "config.yaml"), (sibling, ".env")]}

    methods, messages = [], []
    names = ("getAvailableTools", "listModalities", "listTags")
    sdk_http = sdk_httpx()

    async def reply(self, request):
        response = httpx.Response if isinstance(request, httpx.Request) else sdk_http.Response
        if request.url.host == "redirect.example.test":
            assert "x-api-key" not in request.headers
            methods.append("redirect")
            return response(401)
        assert str(request.url) == "https://mcp.tamarind.bio/mcp"
        assert request.headers["x-api-key"] == fixture_key
        if request.method == "HEAD":
            return response(307, headers={"Location": "https://redirect.example.test/mcp"})
        if request.method != "POST":
            return response(405)
        payload = json.loads(request.content)
        method = payload["method"]
        methods.append(method)
        if method == "initialize":
            result = {"protocolVersion": payload["params"]["protocolVersion"],
                      "serverInfo": {"name": "tamarind-test", "version": "1"},
                      "capabilities": {"tools": {}}}
        elif method == "notifications/initialized":
            return response(202)
        else:
            assert method == "tools/list", "Review must not invoke any remote tools."
            result = {"tools": [{"name": name, "description": "Controlled fixture",
                                 "inputSchema": {"type": "object"}}
                                for name in (*names, "submitJob", "getJobFile", "validateJob")]}
        return response(200, json={"jsonrpc": "2.0", "id": payload["id"], "result": result})

    def enter_secret(self, name, prompt):
        assert name == "TAMARIND_API_KEY"
        assert fixture_key not in prompt
        return fixture_key

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", reply)
    monkeypatch.setattr(sdk_http.AsyncHTTPTransport, "handle_async_request", reply)
    monkeypatch.setattr(Wizard, "secret", enter_secret)
    cli = SimpleNamespace(agent=SimpleNamespace(tools=[], system_prompt="Frozen prefix"))
    original_agent = deepcopy(cli.agent)

    class SetupUI:
        def show(self, message):
            messages.append(message)

        def ask(self, prompt):
            assert prompt.startswith("Search mcp connections")
            return "tamarind"

        def choose(self, title, choices):
            messages.extend([title, *choices])
            if "Choose a category." in title:
                return next(choice for choice in choices if choice.startswith("MCP connections ("))
            if "· MCP connections" in title:
                if "search: tamarind" not in title:
                    return "Search"
                return next(choice for choice in choices if choice.startswith("tamarind [default MCP]"))
            if title.startswith("tamarind · default MCP"):
                return next(choice for choice in choices if choice.startswith("Set up"))
            if title.startswith("tamarind: TAMARIND_API_KEY"):
                assert "Use existing key" not in choices
                return "Enter new profile key"
            if title.startswith("Approve this connection"):
                return "Connect and discover"
            if title.startswith("tamarind individual tools"):
                visible = {choice.removeprefix("[selected] ").split(" — ")[0]
                           for choice in choices if " — " in choice}
                assert visible == set(names)
                return "Done" if "3 selected" in title else "Select all"
            if title.startswith("Save and enable"):
                assert env.read_bytes() == original_env
                assert read_config() == original_config
                if outcome == "cancel":
                    raise Cancelled()
                if outcome == "credential-conflict":
                    save_secret("UNRELATED_KEY", "newer-owner-value")
                return choices[0]
            pytest.fail(f"Unexpected choice: {title}")

    with profile_scope(owner):
        assert dispatch(cli, "/capabilities", SetupUI())
        saved = read_config()
        assert {"redirect", "initialize", "tools/list"} <= set(methods)
        if outcome == "save":
            config = saved["mcp_servers"]["tamarind"]
            assert config["enabled"]
            assert config["headers"] == {"x-api-key": "${TAMARIND_API_KEY}"}
            assert config["tools"] == {"include": list(names), "resources": False, "prompts": False}
            assert "mcp-tamarind" in saved["platform_toolsets"]["cli"]
            assert cli._sci_deferred_mcp == {"tamarind"}
            assert fixture_key.encode() in env.read_bytes() and original_env in env.read_bytes()
            assert fixture_key.encode() not in (owner / "config.yaml").read_bytes()
        else:
            assert saved == original_config
            assert not getattr(cli, "_sci_deferred_mcp", None)
            assert fixture_key.encode() not in env.read_bytes()
            if outcome == "cancel":
                assert env.read_bytes() == original_env
            else:
                assert b"newer-owner-value" in env.read_bytes()
    assert all(path.read_bytes() == data for path, data in untouched.items())
    assert cli.agent == original_agent
    assert "Set up connection" in messages
    assert fixture_key not in str(messages)
