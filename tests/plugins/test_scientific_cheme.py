"""Tests for the ChemE-as-Code subprocess integration, diagrams, components and skill."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from agent.skill_utils import parse_frontmatter
from science_layer import cheme, cheme_components, cheme_diagrams


def test_cheme_runtime_lockfiles_and_license_boundary():
    runtime = cheme.runtime_project()
    assert (runtime / "pyproject.toml").is_file()
    assert (runtime / "uv.lock").is_file()
    provenance = json.loads((runtime / "provenance.json").read_text(encoding="utf-8"))
    assert provenance["license"] == "AGPL-3.0-or-later"
    assert "No upstream source or skills are vendored" in provenance["integration"]
    idaes_runtime = runtime.parent / "cheme-idaes-runtime"
    assert (idaes_runtime / "pyproject.toml").is_file()
    assert (idaes_runtime / "uv.lock").is_file()


def test_cheme_skill_frontmatter_and_templates():
    skill_dir = Path(__file__).resolve().parents[3] / "skills" / "sci-science" / "process-engineering" / "cheme-as-code"
    skill_file = skill_dir / "SKILL.md"
    assert skill_file.is_file()
    meta, body = parse_frontmatter(skill_file.read_text(encoding="utf-8"))
    assert meta["name"] == "cheme-as-code"
    assert meta["license"] == "MIT"
    assert "sci cheme" in body
    assert (skill_dir / "references" / "capabilities.md").is_file()
    assert (skill_dir / "references" / "reporting.md").is_file()
    assert (skill_dir / "templates" / "mixer" / "plant.yaml").is_file()


def test_cheme_validates_arguments(tmp_path, capsys):
    assert cheme.main(["--check-env", "--project", str(tmp_path)]) == 2
    assert "do not take project paths" in capsys.readouterr().err

    missing = tmp_path / "nope"
    assert cheme.main(["--project", str(missing)]) == 2
    assert "does not exist" in capsys.readouterr().err

    assert cheme.main(["--project", str(tmp_path), "--viewer", "--port", "99999"]) == 2
    assert "valid port" in capsys.readouterr().err


def test_cheme_check_env_reports_missing_environment(capsys):
    with patch("pm.environment_python", return_value=None):
        code = cheme.main(["--check-env"])
    assert code == 2
    assert "sci cheme --setup" in capsys.readouterr().err


def test_cheme_check_backends_json_output(capsys):
    fake_status = {"viewer": {"ready": False}, "idaes": {"ready": False}, "dwsim": {"ready": False}}
    with (
        patch("tools.environments.local.served_profile_child_env", return_value={"PATH": "/usr/bin"}),
        patch.object(cheme_components, "backend_status", return_value=fake_status),
    ):
        code = cheme.main(["--check-backends"])
    assert code == 0
    assert json.loads(capsys.readouterr().out) == fake_status


def test_cheme_focused_svg_separates_geometry_and_stream_table():
    sample = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">
      <rect x="0" y="0" width="100" height="100" fill="white"/>
      <g class="diagram">
        <g class="representation-group">
          <g class="static"><polyline points="10,10 30,10 30,20 10,20"/></g>
          <g class="label"><text font-size="3" text-anchor="middle">MIX-101</text></g>
        </g>
        <g id="Drawing_StreamTable_1">
          <text font-size="3">S1 100 kg/h</text>
        </g>
      </g>
    </svg>
    """
    geom = cheme_diagrams.focused_svg(sample, table=False)
    assert "MIX-101" in geom
    assert "Drawing_StreamTable_1" not in geom
    assert "DejaVu Sans" in geom

    table = cheme_diagrams.focused_svg(sample, table=True)
    assert "Drawing_StreamTable_1" in table
    assert "MIX-101" not in table
