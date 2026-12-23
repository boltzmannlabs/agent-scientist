"""Operator `/persistent` slash command parser and dispatcher."""
from __future__ import annotations

import shlex
from typing import Any

from .state import PersistentStore, format_status

USAGE_TEXT = (
    "Usage: /persistent <subcommand>\n"
    "  status                                          Show current persistent run status\n"
    "  start [-r N] [-m M] [-a K] <objective>          Start a bounded persistent run\n"
    "  verify [<command> | off]                        View, set, or clear operator-only verify command\n"
    "  pause [reason]                                  Pause the active run\n"
    "  resume                                          Resume a paused run\n"
    "  stop [reason]                                   Stop the active or paused run\n"
)


def _parse_start_args(rest: str) -> tuple[str, dict[str, int | None], str | None]:
    try:
        tokens = shlex.split(rest)
    except ValueError as exc:
        return "", {}, f"Invalid arguments: {exc}"

    opts: dict[str, int | None] = {"max_rounds": None, "max_minutes": None, "max_agents": None}
    objective_parts: list[str] = []
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if tok in ("-r", "--rounds", "-m", "--minutes", "-a", "--agents"):
            if idx + 1 >= len(tokens):
                return "", {}, f"Option {tok} requires an integer value."
            try:
                val = int(tokens[idx + 1])
            except ValueError:
                return "", {}, f"Option {tok} expects an integer, got {tokens[idx + 1]!r}."
            if tok in ("-r", "--rounds"):
                opts["max_rounds"] = val
            elif tok in ("-m", "--minutes"):
                opts["max_minutes"] = val
            else:
                opts["max_agents"] = val
            idx += 2
            continue
        objective_parts.append(tok)
        idx += 1
    return " ".join(objective_parts).strip(), opts, None


def make_command_handler(store: PersistentStore):
    """Create the `/persistent` slash command handler bound to *store*."""

    def handle_persistent_command(
        raw_args: str = "",
        *,
        session_id: str = "",
        session_key: str = "",
        platform: str = "",
        source: str = "",
    ) -> str:
        sid = (session_id or session_key or "default").strip() or "default"
        text = (raw_args or "").strip()
        if not text or text == "status":
            return format_status(store.get(sid))

        parts = text.split(None, 1)
        sub = parts[0].lower()
        rest = parts[1].strip() if len(parts) > 1 else ""

        if sub in ("help", "-h", "--help"):
            return USAGE_TEXT

        if sub == "start":
            objective, opts, err = _parse_start_args(rest)
            if err:
                return f"Error: {err}\n{USAGE_TEXT}"
            state, start_err = store.start(
                sid,
                objective,
                max_rounds=opts["max_rounds"],
                max_minutes=opts["max_minutes"],
                max_agents=opts["max_agents"],
            )
            if start_err or state is None:
                return f"Error: {start_err}"
            return f"Started persistent mode.\n{format_status(state)}"

        if sub == "verify":
            if not rest:
                state = store.get(sid)
                if state.verify_command:
                    return f"Operator verification command: {state.verify_command}"
                return "Operator verification command is not set. Use `/persistent verify <command>` to set one."
            if rest.lower() == "off":
                store.set_verify_command(sid, None)
                return "Cleared operator verification command."
            store.set_verify_command(sid, rest)
            return f"Set operator-only verification command: {rest}"

        if sub == "pause":
            state, err = store.pause(sid, reason=rest or "operator-paused")
            if err or state is None:
                return f"Error: {err}"
            return f"Paused persistent mode.\n{format_status(state)}"

        if sub == "resume":
            state, err = store.resume(sid)
            if err or state is None:
                return f"Error: {err}"
            return f"Resumed persistent mode.\n{format_status(state)}"

        if sub == "stop":
            state, err = store.stop(sid, reason=rest or "operator-stopped")
            if err or state is None:
                return f"Error: {err}"
            return f"Stopped persistent mode.\n{format_status(state)}"

        return f"Unknown subcommand {sub!r}.\n{USAGE_TEXT}"

    return handle_persistent_command
