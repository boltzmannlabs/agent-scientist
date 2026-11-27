# Scientific experiment approvals

Normal mode continues to use the native human-input form. SCI adds a purpose to
scientific questions; an unspecified purpose requires explicit approval.

In session YOLO mode:

| Purpose | Behavior |
| --- | --- |
| Missing input or proposed data change | Wait 120 seconds. On timeout only, use a supplied recommendation supported by a contract or the user's data. Without a supported recommendation, remain unanswered. |
| Partial validation, unverified uploaded reference, known execution uncertainty | Proceed under the session policy and retain the warning. Invalid inputs still fail validation. |
| Provider change or user-required approval | Require an explicit answer, with no automatic timeout. |

Cancellation, skipping, undelivered dialogs and dialog errors do not authorize a
recommendation. Policy decisions are stored as policy decisions, with no invented
user answer. Automatic experiment labels are metadata; they do not authorize
submission, input substitution or provider changes.

The SCI adapter overrides the existing `clarify` registration through Hermes's
plugin API. Native validation, form rendering, redaction, observer events and
answer mapping remain in use. A small generic runtime patch supplies a scoped
human-input timeout; scientific policy remains outside Hermes core. The form owns
its wait, so a generic tool deadline cannot cut short an explicit-approval dialog.

The callback adapter requires in-process plugin execution. When native isolated
plugin-host mode is explicitly selected, SCI leaves the native clarification tool
in place; the automatic scientific question policy is unavailable. The isolation
setting is never weakened automatically.

Changes to instruction/tool schemas take effect in a new conversation. These
rules do not modify a conversation's cached system prompt or grant a service key.

Controlled tests use fresh homes, synthetic secrets and simulated form outcomes.
They verify timeout selection rather than spending 120 real seconds for each
case. Terminal interaction evaluations separately exercise native main/side forms.
No scientific jobs are submitted by these checks.
