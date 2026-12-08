"""NVIDIA reranking preserves citation identity and uses the owning profile's existing key."""

import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest

from plugins.boltzmann import nvidia_literature_mcp as nvidia, profiles
from plugins.boltzmann.host import profile_scope, read_config, save_secret
from plugins.boltzmann.research_provider_defaults import NVIDIA_KEY, NVIDIA_KEY_REF, NVIDIA_LITERATURE_TOOL
from science_layer.inventory_commands import dispatch
from science_layer.wizards import Wizard


def test_reranking_returns_original_citations_and_validates_provider_response():
    papers = [
        {"id": "pubmed:1", "title": "Public title one", "abstract": "Public abstract one", "pmid": "1"},
        {"id": "works/W2", "title": "Public title two", "doi": "10.0000/example", "url": "https://doi.org/10.0000/example"},
    ]
    responses = iter([
        httpx.Response(200, json={"rankings": [{"index": 0, "logit": -2}, {"index": 1, "logit": 3.5}]}),
        httpx.Response(200, json={"rankings": [{"index": 0, "logit": 0}, {"index": 0, "logit": 1}]}),
        httpx.Response(429, text="private response context"),
    ])
    requests = []

    def respond(request):
        requests.append(request)
        assert str(request.url) == nvidia.URL and request.method == "POST"
        assert request.headers["Authorization"] == "Bearer nvapi-fixture-research"
        assert json.loads(request.content) == {
            "model": nvidia.MODEL,
            "query": {"text": "public question"},
            "passages": [{"text": "Public title one\n\nPublic abstract one"}, {"text": "Public title two"}],
        }
        return next(responses)

    async def check():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            args = {"query": "public question", "papers": papers}
            result = await nvidia.rerank(client, "nvapi-fixture-research", args)
            assert result["ranked_papers"] == [
                {"rank": 1, "relevance_logit": 3.5, "paper": papers[1]},
                {"rank": 2, "relevance_logit": -2,
                 "paper": {key: value for key, value in papers[0].items() if key != "abstract"}},
            ]
            with pytest.raises(nvidia.RerankError, match="matched"):
                await nvidia.rerank(client, "nvapi-fixture-research", args)
            with pytest.raises(nvidia.RerankError, match="rate limit") as error:
                await nvidia.rerank(client, "nvapi-fixture-research", args)
            assert "private response context" not in str(error.value)
            with pytest.raises(nvidia.RerankError, match="NVIDIA Build API key"):
                await nvidia.rerank(client, "local-NIM-secret", args)
            with pytest.raises(nvidia.RerankError, match="distinct"):
                await nvidia.rerank(client, "nvapi-fixture-research", {**args, "papers": [papers[0]] * 2})
            assert len(requests) == 3

    asyncio.run(check())


class _SetupUI:
    """Answer the capability dialogs; each key prompt takes the next scripted answer."""

    def __init__(self, key_choices, entered):
        self.key_choices, self.entered = list(key_choices), list(entered)
        self.messages, self.key_prompts, self.secret_prompts = [], [], []

    def show(self, message):
        self.messages.append(message)

    def ask(self, prompt):
        pytest.fail(f"Unexpected free-text prompt: {prompt}")

    def choose(self, title, choices):
        if title.startswith("nvidia_literature: "):
            self.key_prompts.append(list(choices))
            return self.key_choices.pop(0)
        if title.startswith("Missing standard MCPs"):
            if "1 selected" in title:
                return "Done"
            return next((choice for choice in choices if choice.startswith("nvidia_literature —")), "Next page")
        if title.startswith("nvidia_literature individual tools"):
            if "1 selected" in title:
                return "Done"
            return next(choice for choice in choices if choice.startswith(NVIDIA_LITERATURE_TOOL + " —"))
        if title.startswith(("Approve this connection", "Save and enable")):
            return choices[0]
        pytest.fail(f"Unexpected prompt: {title}")

    def enter(self, name, prompt):
        self.secret_prompts.append((name, prompt))
        return self.entered.pop(0)


def test_nvidia_literature_setup_asks_for_the_profile_key_without_copying_or_running_inference(science_home, monkeypatch):
    from hermes_cli.mcp_config import _resolve_mcp_server_config

    a, b = profiles.create("literature-a"), profiles.create("literature-b")
    # A key in the process environment belongs to no profile and is never offered or used.
    monkeypatch.setenv(NVIDIA_KEY, "nvapi-fixture-ambient")
    with profile_scope(a):
        save_secret(NVIDIA_KEY, "nvapi-fixture-owner")
    parent = (science_home / "config.yaml").read_bytes()
    owner_env = (a / ".env").read_bytes()
    cli = SimpleNamespace(agent=SimpleNamespace(tools=[], system_prompt="Frozen prefix"))

    def run(ui):
        monkeypatch.setattr(Wizard, "secret", lambda self, name, prompt: ui.enter(name, prompt))
        assert dispatch(cli, "/capabilities setup", ui)
        saved = read_config()["mcp_servers"]["nvidia_literature"]
        assert saved["env"] == {NVIDIA_KEY: NVIDIA_KEY_REF}
        assert saved["tools"]["include"] == [NVIDIA_LITERATURE_TOOL]
        assert "nvapi-fixture" not in str(ui.messages)
        return saved

    with profile_scope(a):
        ui = _SetupUI(["Use existing key"], [])
        saved = run(ui)
        assert ui.key_prompts == [["Use existing key", "Enter new profile key", "Remove service", "Cancel"]]
        assert ui.secret_prompts == []
    # Later sessions read each profile's own saved key; nothing is copied between profiles.
    with profile_scope(a):
        assert _resolve_mcp_server_config(saved)["env"][NVIDIA_KEY] == "nvapi-fixture-owner"
    with profile_scope(b):
        ui = _SetupUI(["Enter new profile key"], ["nvapi-fixture-second"])
        saved = run(ui)
        assert ui.key_prompts == [["Enter new profile key", "Remove service", "Cancel"]]
        assert ui.secret_prompts == [(NVIDIA_KEY, "New nvidia_literature credential")]
        assert b'NVIDIA_API_KEY="nvapi-fixture-second"' in (b / ".env").read_bytes()
    with profile_scope(b):
        assert _resolve_mcp_server_config(saved)["env"][NVIDIA_KEY] == "nvapi-fixture-second"
    assert (a / ".env").read_bytes() == owner_env
    assert (science_home / "config.yaml").read_bytes() == parent
    assert cli.agent.system_prompt == "Frozen prefix"


def test_nvidia_literature_setup_refuses_a_key_that_is_not_an_nvidia_build_key(science_home, monkeypatch):
    owner = profiles.create("literature-refused")
    with profile_scope(owner):
        save_secret(NVIDIA_KEY, "nvapi-fixture-owner")
    original = (owner / ".env").read_bytes()
    cli = SimpleNamespace(agent=SimpleNamespace(tools=[], system_prompt="Frozen prefix"))
    with profile_scope(owner):
        ui = _SetupUI(["Enter new profile key", "Remove service"], ["not-an-nvidia-key"])
        monkeypatch.setattr(Wizard, "secret", lambda self, name, prompt: ui.enter(name, prompt))
        assert dispatch(cli, "/capabilities setup", ui)
        assert len(ui.key_prompts) == 2 and all("Use existing key" in choices for choices in ui.key_prompts)
        assert any("not an NVIDIA Build key" in message for message in ui.messages)
        assert "nvidia_literature" not in read_config().get("mcp_servers", {})
        assert (owner / ".env").read_bytes() == original
        assert "not-an-nvidia-key" not in str(ui.messages)
