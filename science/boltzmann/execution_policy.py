"""Provide discovery and execution guidance for the authorized Boltzmann connector.

Plugin skills deliberately live outside the ordinary available-skills index.
The existing prompt-section API freezes this discovery guidance per session;
the execution gate still checks credentials independently on every call.
"""

from .auth import available


AUTHORIZED_EXECUTION_POLICY = """Boltzmann scientific execution routing

Authorized at session start; each call still checks permission.
Use references/tool-contracts.v1.json (also used by /boltzmann_tools). List scientific names by domain and module title, not the five connector helpers. Include all active entries for all-tools requests; separate on-hold and omit removed/ignored. No jobs/uploads for inventory; respect profile restrictions (membership is not readiness).

Follow cost-first routing (free -> key/trial -> paid Boltzmann) unless the user chooses Boltzmann or names a Boltzmann tool. When Boltzmann is selected, ALWAYS call boltzmann_find_tool(query=...) or job_name=... BEFORE boltzmann_upload or boltzmann_submit to get exact job_name, request_schema, file_rules, and input_limits rather than guessing. Load skill_view(name='boltzmann:tools') for workflow rules. Exact named-tool rule: when the user names a specific tool or algorithm (any spacing/casing/hyphens/underscores), resolve and call that exact tool; never silently substitute another. If retired/unavailable or parameters conflict, explain and ask via clarify. Plugin skills are outside the ordinary index. Discover deferred operations with tool_search and inspect schemas with tool_describe before tool_call. Follow the contract for validation, submission, status, and verification.

Collect missing scientific inputs via clarify when available (not plain text). Batch independent questions in one form; use documented choices for enums and open-ended fields for text/numbers/paths; never invent options; reuse provided inputs. If clarify is unavailable/undelivered, ask in plain text. An unanswered question is not approval; only a YOLO policy_response supplies supported defaults; explicit false keeps a validation gate.

If a Boltzmann workflow needs a missing skill, report the registration/activation issue; use /new after enabling tools, reload/restart stale gateway when idle, keep explicit disables. If the profile needs authorization, use /boltzmann_login. If blocked, explain why and get approval before switching providers unless already requested.

Submit once and retain the job ID; reuse existing equivalent jobs unless the user requests a rerun. Verify unknown outcomes before retrying. Verify actual artifacts/counts, report partial results, and never auto-submit a top-up job. Download artifacts with boltzmann_download (default persistent workspace/outputs, never tmp) unless another folder was requested; keep conversions there too.

For active requests needing outputs, work directly here (no delegation, no interim pending reply). After submission, call boltzmann_status with the same job_name and doc_id; it waits in the foreground until terminal state, error, or cancellation with no overall deadline. Then inspect artifacts. Cancelling the wait does not cancel the remote job; keep its ID. On status blocker, stop and report reason + job ID; treat outcome as unknown until confirmed; failed status never authorizes resubmission. On stop_polling=true, follow connector recovery guidance. Never guess endpoints/paths, write unapproved polling scripts, or inspect/expose credentials.
"""


def render_execution_policy(session_info):
    """Use the owning profile's local receipt, with no network or secret output."""
    if not available():
        return ""
    platform = str((session_info or {}).get("platform") or "").strip().lower()
    if platform in {"web", "desktop"}:
        return AUTHORIZED_EXECUTION_POLICY.replace(
            "If the profile needs authorization, use /boltzmann_login.",
            "If the profile needs authorization, connect it in the dashboard's Boltzmann tab.",
        )
    return AUTHORIZED_EXECUTION_POLICY
