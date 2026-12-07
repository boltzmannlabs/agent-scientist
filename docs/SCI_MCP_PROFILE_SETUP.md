# ToolUniverse discovery during profile creation

The current managed connection offers individual research operations mapped to
the [standard scientific skills](TOOLUNIVERSE_SKILL_COMPATIBILITY.md). Discovery
lists their schemas. The owning profile grants access by saving the selected
tools. Use **Reconnect and edit tools** to review an older managed connection.

## Earlier discovery fix

The immediate failure after **Check connection** was an integration error:
SCI passed `cancel_event` to the pinned Hermes `_probe_single_server`, whose
signature did not support it. Python raised `TypeError` before starting the MCP
server. The creation wizard hid that exception, so retrying repeated the same
failure without explaining it. Reinstalling ToolUniverse could not fix it.

The earlier creation tests replaced the native probe with a permissive test
function. They verified the selection and credential flow but missed this API
mismatch. New tests exercise the real native probe through actual stdio
handshakes and native-loop cancellation.

## Corrected behavior

- Generic assembly patch 0044 adds an optional owner cancellation event to the
  existing native probe, using the original SCI cancellation implementation.
  Calls without the event keep their native behavior. Cancellation awaits the
  probe task's cleanup; unverified cleanup is reported honestly.
- Profile/specialist MCP setup reports the exception type, failure category and
  native sanitized reason. Known staged credentials are removed from diagnostic
  text before it is displayed.
- A successfully prepared managed executable is retained in the current review
  draft. Discovery retries do not repeat the installation request. Failed
  installations can still be explicitly retried. Connection/execution approvals
  remain required for each attempt.
- Wizard messages escape literal Rich markup, so labels such as
  `[tooluniverse discovery]` and tool filters remain visible.
- Tool discovery still calls no scientific/business tools. An exact selected
  allowlist is required before publication; future tools are not granted.

The fix is in the maintained distribution source and both assembled runtime
pins. Existing profiles, credentials and conversations are unchanged. Exit and
restart `sci-prototype`, then run `/create_profile` again. Another Boltzmann login
is not needed for this fix. The cancelled attempt did not publish a profile.

## Verification

The focused regression uses fresh A → B → A profile homes, a controlled stdio
MCP process, the real native profile publisher, sanitized failing responses and
event-driven cancellation. It verifies cleanup, exact tool permissions and
unchanged source configuration, credentials and cached prompts.

An additional qualification uses the already-installed ToolUniverse 1.5.7
executable in a fresh isolated home. It completes native discovery and profile
publication without installing packages, importing live credentials, invoking
scientific tools or requesting model inference:

```bash
python3 evals/compatibility/tooluniverse_profile_creation.py \
  --runtime candidate --python /absolute/path/to/tooluniverse/venv/bin/python
```

Evidence, exact results and changed-file hashes are recorded in the prototype
workspace under `evidence/tooluniverse-profile-fix/REPORT.json`.

Verification of the earlier fix on both Hermes pins: **546 SCI tests and 150 native
MCP tests passed per pin, with no failures or skips**. Real ToolUniverse discovery
and new-profile publication passed on each pin, returning all five connector
tools while saving only the selected `list_tools` permission. Assembly verification
matched 709 SCI-owned files per pin. Live credentials, model inference and
scientific/business tool execution were not used.
