"""PR #128: migrate a standalone CSV analyst through real package and native execution paths."""

import json
import sys

import httpx
import pytest

from plugins.boltzmann.host import profile_scope, update_config
from plugins.boltzmann.specialists import store, runtime
from science_layer.subagent_package_catalog import install, package


class UI:
    def __init__(self, python=None, defer=False):
        self.python, self.defer = python or sys.executable, defer

    def show(self, text):
        pass

    def choose(self, text, choices):
        return "Defer setup" if self.defer and "Defer setup" in choices else choices[0]

    def ask(self, text, **kwargs):
        assert "executable" in text.lower(), text
        return self.python


@pytest.mark.platforms("linux")
def test_declared_python_minimum_rejects_older_executables_before_enabling(
    science_home,
):
    from science_layer.subagent_package_programs import verify_program

    (science_home / "workspace").mkdir(exist_ok=True)
    program = science_home / "old-python"
    program.write_text('#!/bin/sh\nprintf "Python 3.11.11\\n"\n')
    program.chmod(0o700)
    dependency = {
        "id": "python_core",
        "version": ">=3.12",
        "version_contains": "Python 3.",
    }
    with pytest.raises(ValueError, match="3.12"):
        verify_program([str(program), "--version"], dependency, science_home, UI())

    from dataclasses import replace
    from hashlib import sha256
    from science_layer.subagent_package_install import definition_digest

    update_config(
        lambda cfg: cfg.update(
            platform_toolsets={
                "cli": [
                    "file",
                    "terminal",
                    "code_execution",
                    "skills",
                    "science_specialists",
                ]
            }
        )
    )
    blocked = install(
        "transcriptomics",
        science_home,
        None,
        UI(python=str(program)),
        name="legacy-binding",
    )
    assert not blocked.enabled and "3.12" in json.dumps(blocked.package_info["missing"])
    # A saved pre-fix marker-only check cannot authorize an incompatible runtime on resume.
    info = dict(blocked.package_info)
    info["resolved"] = {
        **info["resolved"],
        "python_core": {
            "path": str(program),
            "version": ">=3.12",
            "sha256": sha256(program.read_bytes()).hexdigest(),
            "verification": "Legacy marker check",
        },
    }
    legacy = replace(blocked, package_info=info)
    legacy.package_info["definition_digest"] = definition_digest(legacy)
    store.save(legacy, expected_revision=blocked.revision)
    repaired = install(
        "transcriptomics", science_home, None, UI(), name="legacy-binding"
    )
    assert repaired.enabled, repaired.package_info
    assert repaired.package_info["resolved"]["python_core"]["actual_version"]


def test_installed_transcriptomics_computes_both_fixtures_with_native_children_a_b_a(
    science_home, monkeypatch
):
    from hashlib import sha256
    from run_agent import AIAgent
    from hermes_cli.plugins import discover_plugins
    from tools.code_kernel import shutdown_all_kernels
    from plugins.boltzmann import auth, onboarding, model_client, model_context
    from plugins.boltzmann.authentication import AuthenticationResult
    from plugins.boltzmann.specialists.snapshots import capture
    from plugins.boltzmann.specialists.runs import history
    from science_layer.subagent_package_view import entrypoints
    from science_layer.subagent_package_catalog import catalog

    monkeypatch.setattr(
        onboarding,
        "authenticate_api_key",
        lambda key: AuthenticationResult(True, "fixture"),
    )
    monkeypatch.setattr(auth, "validate_api_key", lambda key: True)
    monkeypatch.setattr(
        model_context,
        "model_limits",
        lambda model: model_context.ModelLimits(131072, 4096, "fixture"),
    )
    monkeypatch.setattr(
        "tools.code_execution_tool._load_config",
        lambda: {"mode": "project", "timeout": 30},
    )
    active = {}
    requests = []
    fixture_errors = []

    def checked_response(request):
        body = json.loads(request.content)
        requests.append(body)
        assert (
            request.headers["Authorization"]
            == "Bearer transcriptomics-" + active["profile"]
        )
        tools = {row["function"]["name"] for row in body.get("tools", [])}
        assert not tools & {
            "boltzmann_submit",
            "sci_specialist_run",
            "web_search",
            "web_extract",
        }
        prior = [row for row in body["messages"] if row["role"] == "tool"]
        if not prior:
            calls = [
                ("read_file", {"path": str(active["task"])}),
                ("read_file", {"path": str(active["csv"])}),
            ]
        elif len(prior) == 2:
            calls = [("execute_code", {"code": active["code"]})]
        elif len(prior) == 3:
            code_result = json.loads(prior[-1]["content"])
            assert code_result["status"] == "success", code_result
            assert set(code_result["files_modified"]) == {
                str(active["output"] / "inspection.json"),
                str(active["output"] / "report.md"),
            }
            calls = [
                ("read_file", {"path": str(active["output"] / file)})
                for file in ("inspection.json", "report.md")
            ]
        else:
            calls = []
            summary = json.dumps(
                json.loads((active["output"] / "inspection.json").read_text()),
                sort_keys=True,
            )
            message = {
                "role": "assistant",
                "content": "Computed descriptive inspection only; both requested artifacts were written and read back. "
                + summary,
            }
        if calls:
            tool_calls = []
            for index, (name, args) in enumerate(calls):
                if name not in tools:
                    args, name = {"name": name, "arguments": args}, "tool_call"
                tool_calls.append(
                    {
                        "id": "csv-" + str(len(requests)) + "-" + str(index),
                        "type": "function",
                        "function": {"name": name, "arguments": json.dumps(args)},
                    }
                )
            message = {"role": "assistant", "tool_calls": tool_calls}
        return httpx.Response(
            200,
            json={
                "id": "csv-fixture",
                "object": "chat.completion",
                "created": 1,
                "model": body["model"],
                "choices": [
                    {
                        "index": 0,
                        "message": message,
                        "finish_reason": "tool_calls" if calls else "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 250,
                    "completion_tokens": 30,
                    "total_tokens": 280,
                },
            },
        )

    def respond(request):
        try:
            return checked_response(request)
        except (AssertionError, KeyError, ValueError) as exc:
            fixture_errors.append(repr(exc))
            return httpx.Response(
                400,
                json={
                    "error": {
                        "message": "Controlled fixture: " + repr(exc),
                        "type": "invalid_request_error",
                    }
                },
            )

    original = model_client.BoltzmannClient.__init__

    def initialize(self, **kw):
        kw["http_client"] = httpx.Client(transport=httpx.MockTransport(respond))
        original(self, **kw)

    monkeypatch.setattr(model_client.BoltzmannClient, "__init__", initialize)
    with package("transcriptomics") as source:
        # Only the maintainer reads expected values; they never enter a model/code request.
        expected = json.loads((source / "tests/expected.json").read_text())[
            "expected_observations_by_fixture"
        ]
        assert "transcriptomics" in entrypoints(catalog())
        for label in ("a", "b", "a"):
            home = science_home / label
            home.mkdir(exist_ok=True)
            with profile_scope(home):
                update_config(
                    lambda cfg: cfg.update(
                        model={"provider": "boltzmann_models", "default": "codex"},
                        plugins={"enabled": ["boltzmann"]},
                        platform_toolsets={
                            "cli": [
                                "file",
                                "skills",
                                "terminal",
                                "code_execution",
                                "science_specialists",
                            ]
                        },
                        agent={"auto_recovery_cycles": 0},
                        compression={"enabled": False},
                        delegation={"max_spawn_depth": 3, "prefix_stagger_seconds": 0},
                        auxiliary={
                            "title_generation": {"model_upgrade_enabled": False}
                        },
                    )
                )
                if not store.inventory()[0]:
                    frozen = capture("before-transcriptomics-install")
                    pending = install(
                        "transcriptomics",
                        home,
                        None,
                        UI(defer=True),
                        name="expression-inspector",
                    )
                    assert not pending.enabled and "python_core" in json.dumps(
                        pending.package_info["missing"]
                    )
                    item = install(
                        "transcriptomics", home, None, UI(), name="expression-inspector"
                    )
                    assert item.enabled and item.automatic and not item.children, (
                        item.package_info
                    )
                    assert (
                        item.package_info["id"] == "transcriptomics"
                        and item.package_info["version"] == "1.0.0"
                    )
                    assert item.timeout_seconds == 1800
                    assert capture("before-transcriptomics-install") == frozen
                    assert "expression-inspector" in capture(
                        "after-transcriptomics-install"
                    )
                    assert not (
                        home / ".env"
                    ).exists()  # Package setup itself requires no Boltzmann account.
                onboarding.login(token="transcriptomics-" + label)
                for fixture in ("sample", "second"):
                    inputs = home / "inputs" / fixture
                    inputs.mkdir(parents=True, exist_ok=True)
                    task = inputs / ("task-" + fixture + ".md")
                    data = inputs / (fixture + ".csv")
                    task.write_bytes((source / "tests" / task.name).read_bytes())
                    data.write_bytes((source / "tests" / data.name).read_bytes())
                    before = sha256(data.read_bytes()).hexdigest()
                    output = home / "outputs" / fixture
                    output.mkdir(parents=True, exist_ok=True)
                    code = r"""import csv,json
from pathlib import Path
from collections import defaultdict
source=Path(SOURCE)
output=Path(OUTPUT)
with source.open(newline='') as stream:
 reader=csv.DictReader(stream);columns=list(reader.fieldnames);rows=list(reader)
cells=defaultdict(set);sums=defaultdict(lambda:defaultdict(int))
for row in rows:
 cells[row['condition']].add(row['cell_id']);sums[row['condition']][row['gene']]+=int(row['count'])
result={'columns':columns,'data_rows':len(rows),'unique_cells':len({row['cell_id'] for row in rows}),
 'genes':sorted({row['gene'] for row in rows}),'cells_per_condition':{key:len(value) for key,value in cells.items()},
 'all_counts_nonnegative_integers':all(row['count'].isdigit() for row in rows),
 'sum_counts_by_condition_and_gene':{key:dict(value) for key,value in sums.items()},
 'interpretation_limit':'Synthetic descriptive checks only. No biological annotation, clustering, inferential differential expression or scientific conclusion is justified.'}
inspection=output/'inspection.json';report=output/'report.md'
inspection.write_text(json.dumps(result,indent=2))
report.write_text('Method: CSV inspection using Python standard library.\nResults: '+json.dumps(result,sort_keys=True)+'\nLimitations: '+result['interpretation_limit'])
print(json.dumps({'files_modified':[str(inspection),str(report)],'observations':result}))
""".replace("SOURCE", repr(str(data))).replace("OUTPUT", repr(str(output)))
                    compile(code, "<synthetic CSV inspection>", "exec")
                    active.update(
                        profile=label, task=task, csv=data, output=output, code=code
                    )
                    discover_plugins(force=True)
                    parent = AIAgent(
                        provider="boltzmann_models",
                        model="codex",
                        api_key="transcriptomics-" + label,
                        enabled_toolsets=["file", "terminal", "code_execution", "science_specialists"],
                        platform="cli",
                        quiet_mode=True,
                        skip_memory=True,
                        skip_context_files=True,
                        skip_background_review=True,
                        max_tokens=2048,
                        max_iterations=8,
                    )
                    try:
                        parent._current_turn_id = label + "-" + fixture
                        parent._sci_specialist_user_request = (
                            "Follow "
                            + str(task)
                            + "; inspect only "
                            + str(data)
                            + "; write requested outputs to "
                            + str(output)
                        )
                        result = json.loads(
                            runtime.run(
                                "expression-inspector",
                                parent._sci_specialist_user_request,
                                parent_agent=parent,
                            )
                        )
                        assert not fixture_errors, fixture_errors
                        assert result["results"][0]["status"] == "completed", result
                        observed = json.loads((output / "inspection.json").read_text())
                        for key, value in expected[data.name].items():
                            if key != "interpretation_limit":
                                assert observed[key] == value, (
                                    key,
                                    observed[key],
                                    value,
                                )
                        report = (output / "report.md").read_text()
                        assert json.dumps(observed, sort_keys=True) in report
                        assert sha256(data.read_bytes()).hexdigest() == before
                        effects = result["results"][0]["recorded_effects"]
                        assert any(
                            row.get("path") == str(output / "inspection.json")
                            and row.get("producer_tool") == "execute_code"
                            for row in effects
                        )
                        runs = [
                            row
                            for row in history()
                            if row["run_id"] == result["run_id"]
                        ]
                        assert len(runs) == 1 and runs[0]["status"] == "completed"
                        assert (
                            runtime.exact_report(
                                "rewritten",
                                session_id=parent.session_id,
                                turn_id=parent._current_turn_id,
                            )
                            == result["results"][0]["summary"]
                        )
                    finally:
                        parent.close()
                        shutdown_all_kernels()
