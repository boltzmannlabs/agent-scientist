# SCI feature-parity implementation

Working repository: `boltzmannlabs/sci_test`, initially `20da60cf13fa54ea6457781d6a55ddb3483fe377`.
Comparison source: SCI `159146332ddecaee1cf459dc060ea5eebfceef52` (2026-11-19), plus explicitly identified uncommitted source changes for review only.
Runtime pins remain Hermes v0.23.0 (baseline) and v0.23.1 (candidate).

Only implementation and resources are ported. Existing profiles, conversations, credentials,
memory and private configuration are not copied. Tests use new isolated homes and controlled
responses; production scientific submissions and credit deductions are excluded.

`Pending` means not qualified by this implementation pass. Earlier qualification evidence
remains historical evidence; it does not establish parity with the comparison source.

| Step | Work | Acceptance | Current status |
| --- | --- | --- | --- |
| 1 | Freeze comparison inventory | Source revisions, implemented features and gaps traced | Complete: inventory below |
| 2 | Reproduce baseline | Both SCI suites and selected native regression suites; isolation checked | Complete: 373 SCI + 525 native cases on each pin; assembly verification passed |
| 3 | Boltzmann login/onboarding | Accepted/rejected/cancelled credentials, A/B/A and account display | Controlled verification complete: 11 terminal cases + post-setup chat rerun per pin after gateway changes; scoped first-login defaults also tested |
| 4 | Gateway migration/model discovery | Public endpoint, custom endpoints preserved, scoped catalog | Complete under controlled transports: native loopback discovery and migration invariants on both pins; included in 30-case focused lane |
| 5 | Model requests/account display | Sync/async, reasoning, usage, DiscoveryRSI wire normalization | Complete under controlled transports: 30 focused cases on both pins; cached-only response footer avoids extra account probes |
| 6 | Context/compression | 32K support, shrinking windows, cache-safe summaries and recovery | Complete under controlled transports: 354 native cases plus 9 focused cases per pin; registered patches 0022–0024 |
| 7 | Scientific catalog/contracts | Reconcile all catalog entries, schemas, validation and generated docs | Complete for current contracts/validation: 267 focused cases per pin and generated sheets checked. YOLO-specific schema changes belong to step 9 |
| 8 | Receipt/job lifecycle | Migration, reservations, unknown/active retention and assignment evidence | Complete under controlled verification: registered-tool HTTP lifecycle, storage migration/reservations/retention, plus assignment-bound submission limits and durable effects in step 14 |
| 9 | Execution/reporting/approvals | Recovery, reporting, session YOLO and explicit approval boundaries | Complete under controlled verification: 4 policy/validation cases + 594 native regressions per pin; actual main/side terminal interaction journeys pass on both pins |
| 10 | Profile creation/update | Selectors, service credentials, sources, environments and cancellation | Complete under controlled verification: 43 profile/provider/environment cases per pin, plus actual Docker A/B/A with no inherited private mounts/keys |
| 11 | Activation/provider lifecycle | Fresh-main deactivation, named-profile resume and A/B/A isolation | Complete under controlled verification: 43 cases plus seven-request real main → A → B → A → fresh-main → original-main-resume navigation on each pin |
| 12 | Skills/MCPs/capabilities | Defaults, explicit grants, handshake/recovery and truthful inventory | Complete under controlled verification: native loopback MCP handshakes and 22 cases per pin; reviewed skill staging and 724 selected native regressions per pin |
| 13 | Existing specialists | Authoring, references, grants, exact delivery and stop/steer | Complete for existing behavior: 22 focused cases per pin; actual 12-run main/side/profile endurance per pin and direct CLI/file/original-report journey |
| 14 | Specialist hierarchy updates | Portable packages, nested execution, evidence and instruction editing | Complete under controlled verification: 57 cases per pin, including real nested native children, package recovery, exact artifacts, A/B/A, resumed grants and retention-safe submission limits |
| 15 | Conversations/views | Side/main ownership, resume/export, attachments and shortcuts | Complete under controlled verification: queue picker, durable edits, side snapshots and reviewed handoff; both 57-request real CLI journeys pass with three profile round trips, 3,420 retained lines and stable prefixes |
| 16 | Browser enhancements | Reviewed chat/output controls; unfinished changes separately qualified | 424 frontend tests, typecheck/build and actual nine-page browser journey pass; real side chat, Ctrl+/, profile creation and rejected-login display verified. Scoped output access passes controlled test |
| 17 | AgriFormulations | Managed package, four skills, controlled workflows and reports | Complete under controlled verification: versioned PM wheel/four skills, all 53 formulation cases on both pins, actual launcher A/B/A and profile-owned workspace checks |
| 18 | Branding/desktop/native surfaces | Assets, browser/desktop build and representative native behavior | Both native desktop builds, typechecks and 20 tests per pin pass; actual chat/reload succeeds on both pins under private Xvfb. Normal host sandbox and signed installer gates remain open |
| 19 | Installation/maintenance/platforms | Fresh installs, repair/update ownership and real-host qualification | Fresh Linux CLI install passes. Windows runtime/dependencies, source verification and CMD launch pass after portable-path correction; real ConPTY chat/side/A→B→A/full-resume passes; 14 focused tests pass after portability fixes; broader Windows lane passes 74 cases with three POSIX skips; Ctrl+C background detach and retained-result resume pass on Linux and Windows. No macOS host available |
| 20 | Migration/upgrade/release evidence | Copy-only migration tests, patch rehearsal and current operator docs | Copy-only migration fixtures and fresh assembly parity pass: 23,262 baseline / 24,293 candidate files. Operator docs updated; production service, signing/feed and platform gates remain explicit |

## Step 1 inventory

The prototype already implements login, authorization, scientific catalog/tools, validation,
receipt storage, four model aliases, account display, profile wizards, inference sharing,
Codex references, MCP setup, named specialists, side conversations, resume/export, browser UI,
desktop contributions and independent source installation. Historical coverage is documented
in `FEATURE_PARITY.md` and `REPORT.md`.

Confirmed reconciliation items:

- Public gateway defaults, retired-address migration and authorized model discovery.
- Smaller-context support (the assembled runtime still has a 64,000-token floor).
- Current specialist nested assignments, hierarchy packages and optional-instruction navigation.
- Session scientific YOLO recommendations and explicit-approval policy.
- Fresh-main deactivation behavior and recent browser output/activity controls.
- Agriculture Properties contract update and reporting policy that omits GCP storage paths.
- AgriFormulations package plus `agri-evidence-and-data`, `agri-formulation-workflow`,
  `agri-models-and-design` and `formulation-results` skills.

Both catalogs contain 130 identical tool keys. Agriculture Properties is present; its contract
entry needs reconciliation. Basic child specialist grants and browser queue/steer already exist.
They must not be described as completely absent.

The extraction provenance tracks 490 source files and 382 UI files; 20 and 30 respectively
have changed in the current source since their recorded extraction hashes. Some differences
are intentional adapters or reviewed follow-ups, so these are audit inputs, not missing-file counts.

Uncommitted old-source work includes queue management, voice, side-view handoff, sidebar search,
title startup and DiscoveryRSI normalization. Review source and tests before adopting any of it.
No old-source user state is an input.

## Evidence policy

Record commands and results after each completed step. Use `distribution/scripts/test.py`,
which calls the pinned native `scripts/run_tests.sh`. A passing controlled test is not a
deployed-service or Windows/macOS result. Do not relabel unresolved platform/live-service gates
as complete. Source changes invalidate earlier whole-tree qualification fingerprints.

## Current-pass baseline results (2026-11-20)

- `python3 distribution/scripts/test.py baseline`: 373 passed, 0 failed, run `5adaef9950bc`.
- `python3 distribution/scripts/test.py candidate`: 373 passed, 0 failed, run `c38b18a81fa5`.
- `python3 distribution/scripts/test.py baseline --upstream`: 525 passed, 0 failed, run `10aca3472b9f`.
- `python3 distribution/scripts/test.py candidate --upstream`: 525 passed, 0 failed, run `52fb39554929`.
- `verify.py` passes on both pins; native reference clean/push-disabled and installed launcher preserved.
- `evals/compatibility/quick_setup.py --runtime baseline` and `--runtime candidate`: six setup cases,
  five standalone login cases, saved authorization and a subsequent controlled native chat each.
- Original baseline logs/JSON are retained in `../evidence/parity-baseline/` before later runs overwrite standard report names.
- Each runner now uses a fresh state set and separate fake external-login directories.
- Previously configured Windows SSH host is reachable as of this pass; installation qualification remains pending.

## Model and context reconciliation

Gateway/model changes have 30 focused passing cases per pin across nine files. Evidence is
retained in `../evidence/parity-models/`. Both actual quick-setup journeys also pass after
the gateway/model changes. Public defaults and exact retired-address migration preserve
custom routes and unrelated private state. Discovery uses native HTTP/cache behavior with
the owning profile's authorization; tests include a real loopback catalog and A/B/A.

First surface connection selects Inkling only when available (the gateway's Inkling route has no reasoning-effort control). Reauthentication
preserves later choices; explicit quick setup retains its picker. Leading system messages
are normalized on the wire copy. Reasoning visibility remains a display setting, distinct
from supported effort. JSON inference has no implicit read deadline or automatic retry.
Only returned metadata feeds response footers; explicit account views may use read-only verification.

The 32K startup and summary tests were red on the original 64K admission rule. Patches 0022/0023
add bounded helper input, protected-input refusal, route-owned output reservations and preflight
on budget shrink. Two native assertions described the deliberately replaced behavior (32K
rejection and waiting for provider evidence after shrink); patch 0024 updates those contracts
without skipping tests. Original failing evidence is retained. Extended native verification
passes 354 cases per pin, with 9 focused context/usage cases per pin. Current native-context
run IDs are `4c129664611b` (baseline) and `53100bdf61a7` (candidate).

Contract comparison found all 130 tool keys, payloads, file-input contracts and input limits
already aligned; the remaining canonical-contract difference was historical job-ID redaction.
Agriculture Properties documentation is updated to distinguish a reported backend repair from
independent service verification. Reporting instructions now expose actual downloaded local
paths, not internal GCP references. New hierarchy/assignment guidance is deferred until its
execution implementation is ported; documenting an unsupported API would be unsafe.

## Approval and execution policy

Session-scoped scientific YOLO runs through the native clarification tool, with a
plugin override and generic scoped deadline patch 0025. Explicit provider/user approvals
have no automatic timeout; only delivered timed questions with supported recommendations
can default. Policy decisions are not stored as user answers. Explicit validation failure
still blocks. See `EXPERIMENT_APPROVALS.md`, including the isolated-plugin-host boundary.

Both pins pass four focused policy/validation cases and 594 selected native cases.
Actual terminal main/side form, cancellation, paste/copy and image-transfer journeys pass
on both pins, with ten loopback model requests each and zero scientific submissions.
Evidence is retained under `../evidence/parity-approvals/`.

## Profiles, integrations and existing specialists

Pre-fix profile tests reproduced a lingering Boltzmann toolset exclusion and main
resuming old history. Login now clears only its own exclusion; `/deactivate` and
`/activate main` request a fresh conversation, preserving retained history. Named
profiles resume as before. Successful `--now` login starts a fresh native chat;
`--replace` bypasses key reuse. Busy/failing logins do not reset a conversation.
Forty-three profile/provider/environment checks pass on each pin. Real native Docker
tools prove A/B/A workspaces and no inherited parent key/mount, using the existing
cached image; all four owned test containers were removed. MCP handshakes prove
rejected-key recovery and explicit future-tool exclusion on both pins.

Twenty-two focused existing-specialist/inventory cases pass per pin after correcting
explicit retired client URL normalization. Model metadata probes are controlled in
the test fixture separately from scientific transports. Both actual 12-run specialist
journeys pass with 11 completed, one explicitly interrupted, two concurrent children,
original report delivery, hidden completion buffering and cross-owner control denial.
Those journeys used immutable assemblies captured before the new hierarchy adapter.

The canonical test runner now retains its own per-file temporary roots. SCI fixture
homes remain in prototype data; removing a shared --basetemp lets four workers run
without one file deleting another file's fixtures.

## Specialist hierarchy and assignment reconciliation

The new hierarchy adapter passes 57 focused cases per pin. Native delegation remains
the execution engine; reviewed child grants have their own tools beneath the owning
profile's maximum permissions. Tests use real native children and controlled model
responses through main A/B/A scopes. Internal reviews use intermediate delivery;
the final specialist report is returned unchanged. Zero timeout means no total child
deadline and is persisted without non-standard Infinity JSON.

Frozen assignments pin original input bytes, tool arguments and submission counts.
Scientific writes record accepted/unknown effects; revalidated matching receipts can
be reused without another upload. Dependent artifacts must be exact recorded paths
with unchanged hashes. Saved child grants restore the same assignment scope. Worker
records omit standalone assignment journals from the run list. Durable effects still
enforce limits after terminal receipt retention/cleanup.

Schema v2 packages declare compatible child versions and reviewed role bindings.
Tests cover child-first preparation, collisions, shared dependencies, managed updates,
cancellation/failure recovery, retained old hierarchies and profile separation. The
instruction editor preserves optional values, expands pasted content and supports
keep/replace/append/clear/back/done. The distribution now owns a contribution template.

Patch 0026 supplies the two native skill-staging options that the existing SCI
authoring adapter already required: unique review staging and exclusive non-overwrite
publication. Native defaults remain unchanged. Actual scan/install collision and
rollback tests pass; expanded native skill-hub regression verification follows.

## Conversation, web and formulation reconciliation

Patches 0027–0032 retain native session model validation, idempotency keys, canonical
ownership safeguards, strict question/transport binding, extracted branch helpers and
page-before-projection history SQL. SCI adds a collapsed CLI queue with F9/Alt+Q editing,
web FIFO editing, live-parent read-only side snapshots, explicit per-chat handoff,
provider-declared reasoning controls, and title ranking before the page limit.

The candidate conversation batch passes 17 tests. Real source differences were found:
Hermes merged adjacent text prompts, whereas independently editable web messages must
retain their own IDs. Web queues now retain independent envelopes; other native surfaces
retain their established merge behavior. The handoff adapter uses the pinned transport
API. Native-facing fixtures no longer inherit an unrelated scientific home ContextVar.

All 424 frontend tests pass after fixing a New-chat URL/profile race. Output downloads
use native path-bound tickets instead of placing reusable session credentials in URLs.
Previews and linked file listings reuse native session/profile file authorization; linked
listings are read-only. The native distribution updater remains sealed: the SCI source
worktree's upstream-specific updater replacement was deliberately not imported.

The AgriFormulations wheel is copied byte-for-byte with its checksum/provenance, not
unpacked into a second scientific implementation. New dependency inputs build a fresh PM
managed environment and publish its interpreter atomically; existing generations are not
mutated or deleted. A small owned launcher supplies the active profile workspace explicitly,
so the portable wheel cannot fall back to its legacy .sci default. Both actual A/B/A launcher
checks pass, expose 22 catalog entries (including the unverified analytical wettability entry),
and retain all four instruction skills. No production service or model request was made.

The baseline title-search test caught an older signature without `workspace_key`;
patch 0034 adds only the missing ranking argument to that pin. The optimized query
body and current candidate signature remain unchanged. The independent actual browser
journey passed nine pages and four controlled model requests, including a live-parent
side fork and Ctrl+/ return. It also created a new reviewed science profile and proved
rejected credentials are displayed as errors with the input cleared. Its interception
matches profile query parameters; no real account credential was used.

The formulation regression lane passed every numerical/service/recovery/wettability
case. One copied observer still imported the old `SciCLI`; adapting it to the actual
`ScientistCLI` fixed its editor test. The follow-up batch passed 17 cases. The separate
model-setup child and reviewed Omics foundation passed four cases: model setup leaves
the active model/prompt/history untouched, and the starter copies instructions without
copying private history or granting scientific execution tools.

## Final Linux qualification

The code-only NVMe qualification copy matches every maintained source file under
`science/`, `tests/plugins/`, `distribution/` and `bin/`. Final full SCI suites pass
496 cases per pin. Native suites pass 724 cases per pin (one Windows-only skip),
354 compression cases per pin, plus 78 candidate / 75 baseline queue/history cases.
The native-suite reports preceding the final full run differ only by a test assertion
for HTTP/RPC outcome fields; their production source and patches are unchanged.

The extended native queue tests exposed old placeholder transport strings. Patch 0036
replaces those fixtures with actual writable transport objects; durable row ordering,
restart retirement and alternation assertions remain intact. The final full run also
checks rejected replacement login independently for REST (`ok` alias) and RPC
(`authorized`) instead of freezing their complete response dictionaries.

Both real CLI endurance journeys pass 57 loopback requests, three profile round trips,
3,420 retained transcript lines, complete human resume and stable prompt/tool prefixes.
Both actual desktop journeys pass chat and reload/context retention. Frontend checks
pass 424 cases, typecheck and production build; actual browser navigation passes nine
pages and independent side-chat/profile/login journeys. Scientific jobs and account
deductions were not used in these checks.

Fresh CLI installation passes in a new Linux workspace with separate PM generations.
On the Windows host, the original source-verification failure was a separator mismatch
in the old manifest: normalize saved Windows paths before comparing reviewed patch
paths. The retry passes source verification and the independent CMD launcher; the
original failed journal is retained. Detailed platform outcomes appear in PARITY_REPORT.md.

### Windows-discovered portability fixes

A real Windows focused run exposed two additional failures that Linux tests did not:

- AgriFormulations request recovery used `os.kill(pid, 0)` as a process probe. A reviewed
  package-only patch now uses `psutil.pid_exists` in both admission and job inspection.
  The original wheel is unchanged; `vendor_wheel.py` creates a deterministic, integrity-
  checked `1.3.0+sci1` derivative and PM publishes a fresh scientific environment.
- Resumed specialist grants compared raw Windows path spelling with the native
  normalized profile key. Policies now canonicalize both owning/private homes through
  `hermes_home_key`; restoring earlier grants normalizes before the same boundary check.
  Another profile still has no grant. No authorization check is bypassed.

The transition recovery test now checks its cross-platform content/replay contract on
every host, with the Unix `0600` assertion in a separately marked POSIX test. This does
not claim that Windows ACLs are Unix permission bits.

The intermediate package/grant pass had 494 cases per pin; the final running-menu pass has 496. New wheel integrity coverage
verifies every RECORD checksum, unchanged original wheel and unchanged service code.
Actual local formulation launcher A/B/A still passes on both pins with the derivative.

### Real Windows journey

The initial native Windows 11 ConPTY journey passed six loopback inference requests: main chat, Ctrl+/
side/main with independent history, A→B→A profile activation, `/new`, full retained human
`/resume`, and continued chat. The fixed four-file lane passes 14 tests with two correctly
skipped POSIX cases. An initial terminal observer falsely waited on ANSI-decorated raw
text; it now strips control sequences for text assertions and preserves the live log.
One loaded cold bootstrap returned the native `starting: deadline` verdict before attach;
no user request was sent. The subsequent fresh journey completed. This does not establish
performance on every Windows machine or under arbitrary startup contention.

### Running-task menu reconciliation

The final source comparison found that the older SCI Ctrl+C menu was missing even
though native Hermes already supports Ctrl+D gateway detachment. The SCI-owned CLI
now presents Cancel task / Run in background / Exit through the native modal renderer.
Native draft/voice/approval/setup priorities remain authoritative. The background choice
uses native detach, without a second background service or a new agent loop; side viewers
close without interrupting their owner when the whole terminal intentionally detaches.
Two focused invariant tests pass. Both real Linux detach journeys pass with two
requests each and exactly one background completion. The Windows journey additionally holds one request,
detaches, observes its original completion and resumes its retained result.

Final Windows extension: seven local model requests pass, including the Ctrl+C menu, native background completion and retained-result resume. The broader Windows lane passes 74 cases, with three correct POSIX skips.


### Original SCI resume picker alignment

The original SCI prompt-toolkit picker now replaces the temporary clarification
picker. Live title/ID search, Conversation / Activity columns, arrow/Page keys,
Enter/Esc, progressive fifty-row loading and narrow-terminal behavior match SCI.
Side/internal sessions are hidden; exact selected IDs go through native Hermes
ownership and resume. Pending messages block switching before and after selection.
Both full SCI suites pass 500 tests with zero failures against the same source.
Linux terminal journeys pass on both pins; the Windows seven-request ConPTY
journey passes the new picker, retained history and background result restoration.
No existing profiles/chats/credentials were copied or changed. No commit/push.
See [SCI_RESUME_PARITY.md](SCI_RESUME_PARITY.md).


### SCI presentation alignment

The SCI startup card, original rotating Boltzmann artwork, palette, terminal
background lifecycle, composer/modal surfaces and adaptive status bar are now
owned distribution components. `/new` requests a fresh viewer while native
Hermes retains session and authorization ownership. The browser visual resources
already matched; desktop marks/icons/wordmark/theme labels were aligned through
packaging overlays. See [UI_PRESENTATION_PARITY.md](UI_PRESENTATION_PARITY.md)
for the visual audit, verification boundaries and restart instructions.
