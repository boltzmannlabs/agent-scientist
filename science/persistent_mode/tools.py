"""Tool schemas and handlers for the persistent_mode plugin."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import time
from typing import Any, Callable

from .state import PersistentStore, format_status
from .verify import run_verify_command

TeamWorkerFn = Callable[[dict[str, Any]], dict[str, Any]]


def _session_id_from_kwargs(kwargs: dict[str, Any]) -> str:
    for key in ("session_id", "session_key"):
        val = kwargs.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return os.environ.get("SCI_SESSION_ID", "").strip() or "default"


def _json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, indent=2)


def _default_team_worker(ctx: Any) -> TeamWorkerFn:
    """Default read-only worker using PluginContext.llm when available."""

    def _run_task(task: dict[str, Any]) -> dict[str, Any]:
        task_id = str(task.get("id", "task"))
        prompt = str(task.get("prompt", "")).strip()
        if not prompt:
            return {"id": task_id, "ok": False, "needs_attention": True, "error": "Empty task prompt."}
        llm = getattr(ctx, "llm", None) if ctx is not None else None
        if llm is not None and hasattr(llm, "complete"):
            try:
                system_prompt = (
                    "You are a read-only analysis worker inside Agent Scientist persistent_mode. "
                    "Do not claim to modify files or run destructive actions. Return a concise, factual report."
                )
                result = llm.complete(prompt=prompt, system=system_prompt)
                text = result if isinstance(result, str) else getattr(result, "text", str(result))
                return {"id": task_id, "ok": True, "needs_attention": False, "report": text, "read_only": True}
            except Exception as exc:
                return {"id": task_id, "ok": False, "needs_attention": True, "error": str(exc), "read_only": True}
        return {
            "id": task_id,
            "ok": False,
            "needs_attention": True,
            "error": "No LLM worker backend is available in this runtime context.",
            "read_only": True,
        }

    return _run_task


def build_tool_specs(
    store: PersistentStore,
    *,
    ctx: Any = None,
    team_worker: TeamWorkerFn | None = None,
) -> list[dict[str, Any]]:
    """Return the 8 persistent_* tool registrations bound to *store*."""
    worker_fn = team_worker or _default_team_worker(ctx)

    def handle_start(args: dict[str, Any], **kwargs: Any) -> str:
        sid = _session_id_from_kwargs(kwargs)
        state, err = store.start(
            sid,
            str(args.get("objective", "")),
            max_rounds=args.get("max_rounds"),
            max_minutes=args.get("max_minutes"),
            max_agents=args.get("max_agents"),
        )
        if err or state is None:
            return _json({"ok": False, "error": err or "Unable to start persistent mode."})
        return _json({"ok": True, "state": state.to_dict(), "summary_text": format_status(state)})

    def handle_finish(args: dict[str, Any], **kwargs: Any) -> str:
        sid = _session_id_from_kwargs(kwargs)
        summary = str(args.get("summary", "")).strip()
        if not summary:
            return _json({"ok": False, "error": "A non-empty summary is required to finish persistent mode."})
        state = store.get(sid)
        if state.status != "active":
            return _json({"ok": False, "error": f"Cannot finish: persistent mode is currently '{state.status}'."})

        if state.verify_command:
            rem_secs = state.remaining_seconds()
            if rem_secs <= 0:
                store.pause(sid, reason="time-limit")
                return _json({"ok": False, "paused": True, "error": "Wall-clock budget expired before verification."})
            timeout = min(float(store.config.verify_timeout_seconds), max(1.0, rem_secs))
            cwd = kwargs.get("cwd") or os.getcwd()
            result = run_verify_command(
                state.verify_command,
                cwd=cwd,
                timeout_seconds=timeout,
                max_output_chars=store.config.verify_output_max_chars,
            )
            result_dict = result.to_dict()
            if result.status == "passed":
                done_state = store.mark_done(sid, summary, last_verify=result_dict)
                return _json({"ok": True, "verified": True, "verify": result_dict, "state": done_state.to_dict()})
            updated = store.record_verify_outcome(sid, result_dict, pause_on_infra_failure=True)
            return _json({
                "ok": False,
                "verified": False,
                "verify": result_dict,
                "state": updated.to_dict(),
                "error": result.error or "Verification failed; persistent run remains active.",
            })

        done_state = store.mark_done(sid, summary)
        return _json({"ok": True, "verified": False, "state": done_state.to_dict()})

    def handle_pause(args: dict[str, Any], **kwargs: Any) -> str:
        sid = _session_id_from_kwargs(kwargs)
        state, err = store.pause(sid, reason=str(args.get("reason") or "paused"))
        if err or state is None:
            return _json({"ok": False, "error": err})
        return _json({"ok": True, "state": state.to_dict()})

    def handle_resume(args: dict[str, Any], **kwargs: Any) -> str:
        sid = _session_id_from_kwargs(kwargs)
        state, err = store.resume(sid)
        if err or state is None:
            return _json({"ok": False, "error": err})
        return _json({"ok": True, "state": state.to_dict()})

    def handle_stop(args: dict[str, Any], **kwargs: Any) -> str:
        sid = _session_id_from_kwargs(kwargs)
        state, err = store.stop(sid, reason=str(args.get("reason") or "stopped"))
        if err or state is None:
            return _json({"ok": False, "error": err})
        return _json({"ok": True, "state": state.to_dict()})

    def handle_status(args: dict[str, Any], **kwargs: Any) -> str:
        sid = _session_id_from_kwargs(kwargs)
        state = store.get(sid)
        return _json({"ok": True, "state": state.to_dict(), "summary_text": format_status(state)})

    def handle_wait(args: dict[str, Any], **kwargs: Any) -> str:
        sid = _session_id_from_kwargs(kwargs)
        state = store.get(sid)
        if state.status != "active":
            return _json({"ok": False, "error": f"persistent_wait requires an active run (status: '{state.status}')."})
        raw_seconds = args.get("seconds", 1)
        try:
            requested = float(raw_seconds)
        except (TypeError, ValueError):
            return _json({"ok": False, "error": "seconds must be a positive number."})
        if requested <= 0:
            return _json({"ok": False, "error": "seconds must be greater than 0."})
        rem = state.remaining_seconds()
        if rem <= 0:
            store.pause(sid, reason="time-limit")
            return _json({"ok": False, "woke_early": True, "error": "Wall-clock deadline already reached."})
        effective = min(requested, float(store.config.wait_max_seconds), rem)
        event = store.get_wake_event(sid)
        start = time.monotonic()
        woke_early = event.wait(timeout=effective)
        elapsed = round(time.monotonic() - start, 3)
        latest = store.get(sid)
        return _json({
            "ok": True,
            "requested_seconds": requested,
            "effective_seconds": round(effective, 3),
            "waited_seconds": elapsed,
            "woke_early": woke_early,
            "reason": str(args.get("reason") or ""),
            "state": latest.to_dict(),
        })

    def handle_team(args: dict[str, Any], **kwargs: Any) -> str:
        sid = _session_id_from_kwargs(kwargs)
        raw_tasks = args.get("tasks")
        if not isinstance(raw_tasks, list) or not raw_tasks:
            return _json({"ok": False, "error": "tasks must be a non-empty list of {id, prompt} objects."})
        normalized: list[dict[str, Any]] = []
        for idx, item in enumerate(raw_tasks):
            if not isinstance(item, dict) or not str(item.get("prompt", "")).strip():
                return _json({"ok": False, "error": f"Task at index {idx} must be an object with a non-empty 'prompt'."})
            normalized.append({
                "id": str(item.get("id") or f"task-{idx + 1}"),
                "prompt": str(item["prompt"]).strip(),
                "read_only": True,
            })

        agents_left, err = store.consume_team_agents(sid, len(normalized))
        if err:
            return _json({"ok": False, "agents_left": agents_left, "error": err})

        req_parallel = args.get("max_parallel")
        try:
            parallel = int(req_parallel) if req_parallel is not None else store.config.max_parallel_agents
        except (TypeError, ValueError):
            parallel = store.config.max_parallel_agents
        parallel = max(1, min(parallel, store.config.max_parallel_agents, len(normalized)))

        reports: list[dict[str, Any]] = []
        with ThreadPoolExecutor(max_workers=parallel) as pool:
            futures = {pool.submit(worker_fn, task): task for task in normalized}
            for fut in as_completed(futures):
                task = futures[fut]
                try:
                    rep = fut.result()
                    if not isinstance(rep, dict):
                        rep = {"id": task["id"], "ok": True, "needs_attention": False, "report": str(rep)}
                except Exception as exc:
                    rep = {"id": task["id"], "ok": False, "needs_attention": True, "error": str(exc)}
                rep.setdefault("id", task["id"])
                rep["read_only"] = True
                reports.append(rep)

        reports.sort(key=lambda r: [t["id"] for t in normalized].index(r["id"]) if r["id"] in [t["id"] for t in normalized] else 0)
        needs_attention = any(bool(r.get("needs_attention")) or not r.get("ok", True) for r in reports)
        return _json({
            "ok": True,
            "needs_attention": needs_attention,
            "agents_left": agents_left,
            "reports": reports,
        })

    return [
        {
            "name": "persistent_start",
            "description": "Start a bounded autonomous persistent-mode run for a multi-step objective.",
            "schema": {
                "name": "persistent_start",
                "description": "Start a bounded autonomous persistent-mode run for a multi-step objective.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "objective": {"type": "string", "description": "Clear goal for the persistent run."},
                        "max_rounds": {"type": "integer", "description": "Optional round cap (clamped to configured ceiling)."},
                        "max_minutes": {"type": "integer", "description": "Optional wall-clock budget in minutes (clamped)."},
                        "max_agents": {"type": "integer", "description": "Optional read-only team worker budget (clamped)."},
                    },
                    "required": ["objective"],
                },
            },
            "handler": handle_start,
        },
        {
            "name": "persistent_finish",
            "description": "Complete the active persistent run. If an operator verification command is configured, it must exit 0.",
            "schema": {
                "name": "persistent_finish",
                "description": "Complete the active persistent run. Runs operator verification gate if configured.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "summary": {"type": "string", "description": "Concise summary of verified results."},
                    },
                    "required": ["summary"],
                },
            },
            "handler": handle_finish,
        },
        {
            "name": "persistent_pause",
            "description": "Pause the active persistent run and hand control back to the user.",
            "schema": {
                "name": "persistent_pause",
                "description": "Pause the active persistent run.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "reason": {"type": "string", "description": "Why the run is pausing."},
                    },
                },
            },
            "handler": handle_pause,
        },
        {
            "name": "persistent_resume",
            "description": "Resume a paused persistent run if round and wall-clock budgets remain.",
            "schema": {
                "name": "persistent_resume",
                "description": "Resume a paused persistent run.",
                "parameters": {"type": "object", "properties": {}},
            },
            "handler": handle_resume,
        },
        {
            "name": "persistent_stop",
            "description": "Permanently stop the active or paused persistent run.",
            "schema": {
                "name": "persistent_stop",
                "description": "Permanently stop the persistent run.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "reason": {"type": "string", "description": "Optional stop reason."},
                    },
                },
            },
            "handler": handle_stop,
        },
        {
            "name": "persistent_status",
            "description": "Inspect the current persistent run status, budgets, and operator verification gate.",
            "schema": {
                "name": "persistent_status",
                "description": "Return current persistent mode state and remaining budgets.",
                "parameters": {"type": "object", "properties": {}},
            },
            "handler": handle_status,
        },
        {
            "name": "persistent_wait",
            "description": "Sleep interruptibly for a bounded duration (e.g., while waiting on an external job or server).",
            "schema": {
                "name": "persistent_wait",
                "description": "Interruptible bounded sleep during an active persistent run.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "seconds": {"type": "number", "description": "Duration in seconds (clamped to ceiling & remaining budget)."},
                        "reason": {"type": "string", "description": "What the run is waiting for."},
                    },
                    "required": ["seconds"],
                },
            },
            "handler": handle_wait,
        },
        {
            "name": "persistent_team",
            "description": "Dispatch bounded parallel read-only analysis tasks charged against the run's agent budget.",
            "schema": {
                "name": "persistent_team",
                "description": "Run bounded parallel read-only tasks within the persistent run's max_agents budget.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "tasks": {
                            "type": "array",
                            "description": "List of read-only tasks ({id, prompt}).",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "id": {"type": "string"},
                                    "prompt": {"type": "string"},
                                },
                                "required": ["prompt"],
                            },
                        },
                        "max_parallel": {"type": "integer", "description": "Optional concurrency cap."},
                    },
                    "required": ["tasks"],
                },
            },
            "handler": handle_team,
        },
    ]
