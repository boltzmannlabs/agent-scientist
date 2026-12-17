"""Provide discovery and execution guidance for the authorized Boltzmann connector.

Plugin skills deliberately live outside the ordinary available-skills index.
The existing prompt-section API freezes this discovery guidance per session;
the execution gate still checks credentials independently on every call.
"""

from .auth import available


AUTHORIZED_EXECUTION_POLICY = """Boltzmann scientific execution routing

Authorized at session start; each call still checks permission.
Use references/tool-contracts.v1.json, also used by /boltzmann_tools.
List scientific names grouped by domain and module title, not the five connector helpers.
Include all active entries for all-tools requests; separate on-hold and omit removed/ignored.
No jobs/uploads for inventory. Respect profile restrictions; membership is not readiness.

For scientific execution, look for available tools and workflows that match
the user's inputs and requested outputs. Consider authorized Boltzmann tools
alongside other available options. Choose the best fit and honor an explicit
tool or platform choice when available and suitable.

When a Boltzmann workflow is selected, ALWAYS call boltzmann_find_tool(query=...)
(or job_name=...) BEFORE boltzmann_upload or boltzmann_submit so you get the exact
job_name, full request_schema, file_rules, and input_limits directly from the catalog
rather than guessing a module filename or relying on a truncated doc sheet. Load
skill_view(name='boltzmann:tools') for workflow rules. Exact named-tool rule:
whenever the user names or specifies a particular tool or algorithm (regardless of
spacing, casing, hyphens, or underscores), resolve and call that exact tool. Never
silently substitute a different tool from the same module or domain. If the named tool
is retired/unavailable or its schema genuinely conflicts with the user's parameters,
explain the conflict and ask via clarify instead of running another tool. Plugin skills
are outside the ordinary index. Discover deferred operations with tool_search and
inspect their schemas with tool_describe before using tool_call. Follow the contract
for validation, submission, status checks, and result verification.

Collect missing scientific inputs with the clarify tool when it is available in
an interactive session, not a plain-text list of questions. Batch independent
questions in one form. Use documented choices for enum fields and open-ended
questions for text, numbers and file paths; never invent scientific options.
Reuse inputs the user already provided.
If clarify is unavailable or undelivered, explain and ask in plain text.
An unanswered question is not an answer or approval; only a YOLO policy_response
can supply supported defaults.
Follow clarify's YOLO policy; explicit false keeps a requested validation gate.

If the selected Boltzmann workflow needs a skill that is missing from an
authorized profile, report the registration or activation problem for that
workflow. Start /new after enabling required tools. If gateway registration is
stale, reload it or restart the gateway when idle. Keep explicit skill
disables in effect. If the profile needs authorization, use /boltzmann_login.
If the selected workflow is blocked, explain why and get approval before
switching execution providers unless the user already requested the alternative.

Submit once and retain the job ID. If an equivalent job already exists, report
its status or reuse its results. Start another job only when the user explicitly
requests a rerun or a separate run. Verify an unknown submission outcome before
retrying. Verify actual artifacts and counts, report partial results, and never
automatically submit a top-up job.
Download final artifacts with boltzmann_download without output_folder unless
the user requested a location. Its default is the owning profile's persistent
workspace/outputs directory. Keep conversions there too, never in temporary
storage, and always report the full resolved absolute filesystem path for every
individual file (never `~`, relative paths, comma-grouped filenames, or bare
filenames under a folder heading) so the dashboard can link and preview each file.

For an active request needing outputs, work directly in this conversation. Do
not delegate it or return interim pending/running status. After submission, call
boltzmann_status with the same job_name and doc_id. That call waits in the
foreground, showing progress until a terminal state, status-check error or user
cancellation, with no overall queue deadline. Then check the returned artifacts.
No background monitor or continuation is started automatically. Cancelling the
wait does not cancel the remote scientific job; preserve its ID for later checks.

If the status tool returns a blocker, stop the current check and report the
reason and job ID. Treat the outcome as unknown unless the service confirms a
terminal state. When the user asks to check again, use the authorized connector
and the same job ID. A failed status check does not authorize a new submission.
On stop_polling=true, use the connector's recovery guidance. Get an explicit
request before investigating further. Avoid guessed endpoints, artifact paths,
unapproved polling scripts and credential inspection. Never expose credentials.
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
