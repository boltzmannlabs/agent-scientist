"""Verify the ToolUniverse MCP boundary and native profile selection."""

import asyncio
import json
import sys

import pytest

from plugins.boltzmann import services, tooluniverse_research
from plugins.boltzmann.host import profile_scope, update_config
from plugins.boltzmann.tooluniverse_research_server import ResearchTools


APPROVED = "PubMed_search_articles"
UNREVIEWED = "fixture_unreviewed_operation"


def test_research_tools_publish_reviewed_schema_and_reject_unreviewed_calls():
    class Backend:
        def return_all_loaded_tools(self, copy_tools=False):
            return [
                {
                    "name": name,
                    "description": "A controlled public lookup.",
                    "parameter": {
                        "type": "object",
                        "properties": {"query": {"type": "string"}},
                        "required": ["query"],
                    },
                }
                for name in (APPROVED, UNREVIEWED)
            ]

        def run_one_function(self, call):
            assert call["name"] == APPROVED
            return {"query": call["arguments"]["query"], "title": "Controlled article"}

    async def probe():
        tools = ResearchTools(Backend())
        (tool,) = await tools.list_tools()
        schema = tool.model_dump(by_alias=True)
        assert schema["name"] == APPROVED and schema["annotations"]["readOnlyHint"]
        assert schema["inputSchema"]["required"] == ["query"]
        with pytest.raises(ValueError, match="unavailable"):
            await tools.call_tool(UNREVIEWED, {"query": "fixture"})
        with pytest.raises(ValueError, match="validation"):
            await tools.call_tool(APPROVED, {"query": 123})
        result = await tools.call_tool(APPROVED, {"query": "clinical research"})
        assert not result.model_dump(by_alias=True)["isError"]
        assert json.loads(result.content[0].text) == {
            "query": "clinical research", "title": "Controlled article",
        }

    asyncio.run(probe())


def test_reconnect_reviews_legacy_tools_in_owning_profile_only(science_home, monkeypatch):
    import pm
    from hermes_cli import mcp_config
    from plugins.boltzmann import profiles

    owner = profiles.create("legacy-research")
    other = profiles.create("custom-research")
    managed_python = science_home / "environments" / "science-tooluniverse" / "venv" / "bin" / "python"
    legacy = {"command": str(managed_python.with_name("tooluniverse")), "tools": {"include": ["execute_tool"]}}
    custom = {"command": sys.executable, "args": ["custom.py"], "tools": {"include": [UNREVIEWED]}}
    for home, config in ((owner, legacy), (other, custom)):
        with profile_scope(home):
            update_config(lambda current: current.update(mcp_servers={"tooluniverse": config}))

    installs = []
    def install(name, requirements, *, explicit, timeout):
        assert explicit and requirements == [f"tooluniverse=={tooluniverse_research.VERSION}"]
        installs.append(name)
        return managed_python

    monkeypatch.setattr(pm, "ensure_environment", install)
    monkeypatch.setattr(
        mcp_config, "_probe_single_server",
        lambda name, config: [(APPROVED, "Public literature"), (UNREVIEWED, "Custom operation")],
    )
    approved = {"approve_network": True, "approve_local_execution": True}
    with profile_scope(owner):
        found = services.discover("tooluniverse", **approved)
        assert [tool["name"] for tool in found["tools"]] == [APPROVED]
        with pytest.raises(ValueError, match="explicit"):
            services.reviewed_mcp("tooluniverse", found["token"], [UNREVIEWED])

    with profile_scope(other):
        with pytest.raises(ValueError, match="another profile"):
            services.reviewed_mcp("tooluniverse", found["token"], [APPROVED])
        prepared = services.prepare_mcp("tooluniverse", custom, **approved)
        assert prepared == {**custom, "enabled": True}

    with profile_scope(owner):
        saved = services.reviewed_mcp("tooluniverse", found["token"], [APPROVED])
        assert saved["command"] == str(managed_python)
        assert saved["tools"]["include"] == [APPROVED]
        assert tooluniverse_research.is_reviewed_config(saved)
        assert services.catalog()["mcp:tooluniverse"]["config"] == legacy
    assert installs == ["science-tooluniverse"]


def test_managed_reconnect_offers_tissue_lookup_without_changing_saved_permissions(science_home, monkeypatch):
    from hermes_cli import mcp_config

    tissue_lookup = "GTEx_get_median_gene_expression"
    py_exe = science_home / "environments" / "science-tooluniverse" / "venv" / "bin" / "python"
    py_exe.parent.mkdir(parents=True, exist_ok=True)
    py_exe.write_text("fixture-python", encoding="utf-8")
    managed = {
        "command": str(py_exe),
        "args": tooluniverse_research.launch_args(),
        "enabled": True,
        "tools": {"include": [APPROVED]},
    }
    update_config(lambda cfg: cfg.update(mcp_servers={"tooluniverse": managed}))
    monkeypatch.setattr(
        mcp_config, "_probe_single_server",
        lambda name, config: [(APPROVED, "Public literature"), (tissue_lookup, "Median tissue expression")],
    )
    discovery = services.discover("tooluniverse", approve_network=True, approve_local_execution=True)
    assert {row["name"] for row in discovery["tools"]} == {APPROVED, tissue_lookup}
    reviewed = services.reviewed_mcp("tooluniverse", discovery["token"], [APPROVED, tissue_lookup])
    assert reviewed["tools"]["include"] == sorted([APPROVED, tissue_lookup])
    assert services.catalog()["mcp:tooluniverse"]["config"] == managed


def test_prepare_mcp_rebuilds_stale_managed_venv_after_release_upgrade(tmp_path, monkeypatch):
    import sys
    import types
    from plugins.boltzmann import services, tooluniverse_research

    # Simulate a previously configured tooluniverse venv whose pyvenv.cfg home points to a deleted release.
    stale_venv = tmp_path / "environments" / "science-tooluniverse" / "gen-old" / "venv"
    stale_exe = stale_venv / "Scripts" / "python.exe"
    stale_exe.parent.mkdir(parents=True)
    stale_exe.write_text("stale-shim", encoding="utf-8")
    (stale_venv / "pyvenv.cfg").write_text(
        f"home = {tmp_path / 'deleted-release' / 'python'}\n",
        encoding="utf-8",
    )

    rebuilt_exe = tmp_path / "environments" / "science-tooluniverse" / "gen-new" / "venv" / "Scripts" / "python.exe"
    calls = []
    fake_pm = types.ModuleType("pm")

    def fake_ensure_environment(name, packages, **kwargs):
        calls.append((name, packages))
        return rebuilt_exe

    fake_pm.ensure_environment = fake_ensure_environment
    monkeypatch.setitem(sys.modules, "pm", fake_pm)

    prepared = services.prepare_mcp(
        "tooluniverse",
        {"command": str(stale_exe), "args": tooluniverse_research.launch_args(), "enabled": True},
        approve_network=True,
        approve_local_execution=True,
    )
    assert calls == [("science-tooluniverse", [f"tooluniverse=={tooluniverse_research.VERSION}"])]
    assert not stale_venv.exists()
    assert prepared["command"] == str(rebuilt_exe)
    assert prepared["args"] == tooluniverse_research.launch_args()
