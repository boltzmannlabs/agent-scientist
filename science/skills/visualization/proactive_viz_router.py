#!/usr/bin/env python3
"""Lightweight, explainable Visualization Intelligence Layer for Agent Scientist."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

VizMode = Literal["drawing", "calculation", "none"]
EvidenceKind = Literal["illustrative", "calculated", "predicted", "experimental"]


@dataclass(frozen=True)
class VizDecision:
    should_visualize: bool
    provider: str
    capability: str
    mode: VizMode
    evidence_kind: EvidenceKind
    reason: str


def validate_smiles(smiles: str) -> tuple[bool, str]:
    """Validate SMILES connectivity/syntax when RDKit is available."""
    s = (smiles or "").strip()
    if not s:
        return False, "Empty SMILES"
    try:
        from rdkit import Chem

        if ">>" in s:
            parts = s.split(">>")
            if len(parts) != 2 or not parts[0].strip() or not parts[1].strip():
                return False, "Invalid reaction SMILES"
            for side in parts:
                for frag in side.split("."):
                    if Chem.MolFromSmiles(frag) is None:
                        return False, f"Invalid SMILES fragment: {frag}"
            return True, "Valid reaction SMILES"
        if Chem.MolFromSmiles(s) is None:
            return False, f"Invalid SMILES: {s}"
        return True, "Valid SMILES"
    except ImportError:
        return True, "RDKit unavailable; syntax not checked"


def verify_artifact(path: str | Path) -> tuple[bool, str]:
    """Verify generated visualization artifact exists and is non-empty."""
    p = Path(path)
    if not p.is_file():
        return False, f"Missing artifact: {p}"
    if p.stat().st_size == 0:
        return False, f"Empty artifact: {p}"
    return True, f"Verified artifact ({p.stat().st_size} bytes)"


def route_visualization(
    query: str,
    *,
    has_molecular_inputs: bool = True,
    explicit_text_only: bool = False,
) -> VizDecision:
    """Context-aware, zero-LLM-overhead visualization router across scientific domains."""
    if explicit_text_only:
        return VizDecision(False, "none", "text_only", "none", "illustrative", "User requested text-only output.")

    q = (query or "").lower()

    # Non-scientific / general ML / conceptual queries -> no chemical visualization
    if any(k in q for k in ("what is machine learning", "explain neural network", "python syntax", "git commit")):
        return VizDecision(False, "none", "none", "none", "illustrative", "Non-molecular conceptual query.")

    # Ambiguous request with missing molecular inputs
    if not has_molecular_inputs and any(k in q for k in ("optimize", "barrier", "nmr", "compare these")):
        return VizDecision(False, "none", "clarify", "none", "illustrative", "Insufficient molecular inputs; clarify before running calculation.")

    # Protein / structural biology -> non-Reaction-Draw visualization
    if any(k in q for k in ("protein", "pdb", "alpha helix", "beta sheet", "enzyme active site", "residue")):
        return VizDecision(True, "protein_viz", "3d_structure", "drawing", "illustrative", "Protein/structural biology domain; use structural biology/PDB visualization.")

    # XDL / robotic synthesis
    if any(k in q for k in (".xdl", "xdl", "chemputation", "robotic synthesis")):
        return VizDecision(True, "xdl-procedure-authoring", "render_xdl_png", "drawing", "illustrative", "XDL procedure hardware & process graph.")

    # Process engineering / PFD / BFD
    if any(k in q for k in ("flowsheet", "pfd", "bfd", "mass balance", "energy balance", "distillation column")):
        return VizDecision(True, "cheme-as-code", "process_diagram", "drawing", "illustrative", "Chemical process flowsheet.")

    # Reaction path / activation barrier / NEB
    if any(k in q for k in ("activation barrier", "reaction path", "transition state", "neb", "energy profile")):
        return VizDecision(
            True,
            "reaction-draw",
            "reaction_path_helper",
            "calculation",
            "calculated",
            "GFN2-xTB NEB reaction-coordinate profile (note: NEB maximum is an estimate, not a frequency-verified TS).",
        )

    # 3D geometry optimization / electronic properties
    if any(k in q for k in ("optimize geometry", "3d geometry", "homo-lumo", "homo lumo", "dipole moment", "xtb")):
        return VizDecision(True, "reaction-draw", "xtb_helper", "calculation", "calculated", "GFN2-xTB 3D geometry & electronic properties.")

    # NMR / spectral prediction or comparison
    if any(k in q for k in ("nmr", "chemical shift", "1h nmr", "13c nmr")):
        return VizDecision(True, "reaction-draw", "reshiki_nmr", "calculation", "predicted", "Offline ReShiki NMR chemical shift prediction.")

    # Curved-arrow mechanism
    if any(k in q for k in ("mechanism", "sn2", "sn1", "e1", "e2", "curved arrow", "electron pushing", "nucleophilic attack")):
        return VizDecision(True, "reaction-draw", "octet_draw", "drawing", "illustrative", "Curved-arrow elementary mechanism diagram.")

    # Molecular property / structure comparison / peptide bond / acidity
    if any(k in q for k in ("structure", "acidic", "aspirin", "peptide bond", "compare", "logp", "tpsa", "smiles", "reaction")):
        return VizDecision(True, "reaction-draw", "reshiki_draw", "drawing", "illustrative", "2D molecular/reaction structure via ReShiki.")

    return VizDecision(False, "none", "none", "none", "illustrative", "No visualization needed for general factual query.")
