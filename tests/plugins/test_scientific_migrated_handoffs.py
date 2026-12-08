"""Native code outputs retain explicit provenance through clipping and assignment recovery."""

from dataclasses import replace
import json
import time
from types import SimpleNamespace

import pytest

from plugins.boltzmann.specialists.assignment import (
    prepare,
    track_file_result,
    verified_artifacts,
    evidence,
    record_effect,
)
from plugins.boltzmann.specialists.policy import SpecialistPolicy, specialist_scope


def test_code_output_is_registered_before_truncation_and_resume_keeps_exact_effects(
    science_home, monkeypatch
):
    from tools.code_execution_tool import execute_code
    from tools.code_kernel import shutdown_all_kernels

    monkeypatch.setattr(
        "tools.code_execution_tool._load_config",
        lambda: {"mode": "project", "timeout": 30},
    )
    source = science_home / "supplied.txt"
    source.write_text("EXACT INPUT")
    output = science_home / "analysis.json"
    parent = SimpleNamespace(
        _sci_specialist_user_request="Analyze exactly " + str(source),
        _sci_specialist_snapshot={},
    )
    prepare(parent, [{"specialist": "worker"}])
    assignment = parent._sci_specialist_assignment
    assert str(source) in json.loads(assignment.contract)["inputs"]
    policy = SpecialistPolicy(
        "worker",
        str(science_home),
        "r",
        frozenset(),
        frozenset(),
        frozenset(),
        ("worker",),
        time.monotonic() + 60,
        assignment=assignment,
    )
    try:
        code = (
            "import json\nfrom pathlib import Path\nPath("
            + repr(str(output))
            + ').write_text("DERIVED")\nprint(json.dumps({"files_modified":['
            + repr(str(output))
            + '],"findings":"x"*100000}))'
        )
        with specialist_scope(policy):
            raw = json.loads(execute_code(code, task_id="migration-code-provenance"))
            assert raw["status"] == "success", raw
            result = track_file_result("execute_code", raw)
            assert (
                result["files_modified"] == [str(output)]
                and "assignment_evidence_warning" not in result
            ), result
            assert verified_artifacts(assignment, [str(output)]) == (str(output),)
            record_effect(
                "accepted-fixture-job",
                kind="submission",
                state="accepted",
                doc_id="fixture-job-id",
            )
            facts = evidence(SimpleNamespace(_sci_specialist_policy=policy))[
                "recorded_effects"
            ]
            assert any(row.get("producer_tool") == "execute_code" for row in facts)
        restarted = SimpleNamespace(
            _sci_specialist_user_request="Recover previous work",
            _sci_specialist_snapshot={},
        )
        prepare(
            restarted,
            [{"specialist": "worker"}],
            {"resume": assignment.id, "inputs": [str(source), str(output)]},
        )
        assert restarted._sci_specialist_assignment == assignment
        with specialist_scope(
            replace(policy, assignment=restarted._sci_specialist_assignment)
        ):
            assert any(
                row.get("doc_id") == "fixture-job-id"
                for row in evidence(SimpleNamespace(_sci_specialist_policy=policy))[
                    "recorded_effects"
                ]
            )
        output.write_text("CHANGED")
        with pytest.raises(ValueError):
            verified_artifacts(assignment, [str(output)])
    finally:
        shutdown_all_kernels()


def test_assignment_input_pins_extend_before_execution_without_losing_identity(
    science_home,
):
    source = science_home / "first.txt"
    source.write_text("ORIGINAL")
    added = science_home / "second.txt"
    added.write_text("ALSO SUPPLIED")
    parent = SimpleNamespace(
        _sci_specialist_user_request="Use " + str(source) + " and " + str(added),
        _sci_specialist_snapshot={},
    )
    prepare(parent, [{"specialist": "worker"}], {"inputs": [str(source)]})
    original = parent._sci_specialist_assignment
    prepare(parent, [{"specialist": "worker"}], {"inputs": [str(source), str(added)]})
    extended = parent._sci_specialist_assignment
    assert extended.id == original.id and set(
        json.loads(extended.contract)["inputs"]
    ) == {str(source), str(added)}
    policy = SpecialistPolicy(
        "worker",
        str(science_home),
        "r",
        frozenset(),
        frozenset(),
        frozenset(),
        ("worker",),
        time.monotonic() + 60,
        assignment=extended,
    )
    with specialist_scope(policy):
        record_effect(
            "unknown-fixture-job", kind="submission", state="unknown", doc_id=None
        )
    with pytest.raises(ValueError, match="frozen"):
        prepare(parent, [{"specialist": "worker"}], {"inputs": [str(source)]})
