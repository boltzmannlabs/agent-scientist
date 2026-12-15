"""Reviewed adaptation of the exact external support plugin; no host dependency downgrade."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess

KEY = "retrosynthesis_specialists"
SOURCE = "https://github.com/krish-200212/retrosynthesis-specialists"
REVISION = "fad2592691344ffe0b2ab9ef9c4131f5a7633e9d"
DEPENDENCY = "retrosynthesis-support"
# Runs in the isolated backend below; the plugin itself declares no Python dependencies here.
REQUIREMENTS = ["rdkit>=2024.3,<2027", "jsonschema>=4.19.2,<5", "mcp==2.0.0"]


def check_dependency(dep):
    if (
        dep.get("source") != SOURCE
        or dep.get("revision") != REVISION
        or dep.get("id") != DEPENDENCY
    ):
        raise ValueError(
            "This plugin is prepared only as reviewed: dependency "
            f"{DEPENDENCY} at revision {REVISION}. The package pins another source or revision."
        )


def apply_overlay(manifest, tree, dependency):
    check_dependency(dependency)
    patch = Path(__file__).parent / "data/retrosynthesis-v0.7.patch"
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=tree, text=True
    ).strip()
    if revision != REVISION or manifest.get("name") != KEY:
        raise ValueError("Supporting plugin identity differs from the reviewed source.")
    changed = [
        line[6:] for line in patch.read_text().splitlines() if line.startswith("+++ b/")
    ]
    originals = {
        name: sha256((tree / name).read_bytes()).hexdigest() if (tree / name).is_file() else ""
        for name in changed
    }
    subprocess.run(
        ["git", "apply", "--check", str(patch)],
        cwd=tree,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "apply", str(patch)], cwd=tree, check=True, capture_output=True
    )
    from utils import atomic_json_write

    atomic_json_write(
        tree / "sci-adapter.json",
        {
            "upstream_commit": revision,
            "overlay_sha256": sha256(patch.read_bytes()).hexdigest(),
            "upstream_files": originals,
            "adapted_files": {
                name: sha256((tree / name).read_bytes()).hexdigest() for name in changed
            },
        },
        mode=0o600,
    )
    return [*changed, "sci-adapter.json"]


def verify_overlay(tree):
    patch = Path(__file__).parent / "data/retrosynthesis-v0.7.patch"
    record = json.loads((tree / "sci-adapter.json").read_text())
    if (
        record.get("upstream_commit") != REVISION
        or record.get("overlay_sha256") != sha256(patch.read_bytes()).hexdigest()
    ):
        raise ValueError(
            "Retrosynthesis adapter version changed; review the managed package update."
        )
    for name, expected in record["adapted_files"].items():
        if (tree / name).is_symlink() or sha256(
            (tree / name).read_bytes()
        ).hexdigest() != expected:
            raise ValueError("Reviewed retrosynthesis adapter files changed: " + name)


def prepare_backend(home, ui):
    import pm

    ui.choose(
        "Prepare the isolated route backend (RDKit, jsonschema, MCP 2.0)? Host MCP stays unchanged.",
        ["Prepare managed backend", "Cancel"],
    )
    python = pm.ensure_environment(
        "retrosynthesis-backend",
        REQUIREMENTS,
        root=Path(home) / "environments/retrosynthesis-backend",
        explicit=True,
    )
    return str(python)


def configure_private(home, python):
    from hermes_cli.config import atomic_config_replace, read_user_config_raw

    path = Path(home) / "config.yaml"
    config = read_user_config_raw(path)
    config.setdefault("plugins", {}).setdefault("entries", {}).setdefault(
        KEY, {}
    ).setdefault("settings", {}).update(enabled=True, backend_python=python)
    atomic_config_replace(path, config)
