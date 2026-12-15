"""The pinned route package adapts through native admission and keeps its own contracts offline.

The specialist is the entry point: its plugin is prepared in the specialist's private home whatever
the manifest declares for hosts that give Main a workflow, the adapter keeps the science libraries in
the isolated backend, and the package's own contracts still hold on the adapted source."""

import importlib
import io
import json
import shutil
import unittest

import pytest

from plugins.boltzmann.host import prototype_root
from science_layer import retrosynthesis_package as adapter
from science_layer.retrosynthesis_package import KEY, REVISION, apply_overlay, verify_overlay
from science_layer.subagent_package_catalog import CATALOG
from science_layer.subagent_package_integrations import preparation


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


def test_the_packages_plugin_is_prepared_whatever_the_manifest_declares():
    dep = json.loads((CATALOG / "route-proposer/manifest.yaml").read_text())["dependencies"][0]
    # The manifest's key for hosts that give Main a workflow plays no part in the preparation.
    assert preparation(dep) is adapter
    assert preparation({key: value for key, value in dep.items() if key != "owner_workflow"}) is adapter
    assert preparation({**dep, "owner_workflow": False}) is adapter
    # Another plugin is installed without host preparation; the reviewed one only at its revision.
    assert preparation({**dep, "source": "https://example.test/another-plugin"}) is None
    assert preparation({**dep, "id": "another-dependency"}) is None
    with pytest.raises(ValueError, match="reviewed"):
        preparation({**dep, "revision": "0" * 40})
    assert dep["revision"] == REVISION


def test_the_adapter_keeps_the_science_libraries_in_the_isolated_backend(science_home):
    target, _ = adapted(science_home / "fixture")
    # The plugin the host loads declares nothing to install; its tools run in the prepared backend.
    assert 'dependencies = []' in (target / "pyproject.toml").read_text()
    record = json.loads((target / "sci-adapter.json").read_text())
    assert record["upstream_commit"] == REVISION
    assert list(record["adapted_files"]) == ["pyproject.toml"]
    (target / "pyproject.toml").write_text('dependencies = ["rdkit"]\n')
    with pytest.raises(ValueError, match="changed"):
        verify_overlay(target)


def test_the_packages_own_contracts_hold_on_the_adapted_source(science_home, monkeypatch):
    target, _ = adapted(science_home / "fixture")
    monkeypatch.syspath_prepend(str(target))
    import tests

    monkeypatch.setattr(tests, "__path__", [str(target / "tests"), *tests.__path__])
    suite = unittest.TestSuite()
    # The package's fixtures execute afresh with controlled science and model functions.
    for name in (
        "test_pipeline",
        "test_compact_handoff",
        "test_science_startup_recovery",
        "test_task_binding",
        "test_science_pipeline_adapter",
    ):
        module = importlib.import_module("tests." + name)
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
    stream = io.StringIO()
    outcome = unittest.TextTestRunner(stream=stream).run(suite)
    assert outcome.wasSuccessful(), stream.getvalue()[-6000:]
    assert outcome.testsRun > 0
