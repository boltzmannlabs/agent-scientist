"""Manuscript exports preserve review boundaries and publish complete bundles."""

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def exporter(monkeypatch):
    root = Path(__file__).resolve().parents[3]
    scripts = root / "skills/sci-science/research/scientific-writing/scripts"
    monkeypatch.syspath_prepend(str(scripts))
    spec = importlib.util.spec_from_file_location("export_manuscript", scripts / "export_manuscript.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def document():
    return {
        "meta": {"title": {"c": "Fixture title"}, "abstract": {"c": "Fixture abstract"},
                 "author": {"c": "Private Author"}, "header-includes": {"c": "Ignored header"}},
        "blocks": [{"t": "Para", "c": [{"t": "Str", "c": "Fixture result."}]}],
    }


def test_anonymous_export_publishes_only_completed_artifacts(exporter, tmp_path, monkeypatch):
    source = tmp_path / "draft.md"
    source.write_text("Fixture [claim:C001] [evidence:E001]", encoding="utf-8")
    style = tmp_path / "neurips_2026.sty"
    style.write_bytes(b"fixture style\r\n")
    output = tmp_path / "export"
    args = SimpleNamespace(manuscript=source, output_dir=output, target="neurips", mode=None, style=style)
    monkeypatch.setattr(exporter, "executable", lambda name, **options: name)

    def tool(command, *, cwd, data=None):
        if "-t" in command and command[command.index("-t") + 1] == "json":
            assert b"[claim:" not in data and b"[evidence:" not in data
            return json.dumps(document()).encode()
        if command[0] == "tectonic":
            assert "--untrusted" in command and "--only-cached" in command
            assert (cwd / style.name).read_bytes() == style.read_bytes()
            (cwd / "paper.pdf").write_bytes(b"%PDF-1.7 fixture")
        else:
            meta = json.loads(data)["meta"]
            assert set(meta) == {"title", "abstract"}
            (cwd / command[-1]).write_text("fixture artifact", encoding="utf-8")
        return b""

    monkeypatch.setattr(exporter, "invoke", tool)
    receipt = exporter.export(args)
    assert receipt["mode"] == "review" and not receipt["submission_ready"]
    assert set(receipt["files"]) == {path.name for path in output.iterdir()}
    assert {"paper.md", "paper.pdf", "paper.tex", "export.json", style.name} == set(receipt["files"])
    assert (output / style.name).read_bytes() == style.read_bytes()
    with pytest.raises(exporter.InputError, match="already exists"):
        exporter.export(args)


@pytest.mark.parametrize("node", [
    {"t": "Image", "c": [[], [], ["https://example.test/figure.png", ""]]},
    {"t": "Image", "c": [[], [], ["figures/../notes.pdf", ""]]},
    {"t": "Math", "c": [{"t": "InlineMath"}, r"\input{private.txt}"]},
])
def test_manuscript_rejects_outside_resources_and_raw_tex(exporter, node):
    draft = document()
    draft["blocks"][0]["c"].append(node)
    with pytest.raises(exporter.InputError):
        exporter.metadata_and_figures(draft, review=False)
