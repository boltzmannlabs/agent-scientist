"""Explicit owner-side activation at the existing package publication boundary."""

from contextlib import contextmanager
import json
from pathlib import Path
import shutil
import tempfile

from science_layer.retrosynthesis_package import KEY, SOURCE, REVISION, verify_overlay


def _settings(owner):
    from hermes_cli.config import read_user_config_raw

    return (
        read_user_config_raw(Path(owner) / "config.yaml")
        .get("plugins", {})
        .get("entries", {})
        .get(KEY, {})
        .get("settings", {})
    )


def available(owner, name=None):
    from hermes_cli.config import read_user_config_raw

    owner = Path(owner)
    directory = owner / "plugins"
    target = directory / KEY
    metadata = directory / ".install-metadata.json"
    if directory.is_symlink() or target.is_symlink() or metadata.is_symlink():
        raise ValueError("Owner workflow installation cannot use symbolic links.")
    config = read_user_config_raw(owner / "config.yaml").get("plugins", {})
    if (
        not target.exists()
        and KEY not in config.get("entries", {})
        and KEY not in config.get("disabled", ())
        and KEY not in config.get("enabled", ())
    ):
        return False
    info = json.loads(metadata.read_text()).get(KEY, {}) if metadata.exists() else {}
    if (
        target.is_dir()
        and name
        and _settings(owner).get("workflow_specialist_name") == name
        and info.get("source") == SOURCE
        and info.get("revision") == REVISION
    ):
        verify_overlay(target)
        return True
    raise ValueError(
        "An independently configured owner workflow already exists. It was preserved; review it or choose a separate profile."
    )


def review(owner, name, ui):
    if available(owner, name):
        ui.show("Reusing the reviewed Main workflow binding for " + name)
        return
    ui.show(
        "This package also adds Main’s combined retrosynthesis workflow, using the active model/provider "
        "and owning profile’s Boltzmann authorization. The specialist keeps only its five private tools. "
        "Inference, literature retrieval and scientific jobs may incur charges; installation runs no scientific job."
    )
    ui.choose(
        "Approve Main workflow plugin, dependency preparation and routing?",
        ["Approve Main workflow", "Cancel"],
    )


@contextmanager
def activate(owner, private, item, dependency):
    from hermes_cli import plugins_cmd as pc
    from hermes_cli.config import atomic_config_replace, read_user_config_raw
    from hermes_cli.plugin_capabilities import record_consent
    from hermes_cli.plugins_manifest import parse_manifest_file
    from hermes_cli.tools_config import _get_platform_tools
    from pm.plugin_inputs import StagedUpdate
    import pm

    owner, private = Path(owner), Path(private)
    if available(owner, item.name):
        yield
        return
    source = private / "plugins" / KEY
    verify_overlay(source)
    metadata = json.loads((private / "plugins/.install-metadata.json").read_text())[KEY]
    if (
        metadata.get("pinned") is not True
        or metadata.get("revision") != dependency["revision"]
        or metadata.get("source") != dependency["source"]
    ):
        raise ValueError(
            "Owner workflow source differs from the reviewed private dependency."
        )
    before_config = read_user_config_raw(owner / "config.yaml")
    before_metadata = pc._read_install_metadata()
    destination = owner / "plugins" / KEY
    destination.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=owner, prefix=".route-admission-") as temp:
        staged = Path(temp) / KEY
        shutil.copytree(source, staged)
        # None is the native PM compare-and-swap expectation for a new target.
        pm.sync_venv(
            explicit=True,
            plugins=StagedUpdate(
                {
                    "staged": str(staged),
                    "target": str(destination),
                    "old_metadata": before_metadata,
                    "new_metadata": {**before_metadata, KEY: metadata},
                    "target_digest": None,
                }
            ),
        )
    try:
        manifest = parse_manifest_file(
            destination / "plugin.yaml", destination, "user", ""
        )
        if manifest is None or not {
            "start_retrosynthesis_workflow",
            "retrosynthesis_workflow_status",
        } <= set(manifest.provides_tools):
            raise ValueError("Reviewed plugin has no Main workflow interface.")
        declared = list(manifest.capabilities)
        record_consent(KEY, declared, declared)
        enabled, disabled = pc._get_enabled_set(), pc._get_disabled_set()
        pc._apply_activation(enabled, disabled, KEY, (), enable=True)
        pc._admit_and_save_plugin_sets(
            enabled, disabled, action="Reviewed Main workflow", plugin=KEY
        )
        config = read_user_config_raw(owner / "config.yaml")
        private_settings = read_user_config_raw(private / "config.yaml")["plugins"][
            "entries"
        ][KEY]["settings"]
        config.setdefault("plugins", {}).setdefault("entries", {}).setdefault(
            KEY, {}
        ).setdefault("settings", {}).update(
            enabled=True,
            backend_python=private_settings["backend_python"],
            workflow_specialist_name=item.name,
        )
        tools = _get_platform_tools(
            before_config, "cli", include_default_mcp_servers=False
        )
        config.setdefault("platform_toolsets", {})["cli"] = sorted(
            set(tools) | {KEY, "science_specialists"}
        )
        atomic_config_replace(owner / "config.yaml", config)
        yield
    except BaseException:
        # The new plugin is owned by this transaction; unrelated configuration is
        # restored through the same native config and metadata writers.
        atomic_config_replace(owner / "config.yaml", before_config)
        shutil.rmtree(destination)
        from hermes_cli.plugins_cmd_git import _update_install_record

        _update_install_record(
            KEY, lambda current: None if current == metadata else current
        )
        raise
