"""Durable named-run receipts alongside the existing full delegation transcripts."""
from __future__ import annotations
import json
import os
from pathlib import Path
import time
from plugins.boltzmann.host import get_home, mkdir_private
from utils import atomic_json_write


def record(child, goal, result=None):
    policy = getattr(child, "_sci_specialist_policy", None)
    from plugins.boltzmann.specialists.policy import SpecialistPolicy
    if not isinstance(policy, SpecialistPolicy):
        return
    run_id = child._subagent_id
    root = Path(policy.home) / "subagent-runs"
    if root.is_symlink():
        raise ValueError("Run receipt directory must not be a symbolic link.")
    mkdir_private(root)
    path = root / f"{run_id}.json"
    if result is None:
        row = {"run_id": run_id, "specialist": policy.name, "revision": policy.revision,
               "goal": goal, "status": "queued", "started_at": time.time(), "pid": os.getpid(),
               "session_id": getattr(child, "session_id", None),
               "model": str(getattr(child, 'model', '') or ''),
               "provider": str(getattr(child, 'provider', '') or ''),
               "model_note": "This run keeps its assigned model/provider; parent model switches apply to new assignments.",
               "parent_session_id": getattr(child, "_parent_session_id", None),
               "transcript": getattr(child, "_live_transcript_path", None)}
    else:
        from plugins.boltzmann.specialists.results import assess_entry
        result = assess_entry(dict(result))
        row = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {"run_id": run_id, "specialist": policy.name}
        row.update({"status": result.get("status", "unknown"), "finished_at": time.time(),
                    "result": {k: v for k, v in result.items() if not k.startswith("_")}})
    from .assignment import evidence
    row.update(evidence(child))
    atomic_json_write(path, row, mode=0o600)


def history(home=None, *, active=None):
    from tools.delegate_tool_registry import list_active_subagents
    root = Path(home or get_home()) / "subagent-runs"
    if root.is_symlink():
        raise ValueError("Run receipt directory must not be a symbolic link.")
    active = {r["subagent_id"]: r for r in (list_active_subagents() if active is None else active)}
    rows = []
    for path in root.glob("*.json"):
        if path.is_symlink():
            continue
        row = json.loads(path.read_text(encoding="utf-8-sig"))
        if not row.get('run_id'):continue  # Assignment journals are shared evidence, not extra worker runs.
        if isinstance(row.get('result'), dict):
            from plugins.boltzmann.specialists.results import assess_entry
            result = row['result']
            if result.get('results'):
                result['results'] = [assess_entry(dict(entry)) for entry in result['results']]
                row['status'] = result['results'][0].get('status', row.get('status'))
            else:
                row['result'] = assess_entry(dict(result))
                row['status'] = row['result'].get('status', row.get('status'))
        if row.get("status") in {"queued", "running"}:
            live = active.get(row["run_id"])
            row["status"] = "running" if live else "unknown"
            if live:
                row["progress"] = {"current_tool": live.get('current_tool') or live.get('last_tool'),
                                   **{k: live.get(k) for k in ("iteration", "tool_count", "started_at")}}
            if not live:
                row["note"] = "No live worker is recorded here. It may have stopped or belong to another process; this is not proof a remote job stopped."
        rows.append(row)
    return sorted(rows, key=lambda r: r.get("started_at", 0), reverse=True)
