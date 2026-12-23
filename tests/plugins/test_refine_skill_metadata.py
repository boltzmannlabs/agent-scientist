import importlib.util
from pathlib import Path
import sys


def _load_module():
    script = Path(__file__).resolve().parents[2] / "distribution" / "scripts" / "refine_skill_metadata.py"
    if not script.is_file():
        from plugins.boltzmann.host import prototype_root
        script = prototype_root() / "distribution" / "distribution" / "scripts" / "refine_skill_metadata.py"
    spec = importlib.util.spec_from_file_location("refine_skill_metadata", script)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_refine_skill_metadata_adds_exclusions_and_is_idempotent(tmp_path):
    mod = _load_module()

    base = tmp_path / "base"
    inc = tmp_path / "incoming"
    (base / "matplotlib-charts").mkdir(parents=True)
    (base / "matplotlib-charts" / "SKILL.md").write_text(
        "---\n"
        "name: matplotlib-charts\n"
        "description: Plot scientific histograms, scatter charts, and bar graphs with matplotlib.\n"
        "---\n\n"
        "# Matplotlib Charts\nUse matplotlib for standard 2D scientific plotting.\n",
        encoding="utf-8",
    )
    (inc / "matplotlib-publication").mkdir(parents=True)
    incoming_md = inc / "matplotlib-publication" / "SKILL.md"
    original_body = "\n# Publication Figures\nUse matplotlib for multi-panel journal figures.\n"
    incoming_md.write_text(
        "---\n"
        "name: matplotlib-publication\n"
        "description: Plot multi-panel scientific figures and scatter charts with matplotlib\n"
        "---\n"
        + original_body,
        encoding="utf-8",
    )

    first = mod.refine_incoming_skills(
        incoming_roots=[inc],
        baseline_roots=[base],
        threshold=0.15,
        apply=True,
    )
    assert len(first) == 1
    res = first[0]
    assert res.changed is True
    assert "Does not cover matplotlib-charts" in res.refined_description
    assert "matplotlib-charts" in res.name_head_conflicts

    # Body must remain untouched byte-for-byte; frontmatter must parse cleanly.
    updated_text = incoming_md.read_text(encoding="utf-8")
    assert updated_text.endswith(original_body)
    meta, body, _ = mod._parse_skill_md(incoming_md)
    assert meta["name"] == "matplotlib-publication"
    assert "Does not cover matplotlib-charts" in meta["description"]
    assert body == original_body

    # Re-running apply must be a clean no-op (no duplicate Does not cover clauses).
    second = mod.refine_incoming_skills(
        incoming_roots=[inc],
        baseline_roots=[base],
        threshold=0.15,
        apply=True,
    )
    assert second[0].changed is False
    assert incoming_md.read_text(encoding="utf-8") == updated_text


def test_assemble_description_drops_trailing_exclusions_before_truncating_core():
    mod = _load_module()
    core = "Design publication figures for genomics studies"
    refined = mod._assemble_description(
        core,
        ["neighbor-one (short scope)", "neighbor-two (very long overlapping scope description here)"],
        max_len=95,
    )
    assert refined.startswith(core + ".")
    assert len(refined) <= 95
    assert "neighbor-one" in refined
    assert "neighbor-two" not in refined
