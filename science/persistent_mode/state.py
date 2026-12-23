"""Per-session state machine and restart-safe disk persistence for persistent_mode."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import threading
import time
from typing import Any
import uuid

from .config import PersistentConfig, clamp_budget

VALID_STATUSES = frozenset({"idle", "active", "paused", "done", "stopped"})
_SAFE_SESSION_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _default_storage_dir() -> Path:
    home = os.environ.get("HERMES_HOME", "").strip()
    base = Path(home) if home else (Path.home() / ".sci")
    return base / "persistent_mode"


def _safe_session_filename(session_id: str) -> str:
    cleaned = _SAFE_SESSION_RE.sub("_", (session_id or "default").strip())[:96]
    return f"{cleaned or 'default'}.json"


def _active_goal_conflict(session_id: str) -> str | None:
    """Return a conflict message if Agent Scientist's native /goal mode is active."""
    try:
        from hermes_cli import goals as goals_mod  # type: ignore

        for attr in ("get_active_goal", "active_goal"):
            fn = getattr(goals_mod, attr, None)
            if callable(fn):
                try:
                    goal = fn(session_id)
                except TypeError:
                    goal = fn()
                if goal:
                    return "A native /goal session is already active; stop or finish /goal before starting persistent mode."
    except Exception:
        pass
    return None


@dataclass
class PersistentRunState:
    """Durable state for one session's persistent execution run."""

    session_id: str = "default"
    run_id: str = ""
    status: str = "idle"
    objective: str = ""
    verify_command: str | None = None
    round_number: int = 0
    max_rounds: int = 50
    max_minutes: int = 120
    started_at: float = 0.0
    deadline_at: float = 0.0
    consecutive_errors: int = 0
    max_consecutive_errors: int = 3
    agents_used: int = 0
    max_agents: int = 16
    pause_reason: str | None = None
    stop_reason: str | None = None
    summary: str | None = None
    last_verify: dict[str, Any] | None = None
    updated_at: float = field(default_factory=time.time)
    pid: int = field(default_factory=os.getpid)

    def remaining_rounds(self) -> int:
        return max(0, self.max_rounds - self.round_number)

    def remaining_seconds(self, now: float | None = None) -> float:
        if self.deadline_at <= 0:
            return 0.0
        current = time.time() if now is None else now
        return max(0.0, self.deadline_at - current)

    def remaining_agents(self) -> int:
        return max(0, self.max_agents - self.agents_used)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any], *, session_id: str) -> "PersistentRunState":
        known = {k: data[k] for k in cls.__dataclass_fields__ if k in data}
        known["session_id"] = session_id
        status = known.get("status", "idle")
        if status not in VALID_STATUSES:
            known["status"] = "idle"
        return cls(**known)


class PersistentStore:
    """Thread-safe, restart-safe manager for persistent mode sessions."""

    def __init__(self, *, storage_dir: Path | None = None, config: PersistentConfig | None = None):
        self._storage_dir = storage_dir
        self._config = config or PersistentConfig()
        self._lock = threading.RLock()
        self._states: dict[str, PersistentRunState] = {}
        self._wake_events: dict[str, threading.Event] = {}

    @property
    def config(self) -> PersistentConfig:
        return self._config

    @property
    def storage_dir(self) -> Path:
        return self._storage_dir if self._storage_dir is not None else _default_storage_dir()

    def _path_for(self, session_id: str) -> Path:
        return self.storage_dir / _safe_session_filename(session_id)

    def _save_locked(self, state: PersistentRunState) -> None:
        state.updated_at = time.time()
        state.pid = os.getpid()
        target = self._path_for(state.session_id)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(state.to_dict(), indent=2, sort_keys=True) + "\n"
        with NamedTemporaryFile("w", encoding="utf-8", dir=target.parent, prefix=".pm-", delete=False) as tmp:
            tmp.write(payload)
            tmp_path = Path(tmp.name)
        try:
            tmp_path.replace(target)
        finally:
            tmp_path.unlink(missing_ok=True)

    def _load_locked(self, session_id: str) -> PersistentRunState:
        key = (session_id or "default").strip() or "default"
        if key in self._states:
            return self._states[key]
        path = self._path_for(key)
        if path.is_file():
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                state = PersistentRunState.from_dict(raw, session_id=key)
                # Restart safety: never auto-resume an active loop in a fresh process.
                if state.status == "active" and state.pid != os.getpid():
                    state.status = "paused"
                    state.pause_reason = "restarted"
                    self._save_locked(state)
                self._states[key] = state
                return state
            except Exception:
                pass
        state = PersistentRunState(
            session_id=key,
            max_rounds=self._config.default_max_rounds,
            max_minutes=self._config.default_max_minutes,
            max_consecutive_errors=self._config.max_consecutive_errors,
            max_agents=self._config.max_team_agents,
        )
        self._states[key] = state
        return state

    def get(self, session_id: str = "default") -> PersistentRunState:
        with self._lock:
            return self._load_locked(session_id)

    def get_wake_event(self, session_id: str = "default") -> threading.Event:
        key = (session_id or "default").strip() or "default"
        with self._lock:
            evt = self._wake_events.get(key)
            if evt is None:
                evt = threading.Event()
                self._wake_events[key] = evt
            return evt

    def wake(self, session_id: str = "default") -> None:
        key = (session_id or "default").strip() or "default"
        with self._lock:
            evt = self._wake_events.get(key)
            if evt is not None:
                evt.set()

    def set_verify_command(self, session_id: str, command: str | None) -> PersistentRunState:
        """Operator-only setter for the verification gate command."""
        with self._lock:
            state = self._load_locked(session_id)
            cleaned = (command or "").strip()
            state.verify_command = cleaned or None
            state.last_verify = None
            self._save_locked(state)
            return state

    def start(
        self,
        session_id: str,
        objective: str,
        *,
        max_rounds: int | None = None,
        max_minutes: int | None = None,
        max_agents: int | None = None,
        now: float | None = None,
    ) -> tuple[PersistentRunState | None, str | None]:
        cleaned_obj = (objective or "").strip()
        if not cleaned_obj:
            return None, "An objective is required to start persistent mode."

        conflict = _active_goal_conflict(session_id)
        if conflict:
            return None, conflict

        with self._lock:
            state = self._load_locked(session_id)
            if state.status == "active":
                return None, "Persistent mode is already active in this session. Pause or stop it first."
            current = time.time() if now is None else now
            rounds = clamp_budget(
                max_rounds,
                default=self._config.default_max_rounds,
                ceiling=self._config.default_max_rounds,
            )
            minutes = clamp_budget(
                max_minutes,
                default=self._config.default_max_minutes,
                ceiling=self._config.default_max_minutes,
            )
            agents = clamp_budget(
                max_agents,
                default=self._config.max_team_agents,
                ceiling=self._config.max_team_agents,
            )
            # Preserve any operator-configured verify_command across starts.
            existing_verify = state.verify_command
            new_state = PersistentRunState(
                session_id=state.session_id,
                run_id=uuid.uuid4().hex[:12],
                status="active",
                objective=cleaned_obj,
                verify_command=existing_verify,
                round_number=1,
                max_rounds=rounds,
                max_minutes=minutes,
                started_at=current,
                deadline_at=current + minutes * 60.0,
                consecutive_errors=0,
                max_consecutive_errors=self._config.max_consecutive_errors,
                agents_used=0,
                max_agents=agents,
                pause_reason=None,
                stop_reason=None,
                summary=None,
                last_verify=None,
                updated_at=current,
                pid=os.getpid(),
            )
            self._states[state.session_id] = new_state
            self.get_wake_event(state.session_id).clear()
            self._save_locked(new_state)
            return new_state, None

    def pause(self, session_id: str, reason: str = "paused") -> tuple[PersistentRunState | None, str | None]:
        with self._lock:
            state = self._load_locked(session_id)
            if state.status != "active":
                return None, f"Cannot pause: persistent mode is currently '{state.status}'."
            state.status = "paused"
            state.pause_reason = (reason or "paused").strip()
            self._save_locked(state)
            self.wake(session_id)
            return state, None

    def resume(self, session_id: str, *, now: float | None = None) -> tuple[PersistentRunState | None, str | None]:
        with self._lock:
            state = self._load_locked(session_id)
            if state.status != "paused":
                return None, f"Cannot resume: persistent mode is currently '{state.status}'."
            current = time.time() if now is None else now
            if state.remaining_rounds() <= 0:
                return None, "Cannot resume: round budget is exhausted."
            if state.remaining_seconds(current) <= 0:
                return None, "Cannot resume: wall-clock deadline has expired."
            state.status = "active"
            state.pause_reason = None
            state.consecutive_errors = 0
            self.get_wake_event(session_id).clear()
            self._save_locked(state)
            return state, None

    def stop(self, session_id: str, reason: str = "stopped") -> tuple[PersistentRunState | None, str | None]:
        with self._lock:
            state = self._load_locked(session_id)
            if state.status not in {"active", "paused"}:
                return None, f"Cannot stop: persistent mode is currently '{state.status}'."
            state.status = "stopped"
            state.stop_reason = (reason or "stopped").strip()
            self._save_locked(state)
            self.wake(session_id)
            return state, None

    def mark_done(
        self,
        session_id: str,
        summary: str,
        *,
        last_verify: dict[str, Any] | None = None,
    ) -> PersistentRunState:
        with self._lock:
            state = self._load_locked(session_id)
            state.status = "done"
            state.summary = (summary or "").strip()
            state.last_verify = last_verify
            self._save_locked(state)
            self.wake(session_id)
            return state

    def record_verify_outcome(
        self,
        session_id: str,
        verify_dict: dict[str, Any],
        *,
        pause_on_infra_failure: bool = True,
    ) -> PersistentRunState:
        with self._lock:
            state = self._load_locked(session_id)
            state.last_verify = verify_dict
            if pause_on_infra_failure and verify_dict.get("status") == "verify-failed" and state.status == "active":
                state.status = "paused"
                state.pause_reason = "verify-failed"
                self.wake(session_id)
            self._save_locked(state)
            return state

    def record_tool_outcome(self, session_id: str, *, failed: bool) -> PersistentRunState | None:
        with self._lock:
            state = self._load_locked(session_id)
            if state.status != "active":
                return None
            if failed:
                state.consecutive_errors += 1
                if state.consecutive_errors >= state.max_consecutive_errors:
                    state.status = "paused"
                    state.pause_reason = f"consecutive-errors ({state.consecutive_errors})"
                    self.wake(session_id)
            else:
                state.consecutive_errors = 0
            self._save_locked(state)
            return state

    def consume_team_agents(self, session_id: str, count: int) -> tuple[int, str | None]:
        """Reserve *count* worker attempts against the run's max_agents budget."""
        with self._lock:
            state = self._load_locked(session_id)
            if state.status != "active":
                return 0, f"persistent_team requires an active persistent run (current status: '{state.status}')."
            if count <= 0:
                return state.remaining_agents(), "At least one task is required."
            if state.agents_used + count > state.max_agents:
                return state.remaining_agents(), (
                    f"Requested {count} team agent(s), but only {state.remaining_agents()} "
                    f"of {state.max_agents} remaining."
                )
            state.agents_used += count
            self._save_locked(state)
            return state.remaining_agents(), None

    def advance_round(self, session_id: str, *, now: float | None = None) -> tuple[PersistentRunState, bool, str | None]:
        """Advance to the next round when a turn ends without calling persistent_finish.

        Returns ``(state, should_continue, pause_reason)``.
        """
        with self._lock:
            state = self._load_locked(session_id)
            if state.status != "active":
                return state, False, None
            current = time.time() if now is None else now
            if state.remaining_seconds(current) <= 0:
                state.status = "paused"
                state.pause_reason = "time-limit"
                self._save_locked(state)
                return state, False, state.pause_reason
            if state.round_number >= state.max_rounds:
                state.status = "paused"
                state.pause_reason = "round-limit"
                self._save_locked(state)
                return state, False, state.pause_reason
            state.round_number += 1
            self._save_locked(state)
            return state, True, None

    def reset_session(self, session_id: str) -> None:
        with self._lock:
            key = (session_id or "default").strip() or "default"
            self.wake(key)
            self._states.pop(key, None)
            path = self._path_for(key)
            path.unlink(missing_ok=True)


def build_round_prompt(state: PersistentRunState, *, now: float | None = None) -> str:
    """Build the bounded continuation directive for the next persistent round."""
    rem_min = state.remaining_seconds(now) / 60.0
    verify_line = (
        f"Operator verification gate is configured (`{state.verify_command}`) and will run when you call `persistent_finish`."
        if state.verify_command
        else "No operator verification gate is configured."
    )
    return (
        "<persistent_round>\n"
        f"Run {state.run_id} is ACTIVE (round {state.round_number}/{state.max_rounds}, "
        f"{rem_min:.1f} min remaining, {state.remaining_agents()}/{state.max_agents} team agents left).\n"
        f"Objective: {state.objective}\n"
        f"{verify_line}\n"
        "Continue working autonomously toward the objective. "
        "When the objective is complete, call `persistent_finish(summary=...)`. "
        "If blocked on user input or an unrecoverable issue, call `persistent_pause(reason=...)`.\n"
        "</persistent_round>"
    )


def format_status(state: PersistentRunState, *, now: float | None = None) -> str:
    """Format a compact human-readable status summary for `/persistent status`."""
    lines = [f"Persistent mode: {state.status.upper()} (session: {state.session_id})"]
    if state.run_id:
        lines.append(f"  Run ID:     {state.run_id}")
    if state.objective:
        lines.append(f"  Objective:  {state.objective}")
    if state.status in {"active", "paused"}:
        rem_min = state.remaining_seconds(now) / 60.0
        lines.append(
            f"  Progress:   round {state.round_number}/{state.max_rounds} | "
            f"{rem_min:.1f} min left | {state.remaining_agents()}/{state.max_agents} team agents left"
        )
    if state.verify_command:
        lines.append(f"  Verify cmd: {state.verify_command} (operator-only)")
    else:
        lines.append("  Verify cmd: none")
    if state.pause_reason:
        lines.append(f"  Paused:     {state.pause_reason}")
    if state.stop_reason:
        lines.append(f"  Stopped:    {state.stop_reason}")
    if state.summary:
        lines.append(f"  Summary:    {state.summary}")
    return "\n".join(lines)
