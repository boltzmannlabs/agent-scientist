"""Tests for the bundled Reaction Draw CLI wrapper, provenance and skill."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from agent.skill_utils import parse_frontmatter
from science_layer import reaction_draw


def test_reaction_draw_bundle_and_provenance_present():
    root = reaction_draw.bundle_root()
    assert (root / "LICENSE").is_file()
    assert (root / "NOTICE").is_file()
    assert (root / "runtime" / "pyproject.toml").is_file()
    assert (root / "runtime" / "uv.lock").is_file()
    assert (root / "upstream" / "scripts" / "draw_figure.py").is_file()
    provenance = json.loads((root / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["repository"] == "https://github.com/t-0hmura/reaction-draw"
    assert provenance["license"] == "Apache-2.0"


def test_reaction_draw_skill_frontmatter_and_guidance():
    bundled = Path(__file__).resolve().parents[3] / "skills" / "sci-science" / "chemistry" / "reaction-draw" / "SKILL.md"
    assert bundled.is_file()
    meta, body = parse_frontmatter(bundled.read_text(encoding="utf-8"))
    assert meta["name"] == "reaction-draw"
    assert meta["license"] == "Apache-2.0"
    assert "sci reaction-draw" in body


def test_reaction_draw_validates_arguments(tmp_path, capsys):
    assert reaction_draw.main([]) == 2
    assert "Supply INPUT.json" in capsys.readouterr().err

    missing = tmp_path / "missing.json"
    assert reaction_draw.main([str(missing), "--out", str(tmp_path)]) == 2
    assert "does not exist" in capsys.readouterr().err

    spec = tmp_path / "rxn.json"
    spec.write_text("{}", encoding="utf-8")
    assert reaction_draw.main([str(spec), "--out", str(tmp_path), "--dpi", "0"]) == 2
    assert "finite positive" in capsys.readouterr().err

    assert reaction_draw.main(["--check-env", str(spec)]) == 2
    assert "do not take input/output paths" in capsys.readouterr().err


def test_reaction_draw_check_env_reports_missing_environment(capsys):
    with patch("pm.environment_python", return_value=None):
        code = reaction_draw.main(["--check-env"])
    assert code == 2
    assert "sci reaction-draw --setup" in capsys.readouterr().err


def test_reaction_draw_dispatches_to_isolated_runtime(tmp_path):
    spec = tmp_path / "rxn.json"
    spec.write_text("{}", encoding="utf-8")
    out = tmp_path / "out"
    out.mkdir()
    fake_python = tmp_path / "venv" / "bin" / "python"
    captured = {}

    def fake_call(cmd, env=None):
        captured["cmd"] = cmd
        captured["env"] = env
        return 0

    with (
        patch.object(reaction_draw, "_runtime", return_value=(fake_python, {"PATH": "/usr/bin"})),
        patch("subprocess.call", side_effect=fake_call),
    ):
        code = reaction_draw.main([str(spec), "--out", str(out), "--dpi", "300", "--quiet"])

    assert code == 0
    assert captured["cmd"][0] == str(fake_python)
    assert captured["cmd"][1].endswith("draw_figure.py")
    assert "--dpi" in captured["cmd"] and "300.0" in captured["cmd"]
    assert "--quiet" in captured["cmd"]
