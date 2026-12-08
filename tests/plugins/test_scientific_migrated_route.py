"""The pinned route package adapts through native admission and preserves exact receipts."""

import json
import shutil
import sys

import pytest

from plugins.boltzmann.host import prototype_root
from plugins.boltzmann.specialists.extensions import capability_scope
from science_layer.retrosynthesis_package import (
    apply_overlay,
    verify_overlay,
    KEY,
    REVISION,
    SOURCE,
)
from science_layer.subagent_package_catalog import CATALOG


def adapted(home):
    cache = (
        (prototype_root() / "distribution").resolve().parent
        / "cache/subagent-support"
        / REVISION
    )
    assert cache.is_dir(), (
        "Run distribution/scripts/prepare_subagent_checks.py before acceptance checks."
    )
    target = home / "plugins" / KEY
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(cache, target, ignore=shutil.ignore_patterns("__pycache__"))
    dep = json.loads((CATALOG / "route-proposer/manifest.yaml").read_text())[
        "dependencies"
    ][0]
    import hermes_yaml

    manifest = hermes_yaml.safe_load((target / "plugin.yaml").read_text())
    apply_overlay(manifest, target, dep)
    verify_overlay(target)
    return target, dep


def test_owner_activation_uses_reviewed_native_publication_and_rolls_back(
    science_home, monkeypatch
):
    from pm.plugin_inputs import StagedUpdate, Selection
    from hermes_cli.config import atomic_config_replace, read_user_config_raw
    from utils import atomic_json_write
    import pm, pm.client
    from types import SimpleNamespace
    from science_layer.subagent_package_owner_workflow import activate, available
    from science_layer.retrosynthesis_package import configure_private

    owner = science_home
    private = owner / "subagent-data/reviewed"
    private.mkdir(parents=True)
    source, dep = adapted(private)
    metadata = {"pinned": True, "revision": REVISION, "source": SOURCE}
    atomic_json_write(
        private / "plugins/.install-metadata.json", {KEY: metadata}, mode=0o600
    )
    with capability_scope(private):
        configure_private(private, sys.executable)
    original = {
        "plugins": {
            "enabled": ["boltzmann"],
            "entries": {"other": {"settings": {"keep": "unchanged"}}},
        },
        "platform_toolsets": {"cli": ["file", "science_specialists"]},
        "unrelated": {"keep": "UNCHANGED"},
    }
    atomic_config_replace(owner / "config.yaml", original)
    published = []

    def sync(*args, plugins=None, **kwargs):
        # Controlled dependency-worker boundary; real native publication and CAS remain in use.
        from pm.publication import StagedPlugin, PluginSelection
        from hermes_cli.runtime_state import finish_publication

        if isinstance(plugins, (StagedUpdate, Selection)):
            change = (
                StagedPlugin if isinstance(plugins, StagedUpdate) else PluginSelection
            )(dict(plugins.data))
            project = owner / "test-runtime"
            project.mkdir(exist_ok=True)
            change.publish(project)
            finish_publication(project)
            published.append(type(plugins).__name__)

    monkeypatch.setattr(pm, "sync_venv", sync)
    monkeypatch.setattr(pm.client, "sync_venv", sync)
    item = SimpleNamespace(name="my-route-proposer")
    with pytest.raises(RuntimeError, match="publication fixture"):
        with activate(owner, private, item, dep):
            assert available(owner, item.name)
            raise RuntimeError("publication fixture")
    assert read_user_config_raw(owner / "config.yaml") == original
    assert not (owner / "plugins" / KEY).exists()
    with activate(owner, private, item, dep):
        assert available(owner, item.name)
    config = read_user_config_raw(owner / "config.yaml")
    assert (
        config["unrelated"] == original["unrelated"]
        and config["plugins"]["entries"]["other"]
        == original["plugins"]["entries"]["other"]
    )
    entry = config["plugins"]["entries"][KEY]
    assert entry["settings"]["workflow_specialist_name"] == item.name
    assert "capability_consent" in entry or "granted_capabilities" in entry
    assert (
        "file" in config["platform_toolsets"]["cli"]
        and KEY in config["platform_toolsets"]["cli"]
    )
    assert published.count("StagedUpdate") == 2
    # An independently configured owner cannot be silently overwritten.
    entry["settings"]["workflow_specialist_name"] = "another-role"
    atomic_config_replace(owner / "config.yaml", config)
    with pytest.raises(ValueError, match="preserved"):
        available(owner, item.name)
    (source / "retro_specialists/owner_workflow.py").write_text("changed")
    with pytest.raises(ValueError, match="changed"):
        verify_overlay(source)


def test_adapter_runs_original_parallel_and_receipt_contracts_offline(
    science_home, monkeypatch
):
    target, dep = adapted(science_home / "fixture")
    monkeypatch.syspath_prepend(str(target))
    from retro_specialists.native_pipeline import _authoritative_result

    goal = "exact reviewed task"
    record = {
        "run_id": "fixture-run",
        "goal": "[SCI specialist " + "a" * 32 + "] " + goal,
        "model": "codex",
        "provider": "boltzmann_models",
        "specialist": "renamed",
    }
    result = _authoritative_result(
        {"run_id": "fixture-run", "summary": "EXACT"}, [record], goal, "renamed"
    )
    assert result["model"] == "codex" and result["provider"] == "boltzmann_models"
    with pytest.raises(ValueError):
        _authoritative_result({"run_id": "other"}, [record], goal, "renamed")
    import unittest, importlib, tests

    monkeypatch.setattr(tests, "__path__", [str(target / "tests"), *tests.__path__])
    suite = unittest.TestSuite()
    # Original software fixtures execute afresh with controlled science/model functions.
    for name in (
        "test_pipeline",
        "test_proposal_window",
        "test_compact_handoff",
        "test_science_startup_recovery",
        "test_task_binding",
        "test_science_pipeline_adapter",
    ):
        module = importlib.import_module("tests." + name)
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
    import io

    stream = io.StringIO()
    outcome = unittest.TextTestRunner(stream=stream).run(suite)
    assert outcome.wasSuccessful(), stream.getvalue()
    assert outcome.testsRun > 0
