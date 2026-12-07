"""NVIDIA-hosted RFD4-Proteina local validation, live submission, async 202 polling, and setup."""

import asyncio
import json
import re
import socket
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from mcp import types

from plugins.boltzmann import nvidia_rfd4_proteina_mcp as rfd4, profiles
from plugins.boltzmann.host import get_home, profile_scope, read_config, save_secret
from plugins.boltzmann.research_provider_defaults import (
    NVIDIA_KEY,
    NVIDIA_KEY_REF,
    NVIDIA_RFD4_PROTEINA_GENERATE_TOOL,
    NVIDIA_RFD4_PROTEINA_TOOL,
    NVIDIA_RFD4_PROTEINA_TOOLS,
)
from science_layer.inventory_commands import dispatch
from science_layer.wizards import Wizard


SAMPLE_MMCIF = (
    "data_sample\n"
    "loop_\n"
    "_atom_site.group_PDB\n"
    "_atom_site.id\n"
    "_atom_site.type_symbol\n"
    "_atom_site.label_atom_id\n"
    "_atom_site.label_comp_id\n"
    "_atom_site.label_asym_id\n"
    "_atom_site.label_seq_id\n"
    "_atom_site.Cartn_x\n"
    "_atom_site.Cartn_y\n"
    "_atom_site.Cartn_z\n"
    "ATOM 1 N N GLY A 1 0.0 0.0 0.0\n"
    "ATOM 2 C CA GLY A 1 1.5 0.0 0.0\n"
)


async def _call(arguments, key, *, name=NVIDIA_RFD4_PROTEINA_TOOL, transport=None):
    """Call an adapter tool handler in process and return parsed JSON (when ok), raw text, and result."""
    _, call_tool = rfd4.handlers(key, transport=transport)
    response = await call_tool(None, types.CallToolRequestParams(name=name, arguments=arguments))
    text = "\n".join(block.text for block in response.content)
    parsed = None if response.is_error else json.loads(response.content[0].text)
    return parsed, text, response


def test_checks_are_local_and_report_setup_without_exposing_the_key(monkeypatch):
    def refused(*args, **kwargs):
        raise AssertionError("The local validation tool must not open a network connection.")

    key = "nvapi-fixture-rfd4-owner"

    async def check():
        monkeypatch.setattr(socket, "socket", refused)
        monkeypatch.setattr(socket, "create_connection", refused)
        listed = await rfd4.handlers(key)[0](None, None)
        assert [tool.name for tool in listed.tools] == list(NVIDIA_RFD4_PROTEINA_TOOLS)
        for task in rfd4.TASKS:
            request = {"task": task, "input": {"format": "annotated_cif"}}
            if task == "partial_diffusion":
                request["partial"] = {"trajectory_fraction_steps": 0.5}
            result, text, response = await _call({"request": request}, key)
            assert not response.is_error and result["checks"]["level"] == "checked", result["checks"]
            assert result["credential"] == {"variable": NVIDIA_KEY, "state": "configured"}
            assert result["network_requests"] == 0 and list(result["tasks"]) == list(rfd4.TASKS)
            assert result["endpoint"] == {"url": rfd4.ENDPOINT, "method": "POST", "api_version": rfd4.API_VERSION}
            assert key not in text
        rejected = [
            ({"task": "nvapi-" + key, "input": {"format": "annotated_cif"}}, "request.task:"),
            ({"task": "generation"}, "request.input.format:"),
            ({"task": "generation", "input": {"format": "annotated_cif"}, "partial": {}},
             "rejected for every task other than partial_diffusion"),
            ({"task": "partial_diffusion", "input": {"format": "condition_spec"}},
             "required by the partial_diffusion task"),
            ({"task": "generation", "input": {"format": "annotated_cif"}, "sampling": {"num_steps": 0}},
             "request.sampling.num_steps:"),
            ({"task": "generation", "input": {"format": "annotated_cif"}, "sampling": {"num_replicates": True}},
             "request.sampling.num_replicates:"),
            ({"task": "generation", "input": {"format": "annotated_cif"},
              "sampling": {"recycle_strategy": "medium/front_loaded"}}, "request.sampling.recycle_strategy:"),
            ({"task": "generation", "input": {"format": "annotated_cif"},
              "sampling": {"recycle_strategy": "thinking_medium", "recycle_schedule": [[60, 1]]}},
             "cannot be combined"),
            ({"input_path": "design.cif", "recycle_strategy": "medium/front_loaded"}, "request.input_path:"),
            ({"task": "generation", "input": {"format": "annotated_cif"}, "\x1b[31mforged": 1},
             "request.(unnamed):"),
        ]
        for request, message in rejected:
            result, text, response = await _call({"request": request}, key)
            checks = result["checks"]
            assert not response.is_error and checks["level"] == "invalid", checks
            assert any(message in error for error in checks["errors"]), checks
            assert "nvapi-" not in text and "design.cif" not in text and "\x1b" not in text
        result, text, _ = await _call(
            {"endpoint_url": "http://localhost:8000/v1/biology/ipd/rfd4-proteina/generative"}, key
        )
        assert result["endpoint_url"] == {"matches_documented": False}
        assert any(error.startswith("endpoint_url:") for error in result["checks"]["errors"])
        assert key not in text
        result, _, _ = await _call({"endpoint_url": rfd4.ENDPOINT}, key)
        assert result["checks"] == {"level": "checked", "errors": [], "checked": ["endpoint"], "not_checked": []}
        result, text, _ = await _call({}, key)
        assert result["checks"] == {"level": "checked", "errors": [], "checked": [], "not_checked": []}
        assert key not in text
        result, text, _ = await _call({"request": {"task": "generation", "input": {"format": "annotated_cif"}}}, None)
        assert result["credential"]["state"] == "missing" and result["checks"]["level"] == "checked"
        assert key not in text
        result, text, _ = await _call({}, "local-NIM-secret")
        assert result["credential"]["state"] == "unrecognized format" and "local-NIM-secret" not in text
        _, text, response = await _call({"unexpected": 1}, key)
        assert response.is_error and "Invalid arguments" in text and key not in text

    asyncio.run(check())


def test_generate_submits_to_nvidia_saves_mmcif_and_handles_202_and_errors(tmp_path, monkeypatch):
    key = "nvapi-fixture-live-submit"
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    cif_file = workspace / "seed_backbone.cif"
    cif_file.write_text(SAMPLE_MMCIF, encoding="utf-8")
    pdb_file = workspace / "bad.pdb"
    pdb_file.write_text("HEADER    SAMPLE\nATOM      1  N   GLY A   1       0.000   0.000   0.000\n", encoding="utf-8")
    req_file = workspace / "request.json"
    req_file.write_text(json.dumps({
        "task": "generation",
        "input": {"format": "annotated_cif", "example_id": "from_file",
                  "file": {"filename": "backbone.cif", "content": SAMPLE_MMCIF}},
        "sampling": {"recycle_strategy": "thinking_low", "num_replicates": 1},
    }), encoding="utf-8")

    captured = []
    design_payload = {
        "request_id": "req_abc123",
        "task": "generation",
        "duration_ms": 14250,
        "warnings": ["sample warning"],
        "schedule": {"kind": "full", "num_steps": 60, "recycle_strategy": "thinking_medium", "trunk_passes": 185},
        "runtime": {"limits": {"max_tokens": 1024, "max_num_steps": 200, "max_request_bytes": 33554432}},
        "designs": [{
            "design_id": "sample_0",
            "replicate_index": 0,
            "origin": "sample",
            "seed": 42,
            "sequence": "MKTAYIAK",
            "structure": {"format": "mmcif", "filename": "../../escape/sample_0.cif", "content": SAMPLE_MMCIF},
            "metrics": {"design.score": 0.91},
            "diagnostics": {"num_tokens": 8, "all_coordinates_finite": True},
        }],
        "aggregated_metrics": [],
    }
    queue = iter([
        httpx.Response(200, json=design_payload),
        httpx.Response(202, headers={"nvcf-reqid": "nvcf-req-789"}),
        httpx.Response(200, json=design_payload),
        httpx.Response(413, json={"error": {"code": "request_too_large", "message": "num_replicates too high"}}),
        httpx.Response(422, json={"error": {"code": "invalid_input", "message": f"bad key {key}", "details": ["num_steps < 20"]}}),
        httpx.Response(401, text="secret upstream rejection " + key),
    ])

    def respond(request):
        captured.append((request.method, str(request.url), dict(request.headers), request.content))
        return next(queue)

    async def check():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            # 1. Local file_path read + 200 + safe file save (path traversal stripped)
            parsed, text, response = await _call({
                "task": "generation",
                "input": {"format": "annotated_cif", "file": {"file_path": "seed_backbone.cif"}},
                "sampling": {"recycle_strategy": "thinking_medium", "num_replicates": 1},
                "include_runtime_metrics": True,
            }, key, name=NVIDIA_RFD4_PROTEINA_GENERATE_TOOL, transport=client)
            assert not response.is_error and key not in text
            assert captured[0][0] == "POST" and captured[0][1] == rfd4.ENDPOINT
            assert captured[0][2]["authorization"] == f"Bearer {key}"
            assert captured[0][2]["nvcf-poll-seconds"] == "300"
            assert captured[0][2]["x-include-runtime-metrics"] == "true"
            sent_body = json.loads(captured[0][3])
            assert sent_body["input"]["file"] == {"filename": "seed_backbone.cif", "content": SAMPLE_MMCIF}
            assert parsed["design_count"] == 1 and len(parsed["output_paths"]) == 1
            saved_cif = Path(parsed["output_paths"][0])
            assert saved_cif.is_file() and saved_cif.read_text(encoding="utf-8") == SAMPLE_MMCIF
            assert saved_cif.parent == Path(parsed["output_folder"])
            assert saved_cif.name == "sample_0.cif"
            assert Path(parsed["summary_path"]).is_file()
            assert "content" not in parsed["designs"][0]

            # 2. request_file + HTTP 202 async polling -> GET /v1/status/{reqid} -> 200
            parsed, text, response = await _call(
                {"request_file": "request.json"}, key, name=NVIDIA_RFD4_PROTEINA_GENERATE_TOOL, transport=client
            )
            assert not response.is_error and parsed["design_count"] == 1
            assert captured[1][0] == "POST" and captured[1][1] == rfd4.ENDPOINT
            assert captured[2][0] == "GET" and captured[2][1] == f"{rfd4.STATUS_BASE_URL}/nvcf-req-789"
            assert captured[2][2]["authorization"] == f"Bearer {key}"

            # 3. 413 / 422 / 401 sanitized error responses never leak API key
            _, text, response = await _call(
                {"request_file": "request.json"}, key, name=NVIDIA_RFD4_PROTEINA_GENERATE_TOOL, transport=client
            )
            assert response.is_error and "413" in text and "request_too_large" in text and "do not retry blindly" in text
            _, text, response = await _call(
                {"request_file": "request.json"}, key, name=NVIDIA_RFD4_PROTEINA_GENERATE_TOOL, transport=client
            )
            assert response.is_error and "422" in text and "invalid_input" in text and "num_steps < 20" in text
            assert key not in text
            _, text, response = await _call(
                {"request_file": "request.json"}, key, name=NVIDIA_RFD4_PROTEINA_GENERATE_TOOL, transport=client
            )
            assert response.is_error and "rejected the API key" in text and key not in text

            # 4. Local guards block PDB, missing key, and .env before any HTTP call
            count_before = len(captured)
            _, text, response = await _call({
                "task": "generation",
                "input": {"format": "annotated_cif", "file": {"file_path": "bad.pdb"}},
            }, key, name=NVIDIA_RFD4_PROTEINA_GENERATE_TOOL, transport=client)
            assert response.is_error and "mmCIF only" in text
            _, text, response = await _call(
                {"request_file": "../.env"}, key, name=NVIDIA_RFD4_PROTEINA_GENERATE_TOOL, transport=client
            )
            assert response.is_error and "secret files" in text
            _, text, response = await _call(
                {"request_file": "request.json"}, "not-nvapi", name=NVIDIA_RFD4_PROTEINA_GENERATE_TOOL, transport=client
            )
            assert response.is_error and "NVIDIA Build API key" in text
            assert len(captured) == count_before

    asyncio.run(check())


class _SetupUI:
    """Answer the capability dialogs; each credential prompt takes the next scripted answer."""

    def __init__(self, key_choices, entered):
        self.key_choices, self.entered = list(key_choices), list(entered)
        self.messages, self.key_prompts, self.secret_prompts = [], [], []

    def show(self, message):
        self.messages.append(message)

    def ask(self, prompt):
        pytest.fail(f"Unexpected free-text prompt: {prompt}")

    def choose(self, title, choices):
        if title.startswith("Missing standard MCPs"):
            if "1 selected" in title:
                return "Done"
            return next((choice for choice in choices if choice.startswith("nvidia_rfd4_proteina —")),
                        "Next page")
        if title.startswith("nvidia_rfd4_proteina: "):
            self.key_prompts.append(list(choices))
            return self.key_choices.pop(0)
        if title.startswith("nvidia_rfd4_proteina individual tools"):
            if "2 selected" in title:
                return "Done"
            return "Select all"
        if title.startswith(("Approve this connection", "Save and enable")):
            return choices[0]
        pytest.fail(f"Unexpected prompt: {title}")

    def enter(self, name, prompt):
        self.secret_prompts.append((name, prompt))
        return self.entered.pop(0)


def _enter_key_through(ui, monkeypatch):
    monkeypatch.setattr(Wizard, "secret", lambda self, name, prompt: ui.enter(name, prompt))


def _saved_connection(ui):
    """Check what setup saved; call inside the owning profile's scope."""
    saved = read_config()["mcp_servers"]["nvidia_rfd4_proteina"]
    assert saved["env"] == {NVIDIA_KEY: NVIDIA_KEY_REF}
    assert saved["timeout"] == 660
    assert saved["tools"] == {
        "include": sorted(NVIDIA_RFD4_PROTEINA_TOOLS),
        "resources": False,
        "prompts": False,
    }
    assert any("save returned mmCIF structures" in message for message in ui.messages)
    assert "nvapi-fixture" not in str(ui.messages)
    assert b"nvapi-fixture" not in (get_home() / "config.yaml").read_bytes()
    return saved


def _key_seen_by_a_later_session(home, saved):
    """A new session opens its own view of the profile; it must not see a stale or literal value."""
    from hermes_cli.mcp_config import _resolve_mcp_server_config
    with profile_scope(home):
        return _resolve_mcp_server_config(saved)["env"][NVIDIA_KEY]


def test_setup_asks_for_an_nvidia_build_key_when_the_profile_has_none(science_home, monkeypatch):
    from science_layer.inventory_metadata import inventory

    owner = profiles.create("rfd4-no-key")
    monkeypatch.setenv(NVIDIA_KEY, "nvapi-fixture-ambient")
    parent = (science_home / "config.yaml").read_bytes()
    cli = SimpleNamespace(agent=SimpleNamespace(tools=[], system_prompt="Frozen prefix"))
    with profile_scope(owner):
        assert [(row.kind, row.summary) for row in inventory(cli) if row.name == "nvidia_rfd4_proteina"] == [
            ("default MCP", "Setup available")]
        ui = _SetupUI(key_choices=["Enter new profile key", "Enter new profile key"],
                      entered=["not-an-nvidia-key", "nvapi-fixture-entered"])
        _enter_key_through(ui, monkeypatch)
        assert dispatch(cli, "/capabilities setup", ui)
        saved = _saved_connection(ui)
        assert ui.key_prompts == [["Enter new profile key", "Remove service", "Cancel"]] * 2
        assert ui.secret_prompts == [(NVIDIA_KEY, "New nvidia_rfd4_proteina credential")] * 2
        assert any("not an NVIDIA Build key" in message for message in ui.messages)
        saved_env = (owner / ".env").read_bytes()
        assert b'NVIDIA_API_KEY="nvapi-fixture-entered"' in saved_env and b"ambient" not in saved_env
    assert _key_seen_by_a_later_session(owner, saved) == "nvapi-fixture-entered"
    assert (science_home / "config.yaml").read_bytes() == parent
    assert cli.agent.system_prompt == "Frozen prefix"


def test_setup_offers_the_saved_nvidia_key_and_saves_a_replacement(science_home, monkeypatch):
    reuse, replace = profiles.create("rfd4-reuse"), profiles.create("rfd4-replace")
    for home in (reuse, replace):
        with profile_scope(home):
            save_secret(NVIDIA_KEY, "nvapi-fixture-owner")
    original = (reuse / ".env").read_bytes()
    assert (replace / ".env").read_bytes() == original
    cli = SimpleNamespace(agent=SimpleNamespace(tools=[], system_prompt="Frozen prefix"))
    offered = ["Use existing key", "Enter new profile key", "Remove service", "Cancel"]
    with profile_scope(reuse):
        ui = _SetupUI(key_choices=["Use existing key"], entered=[])
        _enter_key_through(ui, monkeypatch)
        assert dispatch(cli, "/capabilities setup", ui)
        saved = _saved_connection(ui)
        assert ui.key_prompts == [offered] and ui.secret_prompts == []
        assert (reuse / ".env").read_bytes() == original
    assert _key_seen_by_a_later_session(reuse, saved) == "nvapi-fixture-owner"
    with profile_scope(replace):
        ui = _SetupUI(key_choices=["Enter new profile key"], entered=["nvapi-fixture-replacement"])
        _enter_key_through(ui, monkeypatch)
        assert dispatch(cli, "/capabilities setup", ui)
        saved = _saved_connection(ui)
        assert ui.key_prompts == [offered]
        replaced = (replace / ".env").read_bytes()
        assert b'NVIDIA_API_KEY="nvapi-fixture-replacement"' in replaced
        assert b"nvapi-fixture-owner" not in replaced
    assert _key_seen_by_a_later_session(replace, saved) == "nvapi-fixture-replacement"


def test_setup_refuses_a_replacement_that_is_not_an_nvidia_build_key(science_home, monkeypatch):
    remove, recover = profiles.create("rfd4-remove"), profiles.create("rfd4-recover")
    for home in (remove, recover):
        with profile_scope(home):
            save_secret(NVIDIA_KEY, "nvapi-fixture-owner")
    original = (remove / ".env").read_bytes()
    assert (recover / ".env").read_bytes() == original
    cli = SimpleNamespace(agent=SimpleNamespace(tools=[], system_prompt="Frozen prefix"))
    with profile_scope(remove):
        ui = _SetupUI(key_choices=["Enter new profile key", "Remove service"], entered=["not-an-nvidia-key"])
        _enter_key_through(ui, monkeypatch)
        assert dispatch(cli, "/capabilities setup", ui)
        assert len(ui.key_prompts) == 2 and all("Use existing key" in choices for choices in ui.key_prompts)
        assert any("not an NVIDIA Build key" in message for message in ui.messages)
        assert any(message.startswith("No connections saved") for message in ui.messages)
        assert "nvidia_rfd4_proteina" not in read_config().get("mcp_servers", {})
        assert (remove / ".env").read_bytes() == original
    with profile_scope(recover):
        ui = _SetupUI(key_choices=["Enter new profile key", "Use existing key"], entered=["not-an-nvidia-key"])
        _enter_key_through(ui, monkeypatch)
        assert dispatch(cli, "/capabilities setup", ui)
        saved = _saved_connection(ui)
        assert (recover / ".env").read_bytes() == original
    assert _key_seen_by_a_later_session(recover, saved) == "nvapi-fixture-owner"
    assert "not-an-nvidia-key" not in str(ui.messages)


def test_documented_record_agrees_with_the_validator():
    record = Path(rfd4.__file__).parent / "skills/boltzmann-tools/references/nvidia-rfd4-proteina-hosted.md"
    text = record.read_text(encoding="utf-8")
    assert re.findall(r"^\| `([a-z_]+)` \|", text, flags=re.MULTILINE) == list(rfd4.TASKS)
    assert rfd4.ENDPOINT in text and rfd4.API_VERSION in text
    assert set(rfd4.DOCUMENTATION.values()) <= set(re.findall(r"https://[^\s)]+", text))
