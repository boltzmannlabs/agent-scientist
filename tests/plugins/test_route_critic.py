"""Comprehensive 11-case benchmark & regression suite for the independent Route Critic."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
PKG = ROOT / "science" / "subagent-catalog" / "route-critic"
sys.path.insert(0, str(PKG / "skills" / "route-critic" / "scripts"))

from route_audit import analyze_route_diversity, evaluate_route, extract_routes


def test_01_fixture_hf_hazard_reviews_with_null_prediction():
    route = json.loads((PKG / "tests" / "input.json").read_text(encoding="utf-8"))
    expected = json.loads((PKG / "tests" / "expected.json").read_text(encoding="utf-8"))
    res = evaluate_route(route, use_cache=False)

    assert res["decision"] == expected["expected_decision"]
    assert res["scores"]["structural_integrity"] == expected["expected_structural_integrity"]
    assert res["scores"]["route_graph_integrity"] == expected["expected_route_graph_integrity"]
    assert res["scores"]["prediction_reliability"] is expected["expected_prediction_reliability"]
    assert any(f["category"] == expected["expected_flagged_category"] for f in res["findings"])


def test_02_invalid_smiles_rejects():
    route = {
        "route_id": "bad_smiles",
        "planner": "aizynthfinder",
        "target": "CC(=O)OCC",
        "route": [{"reactants": ["not_a_smiles"], "product": "CC(=O)OCC"}],
    }
    res = evaluate_route(route, use_cache=False)
    assert res["decision"] == "REJECT"
    assert res["scores"]["structural_integrity"] < 100
    assert any(f["evidence_source"] == "deterministic" for f in res["findings"])


def test_03_impossible_valence_rejects():
    route = {
        "route_id": "bad_valence",
        "planner": "localretro",
        "target": "C(C)(C)(C)(C)C",
        "route": [{"reactants": ["CC"], "product": "C(C)(C)(C)(C)C"}],
    }
    res = evaluate_route(route, use_cache=False)
    assert res["decision"] == "REJECT"


def test_04_incorrect_atom_mapping_rejects():
    route = {
        "route_id": "bad_atom_map",
        "planner": "retro_star",
        "target": "[O:1]C",
        "route": [{"reactants": ["[C:1]C"], "product": "[O:1]C"}],
    }
    res = evaluate_route(route, use_cache=False)
    assert res["decision"] == "REJECT"
    assert any(f["category"] == "ATOM_MAPPING" for f in res["findings"])


def test_05_broken_intermediate_continuity_rejects():
    route = {
        "route_id": "broken_graph",
        "planner": "mcts",
        "target": "CC(=O)OCC",
        "route": [
            {"reactants": ["CC"], "product": "CCC"},  # orphan intermediate never consumed
            {"reactants": ["CC(=O)O", "CCO"], "product": "CC(=O)OCC"},
        ],
    }
    res = evaluate_route(route, use_cache=False)
    assert res["decision"] == "REJECT"
    assert any(f["category"] == "ROUTE_GRAPH" for f in res["findings"])


def test_06_empty_route_rejects():
    route = {"route_id": "empty", "planner": "unknown", "target": "CCO", "route": []}
    res = evaluate_route(route, use_cache=False)
    assert res["decision"] == "REJECT"
    assert res["scores"]["route_graph_integrity"] == 0


def test_07_cycle_in_route_graph_rejects():
    route = {
        "route_id": "cycle",
        "planner": "mcts",
        "target": "CCO",
        "route": [
            {"reactants": ["CC=O"], "product": "CCO"},
            {"reactants": ["CCO"], "product": "CC=O"},
        ],
    }
    res = evaluate_route(route, use_cache=False)
    assert res["decision"] == "REJECT"
    assert any("Cycle" in f["description"] for f in res["findings"])


def test_08_chemoselectivity_grignard_with_unprotected_oh_reviews():
    route = {
        "route_id": "grignard_oh",
        "planner": "route-proposer",
        "target": "CC(O)CCO",
        "route": [
            {
                "name": "Grignard addition",
                "reactants": ["O=CCCO"],
                "product": "CC(O)CCO",
                "reagents": ["MeMgBr"],
                "conditions": "THF, 0 C",
            }
        ],
    }
    res = evaluate_route(route, use_cache=False)
    assert res["decision"] == "REVIEW"
    assert any(f["category"] == "CHEMOSELECTIVITY" for f in res["findings"])


def test_09_low_model_confidence_reviews_without_rejecting():
    route = {
        "route_id": "low_conf",
        "planner": "aizynthfinder",
        "target": "CC(=O)OCC",
        "route": [{"reactants": ["CC(=O)O", "CCO"], "product": "CC(=O)OCC"}],
        "metadata": {"model_confidence": [0.32]},
    }
    res = evaluate_route(route, use_cache=False)
    assert res["decision"] == "REVIEW"
    assert res["scores"]["prediction_reliability"] == 32
    assert any(f["evidence_source"] == "model_derived" for f in res["findings"])


def test_10_valid_unusual_transformation_not_falsely_rejected():
    # Negative test: valid strained cycloaddition with no template or conditions -> ACCEPT
    route = {
        "route_id": "unusual_valid",
        "planner": "custom",
        "target": "C1=CCCCC1",
        "route": [{"reactants": ["C=CC=C", "C=C"], "product": "C1=CCCCC1"}],
    }
    res = evaluate_route(route, use_cache=False)
    assert res["decision"] == "ACCEPT"
    assert res["scores"]["structural_integrity"] == 100
    assert res["scores"]["route_graph_integrity"] == 100
    assert res["scores"]["prediction_reliability"] is None


def test_11_diversity_caching_and_catalog_snapshot():
    r1 = {"route_id": "r1", "target": "C1=CCCCC1", "route": [{"reactants": ["C=CC=C", "C=C"], "product": "C1=CCCCC1"}]}
    r2 = {"route_id": "r2", "target": "C1=CCCCC1", "route": [{"reactants": ["C=C", "C=CC=C"], "product": "C1=CCCCC1"}]}
    r3 = {"route_id": "r3", "target": "C1=CCCCC1", "route": [{"reactants": ["C1CCCCC1O"], "product": "C1=CCCCC1"}]}

    div = analyze_route_diversity([r1, r2, r3])
    assert div["total_routes"] == 3
    assert div["distinct_strategy_count"] == 2
    assert ("r1", "r2") in div["exact_duplicates"]

    first = evaluate_route(r1, use_cache=True)
    second = evaluate_route(r1, use_cache=True)
    assert first["cached"] is False
    assert second["cached"] is True
    assert first["fingerprint"] == second["fingerprint"]

    snap = json.loads((ROOT / "science" / "integrations" / "hermes" / "cli_layer" / "data" / "subagent_catalog.json").read_text(encoding="utf-8"))
    assert "route-critic" in snap


def test_12_boltzmann_multi_route_and_tree_envelope():
    boltzmann_payload = {
        "target_mol": "CC(=O)OCC",
        "results": {
            "routes": [
                {
                    "smiles": "CC(=O)OCC",
                    "type": "mol",
                    "children": [
                        {
                            "type": "reaction",
                            "smiles": "CC(=O)O.CCO>>CC(=O)OCC",
                            "children": [
                                {"type": "mol", "smiles": "CC(=O)O"},
                                {"type": "mol", "smiles": "CCO"},
                            ],
                        }
                    ],
                },
                {
                    "smiles": "CC(=O)OCC",
                    "reactions": [{"reactants": ["CC(=O)Cl", "CCO"], "product": "CC(=O)OCC"}],
                },
            ]
        },
    }
    routes = extract_routes(boltzmann_payload)
    assert len(routes) == 2
    evals = [evaluate_route(r, use_cache=False) for r in routes]
    assert all(e["decision"] == "ACCEPT" for e in evals)
    div = analyze_route_diversity(routes)
    assert div["distinct_strategy_count"] == 2
