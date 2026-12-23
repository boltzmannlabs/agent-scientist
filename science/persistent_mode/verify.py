"""Operator-only verification command runner for persistent_mode."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import subprocess
import time
from typing import Any


@dataclass(frozen=True)
class VerifyResult:
    """Structured outcome of running an operator-configured verification command."""

    status: str  # "passed" | "failed" | "verify-failed"
    exit_code: int | None
    stdout: str
    stderr: str
    timed_out: bool
    error: str | None
    duration_ms: int
    command: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _truncate(text: str | None, max_chars: int) -> str:
    if not text:
        return ""
    if len(text) <= max_chars:
        return text
    keep = max(64, max_chars - 40)
    return text[:keep] + f"\n... [truncated {len(text) - keep} chars]"


def run_verify_command(
    command: str,
    *,
    cwd: str | Path | None = None,
    timeout_seconds: float = 30.0,
    max_output_chars: int = 4000,
) -> VerifyResult:
    """Execute the operator's verification command with bounded time and output.

    Exit classification:
    - exit 0 -> ``passed``
    - timeout, OSError, or exit 126/127 (non-executable / command not found) -> ``verify-failed``
    - other non-zero exit -> ``failed`` (model may fix and retry ``persistent_finish``)
    """
    cleaned = (command or "").strip()
    if not cleaned:
        return VerifyResult(
            status="verify-failed",
            exit_code=None,
            stdout="",
            stderr="",
            timed_out=False,
            error="Verification command is empty.",
            duration_ms=0,
            command=cleaned,
        )

    effective_timeout = max(0.5, float(timeout_seconds))
    start = time.monotonic()
    try:
        completed = subprocess.run(
            cleaned,
            shell=True,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            timeout=effective_timeout,
        )
    except subprocess.TimeoutExpired as exc:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        stdout = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return VerifyResult(
            status="verify-failed",
            exit_code=None,
            stdout=_truncate(stdout, max_output_chars),
            stderr=_truncate(stderr, max_output_chars),
            timed_out=True,
            error=f"Verification command timed out after {effective_timeout:.1f}s.",
            duration_ms=elapsed_ms,
            command=cleaned,
        )
    except OSError as exc:
        elapsed_ms = int((time.monotonic() - start) * 1000)
        return VerifyResult(
            status="verify-failed",
            exit_code=None,
            stdout="",
            stderr="",
            timed_out=False,
            error=f"Failed to spawn verification command: {exc}",
            duration_ms=elapsed_ms,
            command=cleaned,
        )

    elapsed_ms = int((time.monotonic() - start) * 1000)
    stdout = _truncate(completed.stdout, max_output_chars)
    stderr = _truncate(completed.stderr, max_output_chars)
    code = int(completed.returncode)
    if code == 0:
        status = "passed"
        error = None
    elif code in (126, 127):
        status = "verify-failed"
        error = f"Verification command could not execute (exit {code})."
    else:
        status = "failed"
        error = f"Verification command exited with status {code}."
    return VerifyResult(
        status=status,
        exit_code=code,
        stdout=stdout,
        stderr=stderr,
        timed_out=False,
        error=error,
        duration_ms=elapsed_ms,
        command=cleaned,
    )
