"""Evaluation and regression tests for proactive scientific visualization routing and validation."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "science" / "skills" / "visualization"))

from proactive_viz_router import route_visualization, validate_smiles, verify_artifact


def test_1_mechanism_auto_diagram():
    d = route_visualization("Explain SN2 chemistry")
    assert d.should_visualize is True
    assert d.provider == "reaction-draw"
    assert d.capability == "octet_draw"
    assert d.mode == "drawing"


def test_2_non_molecular_remains_text_only():
    d = route_visualization("What is machine learning?")
    assert d.should_visualize is False
    assert d.provider == "none"


def test_3_property_with_structure_viz():
    d = route_visualization("Why is aspirin acidic?")
    assert d.should_visualize is True
    assert d.provider == "reaction-draw"
    assert d.capability == "reshiki_draw"


def test_4_nmr_comparison():
    d = route_visualization("Compare 1H NMR shifts of ethanol and ethyl acetate")
    assert d.should_visualize is True
    assert d.provider == "reaction-draw"
    assert d.capability == "reshiki_nmr"
    assert d.evidence_kind == "predicted"


def test_5_geometry_optimization():
    d = route_visualization("Optimize geometry of aspirin in water")
    assert d.should_visualize is True
    assert d.provider == "reaction-draw"
    assert d.capability == "xtb_helper"
    assert d.mode == "calculation"


def test_6_activation_barrier_neb_disclaimer():
    d = route_visualization("Explain an activation barrier for Diels-Alder")
    assert d.should_visualize is True
    assert d.provider == "reaction-draw"
    assert d.capability == "reaction_path_helper"
    assert "not a frequency-verified TS" in d.reason


def test_7_protein_uses_non_reaction_draw():
    d = route_visualization("Show the alpha helix in this protein PDB")
    assert d.should_visualize is True
    assert d.provider == "protein_viz"


def test_8_ambiguous_missing_inputs():
    d = route_visualization("Optimize geometry", has_molecular_inputs=False)
    assert d.should_visualize is False
    assert d.capability == "clarify"


def test_9_validation_and_artifact_failure_recovery(tmp_path: Path):
    ok, _ = validate_smiles("")
    assert ok is False
    ok_art, _ = verify_artifact(tmp_path / "missing.png")
    assert ok_art is False
    good = tmp_path / "ok.png"
    good.write_bytes(b"PNG")
    ok_good, _ = verify_artifact(good)
    assert ok_good is True


def test_10_explicit_text_only_respected():
    d = route_visualization("Explain SN2 chemistry", explicit_text_only=True)
    assert d.should_visualize is False
    assert d.capability == "text_only"
