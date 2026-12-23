"""Persistent mode plugin for Agent Scientist.

Ported from MiaAI-Lab/omp-persistent-mode (MIT) to Agent Scientist's native Python
plugin architecture: 8 ``persistent_*`` tools, ``/persistent`` operator command,
``pre_verify`` continuation hook, restart-safe state persistence, and operator-only
verification gates.
"""
from __future__ import annotations

from typing import Any, Mapping

from .commands import make_command_handler
from .config import resolve_config
from .state import PersistentStore, build_round_prompt
from .tools import build_tool_specs

_SYSTEM_PROMPT_BASE = (
    "<persistent_mode>\n"
    "You have access to `persistent_*` tools for bounded autonomous multi-round execution:\n"
    "- Use `persistent_start(objective, ...)` only when the user asks for an autonomous/persistent run or `/persistent start` was invoked.\n"
    "- While a persistent run is ACTIVE, keep making concrete progress across rounds until the objective is truly complete, then call `persistent_finish(summary=...)`.\n"
    "- If an operator verification gate was configured via `/persistent verify <cmd>`, you cannot modify or bypass it; `persistent_finish` runs it and only succeeds on exit 0.\n"
    "- Use `persistent_pause(reason=...)` if blocked on user input, `persistent_wait(seconds=...)` for bounded polling waits, and `persistent_team(tasks=...)` for read-only parallel checks.\n"
    "</persistent_mode>"
)


def _extract_session_id(payload: Mapping[str, Any] | None = None, **kwargs: Any) -> str:
    sources = [kwargs]
    if isinstance(payload, Mapping):
        sources.append(payload)
    for src in sources:
        for key in ("session_id", "session_key"):
            val = src.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    return "default"


def register(ctx: Any) -> PersistentStore:
    """Register persistent_mode tools, /persistent command, hooks, and prompt section."""
    config = resolve_config(ctx)
    store = PersistentStore(config=config)

    for spec in build_tool_specs(store, ctx=ctx):
        ctx.register_tool(
            name=spec["name"],
            toolset="persistent_mode",
            schema=spec["schema"],
            handler=spec["handler"],
            description=spec["description"],
        )

    ctx.register_command(
        "persistent",
        make_command_handler(store),
        description="Control bounded autonomous persistent mode (status|start|verify|pause|resume|stop)",
        args_hint="status | start [-r N] [-m M] [-a K] <objective> | verify [<cmd>|off] | pause | resume | stop",
    )

    def _on_pre_verify(**kwargs: Any) -> dict[str, Any] | None:
        sid = _extract_session_id(**kwargs)
        state = store.get(sid)
        if state.status != "active":
            return None
        updated, should_continue, _pause_reason = store.advance_round(sid)
        if not should_continue:
            return None
        return {"action": "continue", "message": build_round_prompt(updated)}

    def _on_post_tool_call(**kwargs: Any) -> None:
        sid = _extract_session_id(**kwargs)
        tool_name = str(kwargs.get("tool_name") or kwargs.get("name") or "")
        if tool_name.startswith("persistent_"):
            return
        result = kwargs.get("result")
        is_error = bool(kwargs.get("error") or kwargs.get("is_error"))
        if not is_error and isinstance(result, str) and '"error"' in result[:200] and '"ok": false' in result[:200].lower():
            is_error = True
        store.record_tool_outcome(sid, failed=is_error)

    def _on_loop_stopped(**kwargs: Any) -> None:
        sid = _extract_session_id(**kwargs)
        state = store.get(sid)
        if state.status == "active":
            reason = str(kwargs.get("reason") or "interrupted")
            store.pause(sid, reason=reason)

    def _on_session_reset(**kwargs: Any) -> None:
        sid = _extract_session_id(**kwargs)
        store.reset_session(sid)

    def _on_session_end(**kwargs: Any) -> None:
        sid = _extract_session_id(**kwargs)
        state = store.get(sid)
        if state.status == "active":
            store.pause(sid, reason="session-ended")

    ctx.register_hook("pre_verify", _on_pre_verify)
    ctx.register_hook("post_tool_call", _on_post_tool_call)
    ctx.register_hook("agent_loop_stopped", _on_loop_stopped)
    ctx.register_hook("on_session_reset", _on_session_reset)
    ctx.register_hook("on_session_end", _on_session_end)

    def _prompt_section(context: Mapping[str, Any]) -> str:
        sid = _extract_session_id(context)
        state = store.get(sid)
        if state.status == "active":
            return _SYSTEM_PROMPT_BASE + "\n" + build_round_prompt(state)
        return _SYSTEM_PROMPT_BASE

    ctx.register_system_prompt_section(
        "persistent_mode",
        _prompt_section,
        position="after_memory",
        max_chars=1600,
    )
    return store


__all__ = ["register", "PersistentStore"]
