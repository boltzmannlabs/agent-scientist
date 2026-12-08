"""Default research providers preserve native profile review and tool selection."""

import asyncio
from copy import deepcopy
import json
from types import SimpleNamespace

import httpx
import pytest

from plugins.boltzmann import clinicaltrials_mcp, gprofiler_mcp, profiles, research_provider_defaults, services
from plugins.boltzmann.host import get_home, profile_scope, read_config
from science_layer.inventory_commands import dispatch


def test_enrichment_returns_adjusted_terms_and_keeps_provider_errors_private():
    requests = []

    def reply(request):
        assert str(request.url) == gprofiler_mcp.URL
        payload = json.loads(request.content)
        requests.append(payload)
        if len(requests) == 2:
            return httpx.Response(429, text="private remote error context")
        return httpx.Response(200, json={
            "meta": {"version": "fixture-release", "genes_metadata": {"failed": ["MISSING"], "ambiguous": {}}},
            "result": [
                {"source": "GO:CC", "native": "GO:0005840", "p_value": 0.003, "secret_field": "not requested"},
                {"source": "GO:CC", "native": "GO:0005622", "p_value": 0.02},
            ],
        })

    async def probe():
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as client:
            args = {"genes": ["RPL3", "MISSING"], "background": ["RPL3", "MISSING", "RPL4"],
                    "sources": ["GO:CC"], "limit": 1}
            output = await gprofiler_mcp.enrich(client, args)
            assert requests[0]["domain_scope"] == "custom" and requests[0]["organism"] == "hsapiens"
            assert requests[0]["background"] == args["background"]
            assert output["adjustment_method"] == "g:SCS" and output["data_version"] == "fixture-release"
            assert output["unmapped_genes"] == ["MISSING"]
            assert output["total_terms"] == 2
            assert output["terms"] == [{"source": "GO:CC", "native": "GO:0005840", "p_value": 0.003}]
            with pytest.raises(gprofiler_mcp.ValidationError):
                await gprofiler_mcp.enrich(client, {**args, "organism": "unsupported"})
            with pytest.raises(gprofiler_mcp.ProviderError, match="rate limit") as error:
                await gprofiler_mcp.enrich(client, args)
            assert "private remote error" not in str(error.value)
    asyncio.run(probe())


def test_clinical_trials_lookup_uses_bounded_public_reads_and_reports_errors():
    requests = []
    study = {"protocolSection": {"identificationModule": {"nctId": "NCT00000102", "briefTitle": "Study title"}}}

    def reply(request):
        requests.append(request)
        assert request.method == "GET" and request.url.host == "clinicaltrials.gov"
        if request.url.path.endswith("/NCT11111111"):
            return httpx.Response(429, text="private response body")
        if request.url.path.endswith("/NCT00000102"):
            assert "EligibilityCriteria" in request.url.params["fields"]
            return httpx.Response(200, json=study)
        assert request.url.path == "/api/v2/studies"
        assert request.url.params["filter.overallStatus"] == "RECRUITING"
        assert request.url.params["filter.advanced"] == "AREA[Phase]PHASE3"
        assert request.url.params["query.cond"] == "osteoarthritis"
        assert request.url.params["pageSize"] == "1"
        assert request.url.params["pageToken"] == "from-provider"
        return httpx.Response(200, json={"studies": [study], "totalCount": 2, "nextPageToken": "next"})

    async def probe():
        async with httpx.AsyncClient(transport=httpx.MockTransport(reply)) as http:
            expected = {"nct_id": "NCT00000102", "url": "https://clinicaltrials.gov/study/NCT00000102",
                        "protocol": study["protocolSection"]}
            result = await clinicaltrials_mcp.lookup(http, clinicaltrials_mcp.SEARCH, {
                "condition": "osteoarthritis", "status": "RECRUITING", "phase": "PHASE3",
                "limit": 1, "page_token": "from-provider",
            })
            assert result == {"provider": "ClinicalTrials.gov", "studies": [expected],
                              "total_count": 2, "next_page_token": "next"}
            result = await clinicaltrials_mcp.lookup(http, clinicaltrials_mcp.GET, {"nct_id": "NCT00000102"})
            assert result == {"provider": "ClinicalTrials.gov", "study": expected}
            with pytest.raises(clinicaltrials_mcp.ValidationError):
                await clinicaltrials_mcp.lookup(http, clinicaltrials_mcp.GET, {"nct_id": "../studies"})
            with pytest.raises(clinicaltrials_mcp.ProviderError, match="rate limit") as error:
                await clinicaltrials_mcp.lookup(http, clinicaltrials_mcp.GET, {"nct_id": "NCT11111111"})
            assert "private response body" not in str(error.value)
            assert len(requests) == 3

    asyncio.run(probe())


@pytest.mark.parametrize("names", [
    ("gprofiler", "openalex"), ("clinicaltrials", "opentargets"), ("corollary", "huggingface", "biomcp"),
    ("biomcp",),
])
def test_defaults_save_only_reviewed_tools_in_the_active_profile(science_home, monkeypatch, names):
    import pm
    from hermes_cli import mcp_config
    from tools import mcp_oauth
    from science_layer.inventory_metadata import inventory

    owner, sibling = profiles.create("research-owner"), profiles.create("research-other")
    parent_before = (science_home / "config.yaml").read_bytes()
    sibling_before = (sibling / "config.yaml").read_bytes()
    messages, probes = [], []
    chosen = {
        "gprofiler": research_provider_defaults.GPROFILER_TOOL, "openalex": "get_work",
        "clinicaltrials": "get_study", "opentargets": "search_entities",
        "corollary": "search_scientific_ai", "huggingface": "hub_repo_details", "biomcp": "gene_cspec",
    }
    installs = []
    tool_path = science_home / "environments" / research_provider_defaults.BIOMCP_ENV / "venv/bin/biomcp"

    def ensure_python_tool(name, requirements, executable, *, root, explicit, timeout):
        assert get_home() == owner
        assert name == research_provider_defaults.BIOMCP_ENV and executable == "biomcp"
        assert requirements == [f"biomcp-cli=={research_provider_defaults.BIOMCP_VERSION}"]
        assert explicit and root == science_home / "environments" / name
        installs.append(name)
        return tool_path

    monkeypatch.setattr(pm, "ensure_python_tool", ensure_python_tool)

    def probe(name, raw, **kwargs):
        assert get_home() == owner
        if name == "openalex":
            assert raw["auth"] == "oauth" and kwargs["connect_timeout"] > 30
            assert mcp_oauth._oauth_interactive_forced.get()
        elif name == "clinicaltrials":
            assert raw["args"] == research_provider_defaults.local_launch(name)["args"]
        elif name == "opentargets":
            assert raw["url"] == research_provider_defaults.OPEN_TARGETS_URL and "auth" not in raw
        elif name in {"corollary", "huggingface"}:
            assert raw["url"] == research_provider_defaults.DEFAULTS[name]["url"]
            assert "auth" not in raw and "headers" not in raw
        elif name == "biomcp":
            assert raw["command"] == str(tool_path) and raw["args"] == ["serve"]
        probes.append(name)
        return [(chosen[name], "Controlled operation"), ("fixture_account_write", "Unreviewed write operation"),
                ("biomcp", "Unreviewed command runner"), ("hf_fs", "Unreviewed file operations")]

    monkeypatch.setattr(mcp_config, "_probe_single_server", probe)
    cli = SimpleNamespace(agent=SimpleNamespace(tools=[], system_prompt="Frozen prefix"))
    prior_agent = deepcopy(cli.agent)

    class UI:
        def show(self, message):
            messages.append(message)

        def ask(self, prompt):
            pytest.fail(f"Unexpected prompt: {prompt}")

        def choose(self, title, choices):
            if "· All" in title:
                return next(c for c in choices if c.startswith("biomcp [default MCP]"))
            if title.startswith("biomcp · default MCP"):
                assert "Set up missing defaults" not in choices
                return "Set up connection"
            if title.startswith("Missing standard MCPs"):
                assert len(names) > 1, "Setting up one selected connection must bypass batch selection."
                for index, name in enumerate(names):
                    if f"{index} selected" in title:
                        return next((c for c in choices if c.startswith(name + " —")), "Next page")
                return "Done"
            if any(title.startswith(name + " individual tools") for name in names):
                assert not any(c.startswith(("fixture_account_write —", "biomcp —", "hf_fs —")) for c in choices)
                if "1 selected" in title:
                    return "Done"
                tool = chosen[title.split()[0]]
                return next(c for c in choices if c.startswith(tool+" —"))
            if title.startswith(("Approve", "Save and enable")):
                return choices[0]
            pytest.fail(f"Unexpected selection: {title}")

    with profile_scope(owner):
        rows = inventory(cli)
        assert set(names) <= {row.name for row in rows if row.kind == "default MCP"}
        assert not read_config().get("mcp_servers")
        command = "/capabilities search biomcp" if len(names) == 1 else "/capabilities setup"
        assert dispatch(cli, command, UI())
        saved = read_config()["mcp_servers"]
        assert set(saved) == set(names), messages
        for name in names:
            assert saved[name]["tools"] == {"include": [chosen[name]], "resources": False, "prompts": False}
        assert cli._sci_deferred_mcp == set(names)
        assert cli.agent == prior_agent and not cli._sci_inventory_open
        assert probes == list(names), messages
    assert (science_home / "config.yaml").read_bytes() == parent_before
    assert (sibling / "config.yaml").read_bytes() == sibling_before
    assert installs == ([research_provider_defaults.BIOMCP_ENV] if "biomcp" in names else [])


def test_bundled_clinical_trials_stdio_discovers_only_read_only_operations(science_home):
    found = services.discover("clinicaltrials", approve_network=True, approve_local_execution=True)
    assert {item["name"] for item in found["tools"]} == set(research_provider_defaults.CLINICAL_TRIAL_TOOLS)
    reviewed = services.reviewed_mcp("clinicaltrials", found["token"], ["get_study"])
    assert reviewed["tools"]["include"] == ["get_study"]
    assert "clinicaltrials" not in read_config().get("mcp_servers", {})
