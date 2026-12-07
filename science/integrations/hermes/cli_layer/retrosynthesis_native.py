"""Native child entry for the pinned external workflow's isolated controller."""

import json
from pathlib import Path
import sys
from contextlib import redirect_stdout, redirect_stderr


def run_helper():
    raw = sys.stdin.buffer.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("Native helper request exceeds limit")
    request = json.loads(raw)
    if request.get("role") != "route-proposer":
        raise ValueError("Only the reviewed route-proposer role is supported")
    from hermes_constants import get_hermes_home
    from plugins.boltzmann.specialists.runtime import run
    from plugins.boltzmann.specialists.runs import history
    from plugins.boltzmann.specialists.snapshots import capture
    from plugins.boltzmann.specialists.store import validate_name
    from run_agent import AIAgent

    if get_hermes_home().resolve() != Path(request["sci_home"]).resolve():
        raise ValueError("Native owning profile mismatch")
    folder = Path(request["receipt_dir"])
    name = request.get("specialist_name", "route-proposer")
    validate_name(name)
    before = {row["run_id"] for row in history()}
    with (
        (folder / "native-runtime.log").open("w") as log,
        redirect_stdout(log),
        redirect_stderr(log),
    ):
        settings = dict(
            model=request["model"],
            provider=request["provider"],
            enabled_toolsets=["science_specialists", "retrosynthesis_specialists"],
            platform="cli",
            quiet_mode=True,
            skip_context_files=True,
            skip_memory=True,
            skip_background_review=True,
            max_iterations=2,
            max_tokens=4096,
        )
        if request.get("timeout_seconds") is not None:
            settings["run_budget_seconds"] = request["timeout_seconds"]
        parent = AIAgent(**settings)
        try:
            parent._sci_specialist_snapshot = capture(parent.session_id)
            definition = parent._sci_specialist_snapshot.get(name)
            if definition is None:
                raise ValueError("Reviewed saved specialist is unavailable")
            (folder / "saved-instructions.json").write_text(
                json.dumps(
                    {
                        "role": definition.name,
                        "revision": definition.revision,
                        "instructions": definition.instructions,
                    }
                )
            )
            dispatched = json.loads(
                run(name, request["goal"], delivery="intermediate", parent_agent=parent)
            )
            records = [
                row
                for row in history()
                if row["run_id"] not in before
                and row["run_id"] == dispatched.get("run_id")
            ]
            rows = dispatched.get("results", [])
            if len(rows) != 1 or len(records) != 1:
                raise ValueError("Native workflow requires one exact recorded child")
            rows[0].update(run_id=dispatched["run_id"], specialist=name)
            (folder / "native-dispatch.json").write_text(
                json.dumps(dispatched, default=str)
            )
            (folder / "native-runs.json").write_text(json.dumps(records, default=str))
            # Pure backend validation binds the summary to the actual run/model/provider.
            from retro_specialists.native_pipeline import _authoritative_result

            result = _authoritative_result(rows[0], records, request["goal"], name)
        finally:
            parent.close()
    sys.stdout.write(json.dumps(result, allow_nan=False, default=str))
