# Specialist completion, report handoffs and private plugin activation

These features live in SCI's plugin and CLI adapters. They use the pinned Hermes
delegation and package-management APIs without patching Hermes core.

## Waiting and cancellation

`sci_specialist_run` declares `execution_timeout=0` through the native plugin
registration API. Hermes therefore waits for native delegation to finish instead
of applying the generic seven-minute tool deadline. This also covers discovery
through `tool_call` and inherited handlers in specialist-private scopes.

Native progress, stop, steer, stalled-worker detection, iteration limits and an
explicitly configured specialist deadline still apply. The default specialist
`timeout_seconds=0` means no total specialist deadline. Ordinary tools retain
their configured deadlines. Stopping a worker does not cancel an already submitted
remote scientific job.

New definitions and imported data without a timeout now use that unlimited
default. Existing definitions and packages with an explicit nonzero timeout keep
their saved limit; SCI cannot infer whether an old saved value was intentional.

## Results belong to their original turn

SCI captures the originating profile, conversation and turn before dispatching a
specialist. Exact-report delivery consumes reports only for that same turn. New
turn admission clears old pending delivery entries. A result that arrives after
its parent advances remains in the original run receipt, marked `history_only`,
with its `origin_turn_id`; it cannot replace an answer to a later user message.

Use `/subagent history` and `/subagent status <run-id>` to inspect retained
outcomes, reports, available transcripts and job effects. An interrupted or timed
out parent is not proof that scientific work failed. Reconcile existing job IDs
before deciding whether to submit anything again.

### Browsing runs in the terminal

`/subagent history` and `/subagent status` open the SCI run browser when the
terminal is idle. Use the arrow keys and Enter to select a run. Search matches
specialist names, run IDs, task text, execution status and task outcome. Next /
previous page, Refresh, Back to history and Esc let you navigate without starting
a model request. Wide terminals show aligned columns; narrow terminals show
stacked entries. Lists contain ten runs per page.

`/subagent history 2` prints a particular page. `/subagent status <run-id>` shows
the task, execution status, task outcome, duration, model/provider, available
progress, exact saved report, errors, artifacts and transcript location. Use
`/subagent status <run-id> --json` for the complete stored record with its current
status projection. While a model turn is running, the commands print a snapshot
instead of opening another interactive modal.

Inspection reads only the owning profile's saved records and the existing
runtime's live roster. It does not query Boltzmann or run a scientific job.
Refresh rechecks the roster. A saved running/queued receipt without a visible
live worker is shown as **unknown**, since the worker may belong to another
conversation or process; this does not prove a remote job stopped. Inspection
never changes saved receipts, the active model, prompt or tool snapshot.

Idle run browsing executes on the native command worker. The Enter key handler
only queues the command, so the UI loop remains available for arrow keys,
selection and Escape. During a foreground model turn, inspection, stop and steer
use a separate profile-bound control worker and retain the conversation selected
at submission. Those requests always render a snapshot; a foreground turn ending
while a roster request is pending cannot open a new modal unexpectedly.

`/subagent show` opens a read-only specialist name picker; `/subagent show NAME`
prints that definition directly. These views do not change saved definitions.

## Giving an auditor the actual child reports

Completed results now include `report_artifacts`: an exact UTF-8 report file and,
when available, the finalized native transcript. SCI records their paths and
hashes in the originating assignment journal. Exact reports are written atomically
with restrictive permissions under the owning profile's `subagent-runs/reports/`.
The structured result also gives the actual `run_id`, `session_id`, specialist
name and originating turn. Use `run_id` for CLI status/stop/steer; report filenames
are correlation identifiers, not substitutes for the live run's identity.
Report-retention failures are reported as handoff warnings; they do not trigger
automatic execution retries.

The coordinator must pass those paths in the next child's `artifacts` argument.
For example:

```json
{
  "specialist": "auditor",
  "task": "Audit the reader's exact report against the approved input.",
  "artifacts": ["<exact path returned in report_artifacts>"],
  "delivery": "intermediate"
}
```

The child receives the verified paths in its task context and can read those exact
unchanged files. Unrelated files, foreign-profile outputs, unrecorded historical
transcripts and modified artifacts remain unavailable. A path mentioned by a model
in ordinary handoff prose is not a grant of file access.

## Retrying private plugin setup

PM is Hermes' package and environment manager. A newly created specialist-private
home may have no recorded managed Python environment. In that state, even a plugin
without extra dependencies can require initial environment preparation. This is
different from an invalid Boltzmann login.

`Add tool (link or request)` prepares files in the private home. The following
private review shows pending plugins, declared dependencies and host capabilities.
Choosing **Admit dependencies and enable plugin** runs native scanning, explicit
capability consent, any required secure credential setup, and native transactional
PM admission. PM may download/build software; no ad hoc pip/uv installation or
direct enabled-list bypass is used. The owning model login is reused without
copying its key into the private home.

If preparation fails, files remain available and no new specialist tool grants are
saved. Open `/Update_subagent <name>` → **Review installed private additions** →
**Review private plugin tools** to retry admission and tool selection. Disabled
partial installs are included in this review. **Keep plugin disabled** and
**Cancel** do not authorize PM execution or plugin imports.

Successful activation is followed by explicit selection of current tools. Save
the reviewed specialist and start a new conversation to use the new grants.
Existing conversations retain their cached prompt and tool snapshot.

### Dependencies installed after SCI started

PM can successfully install a dependency that the running parent interpreter
cannot import. Installation alone does not make that private tool usable. When
this happens, review offers **Use managed private plugin host**. This runs
standalone private plugins through Hermes' native plugin-host process using the
interpreter committed by PM for that specialist's private home. It does not add
private site-packages to the parent's imports, copy a model login, or change a
cached conversation. Existing sandbox-launcher options remain in place. Host
mode provides process separation; it is not an OS sandbox, and the native host's
plugin API restrictions still apply. Bundled SCI hooks remain in process.

**Keep setup pending** and **Cancel** leave the execution mode unchanged. A
concurrent edit to that mode or its launcher requires another review. The
running private host keeps its environment generation: if PM later commits a
replacement, stop that specialist's running work and restart SCI normally before
reviewing its new tools. SCI does not kill an existing host to switch generations.
An owning profile explicitly configured to isolate its SCI hooks in a host is
still unsupported by this specialist adapter; private tool hosting does not
relax that restriction.

After installing updated code, restart the owning SCI runtime through its normal
shutdown/start procedure before checking new plugin behavior. A new terminal can
reconnect to an existing background worker or gateway that still has the previous
Python code loaded. Starting a new conversation alone does not reload that code.
