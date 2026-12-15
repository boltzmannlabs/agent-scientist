"""Promoted packages retain provenance and install through the native team path."""

import importlib.util
import json
import sys

import hermes_yaml as yaml

from plugins.boltzmann.host import profile_scope, prototype_root, update_config
from plugins.boltzmann.specialists import store
from science_layer.subagent_package_catalog import catalog
from science_layer.subagent_package_graph import resolve_graph, installed_problem
from science_layer.subagent_package_catalog import install
from science_layer.subagent_package_view import entrypoints


class UI:
    def __init__(self, defer=False):
        self.defer = defer

    def show(self, text):
        pass

    def choose(self, text, choices):
        return "Defer setup" if self.defer and "Defer setup" in choices else choices[0]

    def ask(self, text, **kwargs):
        return sys.executable


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(value)
    finally:
        sys.dont_write_bytecode = previous
    return value


def test_promoted_resources_preserve_identity_and_native_install_is_scoped(
    science_home, monkeypatch
):
    from tools.registry import registry, invalidate_check_fn_cache
    from model_tools import discover_builtin_tools
    from science_layer.subagent_package_catalog import CATALOG

    lock = json.loads(
        (
            prototype_root() / "distribution/distribution/package-sources.lock.json"
        ).read_text()
    )
    rows = catalog()
    assert set(rows) == set(lock["packages"])
    for key, row in rows.items():
        original = yaml.safe_load(lock["packages"][key]["upstream_manifest"])
        # A package its contributor updated fails here until its entry is recorded again;
        # `python distribution/scripts/record_package_source.py --check` names it and the command.
        assert all(
            row["manifest"][field] == original[field]
            for field in ("id", "version", "authors", "license", "output")
        ), f"{key}: its recorded source differs from the released package"
        root = CATALOG / key
        assert all(
            (root / name).is_file() for name in lock["packages"][key]["upstream_files"]
        )
        assert (root / "LICENSE").is_file()
        assert row["manifest"]["automatic"]
    internal = {
        child["package"]
        for row in rows.values()
        for child in row["manifest"].get("children", [])
    }
    assert set(entrypoints(rows)) == set(rows) - internal
    assert {"rna-agent", "antibody-specialist"} <= set(entrypoints(rows))
    assert "qa-team" not in rows
    discover_builtin_tools()
    for name in ("web_search", "web_extract"):
        monkeypatch.setattr(registry.get_entry(name), "check_fn", lambda: True)
    invalidate_check_fn_cache()
    revisions = {}
    for label in ("a", "b", "a"):
        home = science_home / label
        home.mkdir(exist_ok=True)
        with profile_scope(home):
            update_config(
                lambda cfg: cfg.update(
                    platform_toolsets={
                        "cli": [
                            "file",
                            "skills",
                            "web",
                            "terminal",
                            "code_execution",
                            "science_specialists",
                        ]
                    },
                    plugins={"enabled": ["boltzmann"]},
                    delegation={"max_spawn_depth": 4, "orchestrator_enabled": True},
                )
            )
            if label in revisions:
                assert {
                    name: item.revision for name, item in store.inventory()[0].items()
                } == revisions[label]
                continue
            for key in (
                "enzyme-method",
                "enzyme-recovery",
                "enzyme-evaluator",
                "postrun-workflow-reviewer",
                "antibody-specialist",
            ):
                item = install(key, home, None, UI())
                assert item.enabled and installed_problem(item) is None, (
                    item.package_info
                )
            nodes = store.inventory()[0]
            installed_ids = {item.package_info["id"] for item in nodes.values()}
            assert set(resolve_graph(rows, ["antibody-specialist"])) <= installed_ids
            assert all("boltzmann_submit" not in item.tools for item in nodes.values())
            assert all(
                item.tools == ("read_file",)
                for item in nodes.values()
                if item.package_info["id"].startswith("enzyme-")
            )
            # Optional software remains optional: planning works without claiming an interpreter binding.
            rna = install(
                "rna-agent",
                home,
                None,
                UI(defer=True),
            )
            assert rna.enabled and installed_problem(rna) is None
            assert "python_core" not in rna.package_info["resolved"]
            assert set(resolve_graph(rows, ["rna-agent"])) <= {
                item.package_info["id"] for item in store.inventory()[0].values()
            }
            assert all(item.automatic for item in store.inventory()[0].values())
            revisions[label] = {
                name: item.revision for name, item in store.inventory()[0].items()
            }
    assert revisions["a"] != revisions["b"]


def test_rna_owning_home_and_reviewer_approved_schema_survive_port(
    science_home, monkeypatch
):
    from science_layer.subagent_package_catalog import CATALOG

    plan = module(
        CATALOG / "rna-agent/scripts/dependency_plan.py", "migration_rna_dependencies"
    )
    for label in ("a", "b", "a"):
        home = science_home / label
        (home / "subagents").mkdir(parents=True, exist_ok=True)
        (home / "subagents/renamed.json").write_text(
            json.dumps(
                {
                    "package_info": {
                        "id": "rna-model-execution",
                        "resolved": {"python_core": {"path": "/fixture/" + label}},
                    }
                }
            )
        )
        monkeypatch.setenv("HERMES_HOME", str(home / "subagent-data/private"))
        monkeypatch.setenv("SCI_HOME", str(science_home / "foreign-old-home"))
        assert plan.bound_programs(
            "rna-model-execution", {"rna-model-execution": "renamed"}
        ) == {"python_core": "/fixture/" + label}
    monkeypatch.syspath_prepend(str(CATALOG / "postrun-workflow-reviewer"))
    gate = module(
        CATALOG / "postrun-workflow-reviewer/workflow_gate.py",
        "migration_workflow_gate",
    )
    packet = CATALOG / "postrun-workflow-reviewer/tests/replacement/packet.json"
    manifest, parents, options = gate.prepare(packet, gate.sha(packet))
    schema = gate.decision_schema(manifest, options)
    result = gate.screen(
        gate.load(packet.parent / "expected.json"), schema, options, parents
    )
    assert result["execution_authorized"] is False and result["rerun_stages"] == [
        "transform",
        "audit",
    ]
    import pytest

    with pytest.raises(ValueError):
        gate.prepare(packet, "0" * 64)
