"""Optimization submissions require a global objective and accept optional custom models."""

from copy import deepcopy
import json
from types import SimpleNamespace

import pytest


PAYLOADS = {
    "Fragment_Based_Optimization": {"ref_mol": "CCO", "library_path": "users/fixture/library.csv"},
    "Lead_Generation_Graph_GA": {"smiles": "CCO", "n_mols": 10, "n_steps": 1},
    "Lead_Optimization_Mcts": {"hit_smile": "CCO", "n_mols": 10},
    "Lead_Generation_Mars_Plus": {"smiles": "CCO", "n_mols": 10, "n_steps": 1},
}
MODEL = {"name": "CaCo2 permeability", "min_threshold": 0, "max_threshold": 1}
CUSTOM_MODEL = {"id": "fixture-custom", "min_threshold": "", "max_threshold": ""}


@pytest.mark.parametrize("job", PAYLOADS)
def test_invalid_global_models_never_reach_submission(job, monkeypatch):
    from plugins.boltzmann import tools

    monkeypatch.setattr(tools, "require_authorized", lambda: None)

    def unexpected_submit(*args, **kwargs):
        raise AssertionError("Invalid model selection reached the service.")

    monkeypatch.setattr(tools, "submit_request", unexpected_submit)
    selections = (
        {},
        {"global_models": []},
        {"global_models": None},
        *(
            {"global_models": [{**MODEL, field: value}]}
            for field in ("min_threshold", "max_threshold")
            for value in ("", "not a number", "NaN")
        ),
    )
    for selection in selections:
        payload = {**PAYLOADS[job], **selection, "custom_models": [deepcopy(CUSTOM_MODEL)]}
        original = deepcopy(payload)
        result = json.loads(tools.handle_boltzmann_submit(
            job_name=job, experiment_data=payload, allow_partial_validation=True,
        ))
        assert result["status"] == "not_started", result
        assert result["stage"] == "validation", result
        assert any("global_models" in error for error in result["validation"]["errors"])
        assert payload == original


@pytest.mark.parametrize("job", PAYLOADS)
def test_valid_global_models_preserve_the_user_payload(job, tmp_path, monkeypatch):
    from plugins.boltzmann import preflight, tools

    monkeypatch.setattr(tools, "require_authorized", lambda: None)
    monkeypatch.setattr(tools, "_get_api_key", lambda: "fixture-key")
    monkeypatch.setattr(preflight, "current_key", lambda: "fixture-key")
    monkeypatch.setattr(tools, "time", SimpleNamespace(sleep=lambda _: None))
    sent = []

    def submit(payload, job_name, label, **kwargs):
        sent.append((job_name, deepcopy(payload)))
        return f"fixture-job-{len(sent)}"

    monkeypatch.setattr(tools, "submit_request", submit)
    needs_upload = job == "Fragment_Based_Optimization"
    if needs_upload:
        source = tmp_path / "library.csv"
        source.write_text("SMILES\nCCO\nCC(=O)O\n", encoding="utf-8")
        upload = preflight.validated_upload(
            str(source), job, "library_path", {}, True, lambda _: PAYLOADS[job]["library_path"],
        )
        assert upload["status"] == "uploaded", upload

    inputs = (
        ([deepcopy(MODEL)], {}),
        ([{**MODEL, "min_threshold": "0.0", "max_threshold": "1.0"}], {"custom_models": []}),
        ([deepcopy(MODEL)], {"custom_models": [deepcopy(CUSTOM_MODEL)]}),
    )
    for index, (models, custom) in enumerate(inputs):
        payload = {**PAYLOADS[job], "global_models": models, **custom}
        original = deepcopy(payload)
        result = json.loads(tools.handle_boltzmann_submit(
            job_name=job, experiment_name=f"fixture-{job}-{index}", experiment_data=payload,
            # The CSV can need partial approval where RDKit is unavailable.
            allow_partial_validation=needs_upload,
        ))
        assert result["status"] == "accepted", result
        assert not result["validation"]["errors"]
        if not needs_upload:
            assert not result["validation"]["warnings"]
        assert sent[-1] == (job, original)
        assert payload == original
    assert len(sent) == len(inputs)
